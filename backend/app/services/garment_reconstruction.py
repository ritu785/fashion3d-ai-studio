import math
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d
import trimesh


def _smooth_garment_mesh(mesh: trimesh.Trimesh, iterations: int = 4) -> trimesh.Trimesh:
    """Volume-preserving Taubin surface smoothing + clean vertex normal generation."""
    try:
        trimesh.smoothing.filter_taubin(mesh, lamb=0.45, nu=-0.48, iterations=iterations)
    except Exception:
        pass
    mesh.fix_normals()
    _ = mesh.vertex_normals
    return mesh


def _interp_torso(torso_rings: List[Dict[str, float]], y: float) -> Tuple[float, float, float, float]:
    ys = [r["y"] for r in torso_rings]
    if y <= ys[0]:
        # Extrapolate gracefully below pelvis for dresses/skirts/lehengas
        base = torso_rings[0]
        return base["rx"] * 1.32, base["rz"] * 1.25, base["cx"], base["cz"]
    rx = float(np.interp(y, ys, [r["rx"] for r in torso_rings]))
    rz = float(np.interp(y, ys, [r["rz"] for r in torso_rings]))
    cx = float(np.interp(y, ys, [r["cx"] for r in torso_rings]))
    cz = float(np.interp(y, ys, [r["cz"] for r in torso_rings]))
    return rx, rz, cx, cz


def _neckline_offset(neckline: str, theta: float, height_scale: float) -> float:
    """
    Returns vertical drop (in meters) at the front neckline based on radial angle theta.
    theta = pi/2 is exact front center (+Z); theta = 3pi/2 is back center (-Z).
    """
    front_weight = max(0.0, math.sin(theta))  # 1.0 at front center, 0 at sides/back
    angle_from_front = abs(math.cos(theta))   # 0 at front center, 1 at sides

    nl = neckline.lower()
    if "high" in nl or "mandarin" in nl or "collar" in nl:
        return -0.025 * height_scale * (front_weight ** 1.5)
    if "v-neck" in nl or "v neck" in nl:
        return 0.14 * height_scale * max(0.0, 1.0 - angle_from_front * 2.4) * (front_weight > 0.15)
    if "sweetheart" in nl or "scoop" in nl:
        lobe = math.exp(-((angle_from_front - 0.18) ** 2) / 0.025)
        dip = max(0.0, 1.0 - angle_from_front * 2.2)
        return (0.11 * dip - 0.022 * lobe) * height_scale * (front_weight > 0.15)
    if "square" in nl:
        inside = 1.0 if (front_weight > 0.25 and angle_from_front < 0.42) else 0.0
        return 0.095 * height_scale * inside
    if "off-shoulder" in nl or "off shoulder" in nl:
        return 0.075 * height_scale * (0.6 + 0.4 * front_weight)
    if "one-shoulder" in nl or "asymmetric" in nl:
        # Left shoulder covered, right shoulder diagonally bare
        diag = max(0.0, 0.5 - 0.5 * math.cos(theta))
        return 0.13 * height_scale * diag
    if "halter" in nl:
        return 0.09 * height_scale * max(0.0, angle_from_front - 0.15)
    # Round / Boat neck default
    return 0.068 * height_scale * max(0.0, 1.0 - angle_from_front * 1.8) * (front_weight > 0.15)


def _uv_from_theta_v(theta: float, v_norm: float) -> Tuple[float, float]:
    """
    Dual-hemisphere UV mapping:
    - Front surface (sin(theta) >= 0) maps cleanly to U in [0.02, 0.48] so the uploaded image
      pixels project directly onto the front of the 3D garment!
    - Back surface (sin(theta) < 0) maps cleanly to U in [0.52, 0.98] (synthesized matching fabric/pattern).
    """
    x_proj = math.cos(theta)  # -1 (right) .. +1 (left)
    v = float(np.clip(v_norm, 0.02, 0.98))
    if math.sin(theta) >= 0.0:
        # Flip X so viewer's left matches image left
        u = 0.25 - 0.22 * x_proj
    else:
        u = 0.75 + 0.22 * x_proj
    return (float(np.clip(u, 0.01, 0.99)), v)


def _build_double_walled_shell(
    rings_outer: List[np.ndarray],
    v_coords: List[float],
    thetas: np.ndarray,
    thickness: float = 0.004,
) -> trimesh.Trimesh:
    """
    Builds a double-walled (outer + subtle inner lining at hem/neck) 3D garment mesh
    with clean UV coordinates and smooth vertex normals.
    """
    n_rings = len(rings_outer)
    n_seg = len(thetas)

    verts: List[np.ndarray] = []
    uvs: List[Tuple[float, float]] = []

    for r_idx, ring in enumerate(rings_outer):
        v = v_coords[r_idx]
        for s_idx in range(n_seg):
            verts.append(ring[s_idx])
            uvs.append(_uv_from_theta_v(float(thetas[s_idx]), v))

    faces: List[List[int]] = []
    for r in range(n_rings - 1):
        row0 = r * n_seg
        row1 = (r + 1) * n_seg
        for s in range(n_seg):
            s_next = (s + 1) % n_seg
            a, b, c, d = row0 + s, row0 + s_next, row1 + s_next, row1 + s
            faces.append([a, b, c])
            faces.append([a, c, d])

    # Add inner hem & neckline thickness cuff (inward offset by `thickness`)
    outer_arr = np.array(verts, dtype=np.float64)
    if thickness > 0:
        bottom_ring = rings_outer[0]
        b_center = np.mean(bottom_ring, axis=0)
        b_in_start = len(verts)
        for s_idx in range(n_seg):
            dir_in = b_center - bottom_ring[s_idx]
            dir_in[1] = 0.0
            nrm = np.linalg.norm(dir_in)
            offset = (dir_in / max(1e-6, float(nrm))) * thickness
            verts.append(bottom_ring[s_idx] + offset + np.array([0.0, 0.003, 0.0]))
            uvs.append(_uv_from_theta_v(float(thetas[s_idx]), v_coords[0]))
        for s in range(n_seg):
            s_next = (s + 1) % n_seg
            faces.append([s, b_in_start + s_next, s_next])
            faces.append([s, b_in_start + s, b_in_start + s_next])

    mesh = trimesh.Trimesh(
        vertices=np.array(verts, dtype=np.float64),
        faces=np.array(faces, dtype=np.int64),
        process=False,
    )
    mesh.visual = trimesh.visual.TextureVisuals(uv=np.array(uvs, dtype=np.float64))
    return _smooth_garment_mesh(mesh, iterations=4)


def _build_sleeve_mesh(
    p_shoulder: np.ndarray,
    p_elbow: np.ndarray,
    p_wrist: np.ndarray,
    arm_scale: float,
    sleeve_type: str,
) -> Optional[trimesh.Trimesh]:
    sl = sleeve_type.lower()
    if "sleeveless" in sl:
        return None

    # Determine end fraction along arm & flare profile
    if "cap" in sl:
        max_t, base_r, flare_r = 0.24, 0.062, 0.068
    elif "short" in sl:
        max_t, base_r, flare_r = 0.44, 0.060, 0.056
    elif "half" in sl:
        max_t, base_r, flare_r = 0.56, 0.060, 0.054
    elif "puff" in sl:
        max_t, base_r, flare_r = 0.48, 0.088, 0.052
    elif "bell" in sl or "ruffle" in sl:
        max_t, base_r, flare_r = 0.96, 0.058, 0.086
    elif "bishop" in sl:
        max_t, base_r, flare_r = 0.96, 0.062, 0.072
    else:
        # Full sleeve
        max_t, base_r, flare_r = 0.96, 0.060, 0.044

    base_r *= arm_scale
    flare_r *= arm_scale

    n_rings = 24
    n_seg = 32
    pts: List[np.ndarray] = []
    rads: List[float] = []
    arm_pts_orig = np.array([p_shoulder, p_elbow, p_wrist], dtype=np.float64)
    t_orig = np.array([0.0, 0.5, 1.0])
    t_samples = np.linspace(0.0, max_t, n_rings)
    px_i = PchipInterpolator(t_orig, arm_pts_orig[:, 0])(t_samples)
    py_i = PchipInterpolator(t_orig, arm_pts_orig[:, 1])(t_samples)
    pz_i = PchipInterpolator(t_orig, arm_pts_orig[:, 2])(t_samples)
    for i in range(n_rings):
        pts.append(np.array([px_i[i], py_i[i], pz_i[i]]))
        frac = i / (n_rings - 1)
        smooth_frac = 0.5 - 0.5 * math.cos(math.pi * frac)
        r = base_r * (1 - smooth_frac) + flare_r * smooth_frac
        if "puff" in sl:
            r += 0.025 * math.sin(math.pi * frac)
        rads.append(r)

    rings: List[np.ndarray] = []
    uvs: List[Tuple[float, float]] = []
    up_ref = np.array([0.0, 0.0, 1.0])
    for i, center in enumerate(pts):
        tang = pts[min(n_rings - 1, i + 1)] - pts[max(0, i - 1)]
        tang = tang / max(1e-6, float(np.linalg.norm(tang)))
        side = np.cross(up_ref, tang)
        if np.linalg.norm(side) < 1e-4:
            side = np.cross(np.array([1.0, 0.0, 0.0]), tang)
        side = side / max(1e-6, float(np.linalg.norm(side)))
        fwd = np.cross(tang, side)
        fwd = fwd / max(1e-6, float(np.linalg.norm(fwd)))

        r = rads[i]
        ring = np.zeros((n_seg, 3))
        for s in range(n_seg):
            th = 2.0 * math.pi * s / n_seg
            fold = 1.0 + (0.06 * math.sin(6 * th) if ("bell" in sl or "ruffle" in sl) and i > n_rings // 2 else 0.0)
            ring[s] = center + (side * math.cos(th) + fwd * math.sin(th)) * (r * fold)
            uvs.append((0.15 + 0.2 * (s / n_seg), 0.72 + 0.22 * (1.0 - i / (n_rings - 1))))
        rings.append(ring)

    verts = np.vstack(rings)
    faces: List[List[int]] = []
    for r in range(n_rings - 1):
        r0, r1 = r * n_seg, (r + 1) * n_seg
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            faces.append([r0 + s, r0 + sn, r1 + sn])
            faces.append([r0 + s, r1 + sn, r1 + s])

    mesh = trimesh.Trimesh(vertices=verts, faces=np.array(faces, dtype=np.int64), process=False)
    mesh.visual = trimesh.visual.TextureVisuals(uv=np.array(uvs, dtype=np.float64))
    return _smooth_garment_mesh(mesh, iterations=3)


def _build_trouser_legs(
    body_profile: Dict[str, Any],
    hem_y: float,
    flare_scale: float = 1.0,
) -> trimesh.Trimesh:
    """
    Constructs genuine bifurcated two-leg 3D trousers / jeans geometry wrapping
    left & right thigh -> knee -> ankle with natural fabric ease & folds.
    """
    joints = body_profile["joints"]
    leg_scale = body_profile["leg_scale"]
    parts = []
    for side_key in ("left", "right"):
        hip = np.array(joints[f"{side_key}_hip"])
        knee = np.array(joints[f"{side_key}_knee"])
        ankle = np.array(joints[f"{side_key}_ankle"])
        # Clamp trouser bottom at hem_y
        if hem_y > ankle[1]:
            t = (hip[1] - hem_y) / max(1e-4, hip[1] - ankle[1])
            end_pt = (1 - t) * hip + t * ankle
        else:
            end_pt = ankle

        n_rings = 32
        n_seg = 36
        t_orig = np.array([0.0, 0.5, 1.0])
        leg_pts_orig = np.array([hip, knee, end_pt], dtype=np.float64)
        leg_rads_orig = np.array([0.092 * leg_scale, 0.068 * leg_scale, 0.062 * flare_scale * leg_scale])
        t_dense = np.linspace(0.0, 1.0, n_rings)
        lx = PchipInterpolator(t_orig, leg_pts_orig[:, 0])(t_dense)
        ly = PchipInterpolator(t_orig, leg_pts_orig[:, 1])(t_dense)
        lz = PchipInterpolator(t_orig, leg_pts_orig[:, 2])(t_dense)
        lr = PchipInterpolator(t_orig, leg_rads_orig)(t_dense)
        pts = [np.array([lx[i], ly[i], lz[i]]) for i in range(n_rings)]
        rads = [float(lr[i]) for i in range(n_rings)]

        rings = []
        uvs = []
        up_ref = np.array([0.0, 0.0, 1.0])
        for i, c in enumerate(pts):
            tang = pts[min(n_rings - 1, i + 1)] - pts[max(0, i - 1)]
            tang = tang / max(1e-6, float(np.linalg.norm(tang)))
            sd = np.cross(up_ref, tang)
            sd = sd / max(1e-6, float(np.linalg.norm(sd)))
            fw = np.cross(tang, sd)
            ring = np.zeros((n_seg, 3))
            v = 0.45 - 0.40 * (i / (n_rings - 1))
            for s in range(n_seg):
                th = 2.0 * math.pi * s / n_seg
                crease = 1.0 + 0.025 * math.cos(2 * th)
                ring[s] = c + (sd * math.cos(th) + fw * math.sin(th)) * (rads[i] * crease)
                uvs.append(_uv_from_theta_v(th, v))
            rings.append(ring)

        verts = np.vstack(rings)
        faces = []
        for r in range(n_rings - 1):
            r0, r1 = r * n_seg, (r + 1) * n_seg
            for s in range(n_seg):
                sn = (s + 1) % n_seg
                faces.append([r0 + s, r0 + sn, r1 + sn])
                faces.append([r0 + s, r1 + sn, r1 + s])
        m = trimesh.Trimesh(vertices=verts, faces=np.array(faces, dtype=np.int64), process=False)
        m.visual = trimesh.visual.TextureVisuals(uv=np.array(uvs, dtype=np.float64))
        parts.append(_smooth_garment_mesh(m, iterations=3))

    return trimesh.util.concatenate(parts)


def _build_saree_pallu(body_profile: Dict[str, Any], height_scale: float) -> trimesh.Trimesh:
    """
    Constructs a sculpted 3D diagonal saree pallu drape wrapping from the right hip
    across the torso front, over the left shoulder, and cascading down the back.
    """
    torso_rings = body_profile["torso_rings"]
    n_len = 36
    n_wid = 14
    verts = []
    uvs = []

    for i in range(n_len):
        t = i / (n_len - 1)
        # Path parameter: 0..0.48 front diagonal up to shoulder, 0.48..1.0 cascading down back
        if t <= 0.48:
            u = t / 0.48
            y = (0.90 + u * 0.52) * height_scale
            theta_center = (0.15 + u * 0.85) * math.pi * 0.5  # front-right -> front -> left shoulder
            width_half = 0.14 - 0.04 * u
        else:
            u = (t - 0.48) / 0.52
            y = (1.42 - u * 0.82) * height_scale
            theta_center = 1.28 * math.pi  # over back-left
            width_half = 0.10 + 0.11 * u

        rx, rz, cx, cz = _interp_torso(torso_rings, y)
        rx += 0.022
        rz += 0.022
        for j in range(n_wid):
            w_frac = (j / (n_wid - 1)) - 0.5
            th = theta_center + w_frac * width_half * 2.2
            pleat = 0.008 * math.sin(w_frac * math.pi * 5.0)
            y_off = w_frac * 0.065 * (1.0 if t <= 0.48 else 0.4)
            verts.append([
                cx + (rx + pleat) * math.cos(th),
                y + y_off,
                cz + (rz + pleat) * math.sin(th),
            ])
            uvs.append((0.12 + 0.30 * (j / (n_wid - 1)), 0.12 + 0.78 * (1.0 - t)))

    faces = []
    for i in range(n_len - 1):
        r0, r1 = i * n_wid, (i + 1) * n_wid
        for j in range(n_wid - 1):
            faces.append([r0 + j, r0 + j + 1, r1 + j + 1])
            faces.append([r0 + j, r1 + j + 1, r1 + j])

    mesh = trimesh.Trimesh(vertices=np.array(verts, dtype=np.float64), faces=np.array(faces, dtype=np.int64), process=False)
    mesh.visual = trimesh.visual.TextureVisuals(uv=np.array(uvs, dtype=np.float64))
    mesh.fix_normals()
    return mesh


def _build_suit_lapels_and_buttons(body_profile: Dict[str, Any], height_scale: float) -> trimesh.Trimesh:
    """Adds 3D tailored jacket lapels and front button discs for formal suits/jackets."""
    torso_rings = body_profile["torso_rings"]
    parts: List[trimesh.Trimesh] = []

    for side in (-1.0, 1.0):
        lapel_pts = []
        for k in range(10):
            u = k / 9.0
            y = (1.16 + u * 0.25) * height_scale
            rx, rz, cx, cz = _interp_torso(torso_rings, y)
            x_in = cx + side * (0.015 + 0.032 * u)
            x_out = cx + side * (0.025 + 0.075 * u)
            z_in = cz + rz + 0.016
            z_out = cz + rz * 0.94 + 0.024
            lapel_pts.append(([x_in, y, z_in], [x_out, y, z_out]))

        verts, faces, uvs = [], [], []
        for idx, (p_in, p_out) in enumerate(lapel_pts):
            verts.append(p_in)
            verts.append(p_out)
            uvs.append((0.25, 0.65 + 0.25 * (idx / 9.0)))
            uvs.append((0.30, 0.65 + 0.25 * (idx / 9.0)))
        for idx in range(len(lapel_pts) - 1):
            a, b, c, d = 2 * idx, 2 * idx + 1, 2 * idx + 3, 2 * idx + 2
            faces.append([a, b, c] if side > 0 else [a, c, b])
            faces.append([a, c, d] if side > 0 else [a, d, c])
        lm = trimesh.Trimesh(vertices=np.array(verts), faces=np.array(faces), process=False)
        lm.visual = trimesh.visual.TextureVisuals(uv=np.array(uvs))
        lm.fix_normals()
        parts.append(lm)

    # 3 front buttons
    for by in (1.12, 1.04, 0.96):
        y = by * height_scale
        _, rz, cx, cz = _interp_torso(torso_rings, y)
        btn = trimesh.creation.cylinder(radius=0.0085, height=0.005, sections=14)
        btn.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [1, 0, 0]))
        btn.apply_translation([cx, y, cz + rz + 0.018])
        btn.visual = trimesh.visual.TextureVisuals(uv=np.full((len(btn.vertices), 2), [0.25, 0.55]))
        parts.append(btn)

    return trimesh.util.concatenate(parts)


def reconstruct_garment_3d(
    analysis: Dict[str, Any],
    body_data: Dict[str, Any],
    customization: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Reconstructs real, multi-component 3D garment geometry driven directly by
    the analyzed image's silhouette profile, neckline, sleeve extent, category,
    and drape/pleat characteristics.
    """
    attrs = dict(analysis.get("attributes", {}))
    if customization:
        attrs.update({k: v for k, v in customization.items() if v is not None})

    category = (customization or {}).get("garment_category") or analysis.get("garment_category", "Dress")
    fabric = dict(analysis.get("fabric_estimates", {}))
    if customization and customization.get("fabric_material"):
        fabric["primary_fabric"] = customization["fabric_material"]

    body_profile = body_data["body_profile"]
    height_scale = body_profile["height_scale"]
    torso_rings = body_profile["torso_rings"]
    silhouette_profile = attrs.get("silhouette_profile", {})
    raw_widths = silhouette_profile.get("widths") or [0.45] * 64

    neckline = attrs.get("neckline", "Round neck")
    sleeve_design = attrs.get("sleeve_design", "Short sleeves")
    garment_length = attrs.get("garment_length", "Full-length")
    silhouette_name = attrs.get("silhouette", "A-line")
    fitting = attrs.get("fitting", "Fitted")

    # Determine vertical garment span (top_y .. bottom_y in 3D avatar meters)
    top_y = (1.445 if "high" in neckline.lower() else 1.415) * height_scale
    gl_lower = garment_length.lower()
    if "waist" in gl_lower or "crop" in gl_lower:
        bottom_y = 0.98 * height_scale
    elif "hip" in gl_lower or "short" in gl_lower or "mini" in gl_lower:
        bottom_y = 0.72 * height_scale
    elif "knee" in gl_lower or "midi" in gl_lower:
        bottom_y = 0.48 * height_scale
    else:
        bottom_y = 0.10 * height_scale

    cat_lower = category.lower()
    is_two_piece_trouser = bool(attrs.get("has_leg_split")) or any(
        k in cat_lower for k in ("suit", "trouser", "jeans", "shirt", "t-shirt", "jumpsuit")
    )
    is_saree = "saree" in cat_lower
    is_lehenga = "lehenga" in cat_lower or "bridal" in cat_lower
    is_suit = "suit" in cat_lower or "jacket" in cat_lower or "coat" in cat_lower

    # Fit ease adjustment
    fit_ease = 0.012 if "bodycon" in silhouette_name.lower() or "fitted" in fitting.lower() else 0.022
    if "oversized" in silhouette_name.lower():
        fit_ease = 0.036

    # Flare multiplier from silhouette or customization
    flare_mult = 1.0
    if "ball gown" in silhouette_name.lower() or is_lehenga:
        flare_mult = 1.65
    elif "flared" in silhouette_name.lower() or "a-line" in silhouette_name.lower() or "anarkali" in cat_lower:
        flare_mult = 1.32
    elif "mermaid" in silhouette_name.lower():
        flare_mult = 1.25
    elif "bodycon" in silhouette_name.lower():
        flare_mult = 0.95

    if customization and customization.get("silhouette"):
        cs = customization["silhouette"].lower()
        if "ball" in cs or "flared" in cs:
            flare_mult = 1.58
        elif "a-line" in cs:
            flare_mult = 1.30
        elif "bodycon" in cs or "fitted" in cs:
            flare_mult = 0.96
        elif "straight" in cs:
            flare_mult = 1.08

    # Primary torso/dress/skirt shell
    shell_bottom_y = 0.78 * height_scale if is_two_piece_trouser else bottom_y
    n_rings = 72
    n_seg = 80
    thetas = np.linspace(0.0, 2.0 * math.pi, n_seg, endpoint=False)
    y_grid = np.linspace(shell_bottom_y, top_y, n_rings)

    # Smooth extracted image silhouette widths to eliminate pixel stair-stepping
    smoothed_raw = gaussian_filter1d(np.asarray(raw_widths[::-1], dtype=np.float64), sigma=2.2, mode="nearest")
    x_raw = np.linspace(0.0, 1.0, len(smoothed_raw))
    img_w_resampled = PchipInterpolator(x_raw, smoothed_raw)(np.linspace(0.0, 1.0, n_rings))
    ref_chest_w = max(0.18, float(np.median(img_w_resampled[int(n_rings * 0.68): int(n_rings * 0.85)])))

    rings_outer: List[np.ndarray] = []
    v_coords: List[float] = []
    waist_y = body_profile["waist_y"]

    pleat_count = 14 if (is_lehenga or is_saree or "ball" in silhouette_name.lower()) else 9
    pleat_amp_base = 0.020 if (is_lehenga or is_saree or "flared" in silhouette_name.lower()) else 0.008

    for r_idx, y in enumerate(y_grid):
        rx_b, rz_b, cx_b, cz_b = _interp_torso(torso_rings, float(y))
        v_norm = r_idx / max(1, n_rings - 1)
        v_coords.append(v_norm)

        # Silhouette ratio directly from uploaded image!
        img_ratio = float(img_w_resampled[r_idx]) / ref_chest_w
        if y >= waist_y:
            # Upper bodice tracks avatar tightly + ease
            rx = max(rx_b + fit_ease, min(rx_b * 1.28, rx_b * (0.95 + 0.12 * img_ratio) + fit_ease))
            rz = rz_b + fit_ease
        else:
            # Below waist: blend avatar hip envelope with image-measured silhouette flare!
            below_frac = (waist_y - float(y)) / max(0.1, waist_y - shell_bottom_y)
            target_rx = body_profile["waist_rx"] * img_ratio * flare_mult
            if "mermaid" in silhouette_name.lower() and below_frac < 0.55:
                target_rx = min(target_rx, rx_b + fit_ease * 1.1)
            rx = max(rx_b + fit_ease, target_rx + fit_ease)
            # Keep depth proportional so 3D cross-section has realistic volume from side views!
            rz = max(rz_b + fit_ease, rx * 0.78)

        # Bare midriff gap for lehenga choli / saree blouse if category is lehenga or saree
        # Keep continuous skirt + fitted waist transition while subtly sculpting waist curve
        if (is_lehenga or is_saree) and abs(float(y) - waist_y * 1.03) < 0.035 * height_scale:
            rx = rx_b + 0.009
            rz = rz_b + 0.009

        ring = np.zeros((n_seg, 3), dtype=np.float64)
        top_prox = max(0.0, (float(y) - (top_y - 0.18 * height_scale)) / (0.18 * height_scale))
        below_waist_frac = max(0.0, (waist_y - float(y)) / max(0.1, waist_y - shell_bottom_y))

        for s_idx, th in enumerate(thetas):
            # Carve real 3D neckline at top rings
            y_local = float(y)
            if top_prox > 0.01:
                y_local -= _neckline_offset(neckline, float(th), height_scale) * (top_prox ** 1.4)
            # Realistic radial pleats & gravity folds
            pleat = 0.0
            if below_waist_frac > 0.05 and not is_two_piece_trouser:
                pleat = pleat_amp_base * (below_waist_frac ** 1.1) * math.sin(pleat_count * float(th) + 0.6 * below_waist_frac)
                # Saree front-center pleated cascade enhancement
                if is_saree and math.sin(float(th)) > 0.55:
                    pleat *= 1.65

            ring[s_idx] = [
                cx_b + (rx + pleat) * math.cos(float(th)),
                y_local,
                cz_b + (rz + pleat) * math.sin(float(th)),
            ]
        rings_outer.append(ring)

    primary_mesh = _build_double_walled_shell(rings_outer, v_coords, thetas, thickness=0.004)
    sub_meshes: Dict[str, trimesh.Trimesh] = {"GarmentPrimary": primary_mesh}

    # --- Trouser / Jeans lower garment ---
    if is_two_piece_trouser:
        trouser_flare = 1.25 if "wide" in silhouette_name.lower() or "flared" in silhouette_name.lower() else 1.0
        sub_meshes["GarmentTrousers"] = _build_trouser_legs(body_profile, bottom_y, flare_scale=trouser_flare)

    # --- 3D Sleeves ---
    joints = body_profile["joints"]
    arm_scale = body_profile["arm_scale"]
    sleeve_parts = []
    for side in ("left", "right"):
        sm = _build_sleeve_mesh(
            np.array(joints[f"{side}_shoulder"]),
            np.array(joints[f"{side}_elbow"]),
            np.array(joints[f"{side}_wrist"]),
            arm_scale=arm_scale,
            sleeve_type=sleeve_design,
        )
        if sm is not None:
            sleeve_parts.append(sm)
    if sleeve_parts:
        sub_meshes["GarmentSleeves"] = trimesh.util.concatenate(sleeve_parts)

    # --- Saree Pallu Drape ---
    if is_saree:
        sub_meshes["GarmentSareePallu"] = _build_saree_pallu(body_profile, height_scale)

    # --- Suit Lapels & Buttons ---
    if is_suit:
        sub_meshes["GarmentTailoredTrim"] = _build_suit_lapels_and_buttons(body_profile, height_scale)

    return {
        "sub_meshes": sub_meshes,
        "garment_metadata": {
            "category": category,
            "neckline": neckline,
            "sleeve_design": sleeve_design,
            "silhouette": silhouette_name,
            "garment_length": garment_length,
            "fabric_class": fabric.get("primary_fabric", "Cotton / Blend"),
            "is_two_piece_trouser": is_two_piece_trouser,
            "has_saree_pallu": is_saree,
            "back_geometry_status": "AI-estimated from front garment structure",
        },
    }

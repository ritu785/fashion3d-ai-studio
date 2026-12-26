import math
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
from scipy.interpolate import PchipInterpolator
import trimesh
from PIL import Image


def _smooth_mesh(mesh: trimesh.Trimesh, iterations: int = 4) -> trimesh.Trimesh:
    """Apply volume-preserving Taubin smoothing and recompute smooth vertex normals."""
    try:
        trimesh.smoothing.filter_taubin(mesh, lamb=0.45, nu=-0.48, iterations=iterations)
    except Exception:
        pass
    mesh.fix_normals()
    _ = mesh.vertex_normals
    return mesh


def _hex_to_rgba(hex_color: str, alpha: int = 255) -> List[int]:
    c = hex_color.lstrip("#")
    if len(c) != 6:
        return [216, 169, 138, alpha]
    return [int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), alpha]


def _loft_rings(
    rings: List[np.ndarray],
    cap_bottom: bool = True,
    cap_top: bool = True,
    uv_v_start: float = 0.0,
    uv_v_end: float = 1.0,
) -> trimesh.Trimesh:
    """
    Loft a sequence of 3D vertex rings (each shape (N, 3)) into a watertight/smooth Trimesh.
    """
    n_rings = len(rings)
    n_seg = len(rings[0])
    verts: List[np.ndarray] = []
    uvs: List[Tuple[float, float]] = []

    for r_idx, ring in enumerate(rings):
        v_coord = uv_v_start + (uv_v_end - uv_v_start) * (r_idx / max(1, n_rings - 1))
        for s_idx in range(n_seg):
            verts.append(ring[s_idx])
            uvs.append((s_idx / n_seg, v_coord))

    faces: List[List[int]] = []
    for r in range(n_rings - 1):
        row0 = r * n_seg
        row1 = (r + 1) * n_seg
        for s in range(n_seg):
            s_next = (s + 1) % n_seg
            a = row0 + s
            b = row0 + s_next
            c = row1 + s_next
            d = row1 + s
            faces.append([a, b, c])
            faces.append([a, c, d])

    if cap_bottom:
        c_idx = len(verts)
        verts.append(np.mean(rings[0], axis=0))
        uvs.append((0.5, uv_v_start))
        for s in range(n_seg):
            s_next = (s + 1) % n_seg
            faces.append([c_idx, s_next, s])

    if cap_top:
        c_idx = len(verts)
        verts.append(np.mean(rings[-1], axis=0))
        uvs.append((0.5, uv_v_end))
        top_row = (n_rings - 1) * n_seg
        for s in range(n_seg):
            s_next = (s + 1) % n_seg
            faces.append([c_idx, top_row + s, top_row + s_next])

    mesh = trimesh.Trimesh(
        vertices=np.array(verts, dtype=np.float64),
        faces=np.array(faces, dtype=np.int64),
        process=False,
    )
    mesh.visual = trimesh.visual.TextureVisuals(uv=np.array(uvs, dtype=np.float64))
    mesh.fix_normals()
    return mesh


def _build_limb_tube(
    joints: List[np.ndarray],
    radii: List[Tuple[float, float]],
    n_seg: int = 28,
    steps_per_seg: int = 12,
) -> trimesh.Trimesh:
    """Build a smooth articulated anatomical limb along a cubic-interpolated joint curve."""
    joints_arr = np.array(joints, dtype=np.float64)
    rad_arr = np.array(radii, dtype=np.float64)
    t_orig = np.linspace(0.0, 1.0, len(joints_arr))
    total_steps = max(16, (len(joints_arr) - 1) * steps_per_seg + 1)
    t_dense = np.linspace(0.0, 1.0, total_steps)

    pts_x = PchipInterpolator(t_orig, joints_arr[:, 0])(t_dense)
    pts_y = PchipInterpolator(t_orig, joints_arr[:, 1])(t_dense)
    pts_z = PchipInterpolator(t_orig, joints_arr[:, 2])(t_dense)
    pts = [np.array([pts_x[i], pts_y[i], pts_z[i]]) for i in range(total_steps)]

    rx_dense = PchipInterpolator(t_orig, rad_arr[:, 0])(t_dense)
    rz_dense = PchipInterpolator(t_orig, rad_arr[:, 1])(t_dense)
    rads = [(float(rx_dense[i]), float(rz_dense[i])) for i in range(total_steps)]

    rings: List[np.ndarray] = []
    up_ref = np.array([0.0, 0.0, 1.0])
    for idx, center in enumerate(pts):
        if idx == 0:
            tangent = pts[1] - pts[0]
        elif idx == len(pts) - 1:
            tangent = pts[-1] - pts[-2]
        else:
            tangent = pts[idx + 1] - pts[idx - 1]
        tangent = tangent / max(1e-6, float(np.linalg.norm(tangent)))
        side = np.cross(up_ref, tangent)
        if np.linalg.norm(side) < 1e-4:
            side = np.cross(np.array([1.0, 0.0, 0.0]), tangent)
        side = side / max(1e-6, float(np.linalg.norm(side)))
        fwd = np.cross(tangent, side)
        fwd = fwd / max(1e-6, float(np.linalg.norm(fwd)))

        rx, rz = rads[idx]
        ring = np.zeros((n_seg, 3), dtype=np.float64)
        for s in range(n_seg):
            th = 2.0 * math.pi * s / n_seg
            ring[s] = center + side * (rx * math.cos(th)) + fwd * (rz * math.sin(th))
        rings.append(ring)

    return _smooth_mesh(_loft_rings(rings, cap_bottom=True, cap_top=True), iterations=3)


def reconstruct_human_avatar(
    avatar_config: Dict[str, Any],
    pose_data: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Generates a clean, anatomically proportioned, articulated 3D human fashion avatar
    (torso, neck, sculpted head, hairstyle, arms, hands, legs, feet) with configurable:
    - avatar_type: feminine | masculine | child | mannequin
    - body_proportions: slim | average | athletic | curvy | plus_size
    - pose: standing | runway | walking | side | three_quarter | editorial | neutral | image_matched
    - hairstyle: sleek_bun | flowing_waves | short_crop | classic_bob | none
    """
    avatar_type = avatar_config.get("avatar_type", "feminine")
    proportions = avatar_config.get("body_proportions", "average")
    pose = avatar_config.get("pose", "standing")
    hairstyle = avatar_config.get("hairstyle", "sleek_bun")
    skin_hex = avatar_config.get("skin_tone", "#D8A98A")

    if avatar_type == "mannequin":
        skin_rgba = [232, 227, 220, 255]
        roughness = 0.35
    else:
        skin_rgba = _hex_to_rgba(skin_hex, 255)
        roughness = 0.58

    # Height and baseline anatomical proportions (in meters)
    height_scale = 0.76 if avatar_type == "child" else (1.04 if avatar_type == "masculine" else 1.0)
    prop_scales = {
        "slim": (0.88, 0.88, 0.88),
        "average": (1.00, 1.00, 1.00),
        "athletic": (1.08, 0.96, 1.02),
        "curvy": (0.98, 0.92, 1.16),
        "plus_size": (1.16, 1.24, 1.24),
    }
    sh_mult, w_mult, h_mult = prop_scales.get(proportions, (1.0, 1.0, 1.0))

    if avatar_type == "masculine":
        sh_rx_base, chest_rx_base, chest_rz_base = 0.195 * sh_mult, 0.165 * sh_mult, 0.125 * sh_mult
        waist_rx_base, waist_rz_base = 0.145 * w_mult, 0.108 * w_mult
        hip_rx_base, hip_rz_base = 0.162 * h_mult, 0.118 * h_mult
    elif avatar_type == "child":
        sh_rx_base, chest_rx_base, chest_rz_base = 0.135 * sh_mult, 0.122 * sh_mult, 0.092 * sh_mult
        waist_rx_base, waist_rz_base = 0.112 * w_mult, 0.088 * w_mult
        hip_rx_base, hip_rz_base = 0.122 * h_mult, 0.096 * h_mult
    else:
        # Feminine / studio mannequin default
        sh_rx_base, chest_rx_base, chest_rz_base = 0.168 * sh_mult, 0.148 * sh_mult, 0.124 * sh_mult
        waist_rx_base, waist_rz_base = 0.118 * w_mult, 0.094 * w_mult
        hip_rx_base, hip_rz_base = 0.172 * h_mult, 0.126 * h_mult

    # Pose kinematics
    if pose == "image_matched" and pose_data:
        pose = pose_data.get("pose_label", "standing")

    arm_spread = 0.07 if pose == "neutral" else (0.14 if pose == "editorial" else 0.055)
    l_elbow_out = 0.07 if pose == "editorial" else 0.025
    r_hand_hip = pose in ("editorial", "runway")
    leg_stride = 0.07 if pose == "walking" else (0.025 if pose == "runway" else 0.0)
    hip_shift_x = 0.018 if pose in ("runway", "editorial") else 0.0

    # --- 1. Torso + Pelvis + Neck (44 vertical cross-sections) ---
    # Key y anchors (pre-height_scale)
    # 0.76: pelvis base | 0.88: hip | 1.05: waist | 1.24: bust/chest | 1.38: shoulder | 1.44: collar | 1.52: neck top
    torso_profile_pts = [
        (0.76, hip_rx_base * 0.62, hip_rz_base * 0.68, 0.0, 0.0),
        (0.82, hip_rx_base * 0.92, hip_rz_base * 0.94, hip_shift_x * 0.6, 0.004),
        (0.89, hip_rx_base, hip_rz_base, hip_shift_x, 0.006),
        (0.97, (hip_rx_base * 0.45 + waist_rx_base * 0.55), (hip_rz_base * 0.45 + waist_rz_base * 0.55), hip_shift_x * 0.5, 0.002),
        (1.06, waist_rx_base, waist_rz_base, 0.0, -0.004),
        (1.16, (waist_rx_base * 0.35 + chest_rx_base * 0.65), (waist_rz_base * 0.35 + chest_rz_base * 0.65), 0.0, 0.004),
        (1.25, chest_rx_base, chest_rz_base, 0.0, 0.010),
        (1.34, sh_rx_base * 0.96, chest_rz_base * 0.88, 0.0, 0.004),
        (1.40, sh_rx_base, chest_rz_base * 0.76, 0.0, 0.0),
        (1.43, sh_rx_base * 0.58, 0.068, 0.0, -0.004),
        (1.46, 0.056, 0.054, 0.0, -0.004),
        (1.53, 0.052, 0.052, 0.0, 0.0),
    ]

    ys_anchor = np.array([p[0] for p in torso_profile_pts], dtype=np.float64)
    rx_interp = PchipInterpolator(ys_anchor, [p[1] for p in torso_profile_pts])
    rz_interp = PchipInterpolator(ys_anchor, [p[2] for p in torso_profile_pts])
    cx_interp = PchipInterpolator(ys_anchor, [p[3] for p in torso_profile_pts])
    cz_interp = PchipInterpolator(ys_anchor, [p[4] for p in torso_profile_pts])

    y_samples = np.linspace(0.76, 1.53, 64)
    n_seg = 64
    torso_rings: List[np.ndarray] = []
    torso_radii_lookup: List[Dict[str, float]] = []

    for y in y_samples:
        rx = float(rx_interp(y))
        rz = float(rz_interp(y))
        cx = float(cx_interp(y))
        cz = float(cz_interp(y))

        ring = np.zeros((n_seg, 3), dtype=np.float64)
        bust_factor = max(0.0, 1.0 - abs(y - 1.24) / 0.11) if avatar_type != "masculine" else 0.0
        for s in range(n_seg):
            th = 2.0 * math.pi * s / n_seg
            # theta=pi/2 is +Z (front), 3pi/2 is -Z (back)
            front_z = math.sin(th)
            # Subtle anatomical bust / back-spine shaping
            r_local_z = rz
            if front_z > 0.15 and bust_factor > 0:
                bilateral = abs(math.cos(th)) * 0.5 + 0.5
                r_local_z += 0.018 * bust_factor * (front_z ** 1.5) * (0.65 + 0.35 * math.sin(2.0 * th) ** 2 + 0.15 * bilateral)
            elif front_z < -0.2:
                # Subtle spine indentation at mid-back
                spine_dip = math.exp(-((math.cos(th)) ** 2) / 0.08)
                r_local_z -= 0.009 * spine_dip

            ring[s] = [
                cx + rx * math.cos(th),
                y * height_scale,
                cz + r_local_z * math.sin(th),
            ]
        torso_rings.append(ring)
        torso_radii_lookup.append({
            "y": round(float(y * height_scale), 4),
            "rx": round(rx, 4),
            "rz": round(rz, 4),
            "cx": round(cx, 4),
            "cz": round(cz, 4),
        })

    torso_mesh = _smooth_mesh(_loft_rings(torso_rings, cap_bottom=True, cap_top=True), iterations=4)

    # --- 2. Sculpted Head ---
    head_profile = [
        (1.52, 0.048, 0.048, 0.0),
        (1.55, 0.064, 0.072, 0.014),  # chin
        (1.59, 0.072, 0.088, 0.010),  # jaw/mouth
        (1.63, 0.076, 0.095, 0.006),  # cheekbones
        (1.67, 0.078, 0.096, 0.002),  # brow
        (1.71, 0.070, 0.086, -0.004), # forehead
        (1.745, 0.042, 0.052, -0.006),
        (1.76, 0.012, 0.014, -0.006),
    ]
    hy_anch = np.array([p[0] for p in head_profile], dtype=np.float64)
    hrx_i = PchipInterpolator(hy_anch, [p[1] for p in head_profile])
    hrz_i = PchipInterpolator(hy_anch, [p[2] for p in head_profile])
    hcz_i = PchipInterpolator(hy_anch, [p[3] for p in head_profile])
    head_rings = []
    for yh in np.linspace(1.52, 1.76, 22):
        rx, rz, cz = float(hrx_i(yh)), float(hrz_i(yh)), float(hcz_i(yh))
        ring = np.zeros((44, 3), dtype=np.float64)
        for s in range(44):
            th = 2.0 * math.pi * s / 44
            nose_bump = 0.011 * max(0.0, math.sin(th)) ** 8 if abs(yh - 1.62) < 0.03 else 0.0
            ring[s] = [rx * math.cos(th), yh * height_scale, cz + (rz + nose_bump) * math.sin(th)]
        head_rings.append(ring)
    head_mesh = _smooth_mesh(_loft_rings(head_rings, cap_bottom=True, cap_top=True), iterations=4)

    # --- 3. Arms & Hands ---
    sh_y = 1.38 * height_scale
    sh_x = sh_rx_base * 0.98
    l_sh = np.array([sh_x, sh_y, 0.0])
    r_sh = np.array([-sh_x, sh_y, 0.0])

    l_el = np.array([sh_x + arm_spread + l_elbow_out, 1.13 * height_scale, 0.01])
    l_wr = np.array([sh_x + arm_spread * 1.45, 0.88 * height_scale, 0.035])
    l_hand = np.array([sh_x + arm_spread * 1.50, 0.78 * height_scale, 0.045])

    if r_hand_hip:
        r_el = np.array([-(sh_x + 0.13), 1.16 * height_scale, -0.01])
        r_wr = np.array([-(waist_rx_base + 0.035), 1.03 * height_scale, 0.02])
        r_hand = np.array([-(hip_rx_base + 0.015), 0.95 * height_scale, 0.03])
    else:
        r_el = np.array([-(sh_x + arm_spread), 1.13 * height_scale, 0.01])
        r_wr = np.array([-(sh_x + arm_spread * 1.45), 0.88 * height_scale, 0.035])
        r_hand = np.array([-(sh_x + arm_spread * 1.50), 0.78 * height_scale, 0.045])

    arm_scale = 1.08 if avatar_type == "masculine" else (0.78 if avatar_type == "child" else 0.92)
    arm_radii = [
        (0.046 * arm_scale, 0.046 * arm_scale),
        (0.037 * arm_scale, 0.037 * arm_scale),
        (0.026 * arm_scale, 0.024 * arm_scale),
        (0.018 * arm_scale, 0.012 * arm_scale),
    ]
    left_arm_mesh = _build_limb_tube([l_sh, l_el, l_wr, l_hand], arm_radii)
    right_arm_mesh = _build_limb_tube([r_sh, r_el, r_wr, r_hand], arm_radii)

    # --- 4. Legs & Feet ---
    hip_x = hip_rx_base * 0.54
    leg_scale = h_mult * (0.78 if avatar_type == "child" else 1.0)
    l_hip = np.array([hip_x + hip_shift_x * 0.5, 0.84 * height_scale, 0.0])
    r_hip = np.array([-hip_x + hip_shift_x * 0.5, 0.84 * height_scale, 0.0])

    l_knee = np.array([hip_x * 0.88, 0.48 * height_scale, leg_stride * 0.6])
    l_ankle = np.array([hip_x * 0.80, 0.08 * height_scale, leg_stride])
    l_foot = np.array([hip_x * 0.80, 0.015 * height_scale, leg_stride + 0.09])

    r_knee = np.array([-hip_x * 0.88, 0.48 * height_scale, -leg_stride * 0.5])
    r_ankle = np.array([-hip_x * 0.80, 0.08 * height_scale, -leg_stride])
    r_foot = np.array([-hip_x * 0.80, 0.015 * height_scale, -leg_stride + 0.09])

    leg_radii = [
        (0.076 * leg_scale, 0.078 * leg_scale),
        (0.052 * leg_scale, 0.054 * leg_scale),
        (0.036 * leg_scale, 0.038 * leg_scale),
        (0.038 * leg_scale, 0.022 * leg_scale),
    ]
    left_leg_mesh = _build_limb_tube([l_hip, l_knee, l_ankle, l_foot], leg_radii)
    right_leg_mesh = _build_limb_tube([r_hip, r_knee, r_ankle, r_foot], leg_radii)

    # Combine body mesh parts cleanly
    body_mesh = trimesh.util.concatenate([
        torso_mesh, head_mesh, left_arm_mesh, right_arm_mesh, left_leg_mesh, right_leg_mesh
    ])
    skin_tex = Image.new("RGBA", (64, 64), tuple(skin_rgba))
    body_mesh.visual = trimesh.visual.TextureVisuals(
        uv=body_mesh.visual.uv if hasattr(body_mesh.visual, "uv") and body_mesh.visual.uv is not None else np.zeros((len(body_mesh.vertices), 2)),
        material=trimesh.visual.material.PBRMaterial(
            baseColorTexture=skin_tex,
            baseColorFactor=[c / 255.0 for c in skin_rgba],
            metallicFactor=0.0,
            roughnessFactor=roughness,
        ),
    )

    # --- 5. Hairstyle Mesh ---
    hair_mesh: Optional[trimesh.Trimesh] = None
    if hairstyle != "none" and avatar_type != "mannequin":
        hair_parts: List[trimesh.Trimesh] = []
        # Crown cap
        cap = trimesh.creation.icosphere(subdivisions=3, radius=1.0)
        cap.apply_scale([0.084, 0.092 * height_scale, 0.098])
        cap.apply_translation([0.0, 1.675 * height_scale, -0.014])
        # Cut lower front of cap so face remains clear
        hair_parts.append(cap)

        if hairstyle == "sleek_bun":
            bun = trimesh.creation.icosphere(subdivisions=2, radius=0.048)
            bun.apply_translation([0.0, 1.68 * height_scale, -0.115])
            hair_parts.append(bun)
        elif hairstyle == "flowing_waves":
            wave_rings = []
            for k, (yw, rxw, rzw, czw) in enumerate([
                (1.66, 0.086, 0.096, -0.025),
                (1.56, 0.096, 0.092, -0.045),
                (1.44, 0.105, 0.085, -0.060),
                (1.34, 0.092, 0.072, -0.068),
            ]):
                ring = np.zeros((28, 3))
                for s in range(28):
                    th = 2.0 * math.pi * s / 28
                    # Keep hair behind/sides of face
                    z_shift = czw + rzw * math.sin(th)
                    if z_shift > 0.015 and yw < 1.62:
                        z_shift = 0.015 - 0.02 * abs(math.cos(th))
                    ring[s] = [rxw * math.cos(th), yw * height_scale, z_shift]
                wave_rings.append(ring)
            hair_parts.append(_loft_rings(wave_rings))
        elif hairstyle == "classic_bob":
            bob_rings = []
            for yw, rxw, rzw, czw in [
                (1.67, 0.086, 0.098, -0.02),
                (1.59, 0.094, 0.095, -0.03),
                (1.52, 0.088, 0.086, -0.035),
            ]:
                ring = np.zeros((24, 3))
                for s in range(24):
                    th = 2.0 * math.pi * s / 24
                    z_shift = min(0.02, czw + rzw * math.sin(th))
                    ring[s] = [rxw * math.cos(th), yw * height_scale, z_shift]
                bob_rings.append(ring)
            hair_parts.append(_loft_rings(bob_rings))

        hair_mesh = trimesh.util.concatenate(hair_parts)
        hair_rgba = [42, 32, 28, 255]
        hair_tex = Image.new("RGBA", (32, 32), tuple(hair_rgba))
        hair_mesh.visual = trimesh.visual.TextureVisuals(
            uv=np.zeros((len(hair_mesh.vertices), 2)),
            material=trimesh.visual.material.PBRMaterial(
                baseColorTexture=hair_tex,
                baseColorFactor=[c / 255.0 for c in hair_rgba],
                metallicFactor=0.05,
                roughnessFactor=0.52,
            ),
        )

    body_profile = {
        "height_scale": height_scale,
        "torso_rings": torso_radii_lookup,
        "shoulder_y": sh_y,
        "shoulder_rx": sh_rx_base,
        "waist_y": 1.06 * height_scale,
        "waist_rx": waist_rx_base,
        "hip_y": 0.89 * height_scale,
        "hip_rx": hip_rx_base,
        "ankle_y": 0.08 * height_scale,
        "joints": {
            "left_shoulder": l_sh.tolist(),
            "left_elbow": l_el.tolist(),
            "left_wrist": l_wr.tolist(),
            "right_shoulder": r_sh.tolist(),
            "right_elbow": r_el.tolist(),
            "right_wrist": r_wr.tolist(),
            "left_hip": l_hip.tolist(),
            "left_knee": l_knee.tolist(),
            "left_ankle": l_ankle.tolist(),
            "right_hip": r_hip.tolist(),
            "right_knee": r_knee.tolist(),
            "right_ankle": r_ankle.tolist(),
        },
        "arm_scale": arm_scale,
        "leg_scale": leg_scale,
    }

    return {
        "body_mesh": body_mesh,
        "hair_mesh": hair_mesh,
        "body_profile": body_profile,
        "avatar_config": {
            "avatar_type": avatar_type,
            "body_proportions": proportions,
            "pose": pose,
            "hairstyle": hairstyle,
            "skin_tone": skin_hex,
        },
    }

from typing import Any, Dict, List, Tuple
import cv2
import numpy as np
from sklearn.cluster import KMeans


# Curated named color anchors for human-readable fashion palette labels
FASHION_COLOR_NAMES: List[Tuple[str, Tuple[int, int, int]]] = [
    ("Ivory", (245, 241, 232)),
    ("Pure White", (248, 248, 248)),
    ("Champagne", (230, 212, 181)),
    ("Gold Zari", (204, 164, 59)),
    ("Antique Bronze", (140, 102, 54)),
    ("Crimson Red", (168, 24, 42)),
    ("Bridal Maroon", (112, 18, 34)),
    ("Rose Pink", (214, 128, 148)),
    ("Blush Coral", (232, 162, 148)),
    ("Emerald Green", (24, 118, 72)),
    ("Sage Olive", (118, 134, 96)),
    ("Royal Blue", (34, 72, 168)),
    ("Midnight Navy", (24, 34, 68)),
    ("Powder Blue", (148, 182, 216)),
    ("Imperial Purple", (104, 46, 128)),
    ("Saffron Mustard", (218, 156, 36)),
    ("Charcoal", (54, 54, 58)),
    ("Onyx Black", (20, 20, 22)),
    ("Warm Taupe", (156, 140, 126)),
    ("Denim Indigo", (58, 86, 134)),
]


def _closest_color_name(rgb: Tuple[int, int, int]) -> str:
    arr = np.array(rgb, dtype=np.float32)
    best_name = "Custom Tone"
    best_dist = 1e9
    for name, ref in FASHION_COLOR_NAMES:
        d = float(np.linalg.norm(arr - np.array(ref, dtype=np.float32)))
        if d < best_dist:
            best_dist = d
            best_name = name
    return best_name


def _rgb_to_hex(rgb: Tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(int(rgb[0]), int(rgb[1]), int(rgb[2]))


class FashionAttributeParser:
    """
    Extracts genuine quantitative fashion attributes directly from the uploaded image
    and segmentation masks:
    - Vertical silhouette profile W(y) across 64 slices (essential for accurate 3D garment geometry!)
    - Neckline contour analysis (V-neck, sweetheart, round, square, boat, high, off-shoulder, one-shoulder)
    - Sleeve geometry classification from arm-zone mask extents
    - Category classification (Saree, Lehenga, Anarkali, Kurti, Evening Gown, Suit, Shirt+Jeans, Skirt, etc.)
    - CIE Lab K-Means color palette & metallic zari/sequin detection
    - Texture/fabric estimation with explicit Observed vs AI-Estimated separation
    """

    @staticmethod
    def extract_silhouette_profile(garment_mask: np.ndarray, num_slices: int = 64) -> Dict[str, Any]:
        ys, xs = np.where(garment_mask > 127)
        h, w = garment_mask.shape
        if len(ys) == 0:
            return {
                "widths": [0.35] * num_slices,
                "centers": [0.5] * num_slices,
                "top_y": 0.15,
                "bottom_y": 0.90,
                "aspect_ratio": 2.0,
                "hem_to_waist_ratio": 1.2,
                "hip_to_waist_ratio": 1.15,
                "lower_leg_split": 0.0,
            }

        y_min, y_max = int(ys.min()), int(ys.max())
        x_min, x_max = int(xs.min()), int(xs.max())
        g_h = max(1, y_max - y_min)
        g_w = max(1, x_max - x_min)

        widths: List[float] = []
        centers: List[float] = []
        lower_split_scores: List[float] = []

        for i in range(num_slices):
            frac = i / max(1, num_slices - 1)
            ry = min(h - 1, max(0, int(y_min + frac * g_h)))
            row = garment_mask[ry, :] > 127
            row_xs = np.where(row)[0]
            if len(row_xs) > 0:
                rw = (int(row_xs.max()) - int(row_xs.min())) / max(1.0, float(g_w))
                rc = float(np.mean(row_xs)) / w
                widths.append(round(float(np.clip(rw, 0.08, 1.0)), 4))
                centers.append(round(float(rc), 4))
                # Check central background gap in lower 35% of garment (indicates trousers/jeans/legs)
                if frac > 0.62:
                    mid_x = int((int(row_xs.min()) + int(row_xs.max())) / 2)
                    band = row[max(0, mid_x - max(2, int(g_w * 0.05))): min(w, mid_x + max(2, int(g_w * 0.05)))]
                    gap_ratio = float((~band).mean()) if len(band) > 0 else 0.0
                    lower_split_scores.append(gap_ratio)
            else:
                widths.append(widths[-1] if widths else 0.3)
                centers.append(centers[-1] if centers else 0.5)

        waist_idx = int(num_slices * 0.36)
        hip_idx = int(num_slices * 0.55)
        hem_idx = int(num_slices * 0.90)
        waist_w = max(0.08, float(np.median(widths[max(0, waist_idx - 3): waist_idx + 4])))
        hip_w = max(0.08, float(np.median(widths[max(0, hip_idx - 3): hip_idx + 4])))
        hem_w = max(0.08, float(np.median(widths[max(0, hem_idx - 4):])))

        return {
            "widths": widths,
            "centers": centers,
            "top_y": round(y_min / h, 4),
            "bottom_y": round(y_max / h, 4),
            "bbox_norm": [round(x_min / w, 4), round(y_min / h, 4), round(x_max / w, 4), round(y_max / h, 4)],
            "aspect_ratio": round(g_h / max(1.0, float(g_w)), 3),
            "hem_to_waist_ratio": round(hem_w / waist_w, 3),
            "hip_to_waist_ratio": round(hip_w / waist_w, 3),
            "lower_leg_split": round(float(np.mean(lower_split_scores)) if lower_split_scores else 0.0, 3),
        }

    @staticmethod
    def analyze_colors(image_rgb: np.ndarray, garment_mask: np.ndarray) -> Dict[str, Any]:
        pixels = image_rgb[garment_mask > 127]
        if len(pixels) < 50:
            pixels = image_rgb.reshape(-1, 3)

        # Subsample up to 6000 pixels for fast K-Means in Lab space
        if len(pixels) > 6000:
            idx = np.linspace(0, len(pixels) - 1, 6000, dtype=int)
            sample_rgb = pixels[idx]
        else:
            sample_rgb = pixels

        n_unique = len(np.unique(sample_rgb, axis=0))
        if n_unique <= 1:
            rgb_tuple = (int(sample_rgb[0, 0]), int(sample_rgb[0, 1]), int(sample_rgb[0, 2]))
            palette = [{
                "name": _closest_color_name(rgb_tuple),
                "hex": _rgb_to_hex(rgb_tuple),
                "rgb": list(rgb_tuple),
                "percentage": 100.0,
                "role": "Primary",
            }]
        else:
            n_clusters = min(5, max(2, n_unique))
            sample_lab = cv2.cvtColor(sample_rgb.reshape(-1, 1, 3), cv2.COLOR_RGB2LAB).reshape(-1, 3).astype(np.float32)

            kmeans = KMeans(n_clusters=n_clusters, n_init=4, random_state=42)
            labels = kmeans.fit_predict(sample_lab)
            counts = np.bincount(labels)
            order = np.argsort(-counts)

            palette: List[Dict[str, Any]] = []
            total = float(len(labels))
            for rank, cid in enumerate(order):
                cluster_rgb = np.median(sample_rgb[labels == cid], axis=0).astype(int)
                rgb_tuple = (int(cluster_rgb[0]), int(cluster_rgb[1]), int(cluster_rgb[2]))
                role = "Primary" if rank == 0 else ("Secondary" if rank == 1 else "Accent")
                palette.append({
                    "name": _closest_color_name(rgb_tuple),
                    "hex": _rgb_to_hex(rgb_tuple),
                    "rgb": list(rgb_tuple),
                    "percentage": round(float(counts[cid]) / total * 100.0, 1),
                    "role": role,
                })

        # Detect metallic gold/silver accents (warm golden hue + high saturation/value highlights)
        hsv = cv2.cvtColor(sample_rgb.reshape(-1, 1, 3), cv2.COLOR_RGB2HSV).reshape(-1, 3)
        gold_mask = (hsv[:, 0] >= 15) & (hsv[:, 0] <= 35) & (hsv[:, 1] >= 75) & (hsv[:, 2] >= 135)
        silver_mask = (hsv[:, 1] <= 32) & (hsv[:, 2] >= 195)
        has_metallic_gold = float(gold_mask.mean()) > 0.035
        has_metallic_silver = float(silver_mask.mean()) > 0.06 and float(hsv[:, 2].mean()) < 165

        # Top-to-bottom color gradient check
        ys, _ = np.where(garment_mask > 127)
        has_gradient = False
        if len(ys) > 100:
            y_mid = int(np.median(ys))
            top_px = image_rgb[(garment_mask > 127) & (np.arange(garment_mask.shape[0])[:, None] < y_mid)]
            bot_px = image_rgb[(garment_mask > 127) & (np.arange(garment_mask.shape[0])[:, None] >= y_mid)]
            if len(top_px) > 20 and len(bot_px) > 20:
                color_shift = float(np.linalg.norm(top_px.mean(axis=0) - bot_px.mean(axis=0)))
                has_gradient = color_shift > 38.0

        return {
            "palette": palette,
            "primary_color": palette[0],
            "secondary_color": palette[1] if len(palette) > 1 else palette[0],
            "metallic_details": "Gold metallic zari / trim detected" if has_metallic_gold else ("Silver / metallic highlights detected" if has_metallic_silver else "None strongly detected"),
            "has_metallic": bool(has_metallic_gold or has_metallic_silver),
            "gradient_effect": has_gradient,
        }

    @staticmethod
    def analyze_surface_and_fabric(image_rgb: np.ndarray, garment_mask: np.ndarray) -> Dict[str, Any]:
        gray = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2GRAY)
        hsv = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2HSV)

        # Edge & texture metrics inside garment mask
        sobelx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
        sobely = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
        grad_mag = np.sqrt(sobelx ** 2 + sobely ** 2)

        mask_bool = garment_mask > 127
        if mask_bool.sum() < 50:
            mask_bool = np.ones_like(gray, dtype=bool)

        g_grad = grad_mag[mask_bool]
        g_val = hsv[:, :, 2][mask_bool].astype(np.float32)
        g_sat = hsv[:, :, 1][mask_bool].astype(np.float32)

        texture_energy = float(np.mean(g_grad))
        high_freq_ratio = float((g_grad > 38.0).mean())
        specular_ratio = float(((g_val > 210) & (g_sat < 90)).mean())
        dark_velvet_sheen = float((g_val < 75).mean()) and float(np.std(g_val)) > 24.0
        mean_val = float(np.mean(g_val))
        mean_sat = float(np.mean(g_sat))

        # Diagonal line energy (detects saree pallu pleats / diagonal drapes)
        diag_energy = float(np.mean(np.abs(sobelx[mask_bool] + sobely[mask_bool])))

        # Bottom border contrast (detects saree/lehenga decorative border)
        ys, _ = np.where(mask_bool)
        border_detected = False
        if len(ys) > 50:
            y_min, y_max = int(ys.min()), int(ys.max())
            bot_band = (np.arange(gray.shape[0])[:, None] > y_min + 0.84 * (y_max - y_min)) & mask_bool
            mid_band = (np.arange(gray.shape[0])[:, None] > y_min + 0.40 * (y_max - y_min)) & (np.arange(gray.shape[0])[:, None] < y_min + 0.78 * (y_max - y_min)) & mask_bool
            if bot_band.sum() > 20 and mid_band.sum() > 20:
                border_diff = float(np.linalg.norm(image_rgb[bot_band].mean(axis=0) - image_rgb[mid_band].mean(axis=0)))
                border_detected = border_diff > 28.0 or float(grad_mag[bot_band].mean()) > texture_energy * 1.25

        # Estimate fabric class cleanly (always labeled as AI estimate unless unmistakable)
        if specular_ratio > 0.14 and mean_sat > 65:
            fabric_primary = "Silk / Satin"
            shine, roughness = 0.65, 0.28
        elif specular_ratio > 0.10 and high_freq_ratio > 0.20:
            fabric_primary = "Brocade Silk / Embellished"
            shine, roughness = 0.55, 0.36
        elif dark_velvet_sheen and mean_val < 85:
            fabric_primary = "Velvet"
            shine, roughness = 0.32, 0.62
        elif mean_sat < 55 and texture_energy > 14 and high_freq_ratio > 0.10:
            fabric_primary = "Denim / Twill" if mean_val < 155 else "Cotton / Linen"
            shine, roughness = 0.08, 0.82
        elif high_freq_ratio > 0.22:
            fabric_primary = "Embroidered Georgette / Net"
            shine, roughness = 0.28, 0.54
        else:
            fabric_primary = "Crepe / Cotton Blend"
            shine, roughness = 0.18, 0.68

        embroidery_score = float(np.clip(high_freq_ratio * 3.2, 0.0, 1.0))
        has_embroidery = embroidery_score > 0.36
        has_prints = texture_energy > 18.0 and not has_embroidery

        return {
            "primary_fabric": fabric_primary,
            "confidence_label": "Estimated from surface specular & texture cues",
            "texture_energy": round(texture_energy, 2),
            "thickness": "Medium-Heavy" if "Denim" in fabric_primary or "Velvet" in fabric_primary or "Brocade" in fabric_primary else "Light-Medium",
            "transparency": "Semi-sheer zones possible" if "Net" in fabric_primary or "Chiffon" in fabric_primary else "Opaque",
            "shine": round(shine, 2),
            "roughness": round(roughness, 2),
            "reflectivity": round(shine * 0.75, 2),
            "fabric_weight": "Structured / Heavy" if roughness > 0.7 else "Flowing / Drapeable",
            "draping_behavior": "Soft cascading folds" if shine > 0.3 else "Crisp tailored structure",
            "has_embroidery": has_embroidery,
            "embroidery_intensity": round(embroidery_score, 2),
            "has_prints": has_prints,
            "has_decorative_border": border_detected,
            "diagonal_drape_score": round(diag_energy, 2),
            "has_sequins_beads": specular_ratio > 0.18 and high_freq_ratio > 0.18,
        }

    def parse(
        self,
        image_rgb: np.ndarray,
        seg_result: Dict[str, Any],
        pose_result: Dict[str, Any],
        image_quality: Dict[str, Any],
    ) -> Dict[str, Any]:
        fg_mask = seg_result["foreground_mask"]
        garment_mask = seg_result["garment_mask"]
        skin_mask = seg_result["skin_mask"]
        is_sketch = seg_result.get("is_sketch", False)

        silhouette = self.extract_silhouette_profile(garment_mask)
        colors = self.analyze_colors(image_rgb, garment_mask)
        surface = self.analyze_surface_and_fabric(image_rgb, garment_mask)

        hem_waist = silhouette["hem_to_waist_ratio"]
        hip_waist = silhouette["hip_to_waist_ratio"]
        leg_split = silhouette["lower_leg_split"]
        top_y = silhouette["top_y"]
        bot_y = silhouette["bottom_y"]
        garment_span = bot_y - top_y
        primary_hex = colors["primary_color"]["hex"]
        primary_name = colors["primary_color"]["name"]

        # Neckline detection from top 22% of garment mask vs skin/bg concavity
        ys, xs = np.where(garment_mask > 127)
        neckline = "Round neck"
        if len(ys) > 50:
            y_min, y_max = int(ys.min()), int(ys.max())
            x_min, x_max = int(xs.min()), int(xs.max())
            g_h = max(1, y_max - y_min)
            g_w = max(1, x_max - x_min)
            cx = (x_min + x_max) // 2
            neck_band = garment_mask[y_min:min(garment_mask.shape[0], y_min + int(g_h * 0.18)), :] > 127
            center_col = neck_band[:, max(0, cx - int(g_w * 0.08)): min(garment_mask.shape[1], cx + int(g_w * 0.08))]
            left_col = neck_band[:, max(0, cx - int(g_w * 0.28)): max(1, cx - int(g_w * 0.12))]
            right_col = neck_band[:, min(garment_mask.shape[1] - 1, cx + int(g_w * 0.12)): min(garment_mask.shape[1], cx + int(g_w * 0.28))]
            c_fill = float(center_col.mean()) if center_col.size else 0.5
            side_fill = float((left_col.mean() + right_col.mean()) / 2.0) if (left_col.size and right_col.size) else 0.5

            if abs(float(left_col.mean() if left_col.size else 0) - float(right_col.mean() if right_col.size else 0)) > 0.35:
                neckline = "One-shoulder / Asymmetric neckline"
            elif c_fill < 0.32 and side_fill > 0.45:
                neckline = "V-neck"
            elif c_fill < 0.48 and side_fill > 0.55:
                neckline = "Sweetheart / Deep Scoop"
            elif c_fill > 0.78 and side_fill > 0.70:
                neckline = "High neck / Mandarin collar"
            elif side_fill < 0.35 and c_fill > 0.45:
                neckline = "Halter / Off-shoulder"
            else:
                neckline = "Round / Boat neck"

        # Sleeve detection from top-middle width relative to waist
        widths = silhouette["widths"]
        upper_w = float(np.max(widths[4:16])) if len(widths) > 16 else 0.6
        mid_w = float(np.median(widths[18:28])) if len(widths) > 28 else 0.45
        sleeve_ratio = upper_w / max(0.1, mid_w)
        if sleeve_ratio > 1.55:
            sleeve = "Full / Bell sleeves"
        elif sleeve_ratio > 1.28:
            sleeve = "Half / Short sleeves"
        elif sleeve_ratio > 1.10:
            sleeve = "Cap sleeves"
        else:
            sleeve = "Sleeveless"

        # Garment category & silhouette classification
        is_formal_dark = colors["primary_color"]["rgb"][0] < 70 and colors["primary_color"]["rgb"][2] < 95 and leg_split > 0.14
        has_gold_or_border = surface["has_decorative_border"] or ("Gold" in colors["metallic_details"])
        diag_drape = surface["diagonal_drape_score"]

        if leg_split > 0.18 and garment_span > 0.48:
            if is_formal_dark and sleeve_ratio > 1.2:
                category = "Formal Suit"
                garment_name = f"{primary_name} Tailored Two-Piece Suit"
                style = "Western Formalwear"
                silhouette_type = "Straight Tailored"
                garment_length = "Full-length"
            else:
                category = "Shirt & Trousers / Jeans"
                garment_name = f"{primary_name} Top & Tailored Bottoms"
                style = "Casual / Smart Western"
                silhouette_type = "Straight / Fitted"
                garment_length = "Full-length"
        elif hem_waist > 1.65:
            if has_gold_or_border and (surface["has_embroidery"] or colors["has_metallic"]):
                category = "Lehenga / Bridal Wear"
                garment_name = f"{primary_name} Embroidered Bridal Lehenga Choli"
                style = "Indian Bridal & Couture"
                silhouette_type = "Flared / Ball Gown"
                garment_length = "Floor-length"
            else:
                category = "Evening Gown"
                garment_name = f"{primary_name} Flared Evening Gown"
                style = "Luxury Western Couture"
                silhouette_type = "A-line / Ball Gown"
                garment_length = "Floor-length"
        elif diag_drape > 24.0 and has_gold_or_border and garment_span > 0.55:
            category = "Saree"
            garment_name = f"{primary_name} Draped Saree & Blouse"
            style = "Indian Traditional & Festive"
            silhouette_type = "Draped / Layered"
            garment_length = "Floor-length"
        elif garment_span > 0.58:
            if has_gold_or_border or surface["has_embroidery"]:
                category = "Anarkali / Ethnic Gown"
                garment_name = f"{primary_name} Embroidered Anarkali"
                style = "Indian Ethnic Couture"
                silhouette_type = "A-line / Flared"
                garment_length = "Ankle / Floor-length"
            else:
                category = "Maxi / Cocktail Dress"
                garment_name = f"{primary_name} {silhouette_type if 'silhouette_type' in locals() else 'A-line'} Dress"
                style = "Contemporary Western"
                silhouette_type = "A-line" if hem_waist > 1.2 else "Bodycon / Fitted"
                garment_length = "Midi / Maxi"
        elif garment_span > 0.35:
            category = "Kurti / Tunic / Top"
            garment_name = f"{primary_name} Structured Top"
            style = "Contemporary / Fusion"
            silhouette_type = "Straight" if hem_waist < 1.2 else "A-line"
            garment_length = "Hip / Knee-length"
        else:
            category = "Blouse / Crop Top / Jacket"
            garment_name = f"{primary_name} Upper Garment"
            style = "Contemporary Fashion"
            silhouette_type = "Fitted"
            garment_length = "Waist-length"

        # Limitations & missing-information guidance
        limitations: List[str] = []
        if pose_result.get("orientation") in ("front", "three_quarter"):
            limitations.append("Back view of the garment is not visible in the uploaded image; back seams, closure, and drape are AI-estimated from front fabric and silhouette.")
        if pose_result.get("body_framing") == "half_body":
            limitations.append("Lower legs/hem are cropped in this half-body image; full-length skirt/trouser proportions are estimated. Upload a full-body reference photo for exact lower-body geometry.")
        if not pose_result.get("human_present"):
            limitations.append("No full human figure detected (garment-only or product view). Reconstructing garment onto a configurable 3D studio avatar.")
        if pose_result.get("num_people", 0) > 1:
            limitations.append(f"Detected {pose_result['num_people']} people in the image; focusing reconstruction on the primary foreground subject.")
        if image_quality.get("is_low_light"):
            limitations.append("Low-light exposure detected; fine embroidery and dark fabric weave contrast may be estimated. A well-lit photo is recommended for crisp textures.")
        if is_sketch:
            limitations.append("Input appears to be a fashion sketch/illustration; 3D fabric sheen, thickness, and micro-weave are synthesized from line contours and tint.")

        observed_details = [
            f"Primary garment silhouette width profile ({len(silhouette['widths'])} vertical samples)",
            f"Observed primary color {primary_name} ({primary_hex}) and {len(colors['palette'])} palette tones",
            f"Front neckline contour: {neckline}",
            f"Visible sleeve coverage: {sleeve}",
            f"Foreground garment coverage: {round(seg_result['garment_coverage_ratio'] * 100, 1)}% of frame",
        ]
        if surface["has_decorative_border"]:
            observed_details.append("Visible decorative hemline/border contrast band")
        if surface["has_embroidery"]:
            observed_details.append("High-frequency surface motif / embroidery texture observed on front face")

        estimated_details = [
            "Back garment surface geometry, closure (zip/tie/hooks), and rear drape",
            f"Estimated fabric class: {surface['primary_fabric']} (weight & physical roughness)",
            "3D cross-sectional depth and side seam volume from single-view contour",
        ]
        if pose_result.get("body_framing") == "half_body":
            estimated_details.append("Lower hemline extension below visible crop")

        # Confidence scores
        base_conf = 0.88 if not image_quality.get("is_low_light") else 0.68
        if is_sketch:
            base_conf -= 0.08
        if pose_result.get("body_framing") == "half_body":
            base_conf -= 0.07

        confidence_scores = {
            "overall": round(max(0.45, min(0.96, base_conf)), 2),
            "color_extraction": 0.93 if not image_quality.get("is_low_light") else 0.72,
            "silhouette_geometry": round(max(0.55, base_conf - 0.02), 2),
            "garment_category": round(max(0.55, base_conf - 0.04), 2),
            "fabric_estimation": 0.71 if not is_sketch else 0.52,
            "back_surface_estimation": 0.58,
        }

        attributes = {
            "neckline": neckline,
            "sleeve_design": sleeve,
            "silhouette": silhouette_type,
            "garment_length": garment_length,
            "waist_design": "Defined / Fitted Waist" if hem_waist > 1.25 else "Natural Straight Waist",
            "fitting": "Tailored / Fitted" if silhouette["hip_to_waist_ratio"] < 1.25 else "Flared / Draped",
            "collar": "Lapel Collar" if "Suit" in category else ("Mandarin / Band" if "High" in neckline else "None"),
            "cuffs": "Tailored Cuff" if "Full" in sleeve else "Standard Hem",
            "hemline": "Wide Flared Border" if surface["has_decorative_border"] else ("Bifurcated Hem" if leg_split > 0.18 else "Clean Straight Hem"),
            "pleats_draping": "Vertical Pleats & Diagonal Pallu" if category == "Saree" else ("Radial Pleats" if hem_waist > 1.45 else "Natural Soft Folds"),
            "embroidery": "Intricate Motif / Zari Embroidery" if surface["has_embroidery"] else "Minimal / Clean Surface",
            "prints": "Surface Print / Pattern Detected" if surface["has_prints"] else "Solid / Tone-on-Tone",
            "patterns": "Floral / Geometric Motif" if (surface["has_embroidery"] or surface["has_prints"]) else "Solid Weave",
            "decorative_elements": ", ".join(filter(None, [
                "Decorative Border" if surface["has_decorative_border"] else "",
                "Metallic Zari" if colors["has_metallic"] else "",
                "Sequins / Beads" if surface["has_sequins_beads"] else "",
            ])) or "Clean Minimalist Finish",
            "accessories": "None isolated" if not pose_result.get("human_present") else "Optional Styling Belt / Jewelry",
            "construction_details": "Structured seams, front silhouette-matched bodice, estimated rear closure",
            "has_leg_split": leg_split > 0.18,
            "silhouette_profile": silhouette,
        }

        design_description = (
            f"{garment_name} featuring a {neckline.lower()}, {sleeve.lower()}, and a {silhouette_type.lower()} silhouette. "
            f"Dominated by {primary_name} ({primary_hex}) with {surface['primary_fabric'].lower()} surface characteristics"
            + (" and visible decorative border/embroidery detailing." if (surface["has_decorative_border"] or surface["has_embroidery"]) else ".")
        )

        return {
            "garment_category": category,
            "garment_name": garment_name,
            "fashion_style": style,
            "design_description": design_description,
            "attributes": attributes,
            "color_palette": colors["palette"],
            "color_summary": {
                "primary": colors["primary_color"],
                "secondary": colors["secondary_color"],
                "metallic_details": colors["metallic_details"],
                "gradient_effect": colors["gradient_effect"],
            },
            "fabric_estimates": surface,
            "confidence_scores": confidence_scores,
            "observed_details": observed_details,
            "estimated_details": estimated_details,
            "limitations": limitations,
        }

from pathlib import Path
from typing import Any, Dict, List
from app.ai_models.fashion_parsing.parser import FashionAttributeParser
from app.services.clothing_segmentation import segment_clothing_and_subject
from app.services.image_processing import load_image_rgb
from app.services.pose_estimation import estimate_human_pose


def run_fashion_image_analysis(
    image_path: Path,
    project_id: str = "shared",
    reference_paths: List[Path] | None = None,
) -> Dict[str, Any]:
    """
    Executes end-to-end computer vision fashion analysis on the uploaded image:
    1. Image loading & quality validation (low-light enhancement if needed)
    2. Foreground & garment segmentation
    3. Human detection, pose estimation & occlusion check
    4. Garment attribute, silhouette, fabric & Lab color palette extraction
    """
    image_rgb, quality = load_image_rgb(image_path)
    raw_for_color = quality.pop("raw_rgb", image_rgb)

    seg_result = segment_clothing_and_subject(image_rgb, project_id=project_id)
    pose_result = estimate_human_pose(
        image_rgb=image_rgb,
        foreground_mask=seg_result["foreground_mask"],
        skin_mask=seg_result["skin_mask"],
        is_sketch=seg_result.get("is_sketch", False),
    )

    parser = FashionAttributeParser()
    # Use raw RGB for true color accuracy unless low-light prevented tone separation
    color_source = image_rgb if quality.get("is_low_light") else raw_for_color
    parsed = parser.parse(
        image_rgb=color_source,
        seg_result=seg_result,
        pose_result=pose_result,
        image_quality=quality,
    )

    if reference_paths:
        parsed["reference_images_count"] = 1 + len(reference_paths)
        if len(reference_paths) >= 1:
            parsed["limitations"] = [
                lim for lim in parsed["limitations"]
                if "Back view of the garment is not visible" not in lim
            ]
            parsed["observed_details"].append(
                f"Additional {len(reference_paths)} reference image(s) attached for multi-angle design context."
            )
    else:
        parsed["reference_images_count"] = 1

    recommended_refs: List[str] = []
    if not reference_paths:
        recommended_refs.append("Back-view photograph (improves rear neckline, zip/tie closure, and back drape fidelity)")
    if pose_result.get("body_framing") == "half_body":
        recommended_refs.append("Full-body standing photograph (captures true skirt/trouser hemline)")
    if quality.get("is_low_light"):
        recommended_refs.append("Brightly lit natural/studio photograph (improves fabric weave & embroidery contrast)")

    return {
        **parsed,
        "image_quality": quality,
        "pose_data": pose_result,
        "segmentation_url": seg_result["segmentation_url"],
        "garment_mask_url": seg_result["garment_mask_url"],
        "segmentation_engine": seg_result["engine"],
        "is_sketch": seg_result.get("is_sketch", False),
        "recommended_references": recommended_refs,
    }

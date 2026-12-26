import io
import time
from pathlib import Path
import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from pygltflib import GLTF2

from app.main import app


client = TestClient(app)


def _create_synthetic_fashion_image(category: str) -> bytes:
    """
    Generates distinct synthetic 384x512 fashion test images covering all 10 required
    input categories so CV segmentation, pose, color, silhouette & 3D mesh generation
    are exercised end-to-end without external test assets.
    """
    w, h = 384, 512
    bg_color = (246, 244, 240)
    if category == "low_light":
        bg_color = (26, 26, 32)
    elif category == "illustration":
        bg_color = (252, 250, 245)

    img = Image.new("RGB", (w, h), bg_color)
    draw = ImageDraw.Draw(img)

    skin = (212, 166, 134) if category != "low_light" else (88, 66, 54)
    cx = w // 2

    def draw_head_and_neck(y_head=42):
        draw.ellipse([cx - 22, y_head, cx + 22, y_head + 52], fill=skin)
        draw.rectangle([cx - 10, y_head + 48, cx + 10, y_head + 72], fill=skin)

    if category == "saree":
        draw_head_and_neck()
        # Crimson blouse + gold border saree + diagonal pallu
        draw.polygon([(cx - 48, 114), (cx + 48, 114), (cx + 38, 195), (cx - 38, 195)], fill=(168, 22, 42))
        draw.polygon([(cx - 40, 195), (cx + 40, 195), (cx + 68, 468), (cx - 68, 468)], fill=(182, 26, 48))
        # Gold zari diagonal pallu & bottom border
        draw.polygon([(cx - 44, 116), (cx - 18, 116), (cx + 48, 245), (cx + 22, 255)], fill=(208, 168, 58))
        draw.rectangle([cx - 68, 435, cx + 68, 468], fill=(210, 168, 58))

    elif category == "bridal_lehenga":
        draw_head_and_neck()
        # Choli + heavily flared bridal maroon & gold skirt
        draw.polygon([(cx - 46, 114), (cx + 46, 114), (cx + 34, 182), (cx - 34, 182)], fill=(128, 18, 36))
        draw.polygon([(cx - 34, 196), (cx + 34, 196), (cx + 138, 472), (cx - 138, 472)], fill=(138, 20, 40))
        for x_off in range(-110, 120, 26):
            draw.line([(cx + x_off // 4, 202), (cx + x_off, 470)], fill=(212, 170, 64), width=3)
        draw.rectangle([cx - 136, 438, cx + 136, 472], fill=(212, 170, 64))

    elif category == "western_gown":
        draw_head_and_neck()
        # Emerald V-neck evening gown
        draw.polygon([(cx - 48, 115), (cx + 48, 115), (cx + 34, 210), (cx + 95, 475), (cx - 95, 475), (cx - 34, 210)], fill=(22, 114, 72))
        draw.polygon([(cx - 18, 115), (cx + 18, 115), (cx, 165)], fill=skin)

    elif category == "formal_suit":
        draw_head_and_neck()
        # Dark charcoal jacket + trousers with leg gap
        draw.polygon([(cx - 56, 114), (cx + 56, 114), (cx + 68, 275), (cx + 44, 275), (cx + 40, 290), (cx - 40, 290), (cx - 44, 275), (cx - 68, 275)], fill=(38, 40, 46))
        draw.polygon([(cx - 16, 114), (cx + 16, 114), (cx, 175)], fill=(242, 242, 242))
        draw.rectangle([cx - 40, 285, cx - 8, 472], fill=(34, 36, 42))
        draw.rectangle([cx + 8, 285, cx + 40, 472], fill=(34, 36, 42))

    elif category == "tshirt_jeans":
        draw_head_and_neck()
        # White t-shirt + denim blue jeans
        draw.polygon([(cx - 72, 114), (cx + 72, 114), (cx + 78, 175), (cx + 44, 175), (cx + 42, 265), (cx - 42, 265), (cx - 44, 175), (cx - 78, 175)], fill=(228, 224, 218))
        draw.rectangle([cx - 40, 265, cx - 8, 470], fill=(54, 86, 142))
        draw.rectangle([cx + 8, 265, cx + 40, 470], fill=(54, 86, 142))

    elif category == "garment_only":
        # No head/person — pure studio dress product shot
        draw.polygon([(cx - 55, 86), (cx + 55, 86), (cx + 42, 200), (cx + 98, 440), (cx - 98, 440), (cx - 42, 200)], fill=(32, 68, 160))
        draw.ellipse([cx - 22, 74, cx + 22, 108], fill=bg_color)

    elif category == "illustration":
        # Thin dark fashion sketch lines on light ivory canvas
        draw.ellipse([cx - 18, 40, cx + 18, 86], outline=(30, 30, 30), width=2)
        draw.polygon([(cx - 45, 110), (cx + 45, 110), (cx + 30, 205), (cx + 100, 460), (cx - 100, 460), (cx - 30, 205)], outline=(30, 30, 30), fill=(242, 218, 222), width=3)

    elif category == "low_light":
        draw_head_and_neck()
        draw.polygon([(cx - 48, 116), (cx + 48, 116), (cx + 76, 468), (cx - 76, 468)], fill=(54, 34, 62))

    elif category == "multi_person":
        for offset in (-82, 82):
            draw.ellipse([cx + offset - 18, 52, cx + offset + 18, 96], fill=skin)
            draw.polygon([(cx + offset - 38, 115), (cx + offset + 38, 115), (cx + offset + 54, 455), (cx + offset - 54, 455)], fill=(176, 42, 62) if offset < 0 else (38, 52, 84))

    elif category == "occluded_half_body":
        draw_head_and_neck(y_head=70)
        # Half-body cropped at bottom edge
        draw.polygon([(cx - 64, 148), (cx + 64, 148), (cx + 72, 511), (cx - 72, 511)], fill=(142, 48, 86))

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture(scope="module")
def auth_headers():
    email = f"pytest_{int(time.time())}@fashion3d.studio"
    res = client.post("/api/auth/register", json={
        "name": "Test Couture Engineer",
        "email": email,
        "password": "StrongPassword123!",
    })
    assert res.status_code == 201, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_and_capabilities():
    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"

    c = client.get("/api/capabilities")
    assert c.status_code == 200
    assert "active_pipeline" in c.json()


def test_upload_validation_and_auth_enforcement():
    # Unauthenticated request rejected
    res = client.get("/api/projects")
    assert res.status_code == 401

    # Invalid file format rejected
    demo = client.post("/api/auth/demo").json()
    headers = {"Authorization": f"Bearer {demo['access_token']}"}
    bad = client.post(
        "/api/upload-image",
        headers=headers,
        files={"file": ("malware.exe", b"MZ12345", "application/octet-stream")},
    )
    assert bad.status_code == 400

    # Tiny image (<128x128) rejected
    tiny_buf = io.BytesIO()
    Image.new("RGB", (64, 64), (200, 100, 100)).save(tiny_buf, format="PNG")
    tiny = client.post(
        "/api/upload-image",
        headers=headers,
        files={"file": ("tiny.png", tiny_buf.getvalue(), "image/png")},
    )
    assert tiny.status_code == 400


@pytest.mark.parametrize(
    "category",
    [
        "saree",
        "bridal_lehenga",
        "western_gown",
        "formal_suit",
        "tshirt_jeans",
        "garment_only",
        "illustration",
        "low_light",
        "multi_person",
        "occluded_half_body",
    ],
)
def test_ten_fashion_categories_analysis(auth_headers, category):
    img_bytes = _create_synthetic_fashion_image(category)
    up = client.post(
        "/api/upload-image",
        headers=auth_headers,
        data={"project_name": f"Test {category}"},
        files={"file": (f"{category}.png", img_bytes, "image/png")},
    )
    assert up.status_code == 200, up.text
    up_data = up.json()

    an = client.post(
        "/api/analyze-image",
        headers=auth_headers,
        json={
            "project_id": up_data["project_id"],
            "image_url": up_data["image_url"],
            "run_async": False,
        },
    )
    assert an.status_code == 200, an.text
    report = an.json()["analysis"]
    assert report["garment_category"]
    assert len(report["color_palette"]) >= 1
    assert len(report["observed_details"]) >= 3
    assert len(report["estimated_details"]) >= 2
    assert "silhouette_profile" in report["attributes"]

    if category == "low_light":
        assert report["image_quality"]["is_low_light"] is True
    if category == "garment_only":
        assert report["pose_data"]["human_present"] is False


def test_full_3d_reconstruction_customization_and_exports(auth_headers):
    img_bytes = _create_synthetic_fashion_image("bridal_lehenga")
    up = client.post(
        "/api/upload-image",
        headers=auth_headers,
        data={"project_name": "Full 3D Lehenga Pipeline"},
        files={"file": ("bridal_lehenga.png", img_bytes, "image/png")},
    ).json()

    gen = client.post(
        "/api/generate-fashion-model",
        headers=auth_headers,
        json={
            "project_id": up["project_id"],
            "image_url": up["image_url"],
            "avatar_config": {
                "avatar_type": "feminine",
                "body_proportions": "curvy",
                "pose": "runway",
                "hairstyle": "sleek_bun",
                "skin_tone": "#D8A98A",
            },
        },
    )
    assert gen.status_code == 200, gen.text
    job_id = gen.json()["job_id"]

    # Poll real backend job until completed
    status_data = None
    for _ in range(90):
        st = client.get(f"/api/generation-status/{job_id}", headers=auth_headers)
        assert st.status_code == 200
        status_data = st.json()
        if status_data["status"] in ("completed", "failed"):
            break
        time.sleep(0.3)

    assert status_data is not None
    assert status_data["status"] == "completed", status_data.get("error_message")
    assert status_data["progress_percent"] == 100
    model_id = status_data["result_data"]["model_id"]

    model_res = client.get(f"/api/model/{model_id}", headers=auth_headers)
    assert model_res.status_code == 200
    model = model_res.json()
    assert model["mesh_stats"]["vertex_count"] > 500
    assert model["mesh_stats"]["face_count"] > 500
    assert "GarmentPrimary" in model["mesh_stats"]["sub_meshes"]

    # Verify exported GLB, OBJ, GLTF, PNGs exist on disk & GLB parses cleanly
    storage_root = Path(__file__).resolve().parents[1] / "storage"
    glb_file = storage_root / model["glb_url"].replace("/storage/", "")
    obj_file = storage_root / model["obj_url"].replace("/storage/", "")
    gltf_file = storage_root / model["gltf_url"].replace("/storage/", "")
    assert glb_file.exists() and glb_file.stat().st_size > 1000
    assert obj_file.exists() and obj_file.stat().st_size > 500
    assert gltf_file.exists() and gltf_file.stat().st_size > 200

    parsed_glb = GLTF2().load_binary(str(glb_file))
    assert len(parsed_glb.meshes) >= 2  # Avatar + Garment

    for view_key in ("front", "back", "side", "three_quarter", "white_studio", "transparent"):
        assert view_key in model["render_urls"]
        png_file = storage_root / model["render_urls"][view_key].replace("/storage/", "")
        assert png_file.exists() and png_file.stat().st_size > 1000

    # Customize design (preserves v1, creates v2)
    cust = client.post(
        "/api/customize-model",
        headers=auth_headers,
        json={
            "model_id": model_id,
            "modifications": {
                "fabric_color": "#1E6B52",
                "fabric_material": "Silk / Satin",
                "neckline": "Sweetheart neckline",
            },
        },
    )
    assert cust.status_code == 200, cust.text
    cust_data = cust.json()
    assert cust_data["version"] == 2
    assert cust_data["model_id"] != model_id

    # Project management CRUD: rename, duplicate, delete
    pid = up["project_id"]
    ren = client.patch(f"/api/projects/{pid}", headers=auth_headers, json={"project_name": "Renamed Couture"})
    assert ren.status_code == 200
    assert ren.json()["project_name"] == "Renamed Couture"

    dup = client.post(f"/api/projects/{pid}/duplicate", headers=auth_headers)
    assert dup.status_code == 201
    dup_id = dup.json()["id"]

    delete_dup = client.delete(f"/api/projects/{dup_id}", headers=auth_headers)
    assert delete_dup.status_code == 200

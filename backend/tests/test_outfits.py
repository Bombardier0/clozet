import io

from PIL import Image

from app.models import Garment
from app.stock_models import STOCK_MODELS, VIEWS, draw_placeholder, view_transform


def upload(client, jpeg_bytes, filename="red_t-shirt.jpg"):
    r = client.post("/api/garments", files={"file": (filename, jpeg_bytes, "image/jpeg")})
    assert r.status_code == 201, r.text
    return r.json()


def test_models_library(client):
    data = client.get("/api/models").json()
    assert {c["id"] for c in data["categories"]} >= {"top", "bottom", "shoes"}
    assert len(data["models"]) == len(STOCK_MODELS) >= 3
    model = data["models"][0]
    assert [v["id"] for v in model["views"]] == ["front", "left", "back", "right"]
    for view in model["views"]:
        r = client.get(view["image_url"])
        assert r.status_code == 200
        assert r.headers["content-type"] == "image/png"
        for box in view["anchors"].values():
            assert 0 <= box["x"] and box["x"] + box["w"] <= 1
            assert 0 <= box["y"] and box["y"] + box["h"] <= 1


def test_view_transform():
    assert view_transform(0) == {"scale_x": 1.0, "mirror": False}
    assert view_transform(180) == {"scale_x": 1.0, "mirror": True}
    assert view_transform(90)["scale_x"] < 1
    # In-between angles work too, for a future smooth turn.
    assert 0.55 <= view_transform(45)["scale_x"] < 1


def test_placeholders_draw_every_view():
    for view in VIEWS:
        image = draw_placeholder(STOCK_MODELS[0], view.id)
        assert image.mode == "RGBA"
        assert image.getchannel("A").getbbox() is not None


def test_category_guess_and_update(client, jpeg_bytes):
    assert upload(client, jpeg_bytes, "blue_jeans.jpg")["category"] == "bottom"
    assert upload(client, jpeg_bytes, "short-sleeve shirt.jpg")["category"] == "top"
    g = upload(client, jpeg_bytes, "IMG_0001.jpg")
    assert g["category"] == "top"

    r = client.patch(f"/api/garments/{g['id']}", json={"category": "outerwear"})
    assert r.status_code == 200
    assert r.json()["category"] == "outerwear"
    assert r.json()["name"] == g["name"]
    assert client.patch(f"/api/garments/{g['id']}", json={"category": "hat"}).status_code == 422


def test_outfit_crud(client, jpeg_bytes):
    top = upload(client, jpeg_bytes)
    jeans = upload(client, jpeg_bytes, "jeans.jpg")

    r = client.post(
        "/api/outfits",
        json={"name": " Friday ", "model_id": "ava", "garment_ids": [jeans["id"], top["id"]]},
    )
    assert r.status_code == 201, r.text
    outfit = r.json()
    assert outfit["name"] == "Friday"
    assert outfit["garment_ids"] == [jeans["id"], top["id"]]

    r = client.patch(f"/api/outfits/{outfit['id']}", json={"model_id": "kai"})
    assert r.json()["model_id"] == "kai"
    assert outfit["id"] in [o["id"] for o in client.get("/api/outfits").json()]

    # Deleting a garment takes it out of the outfit.
    client.delete(f"/api/garments/{top['id']}")
    assert client.get(f"/api/outfits/{outfit['id']}").json()["garment_ids"] == [jeans["id"]]

    assert client.delete(f"/api/outfits/{outfit['id']}").status_code == 204
    assert client.get(f"/api/outfits/{outfit['id']}").status_code == 404


def test_outfit_validation(client, jpeg_bytes):
    g = upload(client, jpeg_bytes)
    assert client.post("/api/outfits", json={"model_id": "nobody"}).status_code == 422
    r = client.post("/api/outfits", json={"model_id": "ava", "garment_ids": [g["id"], g["id"]]})
    assert r.status_code == 422
    r = client.post("/api/outfits", json={"model_id": "ava", "garment_ids": ["missing"]})
    assert r.status_code == 400


def test_render_dresses_the_model(client, jpeg_bytes):
    g = upload(client, jpeg_bytes)
    bare = client.post("/api/renders", json={"model_id": "noor", "view": "front"})
    dressed = client.post(
        "/api/renders", json={"model_id": "noor", "view": "front", "garment_ids": [g["id"]]}
    )
    assert dressed.status_code == 201, dressed.text
    body = dressed.json()
    assert body["workflow"] == "outfit_preview"
    steps = [s["step"] for s in body["pipeline"]]
    assert steps[:3] == ["generate_pose", "check_pose", "apply_garments"]
    assert all(s["model"] for s in body["pipeline"])
    assert "layered 1" in body["pipeline"][2]["note"]

    def image(r):
        return Image.open(io.BytesIO(client.get(r.json()["image_url"]).content)).convert("RGBA")

    bare_img, dressed_img = image(bare), image(dressed)
    assert bare_img.size == dressed_img.size
    # The red test garment shows up on the torso.
    w, h = dressed_img.size
    assert dressed_img.getpixel((w // 2, int(h * 0.25)))[:3] != bare_img.getpixel((w // 2, int(h * 0.25)))[:3]


def test_render_every_view(client, jpeg_bytes):
    g = upload(client, jpeg_bytes, "jacket.jpg")
    for view in VIEWS:
        r = client.post(
            "/api/renders", json={"model_id": "sam", "view": view.id, "garment_ids": [g["id"]]}
        )
        assert r.status_code == 201, r.text


def test_render_validation(client):
    assert client.post("/api/renders", json={"model_id": "ava", "view": "top"}).status_code == 422
    r = client.post("/api/renders", json={"model_id": "ava", "garment_ids": ["missing"]})
    assert r.status_code == 400


def test_old_database_gets_category_column(tmp_path):
    from sqlalchemy import create_engine, inspect, text

    from app.db import _add_missing_columns

    engine = create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE garment (id VARCHAR PRIMARY KEY, name VARCHAR)"))
        conn.execute(text("INSERT INTO garment VALUES ('a', 'old tee')"))
    _add_missing_columns(engine)
    assert "category" in {c["name"] for c in inspect(engine).get_columns("garment")}
    with engine.connect() as conn:
        assert conn.execute(text("SELECT category FROM garment")).scalar() == "top"
    assert Garment.__tablename__ == "garment"


def test_placeholders_draw_any_angle():
    from app.stock_models import draw_at_angle, turn_angles

    assert turn_angles(8) == [0, 45, 90, 135, 180, 225, 270, 315]
    assert turn_angles(36)[1] == 10
    for angle in (30, 135, 200, 300):
        assert draw_at_angle(STOCK_MODELS[1], angle).getchannel("A").getbbox() is not None


def test_turnaround(client, jpeg_bytes):
    top = upload(client, jpeg_bytes)
    jeans = upload(client, jpeg_bytes, "jeans.jpg")
    r = client.post(
        "/api/turnarounds", json={"model_id": "noor", "garment_ids": [jeans["id"], top["id"]]}
    )
    assert r.status_code == 201, r.text
    turn = r.json()
    assert turn["workflow"] == "turnaround"
    # The test workflow asks for 8 frames.
    assert [f["angle"] for f in turn["frames"]] == [0, 45, 90, 135, 180, 225, 270, 315]
    first = client.get(turn["frames"][0]["image_url"])
    assert first.status_code == 200
    assert Image.open(io.BytesIO(first.content)).size == (600, 1200)
    orbit = next(s for s in turn["pipeline"] if s["kind"] == "turnaround")
    assert orbit["status"] == "mocked" and orbit["model"]

    # Frames differ as the model turns.
    side = client.get(turn["frames"][2]["image_url"]).content
    assert side != first.content

    bad = client.post("/api/turnarounds", json={"model_id": "noor", "garment_ids": ["nope"]})
    assert bad.status_code == 400
    assert client.post("/api/turnarounds", json={"model_id": "zed"}).status_code == 422

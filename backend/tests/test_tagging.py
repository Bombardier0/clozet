import pytest

from app.tagging import clean_tags, merge_tags, seasons_for_colour


def upload(client, data, filename="red_t-shirt.jpg"):
    r = client.post("/api/garments", files={"file": (filename, data, "image/jpeg")})
    assert r.status_code == 201, r.text
    return r.json()


def test_upload_gets_auto_tags(client, jpeg_bytes):
    g = upload(client, jpeg_bytes, "red_sweater.jpg")
    assert g["tags"]["colour"] == ["red"]
    assert g["tags"]["season"]  # guessed from the colour by the mock
    assert g["category"] == "top"
    describe = next(s for s in g["pipeline"] if s["step"] == "describe_garment")
    assert describe["status"] == "mocked"
    assert describe["model"] == "claude-haiku-4-5"


def test_edit_tags(client, jpeg_bytes):
    g = upload(client, jpeg_bytes)
    r = client.patch(
        f"/api/garments/{g['id']}",
        json={"tags": {"occasion": [" Work ", "work", "Date night"], "season": []}},
    )
    assert r.status_code == 200, r.text
    tags = r.json()["tags"]
    assert tags["occasion"] == ["work", "date night"]
    assert "season" not in tags  # emptied groups are dropped
    assert tags["colour"] == ["red"]  # groups left out stay

    bad = client.patch(f"/api/garments/{g['id']}", json={"tags": {"vibe": ["x"]}})
    assert bad.status_code == 422


def test_tag_groups_endpoint(client):
    assert client.get("/api/tags").json()["groups"][:2] == ["colour", "season"]


def test_clean_and_merge():
    assert clean_tags({"style": ["  Smart   Casual "]}) == {"style": ["smart casual"]}
    with pytest.raises(ValueError):
        clean_tags({"other": ["x" * 31]})
    assert merge_tags({"colour": ["red"]}, {"style": ["boho"]}) == {
        "colour": ["red"],
        "style": ["boho"],
    }


def test_seasons_for_colour():
    assert seasons_for_colour(20, 20, 20) == ["autumn", "winter"]
    assert seasons_for_colour(240, 240, 240) == ["spring", "summer"]

def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["ingest_workflow"] == "ingest"


def test_upload_list_rename_delete(client, jpeg_bytes):
    r = client.post(
        "/api/garments",
        files={"file": ("red_t-shirt.jpg", jpeg_bytes, "image/jpeg")},
    )
    assert r.status_code == 201, r.text
    garment = r.json()
    assert garment["name"] == "red t shirt"
    assert garment["workflow"] == "ingest"
    assert garment["attributes"]["colour"] == "red"
    steps = [(s["block"], s["step"], s["status"]) for s in garment["pipeline"]]
    assert steps == [
        ("cutout", "remove_background", "ok"),
        ("cutout", "crop", "ok"),
        ("analyse", "describe_garment", "mocked"),
        ("enhance", "upscale", "mocked"),
    ]
    assert (garment["width"], garment["height"]) == (64, 48)

    cutout = client.get(garment["cutout_url"])
    assert cutout.status_code == 200
    assert cutout.headers["content-type"] == "image/png"
    assert client.get(garment["original_url"]).status_code == 200

    listed = client.get("/api/garments").json()
    assert garment["id"] in [g["id"] for g in listed]

    r = client.patch(f"/api/garments/{garment['id']}", json={"name": "Red tee"})
    assert r.json()["name"] == "Red tee"

    assert client.delete(f"/api/garments/{garment['id']}").status_code == 204
    assert client.get(garment["cutout_url"]).status_code == 404
    assert garment["id"] not in [g["id"] for g in client.get("/api/garments").json()]


def test_rejects_non_image(client):
    r = client.post("/api/garments", files={"file": ("notes.txt", b"hello", "text/plain")})
    assert r.status_code == 400


def test_unknown_garment(client):
    assert client.delete("/api/garments/nope").status_code == 404


def test_workflows_endpoint(client):
    workflows = client.get("/api/workflows").json()
    ingest = next(w for w in workflows if w["id"] == "ingest")
    assert [b["id"] for b in ingest["blocks"]] == ["cutout", "analyse", "enhance"]
    assert ingest["blocks"][1]["steps"][0]["model"] == "claude-haiku-4-5"

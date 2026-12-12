import io

from PIL import Image


def upload(client, filename="tee.jpg"):
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), (30, 40, 85)).save(buf, format="JPEG")
    r = client.post("/api/garments", files={"file": (filename, buf.getvalue(), "image/jpeg")})
    assert r.status_code == 201, r.text
    return r.json()


def outfit(client):
    top, jeans = upload(client), upload(client, "jeans.jpg")
    r = client.post(
        "/api/outfits",
        json={"name": "Friday", "model_id": "ava", "garment_ids": [jeans["id"], top["id"]]},
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_sign_up_sign_in_sign_out(anon):
    assert anon.get("/api/garments").status_code == 401
    creds = {"username": "Leo_Test", "password": "long enough"}
    r = anon.post("/api/auth/register", json=creds)
    assert r.status_code == 201, r.text
    assert r.json()["user"]["username"] == "leo_test"
    assert anon.post("/api/auth/register", json=creds).status_code == 409
    assert anon.post("/api/auth/register", json={"username": "x", "password": "long enough"}).status_code == 422

    bad = anon.post("/api/auth/login", json={**creds, "password": "wrong password"})
    assert bad.status_code == 401
    token = anon.post("/api/auth/login", json=creds).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert anon.get("/api/auth/me", headers=headers).json()["username"] == "leo_test"
    assert anon.post("/api/auth/logout", headers=headers).status_code == 204
    assert anon.get("/api/auth/me", headers=headers).status_code == 401


def test_closets_are_private(make_client):
    alice, _ = make_client()
    bob, _ = make_client()
    g = upload(alice)
    assert g["id"] not in [x["id"] for x in bob.get("/api/garments").json()]
    assert bob.patch(f"/api/garments/{g['id']}", json={"name": "mine"}).status_code == 404
    assert bob.delete(f"/api/garments/{g['id']}").status_code == 404
    r = bob.post("/api/outfits", json={"model_id": "ava", "garment_ids": [g["id"]]})
    assert r.status_code == 400
    r = bob.post("/api/renders", json={"model_id": "ava", "garment_ids": [g["id"]]})
    assert r.status_code == 400
    o = outfit(alice)
    assert bob.get(f"/api/outfits/{o['id']}").status_code == 404


def test_follow_share_feed_like(make_client):
    alice, a = make_client()
    bob, b = make_client()

    # Bob follows Alice.
    r = bob.put(f"/api/users/{a['username']}/follow")
    assert r.status_code == 200
    assert r.json()["followed_by_me"] is True
    assert alice.get(f"/api/users/{a['username']}").json()["followers"] == 1
    assert bob.put(f"/api/users/{b['username']}/follow").status_code == 400
    people = bob.get("/api/users", params={"q": a["username"]}).json()
    assert [p["username"] for p in people] == [a["username"]]

    # Alice shares an outfit.
    o = outfit(alice)
    r = alice.post("/api/posts", json={"outfit_id": o["id"], "caption": "  Friday fit "})
    assert r.status_code == 201, r.text
    post = r.json()
    assert post["caption"] == "Friday fit"
    assert post["author"]["username"] == a["username"]
    assert len(post["garments"]) == 2
    assert alice.get(post["image_url"]).headers["content-type"] == "image/png"
    assert alice.get(post["garments"][0]["image_url"]).status_code == 200
    assert bob.post("/api/posts", json={"outfit_id": o["id"]}).status_code == 404

    # It shows in Bob's following feed and in everyone's.
    assert post["id"] in [p["id"] for p in bob.get("/api/feed").json()]
    carol, _ = make_client()
    assert post["id"] not in [p["id"] for p in carol.get("/api/feed").json()]
    assert post["id"] in [p["id"] for p in carol.get("/api/feed?scope=everyone").json()]
    by_alice = carol.get("/api/feed", params={"user": a["username"]}).json()
    assert [p["id"] for p in by_alice] == [post["id"]]

    # Likes.
    r = bob.put(f"/api/posts/{post['id']}/like")
    assert (r.json()["likes"], r.json()["liked_by_me"]) == (1, True)
    bob.put(f"/api/posts/{post['id']}/like")
    r = carol.put(f"/api/posts/{post['id']}/like")
    assert (r.json()["likes"], r.json()["liked_by_me"]) == (2, True)
    r = bob.delete(f"/api/posts/{post['id']}/like")
    assert (r.json()["likes"], r.json()["liked_by_me"]) == (1, False)

    # The post outlives the garments it shows.
    for gid in o["garment_ids"]:
        alice.delete(f"/api/garments/{gid}")
    assert alice.get(post["garments"][0]["image_url"]).status_code == 200

    # Only the author can delete it.
    assert bob.delete(f"/api/posts/{post['id']}").status_code == 403
    assert alice.delete(f"/api/posts/{post['id']}").status_code == 204
    assert alice.get(post["image_url"]).status_code == 404
    assert bob.put(f"/api/posts/{post['id']}/like").status_code == 404

    # Unfollow.
    r = bob.delete(f"/api/users/{a['username']}/follow")
    assert r.json()["followed_by_me"] is False


def test_feed_pages(make_client):
    alice, _ = make_client()
    o = outfit(alice)
    ids = [alice.post("/api/posts", json={"outfit_id": o["id"]}).json()["id"] for _ in range(3)]
    first = alice.get("/api/feed?scope=mine&limit=2").json()
    assert [p["id"] for p in first] == ids[::-1][:2]
    rest = alice.get(
        "/api/feed", params={"scope": "mine", "limit": 2, "before": first[-1]["created_at"]}
    ).json()
    assert [p["id"] for p in rest] == [ids[0]]


def test_empty_outfit_cannot_be_shared(client):
    o = client.post("/api/outfits", json={"model_id": "ava", "garment_ids": []}).json()
    assert client.post("/api/posts", json={"outfit_id": o["id"]}).status_code == 400

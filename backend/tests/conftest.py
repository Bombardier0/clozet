import os
import tempfile

# Configure before the app is imported.
_tmp = tempfile.mkdtemp(prefix="clozet-test-")
os.environ["CLOZET_DATA_DIR"] = _tmp
os.environ["CLOZET_WORKFLOWS_DIR"] = os.path.join(os.path.dirname(__file__), "workflows")

import io  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

from app.main import app  # noqa: E402


import uuid  # noqa: E402


def sign_up(c: TestClient, username: str | None = None) -> dict:
    """Register a fresh account and sign the client in as it."""
    username = username or f"u_{uuid.uuid4().hex[:10]}"
    r = c.post("/api/auth/register", json={"username": username, "password": "correct horse"})
    assert r.status_code == 201, r.text
    body = r.json()
    c.headers["Authorization"] = f"Bearer {body['token']}"
    return body["user"]


@pytest.fixture
def anon():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def client(anon):
    """A client signed in as a new account."""
    sign_up(anon)
    return anon


@pytest.fixture
def make_client():
    """Make more signed-in clients, one per account."""
    clients = []

    def make(username: str | None = None) -> tuple[TestClient, dict]:
        c = TestClient(app)
        c.__enter__()
        clients.append(c)
        return c, sign_up(c, username)

    yield make
    for c in clients:
        c.__exit__(None, None, None)


@pytest.fixture
def jpeg_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), (200, 30, 30)).save(buf, format="JPEG")
    return buf.getvalue()

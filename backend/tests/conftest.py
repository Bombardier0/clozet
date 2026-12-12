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


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def jpeg_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), (200, 30, 30)).save(buf, format="JPEG")
    return buf.getvalue()

"""FastAPI regression tests: no model weights or GPU required."""
import io
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient
from PIL import Image

import phase2.app as module

client = TestClient(module.app)


def jpeg(w=120, h=70):
    buff = io.BytesIO()
    Image.new("RGB", (w, h), "#0b7b4c").save(buff, format="JPEG")
    return buff.getvalue()


def post(content, filename="board.jpg", mime="image/jpeg"):
    return client.post(
        "/api/predict",
        files={"file": (filename, content, mime)},
    )


def test_frontend_and_favicon():
    for path in ("/", "/styles.css", "/app.js", "/favicon.svg"):
        response = client.get(path)
        assert response.status_code == 200
        assert len(response.content) > 0
    assert "no-store" in client.get("/app.js").headers["cache-control"]


def test_health_is_file_presence_not_model_execution(monkeypatch, tmp_path):
    monkeypatch.setattr(module, "MODEL_PATH", tmp_path / "missing.pt")
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["model_available"] is False


def test_rejects_unrecognized_file_type():
    r = post(b"hello", "notes.txt", "text/plain")
    assert r.status_code == 415


def test_rejects_corrupt_image():
    r = post(b"not a jpeg")
    assert r.status_code == 400


def test_rejects_empty_image():
    r = post(b"")
    assert r.status_code == 400


def test_rejects_oversized_upload():
    r = post(b"x" * (module.MAX_BYTES + 1))
    assert r.status_code == 413


def test_rejects_too_many_pixels(monkeypatch):
    monkeypatch.setattr(module, "MAX_PIXELS", 10)
    r = post(jpeg())
    assert r.status_code == 413


def test_missing_checkpoint_is_reported(monkeypatch):
    def fail(image):
        raise FileNotFoundError("missing")
    monkeypatch.setattr(module, "infer", fail)
    r = post(jpeg())
    assert r.status_code == 503
    assert "Checkpoint" in r.json()["detail"]


def test_prediction_response_and_stable_candidate_floor(monkeypatch):
    seen = {}
    def fake_infer(image):
        seen["size"] = image.size
        return [{
            "id": "d1", "class_id": 0, "label": "Missing hole",
            "color": "#059669", "confidence": 0.74,
            "box": [10.0, 10.0, 40.0, 40.0],
        }], 34
    monkeypatch.setattr(module, "infer", fake_infer)
    r = post(jpeg())
    assert r.status_code == 200, r.text
    payload = r.json()
    assert payload["total_candidates"] == 1
    assert payload["candidate_floor"] == 0.1
    assert payload["detections"][0]["confidence"] == 0.74
    assert payload["width"] == 120 and payload["height"] == 70
    assert payload["preview"].startswith("data:image/jpeg;base64,")
    assert seen["size"] == (120, 70)
    assert "no-store" in r.headers["cache-control"]


def test_sample_endpoint_validates_allowlist():
    assert client.get("/api/sample/../../etc/passwd").status_code in (404, 405)
    assert client.get("/api/sample/invalid-defect").status_code == 404


def test_infer_requests_constant_floor(monkeypatch):
    class Scalar:
        def __init__(self, val): self.val = val
        def item(self): return self.val
    class Vector:
        def tolist(self): return [10, 5, 60, 30]
    box = SimpleNamespace(cls=[Scalar(0)], conf=[Scalar(0.74)], xyxy=[Vector()])
    class Fake:
        def predict(self, **kw):
            assert kw["conf"] == 0.1
            assert kw["imgsz"] == 640
            return [SimpleNamespace(boxes=[box])]
    monkeypatch.setattr(module, "load_model", lambda: Fake())
    found, elapsed = module.infer(Image.new("RGB", (100, 100)))
    assert found[0]["label"] == "Missing hole"
    assert found[0]["box"] == [10.0, 5.0, 60.0, 30.0]
    assert elapsed >= 0

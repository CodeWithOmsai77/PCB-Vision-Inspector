"""End-to-end UI smoke test in Chromium with deterministic fake model inference.

The real YOLO checkpoint is intentionally not part of CI.
"""
import io
import json
import socket
import threading
import time
from contextlib import contextmanager

import uvicorn
from PIL import Image
from playwright.sync_api import sync_playwright, expect

import phase2.app as module


def image_bytes():
    img = Image.new("RGB", (180, 110), color=(12, 118, 74))
    output = io.BytesIO()
    img.save(output, format="PNG")
    return output.getvalue()


@contextmanager
def live_api():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(
        module.app, host="127.0.0.1", port=port, log_level="error",
        access_log=False,
    ))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.1)
    else:
        raise RuntimeError("Test server did not start.")
    try:
        yield "http://127.0.0.1:" + str(port)
    finally:
        server.should_exit = True
        thread.join(timeout=10)


def test_inspection_ui(monkeypatch, tmp_path):
    weights = tmp_path / "best.pt"
    weights.write_bytes(b"test-checkpoint-presence-only")
    monkeypatch.setattr(module, "MODEL_PATH", weights)
    def fake_infer(image):
        return [
            {"id": "d1", "class_id": 0, "label": "Missing hole",
             "color": "#059669", "confidence": .74, "box": [10, 10, 45, 45]},
            {"id": "d2", "class_id": 4, "label": "Spur",
             "color": "#7c3aed", "confidence": .18, "box": [65, 20, 105, 80]},
        ], 42
    monkeypatch.setattr(module, "infer", fake_infer)

    with live_api() as url, sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(accept_downloads=True, viewport={"width": 1380, "height": 950})
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(url, wait_until="networkidle")
        expect(page.locator("#model-status")).to_have_text("Local model available")
        expect(page.locator("#analyze")).to_be_disabled()
        page.locator("#file-input").set_input_files({
            "name": "sample_board.png", "mimeType": "image/png",
            "buffer": image_bytes(),
        })
        expect(page.locator("#analyze")).to_be_enabled()
        page.locator("#analyze").click()
        expect(page.locator("#result-status")).to_have_text("Analysis complete")
        expect(page.locator(".detection-row")).to_have_count(1)
        expect(page.locator("#detection-count")).to_have_text("1")
        assert page.locator("#board-image").evaluate(
            "(e) => e.getBoundingClientRect().width"
        ) > 400, "Viewer fails to scale small PCB images to available space."
        assert page.locator(".region-label").first.bounding_box()["width"] < page.locator("#board-image").bounding_box()["width"], "Overlay text overflows image."
        page.locator("#confidence").evaluate(
            "(e) => { e.value='10'; e.dispatchEvent(new Event('input', {bubbles:true})); }"
        )
        expect(page.locator(".detection-row")).to_have_count(2)
        page.locator(".detection-row").first.click()
        expect(page.locator(".region.active")).to_have_count(1)
        page.locator("#show-boxes").evaluate(
            "(e) => {e.checked = false; e.dispatchEvent(new Event('change', {bubbles:true}));}"
        )
        assert page.locator("#boxes-overlay").evaluate("(e) => e.style.display") == "none"
        page.locator("#show-boxes").evaluate(
            "(e) => {e.checked = true; e.dispatchEvent(new Event('change', {bubbles:true}));}"
        )
        page.locator("#confidence").evaluate(
            "(e) => { e.value='50'; e.dispatchEvent(new Event('input', {bubbles:true})); }"
        )
        expect(page.locator(".detection-row")).to_have_count(1)

        with page.expect_download() as download_info:
            page.locator("#download-json").click()
        report_download = download_info.value
        assert report_download.suggested_filename == "pcb-vision-inspection.json"
        report = json.loads(open(report_download.path(), encoding="utf-8").read())
        assert report["confidence_threshold"] == 0.5
        assert report["visible_count"] == 1
        assert len(report["detections"]) == 1

        with page.expect_download() as png_info:
            page.locator("#download-image").click()
        assert png_info.value.suggested_filename == "pcb-vision-inspection.png"

        page.screenshot(path="phase2/tests/inspection-workspace-e2e.png", full_page=True)
        page.set_viewport_size({"width": 375, "height": 812})
        page.wait_for_timeout(150)
        assert page.evaluate(
            "document.documentElement.scrollWidth <= window.innerWidth + 2"
        ), "Layout overflows the mobile viewport."
        assert not errors, "Browser console errors: " + "; ".join(errors)
        context.close()
        browser.close()

from PIL import Image
import pytest

from marketing import creative
from marketing.models import Advertisement


@pytest.fixture
def inspector(tmp_path, monkeypatch):
    monkeypatch.setattr(creative.shutil, "which", lambda _: None)
    (tmp_path / "media").mkdir()
    return creative.Inspector(tmp_path)


@pytest.mark.parametrize("ext,fmt", [("png", "PNG"), ("jpg", "JPEG")])
def test_visual_and_cache(inspector, ext, fmt):
    path = "media/test." + ext
    Image.new("RGB", (80, 40), "white").save(inspector.root / path)
    first = inspector.inspect("ad_01", path)
    second = inspector.inspect("ad_02", path)
    attr = first["attributes"]
    assert first["asset_id"] == second["asset_id"] and second["ad_id"] == "ad_02"
    assert len(inspector.cache) == 1
    assert attr["format"] == fmt and attr["aspect"] == 2
    assert attr["contrast"] == 0 and attr["brightness"] == 255
    assert attr["text_regions"] is None and first["limitations"]


@pytest.mark.parametrize("file", ["absent.jpg", "broken.png", "broken.mp4"])
def test_broken(inspector, file):
    path = "media/" + file
    if file.startswith("broken"):
        (inspector.root / path).write_bytes(b"corrupt")
    result = inspector.inspect("ad_01", path)
    assert result["quality"] == "unavailable" and result["limitations"]


def test_missing_decoder(inspector, monkeypatch):
    monkeypatch.setattr(creative, "cv2", None)
    (inspector.root / "media/a.mp4").write_bytes(b"data")
    assert "OpenCV unavailable" in inspector.inspect("ad_01", "media/a.mp4")["limitations"]


def test_video_and_scene_cut(inspector):
    cv = creative.cv2
    import numpy as np
    path = inspector.root / "media/a.mp4"
    writer = cv.VideoWriter(str(path), cv.VideoWriter_fourcc(*"mp4v"), 10, (96, 64))
    try:
        for i in range(20):
            writer.write(np.full((64, 96, 3), 255 if i >= 10 else 0, dtype=np.uint8))
    finally:
        writer.release()
    attrs = inspector.inspect("ad_01", "media/a.mp4")["attributes"]
    assert attrs["duration_seconds"] == 2 and attrs["resolution"] == (96, 64)
    assert [s["start_ms"] for s in attrs["scenes"]] == [0, 1000]


def test_gallery(inspector):
    for name in ("red", "blue"):
        Image.new("RGB", (24, 24), name).save(inspector.root / f"media/{name}.png")
    left = Advertisement(ad_id="ad_01", campaign_id="campaign_01", brand="fixture",
                         ad_copy="Hello", cta="Go", ad_source="campaign",
                         media_path="media/red.png\nmedia/blue.png")
    right = left.model_copy(update=dict(ad_id="ad_02", ad_copy="Hi", cta=None,
                                        media_path="media/blue.png"))
    result = inspector.compare(left, right)
    assert len(result["left"]["assets"]) == 2
    assert result["cta_changed"] and result["copy_changed"] and result["media_changed"]
    assert result["performance_effect"] is None

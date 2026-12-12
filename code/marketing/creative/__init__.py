"""Local measurements only. No semantic inference."""
import csv
import hashlib
import io
import math
import shutil
import subprocess
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageStat, ImageChops

try:
    import cv2
except ImportError:
    cv2 = None


def ocr(image):
    exe = shutil.which("tesseract")
    if not exe:
        return None
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    try:
        result = subprocess.run([exe, "stdin", "stdout", "tsv"], input=buf.getvalue(),
                                timeout=30, capture_output=True, check=True)
        return [row for row in csv.DictReader(io.StringIO(result.stdout.decode()), delimiter="\t")
                if row["text"].strip()]
    except (OSError, subprocess.SubprocessError, UnicodeError, KeyError):
        return None


def visual(image):
    rgb = image.convert("RGB")
    rgb.thumbnail((160, 160))
    gray = rgb.convert("L")
    stat = ImageStat.Stat(gray)
    palette = rgb.quantize(colors=6)
    colors = palette.getpalette()
    histogram = {str(tuple(colors[i*3:i*3+3])): count / (gray.width * gray.height)
                 for count, i in palette.getcolors()}
    return dict(width=image.width, height=image.height, aspect=image.width / image.height,
                brightness=stat.mean[0], contrast=stat.stddev[0], entropy_bits=gray.entropy(),
                colors=histogram, thumbnail_size=rgb.size, text_regions=ocr(image))


def video(path):
    if cv2 is None:
        raise ValueError("OpenCV unavailable")
    cap = cv2.VideoCapture(str(path))
    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if not cap.isOpened() or not math.isfinite(fps) or fps <= 0 or count <= 0:
            raise ValueError("invalid video metadata")
        scenes = []
        previous = None
        step = max(1, round(fps / 2))
        for i in range(count):
            if not cap.grab():
                raise ValueError(f"failed decoding frame {i}")
            if i % step:
                continue
            ok, frame = cap.retrieve()
            if not ok:
                raise ValueError(f"unreadable frame {i}")
            image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            thumb = image.resize((64, 36))
            delta = 0 if previous is None else sum(ImageStat.Stat(
                ImageChops.difference(previous, thumb)).mean) / 3
            if previous is None or delta >= 35:
                scenes.append(dict(frame=i, start_ms=round(i * 1000 / fps),
                                   change=delta, **visual(image)))
            previous = thumb
        return dict(format="video", fps=fps, duration_seconds=count / fps,
                    resolution=(scenes[0]["width"], scenes[0]["height"]), scenes=scenes)
    finally:
        cap.release()


class Inspector:
    def __init__(self, root=Path(__file__).resolve().parents[3] / "dataset"):
        self.root = Path(root).resolve()
        self.cache = {}

    def inspect(self, ad_id, source):
        path = (self.root / source).resolve()
        result = dict(ad_id=ad_id, ad_variant_id=ad_id, source=source, asset_id=source,
                      inspected_at=datetime.now(timezone.utc).isoformat(),
                      method="Pillow", quality="unavailable", attributes={}, limitations=[])
        try:
            if not path.is_relative_to(self.root / "media"):
                raise ValueError("outside media directory")
            stat = path.stat()
            key = (source, stat.st_size, stat.st_mtime_ns)
            if key not in self.cache:
                with path.open("rb") as stream:
                    digest = hashlib.file_digest(stream, "sha256").hexdigest()
                if path.suffix.lower() == ".mp4":
                    result["method"] = "OpenCV + Pillow"
                    attrs = video(path)
                    frames = attrs["scenes"]
                    result["limitations"].append("Approximate scene times, no audio or semantics")
                else:
                    with Image.open(path) as image:
                        attrs = dict(format=image.format, **visual(image))
                    frames = [attrs]
                if any(f["text_regions"] is None for f in frames):
                    result["limitations"].append("OCR unavailable or failed")
                result.update(asset_id=digest, attributes=attrs, quality="decoded")
                self.cache[key] = result
            return dict(deepcopy(self.cache[key]), ad_id=ad_id, ad_variant_id=ad_id)
        except (ValueError, OSError, SyntaxError, OverflowError) as exc:
            result["limitations"].append(str(exc))
            return result

    def variant(self, ad):
        return dict(ad_id=ad.ad_id, copy=ad.ad_copy, cta=ad.cta, source="ads.sqlite/ads",
                    assets=[self.inspect(ad.ad_id, p) for p in ad.media_path.splitlines()])

    def compare(self, left, right):
        a, b = self.variant(left), self.variant(right)
        def media(v, video):
            return [r["asset_id"] for r in v["assets"]
                    if r["source"].lower().endswith(".mp4") == video]
        readable = all(r["quality"] == "decoded" for v in (a, b) for r in v["assets"])
        images = media(a, False) != media(b, False)
        videos = media(a, True) != media(b, True)
        differences = []
        for x, y in zip(a["assets"], b["assets"]):
            first, second = x["attributes"], y["attributes"]
            differences.append({k: second[k] - first[k] for k in (
                "width", "height", "brightness", "contrast", "entropy_bits", "duration_seconds", "fps"
            ) if k in first and k in second})
        return dict(left=a, right=b, copy_changed=a["copy"] != b["copy"],
                    cta_changed=a["cta"] != b["cta"], media_changed=(images or videos) if readable else None,
                    images_changed=images if readable else None, videos_changed=videos if readable else None,
                    paired_attribute_deltas=differences,
                    performance_effect=None)

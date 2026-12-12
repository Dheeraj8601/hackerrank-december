import json
import shutil
import subprocess
from pathlib import Path

from PIL import Image

from .models import MediaAsset


def inspect_asset(root: Path, name: str) -> MediaAsset:
    path = (root / name).resolve()
    mime = {".jpg": "image/jpeg", ".mp4": "video/mp4"}.get(path.suffix.lower())
    try:
        if not path.is_relative_to((root / "media").resolve()) or not mime:
            raise ValueError("unsupported media path")
        if mime == "image/jpeg":
            with Image.open(path, formats=["JPEG"]) as image:
                image.load()
                return MediaAsset(path=name, mime=mime, width=image.width, height=image.height)

        # Verify the top-level ISO BMFF boxes even without a video decoder.
        size = path.stat().st_size
        boxes = set()
        with path.open("rb") as stream:
            while stream.tell() < size:
                start = stream.tell()
                length = int.from_bytes(stream.read(4), "big")
                kind = stream.read(4)
                if length == 1:
                    length = int.from_bytes(stream.read(8), "big")
                elif not length:
                    length = size - start
                if (len(kind) != 4 or start + length > size or start + length < stream.tell()
                        or (kind != b"free" and start + length == stream.tell())):
                    raise ValueError("invalid MP4 box")
                boxes.add(kind)
                stream.seek(start + length)
        if not {b"ftyp", b"moov", b"mdat"} <= boxes:
            raise ValueError("missing MP4 boxes")
        probe = shutil.which("ffprobe")
        duration = None
        if probe:
            result = subprocess.run(
                [probe, "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
                capture_output=True, check=True, timeout=20,
            )
            duration = float(json.loads(result.stdout)["format"]["duration"])
        return MediaAsset(path=name, mime=mime, duration_seconds=duration)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        return MediaAsset(path=name, mime="application/octet-stream", error=str(exc))

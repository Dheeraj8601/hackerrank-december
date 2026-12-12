# Local creative inspection

With the Phase 1 environment active and code on PYTHONPATH, install code/requirements.txt. OpenCV headless supplies video decoding. Run from the repository root.

```python
from marketing.creative import Inspector
from marketing.tools import Tools

tools = Tools()
inspector = Inspector()
for ad in tools.tables["ads"].values():
    inspection = inspector.variant(ad)
print(len(inspector.cache))
```

The run covered 88 distinct paths, 60 JPEGs and 28 MP4s. A gallery follows catalog line order. Each successful result contains ad_id, ad_variant_id, source path, SHA-256 asset_id, UTC inspected_at, method, decoded quality, attributes and limitations. Inspection time describes processing only. No generated files enter dataset/. The per-instance cache keys on path, size and nanosecond modification time. Start a fresh instance after replacing inputs.

Pillow decodes the original and reduces an RGB copy to fit 160 × 160. The six-color adaptive palette reports pixel fractions. Brightness and contrast are grayscale mean and population standard deviation on 0–255. Shannon entropy in bits measures grayscale diversity. These do not measure persuasiveness. For example ad_74's shared JPEG measured 480 × 600, aspect 0.8, brightness 124.73, contrast 59.12 and entropy 5.24 bits.

When installed, Tesseract TSV supplies text, boxes and engine confidence for the original image or selected frame. Null means unavailable or failed. An empty list means no words detected. This host lacked Tesseract, FFmpeg and FFprobe command-line tools.

OpenCV advances sequentially, retrieving approximately two frames per second. Select the first and each candidate with mean absolute RGB change of at least 35 on a 64 × 36 preview. This heuristic selected 305 representative frames. Frame indices and approximate start milliseconds permit re-extraction. Results include thumbnail dimensions and visual summaries. Duration is frame count divided by FPS. Fast edits, gradual changes, variable frame rates and motion can cause timing or scene errors. No audio, object recognition or semantic labels. Decoder failure returns unavailable with a reason.

Inspector.compare(left, right) accepts catalog records and compares exact copy, CTA, ordered image and video digests, and paired numeric attributes (right minus left). Byte changes may be re-encoding. Pairing uses position and cannot establish matching scene content. performance_effect stays null.

#!/usr/bin/env python3
"""Export reviewed slide renders as a compact PDF with their exact native text layer.

Requires ReportLab, Pillow and pypdf from the bundled Codex Python runtime.
The rendered PNG supplies the visible slide. Matching .layout.json objects supply
selectable text; no OCR, speaker notes, invented claims or additional scores are added.
No presentation or prior submission PDF is modified.

Example (run only after reviewing these renders):
  <bundled-python> submission/redesign/build_pdf.py \
    --render-dir <artifact-session-output> \
    --out submission/Gauntlet-SEC_visual_submission.pdf --expected-slides 22 \
    --links-json submission/redesign/links.json \
    --expect-text 'Khamir Desai' --receipt work/redesign-pdf-export.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import tempfile
from urllib.parse import urlsplit

from PIL import Image
from pypdf import PdfReader
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[2]
OWNER = "Khamir Desai"
PROTECTED_PDFS = {
    (ROOT / "submission/Gauntlet-SEC_idea_submission.pdf").resolve(),
    (ROOT / "submission/Gauntlet-SEC_strengthened_submission.pdf").resolve(),
}
PX_TO_PT = 0.75


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def numeric_size(value, default=16.0) -> float:
    try:
        if isinstance(value, str):
            value = value.strip()
            if value.endswith("pt"):
                value = float(value[:-2]) / PX_TO_PT
            else:
                value = float(value.removesuffix("px"))
        result = float(value)
    except (TypeError, ValueError):
        result = default
    return result if math.isfinite(result) and result > 0 else default


def discover(render_dir: Path, expected_slides: int | None = None) -> list[dict]:
    """Require contiguous PNG/layout pairs so stale or missing slides cannot pass."""
    pngs = {}
    layouts = {}
    for path in render_dir.iterdir():
        m = re.fullmatch(r"slide-(\d+)\.(png|layout\.json)", path.name)
        if not m:
            continue
        number = int(m[1])
        destination = pngs if m[2] == "png" else layouts
        if number in destination:
            raise ValueError(f"Duplicate slide number: {number}")
        destination[number] = path
    if not pngs or set(pngs) != set(layouts):
        raise ValueError("Every rendered slide needs exactly one PNG and matching layout JSON")
    numbers = sorted(pngs)
    if numbers != list(range(1, len(numbers) + 1)):
        raise ValueError("Slide numbering must be contiguous from 1")
    if expected_slides is not None and len(numbers) != expected_slides:
        raise ValueError(f"Expected {expected_slides} slides, found {len(numbers)}")
    result = []
    for number in numbers:
        layout = json.loads(layouts[number].read_text())
        position = layout.get("slide", {}).get("position", {})
        width = float(position.get("width", 0))
        height = float(position.get("height", 0))
        if not all(math.isfinite(v) and v > 0 for v in (width, height)):
            raise ValueError(f"Slide {number} has no positive canvas dimensions")
        with Image.open(pngs[number]) as im:
            raster_width, raster_height = im.size
        if abs(raster_width / raster_height - width / height) > 0.002:
            raise ValueError(f"Slide {number} render and canvas have different aspect ratios")
        result.append({"number": number, "png": pngs[number], "layout_path": layouts[number],
                       "layout": layout, "width": width, "height": height,
                       "raster_width": raster_width, "raster_height": raster_height})
    return result


def native_text_elements(layout: dict):
    """Layout text is the saved native object text, including diagram shape labels."""
    for element in layout.get("elements", []):
        text = element.get("text")
        if not isinstance(text, str) or not text.strip():
            continue
        if element.get("kind") == "image":
            continue
        position = element.get("position", {})
        if not all(k in position for k in ("left", "top", "width", "height")):
            raise ValueError("Native text object has no complete geometry")
        yield element


def load_links(path: Path | None, slides: list[dict]) -> list[dict]:
    """Read explicit clickable regions in reviewed-slide CSS pixels, top-left origin."""
    if path is None:
        return []
    manifest = json.loads(path.read_text())
    if not isinstance(manifest, list):
        raise ValueError("Link manifest must be an array")
    dimensions = {s["number"]: (s["width"], s["height"]) for s in slides}
    links = []
    for number, entry in enumerate(manifest, 1):
        if not isinstance(entry, dict):
            raise ValueError(f"Link {number} must be an object")
        slide = entry.get("slide")
        if isinstance(slide, bool) or not isinstance(slide, int) or slide not in dimensions:
            raise ValueError(f"Link {number} has an unknown one-based slide number")
        try:
            x, y, width, height = (float(entry[k]) for k in ("x", "y", "width", "height"))
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"Link {number} needs numeric x, y, width and height") from exc
        if not all(math.isfinite(v) for v in (x, y, width, height)):
            raise ValueError(f"Link {number} has non-finite geometry")
        canvas_width, canvas_height = dimensions[slide]
        if x < 0 or y < 0 or width <= 0 or height <= 0 or x + width > canvas_width or y + height > canvas_height:
            raise ValueError(f"Link {number} must fit inside its slide canvas")
        url = entry.get("url")
        if not isinstance(url, str) or any(ord(c) < 32 for c in url):
            raise ValueError(f"Link {number} has no valid URL")
        parsed = urlsplit(url)
        if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
            raise ValueError(f"Link {number} must be an absolute HTTP(S) URL")
        links.append({"slide": slide, "x": x, "y": y, "width": width, "height": height, "url": url})
    return links


def link_rectangle(link: dict, slide_height: float) -> tuple[float, float, float, float]:
    """Convert the CSS top-left rectangle into PDF bottom-left points."""
    return (link["x"] * PX_TO_PT,
            (slide_height - link["y"] - link["height"]) * PX_TO_PT,
            (link["x"] + link["width"]) * PX_TO_PT,
            (slide_height - link["y"]) * PX_TO_PT)


def add_text_layer(c: canvas.Canvas, slide: dict) -> int:
    chars = 0
    page_height = slide["height"] * PX_TO_PT
    for element in native_text_elements(slide["layout"]):
        text = element["text"]
        pos = element["position"]
        style = element.get("style") or {}
        size = numeric_size(style.get("fontSize")) * PX_TO_PT
        # The visible font is already in the reviewed render. This conventional
        # invisible text layer supplies search/select semantics from the same text.
        font = "Helvetica-Bold" if style.get("bold") else "Helvetica"
        width = max(float(pos["width"]) * PX_TO_PT, size)
        lines = []
        for paragraph in text.replace("\t", "    ").splitlines():
            lines.extend(simpleSplit(paragraph, font, size, width) or [""])
        height = float(pos["height"]) * PX_TO_PT
        leading = size * 1.15
        if lines and len(lines) * leading > height > 0:
            # Only the invisible layer can compact; visible type never changes.
            leading = min(leading, height / len(lines))
        obj = c.beginText(float(pos["left"]) * PX_TO_PT,
                          page_height - float(pos["top"]) * PX_TO_PT - size)
        obj.setTextRenderMode(3)
        obj.setFont(font, size)
        obj.setLeading(leading)
        for line in lines:
            obj.textLine(line)
        c.drawText(obj)
        chars += len(text)
    return chars


def make_pdf(slides: list[dict], output: Path, scratch: Path, *, width_limit: int,
             quality: int, title: str, links: list[dict] | None = None) -> int:
    c = canvas.Canvas(str(output), pagesize=(slides[0]["width"] * PX_TO_PT,
                                             slides[0]["height"] * PX_TO_PT),
                      pageCompression=1)
    c.setTitle(title)
    c.setAuthor(OWNER)
    c.setSubject("Coding Task Factory: executed validation and separate coding-agent cohorts")
    c.setCreator("Reviewed presentation renders with selectable native-object text")
    chars = 0
    for slide in slides:
        w = slide["width"] * PX_TO_PT
        h = slide["height"] * PX_TO_PT
        c.setPageSize((w, h))
        jpg = scratch / f"slide-{slide['number']}.jpg"
        with Image.open(slide["png"]) as raw:
            rgba = raw.convert("RGBA")
            im = Image.new("RGB", rgba.size, "white")
            im.paste(rgba, mask=rgba.getchannel("A"))
            if im.width > width_limit:
                im.resize((width_limit, round(im.height * width_limit / im.width)),
                          Image.Resampling.LANCZOS).save(jpg, quality=quality, subsampling=0, optimize=True)
            else:
                im.save(jpg, quality=quality, subsampling=0, optimize=True)
        c.drawImage(str(jpg), 0, 0, width=w, height=h)
        chars += add_text_layer(c, slide)
        for link in links or []:
            if link["slide"] == slide["number"]:
                c.linkURL(link["url"], link_rectangle(link, slide["height"]),
                          relative=0, thickness=0)
        c.showPage()
    c.save()
    return chars


def verify(path: Path, slides: list[dict], required_text: list[str], max_bytes: int,
           links: list[dict] | None = None) -> dict:
    reader = PdfReader(path)
    if len(reader.pages) != len(slides):
        raise ValueError("Exported page count differs from reviewed slide count")
    for page, slide in zip(reader.pages, slides):
        dimensions = (float(page.mediabox.width), float(page.mediabox.height))
        expected = (slide["width"] * PX_TO_PT, slide["height"] * PX_TO_PT)
        if any(abs(actual - wanted) > 0.02 for actual, wanted in zip(dimensions, expected)):
            raise ValueError("Exported page dimensions differ from a reviewed slide")
        actual_links = []
        for annotation in page.get("/Annots", []):
            annotation = annotation.get_object()
            action = annotation.get("/A", {})
            if annotation.get("/Subtype") == "/Link" and action.get("/S") == "/URI":
                actual_links.append((str(action.get("/URI")), tuple(float(v) for v in annotation["/Rect"])))
        expected_links = [(link["url"], link_rectangle(link, slide["height"]))
                          for link in links or [] if link["slide"] == slide["number"]]
        if len(actual_links) != len(expected_links):
            raise ValueError("Exported clickable-link count differs from the link manifest")
        for actual_link, expected_link in zip(actual_links, expected_links):
            if actual_link[0] != expected_link[0] or any(abs(a - e) > 0.02
                                                       for a, e in zip(actual_link[1], expected_link[1])):
                raise ValueError("Exported clickable-link URL or rectangle differs from the link manifest")
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    normalized = " ".join(text.split())
    for phrase in required_text:
        if " ".join(phrase.split()) not in normalized:
            raise ValueError(f"Required selectable text missing: {phrase!r}")
    if reader.metadata.author != OWNER:
        raise ValueError("PDF author differs from the submission owner")
    if not text.strip():
        raise ValueError("No selectable native-object text survived export")
    size = path.stat().st_size
    if size >= max_bytes:
        raise ValueError(f"PDF exceeds size limit: {size} >= {max_bytes}")
    return {"pages": len(reader.pages), "bytes": size, "selectable_text_chars": len(text),
            "author": reader.metadata.author, "sha256": sha256(path), "clickable_links": len(links or [])}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--render-dir", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--expected-slides", type=int)
    ap.add_argument("--max-bytes", type=int, default=5_000_000)
    ap.add_argument("--max-raster-width", type=int, default=2560)
    ap.add_argument("--expect-text", action="append", default=[])
    ap.add_argument("--links-json", type=Path,
                    help="Array of {slide,x,y,width,height,url} regions in slide CSS pixels, top-left origin")
    ap.add_argument("--title", default="Gauntlet-SEC: security-aware coding task factory")
    ap.add_argument("--receipt", type=Path)
    ap.add_argument("--replace", action="store_true", help="Replace only a new export, backing up its prior bytes")
    a = ap.parse_args(argv)
    output = a.out.resolve()
    if output in PROTECTED_PDFS:
        ap.error("The original and earlier strengthened PDFs are protected; choose a new output filename")
    if output.exists() and not a.replace:
        ap.error("Output exists; choose a new filename or explicitly use --replace")
    if not a.render_dir.is_dir() or a.max_bytes <= 0 or not 1280 <= a.max_raster_width <= 4096:
        ap.error("Expected a render directory, positive byte budget and raster width1280..4096")
    slides = discover(a.render_dir, a.expected_slides)
    links = load_links(a.links_json, slides)
    output.parent.mkdir(parents=True, exist_ok=True)
    attempts = []
    chosen = None
    # Retain high raster resolution for diagram/table type before reducing it.
    widths = list(dict.fromkeys([a.max_raster_width, min(a.max_raster_width, 2240),
                                min(a.max_raster_width, 1920)]))
    (ROOT / "work").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="redesign-pdf-", dir=ROOT / "work") as tmp:
        scratch = Path(tmp)
        candidate = scratch / "candidate.pdf"
        for width in widths:
            for quality in (92, 88, 84, 80, 76):
                make_pdf(slides, candidate, scratch, width_limit=width, quality=quality, title=a.title, links=links)
                size = candidate.stat().st_size
                attempts.append({"raster_width_limit": width, "jpeg_quality": quality, "bytes": size})
                if size < a.max_bytes:
                    chosen = attempts[-1]
                    break
            if chosen:
                break
        if not chosen:
            raise ValueError("Cannot fit the PDF below the byte budget without exceeding the quality floor")
        result = verify(candidate, slides, a.expect_text, a.max_bytes, links)
        backup = None
        if output.exists():
            backups = ROOT / "work/redesign-pdf-backups"
            backups.mkdir(exist_ok=True)
            backup = backups / (output.stem + "-" + sha256(output)[:12] + ".pdf")
            if not backup.exists():
                shutil.copy2(output, backup)
        shutil.copy2(candidate, output)
    receipt = {"output": str(output), **result, "compression": chosen,
               "compression_attempts": attempts, "prior_export_backup": str(backup) if backup else None,
               "source": "Reviewed PNGs and exact matching native-object layout text; no notes or invented claims",
               "link_manifest": {"path": str(a.links_json.resolve()), "sha256": sha256(a.links_json),
                                 "links": links} if a.links_json else None,
               "visual_review_required": True,
               "slides": [{"slide": s["number"], "width_px": s["width"], "height_px": s["height"],
                           "png_sha256": sha256(s["png"]), "layout_sha256": sha256(s["layout_path"])} for s in slides]}
    if a.receipt:
        a.receipt.parent.mkdir(parents=True, exist_ok=True)
        a.receipt.write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"pdf": str(output), **result, "compression": chosen,
                      "receipt": str(a.receipt) if a.receipt else None}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

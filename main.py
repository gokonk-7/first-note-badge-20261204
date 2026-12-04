#!/usr/bin/env python3
"""FIRST NOTE: Badge Presentation Sprint — entry program.

Reads the bundled REAL screenshot of the FIRST NOTE stamp from the
Detail Passport section of the entrant's SYMPHONY Prelude profile
(assets/first-note-screenshot.png), frames it, and writes it to
/output/entry.png (or $OUTPUT_DIR/entry.png for local testing).

The screenshot is a real capture of a real badge. This program NEVER
renders, draws or invents a badge: if the screenshot asset is missing
it prints an error and exits non-zero, producing no output file.

Framing is driven by assets/layout.json when present:
    {
      "crop": {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0},   // relative crop box
      "labels": [
        {"text": "Name", "anchor": [0.5, 0.2], "side": "above"},
        {"text": "Prelude Pass #1234", "anchor": [0.5, 0.5], "side": "right"},
        {"text": "8-note melody", "anchor": [0.5, 0.8], "side": "below"}
      ]
    }
Crop coordinates and label anchors are relative (0..1) to the source
screenshot (anchors relative to the cropped region). Labels are only
drawn when layout.json supplies them, and only point at the name, the
Prelude Pass number, or the 8-note melody. When layout.json is absent
the program applies a tight centred crop with a simple border and no
invented labels.

Gate (checked before finishing):
  * whole PNG, at most 1,048,576 bytes, at most 1024 x 1024 px.

Dependencies: Python 3.13 standard library only, plus Pillow when it
is available. The grading sandbox may not have Pillow, so the program
degrades gracefully: without Pillow it validates the bundled asset
with the standard library and, if the asset already fits the gate,
copies it through unchanged (a plain sharp capture is a valid entry).
If Pillow is missing AND the asset does not already fit the gate, the
program exits non-zero rather than emitting an invalid file.
"""

import json
import os
import shutil
import struct
import sys

MAX_BYTES = 1_048_576
MAX_DIM = 1024

HERE = os.path.dirname(os.path.abspath(__file__))
ASSET_DIR = os.path.join(HERE, "assets")
ASSET_CANDIDATES = (
    os.path.join(ASSET_DIR, "first-note-screenshot.png"),
    os.path.join(ASSET_DIR, "first-note-screenshot.jpg"),
    os.path.join(ASSET_DIR, "first-note-screenshot.jpeg"),
)
LAYOUT_PATH = os.path.join(ASSET_DIR, "layout.json")

TITLE = "FIRST NOTE  ·  SYMPHONY Prelude  ·  Detail Passport"

# Frame geometry (pixels, on a canvas of at most 1024x1024).
BORDER = 10          # dark border around the whole image
TITLE_BAR_H = 46    # title strip at the top, inside the border
GUTTER = 10         # gap between title bar / border and the screenshot


def fail(msg):
    print("ERROR: " + msg, file=sys.stderr)
    return 1


def find_asset():
    """Return the path of the bundled real screenshot, or None."""
    for path in ASSET_CANDIDATES:
        if os.path.isfile(path):
            return path
    return None


def load_layout():
    """Return (crop, labels) from assets/layout.json, or defaults."""
    crop = {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0}
    labels = []
    if os.path.isfile(LAYOUT_PATH):
        try:
            with open(LAYOUT_PATH, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError) as exc:
            print("WARNING: ignoring unreadable layout.json: %s" % exc,
                  file=sys.stderr)
            return crop, labels
        if isinstance(data, dict):
            raw_crop = data.get("crop") or {}
            try:
                crop = {
                    "x": float(raw_crop.get("x", 0.0)),
                    "y": float(raw_crop.get("y", 0.0)),
                    "w": float(raw_crop.get("w", 1.0)),
                    "h": float(raw_crop.get("h", 1.0)),
                }
            except (TypeError, ValueError):
                print("WARNING: ignoring malformed crop in layout.json",
                      file=sys.stderr)
            raw_labels = data.get("labels") or []
            for item in raw_labels:
                if not isinstance(item, dict):
                    continue
                text = str(item.get("text", "")).strip()
                anchor = item.get("anchor")
                if not text or not isinstance(anchor, (list, tuple)) \
                        or len(anchor) != 2:
                    continue
                try:
                    ax, ay = float(anchor[0]), float(anchor[1])
                except (TypeError, ValueError):
                    continue
                side = str(item.get("side", "above")).lower()
                if side not in ("above", "below", "left", "right"):
                    side = "above"
                labels.append({"text": text, "anchor": (ax, ay),
                               "side": side})
    # Clamp the crop box into the unit square.
    crop["x"] = min(max(crop["x"], 0.0), 1.0)
    crop["y"] = min(max(crop["y"], 0.0), 1.0)
    crop["w"] = min(max(crop["w"], 0.01), 1.0 - crop["x"])
    crop["h"] = min(max(crop["h"], 0.01), 1.0 - crop["y"])
    return crop, labels


# ---------------------------------------------------------------- stdlib
# Image dimension parsing (no Pillow needed).

def png_dimensions(data):
    """(width, height) of a PNG byte string, or None if not a PNG."""
    if len(data) < 33 or data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    if data[12:16] != b"IHDR":
        return None
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def jpeg_dimensions(data):
    """(width, height) of a JPEG byte string, or None if not a JPEG."""
    if len(data) < 4 or data[:2] != b"\xff\xd8":
        return None
    pos = 2
    while pos + 9 < len(data):
        if data[pos] != 0xFF:
            pos += 1
            continue
        marker = data[pos + 1]
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                      0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            height, width = struct.unpack(">HH", data[pos + 5:pos + 9])
            return width, height
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
            pos += 2
            continue
        size = struct.unpack(">H", data[pos + 2:pos + 4])[0]
        pos += 2 + size
    return None


def image_dimensions(data):
    dims = png_dimensions(data)
    if dims is not None:
        return dims
    return jpeg_dimensions(data)


def validate_gate(path):
    """Check an output file against the competition gate.

    Returns (ok, size_bytes, width, height, detail).
    """
    try:
        size = os.path.getsize(path)
    except OSError as exc:
        return False, 0, 0, 0, "cannot stat output: %s" % exc
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError as exc:
        return False, size, 0, 0, "cannot read output: %s" % exc
    dims = image_dimensions(data)
    if dims is None:
        return False, size, 0, 0, "output is not a whole PNG or JPEG"
    width, height = dims
    if size > MAX_BYTES:
        return False, size, width, height, \
            "output is %d bytes, over the 1,048,576-byte cap" % size
    if width > MAX_DIM or height > MAX_DIM:
        return False, size, width, height, \
            "output is %dx%d, over the 1024x1024 cap" % (width, height)
    return True, size, width, height, "ok"


# ------------------------------------------------------- Pillow path

def build_with_pillow(asset_path, out_path, crop, labels):
    from PIL import Image, ImageDraw, ImageFont

    img = Image.open(asset_path)
    img = img.convert("RGB")
    sw, sh = img.size

    # Crop to the Detail Passport stamp region.
    left = int(round(crop["x"] * sw))
    top = int(round(crop["y"] * sh))
    right = int(round((crop["x"] + crop["w"]) * sw))
    bottom = int(round((crop["y"] + crop["h"]) * sh))
    img = img.crop((left, top, right, bottom))
    cw, ch = img.size

    # Content box: canvas minus border, title bar and gutters.
    content_w = MAX_DIM - 2 * BORDER
    content_h = MAX_DIM - 2 * BORDER - TITLE_BAR_H - GUTTER
    scale = min(content_w / cw, content_h / ch, 1.0)
    # Never upscale a small capture: keep it sharp at native size.
    new_w = max(1, int(round(cw * scale)))
    new_h = max(1, int(round(ch * scale)))
    if (new_w, new_h) != (cw, ch):
        img = img.resize((new_w, new_h), Image.LANCZOS)

    canvas_w = new_w + 2 * BORDER
    canvas_h = new_h + 2 * BORDER + TITLE_BAR_H + GUTTER
    canvas = Image.new("RGB", (canvas_w, canvas_h), (18, 18, 22))
    draw = ImageDraw.Draw(canvas)

    # Title bar.
    try:
        title_font = ImageFont.load_default(22)
    except TypeError:
        title_font = ImageFont.load_default()
    draw.text((canvas_w // 2, BORDER + TITLE_BAR_H // 2), TITLE,
              font=title_font, fill=(235, 235, 240), anchor="mm")

    # Screenshot, framed by a thin light rule.
    shot_x, shot_y = BORDER, BORDER + TITLE_BAR_H + GUTTER
    canvas.paste(img, (shot_x, shot_y))
    draw.rectangle([shot_x - 1, shot_y - 1,
                    shot_x + new_w, shot_y + new_h],
                   outline=(120, 120, 135), width=1)

    # Callout labels, only where layout.json placed them.
    try:
        label_font = ImageFont.load_default(18)
    except TypeError:
        label_font = ImageFont.load_default()
    for label in labels:
        ax = shot_x + label["anchor"][0] * new_w
        ay = shot_y + label["anchor"][1] * new_h
        side = label["side"]
        # Label text box.
        bbox = draw.textbbox((0, 0), label["text"], font=label_font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        pad = 6
        if side == "above":
            lx, ly = ax - tw / 2, ay - th - 26
            ex, ey = ax, ay - 8
        elif side == "below":
            lx, ly = ax - tw / 2, ay + 10
            ex, ey = ax, ay + 8
        elif side == "left":
            lx, ly = ax - tw - 26, ay - th / 2
            ex, ey = ax - 8, ay
        else:  # right
            lx, ly = ax + 20, ay - th / 2
            ex, ey = ax + 8, ay
        lx = min(max(lx, shot_x + 2), shot_x + new_w - tw - 2 * pad)
        ly = min(max(ly, shot_y + 2), shot_y + new_h - th - 2 * pad)
        draw.ellipse([ax - 4, ay - 4, ax + 4, ay + 4],
                     fill=(255, 196, 66), outline=(18, 18, 22))
        draw.line([(ax, ay), (ex, ey)], fill=(255, 196, 66), width=2)
        draw.rounded_rectangle(
            [lx - pad, ly - pad, lx + tw + pad, ly + th + pad],
            radius=4, fill=(18, 18, 22), outline=(255, 196, 66), width=1)
        draw.text((lx, ly), label["text"], font=label_font,
                  fill=(255, 196, 66))

    # Save, shrinking only if the byte cap forces it.
    scale_factor = 1.0
    while True:
        img_out = canvas if scale_factor == 1.0 else canvas.resize(
            (max(1, int(canvas_w * scale_factor)),
             max(1, int(canvas_h * scale_factor))), Image.LANCZOS)
        img_out.save(out_path, "PNG", optimize=True)
        if os.path.getsize(out_path) <= MAX_BYTES or scale_factor <= 0.4:
            break
        scale_factor *= 0.85
    return out_path


# ----------------------------------------------------- no-Pillow fallback

def build_without_pillow(asset_path, out_path):
    """Copy a gate-fitting asset through unchanged (stdlib only)."""
    with open(asset_path, "rb") as fh:
        data = fh.read()
    dims = image_dimensions(data)
    if dims is None:
        raise ValueError(
            "bundled asset is not a whole PNG or JPEG; cannot frame it "
            "without Pillow")
    width, height = dims
    if len(data) > MAX_BYTES:
        raise ValueError(
            "bundled asset is %d bytes (over the 1,048,576-byte cap) and "
            "Pillow is not available to re-encode it" % len(data))
    if width > MAX_DIM or height > MAX_DIM:
        raise ValueError(
            "bundled asset is %dx%d (over the 1024x1024 cap) and Pillow "
            "is not available to resize it" % (width, height))
    with open(out_path, "wb") as fh:
        fh.write(data)
    print("NOTE: Pillow not available — copied the real screenshot "
          "through unchanged (it already fits the gate).")
    return out_path


# ------------------------------------------------------------------ main

def main():
    out_dir = os.environ.get("OUTPUT_DIR", "/output")
    asset_path = find_asset()
    if asset_path is None:
        print("ERROR: real screenshot not found: "
              "assets/first-note-screenshot.png is missing.", file=sys.stderr)
        print("The FIRST NOTE badge screenshot has not been captured yet. "
              "See assets/README.md for the exact unblock steps. "
              "Refusing to emit a placeholder or rendered badge.",
              file=sys.stderr)
        return 1

    crop, labels = load_layout()
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "entry.png")

    try:
        from PIL import Image  # noqa: F401  (availability probe)
        have_pillow = True
    except ImportError:
        have_pillow = False

    try:
        if have_pillow:
            build_with_pillow(asset_path, out_path, crop, labels)
        else:
            build_without_pillow(asset_path, out_path)
    except Exception as exc:  # never emit a broken/invalid file
        print("ERROR: failed to build entry.png: %s" % exc, file=sys.stderr)
        try:
            if os.path.isfile(out_path):
                os.remove(out_path)
        except OSError:
            pass
        return 1

    ok, size, width, height, detail = validate_gate(out_path)
    print("output: %s" % out_path)
    print("size: %d bytes" % size)
    print("dimensions: %dx%d" % (width, height))
    print("gate: %s" % ("PASS" if ok else "FAIL — " + detail))
    if not ok:
        try:
            os.remove(out_path)
        except OSError:
            pass
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

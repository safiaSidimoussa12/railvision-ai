from __future__ import annotations

import zlib

import numpy as np
from PIL import Image, ImageDraw, ImageFont

PALETTE = ["#FF5252", "#FFB300", "#00E676", "#40C4FF", "#E040FB", "#FF6E40", "#B2FF59", "#18FFFF"]


def color_for(class_name: str) -> str:
    """Stable colour per class name (same in the viewer, stored images and exports)."""
    return PALETTE[zlib.crc32(class_name.encode()) % len(PALETTE)]


def draw_detections(image_rgb: np.ndarray, detections) -> np.ndarray:
    img = Image.fromarray(image_rgb)
    d = ImageDraw.Draw(img)
    font = ImageFont.load_default()
    w = max(2, round(max(img.size) / 400))
    for det in detections:
        c = color_for(det.class_name)
        x1, y1, x2, y2 = det.bbox_xyxy
        d.rectangle([x1, y1, x2, y2], outline=c, width=w)
        label = f"{det.class_name} {det.confidence:.2f}"
        tb = d.textbbox((x1, y1), label, font=font)
        d.rectangle([tb[0], tb[1] - 2, tb[2] + 2, tb[3] + 1], fill=c)
        d.text((x1 + 1, y1), label, fill="black", font=font)
    return np.array(img)

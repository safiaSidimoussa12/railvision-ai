from __future__ import annotations

import numpy as np
from PIL import Image
from PySide6.QtGui import QImage, QPixmap


def rgb_to_qimage(arr: np.ndarray) -> QImage:
    arr = np.ascontiguousarray(arr)
    h, w, _ = arr.shape
    return QImage(arr.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()


def mask_to_qimage(mask: np.ndarray, rgba=(0, 170, 255, 90)) -> QImage:
    h, w = mask.shape
    out = np.zeros((h, w, 4), np.uint8)
    out[mask] = rgba
    return QImage(out.data, w, h, 4 * w, QImage.Format.Format_RGBA8888).copy()


def thumbnail_pixmap(path: str, size: int) -> QPixmap:
    with Image.open(path) as im:
        im.thumbnail((size, size))
        rgb = np.array(im.convert("RGB"))
    return QPixmap.fromImage(rgb_to_qimage(rgb))


def image_info(path: str) -> dict:
    with Image.open(path) as im:
        return {"width": im.width, "height": im.height, "format": im.format or "?"}

"""Build the Windows app icon from the openEMS logo.

The source is ``assets/logo.svg``, the vector version of the supplied
``assets/openems_logo.png`` (the original ``OpenEMS_Logo.png``).  The icon uses
the wave symbol alone at 16-32 px where the word mark would be an unreadable
smudge, and the full logo from 48 px up.  All sizes are rendered from the
vector source; no blurry upscaling.

Outputs:
  * ``assets/app_icon.ico`` - multi-size Windows icon (16..256)
  * ``assets/app_icon.png`` - 256 px preview used by the app
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402
from PySide6.QtCore import QByteArray, QRectF, Qt  # noqa: E402
from PySide6.QtGui import QGuiApplication, QImage, QPainter  # noqa: E402
from PySide6.QtSvg import QSvgRenderer  # noqa: E402

ROOT = Path(__file__).resolve().parent
SVG = ROOT / "assets" / "logo.svg"
OUT_ICO = ROOT / "assets" / "app_icon.ico"
OUT_PNG = ROOT / "assets" / "app_icon.png"
SIZES = (16, 24, 32, 48, 64, 128, 256)
SMALL_MAX = 32  # wave symbol only up to this size


def _pil_from_qimage(img: QImage) -> Image.Image:
    return Image.frombuffer(
        "RGBA",
        (img.width(), img.height()),
        bytes(img.constBits()),
        "raw",
        "RGBA",
        0,
        1,
    )


def _render(svg_bytes: bytes, width: int = 1024, height: int = 768) -> Image.Image:
    renderer = QSvgRenderer(QByteArray(svg_bytes))
    if not renderer.isValid():
        raise RuntimeError("invalid SVG")
    img = QImage(width, height, QImage.Format.Format_RGBA8888)
    img.fill(Qt.GlobalColor.transparent)
    painter = QPainter(img)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    renderer.render(painter, QRectF(0, 0, width, height))
    painter.end()
    return _pil_from_qimage(img)


def _crop_alpha(im: Image.Image) -> Image.Image:
    alpha = np.asarray(im.getchannel("A"))
    ys, xs = np.where(alpha > 8)
    if len(xs) == 0:
        raise RuntimeError("empty SVG render")
    return im.crop(
        (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
    )


def _fit(im: Image.Image, width: int, height: int) -> Image.Image:
    scale = min(width / im.width, height / im.height)
    return im.resize(
        (max(1, round(im.width * scale)), max(1, round(im.height * scale))),
        Image.Resampling.LANCZOS,
    )


def _tile(logo: Image.Image, size: int, pad: float) -> Image.Image:
    """White rounded tile with a subtle border and the logo centred."""
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    mask = Image.new("L", (size, size), 0)
    radius = max(2, round(size * 0.16))
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, size - 1, size - 1), radius=radius, fill=255
    )
    canvas.alpha_composite(
        Image.new("RGBA", (size, size), (255, 255, 255, 255))
    )
    canvas.putalpha(mask)
    border = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(border).rounded_rectangle(
        (0, 0, size - 1, size - 1),
        radius=radius,
        outline=(190, 201, 216, 255),
        width=max(1, round(size / 128)),
    )
    canvas.alpha_composite(border)
    box = max(1, round(size * (1 - 2 * pad)))
    fitted = _fit(logo, box, box)
    canvas.alpha_composite(
        fitted, ((size - fitted.width) // 2, (size - fitted.height) // 2)
    )
    return canvas


def main() -> int:
    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])
    if app is None:  # pragma: no cover - only fails without a Qt platform
        print("could not create QGuiApplication")
        return 1
    if not SVG.is_file():
        print(f"missing {SVG}")
        return 1

    text = SVG.read_text(encoding="utf-8")
    full = _crop_alpha(_render(text.encode("utf-8")))

    # The SVG's text is two paths ("open" and "EMS"); keep only the 3 wave
    # paths for the compact 16-32 px variants.
    arcs_text = text
    for path_id in ("j", "k"):
        arcs_text, n = re.subn(
            rf'<path id="{path_id}"[^>]*/>', "", arcs_text, count=1
        )
        if n != 1:
            raise RuntimeError(f"SVG text path {path_id!r} not found")
    arcs = _crop_alpha(_render(arcs_text.encode("utf-8")))

    frames = {}
    for size in SIZES:
        if size <= SMALL_MAX:
            frames[size] = _tile(arcs, size, pad=0.10)
        else:
            frames[size] = _tile(full, size, pad=0.06)

    OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    frames[256].save(OUT_PNG)
    frames[256].save(
        OUT_ICO,
        format="ICO",
        sizes=[(size, size) for size in SIZES],
        append_images=[frames[size] for size in SIZES if size != 256],
    )
    print(f"wrote {OUT_ICO} ({OUT_ICO.stat().st_size} bytes)")
    print(f"wrote {OUT_PNG}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

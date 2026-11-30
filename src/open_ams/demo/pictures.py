# SPDX-License-Identifier: AGPL-3.0-or-later
"""Invented pictures for the demo (#135): PNGs drawn with Pillow from the demo's seeded generator, stored as Wagtail
images through the default storage. No photographs, no outside files."""

import io
import random

from django.core.files.images import ImageFile
from PIL import Image as PILImage
from PIL import ImageDraw, ImageFont


def _png(draw_on, size: tuple[int, int], background: str) -> bytes:
    canvas = PILImage.new("RGB", size, background)
    draw_on(ImageDraw.Draw(canvas))
    out = io.BytesIO()
    canvas.save(out, "PNG", optimize=True)
    return out.getvalue()


def _hex(colour: str) -> tuple[int, int, int]:
    return int(colour[1:3], 16), int(colour[3:5], 16), int(colour[5:7], 16)


def _mix(a: str, b: str, t: float) -> tuple[int, int, int]:
    return tuple(round(x + (y - x) * t) for x, y in zip(_hex(a), _hex(b), strict=True))  # type: ignore[return-value]


def scene_png(rng: random.Random, colours: tuple[str, str], size: tuple[int, int] = (1200, 675)) -> bytes:
    """A landscape of hills and a sun: sky fading from one colour to the other, three rows of hills."""
    width, height = size
    sky, land = colours

    def paint(draw: ImageDraw.ImageDraw) -> None:
        for y in range(height):
            draw.line([(0, y), (width, y)], fill=_mix("#ffffff", sky, 0.25 + 0.5 * y / height))
        r = rng.randint(height // 12, height // 7)
        cx, cy = rng.randint(r, width - r), rng.randint(r, height // 3)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=_mix("#ffffff", "#f2c14e", 0.8))
        for row in range(3):
            base = height * (0.55 + 0.15 * row)
            points = [(0, height)]
            for x in range(0, width + 100, 100):
                points.append((x, base - rng.randint(0, height // 6)))
            points.append((width, height))
            draw.polygon(points, fill=_mix(sky, land, 0.5 + 0.25 * row))

    return _png(paint, size, colours[0])


def logo_png(initials: str, brand: str, text: str, size: int = 256) -> bytes:
    """A round badge with the association's initials."""

    def paint(draw: ImageDraw.ImageDraw) -> None:
        draw.ellipse([8, 8, size - 8, size - 8], fill=text)
        draw.ellipse([20, 20, size - 20, size - 20], fill=brand)
        font = ImageFont.load_default(size=size // 3)
        draw.text((size / 2, size / 2), initials, fill=text, font=font, anchor="mm")

    return _png(paint, (size, size), brand)


def wagtail_image(title: str, data: bytes, *, description: str = ""):
    """Store ``data`` (a PNG) as a Wagtail image in the root collection."""
    from wagtail.images import get_image_model
    from wagtail.models import Collection

    image_model = get_image_model()
    collection = Collection.objects.filter(depth=1).first() or Collection.add_root(name="Root")
    name = title.lower().replace(" ", "-") + ".png"
    return image_model.objects.create(
        title=title, description=description, collection=collection, file=ImageFile(io.BytesIO(data), name=name)
    )

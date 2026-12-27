"""Turns any upload into one clean JPEG: upright, no hidden location data, first page only."""
import io

import pypdfium2
from PIL import Image, ImageFilter, ImageOps, ImageStat

from .errors import AppError

MAX_BYTES = 10 * 1024 * 1024
MAX_SIDE, MIN_SIDE = 2600, 500
MIN_SHARPNESS = 12  # shortcut: tuned on generated papers only, re-tune on 20 real phone photos
# On 27 December 2026 a photo at 15 gave a wrong certificate number with 95% confidence. At 23 all details were right.
CLEAR_SHARPNESS = 20
Image.MAX_IMAGE_PIXELS = 60_000_000


def clean_image(data: bytes) -> bytes:
    if not data:
        raise AppError("FILE_EMPTY", "This file is empty. Please choose it again.")
    if len(data) > MAX_BYTES:
        raise AppError("FILE_TOO_LARGE", "This file is larger than 10 MB. Please take a smaller photo.", 413)
    try:
        if data[:5] == b"%PDF-":
            image = pypdfium2.PdfDocument(data)[0].render(scale=2).to_pil()
        else:
            image = Image.open(io.BytesIO(data), formats=["JPEG", "PNG"])
            image = ImageOps.exif_transpose(image)
        image = image.convert("RGB")
    except Exception as error:
        raise AppError("FILE_NOT_READABLE", "We can't open this file. Please use a JPG, PNG or PDF.") from error
    if min(image.size) < MIN_SIDE:
        raise AppError("IMAGE_TOO_SMALL", "This picture is too small to read. Please move closer and take it again.")
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    if sharpness(image) < MIN_SHARPNESS:
        raise AppError("IMAGE_TOO_BLURRY", "This photo is blurry. Please take it again in better light.", retryable=True)
    out = io.BytesIO()
    image.save(out, "JPEG", quality=90)
    return out.getvalue()


def is_soft(jpeg: bytes) -> bool:
    """Readable, but not sharp enough to trust how sure the reader says it is."""
    return sharpness(Image.open(io.BytesIO(jpeg))) < CLEAR_SHARPNESS


def sharpness(image):
    small = image.convert("L")
    small.thumbnail((1000, 1000))
    return ImageStat.Stat(small.filter(ImageFilter.FIND_EDGES).crop((2, 2, small.width - 2, small.height - 2))).stddev[0]

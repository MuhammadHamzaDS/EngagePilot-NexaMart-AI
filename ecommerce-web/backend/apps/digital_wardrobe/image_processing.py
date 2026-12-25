
from io import BytesIO

from PIL import (
    Image,
    ImageOps,
    UnidentifiedImageError,
    features,
)

from django.core.files.base import ContentFile


MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_PIXELS = 20_000_000
MAX_DIMENSION = 1600
MIN_DIMENSION = 100

ALLOWED_FORMATS = {
    "JPEG",
    "PNG",
    "WEBP",
}


class WardrobeImageError(ValueError):
    pass


def process_wardrobe_image(upload):

    if upload is None:
        raise WardrobeImageError(
            "Please select a clothing image."
        )

    if not features.check("webp"):
        raise WardrobeImageError(
            "WebP processing is unavailable."
        )

    if getattr(upload, "size", 0) > MAX_UPLOAD_BYTES:
        raise WardrobeImageError(
            "Maximum image size is 10 MB."
        )

    upload.seek(0)

    raw = upload.read(MAX_UPLOAD_BYTES + 1)

    if not raw:
        raise WardrobeImageError(
            "The image is empty."
        )

    if len(raw) > MAX_UPLOAD_BYTES:
        raise WardrobeImageError(
            "Maximum image size is 10 MB."
        )

    try:

        with Image.open(BytesIO(raw)) as image:

            if image.format not in ALLOWED_FORMATS:
                raise WardrobeImageError(
                    "Upload a JPG, PNG or WebP image."
                )

            if image.width * image.height > MAX_PIXELS:
                raise WardrobeImageError(
                    "Maximum resolution is 20 megapixels."
                )

            if min(image.size) < MIN_DIMENSION:
                raise WardrobeImageError(
                    "Minimum image dimensions are 100 x 100."
                )

            if getattr(image, "is_animated", False):
                raise WardrobeImageError(
                    "Animated images are not supported."
                )

            image.verify()

        with Image.open(BytesIO(raw)) as image:

            image = ImageOps.exif_transpose(image)

            image.thumbnail(
                (MAX_DIMENSION, MAX_DIMENSION),
                Image.Resampling.LANCZOS,
            )

            if (
                image.mode in ("RGBA", "LA")
                or "transparency" in image.info
            ):

                image = image.convert("RGBA")

                background = Image.new(
                    "RGB",
                    image.size,
                    (255, 255, 255),
                )

                background.paste(
                    image,
                    mask=image.getchannel("A"),
                )

                image = background

            else:

                image = image.convert("RGB")

            clean_image = Image.new(
                "RGB",
                image.size,
            )

            clean_image.paste(image)

            output = BytesIO()

            clean_image.save(
                output,
                format="WEBP",
                quality=88,
                method=5,
            )

            processed = output.getvalue()

            if len(processed) > MAX_UPLOAD_BYTES:
                raise WardrobeImageError(
                    "The optimized image is too large."
                )

            return {
                "file": ContentFile(
                    processed,
                    name="wardrobe.webp",
                ),
                "width": clean_image.width,
                "height": clean_image.height,
                "original_bytes": len(raw),
                "processed_bytes": len(processed),
                "format": "WEBP",
            }

    except WardrobeImageError:
        raise

    except (
        UnidentifiedImageError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        OSError,
        ValueError,
        SyntaxError,
        EOFError,
    ) as exc:

        raise WardrobeImageError(
            "Invalid or corrupted image."
        ) from exc

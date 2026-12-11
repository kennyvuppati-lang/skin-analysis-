"""Decoding and validation of client-supplied images.

Everything here treats the input as hostile: sizes are checked before decoding,
only known formats are accepted, and decoder errors never reach the client.
"""

import base64
import binascii
import io
import warnings

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from .errors import ApiError

ALLOWED_FORMATS = ('JPEG', 'PNG', 'WEBP')


def decode_image(encoded, config, index):
    """Decode one base64 string (raw, or a data URI) into an RGB uint8 array.

    `index` is the position of the image in the request, used in error messages.
    """
    label = f'images[{index}]'

    if not isinstance(encoded, str) or not encoded:
        raise ApiError(400, 'invalid_image', f'{label} must be a non-empty base64 string')

    if encoded.startswith('data:'):
        header, separator, encoded = encoded.partition(',')
        if not separator or not header.endswith(';base64'):
            raise ApiError(400, 'invalid_image', f'{label} is not a base64 data URI')

    # Reject oversized input before spending memory on decoding it.
    if len(encoded) * 3 // 4 > config.max_image_bytes + 3:
        raise ApiError(413, 'image_too_large', f'{label} exceeds {config.max_image_bytes} bytes')

    try:
        raw = base64.b64decode(''.join(encoded.split()), validate=True)
    except (binascii.Error, ValueError):
        raise ApiError(400, 'invalid_base64', f'{label} is not valid base64') from None

    if len(raw) > config.max_image_bytes:
        raise ApiError(413, 'image_too_large', f'{label} exceeds {config.max_image_bytes} bytes')

    try:
        with warnings.catch_warnings():
            # Pillow only warns for moderately oversized images; treat that as an error too.
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            image = Image.open(io.BytesIO(raw), formats=ALLOWED_FORMATS)

            # The header is parsed at this point but pixel data is not yet decoded.
            width, height = image.size
            if width * height > config.max_image_pixels:
                raise ApiError(413, 'image_too_large', f'{label} exceeds {config.max_image_pixels} pixels')
            if min(width, height) < config.min_image_side:
                raise ApiError(
                    422, 'image_too_small',
                    f'{label} is {width}x{height}; each side must be at least {config.min_image_side} pixels',
                )

            # Apply the camera orientation tag, then drop alpha, palettes and other modes.
            image = ImageOps.exif_transpose(image).convert('RGB')
    except ApiError:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning,
            OSError, ValueError, SyntaxError):
        raise ApiError(
            400, 'invalid_image', f'{label} is not a readable JPEG, PNG or WebP image'
        ) from None

    if max(image.size) > config.analysis_max_side:
        image.thumbnail((config.analysis_max_side, config.analysis_max_side), Image.Resampling.LANCZOS)

    return np.ascontiguousarray(np.asarray(image, dtype=np.uint8))

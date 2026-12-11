"""Service configuration, read once from environment variables at start-up."""

import os
from dataclasses import dataclass, field

MEGABYTE = 1024 * 1024


def _env_int(name, default):
    raw = os.environ.get(name)
    if raw is None or raw.strip() == '':
        return default
    try:
        value = int(raw)
    except ValueError:
        raise RuntimeError(f'{name} must be an integer, got {raw!r}') from None
    if value <= 0:
        raise RuntimeError(f'{name} must be positive, got {value}')
    return value


def _env_bool(name, default=False):
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in ('1', 'true', 'yes', 'on')


@dataclass(frozen=True)
class Config:
    # Accepted API keys. Several keys allow rotation without downtime.
    api_keys: frozenset = field(default_factory=frozenset)
    # Local development only. The service refuses to start without keys unless this is set.
    auth_disabled: bool = False
    # Serves the demonstration page at /demo. Local demonstrations only; off by default.
    demo_ui: bool = False

    # Refuses unusable photographs (blurred, far too dark, washed out, tiny) with HTTP 422.
    # When off, the quality issues are still reported in every response.
    quality_enforced: bool = True

    max_images: int = 2
    max_image_bytes: int = 10 * MEGABYTE
    # Decoded pixel count limit; protects against decompression bombs.
    max_image_pixels: int = 40_000_000
    min_image_side: int = 64
    # Images are downscaled so the longest side is at most this before analysis.
    analysis_max_side: int = 1024
    log_level: str = 'INFO'

    @property
    def max_request_bytes(self):
        # Base64 inflates binary data by 4/3; allow a small margin for the JSON envelope.
        return int(self.max_images * self.max_image_bytes * 4 / 3) + 64 * 1024

    @classmethod
    def from_env(cls):
        keys = frozenset(
            key.strip() for key in os.environ.get('ANALYSIS_API_KEYS', '').split(',') if key.strip()
        )
        return cls(
            api_keys=keys,
            auth_disabled=_env_bool('ANALYSIS_AUTH_DISABLED'),
            demo_ui=_env_bool('ANALYSIS_DEMO_UI'),
            quality_enforced=_env_bool('ANALYSIS_QUALITY_ENFORCED', cls.quality_enforced),
            max_images=_env_int('ANALYSIS_MAX_IMAGES', cls.max_images),
            max_image_bytes=_env_int('ANALYSIS_MAX_IMAGE_BYTES', cls.max_image_bytes),
            max_image_pixels=_env_int('ANALYSIS_MAX_IMAGE_PIXELS', cls.max_image_pixels),
            min_image_side=_env_int('ANALYSIS_MIN_IMAGE_SIDE', cls.min_image_side),
            analysis_max_side=_env_int('ANALYSIS_MAX_SIDE', cls.analysis_max_side),
            log_level=os.environ.get('LOG_LEVEL', cls.log_level).upper(),
        )

    def validate(self):
        if not self.api_keys and not self.auth_disabled:
            raise RuntimeError(
                'No API keys configured. Set ANALYSIS_API_KEYS, or set ANALYSIS_AUTH_DISABLED=true '
                'for local development only.'
            )
        short = [key for key in self.api_keys if len(key) < 32]
        if short:
            raise RuntimeError('Every key in ANALYSIS_API_KEYS must be at least 32 characters long.')

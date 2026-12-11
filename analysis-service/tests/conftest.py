"""Shared fixtures. All images are synthetic, so the tests need no patient data."""

import base64
import io

import cv2
import numpy as np
import pytest
from PIL import Image

from app import create_app
from app.config import Config

API_KEY = 'test-key-0123456789abcdef0123456789abcdef'
SKIN = (224, 172, 138)
BROWN = (120, 72, 40)


def make_skin(height=480, width=640, base=SKIN, noise=4, seed=0):
    rng = np.random.default_rng(seed)
    image = np.full((height, width, 3), base, np.float32) + rng.normal(0, noise, (height, width, 3))
    return np.clip(image, 0, 255).astype(np.uint8)


def make_circle(color=BROWN):
    image = make_skin()
    cv2.circle(image, (320, 240), 90, color, -1)
    return image


def make_ellipse(angle):
    image = make_skin()
    cv2.ellipse(image, (320, 240), (120, 60), angle, 0, 360, BROWN, -1)
    return image


def make_l_shape():
    image = make_skin()
    cv2.rectangle(image, (240, 150), (300, 340), (90, 55, 35), -1)
    cv2.rectangle(image, (240, 280), (420, 340), (90, 55, 35), -1)
    return image


def encode(array, image_format='JPEG', data_uri=True, mode=None):
    """Encode an array as base64, optionally wrapped in a data URI."""
    image = Image.fromarray(array)
    if mode:
        image = image.convert(mode)
    buffer = io.BytesIO()
    image.save(buffer, format=image_format, quality=95)
    encoded = base64.b64encode(buffer.getvalue()).decode('ascii')
    if data_uri:
        return f'data:image/{image_format.lower()};base64,{encoded}'
    return encoded


@pytest.fixture(scope='session')
def app():
    return create_app(Config(api_keys=frozenset({API_KEY})))


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def auth():
    return {'X-API-Key': API_KEY}

"""Face and facial landmark detection with the OpenCV YuNet model.

Model:    face_detection_yunet_2023mar.onnx (see app/models/README.md)
Source:   OpenCV Model Zoo, https://github.com/opencv/opencv_zoo
Licence:  MIT (copy in app/models/face_detection_yunet.LICENSE)

The detector only LOCATES a face and five landmarks (eyes, nose tip, mouth
corners). It does not identify a person and produces no biometric template,
and nothing it returns is stored or logged by this service.

SECURITY
The model file is a third-party binary, so its SHA-256 digest is pinned below
and checked at start-up. The service refuses to start when the file is missing
or differs from the reviewed version. Update the digest only together with a
deliberate, reviewed model upgrade.
"""

import hashlib
import math
import os
import threading
from dataclasses import dataclass

import cv2
import numpy as np

MODEL_FILE_NAME = 'face_detection_yunet_2023mar.onnx'
MODEL_SHA256 = '8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4'
MODEL_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'models', MODEL_FILE_NAME)

# Detections below this confidence are discarded. Engineering default, not tuned on client data.
CONFIDENCE_THRESHOLD = 0.7
NMS_THRESHOLD = 0.3
MAX_CANDIDATES = 50


class FaceModelError(RuntimeError):
    """The face detection model is missing or is not the reviewed file."""


@dataclass(frozen=True)
class Face:
    """One detected face. All coordinates are pixels in the image passed to `detect`.

    "Right" and "left" follow the model's convention: the person's own right and left,
    so the right eye appears on the left side of a non-mirrored photograph.
    """
    left: float
    top: float
    width: float
    height: float
    right_eye: tuple
    left_eye: tuple
    nose: tuple
    mouth_right: tuple
    mouth_left: tuple
    confidence: float

    @property
    def area(self):
        return self.width * self.height

    @property
    def eye_distance(self):
        return math.dist(self.right_eye, self.left_eye)


def read_verified_model(model_path, expected_sha256, description):
    """Return the bytes of a model file as a uint8 array after checking its SHA-256 digest.

    The caller builds the network from the returned bytes, not by re-reading the path, so
    the file cannot be swapped between the integrity check and the load.
    """
    try:
        with open(model_path, 'rb') as model_file:
            model_bytes = model_file.read()
    except OSError:
        raise FaceModelError(f'{description} model not found at {model_path}') from None

    digest = hashlib.sha256(model_bytes).hexdigest()
    if digest != expected_sha256:
        raise FaceModelError(
            f'{description} model at {model_path} has SHA-256 {digest}, expected {expected_sha256}. '
            'The file is corrupt or is not the reviewed version.'
        )
    return np.frombuffer(model_bytes, np.uint8)


class FaceDetector:
    """Locates faces in RGB images. One instance is safe to share between threads."""

    def __init__(self, model_path=MODEL_PATH, expected_sha256=MODEL_SHA256):
        self._model_buffer = read_verified_model(model_path, expected_sha256, 'Face detection')
        # Built on first use: Gunicorn loads the application before forking its workers, and
        # an OpenCV network must be created in the process that runs it.
        self._network = None
        self._network_process_id = None
        # The OpenCV detector keeps per-call state (the input size), so calls are serialised.
        self._lock = threading.Lock()

    def _get_network(self):
        if self._network is None or self._network_process_id != os.getpid():
            self._network = cv2.FaceDetectorYN.create(
                'onnx', self._model_buffer, np.empty(0, np.uint8), (320, 320),
                CONFIDENCE_THRESHOLD, NMS_THRESHOLD, MAX_CANDIDATES,
            )
            self._network_process_id = os.getpid()
        return self._network

    def detect(self, image_rgb):
        """Return the faces found in an RGB uint8 image, largest first."""
        if image_rgb.ndim != 3 or image_rgb.shape[2] != 3 or image_rgb.dtype != np.uint8:
            raise ValueError('image must be an RGB uint8 array of shape (H, W, 3)')

        image_bgr = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR)
        height, width = image_bgr.shape[:2]
        with self._lock:
            network = self._get_network()
            network.setInputSize((width, height))
            _, rows = network.detect(image_bgr)

        if rows is None:
            return []
        faces = [self._to_face(row) for row in rows]
        return sorted(faces, key=lambda face: face.area, reverse=True)

    @staticmethod
    def _to_face(row):
        # Row layout: box x, y, width, height; five (x, y) landmarks; confidence.
        values = [float(value) for value in row]
        points = [(values[index], values[index + 1]) for index in range(4, 14, 2)]
        return Face(
            left=values[0], top=values[1], width=values[2], height=values[3],
            right_eye=points[0], left_eye=points[1], nose=points[2],
            mouth_right=points[3], mouth_left=points[4], confidence=values[14],
        )

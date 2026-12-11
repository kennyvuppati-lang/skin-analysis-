"""Dense facial landmarks (468 points) with the MediaPipe Face Mesh model.

Model:    face_landmark.tflite (see app/models/README.md)
Source:   Google MediaPipe, https://github.com/google-ai-edge/mediapipe
Licence:  Apache 2.0 (copy in app/models/face_landmark.LICENSE)

The model runs inside OpenCV, so the service needs no additional package.

PRIVACY
The landmarks describe the geometry of a face. The service uses them only to
place skin regions (forehead, cheeks, and so on) for the current request. They
are not used to identify a person, are never stored or logged, and are not
returned to the caller; only the coarse region outlines are.

SECURITY
The model file is a third-party binary. Its SHA-256 digest is pinned below and
checked at start-up, in the same way as the face detection model.
"""

import math
import os
import threading

import cv2
import numpy as np

from .face_detector import read_verified_model

MODEL_FILE_NAME = 'face_landmark.tflite'
MODEL_SHA256 = '1055cb9d4a9ca8b8c688902a3a5194311138ba256bcc94e336d8373a5f30c814'
MODEL_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'models', MODEL_FILE_NAME)

LANDMARK_COUNT = 468
# The model takes a square RGB crop of this side, with values from 0 to 1.
INPUT_SIDE = 192
# The crop is this many times the larger side of the detected face box, as the model was
# trained on crops with a margin around the face.
CROP_SCALE = 1.5
# The model also reports whether the crop contains a face. Below this probability the
# landmarks are discarded. Engineering default, not tuned on client data.
MIN_FACE_PROBABILITY = 0.5


class FaceLandmarkDetector:
    """Places 468 landmarks on a face found by FaceDetector. Safe to share between threads."""

    def __init__(self, model_path=MODEL_PATH, expected_sha256=MODEL_SHA256):
        self._model_buffer = read_verified_model(model_path, expected_sha256, 'Face landmark')
        # Built on first use in each process: Gunicorn loads the application before forking
        # its workers, and an OpenCV network must be created in the process that runs it.
        self._network = None
        self._network_process_id = None
        # An OpenCV network keeps its input between setInput and forward, so calls are serialised.
        self._lock = threading.Lock()

    def _get_network(self):
        if self._network is None or self._network_process_id != os.getpid():
            self._network = cv2.dnn.readNetFromTFLite(self._model_buffer)
            self._network_process_id = os.getpid()
        return self._network

    def locate(self, image_rgb, face):
        """Return a (468, 2) float32 array of (x, y) pixel positions, or None.

        `face` is a Face from FaceDetector for the same image. None is returned when the
        model does not confirm a face in the crop.
        """
        if image_rgb.ndim != 3 or image_rgb.shape[2] != 3 or image_rgb.dtype != np.uint8:
            raise ValueError('image must be an RGB uint8 array of shape (H, W, 3)')

        to_crop = self._crop_transform(face)
        crop = cv2.warpAffine(image_rgb, to_crop, (INPUT_SIDE, INPUT_SIDE),
                              flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        # Layout expected by OpenCV: batch, channels, height, width.
        blob = np.ascontiguousarray((crop.astype(np.float32) / 255.0).transpose(2, 0, 1)[None])

        with self._lock:
            network = self._get_network()
            network.setInput(blob)
            outputs = network.forward(network.getUnconnectedOutLayersNames())

        # The outputs are told apart by size: 468 x (x, y, z) coordinates, and one face score.
        coordinates = next((output for output in outputs if output.size == LANDMARK_COUNT * 3), None)
        face_score = next((output for output in outputs if output.size == 1), None)
        if coordinates is None or face_score is None:
            raise RuntimeError('The face landmark model returned an unexpected output layout')

        face_logit = float(face_score.reshape(-1)[0])
        if 1.0 / (1.0 + math.exp(-face_logit)) < MIN_FACE_PROBABILITY:
            return None

        crop_points = coordinates.reshape(LANDMARK_COUNT, 3)[:, :2].astype(np.float32)
        to_image = cv2.invertAffineTransform(to_crop)
        return crop_points @ to_image[:, :2].T + to_image[:, 2]

    @staticmethod
    def _crop_transform(face):
        """Affine matrix that maps the image onto the model's input crop.

        The crop is centred on the face box and rotated so that the line between the eyes is
        horizontal, because the model expects an upright face.
        """
        centre_x = face.left + face.width / 2
        centre_y = face.top + face.height / 2
        eye_dx = face.left_eye[0] - face.right_eye[0]
        eye_dy = face.left_eye[1] - face.right_eye[1]
        angle = math.atan2(eye_dy, eye_dx)
        scale = INPUT_SIDE / (CROP_SCALE * max(face.width, face.height))
        cos, sin = scale * math.cos(angle), scale * math.sin(angle)
        # Rotate by -angle about the face centre, scale, then move the centre to the crop centre.
        return np.array([
            [cos, sin, INPUT_SIDE / 2 - (cos * centre_x + sin * centre_y)],
            [-sin, cos, INPUT_SIDE / 2 - (-sin * centre_x + cos * centre_y)],
        ], np.float32)

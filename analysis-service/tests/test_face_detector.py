"""Tests for the face detector.

The only photograph used is the public-domain NASA portrait that ships with
scikit-image (`skimage.data.astronaut`). No user or patient data is involved.
"""

import numpy as np
import pytest
from skimage import data

from app.analysis.face_detector import MODEL_PATH, FaceDetector, FaceModelError
from app.analysis.skin_parameters import SkinParameterAnalyzer

from .conftest import make_skin


@pytest.fixture(scope='module')
def detector():
    return FaceDetector()


@pytest.fixture(scope='module')
def portrait():
    return np.ascontiguousarray(data.astronaut())


def test_finds_the_face_and_plausible_landmarks(detector, portrait):
    faces = detector.detect(portrait)

    assert len(faces) == 1
    face = faces[0]
    assert face.confidence >= 0.7
    # Every landmark lies inside the face box.
    for x, y in (face.right_eye, face.left_eye, face.nose, face.mouth_right, face.mouth_left):
        assert face.left <= x <= face.left + face.width
        assert face.top <= y <= face.top + face.height
    # The person's right eye is on the left of the photograph, and the eyes are above the mouth.
    assert face.right_eye[0] < face.left_eye[0]
    assert max(face.right_eye[1], face.left_eye[1]) < min(face.mouth_right[1], face.mouth_left[1])
    assert face.eye_distance > 20


def test_finds_no_face_in_a_plain_skin_close_up(detector):
    assert detector.detect(make_skin()) == []


def test_detection_is_deterministic_and_does_not_modify_the_input(detector, portrait):
    original = portrait.copy()

    assert detector.detect(portrait) == detector.detect(portrait)
    assert np.array_equal(portrait, original)


def test_rejects_an_image_that_is_not_rgb_uint8(detector):
    with pytest.raises(ValueError):
        detector.detect(np.zeros((100, 100), np.uint8))
    with pytest.raises(ValueError):
        detector.detect(np.zeros((100, 100, 3), np.float32))


def test_refuses_a_model_file_that_fails_the_integrity_check():
    with pytest.raises(FaceModelError, match='SHA-256'):
        FaceDetector(MODEL_PATH, expected_sha256='0' * 64)


def test_refuses_a_missing_model_file(tmp_path):
    with pytest.raises(FaceModelError, match='not found'):
        FaceDetector(str(tmp_path / 'absent.onnx'))


def test_analyzer_scores_the_under_eye_area_on_a_real_portrait(detector, portrait):
    result = SkinParameterAnalyzer(detector).analyze_image(portrait)

    assert result['face_detected'] is True
    assert result['skin_detected'] is True
    assert result['parameters']['under_eye']['assessed'] is True
    assert 0 <= result['parameters']['under_eye']['score'] <= 100


def test_analyzer_reports_no_face_on_a_skin_close_up(detector):
    result = SkinParameterAnalyzer(detector).analyze_image(make_skin(600, 600, noise=2))

    assert result['face_detected'] is False
    assert result['skin_detected'] is True
    assert result['parameters']['under_eye']['assessed'] is False

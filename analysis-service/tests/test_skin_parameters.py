"""Tests for the cosmetic skin parameter scores. All images are synthetic."""

import cv2
import numpy as np
import pytest

from app import create_app
from app.analysis.face_detector import Face
from app.analysis.skin_parameters import (PARAMETER_NAMES, SkinParameterAnalyzer, combine_parameter_results,
                                          level_for_score, score_from_measure)
from app.config import Config

from .conftest import API_KEY, SKIN, encode, make_skin

DARK_SKIN = (96, 62, 46)


@pytest.fixture(scope='module')
def analyzer():
    return SkinParameterAnalyzer()


def clear_skin(base=SKIN):
    return make_skin(600, 600, base=base, noise=2)


def with_spots(count, radius_range, color, blur, seed=1):
    """Clear skin with randomly placed filled circles, softened to look less artificial."""
    rng = np.random.default_rng(seed)
    image = clear_skin()
    for _ in range(count):
        centre = (int(rng.integers(60, 540)), int(rng.integers(60, 540)))
        cv2.circle(image, centre, int(rng.integers(*radius_range)), color, -1)
    return cv2.GaussianBlur(image, (0, 0), blur) if blur else image


def make_face(dark_under_eyes):
    """A skin-coloured oval on a dark background with two dark 'eyes'."""
    image = np.full((640, 520, 3), (25, 25, 30), np.uint8)
    cv2.ellipse(image, (260, 320), (170, 250), 0, 0, 360, SKIN, -1)
    for eye_x in (195, 325):
        cv2.ellipse(image, (eye_x, 270), (36, 14), 0, 0, 360, (40, 30, 30), -1)
        if dark_under_eyes:
            cv2.ellipse(image, (eye_x, 305), (42, 16), 0, 0, 360, (170, 122, 104), -1)
    noise = np.random.default_rng(0).normal(0, 2, image.shape)
    return np.clip(image + noise, 0, 255).astype(np.uint8)


class FakeFaceDetector:
    """Stands in for the model: reports the face drawn by `make_face`, scaled to the image it is given."""

    def __init__(self, nose_x=260, face_count=1):
        self.nose_x = nose_x
        self.face_count = face_count

    def detect(self, image_rgb):
        scale = image_rgb.shape[0] / 640

        def point(x, y):
            return (x * scale, y * scale)

        face = Face(left=90 * scale, top=70 * scale, width=340 * scale, height=500 * scale,
                    right_eye=point(195, 270), left_eye=point(325, 270), nose=point(self.nose_x, 350),
                    mouth_right=point(215, 430), mouth_left=point(305, 430), confidence=0.95)
        return [face] * self.face_count


def scores(analyzer, image):
    return {name: entry['score'] for name, entry in analyzer.analyze_image(image)['parameters'].items()}


# ---------------------------------------------------------------- scoring helpers

@pytest.mark.parametrize('value, expected', [(1.0, 100), (0.0, 100), (6.0, 0), (99.0, 0), (3.5, 50)])
def test_score_from_measure_is_clamped_and_linear(value, expected):
    assert score_from_measure(value, good=1.0, bad=6.0) == expected


@pytest.mark.parametrize('score, level', [(100, 'good'), (70, 'good'), (69, 'fair'), (40, 'fair'),
                                          (39, 'needs_attention'), (0, 'needs_attention')])
def test_level_boundaries(score, level):
    assert level_for_score(score) == level


# ---------------------------------------------------------------- analyzer

@pytest.mark.parametrize('base', [SKIN, DARK_SKIN], ids=['light', 'dark'])
def test_clear_skin_scores_high_for_light_and_dark_tones(analyzer, base):
    result = analyzer.analyze_image(clear_skin(base))

    assert result['skin_detected'] is True
    for name in ('texture', 'acne', 'pigmentation', 'oil_balance', 'pores'):
        assert result['parameters'][name]['score'] >= 90, name
    assert result['overall_score'] >= 90


def test_result_has_every_parameter_with_consistent_fields(analyzer):
    result = analyzer.analyze_image(clear_skin())

    assert set(result['parameters']) == set(PARAMETER_NAMES)
    for entry in result['parameters'].values():
        assert set(entry) == {'score', 'level', 'assessed', 'summary'}
        assert entry['summary']
        if entry['assessed']:
            assert 0 <= entry['score'] <= 100
            assert entry['level'] == level_for_score(entry['score'])
        else:
            assert entry['score'] is None and entry['level'] is None


def test_red_spots_lower_only_the_acne_score(analyzer):
    result = scores(analyzer, with_spots(40, (4, 9), (205, 95, 95), blur=1))

    assert result['acne'] < 60
    assert result['pigmentation'] >= 90
    assert result['oil_balance'] >= 90


def test_dark_patches_lower_the_pigmentation_score(analyzer):
    result = scores(analyzer, with_spots(14, (14, 28), (170, 120, 90), blur=2))

    assert result['pigmentation'] < 60
    assert result['acne'] >= 90


def test_shine_lowers_the_oil_balance_score(analyzer):
    baseline = scores(analyzer, clear_skin())
    shiny = scores(analyzer, with_spots(10, (14, 26), (252, 246, 240), blur=2))

    assert shiny['oil_balance'] < baseline['oil_balance'] - 15
    assert shiny['acne'] >= 90


def test_small_dark_dots_lower_the_pores_score(analyzer):
    result = scores(analyzer, with_spots(900, (1, 2), (165, 118, 92), blur=0))

    assert result['pores'] < 70
    assert result['acne'] >= 90


def test_rough_surface_lowers_the_texture_score(analyzer):
    result = scores(analyzer, make_skin(600, 600, noise=14))

    assert result['texture'] < 70


def test_more_blemishes_never_raise_the_acne_score(analyzer):
    few = scores(analyzer, with_spots(8, (4, 9), (205, 95, 95), blur=1))
    many = scores(analyzer, with_spots(60, (4, 9), (205, 95, 95), blur=1))

    assert many['acne'] < few['acne']


def test_image_without_skin_is_reported_and_not_scored(analyzer):
    result = analyzer.analyze_image(np.full((400, 400, 3), (30, 60, 200), np.uint8))

    assert result['skin_detected'] is False
    assert result['overall_score'] is None
    assert result['quality_warnings'] == ['no_skin_detected']
    assert all(entry['assessed'] is False for entry in result['parameters'].values())


def test_under_eye_is_not_assessed_on_a_plain_skin_close_up(analyzer):
    entry = analyzer.analyze_image(clear_skin())['parameters']['under_eye']

    assert entry['assessed'] is False
    assert entry['score'] is None


def test_under_eye_is_not_assessed_without_a_detected_face(analyzer):
    result = analyzer.analyze_image(make_face(dark_under_eyes=True))

    assert result['face_detected'] is False
    assert result['parameters']['under_eye']['assessed'] is False


def test_under_eye_is_not_assessed_when_the_face_is_turned_to_the_side():
    # The nose tip lies outside the span between the eyes, as on a face in profile.
    turned = SkinParameterAnalyzer(FakeFaceDetector(nose_x=200))

    result = turned.analyze_image(make_face(dark_under_eyes=True))

    assert result['face_detected'] is True
    assert result['parameters']['under_eye']['assessed'] is False


def test_under_eye_handles_a_tilted_head():
    """Rotating the photograph and the landmarks together must give the same verdict."""
    image = make_face(dark_under_eyes=True)
    centre = (image.shape[1] / 2, image.shape[0] / 2)
    rotation = cv2.getRotationMatrix2D(centre, 15, 1.0)
    rotated = cv2.warpAffine(image, rotation, (image.shape[1], image.shape[0]), borderValue=(25, 25, 30))

    class RotatedDetector(FakeFaceDetector):
        def detect(self, image_rgb):
            scale = image_rgb.shape[0] / 640
            face = super().detect(np.zeros((640, 520, 3), np.uint8))[0]

            def turn(point):
                x, y = rotation @ np.array([point[0], point[1], 1.0])
                return (x * scale, y * scale)

            return [Face(left=face.left * scale, top=face.top * scale, width=face.width * scale,
                         height=face.height * scale, right_eye=turn(face.right_eye),
                         left_eye=turn(face.left_eye), nose=turn(face.nose),
                         mouth_right=turn(face.mouth_right), mouth_left=turn(face.mouth_left),
                         confidence=face.confidence)]

    entry = SkinParameterAnalyzer(RotatedDetector()).analyze_image(rotated)['parameters']['under_eye']

    assert entry['assessed'] is True
    assert entry['score'] < 40


def test_several_faces_and_a_small_face_are_reported_as_warnings():
    several = SkinParameterAnalyzer(FakeFaceDetector(face_count=2)).analyze_image(make_face(False))
    assert 'multiple_faces' in several['quality_warnings']

    class SmallFaceDetector:
        def detect(self, image_rgb):
            return [Face(left=10, top=10, width=60, height=80, right_eye=(25, 40), left_eye=(55, 40),
                         nose=(40, 55), mouth_right=(28, 70), mouth_left=(52, 70), confidence=0.9)]

    small = SkinParameterAnalyzer(SmallFaceDetector()).analyze_image(make_face(False))
    assert 'face_too_small' in small['quality_warnings']


def test_under_eye_score_drops_when_the_area_below_the_eyes_is_darker():
    analyzer = SkinParameterAnalyzer(FakeFaceDetector())
    even = analyzer.analyze_image(make_face(dark_under_eyes=False))['parameters']['under_eye']
    dark = analyzer.analyze_image(make_face(dark_under_eyes=True))['parameters']['under_eye']

    assert even['assessed'] is True and dark['assessed'] is True
    assert even['score'] >= 90
    assert dark['score'] < 40


def test_analysis_is_deterministic(analyzer):
    image = with_spots(20, (4, 9), (205, 95, 95), blur=1)

    assert analyzer.analyze_image(image) == analyzer.analyze_image(image)


def test_analysis_does_not_modify_the_input(analyzer):
    image = clear_skin()
    original = image.copy()

    analyzer.analyze_image(image)

    assert np.array_equal(image, original)


def test_combine_averages_assessed_scores_and_skips_unassessed(analyzer):
    clear = analyzer.analyze_image(clear_skin())
    blemished = analyzer.analyze_image(with_spots(40, (4, 9), (205, 95, 95), blur=1))

    combined, overall = combine_parameter_results([clear, blemished])

    expected = round((clear['parameters']['acne']['score'] + blemished['parameters']['acne']['score']) / 2)
    assert combined['acne']['score'] == expected
    assert combined['under_eye']['assessed'] is False
    assert 0 <= overall <= 100


def test_combine_of_nothing_is_all_unassessed():
    combined, overall = combine_parameter_results([])

    assert overall is None
    assert all(entry['assessed'] is False for entry in combined.values())


# ---------------------------------------------------------------- endpoint

def test_endpoint_requires_api_key(client):
    response = client.post('/v1/skin-parameters', json={'images': [encode(clear_skin())]})

    assert response.status_code == 401


def test_endpoint_returns_scores(client, auth):
    response = client.post('/v1/skin-parameters', json={'images': [encode(clear_skin())]}, headers=auth)
    body = response.get_json()

    assert response.status_code == 200
    assert body['image_count'] == 1
    assert body['images_without_skin'] == 0
    assert set(body['parameters']) == set(PARAMETER_NAMES)
    assert 0 <= body['overall_score'] <= 100
    assert len(body['images']) == 1
    assert 'not a medical assessment' in body['disclaimer']
    assert body['request_id'] and body['service_version']


def test_endpoint_reports_images_without_skin(client, auth):
    # Noise gives the image detail, so the photograph quality check accepts it.
    blue = make_skin(450, 450, base=(30, 60, 200), noise=6)

    body = client.post('/v1/skin-parameters', json={'images': [encode(blue)]}, headers=auth).get_json()

    assert body['images_without_skin'] == 1
    assert body['overall_score'] is None
    assert body['parameters']['acne']['assessed'] is False


def test_endpoint_rejects_invalid_image(client, auth):
    response = client.post('/v1/skin-parameters', json={'images': ['not-an-image']}, headers=auth)

    assert response.status_code == 400


# ---------------------------------------------------------------- demonstration page

def test_demo_page_is_absent_by_default(client):
    assert client.get('/demo').status_code == 404
    assert client.get('/demo/demo.js').status_code == 404


def test_demo_page_is_served_when_enabled():
    demo_client = create_app(Config(api_keys=frozenset({API_KEY}), demo_ui=True)).test_client()

    page = demo_client.get('/demo')

    assert page.status_code == 200
    assert b'Skin Analysis' in page.data
    assert "script-src 'self'" in page.headers['Content-Security-Policy']
    assert demo_client.get('/demo/demo.js').status_code == 200
    assert demo_client.get('/demo/demo.css').status_code == 200
    assert demo_client.get('/demo/other.js').status_code == 404
    # Enabling the page must not open the API itself.
    assert demo_client.post('/v1/skin-parameters', json={'images': ['x']}).status_code == 401

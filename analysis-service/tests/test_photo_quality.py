"""Tests for the photograph quality checks. All images are synthetic."""

import io

import cv2
import numpy as np
import pytest
from PIL import Image

from app import create_app
from app.analysis.photo_quality import assess_photo_quality
from app.config import Config

from .conftest import API_KEY, encode, make_circle, make_skin

DARK_SKIN = (96, 62, 46)
VERY_DARK_SKIN = (58, 38, 30)
ENDPOINTS = ('/v1/analyze', '/v1/questionnaire-prefill', '/v1/skin-parameters')


def codes(image):
    return [issue['code'] for issue in assess_photo_quality(image)['issues']]


def blurred(image):
    return cv2.GaussianBlur(image, (0, 0), 6)


# ---------------------------------------------------------------- assessment

def test_a_sharp_well_lit_photograph_has_no_issues():
    quality = assess_photo_quality(make_circle())

    assert quality == {'acceptable': True, 'issues': [], 'metrics': quality['metrics']}
    assert set(quality['metrics']) == {'sharpness', 'contrast', 'brightness', 'overexposed_fraction',
                                       'shortest_side'}


def test_a_blurred_photograph_is_rejected():
    quality = assess_photo_quality(blurred(make_circle()))

    assert quality['acceptable'] is False
    assert quality['issues'] == [{'code': 'image_blurry', 'severity': 'reject',
                                  'message': quality['issues'][0]['message']}]
    assert 'retake' in quality['issues'][0]['message']


def test_blurring_never_raises_the_sharpness_metric():
    sharp = assess_photo_quality(make_circle())['metrics']['sharpness']
    soft = assess_photo_quality(cv2.GaussianBlur(make_circle(), (0, 0), 1))['metrics']['sharpness']
    blurry = assess_photo_quality(blurred(make_circle()))['metrics']['sharpness']

    assert sharp > soft > blurry


def test_a_moderately_blurred_photograph_is_a_warning():
    assert codes(cv2.GaussianBlur(make_circle(), (0, 0), 3)) == ['image_soft']


@pytest.mark.parametrize('jpeg_quality', [95, 75, 40])
def test_jpeg_compression_does_not_hide_blur(jpeg_quality):
    """Block edges from heavy compression must not make a blurred photograph look sharp."""
    buffer = io.BytesIO()
    Image.fromarray(blurred(make_circle())).save(buffer, format='JPEG', quality=jpeg_quality)
    compressed = np.asarray(Image.open(io.BytesIO(buffer.getvalue())).convert('RGB'))

    assert 'image_blurry' in codes(compressed)


def test_sharpness_does_not_depend_on_the_strength_of_the_contrast():
    strong = assess_photo_quality(make_circle(color=(60, 30, 20)))['metrics']['sharpness']
    weak = assess_photo_quality(make_circle(color=(150, 100, 80)))['metrics']['sharpness']

    assert weak == pytest.approx(strong, rel=0.25)


def test_focus_is_not_judged_on_low_contrast_skin():
    """Even skin has no edges whether or not it is in focus, so it must not be refused."""
    quality = assess_photo_quality(blurred(make_skin()))

    assert quality['acceptable'] is True
    assert quality['metrics']['sharpness'] is None
    assert quality['issues'] == []


def test_sharpness_does_not_depend_on_the_camera_resolution():
    """The same scene photographed at two resolutions must get the same verdict."""
    large = make_skin(1000, 1000, noise=0)
    cv2.circle(large, (500, 500), 200, (120, 72, 40), -1)
    small = cv2.resize(large, (500, 500), interpolation=cv2.INTER_AREA)

    assert codes(large) == codes(small)


def test_a_very_dark_photograph_is_rejected():
    assert 'image_too_dark' in codes(make_skin(base=(14, 10, 8), noise=4))


@pytest.mark.parametrize('base', [DARK_SKIN, VERY_DARK_SKIN], ids=['dark', 'very_dark'])
def test_a_close_up_of_dark_skin_is_not_rejected_for_brightness(base):
    quality = assess_photo_quality(make_skin(base=base, noise=4))

    assert quality['acceptable'] is True
    assert 'image_too_dark' not in [issue['code'] for issue in quality['issues']]


def test_a_washed_out_photograph_is_rejected():
    assert 'image_too_bright' in codes(make_skin(base=(250, 248, 246), noise=4))


def test_glare_on_part_of_the_photograph_is_a_warning():
    image = make_circle()
    cv2.rectangle(image, (0, 0), (220, 240), (255, 255, 255), -1)

    quality = assess_photo_quality(image)

    assert quality['acceptable'] is True
    assert {'code': 'image_glare', 'severity': 'warning'}.items() <= quality['issues'][0].items()


def test_a_tiny_photograph_is_rejected_and_a_small_one_is_a_warning():
    assert 'resolution_too_low' in codes(make_skin(120, 300))
    assert 'resolution_low' in codes(make_skin(300, 300))
    assert assess_photo_quality(make_skin(300, 300))['acceptable'] is True


def test_every_issue_has_a_code_severity_and_message():
    dark_blurred_small = (blurred(make_circle()) * 0.12).astype(np.uint8)[:150]
    quality = assess_photo_quality(dark_blurred_small)

    assert [issue['code'] for issue in quality['issues']] == ['resolution_too_low', 'image_too_dark']
    for issue in quality['issues']:
        assert set(issue) == {'code', 'severity', 'message'}
        assert issue['severity'] in ('reject', 'warning')
        assert issue['message']


def test_assessment_rejects_an_image_that_is_not_rgb_uint8():
    with pytest.raises(ValueError):
        assess_photo_quality(np.zeros((300, 300), np.uint8))


def test_assessment_does_not_modify_the_input():
    image = make_circle()
    original = image.copy()

    assess_photo_quality(image)

    assert np.array_equal(image, original)


# ---------------------------------------------------------------- endpoints

@pytest.mark.parametrize('path', ENDPOINTS)
def test_endpoints_report_the_quality_of_each_photograph(client, auth, path):
    body = client.post(path, json={'images': [encode(make_circle()), encode(make_circle())]},
                       headers=auth).get_json()

    assert len(body['photo_quality']) == 2
    assert all(quality['acceptable'] is True for quality in body['photo_quality'])


@pytest.mark.parametrize('path', ENDPOINTS)
def test_endpoints_refuse_an_unusable_photograph(client, auth, path):
    images = [encode(make_circle()), encode(blurred(make_circle()))]

    response = client.post(path, json={'images': images}, headers=auth)
    error = response.get_json()['error']

    assert response.status_code == 422
    assert error['code'] == 'photo_quality_rejected'
    # The message names the offending photograph only.
    assert 'images[1]' in error['message'] and 'images[0]' not in error['message']
    reports = error['details']['images']
    assert [report['index'] for report in reports] == [0, 1]
    assert reports[0]['acceptable'] is True
    assert reports[1]['issues'][0]['code'] == 'image_blurry'


def test_enforcement_can_be_switched_off_and_issues_are_still_reported():
    lenient = create_app(Config(api_keys=frozenset({API_KEY}), quality_enforced=False)).test_client()

    response = lenient.post('/v1/analyze', json={'images': [encode(blurred(make_circle()))]},
                            headers={'X-API-Key': API_KEY})

    assert response.status_code == 200
    quality = response.get_json()['photo_quality'][0]
    assert quality['acceptable'] is False
    assert quality['issues'][0]['code'] == 'image_blurry'


def test_quality_is_checked_only_after_authentication(client):
    response = client.post('/v1/analyze', json={'images': [encode(blurred(make_circle()))]})

    assert response.status_code == 401


def test_enforcement_setting_is_read_from_the_environment(monkeypatch):
    monkeypatch.setenv('ANALYSIS_API_KEYS', API_KEY)
    assert Config.from_env().quality_enforced is True

    monkeypatch.setenv('ANALYSIS_QUALITY_ENFORCED', 'false')
    assert Config.from_env().quality_enforced is False

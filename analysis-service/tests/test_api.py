"""HTTP-level tests: authentication, input validation, limits and response shape."""

import base64

import numpy as np
import pytest

from app import create_app
from app.config import Config

from .conftest import API_KEY, encode, make_circle, make_l_shape, make_skin

ENDPOINTS = ['/v1/analyze', '/v1/questionnaire-prefill']


# ---------------------------------------------------------------- health


def test_health_needs_no_key(client):
    response = client.get('/health')

    assert response.status_code == 200
    assert response.get_json()['status'] == 'ok'


# ---------------------------------------------------------------- authentication


@pytest.mark.parametrize('endpoint', ENDPOINTS)
@pytest.mark.parametrize('headers', [{}, {'X-API-Key': 'wrong'}, {'X-API-Key': API_KEY[:-1]}])
def test_requests_without_a_valid_key_are_rejected(client, endpoint, headers):
    response = client.post(endpoint, json={'images': [encode(make_circle())]}, headers=headers)

    assert response.status_code == 401
    assert response.get_json()['error']['code'] == 'unauthorized'


def test_service_refuses_to_start_without_keys():
    with pytest.raises(RuntimeError):
        create_app(Config())


def test_service_refuses_short_keys():
    with pytest.raises(RuntimeError):
        create_app(Config(api_keys=frozenset({'short'})))


def test_any_configured_key_is_accepted():
    """Two active keys allow rotation without downtime."""
    second_key = 'second-key-0123456789abcdef0123456789abcdef'
    app = create_app(Config(api_keys=frozenset({API_KEY, second_key})))

    response = app.test_client().post(
        '/v1/analyze', json={'images': [encode(make_circle())]}, headers={'X-API-Key': second_key},
    )

    assert response.status_code == 200


# ---------------------------------------------------------------- analyze


def test_analyze_response_shape(client, auth):
    response = client.post('/v1/analyze', json={'images': [encode(make_circle())]}, headers=auth)
    body = response.get_json()

    assert response.status_code == 200
    assert body['image_count'] == 1
    assert body['uploadedImageMetadata'][0]['lesion_detected'] is True
    assert isinstance(body['uploadedImageMetadata'][0]['symptoms'], str)
    assert isinstance(body['uploadedImageMetadata'][0]['summary'], str)
    assert set(body['metadata']) == {'color', 'shape', 'texture', 'border', 'summary'}
    assert body['metadata']['summary']['risk_level'] == 'low'
    assert body['disclaimer']
    assert body['service_version']
    assert body['request_id'] == response.headers['X-Request-Id']


def test_analyze_image_without_lesion_returns_200_not_500(client, auth):
    response = client.post('/v1/analyze', json={'images': [encode(make_skin())]}, headers=auth)
    body = response.get_json()

    assert response.status_code == 200
    assert body['uploadedImageMetadata'][0]['lesion_detected'] is False
    assert body['metadata']['summary']['risk_level'] == 'undetermined'


def test_analyze_multiple_images(client, auth):
    # Two images is the default per-request limit: one with a lesion and one without.
    images = [encode(make_l_shape()), encode(make_skin())]

    body = client.post('/v1/analyze', json={'images': images}, headers=auth).get_json()

    assert body['image_count'] == 2
    assert len(body['uploadedImageMetadata']) == 2
    assert body['metadata']['summary']['images_without_lesion'] == 1


def test_analyze_is_deterministic(client, auth):
    payload = {'images': [encode(make_l_shape())]}

    first = client.post('/v1/analyze', json=payload, headers=auth).get_json()
    second = client.post('/v1/analyze', json=payload, headers=auth).get_json()

    first.pop('request_id')
    second.pop('request_id')
    assert first == second


@pytest.mark.parametrize('image', [
    encode(make_circle(), data_uri=False),
    encode(make_circle(), image_format='PNG'),
    encode(make_circle(), image_format='WEBP'),
    encode(make_circle(), image_format='PNG', mode='RGBA'),
    encode(make_circle(), image_format='PNG', mode='L'),
    encode(make_circle(), image_format='PNG', mode='P'),
], ids=['raw_base64', 'png', 'webp', 'rgba', 'grayscale', 'palette'])
def test_supported_encodings_and_colour_modes(client, auth, image):
    response = client.post('/v1/analyze', json={'images': [image]}, headers=auth)

    assert response.status_code == 200
    assert response.get_json()['uploadedImageMetadata'][0]['lesion_detected'] is True


def test_single_image_field_is_accepted(client, auth):
    response = client.post('/v1/analyze', json={'image': encode(make_circle())}, headers=auth)

    assert response.status_code == 200
    assert response.get_json()['image_count'] == 1


def test_large_image_is_downscaled_and_analyzed(client, auth):
    large = np.kron(make_circle(), np.ones((4, 4, 1), np.uint8))  # 1920 x 2560

    response = client.post('/v1/analyze', json={'images': [encode(large)]}, headers=auth)

    assert response.status_code == 200
    assert response.get_json()['metadata']['color']['dominant_color'] == 'brown'


# ---------------------------------------------------------------- questionnaire


def test_questionnaire_prefill_response_shape(client, auth):
    response = client.post('/v1/questionnaire-prefill', json={'images': [encode(make_circle())]}, headers=auth)
    body = response.get_json()

    assert response.status_code == 200
    assert body['colors'] == ['brown']
    assert 'round' in body['looks']
    assert body['feels'] == []
    assert body['redFlags'] == []
    assert body['images_without_lesion'] == 0


def test_questionnaire_prefill_without_lesion_suggests_nothing(client, auth):
    body = client.post(
        '/v1/questionnaire-prefill', json={'images': [encode(make_skin())]}, headers=auth,
    ).get_json()

    assert body['colors'] == [] and body['looks'] == [] and body['redFlags'] == []
    assert body['images_without_lesion'] == 1


# ---------------------------------------------------------------- validation


@pytest.mark.parametrize('endpoint', ENDPOINTS)
@pytest.mark.parametrize('payload, status, code', [
    ({}, 400, 'missing_images'),
    ({'images': []}, 400, 'missing_images'),
    ({'images': 'not-a-list'}, 400, 'missing_images'),
    ({'images': [123]}, 400, 'invalid_image'),
    ({'images': ['']}, 400, 'invalid_image'),
    ({'images': ['data:image/png,notbase64marker']}, 400, 'invalid_image'),
    ({'images': ['!!!not base64!!!']}, 400, 'invalid_base64'),
    ({'images': [base64.b64encode(b'this is not an image').decode()]}, 400, 'invalid_image'),
    ({'images': [encode(make_circle(), image_format='BMP', data_uri=False)]}, 400, 'invalid_image'),
    ({'images': [encode(make_skin(32, 32))]}, 422, 'image_too_small'),
    ({'images': [encode(make_skin(64, 64))] * 3}, 413, 'too_many_images'),
])
def test_invalid_input_is_rejected(client, auth, endpoint, payload, status, code):
    response = client.post(endpoint, json=payload, headers=auth)

    assert response.status_code == status
    assert response.get_json()['error']['code'] == code


def test_non_json_body_is_rejected(client, auth):
    response = client.post('/v1/analyze', data='not json', headers=auth)

    assert response.status_code == 400
    assert response.get_json()['error']['code'] == 'invalid_json'


def test_truncated_image_is_rejected(client, auth):
    raw = base64.b64decode(encode(make_circle(), data_uri=False))
    truncated = base64.b64encode(raw[: len(raw) // 2]).decode()

    response = client.post('/v1/analyze', json={'images': [truncated]}, headers=auth)

    assert response.status_code == 400
    assert response.get_json()['error']['code'] == 'invalid_image'


def test_image_over_byte_limit_is_rejected():
    app = create_app(Config(api_keys=frozenset({API_KEY}), max_image_bytes=1024))
    # Small enough to pass the whole-request limit, large enough to exceed the per-image limit.
    image = encode(make_skin(128, 128))

    response = app.test_client().post('/v1/analyze', json={'images': [image]}, headers={'X-API-Key': API_KEY})

    assert response.status_code == 413
    assert response.get_json()['error']['code'] == 'image_too_large'


def test_image_over_pixel_limit_is_rejected():
    app = create_app(Config(api_keys=frozenset({API_KEY}), max_image_pixels=100_000))

    response = app.test_client().post(
        '/v1/analyze', json={'images': [encode(make_circle())]}, headers={'X-API-Key': API_KEY},
    )

    assert response.status_code == 413
    assert response.get_json()['error']['code'] == 'image_too_large'


def test_request_body_over_limit_is_rejected():
    app = create_app(Config(api_keys=frozenset({API_KEY}), max_images=1, max_image_bytes=1024))

    response = app.test_client().post(
        '/v1/analyze', json={'images': ['A' * 200_000]}, headers={'X-API-Key': API_KEY},
    )

    assert response.status_code == 413
    assert response.get_json()['error']['code'] == 'payload_too_large'


# ---------------------------------------------------------------- error hygiene


def test_internal_errors_do_not_leak_details(app, auth, monkeypatch):
    def explode(_image):
        raise RuntimeError('secret internal detail')

    monkeypatch.setattr(app.extensions['lesion_analyzer'], 'analyze_image', explode)
    app.config['PROPAGATE_EXCEPTIONS'] = False

    response = app.test_client().post('/v1/analyze', json={'images': [encode(make_circle())]}, headers=auth)

    assert response.status_code == 500
    assert response.get_json()['error'] == {'code': 'internal_error', 'message': 'Internal server error'}
    assert b'secret' not in response.data


def test_unknown_route_returns_json_404(client):
    response = client.get('/v1/does-not-exist')

    assert response.status_code == 404
    assert response.get_json()['error']['code'] == 'not_found'


def test_wrong_method_returns_json_405(client, auth):
    response = client.get('/v1/analyze', headers=auth)

    assert response.status_code == 405
    assert response.get_json()['error']['code'] == 'method_not_allowed'


def test_request_id_is_echoed_when_valid_and_replaced_when_not(client):
    assert client.get('/health', headers={'X-Request-Id': 'abc-123'}).headers['X-Request-Id'] == 'abc-123'

    injected = client.get('/health', headers={'X-Request-Id': 'bad id\twith spaces'}).headers['X-Request-Id']
    assert injected != 'bad id\twith spaces'
    assert len(injected) == 32


def test_security_headers_are_set(client):
    response = client.get('/health')

    assert response.headers['X-Content-Type-Options'] == 'nosniff'
    assert response.headers['Cache-Control'] == 'no-store'

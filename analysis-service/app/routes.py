"""HTTP endpoints. The service is stateless: nothing from a request is stored."""

import os

from flask import Blueprint, current_app, g, jsonify, request, send_from_directory

from .analysis import report
from .analysis.photo_quality import assess_photo_quality
from .analysis.questionnaire import build_suggestions
from .analysis.skin_parameters import combine_parameter_results
from .errors import ApiError
from .image_io import decode_image
from .security import require_api_key
from .version import SERVICE_VERSION

DISCLAIMER = (
    'Automated visual feature analysis. This output is not a diagnosis and must not be used '
    'as a substitute for assessment by a qualified clinician.'
)

SKIN_PARAMETERS_DISCLAIMER = (
    'Cosmetic appearance scores estimated from a photograph. The scores are unvalidated estimates, '
    'are affected by lighting, camera and make-up, and are not a medical assessment.'
)

DEMO_UI_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'demo_ui')

health = Blueprint('health', __name__)
demo = Blueprint('demo', __name__)
api = Blueprint('api', __name__, url_prefix='/v1')
api.before_request(require_api_key)


@health.get('/health')
def health_check():
    """Liveness probe for the load balancer. Unauthenticated and free of side effects."""
    return jsonify({'status': 'ok', 'service': 'skin-analysis', 'version': SERVICE_VERSION})


def _check_photo_quality(images):
    """Assess every photograph and refuse the request when any of them is unusable."""
    reports = [assess_photo_quality(image) for image in images]
    rejected = [index for index, quality in enumerate(reports) if not quality['acceptable']]
    if rejected and current_app.config['SERVICE_CONFIG'].quality_enforced:
        reasons = [
            f"images[{index}]: {issue['message']}"
            for index in rejected for issue in reports[index]['issues'] if issue['severity'] == 'reject'
        ]
        raise ApiError(
            422, 'photo_quality_rejected', ' '.join(reasons),
            details={'images': [{'index': index, **quality} for index, quality in enumerate(reports)]},
        )
    return reports


def _decode_request_images():
    """Validate the request body and return the decoded images with their quality reports."""
    config = current_app.config['SERVICE_CONFIG']

    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise ApiError(400, 'invalid_json', 'Request body must be a JSON object')

    images = body.get('images')
    if images is None and 'image' in body:
        images = [body['image']]
    if not isinstance(images, list) or not images:
        raise ApiError(400, 'missing_images', '"images" must be a non-empty array of base64 strings')
    if len(images) > config.max_images:
        raise ApiError(413, 'too_many_images', f'At most {config.max_images} images are accepted per request')

    # Decode everything first so that a bad image fails the request before any analysis runs.
    decoded = [decode_image(encoded, config, index) for index, encoded in enumerate(images)]
    g.image_count = len(decoded)
    # Quality is checked before any analysis, so an unusable photograph costs little.
    return decoded, _check_photo_quality(decoded)


def _analyze_request_images():
    """Run the lesion analyzer on every image in the request."""
    analyzer = current_app.extensions['lesion_analyzer']
    images, quality_reports = _decode_request_images()
    return [analyzer.analyze_image(image) for image in images], quality_reports


@api.post('/analyze')
def analyze():
    analyses, quality_reports = _analyze_request_images()
    return jsonify({
        'request_id': g.request_id,
        'service_version': SERVICE_VERSION,
        'image_count': len(analyses),
        'uploadedImageMetadata': [report.build_image_metadata(analysis) for analysis in analyses],
        'metadata': report.combine_analyses(analyses),
        'photo_quality': quality_reports,
        'disclaimer': DISCLAIMER,
    })


@api.post('/questionnaire-prefill')
def questionnaire_prefill():
    analyses, quality_reports = _analyze_request_images()
    suggestions = build_suggestions(analyses)
    suggestions['photo_quality'] = quality_reports
    suggestions['request_id'] = g.request_id
    suggestions['service_version'] = SERVICE_VERSION
    return jsonify(suggestions)


@api.post('/skin-parameters')
def skin_parameters():
    """Cosmetic appearance scores (0 to 100, higher is better) for six skin parameters."""
    analyzer = current_app.extensions['skin_parameter_analyzer']
    images, quality_reports = _decode_request_images()
    results = [analyzer.analyze_image(image) for image in images]
    usable = [result for result in results if result['skin_detected']]
    parameters, overall_score = combine_parameter_results(usable)
    return jsonify({
        'request_id': g.request_id,
        'service_version': SERVICE_VERSION,
        'image_count': len(results),
        'images_without_skin': len(results) - len(usable),
        'overall_score': overall_score,
        'parameters': parameters,
        'images': results,
        'photo_quality': quality_reports,
        'disclaimer': SKIN_PARAMETERS_DISCLAIMER,
    })


@demo.get('/demo', defaults={'asset': 'demo.html'})
@demo.get('/demo/<any("demo.js", "demo.css"):asset>')
def demo_page(asset):
    """Local demonstration page and its two assets. Disabled unless ANALYSIS_DEMO_UI is set."""
    if not current_app.config['SERVICE_CONFIG'].demo_ui:
        raise ApiError(404, 'not_found', 'Not found')
    # `asset` is restricted to three fixed file names by the route, so no path can be injected.
    response = send_from_directory(DEMO_UI_FOLDER, asset)
    # The page is self-contained: block every external resource and any framing.
    response.headers['Content-Security-Policy'] = (
        "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' blob:; "
        "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
    )
    return response

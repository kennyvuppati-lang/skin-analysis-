"""Skin lesion image analysis service (internal, called by the Node.js backend)."""

import logging
import re
import time
import uuid

from flask import Flask, g, request

from .analysis import FaceDetector, FaceLandmarkDetector, LesionAnalyzer, SkinParameterAnalyzer
from .config import Config
from .errors import register_error_handlers
from .routes import api, demo, health

logger = logging.getLogger('skin_analysis')

# A caller-supplied request id is echoed into logs, so restrict what it may contain.
_REQUEST_ID_PATTERN = re.compile(r'^[A-Za-z0-9._-]{1,64}$')


def create_app(config=None):
    config = config or Config.from_env()
    config.validate()

    logging.basicConfig(
        level=getattr(logging, config.log_level, logging.INFO),
        format='%(asctime)s %(levelname)s %(name)s %(message)s',
    )
    if config.auth_disabled:
        logger.warning('Authentication is DISABLED. This must never be the case outside local development.')

    app = Flask(__name__)
    app.config['SERVICE_CONFIG'] = config
    # Flask rejects larger bodies with 413 before they are read into memory.
    app.config['MAX_CONTENT_LENGTH'] = config.max_request_bytes
    app.extensions['lesion_analyzer'] = LesionAnalyzer()
    # Both detectors verify the integrity of their model files and raise if the check fails,
    # so a tampered or missing model stops the service at start-up, not during a request.
    app.extensions['skin_parameter_analyzer'] = SkinParameterAnalyzer(FaceDetector(), FaceLandmarkDetector())
    if config.demo_ui:
        logger.warning('The demonstration page is ENABLED at /demo. Use it for local demonstrations only.')

    @app.before_request
    def start_request():
        supplied = request.headers.get('X-Request-Id', '')
        g.request_id = supplied if _REQUEST_ID_PATTERN.match(supplied) else uuid.uuid4().hex
        g.started = time.perf_counter()

    @app.after_request
    def finish_request(response):
        response.headers['X-Request-Id'] = g.request_id
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Cache-Control'] = 'no-store'

        if request.path != '/health':
            # Metadata only. Image content and analysis results are never logged.
            logger.info(
                'request method=%s path=%s status=%s duration_ms=%.0f images=%s request_id=%s',
                request.method, request.path, response.status_code,
                (time.perf_counter() - g.started) * 1000, g.get('image_count', 0), g.request_id,
            )
        return response

    register_error_handlers(app)
    app.register_blueprint(health)
    app.register_blueprint(api)
    app.register_blueprint(demo)
    return app

"""Error type and handlers. Every error response has the same JSON shape:

    {"error": {"code": "<machine_readable>", "message": "<human readable>"}, "request_id": "..."}

Some errors add "details" inside "error" (for example the quality issues of each photograph).

Internal details (exception text, stack traces) are logged, never returned.
"""

import logging

from flask import g, jsonify
from werkzeug.exceptions import HTTPException

logger = logging.getLogger(__name__)


class ApiError(Exception):
    def __init__(self, status, code, message, details=None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        # Optional machine-readable data for the caller. Must never contain internal details.
        self.details = details


def _error_response(status, code, message, details=None):
    error = {'code': code, 'message': message}
    if details is not None:
        error['details'] = details
    return jsonify({'error': error, 'request_id': g.get('request_id')}), status


_HTTP_CODES = {
    400: 'bad_request',
    404: 'not_found',
    405: 'method_not_allowed',
    413: 'payload_too_large',
    415: 'unsupported_media_type',
}


def register_error_handlers(app):
    @app.errorhandler(ApiError)
    def handle_api_error(error):
        return _error_response(error.status, error.code, error.message, error.details)

    @app.errorhandler(HTTPException)
    def handle_http_exception(error):
        code = _HTTP_CODES.get(error.code, 'http_error')
        return _error_response(error.code, code, error.name)

    @app.errorhandler(Exception)
    def handle_unexpected(error):
        logger.exception('Unhandled error request_id=%s', g.get('request_id'))
        return _error_response(500, 'internal_error', 'Internal server error')

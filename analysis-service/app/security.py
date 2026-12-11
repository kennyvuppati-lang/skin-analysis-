"""Service-to-service authentication with a shared API key.

The key is sent in the `X-API-Key` header. Only the backend may hold it; it must
never be shipped to a browser or mobile client.
"""

import hmac

from flask import current_app, request

from .errors import ApiError


def require_api_key():
    config = current_app.config['SERVICE_CONFIG']
    if config.auth_disabled:
        return

    supplied = request.headers.get('X-API-Key', '').encode('utf-8')
    # Compare against every key, without short-circuiting, so that response
    # time does not reveal which key (or how much of it) matched.
    matched = False
    for key in config.api_keys:
        if hmac.compare_digest(supplied, key.encode('utf-8')):
            matched = True

    if not matched:
        raise ApiError(401, 'unauthorized', 'Missing or invalid API key')

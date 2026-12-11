"""Gunicorn settings for production. Override with environment variables where shown."""

import os

bind = f"0.0.0.0:{os.environ.get('PORT', '8000')}"

# Image analysis is CPU-bound, so use processes, one per vCPU. Threads would not help.
workers = int(os.environ.get('WEB_CONCURRENCY', '2'))
worker_class = 'sync'

# A request of 2 large images takes a few seconds; 60 seconds leaves ample margin.
timeout = int(os.environ.get('GUNICORN_TIMEOUT', '60'))
graceful_timeout = 30
keepalive = 5

# Recycle workers periodically to bound memory growth in the native image libraries.
max_requests = 1000
max_requests_jitter = 100

# Load the application once in the master process so workers share memory and start fast.
preload_app = True

# The application writes its own request log line; errors go to stderr for the log collector.
accesslog = None
errorlog = '-'
loglevel = os.environ.get('LOG_LEVEL', 'info').lower()

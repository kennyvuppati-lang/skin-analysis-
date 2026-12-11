'use strict';

/**
 * Client for the skin analysis service. Server-side use only: the API key must
 * never reach a browser.
 *
 * Requires Node.js 18 or later (built-in fetch). No dependencies.
 * CommonJS:  const { SkinAnalysisClient } = require('./skinAnalysisClient.cjs');
 * ESM:       import { SkinAnalysisClient } from './skinAnalysisClient.cjs';
 */

/** Statuses that indicate a temporary fault in front of or inside the service. */
const RETRYABLE_STATUSES = new Set([502, 503, 504]);

class SkinAnalysisError extends Error {
  /**
   * @param {string} message
   * @param {object} details
   * @param {number} [details.status]     HTTP status, absent for network failures and timeouts
   * @param {string} [details.code]       Machine-readable code from the service, e.g. "image_too_large"
   * @param {string} [details.requestId]  Quote this when searching the service logs
   * @param {object} [details.details]    Extra data from the service, e.g. the quality issues of each photograph
   * @param {Error}  [details.cause]
   */
  constructor(message, { status, code, requestId, cause, details } = {}) {
    super(message, { cause });
    this.name = 'SkinAnalysisError';
    this.status = status;
    this.code = code;
    this.requestId = requestId;
    this.details = details;
  }

  /** True when the caller sent something invalid; retrying the same request will not help. */
  get isClientError() {
    return this.status !== undefined && this.status >= 400 && this.status < 500;
  }
}

class SkinAnalysisClient {
  /**
   * @param {object} options
   * @param {string} options.baseUrl      e.g. "http://skin-analysis.internal:8000"
   * @param {string} options.apiKey       Value of one entry in the service's ANALYSIS_API_KEYS
   * @param {number} [options.timeoutMs]  Per-attempt timeout, default 30000
   * @param {number} [options.retries]    Extra attempts after a temporary failure, default 2
   * @param {typeof fetch} [options.fetch] Override for tests
   */
  constructor({ baseUrl, apiKey, timeoutMs = 30000, retries = 2, fetch: fetchImpl = globalThis.fetch } = {}) {
    if (!baseUrl) throw new TypeError('baseUrl is required');
    if (!apiKey) throw new TypeError('apiKey is required');
    if (typeof fetchImpl !== 'function') throw new TypeError('fetch is not available; use Node.js 18 or later');

    this.baseUrl = baseUrl.replace(/\/+$/, '');
    this.apiKey = apiKey;
    this.timeoutMs = timeoutMs;
    this.retries = retries;
    this.fetch = fetchImpl;
  }

  /**
   * Convert an image buffer to the data URI format the service accepts.
   * @param {Buffer} buffer
   * @param {string} [mimeType] "image/jpeg", "image/png" or "image/webp"
   */
  static toDataUri(buffer, mimeType = 'image/jpeg') {
    return `data:${mimeType};base64,${buffer.toString('base64')}`;
  }

  /**
   * Full visual analysis and risk report for one case.
   * @param {string[]} images  Base64 strings or data URIs (JPEG, PNG or WebP)
   * @param {object} [options]
   * @param {string} [options.requestId]  Correlation id; appears in the service logs
   */
  analyze(images, options) {
    return this.#post('/v1/analyze', images, options);
  }

  /**
   * Suggested questionnaire answers: { colors, looks, feels, redFlags, ... }.
   * @param {string[]} images
   * @param {object} [options]
   * @param {string} [options.requestId]
   */
  questionnairePrefill(images, options) {
    return this.#post('/v1/questionnaire-prefill', images, options);
  }

  /**
   * Cosmetic scores (0 to 100) for texture, acne, pigmentation, oil balance, pores and under-eye.
   * Intended for a front-facing face photograph.
   * @param {string[]} images
   * @param {object} [options]
   * @param {string} [options.requestId]
   */
  skinParameters(images, options) {
    return this.#post('/v1/skin-parameters', images, options);
  }

  /** Liveness check. Resolves to { status: "ok", ... }. */
  health() {
    return this.#request('GET', '/health');
  }

  #post(path, images, { requestId } = {}) {
    if (!Array.isArray(images) || images.length === 0) {
      throw new TypeError('images must be a non-empty array of base64 strings');
    }
    return this.#request('POST', path, { images }, requestId);
  }

  async #request(method, path, body, requestId) {
    const headers = { Accept: 'application/json', 'X-API-Key': this.apiKey };
    if (body !== undefined) headers['Content-Type'] = 'application/json';
    if (requestId) headers['X-Request-Id'] = requestId;
    const payload = body === undefined ? undefined : JSON.stringify(body);

    let lastError;
    // Analysis has no side effects, so repeating a request after a temporary failure is safe.
    for (let attempt = 0; attempt <= this.retries; attempt += 1) {
      if (attempt > 0) await delay(250 * 2 ** (attempt - 1));

      let response;
      try {
        response = await this.fetch(`${this.baseUrl}${path}`, {
          method,
          headers,
          body: payload,
          signal: AbortSignal.timeout(this.timeoutMs),
        });
      } catch (cause) {
        const timedOut = cause && cause.name === 'TimeoutError';
        lastError = new SkinAnalysisError(
          timedOut ? `Skin analysis service timed out after ${this.timeoutMs} ms` : 'Skin analysis service is unreachable',
          { cause, requestId },
        );
        continue;
      }

      const data = await response.json().catch(() => null);
      if (response.ok && data !== null) return data;

      lastError = new SkinAnalysisError(
        (data && data.error && data.error.message) || `Skin analysis service returned HTTP ${response.status}`,
        {
          status: response.status,
          code: data && data.error && data.error.code,
          details: (data && data.error && data.error.details) || undefined,
          requestId: (data && data.request_id) || response.headers.get('x-request-id') || requestId,
        },
      );
      if (!RETRYABLE_STATUSES.has(response.status)) break;
    }
    throw lastError;
  }
}

function delay(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

module.exports = { SkinAnalysisClient, SkinAnalysisError };

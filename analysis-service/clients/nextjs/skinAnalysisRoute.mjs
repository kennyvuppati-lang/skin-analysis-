// Next.js App Router handler for the Skin Analysis Service.
//
// This module has no dependency on Next.js itself: it uses only the standard
// Request, Response and FormData objects, so it runs unchanged inside a
// route.js file and inside plain Node.js tests.
//
// The browser uploads photographs as multipart form data to the Next.js
// backend. The backend authenticates the caller, validates the files, and
// forwards them to the internal Python service. The service API key never
// leaves the server.

const ALLOWED_IMAGE_TYPES = new Set(['image/jpeg', 'image/png', 'image/webp']);
const DEFAULT_MAX_IMAGES = 2;
const DEFAULT_MAX_IMAGE_BYTES = 10 * 1024 * 1024;
const DEFAULT_FORM_FIELD = 'images';

/** Builds a JSON response that browsers and proxies must not cache. */
function jsonResponse(status, body, requestId) {
  return Response.json(body, {
    status,
    headers: { 'Cache-Control': 'no-store', 'X-Request-Id': requestId },
  });
}

function errorResponse(status, code, message, requestId, details) {
  const error = details === undefined ? { code, message } : { code, message, details };
  return jsonResponse(status, { error, request_id: requestId }, requestId);
}

/**
 * Creates a POST handler for one service operation.
 *
 * @param {object} options
 * @param {object} options.client        SkinAnalysisClient instance (server-side singleton).
 * @param {'analyze'|'questionnairePrefill'|'skinParameters'} options.operation  Client method to call.
 * @param {(request: Request) => Promise<object|null>} options.authenticate
 *        Resolves to the signed-in user, or null when the caller is not signed in. Required.
 * @param {(context: {user: object, result: object, requestId: string}) => Promise<void>} [options.onResult]
 *        Optional hook for persistence and audit logging. A failure here fails the request.
 * @param {number} [options.maxImages]
 * @param {number} [options.maxImageBytes]
 * @param {string} [options.formField]
 * @param {(message: string, details: object) => void} [options.logError]
 * @returns {(request: Request) => Promise<Response>}
 */
export function createSkinAnalysisHandler(options) {
  const {
    client,
    operation,
    authenticate,
    onResult,
    maxImages = DEFAULT_MAX_IMAGES,
    maxImageBytes = DEFAULT_MAX_IMAGE_BYTES,
    formField = DEFAULT_FORM_FIELD,
    logError = (message, details) => console.error(message, details),
  } = options ?? {};

  if (!client || typeof client[operation] !== 'function') {
    throw new TypeError('createSkinAnalysisHandler: "client" must provide the requested "operation"');
  }
  // Authentication is mandatory so that a route cannot be published open by omission.
  if (typeof authenticate !== 'function') {
    throw new TypeError('createSkinAnalysisHandler: "authenticate" is required');
  }

  return async function handleSkinAnalysisPost(request) {
    const requestId = crypto.randomUUID();

    let user;
    try {
      user = await authenticate(request);
    } catch (error) {
      logError('skin-analysis: authentication check failed', { requestId, error: String(error) });
      return errorResponse(500, 'internal_error', 'The request could not be processed.', requestId);
    }
    if (!user) {
      return errorResponse(401, 'unauthorized', 'Sign-in is required.', requestId);
    }

    let files;
    try {
      const form = await request.formData();
      files = form.getAll(formField);
    } catch {
      return errorResponse(400, 'invalid_form', 'The request body must be multipart form data.', requestId);
    }

    // Text fields arrive as strings; only real file parts are acceptable.
    if (files.length === 0 || files.some((file) => typeof file === 'string')) {
      return errorResponse(400, 'missing_images', `Attach at least one file in the "${formField}" field.`, requestId);
    }
    if (files.length > maxImages) {
      return errorResponse(413, 'too_many_images', `At most ${maxImages} images are accepted.`, requestId);
    }
    for (const [index, file] of files.entries()) {
      // The declared type is only a first filter; the Python service inspects the actual bytes.
      if (!ALLOWED_IMAGE_TYPES.has(file.type)) {
        return errorResponse(400, 'invalid_image', `images[${index}] must be JPEG, PNG or WebP.`, requestId);
      }
      if (file.size === 0 || file.size > maxImageBytes) {
        return errorResponse(413, 'image_too_large', `images[${index}] is empty or exceeds the size limit.`, requestId);
      }
    }

    let result;
    try {
      const encodedImages = await Promise.all(
        files.map(async (file) => {
          const base64 = Buffer.from(await file.arrayBuffer()).toString('base64');
          return `data:${file.type};base64,${base64}`;
        }),
      );
      result = await client[operation](encodedImages, { requestId });
    } catch (error) {
      if (error && error.isClientError === true && error.status !== 401) {
        // The service rejected the upload itself (for example an unreadable or blurred image).
        // `details` carries the quality issues of each photograph, for display to the user.
        return errorResponse(error.status, error.code ?? 'invalid_image', error.message, requestId, error.details);
      }
      // Service unavailable, timed out, or misconfigured (a 401 means a wrong API key, which
      // is a server fault and must not be shown to the user as their own sign-in problem).
      logError('skin-analysis: service call failed', {
        requestId,
        status: error?.status,
        code: error?.code,
      });
      return errorResponse(502, 'analysis_unavailable', 'The analysis service is unavailable. Try again later.', requestId);
    }

    if (onResult) {
      try {
        await onResult({ user, result, requestId });
      } catch (error) {
        logError('skin-analysis: result handling failed', { requestId, error: String(error) });
        return errorResponse(500, 'internal_error', 'The request could not be processed.', requestId);
      }
    }

    return jsonResponse(200, result, requestId);
  };
}

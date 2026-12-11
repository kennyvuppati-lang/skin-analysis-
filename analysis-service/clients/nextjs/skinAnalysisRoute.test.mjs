// Run with:  node --test clients/nextjs
// Uses stub clients and synthetic bytes; no running service and no real images.

import test from 'node:test';
import assert from 'node:assert/strict';
import { createSkinAnalysisHandler } from './skinAnalysisRoute.mjs';

const SIGNED_IN_USER = { id: 'user-1' };

function imageFile(type = 'image/jpeg', sizeInBytes = 16) {
  return new File([new Uint8Array(sizeInBytes)], 'photo', { type });
}

function uploadRequest(files, field = 'images') {
  const form = new FormData();
  for (const file of files) form.append(field, file);
  return new Request('http://backend.test/api/skin-analysis/analyze', { method: 'POST', body: form });
}

/** Builds a handler around a stub client and records what the client received. */
function handlerWith({ outcome = { image_count: 1 }, user = SIGNED_IN_USER, ...overrides } = {}) {
  const calls = [];
  const client = {
    analyze: async (images, callOptions) => {
      calls.push({ images, callOptions });
      if (outcome instanceof Error) throw outcome;
      return outcome;
    },
  };
  const handler = createSkinAnalysisHandler({
    client,
    operation: 'analyze',
    authenticate: async () => user,
    logError: () => {},
    ...overrides,
  });
  return { handler, calls };
}

function serviceError(status, code) {
  return Object.assign(new Error('service message'), {
    status,
    code,
    isClientError: status >= 400 && status < 500,
  });
}

test('handler creation fails without an authenticate function', () => {
  const client = { analyze: async () => ({}) };
  assert.throws(() => createSkinAnalysisHandler({ client, operation: 'analyze' }), TypeError);
});

test('handler creation fails when the client lacks the operation', () => {
  assert.throws(
    () => createSkinAnalysisHandler({ client: {}, operation: 'analyze', authenticate: async () => null }),
    TypeError,
  );
});

test('unauthenticated callers receive 401 and the service is not called', async () => {
  const { handler, calls } = handlerWith({ user: null });

  const response = await handler(uploadRequest([imageFile()]));

  assert.equal(response.status, 401);
  assert.equal((await response.json()).error.code, 'unauthorized');
  assert.equal(calls.length, 0);
});

test('a valid upload is forwarded as data URIs and the result is returned', async () => {
  const { handler, calls } = handlerWith({ outcome: { image_count: 2 } });

  const response = await handler(uploadRequest([imageFile('image/jpeg'), imageFile('image/png')]));

  assert.equal(response.status, 200);
  assert.deepEqual(await response.json(), { image_count: 2 });
  assert.equal(response.headers.get('Cache-Control'), 'no-store');
  assert.equal(calls.length, 1);
  assert.match(calls[0].images[0], /^data:image\/jpeg;base64,/);
  assert.match(calls[0].images[1], /^data:image\/png;base64,/);
  assert.equal(calls[0].callOptions.requestId, response.headers.get('X-Request-Id'));
});

test('a request without files is rejected', async () => {
  const { handler, calls } = handlerWith();

  const response = await handler(uploadRequest([]));

  assert.equal(response.status, 400);
  assert.equal((await response.json()).error.code, 'missing_images');
  assert.equal(calls.length, 0);
});

test('a text value in the images field is rejected', async () => {
  const { handler } = handlerWith();
  const form = new FormData();
  form.append('images', 'not-a-file');
  const request = new Request('http://backend.test/api', { method: 'POST', body: form });

  const response = await handler(request);

  assert.equal((await response.json()).error.code, 'missing_images');
});

test('a body that is not form data is rejected', async () => {
  const { handler } = handlerWith();
  const request = new Request('http://backend.test/api', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: '{}',
  });

  const response = await handler(request);

  assert.equal(response.status, 400);
  assert.equal((await response.json()).error.code, 'invalid_form');
});

test('too many images are rejected', async () => {
  const { handler, calls } = handlerWith({ maxImages: 2 });

  const response = await handler(uploadRequest([imageFile(), imageFile(), imageFile()]));

  assert.equal(response.status, 413);
  assert.equal((await response.json()).error.code, 'too_many_images');
  assert.equal(calls.length, 0);
});

test('an unsupported file type is rejected', async () => {
  const { handler, calls } = handlerWith();

  const response = await handler(uploadRequest([imageFile('image/svg+xml')]));

  assert.equal(response.status, 400);
  assert.equal((await response.json()).error.code, 'invalid_image');
  assert.equal(calls.length, 0);
});

test('an oversized or empty file is rejected', async () => {
  const { handler } = handlerWith({ maxImageBytes: 8 });

  const oversized = await handler(uploadRequest([imageFile('image/jpeg', 9)]));
  const empty = await handler(uploadRequest([imageFile('image/jpeg', 0)]));

  assert.equal(oversized.status, 413);
  assert.equal((await empty.json()).error.code, 'image_too_large');
});

test('a service validation error is passed through with its code', async () => {
  const { handler } = handlerWith({ outcome: serviceError(422, 'image_too_small') });

  const response = await handler(uploadRequest([imageFile()]));

  assert.equal(response.status, 422);
  assert.equal((await response.json()).error.code, 'image_too_small');
});

test('a service outage is reported as 502 without internal details', async () => {
  const { handler } = handlerWith({ outcome: serviceError(503, 'http_error') });

  const response = await handler(uploadRequest([imageFile()]));
  const body = await response.json();

  assert.equal(response.status, 502);
  assert.equal(body.error.code, 'analysis_unavailable');
  assert.doesNotMatch(body.error.message, /service message/);
});

test('a rejected service API key is reported as 502, not as a user sign-in error', async () => {
  const { handler } = handlerWith({ outcome: serviceError(401, 'unauthorized') });

  const response = await handler(uploadRequest([imageFile()]));

  assert.equal(response.status, 502);
});

test('onResult receives the user and result, and its failure fails the request', async () => {
  const received = [];
  const { handler } = handlerWith({ onResult: async (context) => received.push(context) });
  const failing = handlerWith({
    onResult: async () => {
      throw new Error('database down');
    },
  });

  const response = await handler(uploadRequest([imageFile()]));
  const failedResponse = await failing.handler(uploadRequest([imageFile()]));

  assert.equal(response.status, 200);
  assert.deepEqual(received[0].user, SIGNED_IN_USER);
  assert.deepEqual(received[0].result, { image_count: 1 });
  assert.equal(failedResponse.status, 500);
  assert.equal((await failedResponse.json()).error.code, 'internal_error');
});

test('a photograph quality rejection is passed through with its details', async () => {
  const details = { images: [{ index: 0, acceptable: false, issues: [{ code: 'image_blurry', severity: 'reject' }] }] };
  const rejection = Object.assign(serviceError(422, 'photo_quality_rejected'), { details });
  const { handler } = handlerWith({ outcome: rejection });

  const response = await handler(uploadRequest([imageFile()]));
  const body = await response.json();

  assert.equal(response.status, 422);
  assert.equal(body.error.code, 'photo_quality_rejected');
  assert.deepEqual(body.error.details, details);
});

test('errors without details carry no details field', async () => {
  const { handler } = handlerWith({ outcome: serviceError(400, 'invalid_image') });

  const body = await (await handler(uploadRequest([imageFile()]))).json();

  assert.equal('details' in body.error, false);
});

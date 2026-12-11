'use strict';

// Run with:  node --test clients/node
// Uses a stub in place of fetch, so no running service is needed.

const test = require('node:test');
const assert = require('node:assert/strict');
const { SkinAnalysisClient, SkinAnalysisError } = require('./skinAnalysisClient.cjs');

const API_KEY = 'k'.repeat(40);

function jsonResponse(status, body, headers = {}) {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json', ...headers } });
}

/** Builds a client whose fetch replays the given responses (or thrown errors) in order. */
function clientWith(responses, options = {}) {
  const calls = [];
  const fetchStub = async (url, init) => {
    calls.push({ url, init });
    const next = responses[Math.min(calls.length - 1, responses.length - 1)];
    if (next instanceof Error) throw next;
    return next.clone();
  };
  const client = new SkinAnalysisClient({ baseUrl: 'http://svc:8000/', apiKey: API_KEY, fetch: fetchStub, ...options });
  return { client, calls };
}

test('constructor requires baseUrl and apiKey', () => {
  assert.throws(() => new SkinAnalysisClient({ apiKey: API_KEY }), TypeError);
  assert.throws(() => new SkinAnalysisClient({ baseUrl: 'http://svc' }), TypeError);
});

test('analyze posts images with the API key and returns the body', async () => {
  const { client, calls } = clientWith([jsonResponse(200, { image_count: 1 })]);

  const result = await client.analyze(['abc'], { requestId: 'req-1' });

  assert.deepEqual(result, { image_count: 1 });
  assert.equal(calls.length, 1);
  assert.equal(calls[0].url, 'http://svc:8000/v1/analyze');
  assert.equal(calls[0].init.method, 'POST');
  assert.equal(calls[0].init.headers['X-API-Key'], API_KEY);
  assert.equal(calls[0].init.headers['X-Request-Id'], 'req-1');
  assert.deepEqual(JSON.parse(calls[0].init.body), { images: ['abc'] });
});

test('questionnairePrefill uses its own endpoint', async () => {
  const { client, calls } = clientWith([jsonResponse(200, { colors: [] })]);

  await client.questionnairePrefill(['abc']);

  assert.equal(calls[0].url, 'http://svc:8000/v1/questionnaire-prefill');
});

test('empty image list is rejected before any request is made', () => {
  const { client, calls } = clientWith([jsonResponse(200, {})]);

  assert.throws(() => client.analyze([]), TypeError);
  assert.equal(calls.length, 0);
});

test('client errors are not retried and carry the service error code', async () => {
  const body = { error: { code: 'invalid_image', message: 'images[0] is not readable' }, request_id: 'rid-9' };
  const { client, calls } = clientWith([jsonResponse(400, body)]);

  await assert.rejects(client.analyze(['abc']), (error) => {
    assert.ok(error instanceof SkinAnalysisError);
    assert.equal(error.status, 400);
    assert.equal(error.code, 'invalid_image');
    assert.equal(error.requestId, 'rid-9');
    assert.equal(error.isClientError, true);
    return true;
  });
  assert.equal(calls.length, 1);
});

test('temporary failures are retried and then succeed', async () => {
  const { client, calls } = clientWith([
    jsonResponse(503, { error: { code: 'http_error', message: 'Service Unavailable' } }),
    new TypeError('fetch failed'),
    jsonResponse(200, { image_count: 1 }),
  ]);

  const result = await client.analyze(['abc']);

  assert.deepEqual(result, { image_count: 1 });
  assert.equal(calls.length, 3);
});

test('gives up after the configured number of retries', async () => {
  const { client, calls } = clientWith([new TypeError('fetch failed')], { retries: 1 });

  await assert.rejects(client.analyze(['abc']), (error) => {
    assert.ok(error instanceof SkinAnalysisError);
    assert.equal(error.status, undefined);
    assert.equal(error.isClientError, false);
    return true;
  });
  assert.equal(calls.length, 2);
});

test('toDataUri encodes a buffer', () => {
  assert.equal(SkinAnalysisClient.toDataUri(Buffer.from('hi'), 'image/png'), 'data:image/png;base64,aGk=');
});

test('skinParameters posts to the skin parameters endpoint', async () => {
  const { client, calls } = clientWith([jsonResponse(200, { overall_score: 80 })]);

  const result = await client.skinParameters(['abc']);

  assert.deepEqual(result, { overall_score: 80 });
  assert.equal(calls[0].url, 'http://svc:8000/v1/skin-parameters');
});

test('a photograph quality rejection exposes the details from the service', async () => {
  const details = { images: [{ index: 0, acceptable: false, issues: [{ code: 'image_blurry' }] }] };
  const { client, calls } = clientWith([
    jsonResponse(422, { error: { code: 'photo_quality_rejected', message: 'blurred', details }, request_id: 'r1' }),
  ]);

  await assert.rejects(client.analyze(['abc']), (error) => {
    assert.ok(error instanceof SkinAnalysisError);
    assert.equal(error.code, 'photo_quality_rejected');
    assert.deepEqual(error.details, details);
    assert.equal(error.isClientError, true);
    return true;
  });
  // A rejected photograph is the caller's fault, so the request is not retried.
  assert.equal(calls.length, 1);
});

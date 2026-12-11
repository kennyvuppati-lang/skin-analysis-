// Run with:
//   node --test src/app/pages/skin-parameters/skin-parameters-view.test.ts
// Requires Node.js 22.18 or later, which runs TypeScript files directly.
// The Angular build ignores this file because nothing imports it.

import test from 'node:test';
import assert from 'node:assert/strict';
import {
  PARAMETER_LABELS, buildNotices, buildOverallCard, buildScoreCards, levelForScore,
} from './skin-parameters-view.ts';
import type { SkinParameter, SkinParametersResponse } from './skin-parameters-view.ts';
import { describeQualityIssues } from '../../services/photo-quality.ts';

function parameter(score: number | null): SkinParameter {
  return score === null
    ? { score: null, level: null, assessed: false, summary: 'Not assessed. A face is required.' }
    : { score, level: levelForScore(score), assessed: true, summary: `Summary for ${score}.` };
}

function response(overrides: Partial<SkinParametersResponse> = {}): SkinParametersResponse {
  return {
    image_count: 1,
    images_without_skin: 0,
    overall_score: 72,
    parameters: {
      texture: parameter(90), acne: parameter(55), pigmentation: parameter(20),
      oil_balance: parameter(70), pores: parameter(40), under_eye: parameter(null),
    },
    images: [{ skin_detected: true, face_detected: true, quality_warnings: [] }],
    ...overrides,
  };
}

test('levels use the same boundaries as the service', () => {
  assert.equal(levelForScore(100), 'good');
  assert.equal(levelForScore(70), 'good');
  assert.equal(levelForScore(69), 'fair');
  assert.equal(levelForScore(40), 'fair');
  assert.equal(levelForScore(39), 'needs_attention');
  assert.equal(levelForScore(0), 'needs_attention');
});

test('one card is built per parameter, in display order', () => {
  const cards = buildScoreCards(response());

  assert.deepEqual(cards.map((card) => card.key), PARAMETER_LABELS.map(([key]) => key));
  assert.deepEqual(cards.map((card) => card.label),
    ['Uneven texture', 'Acne', 'Dark spots', 'Oiliness', 'Visible pores', 'Dark circles']);
});

test('cards carry the score, level and tone', () => {
  const [texture, acne, pigmentation] = buildScoreCards(response());

  assert.deepEqual([texture.score, texture.concern, texture.levelLabel, texture.tone], [90, 10, 'Low', 'good']);
  assert.deepEqual([acne.score, acne.concern, acne.levelLabel, acne.tone], [55, 45, 'Moderate', 'fair']);
  assert.deepEqual([pigmentation.score, pigmentation.concern, pigmentation.levelLabel, pigmentation.tone],
    [20, 80, 'High', 'attention']);
  assert.equal(texture.summary, 'Summary for 90.');
});

test('a parameter that was not assessed has no score and is never shown as zero', () => {
  const underEye = buildScoreCards(response())[5];

  assert.equal(underEye.assessed, false);
  assert.equal(underEye.score, null);
  assert.equal(underEye.levelLabel, 'Not assessed');
  assert.equal(underEye.concern, null, 'a parameter that was not assessed has no concern level');
  assert.equal(underEye.tone, 'none');
  assert.equal(underEye.summary, 'Not assessed. A face is required.');
});

test('missing or malformed parameters become "Not assessed"', () => {
  const malformed = response({
    parameters: {
      texture: { score: 140, level: 'good', assessed: true, summary: 'x' },
      acne: { score: Number.NaN, level: 'good', assessed: true, summary: 'x' },
      pigmentation: { score: '80' as unknown as number, level: 'good', assessed: true, summary: 'x' },
    },
  });

  const cards = buildScoreCards(malformed);

  assert.equal(cards.length, 6);
  assert.ok(cards.every((card) => card.assessed === false && card.score === null));
  assert.equal(buildScoreCards(null).length, 6);
  assert.equal(buildScoreCards(undefined).every((card) => !card.assessed), true);
});

test('the level shown always matches the score, even if the response disagrees', () => {
  const inconsistent = response({
    parameters: { texture: { score: 10, level: 'good', assessed: true, summary: 'x' } },
  });

  assert.equal(buildScoreCards(inconsistent)[0].levelLabel, 'High');
});

test('the overall card exists only when an overall score was computed', () => {
  assert.equal(buildOverallCard(response())?.score, 72);
  assert.equal(buildOverallCard(response())?.levelLabel, 'Low');
  assert.equal(buildOverallCard(response())?.concern, 28);
  assert.equal(buildOverallCard(response({ overall_score: null })), null);
  assert.equal(buildOverallCard(null), null);
});

test('a clean result has no notices', () => {
  assert.deepEqual(buildNotices(response()), []);
  assert.deepEqual(buildNotices(null), []);
});

test('a photograph without a face is explained', () => {
  const notices = buildNotices(response({ images: [{ skin_detected: true, face_detected: false }] }));

  assert.equal(notices.length, 1);
  assert.match(notices[0], /No face was found/);
});

test('a photograph without skin is explained, and the face notice is not added on top', () => {
  const none = buildNotices(response({
    images_without_skin: 1, images: [{ skin_detected: false, face_detected: false }],
  }));
  assert.equal(none.length, 1);
  assert.match(none[0], /No skin was found in the photograph/);

  const one = buildNotices(response({
    image_count: 2, images_without_skin: 1,
    images: [{ skin_detected: true, face_detected: true }, { skin_detected: false, face_detected: false }],
  }));
  assert.equal(one.length, 1);
  assert.match(one[0], /left out/);
});

test('service warnings are shown once each and unknown codes are ignored', () => {
  const notices = buildNotices(response({
    image_count: 2,
    images: [
      { skin_detected: true, face_detected: true, quality_warnings: ['image_blurry', 'face_too_small'] },
      { skin_detected: true, face_detected: true, quality_warnings: ['image_blurry', 'unknown_code'] },
    ],
  }));

  assert.equal(notices.length, 2);
  assert.match(notices[0], /blurred/);
  assert.match(notices[1], /Move closer/);
});

// ---------------------------------------------------------------- photograph quality advice

test('rejected photographs are named by their position', () => {
  const reports = [
    { index: 0, acceptable: true, issues: [] },
    { index: 1, acceptable: false, issues: [{ code: 'image_blurry', severity: 'reject' }] },
  ];

  assert.deepEqual(describeQualityIssues(reports, 'reject'),
    ['Photograph 2: it is out of focus. Hold the camera steady and retake it.']);
  assert.deepEqual(describeQualityIssues(reports, 'warning'), []);
});

test('the array order is used when a report has no index', () => {
  const reports = [{ acceptable: true, issues: [{ code: 'image_dim', severity: 'warning' }] }];

  assert.match(describeQualityIssues(reports, 'warning')[0], /^Photograph 1: it is dim/);
});

test('server text is never shown; an unknown code gets fixed fallback advice', () => {
  const reports = [{
    acceptable: false,
    issues: [
      { code: 'new_code', severity: 'reject', message: '<img src=x onerror=alert(1)>' },
      { code: 'constructor', severity: 'reject' },
    ],
  }];

  assert.deepEqual(describeQualityIssues(reports, 'reject'), [
    'Photograph 1: it cannot be used. Please retake it.',
    'Photograph 1: it cannot be used. Please retake it.',
  ]);
});

test('malformed quality data gives no advice and does not throw', () => {
  assert.deepEqual(describeQualityIssues(undefined, 'reject'), []);
  assert.deepEqual(describeQualityIssues('text', 'reject'), []);
  assert.deepEqual(describeQualityIssues([null, {}, { issues: [null] }], 'reject'), []);
});

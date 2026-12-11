// Run with:
//   node --test src/app/pages/skin-parameters/face-regions-view.test.ts
// Requires Node.js 22.18 or later, which runs TypeScript files directly.
// The Angular build ignores this file because nothing imports it.

import test from 'node:test';
import assert from 'node:assert/strict';
import {
  REGION_LABELS, buildBlemishMarkers, buildMarkerLayers, concernForScore, buildFaceFrame, buildFrameLayout, buildRegionViews, outlineToPoints,
  visibleRegions,
} from './skin-parameters-view.ts';
import type { FaceRegion, RegionParameter } from './skin-parameters-view.ts';

const TRIANGLE = [[0.2, 0.3], [0.4, 0.3], [0.3, 0.5]];

function scored(score: number | null): RegionParameter {
  return score === null
    ? { score: null, level: null, assessed: false }
    : { score, level: 'good', assessed: true };
}

function region(name: string, scores: Record<string, number | null>, outline: unknown = TRIANGLE): FaceRegion {
  const parameters: Record<string, RegionParameter> = {};
  for (const [key, score] of Object.entries(scores)) parameters[key] = scored(score);
  return {
    name, outline: outline as number[][], parameters,
    assessed: Object.values(scores).some((score) => score !== null),
  };
}

test('an outline becomes SVG polygon points', () => {
  assert.equal(outlineToPoints(TRIANGLE), '0.2,0.3 0.4,0.3 0.3,0.5');
});

test('an invalid outline is refused', () => {
  assert.equal(outlineToPoints(undefined), null);
  assert.equal(outlineToPoints('0,0 1,1 0,1'), null);
  assert.equal(outlineToPoints([[0, 0], [1, 1]]), null, 'fewer than three points');
  assert.equal(outlineToPoints([[0, 0], [1, 1], [0.5]]), null, 'a point with one coordinate');
  assert.equal(outlineToPoints([[0, 0], [1, 1], [0.5, 1.2]]), null, 'outside the image');
  assert.equal(outlineToPoints([[0, 0], [1, 1], [0.5, Number.NaN]]), null);
  assert.equal(outlineToPoints([[0, 0], [1, 1], ['0.5" onload="x', 0.5]]), null, 'text is never accepted');
  assert.equal(outlineToPoints(Array.from({ length: 201 }, () => [0.5, 0.5])), null, 'too many points');
});

test('regions are listed in display order with labels', () => {
  const views = buildRegionViews([
    region('chin', { texture: 80 }),
    region('forehead', { texture: 60 }),
    region('left_cheek', { texture: 30 }),
  ]);

  assert.deepEqual(views.map((view) => view.key), ['forehead', 'left_cheek', 'chin']);
  assert.deepEqual(views.map((view) => view.label), ['Forehead', 'Left cheek', 'Chin']);
});

test('the region shows its lowest assessed score, so one concern is not hidden by good scores', () => {
  const [view] = buildRegionViews([
    region('nose', { texture: 90, acne: 50, pigmentation: null, oil_balance: 10, pores: 30 }),
  ]);

  assert.equal(view.assessed, true);
  assert.equal(view.score, 10);
  assert.equal(view.lowestLabel, 'Oiliness');
  assert.equal(view.concern, 90);
  assert.equal(view.levelLabel, 'High');
  assert.equal(view.tone, 'attention');
  assert.deepEqual(view.scores.map((entry) => entry.key), ['texture', 'acne', 'oil_balance', 'pores']);
  assert.deepEqual(view.scores.map((entry) => entry.tone), ['good', 'fair', 'attention', 'attention']);
});

test('an under-eye region shows its single score', () => {
  const [view] = buildRegionViews([region('right_under_eye', { under_eye: 35 })]);

  assert.equal(view.label, 'Right under-eye');
  assert.equal(view.score, 35);
  assert.equal(view.levelLabel, 'High');
  assert.equal(view.concern, 65);
  assert.deepEqual(view.scores.map((entry) => entry.label), ['Dark circles']);
});

test('a region without assessed scores is shown as not assessed and never as zero', () => {
  const [view] = buildRegionViews([region('forehead', { texture: null, acne: null })]);

  assert.equal(view.assessed, false);
  assert.equal(view.score, null);
  assert.equal(view.lowestLabel, '');
  assert.equal(view.levelLabel, 'Not assessed');
  assert.equal(view.tone, 'none');
  assert.deepEqual(view.scores, []);
});

test('the level is derived from the score, not taken from the response', () => {
  const lying = region('chin', { texture: 10 });
  lying.parameters['texture'].level = 'good';

  assert.equal(buildRegionViews([lying])[0].scores[0].levelLabel, 'High');
});

test('unknown regions, malformed entries and invalid scores are left out', () => {
  const views = buildRegionViews([
    region('left_ear', { texture: 80 }),
    region('forehead', { texture: 80 }, [[0, 0], [2, 2], [0, 1]]),
    region('nose', { texture: 180, acne: 70 }),
    null,
    'chin',
    { name: 42 },
  ]);

  assert.deepEqual(views.map((view) => view.key), ['nose']);
  assert.deepEqual(views[0].scores.map((entry) => entry.key), ['acne']);
});

test('a missing or malformed region list gives no views', () => {
  assert.deepEqual(buildRegionViews(undefined), []);
  assert.deepEqual(buildRegionViews(null), []);
  assert.deepEqual(buildRegionViews({ forehead: {} }), []);
});

test('every service region has a label', () => {
  const serviceRegions = ['forehead', 'right_under_eye', 'left_under_eye', 'nose',
    'right_cheek', 'left_cheek', 'mouth_area', 'chin'];

  assert.deepEqual(REGION_LABELS.map(([key]) => key), serviceRegions);
});

test('the detail panel lists the selected region, or all regions when none is selected', () => {
  const views = buildRegionViews([region('forehead', { texture: 60 }), region('chin', { texture: 80 })]);

  assert.deepEqual(visibleRegions(views, null).map((view) => view.key), ['forehead', 'chin']);
  assert.deepEqual(visibleRegions(views, 'chin').map((view) => view.key), ['chin']);
  assert.deepEqual(visibleRegions(views, 'nose').map((view) => view.key), ['forehead', 'chin'], 'unknown selection');
});

test('the face frame is the area of the regions with space around it, kept inside the photograph', () => {
  const views = buildRegionViews([
    region('forehead', { texture: 60 }, [[0.4, 0.2], [0.6, 0.2], [0.5, 0.3]]),
    region('chin', { texture: 60 }, [[0.45, 0.5], [0.55, 0.5], [0.5, 0.6]]),
  ]);

  const frame = buildFaceFrame(views);

  const close = (actual: number, expected: number) => assert.ok(Math.abs(actual - expected) < 1e-9, `${actual}`);
  close(frame.left, 0.4 - 0.45 * 0.2);
  close(frame.width, 0.2 + 2 * 0.45 * 0.2);
  close(frame.top, 0.2 - 0.45 * 0.4);
  close(frame.height, 0.4 + 2 * 0.45 * 0.4);
});

test('the face frame never leaves the photograph, and is the whole photograph without regions', () => {
  const edge = buildFaceFrame(buildRegionViews([region('nose', { texture: 60 }, [[0, 0], [1, 0.1], [0.9, 1]])]));

  assert.deepEqual(edge, { left: 0, top: 0, width: 1, height: 1 });
  assert.deepEqual(buildFaceFrame([]), { left: 0, top: 0, width: 1, height: 1 });
});

test('the frame layout enlarges the photograph and keeps its proportions', () => {
  const layout = buildFrameLayout({ left: 0.25, top: 0.1, width: 0.5, height: 0.25 }, 800, 1200);

  assert.deepEqual(layout, {
    aspectRatio: (0.5 * 800) / (0.25 * 1200), widthPercent: 200, heightPercent: 400, leftPercent: -50, topPercent: -40,
  });
  assert.deepEqual(buildFrameLayout({ left: 0, top: 0, width: 1, height: 1 }, 640, 480), {
    aspectRatio: 640 / 480, widthPercent: 100, heightPercent: 100, leftPercent: -0, topPercent: -0,
  });
});

test('no frame layout without a valid photograph size', () => {
  assert.equal(buildFrameLayout({ left: 0, top: 0, width: 1, height: 1 }, 0, 480), null);
  assert.equal(buildFrameLayout({ left: 0, top: 0, width: 1, height: 1 }, Number.NaN, 480), null);
  assert.equal(buildFrameLayout({ left: 0, top: 0, width: 0, height: 1 }, 640, 480), null);
});

test('blemishes become markers that are larger than the blemish and never too small to see', () => {
  const markers = buildBlemishMarkers([
    { x: 0.5, y: 0.4, width: 0.05, height: 0.1 },
    { x: 0.2, y: 0.3, width: 0.001, height: 0.001 },
  ]);

  assert.deepEqual(markers[0], { centreX: 0.5, centreY: 0.4, radiusX: 0.025 * 1.6, radiusY: 0.05 * 1.6 });
  assert.deepEqual(markers[1], { centreX: 0.2, centreY: 0.3, radiusX: 0.006, radiusY: 0.006 });
});

test('malformed blemish data is left out and never throws', () => {
  assert.deepEqual(buildBlemishMarkers(undefined), []);
  assert.deepEqual(buildBlemishMarkers('many'), []);
  assert.deepEqual(buildBlemishMarkers([
    null, 'spot', { x: 0.5 }, { x: 1.5, y: 0.5, width: 0.1, height: 0.1 },
    { x: '0.5', y: 0.5, width: 0.1, height: 0.1 }, { x: 0.5, y: 0.5, width: Number.NaN, height: 0.1 },
  ]), []);
});

test('the number of blemish markers is limited', () => {
  const many = Array.from({ length: 500 }, () => ({ x: 0.5, y: 0.5, width: 0.01, height: 0.01 }));

  assert.equal(buildBlemishMarkers(many).length, 150);
});

test('the concern level is the reverse of the score, so more acne gives a higher value', () => {
  assert.equal(concernForScore(0), 100);
  assert.equal(concernForScore(100), 0);
  assert.equal(concernForScore(17.4), 83);
});

test('the finding layers come in a fixed order with counts and coverage, and shine is not a layer', () => {
  const layers = buildMarkerLayers({
    skin_detected: true,
    blemishes: [{ x: 0.5, y: 0.5, width: 0.01, height: 0.01 }, { x: 0.6, y: 0.5, width: 0.01, height: 0.01 }],
    dark_spots: [{ x: 0.3, y: 0.4, width: 0.05, height: 0.04 }],
    shine_areas: [{ x: 0.3, y: 0.4, width: 0.05, height: 0.04 }],
    coverage: { blemish_count: 2, blemish_percent: 1.2, dark_spot_percent: 3, shine_percent: 0 },
  });

  assert.deepEqual(layers.map((layer) => layer.key), ['blemishes', 'dark_spots']);
  assert.deepEqual(layers.map((layer) => layer.markers.length), [2, 1]);
  assert.deepEqual(layers.map((layer) => layer.summary), [
    '2 marked, covering 1.2% of the analysed skin', '1 marked, covering 3% of the analysed skin',
  ]);
});

test('missing or malformed findings give empty layers, and a bad percentage is not shown', () => {
  assert.deepEqual(buildMarkerLayers(undefined).map((layer) => layer.markers.length), [0, 0]);

  const layers = buildMarkerLayers({
    skin_detected: true, blemishes: 'many', dark_spots: [{ x: 0.3, y: 0.4, width: 0.05, height: 0.04 }],
    coverage: { dark_spot_percent: '<b>3</b>' },
  });

  assert.deepEqual(layers.map((layer) => layer.summary), ['None marked', '1 marked']);
});

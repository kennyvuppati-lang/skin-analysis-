/**
 * Turns the skin parameters response of the analysis service into what the screen shows.
 *
 * Pure TypeScript with no Angular imports, so the tests run directly in Node.js.
 *
 * The scores are cosmetic appearance estimates (0 to 100, higher is better). They are
 * not validated against dermatologist ratings and are not a medical assessment; the
 * screen must always show the disclaimer next to them.
 */

export type ParameterLevel = 'good' | 'fair' | 'needs_attention';

export interface SkinParameter {
  score: number | null;
  level: ParameterLevel | null;
  assessed: boolean;
  summary: string;
}

export interface SkinParameterImage {
  skin_detected: boolean;
  face_detected?: boolean;
  quality_warnings?: string[];
  /** Per-region scores; validated by buildRegionViews before use. */
  regions?: unknown;
  /** Positions of red blemishes and dark spots; validated by buildMarkerLayers before use. */
  blemishes?: unknown;
  dark_spots?: unknown;
  /** Counts and percentages of the analysed skin; validated by buildMarkerLayers before use. */
  coverage?: unknown;
}

export interface SkinParametersResponse {
  image_count: number;
  images_without_skin: number;
  overall_score: number | null;
  parameters: Record<string, SkinParameter>;
  images: SkinParameterImage[];
  photo_quality?: unknown;
  disclaimer?: string;
}

/** Colour family of a card. `none` is used when the parameter was not assessed. */
export type ScoreTone = 'good' | 'fair' | 'attention' | 'none';

export interface ScoreCard {
  key: string;
  label: string;
  assessed: boolean;
  /** 0 to 100, or null when not assessed. Never show null as zero. */
  score: number | null;
  /** 100 - score: the value shown to the user. Null when not assessed. */
  concern: number | null;
  levelLabel: string;
  tone: ScoreTone;
  summary: string;
}

/** Display order and labels. A parameter missing from this list is not shown. */
export const PARAMETER_LABELS: ReadonlyArray<readonly [string, string]> = [
  ['texture', 'Uneven texture'],
  ['acne', 'Acne'],
  ['pigmentation', 'Dark spots'],
  ['oil_balance', 'Oiliness'],
  ['pores', 'Visible pores'],
  ['under_eye', 'Dark circles'],
];

const LEVEL_LABELS: Record<ParameterLevel, string> = {
  good: 'Low',
  fair: 'Moderate',
  needs_attention: 'High',
};

const LEVEL_TONES: Record<ParameterLevel, ScoreTone> = {
  good: 'good',
  fair: 'fair',
  needs_attention: 'attention',
};

const WARNING_NOTICES: Record<string, string> = {
  image_blurry: 'A photograph looks blurred. Blur hides texture and pores, so those scores may be too high.',
  multiple_faces: 'More than one face was found. Only the largest face was scored.',
  face_too_small: 'The face is small in the photograph. Move closer for more reliable scores.',
};

const NOT_ASSESSED_SUMMARY = 'Not assessed.';

function isValidScore(score: unknown): score is number {
  return typeof score === 'number' && Number.isFinite(score) && score >= 0 && score <= 100;
}

/**
 * The concern level shown to the user, from 0 to 100, where a higher value means more of the concern.
 *
 * The service scores appearance with 100 as the best value. Users read "Acne 0" as "no acne", so the
 * screen shows the opposite direction: concern = 100 - score. It is a severity index of this analysis.
 * It is NOT the share of skin affected and NOT a probability; the screen says so next to the values.
 */
export function concernForScore(score: number): number {
  return 100 - Math.round(score);
}

/** The level for a score, using the same boundaries as the service. */
export function levelForScore(score: number): ParameterLevel {
  if (score >= 70) return 'good';
  if (score >= 40) return 'fair';
  return 'needs_attention';
}

function buildCard(key: string, label: string, parameter: SkinParameter | undefined): ScoreCard {
  if (!parameter || !parameter.assessed || !isValidScore(parameter.score)) {
    return {
      key, label, assessed: false, score: null, concern: null, levelLabel: 'Not assessed', tone: 'none',
      summary: (parameter && parameter.summary) || NOT_ASSESSED_SUMMARY,
    };
  }
  const score = Math.round(parameter.score);
  const level = levelForScore(score);
  return {
    key, label, assessed: true, score, concern: concernForScore(score),
    levelLabel: LEVEL_LABELS[level], tone: LEVEL_TONES[level], summary: parameter.summary || '',
  };
}

/** One card per parameter, in display order. Missing or malformed entries become "Not assessed". */
export function buildScoreCards(response: SkinParametersResponse | null | undefined): ScoreCard[] {
  const parameters = (response && response.parameters) || {};
  return PARAMETER_LABELS.map(([key, label]) => buildCard(key, label, parameters[key]));
}

/** The overall score as a card, or null when no parameter was assessed. */
export function buildOverallCard(response: SkinParametersResponse | null | undefined): ScoreCard | null {
  if (!response || !isValidScore(response.overall_score)) return null;
  return buildCard('overall', 'Overall', {
    score: response.overall_score, level: null, assessed: true,
    summary: 'Average of the assessed concerns.',
  });
}

/** Messages about what limited the result. Each message appears once. */
export function buildNotices(response: SkinParametersResponse | null | undefined): string[] {
  if (!response) return [];
  const notices: string[] = [];
  const images = Array.isArray(response.images) ? response.images : [];

  if (images.length > 0 && images.every((image) => !image.skin_detected)) {
    notices.push('No skin was found in the photograph. Please upload a clear photograph of the face.');
  } else if (response.images_without_skin > 0) {
    notices.push('No skin was found in one photograph, so it was left out of the scores.');
  }

  const anySkin = images.some((image) => image.skin_detected);
  if (anySkin && images.every((image) => !image.face_detected)) {
    notices.push(
      'No face was found, so the photograph was scored as a skin close-up and the under-eye area was ' +
      'not assessed. For all six scores, upload a front-facing photograph of the face.',
    );
  }

  const warningCodes = new Set(images.flatMap((image) => image.quality_warnings || []));
  for (const [code, text] of Object.entries(WARNING_NOTICES)) {
    if (warningCodes.has(code)) notices.push(text);
  }
  return notices;
}

// ---------------------------------------------------------------------------------------------
// Face regions
//
// For every photograph with a detected face the service returns a list of face regions. Each
// region has an outline (points as fractions of the image width and height) and cosmetic scores.
// Everything received is validated here, because the outline ends up in an SVG attribute and
// the scores in the page. This code lives in this file, and not in its own, because Node.js
// runs the tests without a bundler and resolves no extension-less imports between source files.
// ---------------------------------------------------------------------------------------------
export interface RegionParameter {
  score: number | null;
  level: ParameterLevel | null;
  assessed: boolean;
}

export interface FaceRegion {
  name: string;
  outline: number[][];
  assessed: boolean;
  parameters: Record<string, RegionParameter>;
}

export interface RegionScore {
  key: string;
  label: string;
  score: number;
  /** 100 - score: the value shown to the user. */
  concern: number;
  levelLabel: string;
  tone: ScoreTone;
}

export interface RegionView {
  key: string;
  label: string;
  /** SVG polygon points in a 0-to-1 coordinate system, for example "0.2,0.3 0.4,0.3 0.3,0.5". */
  points: string;
  assessed: boolean;
  /**
   * Lowest of the assessed scores of this region, or null when nothing was assessed. The lowest
   * score is shown, and not the average, so that one clear concern is not hidden by good scores.
   */
  score: number | null;
  /** Label of the parameter with the lowest score, for example "Acne"; empty when not assessed. */
  lowestLabel: string;
  /** Concern level of that parameter (100 - score), or null when nothing was assessed. */
  concern: number | null;
  levelLabel: string;
  tone: ScoreTone;
  scores: RegionScore[];
}

/**
 * Display order and labels. A region missing from this list is not shown.
 * "Right" and "left" are the person's own right and left.
 */
export const REGION_LABELS: ReadonlyArray<readonly [string, string]> = [
  ['forehead', 'Forehead'],
  ['right_under_eye', 'Right under-eye'],
  ['left_under_eye', 'Left under-eye'],
  ['nose', 'Nose'],
  ['right_cheek', 'Right cheek'],
  ['left_cheek', 'Left cheek'],
  ['mouth_area', 'Around the mouth'],
  ['chin', 'Chin'],
];

/** Display order and labels of the scores inside a region. */
const REGION_PARAMETER_LABELS: ReadonlyArray<readonly [string, string]> = [
  ['texture', 'Uneven texture'],
  ['acne', 'Acne'],
  ['pigmentation', 'Dark spots'],
  ['oil_balance', 'Oiliness'],
  ['pores', 'Visible pores'],
  ['under_eye', 'Dark circles'],
];

/** An outline longer than this is not one the service produces, so it is refused. */
const MAX_OUTLINE_POINTS = 200;

function isFraction(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value) && value >= 0 && value <= 1;
}

/** The outline as SVG polygon points, or null when it is not a list of at least three valid points. */
export function outlineToPoints(outline: unknown): string | null {
  if (!Array.isArray(outline) || outline.length < 3 || outline.length > MAX_OUTLINE_POINTS) return null;
  const parts: string[] = [];
  for (const point of outline) {
    if (!Array.isArray(point) || point.length !== 2 || !isFraction(point[0]) || !isFraction(point[1])) {
      return null;
    }
    // Built from validated numbers only, so no text from the response reaches the attribute.
    parts.push(`${point[0]},${point[1]}`);
  }
  return parts.join(' ');
}

function buildScores(parameters: Record<string, RegionParameter> | undefined): RegionScore[] {
  const scores: RegionScore[] = [];
  for (const [key, label] of REGION_PARAMETER_LABELS) {
    const parameter = parameters ? parameters[key] : undefined;
    if (!parameter || !parameter.assessed || !isValidScore(parameter.score)) continue;
    const score = Math.round(parameter.score);
    const level = levelForScore(score);
    scores.push({
      key, label, score, concern: concernForScore(score),
      levelLabel: LEVEL_LABELS[level], tone: LEVEL_TONES[level],
    });
  }
  return scores;
}

/** One view per known region with a drawable outline, in display order. */
export function buildRegionViews(regions: unknown): RegionView[] {
  if (!Array.isArray(regions)) return [];
  const byName = new Map<string, FaceRegion>();
  for (const region of regions) {
    if (region && typeof region === 'object' && typeof (region as FaceRegion).name === 'string') {
      byName.set((region as FaceRegion).name, region as FaceRegion);
    }
  }

  const views: RegionView[] = [];
  for (const [key, label] of REGION_LABELS) {
    const region = byName.get(key);
    const points = region ? outlineToPoints(region.outline) : null;
    if (!region || points === null) continue;

    const scores = buildScores(region.parameters);
    if (scores.length === 0) {
      views.push({
        key, label, points, assessed: false, score: null, lowestLabel: '', concern: null,
        levelLabel: 'Not assessed', tone: 'none', scores,
      });
      continue;
    }
    const lowest = scores.reduce((worst, entry) => (entry.score < worst.score ? entry : worst));
    views.push({
      key, label, points, assessed: true, score: lowest.score, lowestLabel: lowest.label, concern: lowest.concern,
      levelLabel: lowest.levelLabel, tone: lowest.tone, scores,
    });
  }
  return views;
}

/** The regions to list in the detail panel: the selected one, or all of them when none is selected. */
export function visibleRegions(views: RegionView[], selectedKey: string | null): RegionView[] {
  if (selectedKey === null) return views;
  const selected = views.filter((view) => view.key === selectedKey);
  return selected.length > 0 ? selected : views;
}

/** A rectangle inside the photograph, as fractions of its width and height. */
export interface FaceFrame {
  left: number;
  top: number;
  width: number;
  height: number;
}

/** How to place the whole photograph inside a box that shows only the frame. Sizes are percentages of the box. */
export interface FrameLayout {
  /** Width of the box divided by its height. */
  aspectRatio: number;
  widthPercent: number;
  heightPercent: number;
  leftPercent: number;
  topPercent: number;
}

const WHOLE_PHOTOGRAPH: FaceFrame = { left: 0, top: 0, width: 1, height: 1 };
/** Space kept around the regions, as a share of their extent, so that the whole head stays visible. */
const FRAME_PADDING = 0.45;

/**
 * The part of the photograph to show: the area covered by the regions with some space around it.
 * A face that is small in the photograph is enlarged this way. Without regions it is the whole photograph.
 */
export function buildFaceFrame(views: RegionView[]): FaceFrame {
  const xs: number[] = [];
  const ys: number[] = [];
  for (const view of views) {
    for (const pair of view.points.split(' ')) {
      const [x, y] = pair.split(',').map(Number);
      if (Number.isFinite(x) && Number.isFinite(y)) {
        xs.push(x);
        ys.push(y);
      }
    }
  }
  if (xs.length === 0) return WHOLE_PHOTOGRAPH;

  const minX = Math.min(...xs), maxX = Math.max(...xs);
  const minY = Math.min(...ys), maxY = Math.max(...ys);
  const left = Math.max(0, minX - FRAME_PADDING * (maxX - minX));
  const right = Math.min(1, maxX + FRAME_PADDING * (maxX - minX));
  const top = Math.max(0, minY - FRAME_PADDING * (maxY - minY));
  const bottom = Math.min(1, maxY + FRAME_PADDING * (maxY - minY));
  if (right - left <= 0 || bottom - top <= 0) return WHOLE_PHOTOGRAPH;
  return { left, top, width: right - left, height: bottom - top };
}

/** Layout that shows `frame` of a photograph with the given pixel size, without distorting it. */
export function buildFrameLayout(frame: FaceFrame, photographWidth: number, photographHeight: number): FrameLayout | null {
  const valid = [photographWidth, photographHeight, frame.width, frame.height].every(
    (value) => Number.isFinite(value) && value > 0);
  if (!valid) return null;
  return {
    aspectRatio: (frame.width * photographWidth) / (frame.height * photographHeight),
    widthPercent: 100 / frame.width,
    heightPercent: 100 / frame.height,
    leftPercent: (-frame.left / frame.width) * 100,
    topPercent: (-frame.top / frame.height) * 100,
  };
}

/** One red blemish to mark on the photograph, in the same 0-to-1 coordinates as the region outlines. */
export interface BlemishMarker {
  centreX: number;
  centreY: number;
  radiusX: number;
  radiusY: number;
}

/** More markers than this is not what the service sends, so the rest is ignored. */
const MAX_BLEMISH_MARKERS = 150;
/** A marker is drawn this much larger than the blemish, and never smaller than the minimum, so that it stays visible. */
const MARKER_SCALE = 1.6;
const MIN_MARKER_RADIUS = 0.006;

/** Markers for the red blemishes the service located. Malformed entries are left out. */
export function buildBlemishMarkers(blemishes: unknown): BlemishMarker[] {
  if (!Array.isArray(blemishes)) return [];
  const markers: BlemishMarker[] = [];
  for (const blemish of blemishes.slice(0, MAX_BLEMISH_MARKERS)) {
    if (!blemish || typeof blemish !== 'object') continue;
    const { x, y, width, height } = blemish as Record<string, unknown>;
    if (!isFraction(x) || !isFraction(y) || !isFraction(width) || !isFraction(height)) continue;
    markers.push({
      centreX: x, centreY: y,
      radiusX: Math.max((width / 2) * MARKER_SCALE, MIN_MARKER_RADIUS),
      radiusY: Math.max((height / 2) * MARKER_SCALE, MIN_MARKER_RADIUS),
    });
  }
  return markers;
}

/** One kind of finding drawn on the photograph, with a switch to show or hide it. */
export interface MarkerLayer {
  key: 'blemishes' | 'dark_spots';
  label: string;
  markers: BlemishMarker[];
  /** What was found in plain words, for example "34 marked, covering 2.1% of the analysed skin". */
  summary: string;
  /** What the finding can indicate, with the caution that it is an estimate. */
  explanation: string;
}

const LAYER_DEFINITIONS: ReadonlyArray<{
  key: MarkerLayer['key']; label: string; percentKey: string; explanation: string;
}> = [
  {
    key: 'blemishes', label: 'Red blemishes', percentKey: 'blemish_percent',
    explanation: 'Red blemishes can indicate acne. Blemishes that are not red are missed.',
  },
  {
    key: 'dark_spots', label: 'Dark spots', percentKey: 'dark_spot_percent',
    explanation: 'Compact spots darker than the skin around them can indicate pigmentation. A shadow or a mole can be marked by mistake.',
  },

];

function isPercent(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value) && value >= 0 && value <= 100;
}

/** The finding layers of one photograph, in a fixed order. A layer without findings has no markers. */
export function buildMarkerLayers(image: SkinParameterImage | null | undefined): MarkerLayer[] {
  const coverage = (image && typeof image.coverage === 'object' && image.coverage !== null)
    ? image.coverage as Record<string, unknown> : {};
  return LAYER_DEFINITIONS.map(({ key, label, percentKey, explanation }) => {
    const markers = buildBlemishMarkers(image ? image[key] : undefined);
    const percent = coverage[percentKey];
    const covered = isPercent(percent) ? `, covering ${percent}% of the analysed skin` : '';
    const summary = markers.length === 0 ? 'None marked' : `${markers.length} marked${covered}`;
    return { key, label, markers, summary, explanation };
  });
}

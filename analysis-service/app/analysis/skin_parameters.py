"""Cosmetic skin appearance scores from a photograph.

Six parameters are scored from 0 to 100, where a higher score means a better
appearance: texture, acne, pigmentation, oil balance, pores, and under-eye.

IMPORTANT LIMITATIONS
* Every score is a heuristic computed with classical image processing. The
  anchor values below were chosen by engineering judgement and have NOT been
  validated against dermatologist ratings. Treat the output as an estimate.
* Lighting, camera processing, make-up and image compression change the result.
* The under-eye score needs a face. A face-detection model (see face_detector.py)
  locates the eyes, and the regions under them are placed from those positions.
  Without a detected, front-facing face the under-eye score is not assessed.
* When a face is found, only the skin inside the face area is scored.
* With a landmark model (see face_landmarks.py) the eyes, eyebrows and lips are left
  out of the scored skin, and every score is also reported per face region (forehead,
  cheeks, nose, and so on; see face_regions.py). The region scores use the same
  unvalidated heuristics on a smaller area, so they are noisier than the face scores.
* This is a cosmetic estimate. It is not a medical assessment.

The analyzer is stateless and deterministic: the same image gives the same output.
"""

import math
from dataclasses import replace

import cv2
import numpy as np
from scipy import ndimage

from .face_regions import REGION_NAMES, UNDER_EYE_REGIONS, build_face_regions, region_outline

# All pixel-scale constants below assume the image has been resized to this longest side.
ANALYSIS_SIDE = 768
# Below this share of skin-coloured pixels the photograph is treated as unusable.
MIN_SKIN_FRACTION = 0.15
# Non-skin holes smaller than this share of the skin area (spots, shine) are kept as skin;
# larger holes (eyes, eyebrows, mouth, hair) stay excluded.
MAX_FILLED_HOLE_FRACTION = 0.005
# The face box from the detector is widened by this share on every side so that the
# forehead and the jaw line stay inside the scored area.
FACE_BOX_MARGIN = 0.15
# A face lower than this share of the image height shows too little detail for pores and texture.
MIN_FACE_HEIGHT_FRACTION = 0.30
# When a face is found, the analysis runs on a square this many times the larger side of the
# face box, enlarged to ANALYSIS_SIDE. Every pixel-scale constant is then relative to the size
# of the face and not to how the photograph was framed. Matches the landmark model's crop.
FACE_CROP_SCALE = 1.5

# --- Red blemishes. Unvalidated heuristics. ---
# A blemish is redder than the skin around it by at least this much (Lab a* units, 8-bit).
# The threshold rises with the colour noise of the photograph, up to the maximum.
BLEMISH_MIN_CONTRAST = 4.0
BLEMISH_MAX_CONTRAST = 7.0
BLEMISH_NOISE_FACTOR = 4.0
BLEMISH_MIN_PIXELS = 8
# Larger red areas (a flush, a birthmark, a sunburn) are not counted as blemishes.
BLEMISH_MAX_SKIN_FRACTION = 0.015
# A blemish is roughly round: its box is at most this elongated and at least this full.
BLEMISH_MAX_ELONGATION = 3.0
BLEMISH_MIN_FILL = 0.35
# A blemish or a dark spot lies ON the skin: at least this share of the ring of pixels around it
# must be scored skin. Marks at the edge of lips, eyebrows, hair or the face outline fail this.
MARK_SURROUND_PIXELS = 6
MIN_SKIN_AROUND_MARK = 0.85

# --- Dark spots. Unvalidated heuristics. ---
# A dark spot is darker than the skin around it by at least this much (Lab lightness, 8-bit).
DARK_SPOT_MIN_CONTRAST = 6.0
# The contrast levels at which spots are looked for, from the most sensitive to the strictest.
DARK_SPOT_CONTRAST_LEVELS = (DARK_SPOT_MIN_CONTRAST, 10.0, 15.0, 22.0)
# Blur scales, in pixels, of the spot detail and of the skin it is compared with.
DARK_SPOT_DETAIL_SIGMA = 3
DARK_SPOT_SURROUND_SIGMA = 16
# Dips up to this many pixels across are found by the surface test.
DARK_SPOT_MAX_DIAMETER = 71
DARK_SPOT_MIN_PIXELS = 40
# Larger dark areas are shadows, a beard or the shaded side of the face, not spots.
DARK_SPOT_MAX_SKIN_FRACTION = 0.03
# A spot is compact; creases, hair strands and shadow bands are long and thin.
DARK_SPOT_MAX_ELONGATION = 3.0
DARK_SPOT_MIN_FILL = 0.4
# Hair, eyebrows and nostrils are far darker than pigmented skin: a spot keeps at least this
# share of the lightness of the skin.
DARK_SPOT_MIN_RELATIVE_LIGHTNESS = 0.5
# A strand of hair is thin, so its average is light, but its core is near-black. The darkest
# pixel of a spot keeps at least this share of the lightness of the skin.
DARK_SPOT_MIN_RELATIVE_CORE_LIGHTNESS = 0.42
# Lips and inflamed skin are darker than skin but also clearly redder (Lab a* units); they are not pigment.
DARK_SPOT_MAX_EXTRA_REDNESS = 5.0

# Acne severity is the worse of two measures: (value that scores 100, value that scores 0).
ACNE_AREA_ANCHORS = (0.0005, 0.03)   # share of the skin area covered by blemishes
ACNE_DENSITY_ANCHORS = (0.1, 3.0)    # blemishes per 10,000 skin pixels
# At most this many blemish positions are returned per photograph, largest first.
MAX_REPORTED_BLEMISHES = 150
# Dark spots are fewer and larger; at most this many are returned.
MAX_REPORTED_AREAS = 60

# Under-eye geometry, in units of the distance between the eyes, measured downwards from
# each eye. Engineering estimates from typical facial proportions; not clinically validated.
UNDER_EYE_BAND = (0.18, 0.36)
CHEEK_BAND = (0.55, 0.75)
BAND_HALF_WIDTH = 0.22
MIN_BAND_PIXELS = 50

LEVEL_GOOD = 'good'
LEVEL_FAIR = 'fair'
LEVEL_NEEDS_ATTENTION = 'needs_attention'

PARAMETER_NAMES = ('texture', 'acne', 'pigmentation', 'oil_balance', 'pores', 'under_eye')
# Parameters measured from the skin surface of any area, as opposed to the under-eye comparison.
SURFACE_PARAMETER_NAMES = ('texture', 'acne', 'pigmentation', 'oil_balance', 'pores')

# A face region is scored only when it holds at least this many usable skin pixels and at
# least this share of the region is usable skin (hair, a beard or glasses can cover a region).
MIN_REGION_PIXELS = 200
MIN_REGION_SKIN_FRACTION = 0.35

# (value that scores 100, value that scores 0) for each raw measurement. Unvalidated heuristics.
SCORE_ANCHORS = {
    'texture': (1.0, 6.0),        # robust spread of fine brightness detail, in 8-bit lightness units
    'acne': (0.0, 1.0),           # severity from 0 to 1; see ACNE_AREA_ANCHORS and ACNE_DENSITY_ANCHORS
    'pigmentation': (0.002, 0.10),  # share of the skin area covered by dark patches
    'oil_balance': (0.002, 0.08),   # share of the skin area covered by shine
    'pores': (1.0, 30.0),         # small dark dots per 10,000 skin pixels
    'under_eye': (3.0, 25.0),     # lightness drop from cheek to under-eye, in 8-bit lightness units
}

SUMMARIES = {
    'texture': {
        LEVEL_GOOD: 'Skin surface appears smooth.',
        LEVEL_FAIR: 'Skin surface shows some unevenness.',
        LEVEL_NEEDS_ATTENTION: 'Skin surface appears rough or uneven.',
    },
    'acne': {
        LEVEL_GOOD: 'Few or no red blemishes were found.',
        LEVEL_FAIR: 'Some red blemishes were found, which can indicate mild acne.',
        LEVEL_NEEDS_ATTENTION: 'Many red blemishes were found, which can indicate acne.',
    },
    'pigmentation': {
        LEVEL_GOOD: 'Skin tone appears even.',
        LEVEL_FAIR: 'Some darker patches were found.',
        LEVEL_NEEDS_ATTENTION: 'Noticeable darker patches were found.',
    },
    'oil_balance': {
        LEVEL_GOOD: 'Little surface shine was found.',
        LEVEL_FAIR: 'Some surface shine was found.',
        LEVEL_NEEDS_ATTENTION: 'Strong surface shine was found, which can indicate oily skin.',
    },
    'pores': {
        LEVEL_GOOD: 'Pores are not prominent.',
        LEVEL_FAIR: 'Pores are moderately visible.',
        LEVEL_NEEDS_ATTENTION: 'Pores are prominent.',
    },
    'under_eye': {
        LEVEL_GOOD: 'The under-eye area is close to the cheek tone.',
        LEVEL_FAIR: 'The under-eye area is somewhat darker than the cheeks.',
        LEVEL_NEEDS_ATTENTION: 'The under-eye area is clearly darker than the cheeks.',
    },
}
NOT_ASSESSED_SUMMARY = {
    'under_eye': 'Not assessed. A front-facing photograph that clearly shows the face is required.',
}
DEFAULT_NOT_ASSESSED_SUMMARY = 'Not assessed. Not enough skin was visible in the photograph.'


def score_from_measure(value, good, bad):
    """Map a raw measurement onto 0-100, where `good` scores 100 and `bad` scores 0."""
    fraction = (float(value) - good) / (bad - good)
    return int(round(100 * (1.0 - min(max(fraction, 0.0), 1.0))))


def level_for_score(score):
    if score >= 70:
        return LEVEL_GOOD
    if score >= 40:
        return LEVEL_FAIR
    return LEVEL_NEEDS_ATTENTION


def _parameter(name, measure):
    """Build the response entry for one parameter; `measure` is None when it was not assessed."""
    if measure is None:
        return {
            'score': None, 'level': None, 'assessed': False,
            'summary': NOT_ASSESSED_SUMMARY.get(name, DEFAULT_NOT_ASSESSED_SUMMARY),
        }
    score = score_from_measure(measure, *SCORE_ANCHORS[name])
    level = level_for_score(score)
    return {'score': score, 'level': level, 'assessed': True, 'summary': SUMMARIES[name][level]}


def _overall(parameters):
    scores = [entry['score'] for entry in parameters.values() if entry['assessed']]
    return int(round(sum(scores) / len(scores))) if scores else None


class SkinParameterAnalyzer:
    """Scores cosmetic skin parameters for one RGB image. Holds no state between calls.

    `face_detector` is optional. Without it the image is scored as a skin close-up and
    the under-eye parameter is never assessed.

    `landmark_detector` is optional and needs `face_detector`. With it the result also
    holds scores per face region.
    """

    def __init__(self, face_detector=None, landmark_detector=None):
        self._face_detector = face_detector
        self._landmark_detector = landmark_detector

    def analyze_image(self, image_rgb):
        image = self._resize(image_rgb)
        faces = self._face_detector.detect(image) if self._face_detector else []
        # The largest face is the subject; people in the background are ignored.
        face = faces[0] if faces else None

        warnings = []
        if len(faces) > 1:
            warnings.append('multiple_faces')
        if face and face.height < MIN_FACE_HEIGHT_FRACTION * image.shape[0]:
            warnings.append('face_too_small')

        # The analysed area as (left, top, width, height) fractions of the photograph.
        frame = (0.0, 0.0, 1.0, 1.0)
        if face:
            image, face, frame = self._crop_to_face(image_rgb, image.shape, face)

        face_regions = None
        if face and self._landmark_detector:
            landmarks = self._landmark_detector.locate(image, face)
            face_regions = build_face_regions(landmarks, image.shape) if landmarks is not None else None
            if face_regions is None or not face_regions.skin_area.any():
                # The landmark model is a second opinion on the detection. When it does not confirm
                # a face (an ear, a cheek close-up or a pattern can fool the detector), the photograph
                # is scored as a skin close-up, with no under-eye score from a face that is not there.
                image, face, frame, face_regions = self._resize(image_rgb), None, (0.0, 0.0, 1.0, 1.0), None
                warnings = [code for code in warnings if code not in ('multiple_faces', 'face_too_small')]

        # The area in which skin is looked for: the landmark-based face without eyes, eyebrows
        # and lips when available, otherwise the widened face box, otherwise the whole image.
        if face_regions and face_regions.skin_area.any():
            search_area = face_regions.skin_area
        else:
            face_regions = None
            search_area = self._face_region(face, image.shape) if face else None
        raw_mask = self._skin_colour_mask(image, search_area)
        skin_fraction = float(raw_mask.mean())
        # With a face, judge the amount of skin against the face area, not the whole image,
        # so that a correctly detected face in a wide photograph is still scored.
        reference_fraction = float(raw_mask.sum() / search_area.sum()) if face else skin_fraction

        if reference_fraction < MIN_SKIN_FRACTION:
            parameters = {name: _parameter(name, None) for name in PARAMETER_NAMES}
            return {
                'skin_detected': False, 'face_detected': face is not None,
                'skin_coverage': round(skin_fraction, 3), 'parameters': parameters,
                'overall_score': None, 'regions': [], 'blemishes': [], 'dark_spots': [],
                'coverage': None, 'quality_warnings': ['no_skin_detected'] + warnings,
            }

        skin_mask = self._fill_small_holes(raw_mask)
        if face_regions:
            # Filling must not bring back the eyes, eyebrows or lips.
            skin_mask &= face_regions.skin_area
            # A strong highlight on oily skin is white, not skin-coloured, and can be larger than
            # the holes filled above. Inside the face it is still skin and must count as shine.
            skin_mask |= face_regions.skin_area & self._highlight_mask(image, skin_mask)

        # Stay away from the outline, where hair, background and shadows contaminate the measurements.
        inner_mask = cv2.erode(skin_mask.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)
        if inner_mask.sum() < 500:
            inner_mask = skin_mask

        lab = cv2.cvtColor(image, cv2.COLOR_RGB2LAB).astype(np.float32)
        # A 3x3 median removes single-pixel sensor noise without blurring pores or spots.
        lightness = cv2.medianBlur(lab[:, :, 0].astype(np.uint8), 3).astype(np.float32)
        redness = lab[:, :, 1]
        mask_weight = inner_mask.astype(np.float32)

        # Every surface finding is located once for the whole face, then counted per area.
        blemish_labels = self._blemish_labels(redness, mask_weight, inner_mask)
        red_spots = blemish_labels > 0
        findings = {
            'detail': lightness - self._masked_blur(lightness, mask_weight, 3),
            'blemish_labels': blemish_labels,
            'dark_patches': self._dark_patch_mask(lightness, redness, mask_weight, inner_mask, red_spots),
            'shine': self._shine_mask(image, inner_mask),
            'pore_labels': self._pore_labels(lightness, mask_weight, inner_mask),
        }
        measures = self._surface_measures(findings, inner_mask)

        regions = []
        if face_regions:
            front_facing = self._is_front_facing(face)
            under_eye_measures = {
                name: self._region_under_eye_measure(lightness, inner_mask, face_regions, name)
                if front_facing else None
                for name in UNDER_EYE_REGIONS
            }
            regions = self._score_regions(findings, inner_mask, face_regions, under_eye_measures, frame)
            # Both sides are needed for the face score, as one side alone may be in shadow.
            sides = list(under_eye_measures.values())
            measures['under_eye'] = sum(sides) / len(sides) if all(side is not None for side in sides) else None
        else:
            measures['under_eye'] = self._under_eye_measure(lightness, raw_mask, face) if face else None
        parameters = {name: _parameter(name, measures[name]) for name in PARAMETER_NAMES}

        if self._is_blurry(lightness, inner_mask):
            # A blurred photograph hides pores and texture, which inflates those scores.
            warnings.append('image_blurry')

        return {
            'skin_detected': True, 'face_detected': face is not None,
            'skin_coverage': round(skin_fraction, 3),
            'parameters': parameters, 'overall_score': _overall(parameters),
            'regions': regions,
            'blemishes': self._positions(red_spots, frame, MAX_REPORTED_BLEMISHES),
            'dark_spots': self._positions(findings['dark_patches'], frame, MAX_REPORTED_AREAS),
            'coverage': self._coverage(findings, inner_mask),
            'quality_warnings': warnings,
        }

    # ------------------------------------------------------------------ preparation

    @staticmethod
    def _resize(image_rgb):
        height, width = image_rgb.shape[:2]
        scale = ANALYSIS_SIDE / max(height, width)
        interpolation = cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR
        return cv2.resize(image_rgb, (max(1, round(width * scale)), max(1, round(height * scale))),
                          interpolation=interpolation)

    @staticmethod
    def _crop_to_face(image_rgb, detection_shape, face):
        """Cut the face out of the full-resolution photograph and enlarge it to the analysis size.

        `face` was detected on a resized copy of shape `detection_shape`. Returns the image to
        analyse, the face in the coordinates of that image, and the cut-out as (left, top, width,
        height) fractions of the photograph, which maps results back onto the photograph.
        """
        full_height, full_width = image_rgb.shape[:2]
        to_full = full_width / detection_shape[1]
        half_side = FACE_CROP_SCALE * max(face.width, face.height) * to_full / 2
        centre_x = (face.left + face.width / 2) * to_full
        centre_y = (face.top + face.height / 2) * to_full
        x0, x1 = max(0, int(round(centre_x - half_side))), min(full_width, int(round(centre_x + half_side)))
        y0, y1 = max(0, int(round(centre_y - half_side))), min(full_height, int(round(centre_y + half_side)))

        crop = image_rgb[y0:y1, x0:x1]
        analysed = SkinParameterAnalyzer._resize(crop)
        to_crop = analysed.shape[1] / crop.shape[1]

        def move(point):
            return ((point[0] * to_full - x0) * to_crop, (point[1] * to_full - y0) * to_crop)

        left, top = move((face.left, face.top))
        moved_face = replace(
            face, left=left, top=top,
            width=face.width * to_full * to_crop, height=face.height * to_full * to_crop,
            right_eye=move(face.right_eye), left_eye=move(face.left_eye), nose=move(face.nose),
            mouth_right=move(face.mouth_right), mouth_left=move(face.mouth_left),
        )
        frame = (x0 / full_width, y0 / full_height, (x1 - x0) / full_width, (y1 - y0) / full_height)
        return analysed, moved_face, frame

    @staticmethod
    def _face_region(face, image_shape):
        """Boolean mask of the face box, widened by FACE_BOX_MARGIN and clipped to the image."""
        height, width = image_shape[:2]
        margin_x, margin_y = FACE_BOX_MARGIN * face.width, FACE_BOX_MARGIN * face.height
        x0 = max(0, int(face.left - margin_x))
        y0 = max(0, int(face.top - margin_y))
        x1 = min(width, int(math.ceil(face.left + face.width + margin_x)))
        y1 = min(height, int(math.ceil(face.top + face.height + margin_y)))
        region = np.zeros((height, width), bool)
        region[y0:y1, x0:x1] = True
        return region

    @staticmethod
    def _skin_colour_mask(image, region=None):
        """Largest connected region of skin-coloured pixels, optionally limited to `region`.

        The chroma range is the widely used YCrCb skin range. Chroma depends little on
        brightness, so light and dark skin both fall inside it, but this has not been
        verified on real photographs across skin tones.
        """
        ycrcb = cv2.cvtColor(image, cv2.COLOR_RGB2YCrCb)
        mask = cv2.inRange(ycrcb, (0, 133, 77), (255, 173, 127))
        if region is not None:
            mask[~region] = 0
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
        if count <= 1:
            return np.zeros(mask.shape, bool)
        largest = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        return labels == largest

    @staticmethod
    def _fill_small_holes(mask):
        """Treat small non-skin islands inside the skin (red spots, shine) as skin."""
        holes = (~mask).astype(np.uint8)
        count, labels, stats, _ = cv2.connectedComponentsWithStats(holes, connectivity=4)
        limit = MAX_FILLED_HOLE_FRACTION * mask.sum()
        height, width = mask.shape
        filled = mask.copy()
        for label in range(1, count):
            left, top, box_width, box_height, area = stats[label]
            touches_border = left == 0 or top == 0 or left + box_width == width or top + box_height == height
            if not touches_border and area <= limit:
                filled[labels == label] = True
        return filled

    @staticmethod
    def _masked_blur(values, mask_weight, sigma):
        """Gaussian blur that ignores pixels outside the mask, so the background cannot leak in."""
        blurred_values = cv2.GaussianBlur(values * mask_weight, (0, 0), sigma)
        blurred_weight = cv2.GaussianBlur(mask_weight, (0, 0), sigma)
        return blurred_values / np.maximum(blurred_weight, 1e-3)

    @staticmethod
    def _component_mask(binary, min_area, max_area):
        """Keep only the connected components whose area lies within the given range."""
        count, labels, stats, _ = cv2.connectedComponentsWithStats(binary.astype(np.uint8), connectivity=8)
        areas = stats[:, cv2.CC_STAT_AREA]
        keep = (areas >= min_area) & (areas <= max_area)
        keep[0] = False  # label 0 is the background
        return keep[labels], int(keep.sum())

    # ------------------------------------------------------------------ measurements

    @staticmethod
    def _surface_measures(findings, mask):
        """Raw measurement of every surface parameter over the skin pixels in `mask`."""
        area = float(mask.sum())
        # Texture: the median-based spread of fine brightness detail ignores isolated spots.
        detail = findings['detail'][mask]
        # Distinct positive labels: label 0 is skin without a dot.
        pore_count = np.count_nonzero(np.unique(findings['pore_labels'][mask]))
        return {
            'texture': 1.4826 * float(np.median(np.abs(detail - np.median(detail)))),
            'acne': SkinParameterAnalyzer._acne_severity(findings['blemish_labels'][mask], area),
            'pigmentation': float(findings['dark_patches'][mask].sum()) / area,
            'oil_balance': float(findings['shine'][mask].sum()) / area,
            'pores': pore_count / area * 10_000,
        }

    @staticmethod
    def _acne_severity(blemish_labels, area):
        """Severity from 0 (clear) to 1, the worse of the covered area and the number of blemishes.

        The count matters because many small blemishes cover little area but are not mild.
        """
        def severity(value, good, bad):
            return min(max((value - good) / (bad - good), 0.0), 1.0)

        covered_share = np.count_nonzero(blemish_labels) / area
        # One blemish is left out of the count: a single spot in a small region is not a density,
        # and a single false detection must not lower the score much. Its area still counts.
        counted = max(np.count_nonzero(np.unique(blemish_labels)) - 1, 0)
        per_10k_pixels = counted / area * 10_000
        return max(severity(covered_share, *ACNE_AREA_ANCHORS), severity(per_10k_pixels, *ACNE_DENSITY_ANCHORS))

    @staticmethod
    def _coverage(findings, mask):
        """What was found, in plain units: counts, and percentages of the analysed skin area."""
        area = float(mask.sum())

        def percent(found):
            return round(100.0 * float(np.count_nonzero(found[mask])) / area, 1)

        return {
            'blemish_count': int(np.count_nonzero(np.unique(findings['blemish_labels'][mask]))),
            'blemish_percent': percent(findings['blemish_labels']),
            'dark_spot_percent': percent(findings['dark_patches']),
            'shine_percent': percent(findings['shine']),
        }

    @staticmethod
    def _positions(found, frame, limit):
        """Position of every connected area in the boolean mask `found`, largest first.

        Each entry is the centre (x, y) and the size (width, height) of the box around one area,
        as fractions of the photograph.
        """
        count, _, stats, centroids = cv2.connectedComponentsWithStats(found.astype(np.uint8), connectivity=8)
        height, width = found.shape
        order = sorted(range(1, count), key=lambda label: -stats[label, cv2.CC_STAT_AREA])
        positions = []
        for label in order[:limit]:
            positions.append({
                'x': round(frame[0] + float(centroids[label][0]) / width * frame[2], 4),
                'y': round(frame[1] + float(centroids[label][1]) / height * frame[3], 4),
                'width': round(float(stats[label, cv2.CC_STAT_WIDTH]) / width * frame[2], 4),
                'height': round(float(stats[label, cv2.CC_STAT_HEIGHT]) / height * frame[3], 4),
            })
        return positions

    def _score_regions(self, findings, skin_mask, face_regions, under_eye_measures, frame):
        """Scores for every face region, in the fixed order of REGION_NAMES."""
        regions = []
        for name in REGION_NAMES:
            region_mask = face_regions.masks[name]
            outline = region_outline(region_mask, face_regions.eye_distance)
            if not outline:
                continue  # The region lies outside the photograph.
            # From fractions of the analysed area to fractions of the photograph.
            outline = [[round(frame[0] + x * frame[2], 4), round(frame[1] + y * frame[3], 4)] for x, y in outline]

            if name in UNDER_EYE_REGIONS:
                measures = {'under_eye': under_eye_measures[name]}
            else:
                usable = region_mask & skin_mask
                enough_skin = (usable.sum() >= MIN_REGION_PIXELS
                               and usable.sum() >= MIN_REGION_SKIN_FRACTION * region_mask.sum())
                measures = (self._surface_measures(findings, usable) if enough_skin
                            else dict.fromkeys(SURFACE_PARAMETER_NAMES))

            parameters = {}
            for parameter_name, measure in measures.items():
                entry = _parameter(parameter_name, measure)
                parameters[parameter_name] = {key: entry[key] for key in ('score', 'level', 'assessed')}
            regions.append({
                'name': name, 'outline': outline,
                'assessed': any(entry['assessed'] for entry in parameters.values()),
                'parameters': parameters,
            })
        return regions

    @staticmethod
    def _region_under_eye_measure(lightness, skin_mask, face_regions, name):
        """Lightness drop from the cheek band to one under-eye region, or None when not measurable."""
        under_eye = lightness[face_regions.masks[name] & skin_mask]
        cheek = lightness[face_regions.under_eye_references[name] & skin_mask]
        if under_eye.size < MIN_BAND_PIXELS or cheek.size < MIN_BAND_PIXELS:
            return None
        return max(float(np.median(cheek)) - float(np.median(under_eye)), 0.0)

    def _blemish_labels(self, redness, mask_weight, mask):
        """Label image of compact areas redder than the skin around them: one positive number each."""
        local = self._masked_blur(redness, mask_weight, 2) - self._masked_blur(redness, mask_weight, 25)
        values = local[mask]
        noise_spread = 1.4826 * float(np.median(np.abs(values - np.median(values))))
        # Colour noise (sensor noise, compression) must not be counted, so the threshold follows it.
        threshold = min(max(BLEMISH_MIN_CONTRAST, BLEMISH_NOISE_FACTOR * noise_spread), BLEMISH_MAX_CONTRAST)

        count, labels, stats, _ = cv2.connectedComponentsWithStats(
            ((local > threshold) & mask).astype(np.uint8), connectivity=8)
        areas = stats[:, cv2.CC_STAT_AREA].astype(np.float32)
        box_widths = stats[:, cv2.CC_STAT_WIDTH].astype(np.float32)
        box_heights = stats[:, cv2.CC_STAT_HEIGHT].astype(np.float32)
        elongation = np.maximum(box_widths, box_heights) / np.maximum(np.minimum(box_widths, box_heights), 1)
        is_blemish = ((areas >= BLEMISH_MIN_PIXELS) & (areas <= BLEMISH_MAX_SKIN_FRACTION * mask.sum())
                      & (elongation <= BLEMISH_MAX_ELONGATION)
                      & (areas >= BLEMISH_MIN_FILL * box_widths * box_heights)
                      & (self._skin_share_around(labels, count, mask) >= MIN_SKIN_AROUND_MARK))
        is_blemish[0] = False  # label 0 is the background
        return np.where(is_blemish[labels], labels, 0)

    @staticmethod
    def _skin_share_around(labels, count, mask):
        """For every labelled area, the share of the ring of pixels around it that is scored skin."""
        side = 2 * MARK_SURROUND_PIXELS + 1
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (side, side))
        # Growing the label image gives every ring pixel the label of the area it surrounds.
        grown = cv2.dilate(labels.astype(np.float32), kernel).astype(np.int32)
        ring = (grown > 0) & (labels == 0)
        ring_pixels = np.bincount(grown[ring], minlength=count)
        ring_skin_pixels = np.bincount(grown[ring & mask], minlength=count)
        return ring_skin_pixels / np.maximum(ring_pixels, 1)

    def _dark_patch_mask(self, lightness, redness, mask_weight, mask, red_spots):
        """Compact spots of skin darker than the skin around them.

        Darker alone is not enough: lips, eyebrows, hair, creases and shading are darker too. Each
        candidate must also be compact, lie on the skin, keep a skin-like lightness and not be red.
        """
        # Compare every pixel with the skin in its near neighbourhood. The neighbourhood is kept
        # small on purpose: a face has broad shading (its outline, the side of the nose, the area
        # between two highlights), and a wide neighbourhood marks all of that as one dark network
        # that swallows the real spots. A spot-sized neighbourhood responds to spots and only
        # weakly to broad shading.
        local = (self._masked_blur(lightness, mask_weight, DARK_SPOT_DETAIL_SIGMA)
                 - self._masked_blur(lightness, mask_weight, DARK_SPOT_SURROUND_SIGMA))
        # Second test: the pixel must also lie in a dip of a surface stretched over the skin (a
        # morphological closing). Next to lips, eyebrows and hair the first test fires, because the
        # blur mixes their dark edge into the comparison; the surface test does not, because the
        # skin there slopes steadily and has no dip. On a face the surface test alone is useless
        # (everything between two highlights is a dip), so both tests are required together.
        smooth = self._masked_blur(lightness, mask_weight, 2)
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (DARK_SPOT_MAX_DIAMETER, DARK_SPOT_MAX_DIAMETER))
        # Pixels outside the skin are lowest for the dilation and highest for the erosion, so
        # neither step takes them into account.
        raised = cv2.dilate(np.where(mask, smooth, 0.0).astype(np.float32), kernel)
        surface = cv2.erode(np.where(mask, raised, 255.0).astype(np.float32), kernel)
        in_dip = (surface - smooth) > DARK_SPOT_MIN_CONTRAST

        skin_lightness = float(np.median(lightness[mask]))
        skin_redness = float(np.median(redness[mask]))
        max_pixels = DARK_SPOT_MAX_SKIN_FRACTION * mask.sum()
        opening = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
        flat_lightness, flat_redness = lightness.ravel(), redness.ravel()

        # The tests run at several contrast levels. At the lowest level a spot on a shaded part of
        # the face is joined to the shading around it and fails the shape tests as one large area.
        # At a stricter level the shading drops out and the spot, which is deeper, stands alone.
        spots = np.zeros(mask.shape, bool)
        for contrast in DARK_SPOT_CONTRAST_LEVELS:

            candidates = ((local < -contrast) & in_dip & mask & ~red_spots).astype(np.uint8)
            # Thin bridges join a spot to a shadow band next to it; opening the shapes cuts them.
            candidates = cv2.morphologyEx(candidates, cv2.MORPH_OPEN, opening)
            count, labels, stats, _ = cv2.connectedComponentsWithStats(candidates, connectivity=8)
            if count <= 1:
                continue
            areas = stats[:, cv2.CC_STAT_AREA].astype(np.float32)
            box_widths = stats[:, cv2.CC_STAT_WIDTH].astype(np.float32)
            box_heights = stats[:, cv2.CC_STAT_HEIGHT].astype(np.float32)
            elongation = np.maximum(box_widths, box_heights) / np.maximum(np.minimum(box_widths, box_heights), 1)

            # Average and darkest colour of every candidate, compared with the typical skin colour.
            flat_labels = labels.ravel()
            mean_lightness = np.bincount(flat_labels, weights=flat_lightness, minlength=count) / np.maximum(areas, 1)
            mean_redness = np.bincount(flat_labels, weights=flat_redness, minlength=count) / np.maximum(areas, 1)
            darkest = np.asarray(ndimage.minimum(lightness, labels=labels, index=np.arange(count)), np.float32)

            is_spot = ((areas >= DARK_SPOT_MIN_PIXELS) & (areas <= max_pixels)
                       & (elongation <= DARK_SPOT_MAX_ELONGATION)
                       & (areas >= DARK_SPOT_MIN_FILL * box_widths * box_heights)
                       & (self._skin_share_around(labels, count, mask) >= MIN_SKIN_AROUND_MARK)
                       & (mean_lightness >= DARK_SPOT_MIN_RELATIVE_LIGHTNESS * skin_lightness)
                       & (darkest >= DARK_SPOT_MIN_RELATIVE_CORE_LIGHTNESS * skin_lightness)
                       & (mean_redness <= skin_redness + DARK_SPOT_MAX_EXTRA_REDNESS))
            is_spot[0] = False  # label 0 is the background
            spots |= is_spot[labels]
        return spots

    @staticmethod
    def _highlight_mask(image, skin_mask):
        """Pixels anywhere in the image that are much brighter and paler than the skin in `skin_mask`."""
        hsv = cv2.cvtColor(image, cv2.COLOR_RGB2HSV).astype(np.float32)
        saturation, brightness = hsv[:, :, 1], hsv[:, :, 2]
        median_saturation = float(np.median(saturation[skin_mask]))
        median_brightness = float(np.median(brightness[skin_mask]))
        # The cap keeps highlights detectable on skin that is already very bright.
        bright = brightness >= min(median_brightness + 35, 245)
        washed_out = saturation < 0.6 * median_saturation
        return bright & washed_out

    @staticmethod
    def _shine_mask(image, mask):
        """Bright, washed-out highlights on the skin."""
        return SkinParameterAnalyzer._highlight_mask(image, mask) & mask

    def _pore_labels(self, lightness, mask_weight, mask):
        """Label image of small dark dots: every dot has its own positive number, the rest is 0."""
        fine = self._masked_blur(lightness, mask_weight, 1) - self._masked_blur(lightness, mask_weight, 3)
        values = fine[mask]
        noise_spread = 1.4826 * float(np.median(np.abs(values - np.median(values))))
        # The threshold rises with the noise level so that sensor noise is not counted as pores.
        threshold = max(3.0, 3.5 * noise_spread)
        count, labels, stats, _ = cv2.connectedComponentsWithStats(
            ((fine < -threshold) & mask).astype(np.uint8), connectivity=8)
        areas = stats[:, cv2.CC_STAT_AREA]
        is_pore = (areas >= 2) & (areas <= 60)
        is_pore[0] = False  # label 0 is the background
        return np.where(is_pore[labels], labels, 0)

    @staticmethod
    def _is_front_facing(face):
        """True when the nose tip projects between the eyes, away from both."""
        eye_distance = face.eye_distance
        if eye_distance < 20:
            return False
        right_eye, left_eye = np.array(face.right_eye), np.array(face.left_eye)
        along = (left_eye - right_eye) / eye_distance
        return 0.25 <= float(np.dot(np.array(face.nose) - right_eye, along)) / eye_distance <= 0.75

    @staticmethod
    def _under_eye_measure(lightness, skin_colour_mask, face):
        """Lightness drop from the cheeks to the areas under the eyes, or None when not measurable.

        The bands are placed from the detected eye positions, along the line that joins the
        eyes, so a tilted head is handled. A face turned to the side is not assessed because
        one under-eye area is then hidden or in shadow.
        """
        eye_distance = face.eye_distance
        if eye_distance < 20:
            return None  # The face is too small for the bands to contain meaningful detail.

        right_eye, left_eye = np.array(face.right_eye), np.array(face.left_eye)
        along = (left_eye - right_eye) / eye_distance
        down = np.array([-along[1], along[0]])
        eye_centre = (right_eye + left_eye) / 2
        mouth_centre = (np.array(face.mouth_right) + np.array(face.mouth_left)) / 2
        if np.dot(down, mouth_centre - eye_centre) < 0:
            down = -down

        # Front-facing check: the nose tip must project between the eyes, away from both.
        nose_position = np.dot(np.array(face.nose) - right_eye, along) / eye_distance
        if not 0.25 <= nose_position <= 0.75:
            return None

        def band_values(band):
            """Lightness of the skin pixels in one band under each eye."""
            region = np.zeros(lightness.shape, np.uint8)
            for eye in (right_eye, left_eye):
                corners = [eye + side * BAND_HALF_WIDTH * eye_distance * along + depth * eye_distance * down
                           for side, depth in ((-1, band[0]), (1, band[0]), (1, band[1]), (-1, band[1]))]
                cv2.fillConvexPoly(region, np.round(corners).astype(np.int32), 1)
            # Eyelashes, glasses frames and hair are not skin-coloured and are left out.
            return lightness[(region == 1) & skin_colour_mask]

        under_eye, cheek = band_values(UNDER_EYE_BAND), band_values(CHEEK_BAND)
        if under_eye.size < MIN_BAND_PIXELS or cheek.size < MIN_BAND_PIXELS:
            return None
        return max(float(np.median(cheek)) - float(np.median(under_eye)), 0.0)

    @staticmethod
    def _is_blurry(lightness, mask):
        return float(cv2.Laplacian(lightness, cv2.CV_32F)[mask].var()) < 4.0


def combine_parameter_results(results):
    """Average each parameter across the images in which it was assessed."""
    combined = {}
    for name in PARAMETER_NAMES:
        scores = [result['parameters'][name]['score'] for result in results
                  if result['parameters'][name]['assessed']]
        if not scores:
            combined[name] = _parameter(name, None)
            continue
        score = int(round(sum(scores) / len(scores)))
        level = level_for_score(score)
        combined[name] = {'score': score, 'level': level, 'assessed': True, 'summary': SUMMARIES[name][level]}
    return combined, _overall(combined)

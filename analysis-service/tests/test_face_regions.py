"""Tests for the face landmark model, the face regions, and the per-region scores.

The only photograph used is the public-domain NASA portrait that ships with
scikit-image (`skimage.data.astronaut`). No user or patient data is involved.
"""

import cv2
import numpy as np
import pytest
from skimage import data

from app.analysis.face_detector import FaceDetector, FaceModelError
from app.analysis.face_landmarks import LANDMARK_COUNT, MODEL_PATH, FaceLandmarkDetector
from app.analysis.face_regions import (LEFT_EYE, REGION_NAMES, RIGHT_EYE, UNDER_EYE_REGIONS, build_face_regions,
                                       region_outline)
from app.analysis.skin_parameters import (SURFACE_PARAMETER_NAMES, SkinParameterAnalyzer, level_for_score)

from .conftest import encode, make_skin


@pytest.fixture(scope='module')
def face_detector():
    return FaceDetector()


@pytest.fixture(scope='module')
def landmark_detector():
    return FaceLandmarkDetector()


@pytest.fixture(scope='module')
def portrait():
    # The head and shoulders part of the photograph, enlarged so the face has usable detail.
    crop = np.ascontiguousarray(data.astronaut()[0:300, 100:400])
    return cv2.resize(crop, (768, 768), interpolation=cv2.INTER_LINEAR)


@pytest.fixture(scope='module')
def face(face_detector, portrait):
    return face_detector.detect(portrait)[0]


@pytest.fixture(scope='module')
def landmarks(landmark_detector, portrait, face):
    return landmark_detector.locate(portrait, face)


@pytest.fixture(scope='module')
def regions(landmarks, portrait):
    return build_face_regions(landmarks, portrait.shape)


@pytest.fixture(scope='module')
def analyzer(face_detector, landmark_detector):
    return SkinParameterAnalyzer(face_detector, landmark_detector)


def rotate(image, degrees):
    centre = (image.shape[1] / 2, image.shape[0] / 2)
    matrix = cv2.getRotationMatrix2D(centre, degrees, 1.0)
    return cv2.warpAffine(image, matrix, (image.shape[1], image.shape[0]), borderValue=(128, 128, 128)), matrix


# ---------------------------------------------------------------- landmark model

def test_landmarks_agree_with_the_face_detector(landmarks, face):
    assert landmarks.shape == (LANDMARK_COUNT, 2)
    assert np.isfinite(landmarks).all()

    # Two independent models must place the eyes in the same position.
    tolerance = 0.25 * face.eye_distance
    assert np.linalg.norm(landmarks[list(RIGHT_EYE)].mean(axis=0) - face.right_eye) < tolerance
    assert np.linalg.norm(landmarks[list(LEFT_EYE)].mean(axis=0) - face.left_eye) < tolerance


def test_landmarks_follow_a_tilted_head(face_detector, landmark_detector, portrait, landmarks):
    tilted, matrix = rotate(portrait, 20)
    tilted_face = face_detector.detect(tilted)[0]

    tilted_landmarks = landmark_detector.locate(tilted, tilted_face)

    expected = landmarks @ matrix[:, :2].T + matrix[:, 2]
    assert np.median(np.linalg.norm(tilted_landmarks - expected, axis=1)) < 0.1 * tilted_face.eye_distance


def test_no_landmarks_when_the_crop_holds_no_face(landmark_detector, face):
    assert landmark_detector.locate(make_skin(768, 768), face) is None


def test_landmark_detection_is_deterministic_and_does_not_modify_the_input(landmark_detector, portrait, face):
    original = portrait.copy()

    first = landmark_detector.locate(portrait, face)

    assert np.array_equal(first, landmark_detector.locate(portrait, face))
    assert np.array_equal(portrait, original)


def test_landmark_detector_rejects_an_image_that_is_not_rgb_uint8(landmark_detector, face):
    with pytest.raises(ValueError):
        landmark_detector.locate(np.zeros((100, 100), np.uint8), face)


def test_landmark_detector_refuses_a_tampered_or_missing_model(tmp_path):
    with pytest.raises(FaceModelError, match='SHA-256'):
        FaceLandmarkDetector(MODEL_PATH, expected_sha256='0' * 64)
    with pytest.raises(FaceModelError, match='not found'):
        FaceLandmarkDetector(str(tmp_path / 'absent.tflite'))


# ---------------------------------------------------------------- regions

def test_every_region_exists_and_regions_do_not_overlap(regions, portrait):
    assert tuple(regions.masks) == REGION_NAMES
    coverage = np.zeros(portrait.shape[:2], np.int32)
    for name, mask in regions.masks.items():
        assert mask.sum() > 100, name
        assert not (mask & ~regions.skin_area).any(), name
        coverage += mask
    assert coverage.max() == 1


def test_regions_lie_where_the_names_say(regions, face):
    def centre(name):
        rows, columns = np.nonzero(regions.masks[name])
        return columns.mean(), rows.mean()

    eye_line = (face.right_eye[1] + face.left_eye[1]) / 2
    mouth_line = (face.mouth_right[1] + face.mouth_left[1]) / 2
    assert centre('forehead')[1] < eye_line
    assert eye_line < centre('right_under_eye')[1] < face.nose[1]
    assert eye_line < centre('left_under_eye')[1] < face.nose[1]
    assert eye_line < centre('nose')[1] < mouth_line
    assert centre('chin')[1] > mouth_line
    # The person's right side is on the left of a photograph that is not mirrored.
    assert centre('right_cheek')[0] < face.nose[0] < centre('left_cheek')[0]
    assert centre('right_under_eye')[0] < face.nose[0] < centre('left_under_eye')[0]


def test_eyes_and_mouth_are_not_part_of_the_scored_skin(regions, face):
    for x, y in (face.right_eye, face.left_eye):
        assert not regions.skin_area[int(round(y)), int(round(x))]
    mouth_x = (face.mouth_right[0] + face.mouth_left[0]) / 2
    mouth_y = (face.mouth_right[1] + face.mouth_left[1]) / 2
    assert not regions.skin_area[int(round(mouth_y)), int(round(mouth_x))]


def test_unusable_landmarks_give_no_regions():
    assert build_face_regions(np.zeros((10, 2), np.float32), (768, 768, 3)) is None
    assert build_face_regions(np.full((LANDMARK_COUNT, 2), np.nan, np.float32), (768, 768, 3)) is None
    # All points in one place: the eyes are too close together to place anything.
    assert build_face_regions(np.full((LANDMARK_COUNT, 2), 50.0, np.float32), (768, 768, 3)) is None


def test_outline_is_normalised_and_encloses_the_region(regions):
    mask = regions.masks['nose']

    outline = region_outline(mask, regions.eye_distance)

    assert len(outline) >= 3
    assert all(0.0 <= x <= 1.0 and 0.0 <= y <= 1.0 for x, y in outline)
    height, width = mask.shape
    polygon = np.round(np.array(outline) * [width, height]).astype(np.int32)
    redrawn = np.zeros(mask.shape, np.uint8)
    cv2.fillPoly(redrawn, [polygon.reshape(-1, 1, 2)], 1)
    overlap = (redrawn.astype(bool) & mask).sum() / (redrawn.astype(bool) | mask).sum()
    assert overlap > 0.85


def test_outline_of_an_empty_region_is_empty():
    assert region_outline(np.zeros((50, 50), bool), 40.0) == []


# ---------------------------------------------------------------- per-region scores

def test_analyzer_reports_scores_for_every_region(analyzer, portrait):
    result = analyzer.analyze_image(portrait)

    assert result['face_detected'] is True
    assert [region['name'] for region in result['regions']] == list(REGION_NAMES)
    for region in result['regions']:
        expected = ('under_eye',) if region['name'] in UNDER_EYE_REGIONS else SURFACE_PARAMETER_NAMES
        assert tuple(region['parameters']) == expected
        assert set(region) == {'name', 'outline', 'assessed', 'parameters'}
        for entry in region['parameters'].values():
            assert set(entry) == {'score', 'level', 'assessed'}
            if entry['assessed']:
                assert 0 <= entry['score'] <= 100
                assert entry['level'] == level_for_score(entry['score'])
            else:
                assert entry['score'] is None and entry['level'] is None


def test_a_blemish_lowers_the_score_of_its_own_region_only(analyzer, portrait, regions):
    """Red spots painted on one cheek must show in that cheek and not in the other."""
    rows, columns = np.nonzero(cv2.erode(regions.masks['left_cheek'].astype(np.uint8), np.ones((25, 25), np.uint8)))
    blemished = portrait.copy()
    rng = np.random.default_rng(3)
    for index in rng.choice(rows.size, 12, replace=False):
        cv2.circle(blemished, (int(columns[index]), int(rows[index])), 5, (200, 70, 70), -1)
    blemished = cv2.GaussianBlur(blemished, (0, 0), 1)

    def acne(image):
        return {region['name']: region['parameters']['acne']['score']
                for region in analyzer.analyze_image(image)['regions'] if 'acne' in region['parameters']}

    before, after = acne(portrait), acne(blemished)
    assert after['left_cheek'] < before['left_cheek'] - 30
    # The detection threshold follows the colour noise of the whole face, so the other
    # regions may move by a few points, but no more.
    assert abs(after['right_cheek'] - before['right_cheek']) <= 5
    assert abs(after['forehead'] - before['forehead']) <= 5


def add_faint_blemishes(image, mask, count, sigma, redness=12, seed=5):
    """Add soft red bumps of realistic contrast: Lab a* raised by `redness`, fading over `sigma` pixels."""
    rng = np.random.default_rng(seed)
    rows, columns = np.nonzero(mask)
    bump = np.zeros(image.shape[:2], np.float32)
    for index in rng.choice(rows.size, count, replace=False):
        spot = np.zeros_like(bump)
        spot[rows[index], columns[index]] = 1.0
        spot = cv2.GaussianBlur(spot, (0, 0), sigma)
        bump = np.maximum(bump, spot / spot.max())
    lab = cv2.cvtColor(image, cv2.COLOR_RGB2LAB).astype(np.float32)
    lab[:, :, 1] += redness * bump
    lab[:, :, 0] -= 0.4 * redness * bump
    return cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB)


def cheeks_forehead_and_chin(regions):
    mask = (regions.masks['left_cheek'] | regions.masks['right_cheek']
            | regions.masks['forehead'] | regions.masks['chin'])
    return cv2.erode(mask.astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)


def test_a_clear_face_keeps_a_good_acne_score(analyzer, portrait):
    result = analyzer.analyze_image(portrait)

    assert result['parameters']['acne']['score'] >= 85
    assert len(result['blemishes']) <= 5


@pytest.mark.parametrize('count, highest_score', [(25, 55), (60, 15)])
def test_many_small_faint_blemishes_lower_the_acne_score(analyzer, portrait, regions, face, count, highest_score):
    """Blemishes of realistic size (about 2% of the face height) and mild redness must be found.

    This is the case the first detector missed: it reported 98 to 100 for such a face.
    """
    blemished = add_faint_blemishes(portrait, cheeks_forehead_and_chin(regions), count, sigma=0.006 * face.height)

    result = analyzer.analyze_image(blemished)

    assert result['parameters']['acne']['score'] <= highest_score
    assert result['parameters']['acne']['level'] != 'good'
    assert 'acne' in result['parameters']['acne']['summary']
    assert len(result['blemishes']) >= count // 2


def test_blemishes_are_found_when_the_face_is_small_in_the_photograph(analyzer):
    """The analysis is relative to the size of the face, so framing must not hide blemishes."""
    wide = np.ascontiguousarray(data.astronaut())  # the face is about a fifth of the height
    wide_face = FaceDetector().detect(wide)[0]
    wide_regions = build_face_regions(FaceLandmarkDetector().locate(wide, wide_face), wide.shape)
    blemished = add_faint_blemishes(wide, cheeks_forehead_and_chin(wide_regions), 25,
                                    sigma=0.012 * wide_face.height, redness=16)

    clear_result, result = analyzer.analyze_image(wide), analyzer.analyze_image(blemished)

    assert 'face_too_small' in result['quality_warnings']
    assert clear_result['parameters']['acne']['score'] >= 85
    assert result['parameters']['acne']['score'] <= 40
    # Positions and outlines are fractions of the whole photograph, so they lie on the face.
    # The detector's face box is tight, so a small margin around it is allowed.
    left, right = wide_face.left / wide.shape[1] - 0.05, (wide_face.left + wide_face.width) / wide.shape[1] + 0.05
    top, bottom = wide_face.top / wide.shape[0] - 0.05, (wide_face.top + wide_face.height) / wide.shape[0] + 0.05
    for blemish in result['blemishes']:
        assert left <= blemish['x'] <= right and top <= blemish['y'] <= bottom
        assert set(blemish) == {'x', 'y', 'width', 'height'}
    for region in result['regions']:
        assert all(left <= x <= right and top <= y <= bottom for x, y in region['outline']), region['name']


def test_more_blemishes_never_raise_the_acne_score_on_a_face(analyzer, portrait, regions, face):
    area = cheeks_forehead_and_chin(regions)
    scores = [analyzer.analyze_image(add_faint_blemishes(portrait, area, count, sigma=0.01 * face.height))
              ['parameters']['acne']['score'] for count in (5, 20, 50)]

    assert scores[0] > scores[1] > scores[2]


def test_blemish_positions_match_where_the_blemishes_are(analyzer, portrait, regions, face):
    """Blemishes painted on one cheek must be reported on that cheek."""
    cheek = cv2.erode(regions.masks['left_cheek'].astype(np.uint8), np.ones((25, 25), np.uint8)).astype(bool)
    blemished = add_faint_blemishes(portrait, cheek, 10, sigma=0.012 * face.height, redness=18)
    clear_count = len(analyzer.analyze_image(portrait)['blemishes'])

    blemishes = analyzer.analyze_image(blemished)['blemishes']

    height, width = portrait.shape[:2]
    on_cheek = [blemish for blemish in blemishes
                if regions.masks['left_cheek'][int(blemish['y'] * height), int(blemish['x'] * width)]]
    # Neighbouring blemishes in this small area merge, so fewer than ten are reported.
    assert len(on_cheek) >= 4
    assert len(blemishes) - len(on_cheek) <= clear_count + 1


def test_dark_spots_are_located_and_shine_is_measured(analyzer, portrait, regions):
    """A dark patch on one cheek and a highlight on the other must be reported there, with their coverage."""
    def middle_of(name):
        rows, columns = np.nonzero(cv2.erode(regions.masks[name].astype(np.uint8), np.ones((41, 41), np.uint8)))
        return int(np.median(columns)), int(np.median(rows))

    dark_centre, shine_centre = middle_of('right_cheek'), middle_of('left_cheek')
    marked = portrait.copy()
    cv2.circle(marked, dark_centre, 11, (120, 85, 65), -1)
    cv2.circle(marked, shine_centre, 11, (255, 252, 248), -1)
    marked = cv2.GaussianBlur(marked, (0, 0), 1.5)
    height, width = portrait.shape[:2]

    def near(entries, centre):
        return [entry for entry in entries
                if abs(entry['x'] * width - centre[0]) < 15 and abs(entry['y'] * height - centre[1]) < 15]

    before, after = analyzer.analyze_image(portrait), analyzer.analyze_image(marked)

    assert near(after['dark_spots'], dark_centre) and not near(before['dark_spots'], dark_centre)
    # Shine is measured for the oiliness level but, by product decision, not returned as marks.
    assert 'shine_areas' not in after
    assert after['coverage']['dark_spot_percent'] > before['coverage']['dark_spot_percent']
    assert after['coverage']['shine_percent'] > before['coverage']['shine_percent']
    assert set(after['coverage']) == {'blemish_count', 'blemish_percent', 'dark_spot_percent', 'shine_percent'}
    assert all(0 <= after['coverage'][key] <= 100 for key in ('blemish_percent', 'dark_spot_percent', 'shine_percent'))


def test_coverage_counts_the_blemishes(analyzer, portrait, regions, face):
    blemished = add_faint_blemishes(portrait, cheeks_forehead_and_chin(regions), 25, sigma=0.008 * face.height)

    clear, result = analyzer.analyze_image(portrait)['coverage'], analyzer.analyze_image(blemished)['coverage']

    assert result['blemish_count'] >= clear['blemish_count'] + 12
    assert result['blemish_percent'] > clear['blemish_percent']


def test_a_detection_the_landmark_model_does_not_confirm_is_scored_as_a_close_up(landmark_detector):
    """A false face on a skin close-up must not produce an under-eye score or face warnings."""
    from .test_skin_parameters import FakeFaceDetector

    close_up = make_skin(640, 520, noise=3)
    # The fake detector always reports a face; the real landmark model finds none in plain skin.
    result = SkinParameterAnalyzer(FakeFaceDetector(face_count=2), landmark_detector).analyze_image(close_up)

    assert result['face_detected'] is False
    assert result['skin_detected'] is True
    assert result['parameters']['under_eye']['assessed'] is False
    assert result['regions'] == []
    assert 'multiple_faces' not in result['quality_warnings']
    assert result['parameters']['acne']['assessed'] is True


@pytest.mark.parametrize('tone', ['light', 'medium', 'dark'])
def test_lips_eyebrow_hair_and_creases_are_not_marked(analyzer, tone):
    """Things that are dark or red but are not marks on the skin must not be ringed.

    The scene is a synthetic close-up with lips, an eyebrow, strands of hair and a crease.
    An earlier version put 6 to 11 dark spot marks on it.
    """
    from benchmarks.synthetic_markers import synthetic_close_up

    image, _, _ = synthetic_close_up(np.random.default_rng(1000), tone, with_distractors=True)

    result = analyzer.analyze_image(image)

    assert len(result['dark_spots']) <= 1
    assert result['blemishes'] == []
    assert result['parameters']['acne']['score'] >= 90


def test_dark_spots_beside_lips_eyebrow_and_hair_are_still_found(analyzer):
    """Rejecting lips and hair must not cost the real spots next to them."""
    from benchmarks.synthetic_markers import add_marks, pick_centres, synthetic_close_up

    rng = np.random.default_rng(7)
    image, allowed, _ = synthetic_close_up(rng, 'medium', with_distractors=True)
    centres = pick_centres(rng, allowed, 10, spacing=70)
    marked = add_marks(image, centres, [8.0] * len(centres), [-30.0] * len(centres), [1.0] * len(centres))

    spots = analyzer.analyze_image(marked)['dark_spots']

    height, width = image.shape[:2]
    found = sum(any(abs(spot['x'] * width - x) < 20 and abs(spot['y'] * height - y) < 20 for spot in spots)
                for x, y in centres)
    assert found >= 9
    assert len(spots) <= len(centres) + 1

def test_nostrils_are_not_part_of_the_scored_skin(regions, landmarks):
    # Landmarks 98 and 327 lie at the two nostrils.
    for x, y in landmarks[[98, 327]]:
        assert not regions.skin_area[int(round(y)), int(round(x))]


def test_a_covered_region_is_not_assessed(analyzer, portrait, regions):
    """A region hidden by something that is not skin-coloured must not receive scores."""
    covered = portrait.copy()
    covered[cv2.dilate(regions.masks['forehead'].astype(np.uint8), np.ones((15, 15), np.uint8)).astype(bool)] = \
        (20, 40, 160)

    by_name = {region['name']: region for region in analyzer.analyze_image(covered)['regions']}

    assert by_name['forehead']['assessed'] is False
    assert all(entry['score'] is None for entry in by_name['forehead']['parameters'].values())
    assert by_name['nose']['assessed'] is True


def test_face_edge_shading_is_not_counted_as_pigmentation(analyzer, portrait):
    assert analyzer.analyze_image(portrait)['parameters']['pigmentation']['score'] >= 70


def test_no_regions_without_a_face_or_without_the_landmark_model(analyzer, face_detector, portrait):
    assert analyzer.analyze_image(make_skin(600, 600, noise=2))['regions'] == []
    assert SkinParameterAnalyzer(face_detector).analyze_image(portrait)['regions'] == []
    assert SkinParameterAnalyzer().analyze_image(portrait)['regions'] == []


def test_region_analysis_is_deterministic(analyzer, portrait):
    assert analyzer.analyze_image(portrait) == analyzer.analyze_image(portrait)


def test_endpoint_returns_regions_without_raw_landmarks(client, auth, portrait):
    response = client.post('/v1/skin-parameters', json={'images': [encode(portrait)]}, headers=auth)
    body = response.get_json()

    assert response.status_code == 200
    image_result = body['images'][0]
    assert [region['name'] for region in image_result['regions']] == list(REGION_NAMES)
    # Face geometry is personal data: only coarse outlines leave the service, never the landmarks.
    assert 'landmarks' not in image_result
    assert all(isinstance(image_result[key], list) for key in ('blemishes', 'dark_spots'))
    assert image_result['coverage']['blemish_count'] >= 0
    assert all(len(region['outline']) < 60 for region in image_result['regions'])

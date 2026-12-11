"""Synthetic benchmark for the red blemish and dark spot markers.

WHAT THIS MEASURES
Blemishes and dark spots are painted at known positions onto images, the analyzer is
run, and its markers are compared with those positions:

    detection rate = share of the painted marks that received a marker
    precision      = share of the markers that lie on a painted mark

WHAT THIS DOES NOT MEASURE
The painted marks are soft colour bumps, not real acne or pigmentation, and the scenes
are synthetic skin and one public-domain portrait. The figures show whether the code
does what it was designed to do and whether a change made it better or worse. They are
NOT the accuracy on photographs of real users. That figure requires consented
photographs labelled by dermatologists.

Run from the analysis-service folder:
    python -m benchmarks.synthetic_markers
"""

import cv2
import numpy as np
from skimage import data

from app.analysis.face_detector import FaceDetector
from app.analysis.face_landmarks import FaceLandmarkDetector
from app.analysis.face_regions import build_face_regions
from app.analysis.skin_parameters import SkinParameterAnalyzer

# Skin tones of the synthetic close-ups, as RGB, from light to dark.
SKIN_TONES = {'light': (232, 190, 165), 'medium': (198, 145, 110), 'dark': (120, 80, 58)}
TRIALS_PER_SCENE = 4
MARKS_PER_IMAGE = 14


def add_marks(image, centres, sigmas, lightness_change, redness_change):
    """Paint soft bumps at `centres`; each changes Lab lightness and redness by the given peak amounts."""
    lab = cv2.cvtColor(image, cv2.COLOR_RGB2LAB).astype(np.float32)
    for (x, y), sigma, lightness, redness in zip(centres, sigmas, lightness_change, redness_change):
        bump = np.zeros(image.shape[:2], np.float32)
        bump[y, x] = 1.0
        bump = cv2.GaussianBlur(bump, (0, 0), sigma)
        bump /= bump.max()
        lab[:, :, 0] += lightness * bump
        lab[:, :, 1] += redness * bump
    return cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB)


def pick_centres(rng, allowed, count, spacing):
    """Random positions inside `allowed` that keep `spacing` pixels from each other."""
    rows, columns = np.nonzero(allowed)
    centres = []
    for index in rng.permutation(rows.size):
        candidate = (int(columns[index]), int(rows[index]))
        if all((candidate[0] - x) ** 2 + (candidate[1] - y) ** 2 >= spacing ** 2 for x, y in centres):
            centres.append(candidate)
            if len(centres) == count:
                break
    return centres


def synthetic_close_up(rng, tone, with_distractors):
    """A skin close-up with gentle shading and, optionally, things that are dark or red but are not marks."""
    height, width = 800, 1000
    shading = np.linspace(1.06, 0.90, width, dtype=np.float32)[None, :, None]
    image = np.full((height, width, 3), SKIN_TONES[tone], np.float32) * shading
    image += rng.normal(0, 3.5, image.shape)
    image = np.clip(image, 0, 255).astype(np.uint8)
    allowed = np.zeros((height, width), bool)
    allowed[70:height - 70, 70:width - 70] = True

    if with_distractors:
        base = np.array(SKIN_TONES[tone], np.float32)
        lip_colour = tuple(int(value) for value in np.clip(base * (0.80, 0.52, 0.56), 0, 255))
        cv2.ellipse(image, (300, 620), (150, 48), 0, 0, 360, lip_colour, -1)          # lips
        cv2.ellipse(image, (720, 150), (150, 20), -6, 0, 360, (45, 32, 28), -1)       # eyebrow
        for offset in range(0, 90, 9):                                                # strands of hair
            cv2.line(image, (40 + offset, 0), (150 + offset * 2, 330), (35, 26, 22), 2)
        cv2.ellipse(image, (800, 600), (75, 5), 20, 0, 360,
                    tuple(int(value) for value in base * 0.55), -1)                   # crease
        blocked = np.zeros((height, width), np.uint8)
        cv2.ellipse(blocked, (300, 620), (190, 85), 0, 0, 360, 1, -1)
        cv2.ellipse(blocked, (720, 150), (190, 60), -6, 0, 360, 1, -1)
        cv2.rectangle(blocked, (0, 0), (360, 370), 1, -1)
        cv2.ellipse(blocked, (800, 600), (115, 45), 20, 0, 360, 1, -1)
        allowed &= ~blocked.astype(bool)
    return cv2.GaussianBlur(image, (0, 0), 0.8), allowed, 1.0


def portrait_scene(face_detector, landmark_detector):
    """The public-domain portrait, with the cheeks, forehead and chin as the area for painted marks."""
    crop = np.ascontiguousarray(data.astronaut()[10:240, 125:325])
    image = cv2.resize(crop, (1000, 1150), interpolation=cv2.INTER_CUBIC)
    face = face_detector.detect(image)[0]
    regions = build_face_regions(landmark_detector.locate(image, face), image.shape)
    allowed = regions.masks['left_cheek'] | regions.masks['right_cheek'] | regions.masks['chin']
    allowed = cv2.erode(allowed.astype(np.uint8), np.ones((31, 31), np.uint8)).astype(bool)
    # The analyzer enlarges the face, so sizes are given relative to the face height.
    return image, allowed, face.height / 512.0


def match(markers, centres, sigmas, image_shape):
    """Count painted marks that received a marker, and markers that lie on a painted mark."""
    height, width = image_shape[:2]
    found, correct_markers = 0, set()
    for (x, y), sigma in zip(centres, sigmas):
        reach = max(2.0 * sigma, 10.0)
        hits = [index for index, marker in enumerate(markers)
                if abs(marker['x'] * width - x) <= reach + marker['width'] * width / 2
                and abs(marker['y'] * height - y) <= reach + marker['height'] * height / 2]
        if hits:
            found += 1
            correct_markers.update(hits)
    return found, len(correct_markers)


def run():
    face_detector, landmark_detector = FaceDetector(), FaceLandmarkDetector()
    analyzer = SkinParameterAnalyzer(face_detector, landmark_detector)
    scenes = [(f'close-up, {tone} skin', lambda rng, tone=tone: synthetic_close_up(rng, tone, False))
              for tone in SKIN_TONES]
    scenes += [(f'close-up with lips, eyebrow, hair, {tone} skin',
                lambda rng, tone=tone: synthetic_close_up(rng, tone, True)) for tone in SKIN_TONES]
    scenes.append(('portrait (one real face)', lambda rng: portrait_scene(face_detector, landmark_detector)))

    kinds = {
        # key in the result, peak lightness change, peak redness change, bump size range in pixels
        # "Clear" marks are easy for a person to see; "faint" marks are at the limit of what a person notices.
        'blemishes, clear': {'key': 'blemishes', 'lightness': (-6, -2), 'redness': (13, 22), 'sigma': (3.0, 7.0)},
        'blemishes, faint': {'key': 'blemishes', 'lightness': (-4, -1), 'redness': (6, 13), 'sigma': (3.0, 7.0)},
        'dark spots, clear': {'key': 'dark_spots', 'lightness': (-42, -24), 'redness': (0, 2), 'sigma': (5.0, 10.0)},
        'dark spots, faint': {'key': 'dark_spots', 'lightness': (-24, -12), 'redness': (0, 2), 'sigma': (5.0, 10.0)},
    }
    totals = {kind: {'painted': 0, 'found': 0, 'markers': 0, 'correct': 0, 'on_clear': 0, 'clear_images': 0}
              for kind in kinds}

    print(f'{"scene":48s} {"kind":18s} {"detection":>10s} {"precision":>10s} {"marks on clear image":>21s}')
    for scene_name, build_scene in scenes:
        for kind, settings in kinds.items():
            painted = found = markers_total = correct = on_clear = 0
            for trial in range(TRIALS_PER_SCENE):
                rng = np.random.default_rng(1000 + trial)
                image, allowed, scale = build_scene(rng)
                on_clear += len(analyzer.analyze_image(image)[settings['key']])

                sigmas = rng.uniform(*settings['sigma'], MARKS_PER_IMAGE) * scale
                centres = pick_centres(rng, allowed, MARKS_PER_IMAGE, spacing=6 * settings['sigma'][1] * scale)
                sigmas = sigmas[:len(centres)]
                marked = add_marks(image, centres, sigmas,
                                   rng.uniform(*settings['lightness'], len(centres)),
                                   rng.uniform(*settings['redness'], len(centres)))
                markers = analyzer.analyze_image(marked)[settings['key']]
                hit, right = match(markers, centres, sigmas, image.shape)
                painted, found = painted + len(centres), found + hit
                markers_total, correct = markers_total + len(markers), correct + right

            precision = correct / markers_total if markers_total else float('nan')
            print(f'{scene_name:48s} {kind:18s} {found / painted:10.0%} {precision:10.0%} '
                  f'{on_clear / TRIALS_PER_SCENE:21.1f}')
            total = totals[kind]
            total['painted'] += painted
            total['found'] += found
            total['markers'] += markers_total
            total['correct'] += correct
            total['on_clear'] += on_clear
            total['clear_images'] += TRIALS_PER_SCENE

    print()
    for kind, total in totals.items():
        precision = total['correct'] / total['markers'] if total['markers'] else float('nan')
        print(f'ALL SCENES {kind:18s} detection {total["found"] / total["painted"]:.0%}   precision {precision:.0%}   '
              f'marks per clear image {total["on_clear"] / total["clear_images"]:.1f}')
    print('\nSynthetic marks only. This is not the accuracy on photographs of real users.')
    return totals


if __name__ == '__main__':
    run()

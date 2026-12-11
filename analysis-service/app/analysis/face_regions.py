"""Skin regions of a face (forehead, cheeks, nose, and so on) from the 468 face landmarks.

The regions are geometric: they say WHERE on the face a pixel lies, not whether the pixel
is skin. The analyzer intersects them with its skin mask before it measures anything.

"Right" and "left" are the person's own right and left, as in face_detector.py, so the
right cheek appears on the left side of a photograph that is not mirrored.

The landmark index lists below follow the published MediaPipe Face Mesh topology. The
region boundaries are engineering choices from typical facial proportions. They have not
been reviewed by a clinician.
"""

from dataclasses import dataclass

import cv2
import numpy as np

REGION_NAMES = ('forehead', 'right_under_eye', 'left_under_eye', 'nose',
                'right_cheek', 'left_cheek', 'mouth_area', 'chin')
UNDER_EYE_REGIONS = ('right_under_eye', 'left_under_eye')

# --- Landmark indices (MediaPipe Face Mesh topology) ---
FACE_OVAL = (10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377,
             152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109)
RIGHT_EYE = (33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246)
LEFT_EYE = (263, 249, 390, 373, 374, 380, 381, 382, 362, 398, 384, 385, 386, 387, 388, 466)
# Lower eyelid of each eye, from the outer corner to the inner corner.
RIGHT_LOWER_LID = (33, 7, 163, 144, 145, 153, 154, 155, 133)
LEFT_LOWER_LID = (263, 249, 390, 373, 374, 380, 381, 382, 362)
RIGHT_EYEBROW = (70, 63, 105, 66, 107, 55, 65, 52, 53, 46)
LEFT_EYEBROW = (300, 293, 334, 296, 336, 285, 295, 282, 283, 276)
LIPS = (61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 409, 270, 269, 267, 0, 37, 39, 40, 185)
# Top of the face outline, then back along the upper edge of both eyebrows.
FOREHEAD = (54, 103, 67, 109, 10, 338, 297, 332, 284, 300, 293, 334, 296, 336, 9, 107, 66, 105, 63, 70)
# Bridge between the eyes, both nostril wings, and the base of the nose.
NOSE = (168, 129, 358, 2, 98, 327, 4, 64, 294)
# The underside of the nose with both nostrils, which are dark and reddish and are not skin surface.
NOSTRILS = (64, 98, 97, 2, 326, 327, 294)
NOSE_BRIDGE_TOP = 168
NOSE_BASE = 2
LOWER_LIP_BOTTOM = 17
CHIN_TIP = 152

# --- Region geometry, in units of the distance between the eye centres ---
# Eyes, eyebrows, nostrils and lips are widened by this much before they are removed from the skin.
FEATURE_MARGIN = 0.07
# The lips get a wider margin: their edge is darker and redder than skin and was marked as spots.
LIP_MARGIN = 0.12
# The under-eye region runs from just below the lower eyelid to this far below it.
UNDER_EYE_BAND = (0.08, 0.30)
# Band of the cheek, measured down from the eye line, that the under-eye region is compared with.
UNDER_EYE_REFERENCE_BAND = (0.50, 0.80)
# The cheeks start this far below the eye line.
CHEEK_TOP = 0.10
# The area around the mouth is the outline of the lips stretched by these factors (across, down).
MOUTH_AREA_STRETCH = (1.35, 1.7)
# The chin starts this far below the lower lip and extends this far to each side of the centre.
CHIN_TOP_GAP = 0.10
CHIN_HALF_WIDTH = 0.55
# Landmarks closer together than this (in pixels) cannot place regions reliably.
MIN_EYE_DISTANCE_PIXELS = 20
# Outline simplification tolerance, as a share of the eye distance.
OUTLINE_TOLERANCE = 0.02


@dataclass(frozen=True)
class FaceRegions:
    """Boolean masks, all with the shape of the analysed image."""
    # The face without eyes, eyebrows, nostrils and lips. Pixels outside it are never scored.
    skin_area: np.ndarray
    # Region name -> mask. The regions do not overlap.
    masks: dict
    # Under-eye region name -> mask of the cheek band it is compared with.
    under_eye_references: dict
    eye_distance: float


def _filled(shape, points, convex_hull=False):
    """Boolean mask of the polygon through `points` (or of their convex hull)."""
    polygon = np.round(points).astype(np.int32)
    if convex_hull:
        polygon = cv2.convexHull(polygon)
    mask = np.zeros(shape, np.uint8)
    cv2.fillPoly(mask, [polygon.reshape(-1, 1, 2)], 1)
    return mask.astype(bool)


def build_face_regions(landmarks, image_shape):
    """Return the FaceRegions for one face, or None when the landmarks are unusable."""
    height, width = image_shape[:2]
    shape = (height, width)
    points = np.asarray(landmarks, np.float32)
    if points.shape != (468, 2) or not np.isfinite(points).all():
        return None

    right_eye_centre = points[list(RIGHT_EYE)].mean(axis=0)
    left_eye_centre = points[list(LEFT_EYE)].mean(axis=0)
    eye_distance = float(np.linalg.norm(left_eye_centre - right_eye_centre))
    if eye_distance < MIN_EYE_DISTANCE_PIXELS:
        return None

    # Face coordinates: `across` runs along the eye line and `down` towards the chin, so the
    # regions follow a tilted head. Distances are in units of the eye distance.
    origin = (right_eye_centre + left_eye_centre) / 2
    across_axis = (left_eye_centre - right_eye_centre) / eye_distance
    down_axis = np.array([-across_axis[1], across_axis[0]], np.float32)
    if np.dot(down_axis, points[CHIN_TIP] - origin) < 0:
        down_axis = -down_axis

    grid_y, grid_x = np.mgrid[0:height, 0:width].astype(np.float32)
    across = ((grid_x - origin[0]) * across_axis[0] + (grid_y - origin[1]) * across_axis[1]) / eye_distance
    down = ((grid_x - origin[0]) * down_axis[0] + (grid_y - origin[1]) * down_axis[1]) / eye_distance

    def position(index):
        """(across, down) of one landmark in face coordinates."""
        offset = points[index] - origin
        return float(np.dot(offset, across_axis)) / eye_distance, float(np.dot(offset, down_axis)) / eye_distance

    oval = _filled(shape, points[list(FACE_OVAL)])

    features = np.zeros(shape, bool)
    for indices, use_hull in ((RIGHT_EYE, False), (LEFT_EYE, False), (LIPS, False),
                              (RIGHT_EYEBROW, True), (LEFT_EYEBROW, True), (NOSTRILS, True)):
        features |= _filled(shape, points[list(indices)], convex_hull=use_hull)
    margin = max(1, int(round(FEATURE_MARGIN * eye_distance)))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * margin + 1, 2 * margin + 1))
    features = cv2.dilate(features.astype(np.uint8), kernel).astype(bool)
    lip_margin = max(1, int(round(LIP_MARGIN * eye_distance)))
    lip_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * lip_margin + 1, 2 * lip_margin + 1))
    features |= cv2.dilate(_filled(shape, points[list(LIPS)]).astype(np.uint8), lip_kernel).astype(bool)
    skin_area = oval & ~features

    candidates = {}
    candidates['nose'] = _filled(shape, points[list(NOSE)], convex_hull=True)

    for name, lid in (('right_under_eye', RIGHT_LOWER_LID), ('left_under_eye', LEFT_LOWER_LID)):
        lid_points = points[list(lid)]
        upper_edge = lid_points + UNDER_EYE_BAND[0] * eye_distance * down_axis
        lower_edge = lid_points + UNDER_EYE_BAND[1] * eye_distance * down_axis
        candidates[name] = _filled(shape, np.vstack([upper_edge, lower_edge[::-1]]))

    lips = points[list(LIPS)]
    lips_centre = lips.mean(axis=0)
    lips_offset = lips - lips_centre
    stretched = (lips_centre
                 + np.outer(lips_offset @ across_axis, across_axis) * MOUTH_AREA_STRETCH[0]
                 + np.outer(lips_offset @ down_axis, down_axis) * MOUTH_AREA_STRETCH[1])
    # The area around the mouth must not climb onto the nose.
    candidates['mouth_area'] = _filled(shape, stretched, convex_hull=True) & (down >= position(NOSE_BASE)[1])

    chin_centre_across = position(CHIN_TIP)[0]
    candidates['chin'] = ((down > position(LOWER_LIP_BOTTOM)[1] + CHIN_TOP_GAP)
                          & (np.abs(across - chin_centre_across) < CHIN_HALF_WIDTH))

    midline = position(NOSE_BRIDGE_TOP)[0]
    below_eyes = down > CHEEK_TOP
    candidates['right_cheek'] = below_eyes & (across < midline)
    candidates['left_cheek'] = below_eyes & (across >= midline)
    candidates['forehead'] = _filled(shape, points[list(FOREHEAD)])

    # Earlier regions take precedence where candidates overlap, so every pixel has one region.
    precedence = ('nose', 'right_under_eye', 'left_under_eye', 'mouth_area', 'chin',
                  'forehead', 'right_cheek', 'left_cheek')
    assigned = np.zeros(shape, bool)
    masks = {}
    for name in precedence:
        masks[name] = candidates[name] & skin_area & ~assigned
        assigned |= masks[name]

    reference_band = (down > UNDER_EYE_REFERENCE_BAND[0]) & (down < UNDER_EYE_REFERENCE_BAND[1])
    references = {
        'right_under_eye': masks['right_cheek'] & reference_band,
        'left_under_eye': masks['left_cheek'] & reference_band,
    }
    return FaceRegions(skin_area=skin_area, masks={name: masks[name] for name in REGION_NAMES},
                       under_eye_references=references, eye_distance=eye_distance)


def region_outline(mask, eye_distance):
    """Outline of a region as [[x, y], ...] with x and y from 0 to 1, or [] for an empty region.

    The coordinates are fractions of the image width and height, so a client can draw the
    outline over its own copy of the photograph at any display size.
    """
    contours, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return []
    largest = max(contours, key=cv2.contourArea)
    simplified = cv2.approxPolyDP(largest, OUTLINE_TOLERANCE * eye_distance, True).reshape(-1, 2)
    if len(simplified) < 3:
        return []
    height, width = mask.shape
    return [[round(float(x) / width, 4), round(float(y) / height, 4)] for x, y in simplified]

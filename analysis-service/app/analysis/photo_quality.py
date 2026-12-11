"""Photograph quality checks, run on every uploaded image before analysis.

An unusable photograph (out of focus, far too dark, washed out, or tiny) gives a
meaningless analysis, so it is better to ask the user for a new photograph.

Each issue has a severity:
* `reject`  - the photograph is unusable; the API refuses the request (HTTP 422).
* `warning` - the photograph is usable but the result is less reliable.

IMPORTANT LIMITATIONS
* The thresholds are engineering defaults. They have NOT been tuned on real
  user photographs and must be reviewed once client data is available.
* Focus cannot be told apart from a smooth subject: a sharp photograph of even skin
  and a blurred photograph look alike. The focus check therefore judges only
  photographs with clear contrast, and refuses only when every edge is very soft.
  A blurred photograph of low-contrast skin passes this check.
* The brightness limits are deliberately lenient: a close-up of dark skin is a
  dark image, and it must not be rejected for that reason. Only photographs that
  are dark for every skin tone are flagged.
* A check that passes does not mean the photograph is clinically adequate.
"""

import cv2
import numpy as np

SEVERITY_REJECT = 'reject'
SEVERITY_WARNING = 'warning'

# Sharpness is measured after resizing to this longest side, so that the thresholds
# do not depend on the resolution of the camera.
SHARPNESS_SIDE = 512
# Light smoothing before the measurement removes sensor noise and the block edges of
# JPEG compression, both of which would otherwise make a blurred photograph look sharp.
SHARPNESS_PRE_BLUR_SIGMA = 1.0
# Focus is judged only when the photograph has at least this brightness range (0-255).
SHARPNESS_MIN_CONTRAST = 60.0

# Sharpness is the steepest brightness change per pixel as a share of the brightness
# range: about 0.2 to 0.3 for a sharp photograph, lower as the edges become softer.
SHARPNESS_REJECT_BELOW = 0.10
SHARPNESS_WARN_BELOW = 0.15
# Mean brightness on a 0-255 scale.
BRIGHTNESS_REJECT_BELOW = 25.0
BRIGHTNESS_WARN_BELOW = 35.0
BRIGHTNESS_WARN_ABOVE = 215.0
BRIGHTNESS_REJECT_ABOVE = 235.0
# Share of pixels that are burnt out (brightness of 250 or more), for example by flash glare.
OVEREXPOSED_LEVEL = 250
OVEREXPOSED_WARN_ABOVE = 0.10
OVEREXPOSED_REJECT_ABOVE = 0.40
# Shortest side in pixels, measured after the service has downscaled large images.
SHORTEST_SIDE_REJECT_BELOW = 160
SHORTEST_SIDE_WARN_BELOW = 400

MESSAGES = {
    'image_blurry': 'The photograph is out of focus. Hold the camera steady and retake it.',
    'image_soft': 'The photograph is slightly out of focus. A sharper photograph gives a more reliable result.',
    'image_too_dark': 'The photograph is too dark. Retake it in good, even light.',
    'image_dim': 'The photograph is dim. Brighter, even light gives a more reliable result.',
    'image_too_bright': 'The photograph is washed out. Retake it without flash or direct sunlight.',
    'image_bright': 'The photograph is very bright. Softer light gives a more reliable result.',
    'image_glare': 'Part of the photograph is burnt out by glare. Avoid flash and direct light.',
    'resolution_too_low': 'The photograph is too small. Retake it closer, at a higher resolution.',
    'resolution_low': 'The photograph has a low resolution. A larger photograph gives a more reliable result.',
}


def _issue(code, severity):
    return {'code': code, 'severity': severity, 'message': MESSAGES[code]}


def _sharpness_and_contrast(gray):
    """Return `(sharpness, contrast)`; sharpness is None when the contrast is too low to judge.

    Dividing the steepest edge by the brightness range makes the value independent of how
    strong the subject's contrast is: a step edge blurred with a Gaussian of width s gives
    about 1 / (2.5 * s) whatever its height.
    """
    height, width = gray.shape
    scale = SHARPNESS_SIDE / max(height, width)
    if scale < 1:
        gray = cv2.resize(gray, (max(1, round(width * scale)), max(1, round(height * scale))),
                          interpolation=cv2.INTER_AREA)
    smooth = cv2.GaussianBlur(gray.astype(np.float32), (0, 0), SHARPNESS_PRE_BLUR_SIGMA)

    darkest, brightest = np.percentile(smooth, (1, 99))
    contrast = float(brightest - darkest)
    if contrast < SHARPNESS_MIN_CONTRAST:
        return None, contrast

    # Sobel sums over a 3x3 window with a total weight of 8; dividing gives change per pixel.
    gradient = np.hypot(cv2.Sobel(smooth, cv2.CV_32F, 1, 0), cv2.Sobel(smooth, cv2.CV_32F, 0, 1)) / 8
    # A high percentile, not the maximum, so that one stray pixel cannot decide the result,
    # while a few sharp features (a hair, an edge of the lesion) are enough to pass.
    return float(np.percentile(gradient, 99.9)) / contrast, contrast


def assess_photo_quality(image_rgb):
    """Check one RGB uint8 image and return `{acceptable, issues, metrics}`.

    `acceptable` is False when at least one issue has the severity `reject`.
    At most one issue is reported per property (focus, brightness, glare, size).
    """
    if image_rgb.ndim != 3 or image_rgb.shape[2] != 3 or image_rgb.dtype != np.uint8:
        raise ValueError('image must be an RGB uint8 array of shape (H, W, 3)')

    gray = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2GRAY)
    sharpness, contrast = _sharpness_and_contrast(gray)
    brightness = float(gray.mean())
    overexposed_fraction = float((gray >= OVEREXPOSED_LEVEL).mean())
    shortest_side = int(min(image_rgb.shape[:2]))

    issues = []

    if shortest_side < SHORTEST_SIDE_REJECT_BELOW:
        issues.append(_issue('resolution_too_low', SEVERITY_REJECT))
    elif shortest_side < SHORTEST_SIDE_WARN_BELOW:
        issues.append(_issue('resolution_low', SEVERITY_WARNING))

    if brightness < BRIGHTNESS_REJECT_BELOW:
        issues.append(_issue('image_too_dark', SEVERITY_REJECT))
    elif brightness < BRIGHTNESS_WARN_BELOW:
        issues.append(_issue('image_dim', SEVERITY_WARNING))
    elif brightness > BRIGHTNESS_REJECT_ABOVE or overexposed_fraction > OVEREXPOSED_REJECT_ABOVE:
        issues.append(_issue('image_too_bright', SEVERITY_REJECT))
    elif overexposed_fraction > OVEREXPOSED_WARN_ABOVE:
        issues.append(_issue('image_glare', SEVERITY_WARNING))
    elif brightness > BRIGHTNESS_WARN_ABOVE:
        issues.append(_issue('image_bright', SEVERITY_WARNING))

    if sharpness is not None:
        if sharpness < SHARPNESS_REJECT_BELOW:
            issues.append(_issue('image_blurry', SEVERITY_REJECT))
        elif sharpness < SHARPNESS_WARN_BELOW:
            issues.append(_issue('image_soft', SEVERITY_WARNING))

    return {
        'acceptable': all(issue['severity'] != SEVERITY_REJECT for issue in issues),
        'issues': issues,
        'metrics': {
            'sharpness': None if sharpness is None else round(sharpness, 3),
            'contrast': round(contrast, 1),
            'brightness': round(brightness, 1),
            'overexposed_fraction': round(overexposed_fraction, 3),
            'shortest_side': shortest_side,
        },
    }

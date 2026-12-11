"""Rule-based visual feature extraction for skin lesion photographs.

This module contains classical computer vision only (no neural networks). It
reports visual features (colour, shape, texture, border); it does not diagnose.

The numeric thresholds below are heuristics inherited from the prototype. They
have not been calibrated against clinically labelled images and must be
validated before any clinical reliance is placed on the output.
"""

import logging

import cv2
import numpy as np
from skimage.feature import graycomatrix, graycoprops, local_binary_pattern
from sklearn.cluster import KMeans

logger = logging.getLogger(__name__)

COLOR_KEYS = ('black', 'brown', 'red', 'pink', 'white', 'blue_gray', 'yellow', 'purple', 'skin')

# A segmented region smaller than this share of the image is treated as noise.
MIN_LESION_AREA_FRACTION = 0.002
# Minimum colour difference (CIE76 delta E) between the segmented region and
# the skin around it. Below this, GrabCut has only cut out a patch of skin.
MIN_LESION_CONTRAST = 10.0
# K-means runs on a fixed-size sample so that latency does not grow with image size.
MAX_COLOR_SAMPLES = 20000
N_COLOR_CLUSTERS = 3
RANDOM_SEED = 42

RISK_UNDETERMINED = 'undetermined'

# Terms the user interface highlights wherever they occur in the report text.
HIGHLIGHT_TERMS = tuple(
    [{'text': term, 'severity': 'high'} for term in (
        'concerning', 'alarming', 'urgent', 'irregular', 'asymmetric', 'atypical',
        'ulceration', 'ulcerated', 'variegated', 'heterogeneous',
    )]
    + [{'text': term, 'severity': 'moderate'} for term in (
        'pigmentation', 'vascularity', 'erythema', 'lesion',
    )]
)


class LesionAnalyzer:
    """Stateless analyzer. One instance is safe to share between threads."""

    def analyze_image(self, image):
        """Analyze one RGB uint8 image of shape (H, W, 3).

        Returns a dict with `lesion_detected`, `color`, `shape`, `texture`,
        `border` and `summary`. When no lesion can be separated from the
        background, the feature sections are None and the risk level is
        'undetermined'.
        """
        if image.ndim != 3 or image.shape[2] != 3 or image.dtype != np.uint8:
            raise ValueError('image must be an RGB uint8 array of shape (H, W, 3)')

        mask = self._segment_lesion(image)
        if not self._is_plausible_lesion(image, mask):
            return self._no_lesion_result()

        color = self._analyze_color(image, mask)
        shape = self._analyze_shape(mask)
        texture = self._analyze_texture(image, mask)
        border = self._analyze_border(image, mask)

        return {
            'lesion_detected': True,
            'color': color,
            'shape': shape,
            'texture': texture,
            'border': border,
            'summary': self._generate_summary(color, shape, texture, border),
        }

    # ------------------------------------------------------------------
    # Segmentation
    # ------------------------------------------------------------------

    def _segment_lesion(self, image):
        """Return a 0/1 uint8 mask of the lesion, using GrabCut.

        Assumes the lesion lies in the central 60% of the photograph.
        """
        h, w = image.shape[:2]
        margin_h, margin_w = int(h * 0.2), int(w * 0.2)
        rect = (margin_w, margin_h, w - 2 * margin_w, h - 2 * margin_h)

        try:
            mask = np.zeros((h, w), np.uint8)
            bgd_model = np.zeros((1, 65), np.float64)
            fgd_model = np.zeros((1, 65), np.float64)
            cv2.grabCut(image, mask, rect, bgd_model, fgd_model, 1, cv2.GC_INIT_WITH_RECT)
            binary = np.where((mask == cv2.GC_BGD) | (mask == cv2.GC_PR_BGD), 0, 1).astype(np.uint8)
        except cv2.error:
            logger.warning('GrabCut failed; falling back to Otsu thresholding')
            gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
            # Lesions are normally darker than the surrounding skin, hence the inverted threshold.
            _, binary = cv2.threshold(gray, 0, 1, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

        kernel = np.ones((5, 5), np.uint8)
        binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)
        binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel)
        return binary

    def _is_plausible_lesion(self, image, mask):
        """Reject masks that are empty, tiny, or indistinguishable from the surrounding skin."""
        area = int(mask.sum())
        if area < MIN_LESION_AREA_FRACTION * mask.size:
            return False

        background = mask == 0
        if not background.any():
            return False

        lab = cv2.cvtColor(image, cv2.COLOR_RGB2LAB).astype(np.float32)
        # OpenCV stores 8-bit L in 0..255; rescale so the distance is a true delta E.
        lab[:, :, 0] *= 100.0 / 255.0
        lesion_mean = lab[mask == 1].mean(axis=0)
        background_mean = lab[background].mean(axis=0)
        contrast = float(np.linalg.norm(lesion_mean - background_mean))
        return contrast >= MIN_LESION_CONTRAST

    @staticmethod
    def _largest_contour(mask):
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        return max(contours, key=cv2.contourArea)

    # ------------------------------------------------------------------
    # Colour
    # ------------------------------------------------------------------

    def _analyze_color(self, image, mask):
        pixels = image[mask == 1].astype(np.float32)

        sample = pixels
        if len(pixels) > MAX_COLOR_SAMPLES:
            rng = np.random.default_rng(RANDOM_SEED)
            sample = pixels[rng.choice(len(pixels), MAX_COLOR_SAMPLES, replace=False)]

        # Fewer clusters than distinct colours would make K-means fail on flat images.
        n_clusters = min(N_COLOR_CLUSTERS, len(np.unique(sample, axis=0)))
        kmeans = KMeans(n_clusters=n_clusters, random_state=RANDOM_SEED, n_init=3, max_iter=100)
        labels = kmeans.fit_predict(sample)

        counts = np.bincount(labels, minlength=n_clusters)
        order = np.argsort(counts)[::-1]
        centers = kmeans.cluster_centers_[order]
        percentages = counts[order] / counts.sum()

        color_names = [self._get_color_name(center) for center in centers]

        colors_present = {key: False for key in COLOR_KEYS}
        for name, share in zip(color_names, percentages):
            if share >= 0.05 and name in colors_present:
                colors_present[name] = True

        uniformity = self._color_uniformity(pixels)

        return {
            'dominant_color': color_names[0],
            'dominant_colors': color_names,
            'color_percentages': [float(p) for p in percentages],
            'color_variance': float(np.std(pixels, axis=0).mean()),
            'uniformity': uniformity,
            'colors_present': colors_present,
            'n_distinct_colors': len(set(color_names)),
            'description': self._describe_color(color_names, uniformity),
        }

    @staticmethod
    def _get_color_name(rgb):
        """Map an RGB triple to a coarse colour name using hue, saturation and value.

        Hue separates brown (orange hues) from red (hues near 0 degrees); a plain
        comparison of the R, G and B channels cannot, and labels brown as red.
        """
        r, g, b = (float(np.clip(c, 0, 255)) / 255.0 for c in np.asarray(rgb).flatten()[:3])
        value = max(r, g, b)
        chroma = value - min(r, g, b)
        saturation = chroma / value if value > 0 else 0.0

        if value < 0.22:
            return 'black'
        if saturation < 0.12:
            return 'white' if value > 0.8 else 'blue_gray'

        if value == r:
            hue = (60.0 * ((g - b) / chroma)) % 360.0
        elif value == g:
            hue = 60.0 * ((b - r) / chroma) + 120.0
        else:
            hue = 60.0 * ((r - g) / chroma) + 240.0

        if hue < 12 or hue >= 340:
            return 'pink' if (saturation < 0.4 and value > 0.6) else 'red'
        if hue < 45:
            return 'skin' if (saturation < 0.45 and value > 0.7) else 'brown'
        if hue < 70:
            return 'yellow' if (saturation > 0.35 and value > 0.55) else 'brown'
        if hue < 170:
            return 'tan'
        if hue < 260:
            return 'blue_gray'
        return 'pink' if (saturation < 0.4 and value > 0.6) else 'purple'

    @staticmethod
    def _color_uniformity(pixels):
        """1.0 for a single flat colour, falling towards 0 as variation grows."""
        std = np.std(pixels, axis=0)
        mean = np.mean(pixels, axis=0)
        coefficient = np.divide(std, mean, out=np.zeros_like(std), where=mean != 0)
        return float(1.0 / (1.0 + np.mean(coefficient)))

    @staticmethod
    def _describe_color(color_names, uniformity):
        unique_colors = list(dict.fromkeys(color_names))
        if uniformity > 0.7:
            variation = 'uniform'
        elif uniformity > 0.4:
            variation = 'moderately varied'
        else:
            variation = 'highly varied'

        if len(unique_colors) > 2:
            color_str = f"{', '.join(unique_colors[:-1])}, and {unique_colors[-1]}"
        else:
            color_str = ' and '.join(unique_colors)
        return f'{variation} coloration with {color_str} tones'

    # ------------------------------------------------------------------
    # Shape
    # ------------------------------------------------------------------

    def _analyze_shape(self, mask):
        contour = self._largest_contour(mask)
        area = cv2.contourArea(contour)
        perimeter = cv2.arcLength(contour, True)

        # 1.0 is a perfect circle.
        circularity = min(4 * np.pi * area / (perimeter * perimeter), 1.0) if perimeter > 0 else 0.0

        hull_area = cv2.contourArea(cv2.convexHull(contour))
        solidity = area / hull_area if hull_area > 0 else 0.0

        _, _, w, h = cv2.boundingRect(contour)
        extent = area / (w * h) if (w * h) > 0 else 0.0

        asymmetry_score = self._asymmetry(mask.shape, contour)

        return {
            'circularity': float(circularity),
            'asymmetry_score': float(asymmetry_score),
            'compactness': float(circularity),
            'solidity': float(solidity),
            'extent': float(extent),
            'is_irregular': bool(asymmetry_score > 0.3 or circularity < 0.6 or solidity < 0.85),
            'description': self._describe_shape(circularity, asymmetry_score),
        }

    @staticmethod
    def _asymmetry(mask_shape, contour):
        """Share of the lesion that fails to overlap its own mirror image (0..1).

        The lesion is rotated so that its principal axes are horizontal and
        vertical, then mirrored across each axis through its centroid. The score
        is the non-overlapping area divided by twice the lesion area, averaged
        over both axes: 0 for a circle or an ellipse at any tilt.
        """
        moments = cv2.moments(contour)
        if moments['m00'] == 0:
            return 0.0

        filled = np.zeros(mask_shape, np.uint8)
        cv2.drawContours(filled, [contour], -1, 1, cv2.FILLED)

        cx = moments['m10'] / moments['m00']
        cy = moments['m01'] / moments['m00']
        angle = 0.5 * np.degrees(np.arctan2(2 * moments['mu11'], moments['mu20'] - moments['mu02']))

        _, _, w, h = cv2.boundingRect(contour)
        size = int(np.ceil(2 * np.hypot(w, h))) + 4
        centre = (size - 1) / 2.0  # cv2.flip mirrors about this coordinate

        transform = cv2.getRotationMatrix2D((cx, cy), angle, 1.0)
        transform[0, 2] += centre - cx
        transform[1, 2] += centre - cy
        aligned = cv2.warpAffine(filled, transform, (size, size), flags=cv2.INTER_NEAREST)

        area = float(aligned.sum())
        if area == 0:
            return 0.0

        scores = [
            np.logical_xor(aligned, cv2.flip(aligned, flip_code)).sum() / (2.0 * area)
            for flip_code in (0, 1)
        ]
        return float(np.mean(scores))

    @staticmethod
    def _describe_shape(circularity, asymmetry):
        if circularity > 0.8:
            shape = 'round and symmetric'
        elif circularity > 0.6:
            shape = 'oval'
        else:
            shape = 'irregular'

        if asymmetry > 0.4:
            symmetry = 'highly asymmetric'
        elif asymmetry > 0.2:
            symmetry = 'moderately asymmetric'
        else:
            symmetry = 'relatively symmetric'
        return f'{shape} shape, {symmetry}'

    # ------------------------------------------------------------------
    # Texture
    # ------------------------------------------------------------------

    def _analyze_texture(self, image, mask):
        gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
        lesion_gray = gray * mask

        glcm = self._glcm_features(lesion_gray)
        lbp_variance = self._lbp_variance(lesion_gray, mask)

        edges = cv2.Canny(gray, 50, 150)
        edge_density = float(np.count_nonzero(edges)) / edges.size

        has_bleeding = self._detect_red_bleeding_pattern(image, mask)
        has_scaling = bool(glcm['contrast'] > 100 or edge_density > 0.15 or lbp_variance > 50)

        smoothness = 1.0 / (1.0 + glcm['contrast'] / 100.0)

        return {
            'smoothness': float(smoothness),
            'roughness': float(1.0 - smoothness),
            'edge_density': edge_density,
            'glcm_contrast': float(glcm['contrast']),
            'glcm_homogeneity': float(glcm['homogeneity']),
            'lbp_variance': float(lbp_variance),
            'has_bleeding': has_bleeding,
            'has_scaling': has_scaling,
            'description': self._describe_texture(smoothness, has_bleeding, has_scaling),
        }

    @staticmethod
    def _glcm_features(gray_image):
        """Gray-level co-occurrence features on a 4-level quantisation of the lesion."""
        normalised = cv2.normalize(gray_image, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
        reduced = (normalised // 64).astype(np.uint8)
        glcm = graycomatrix(reduced, [1], [0, np.pi / 2], levels=4, symmetric=True, normed=True)
        return {
            'contrast': float(graycoprops(glcm, 'contrast').mean()),
            'homogeneity': float(graycoprops(glcm, 'homogeneity').mean()),
        }

    @staticmethod
    def _lbp_variance(gray_image, mask):
        """Variance of local binary patterns inside the lesion."""
        radius = 3
        lbp = local_binary_pattern(gray_image, 8 * radius, radius, method='uniform')
        values = lbp[mask == 1]
        return float(np.var(values)) if values.size else 0.0

    @staticmethod
    def _detect_red_bleeding_pattern(image, mask):
        """True when more than 10% of the lesion is blood-like red.

        This is a colour heuristic. It cannot distinguish bleeding from other
        strongly red lesions and must be read as "possible bleeding".
        """
        pixels = image[mask == 1].astype(np.int16)
        red, green, blue = pixels[:, 0], pixels[:, 1], pixels[:, 2]

        bright_blood = (red > 200) & (red > green + 70) & (red > blue + 70) & (green < 150) & (blue < 150)
        dark_blood = (red > 130) & (red > green + 45) & (red > blue + 45) & (green < 110) & (blue < 110)
        medium_red = (
            (red > 170) & (red < 200) & (red > green + 55) & (red > blue + 55) & (green < 130) & (blue < 130)
        )

        blood_share = np.count_nonzero(bright_blood | dark_blood | medium_red) / len(pixels)
        return bool(blood_share > 0.10)

    @staticmethod
    def _describe_texture(smoothness, bleeding, scaling):
        if smoothness > 0.7:
            texture = 'smooth surface'
        elif smoothness > 0.4:
            texture = 'moderately textured surface'
        else:
            texture = 'rough, uneven surface'

        conditions = []
        if bleeding:
            conditions.append('possible bleeding or redness')
        if scaling:
            conditions.append('scaling or crusting')
        return f"{texture} with {', '.join(conditions)}" if conditions else texture

    # ------------------------------------------------------------------
    # Border
    # ------------------------------------------------------------------

    def _analyze_border(self, image, mask):
        contour = self._largest_contour(mask)

        perimeter = cv2.arcLength(contour, True)
        hull_perimeter = cv2.arcLength(cv2.convexHull(contour), True)
        irregularity = abs((hull_perimeter - perimeter) / hull_perimeter) if hull_perimeter > 0 else 0.0

        fractal_dimension = self._fractal_dimension(contour)
        gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
        sharpness = self._border_sharpness(gray, mask)

        is_irregular = bool(irregularity > 0.2 or fractal_dimension > 1.3)
        is_notched = bool(irregularity > 0.3 or fractal_dimension > 1.4)

        if is_notched:
            description = 'highly irregular, notched borders'
        elif is_irregular:
            description = 'irregular, poorly defined borders'
        else:
            description = 'well-defined, regular borders'

        return {
            'irregularity': float(irregularity),
            'sharpness': float(sharpness),
            'fractal_dimension': float(fractal_dimension),
            'is_irregular': is_irregular,
            'is_notched': is_notched,
            'description': description,
        }

    @staticmethod
    def _fractal_dimension(contour):
        """Box-counting dimension of the lesion outline, clamped to 1.0..2.0."""
        x, y, w, h = cv2.boundingRect(contour)
        if w == 0 or h == 0:
            return 1.0

        outline = np.zeros((h, w), dtype=np.uint8)
        cv2.drawContours(outline, [contour - [x, y]], -1, 255, 1)

        scales, counts = [], []
        for scale in (2, 4, 8):
            if scale >= min(h, w):
                continue
            # Pad to a multiple of the box size, then count boxes that contain outline pixels.
            padded = np.pad(outline, ((0, -h % scale), (0, -w % scale)))
            boxes = padded.reshape(padded.shape[0] // scale, scale, padded.shape[1] // scale, scale)
            scales.append(scale)
            counts.append(int(np.count_nonzero(boxes.max(axis=(1, 3)))))

        if len(counts) < 2 or min(counts) == 0:
            return 1.0

        slope = np.polyfit(np.log(scales), np.log(counts), 1)[0]
        return float(np.clip(-slope, 1.0, 2.0))

    @staticmethod
    def _border_sharpness(gray, mask):
        """Mean gradient magnitude in a band around the lesion edge, scaled to 0..1."""
        kernel = np.ones((5, 5), np.uint8)
        band = cv2.dilate(mask, kernel, iterations=2) - cv2.erode(mask, kernel, iterations=2)

        sobel_x = cv2.Sobel(gray, cv2.CV_64F, 1, 0, ksize=3)
        sobel_y = cv2.Sobel(gray, cv2.CV_64F, 0, 1, ksize=3)
        gradient = np.sqrt(sobel_x ** 2 + sobel_y ** 2)[band > 0]

        if gradient.size == 0:
            return 0.5
        return float(min(np.mean(gradient) / 50.0, 1.0))

    # ------------------------------------------------------------------
    # Summary
    # ------------------------------------------------------------------

    @staticmethod
    def _generate_summary(color, shape, texture, border):
        """Derive the concerning-feature list, highlight keywords and risk level.

        The risk level is computed last, from the final feature values, so a
        report can never state a finding that the risk level ignores.
        """
        concerns = []
        keywords = []

        if color['color_variance'] > 30:
            concerns.append('multiple colors present')
            keywords.append({'text': 'multiple colors', 'severity': 'high'})

        if shape['is_irregular']:
            concerns.append('irregular shape')
            keywords.append({'text': 'irregular shape', 'severity': 'high'})

        if shape['asymmetry_score'] > 0.3:
            concerns.append('asymmetric')
            keywords.append({'text': 'asymmetric', 'severity': 'high'})

        if border['is_irregular']:
            concerns.append('irregular borders')
            keywords.append({'text': 'irregular borders', 'severity': 'high'})

        if texture['has_bleeding']:
            concerns.append('bleeding present')
            keywords.extend([
                {'text': 'bleeding', 'severity': 'high'},
                {'text': 'blood', 'severity': 'high'},
                {'text': 'hemorrhagic', 'severity': 'high'},
            ])
        elif color['colors_present'].get('red'):
            keywords.append({'text': 'erythema', 'severity': 'moderate'})

        if texture['has_scaling']:
            keywords.extend([
                {'text': 'scaling', 'severity': 'moderate'},
                {'text': 'crusting', 'severity': 'moderate'},
            ])

        for color_name, present in color['colors_present'].items():
            if present:
                severity = 'high' if color_name in ('black', 'red', 'blue_gray') else 'moderate'
                keywords.append({'text': color_name.replace('_', '-'), 'severity': severity})

        keywords.extend(HIGHLIGHT_TERMS)

        if texture['has_bleeding'] or len(concerns) >= 3:
            risk_level = 'high'
        elif concerns:
            risk_level = 'moderate'
        else:
            risk_level = 'low'

        return {
            'risk_level': risk_level,
            'concerning_features': concerns,
            'feature_count': len(concerns),
            'keywords': keywords,
        }

    @staticmethod
    def _no_lesion_result():
        return {
            'lesion_detected': False,
            'color': None,
            'shape': None,
            'texture': None,
            'border': None,
            'summary': {
                'risk_level': RISK_UNDETERMINED,
                'concerning_features': [],
                'feature_count': 0,
                'keywords': [],
            },
        }

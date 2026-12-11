"""Maps analyzer output to questionnaire pre-fill suggestions.

The option identifiers ('scaly', 'round', 'bleeding', ...) are the ones the
questionnaire front end uses. The scores are heuristic weights, not probabilities.
"""

LOOKS_PER_IMAGE = 3


def _score_looks(analysis):
    """Score each candidate "looks" option for one image; higher means more relevant."""
    scores = {}
    texture, shape, border = analysis['texture'], analysis['shape'], analysis['border']

    if texture['has_scaling']:
        scores['scaly'] = 10.0
    if texture['has_bleeding']:
        scores['ulcer'] = 9.0

    if shape['is_irregular']:
        asymmetry = shape['asymmetry_score']
        scores['irregular'] = 5.0 + asymmetry * 3.0
        if asymmetry > 0.6:
            scores['patch'] = 4.0 + asymmetry * 2.0
    else:
        scores['round'] = 7.0

    if border['is_irregular']:
        scores['rough'] = 6.0
    else:
        scores['smooth'] = 6.0
    if border['is_notched']:
        scores['warty'] = 7.0

    uniformity = analysis['color']['uniformity']
    if uniformity > 0.7:
        scores['smooth'] = scores.get('smooth', 0.0) + 4.0
        scores['flat'] = 5.0
    elif uniformity < 0.4:
        scores['rough'] = scores.get('rough', 0.0) + 4.0
        scores['spots'] = 6.0

    if texture['has_scaling'] or border['is_irregular']:
        scores['raised'] = 5.0
    else:
        scores['flat'] = scores.get('flat', 0.0) + 4.0

    return scores


def build_suggestions(analyses):
    """Union of the suggestions from every image in which a lesion was found.

    `feels` is always empty: how a lesion feels cannot be read from a photograph,
    so the patient must answer that question.
    """
    colors, looks, red_flags = set(), set(), set()
    images_without_lesion = 0

    for analysis in analyses:
        if not analysis['lesion_detected']:
            images_without_lesion += 1
            continue

        colors.update(color for color, present in analysis['color']['colors_present'].items() if present)

        scores = _score_looks(analysis)
        # Sort by score, then by name, so that ties always resolve the same way.
        ranked = sorted(scores, key=lambda look: (-scores[look], look))
        looks.update(ranked[:LOOKS_PER_IMAGE])

        if analysis['texture']['has_bleeding']:
            red_flags.add('bleeding')

    return {
        'colors': sorted(colors),
        'looks': sorted(looks),
        'feels': [],
        'redFlags': sorted(red_flags),
        'image_count': len(analyses),
        'images_without_lesion': images_without_lesion,
    }

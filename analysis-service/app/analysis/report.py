"""Turns per-image analyzer output into the report returned by POST /v1/analyze.

All text is deterministic: the same image always produces the same wording.
"""

from collections import Counter

from .lesion_analyzer import RISK_UNDETERMINED

NO_LESION_SYMPTOMS = 'No distinct lesion could be identified in this image'
NO_LESION_SUMMARY = (
    'No distinct lesion could be identified in this image. Retake the photograph with the '
    'lesion centred, in focus, and well lit.'
)
LOW_RISK_OPENING = 'The automated analysis did not detect concerning visual features.'


def _join_colors(colors):
    if len(colors) > 2:
        return f"{', '.join(colors[:-1])}, and {colors[-1]}"
    return ' and '.join(colors)


def _present_colors(analysis):
    return [color for color, present in analysis['color']['colors_present'].items() if present]


def build_image_metadata(analysis):
    """Per-image entry of `uploadedImageMetadata`."""
    if not analysis['lesion_detected']:
        return {'lesion_detected': False, 'symptoms': NO_LESION_SYMPTOMS, 'summary': NO_LESION_SUMMARY}
    return {
        'lesion_detected': True,
        'symptoms': _image_symptoms(analysis),
        'summary': _image_summary(analysis),
    }


def _image_summary(analysis):
    risk_level = analysis['summary']['risk_level']
    sentences = []

    if risk_level == 'high':
        sentences.append('The lesion exhibits multiple concerning characteristics.')
    elif risk_level == 'moderate':
        sentences.append('The lesion shows several notable features.')
    else:
        sentences.append(LOW_RISK_OPENING)

    colors = _present_colors(analysis)
    if len(colors) > 2:
        sentences.append(
            f'The pigmentation pattern shows multiple distinct colors including {_join_colors(colors)}, '
            'which may indicate irregular melanin distribution.'
        )
    elif len(colors) > 1:
        sentences.append(f'Coloration consists of {_join_colors(colors)} tones.')
    elif len(colors) == 1:
        sentences.append(f'Predominantly {colors[0]} coloration is observed.')

    uniformity = analysis['color']['uniformity']
    if uniformity < 0.4:
        sentences.append(
            'The pigmentation distribution is highly uneven with significant color variation throughout the lesion.'
        )
    elif uniformity < 0.6:
        sentences.append('Moderate color variation is present across the lesion surface.')

    if analysis['shape']['is_irregular']:
        asymmetry = analysis['shape']['asymmetry_score']
        if asymmetry > 0.7:
            sentences.append(
                f'Geometric analysis reveals pronounced asymmetry with a score of {asymmetry:.1%}, '
                'indicating the lesion does not mirror itself when divided.'
            )
        elif asymmetry > 0.5:
            sentences.append(f'Moderate asymmetry detected with a score of {asymmetry:.1%}.')
        else:
            sentences.append(f'The shape is irregular, with an asymmetry score of {asymmetry:.1%}.')
    else:
        sentences.append('The lesion exhibits a relatively symmetric shape.')

    if analysis['border']['is_notched']:
        sentences.append(
            'Border examination reveals highly irregular, notched edges with significant indentations, '
            'which is a concerning feature.'
        )
    elif analysis['border']['is_irregular']:
        sentences.append('The borders appear irregular and poorly defined, lacking smooth, even edges.')
    else:
        sentences.append('The borders are well-defined and regular.')

    findings = []
    if analysis['texture']['has_bleeding']:
        findings.append('possible bleeding or hemorrhagic changes')
    if analysis['texture']['has_scaling']:
        findings.append('scaling or crusting')
    if findings:
        sentences.append(f"Surface examination reveals {' and '.join(findings)}.")
    else:
        sentences.append('The surface texture appears smooth without obvious scaling or bleeding.')

    return ' '.join(sentences)


def _image_symptoms(analysis):
    symptoms = []

    colors = _present_colors(analysis)
    if len(colors) > 2:
        symptoms.append(f'Multicolored appearance with {_join_colors(colors)} pigmentation')
    elif len(colors) > 1:
        symptoms.append(f'{_join_colors(colors).capitalize()} coloration present')
    elif len(colors) == 1:
        symptoms.append(f'{colors[0].capitalize()} pigmentation')

    uniformity = analysis['color']['uniformity']
    if uniformity < 0.4:
        symptoms.append(f'Highly uneven pigmentation (uniformity: {uniformity:.1%})')
    elif uniformity < 0.6:
        symptoms.append(f'Moderately uneven pigmentation (uniformity: {uniformity:.1%})')
    elif uniformity < 0.8:
        symptoms.append(f'Slightly uneven pigmentation (uniformity: {uniformity:.1%})')

    if analysis['shape']['is_irregular']:
        asymmetry = analysis['shape']['asymmetry_score']
        if asymmetry > 0.7:
            symptoms.append(f'Highly asymmetric shape with pronounced irregularity (asymmetry score: {asymmetry:.1%})')
        elif asymmetry > 0.5:
            symptoms.append(f'Moderately asymmetric shape (asymmetry score: {asymmetry:.1%})')
        else:
            symptoms.append(f'Irregular shape (asymmetry score: {asymmetry:.1%})')
    else:
        symptoms.append('Symmetric shape observed')

    if analysis['border']['is_notched']:
        symptoms.append('Highly irregular borders with notching and indentations')
    elif analysis['border']['is_irregular']:
        symptoms.append('Irregular, poorly defined borders')
    else:
        symptoms.append('Well-defined, regular borders')

    if analysis['texture']['has_bleeding']:
        symptoms.append('Possible surface bleeding or hemorrhagic changes detected')
    if analysis['texture']['has_scaling']:
        symptoms.append('Scaling, crusting, or flaking of the surface')
    if not analysis['texture']['has_bleeding'] and not analysis['texture']['has_scaling']:
        symptoms.append('Smooth surface texture without scaling or bleeding')

    symptoms.append(f"Dominant color: {analysis['color']['dominant_color']}")
    return '; '.join(symptoms)


def combine_analyses(analyses):
    """Merge the per-image analyses into the single `metadata` report.

    Images in which no lesion was found contribute nothing to the findings and
    are counted in `summary.images_without_lesion`.
    """
    total = len(analyses)
    detected = [a for a in analyses if a['lesion_detected']]
    if not detected:
        return _empty_report(total)

    count = len(detected)

    color_counts = Counter()
    for analysis in detected:
        color_counts.update(_present_colors(analysis))
    colors = list(color_counts)

    avg_uniformity = sum(a['color']['uniformity'] for a in detected) / count
    # Most frequent dominant colour; ties resolve to the earliest image.
    dominant_color = Counter(a['color']['dominant_color'] for a in detected).most_common(1)[0][0]

    irregular_count = sum(1 for a in detected if a['shape']['is_irregular'])
    avg_asymmetry = sum(a['shape']['asymmetry_score'] for a in detected) / count

    bleeding_count = sum(1 for a in detected if a['texture']['has_bleeding'])
    scaling_count = sum(1 for a in detected if a['texture']['has_scaling'])

    border_irregular_count = sum(1 for a in detected if a['border']['is_irregular'])
    border_notched_count = sum(1 for a in detected if a['border']['is_notched'])

    concerning_features = list(dict.fromkeys(
        feature for a in detected for feature in a['summary']['concerning_features']
    ))

    keywords = list({kw['text']: kw for a in detected for kw in a['summary']['keywords']}.values())

    risk_levels = {a['summary']['risk_level'] for a in detected}
    if 'high' in risk_levels:
        overall_risk = 'high'
    elif 'moderate' in risk_levels:
        overall_risk = 'moderate'
    else:
        overall_risk = 'low'

    if len(colors) > 2:
        color_description = f'Multiple colors detected including {_join_colors(colors)}'
    elif colors:
        color_description = f'Predominantly {_join_colors(colors)} coloration observed'
    else:
        color_description = f'{dominant_color} coloration observed'

    texture_findings = [name for name, n in (('possible bleeding', bleeding_count), ('scaling', scaling_count)) if n]
    if texture_findings:
        texture_description = f"Surface analysis reveals {' and '.join(texture_findings)}"
    else:
        texture_description = 'Smooth surface texture observed'

    if border_notched_count:
        border_description = 'Highly irregular, notched borders detected'
    elif border_irregular_count:
        border_description = 'Irregular borders detected'
    else:
        border_description = 'Well-defined, regular borders observed'

    return {
        'color': {
            'description': color_description,
            'dominant_color': dominant_color,
            'uniformity': float(avg_uniformity),
            'colors_present': {color: True for color in colors},
        },
        'shape': {
            'description': 'Irregular shape detected' if irregular_count else 'Regular shape observed',
            'is_irregular': irregular_count > 0,
            'asymmetry_score': float(avg_asymmetry),
            'irregular_count': irregular_count,
            'total_images': total,
        },
        'texture': {
            'description': texture_description,
            'has_bleeding': bleeding_count > 0,
            'has_scaling': scaling_count > 0,
            'bleeding_count': bleeding_count,
            'scaling_count': scaling_count,
            'total_images': total,
        },
        'border': {
            'description': border_description,
            'is_irregular': border_irregular_count > 0,
            'is_notched': border_notched_count > 0,
            'irregular_count': border_irregular_count,
            'notched_count': border_notched_count,
            'total_images': total,
        },
        'summary': {
            'risk_level': overall_risk,
            'concerning_features': concerning_features,
            'feature_count': len(concerning_features),
            'narrative': _combined_narrative(
                overall_risk, colors, avg_uniformity, irregular_count, avg_asymmetry,
                bleeding_count, scaling_count, border_irregular_count,
            ),
            'keywords': keywords,
            'images_analyzed': total,
            'images_without_lesion': total - count,
        },
    }


def _combined_narrative(overall_risk, colors, avg_uniformity, irregular_count, avg_asymmetry,
                        bleeding_count, scaling_count, border_irregular_count):
    if overall_risk == 'high':
        parts = ['Comprehensive analysis reveals multiple concerning features.']
    elif overall_risk == 'moderate':
        parts = ['Analysis presents features that warrant careful monitoring.']
    else:
        parts = [LOW_RISK_OPENING]

    if len(colors) > 2:
        parts.append(
            f'The pigmentation pattern reveals multiple distinct colors including {_join_colors(colors)}, '
            'suggesting possible irregular melanin distribution.'
        )
    elif colors:
        parts.append(f'Predominant coloration consists of {_join_colors(colors)} tones.')

    if avg_uniformity < 0.5:
        parts.append('The distribution of pigmentation is notably uneven with significant color variation.')
    if irregular_count:
        parts.append(f'Geometric analysis reveals an irregular shape with an asymmetry score of {avg_asymmetry:.1%}.')
    if bleeding_count:
        parts.append('Surface examination reveals areas of possible bleeding or hemorrhagic changes.')
    if scaling_count:
        parts.append('The surface demonstrates scaling or crusting.')
    if border_irregular_count:
        parts.append('Border irregularity is detected.')

    return ' '.join(parts)


def _empty_report(total):
    not_assessed = 'Not assessed: no distinct lesion identified'
    return {
        'color': {'description': not_assessed, 'dominant_color': None, 'uniformity': None, 'colors_present': {}},
        'shape': {
            'description': not_assessed, 'is_irregular': False, 'asymmetry_score': None,
            'irregular_count': 0, 'total_images': total,
        },
        'texture': {
            'description': not_assessed, 'has_bleeding': False, 'has_scaling': False,
            'bleeding_count': 0, 'scaling_count': 0, 'total_images': total,
        },
        'border': {
            'description': not_assessed, 'is_irregular': False, 'is_notched': False,
            'irregular_count': 0, 'notched_count': 0, 'total_images': total,
        },
        'summary': {
            'risk_level': RISK_UNDETERMINED,
            'concerning_features': [],
            'feature_count': 0,
            'narrative': NO_LESION_SUMMARY,
            'keywords': [],
            'images_analyzed': total,
            'images_without_lesion': total,
        },
    }

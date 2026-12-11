"""Unit tests for the analyzer, including regression tests for the prototype's defects."""

import numpy as np
import pytest

from app.analysis import RISK_UNDETERMINED, LesionAnalyzer
from app.analysis import report
from app.analysis.questionnaire import build_suggestions

from .conftest import make_circle, make_ellipse, make_l_shape, make_skin

analyzer = LesionAnalyzer()


@pytest.mark.parametrize('image', [
    make_skin(),
    make_skin(noise=0),
    np.zeros((300, 300, 3), np.uint8),
], ids=['plain_skin', 'flat_colour', 'black'])
def test_image_without_lesion_is_reported_not_crashed(image):
    """Regression: the prototype raised AttributeError on any image with no lesion."""
    result = analyzer.analyze_image(image)

    assert result['lesion_detected'] is False
    assert result['summary']['risk_level'] == RISK_UNDETERMINED
    assert result['summary']['concerning_features'] == []


def test_uniform_brown_circle_is_low_risk_and_brown():
    """Regression: the prototype labelled brown lesions as red."""
    result = analyzer.analyze_image(make_circle())

    assert result['lesion_detected'] is True
    assert result['color']['dominant_color'] == 'brown'
    assert result['color']['colors_present']['red'] is False
    assert result['shape']['is_irregular'] is False
    assert result['texture']['has_bleeding'] is False
    assert result['summary']['risk_level'] == 'low'


@pytest.mark.parametrize('rgb, expected', [
    ((120, 72, 40), 'brown'),
    ((141, 85, 36), 'brown'),
    ((150, 40, 40), 'red'),
    ((224, 172, 138), 'skin'),
    ((240, 190, 200), 'pink'),
    ((30, 25, 22), 'black'),
    ((250, 250, 250), 'white'),
    ((90, 100, 130), 'blue_gray'),
    ((120, 60, 140), 'purple'),
    ((220, 200, 60), 'yellow'),
])
def test_color_names(rgb, expected):
    assert LesionAnalyzer._get_color_name(rgb) == expected


@pytest.mark.parametrize('angle', [0, 30, 70])
def test_symmetric_ellipse_has_near_zero_asymmetry_at_any_tilt(angle):
    result = analyzer.analyze_image(make_ellipse(angle))

    assert result['shape']['asymmetry_score'] < 0.05


def test_asymmetric_shape_scores_higher_than_symmetric_shape():
    """Regression: the prototype's asymmetry score was always approximately zero."""
    symmetric = analyzer.analyze_image(make_circle())['shape']['asymmetry_score']
    asymmetric = analyzer.analyze_image(make_l_shape())['shape']['asymmetry_score']

    assert symmetric < 0.05
    assert asymmetric > 0.2
    assert 0.0 <= asymmetric <= 1.0


def test_red_lesion_flag_and_risk_level_agree():
    """Regression: a report could state bleeding together with a low risk level."""
    result = analyzer.analyze_image(make_circle(color=(190, 30, 35)))

    assert result['texture']['has_bleeding'] is True
    assert result['summary']['risk_level'] == 'high'
    assert 'bleeding present' in result['summary']['concerning_features']


def test_analysis_is_deterministic():
    image = make_l_shape()

    assert analyzer.analyze_image(image) == analyzer.analyze_image(image)


def test_analyzer_rejects_non_rgb_input():
    with pytest.raises(ValueError):
        analyzer.analyze_image(np.zeros((100, 100, 4), np.uint8))


def test_combined_report_ignores_images_without_lesion():
    analyses = [analyzer.analyze_image(make_skin()), analyzer.analyze_image(make_l_shape())]

    combined = report.combine_analyses(analyses)

    assert combined['summary']['images_analyzed'] == 2
    assert combined['summary']['images_without_lesion'] == 1
    assert combined['summary']['risk_level'] == 'moderate'
    assert combined['shape']['is_irregular'] is True


def test_combined_report_takes_highest_risk():
    analyses = [
        analyzer.analyze_image(make_circle()),
        analyzer.analyze_image(make_circle(color=(190, 30, 35))),
    ]

    assert report.combine_analyses(analyses)['summary']['risk_level'] == 'high'


def test_combined_report_when_no_image_has_a_lesion():
    combined = report.combine_analyses([analyzer.analyze_image(make_skin())])

    assert combined['summary']['risk_level'] == RISK_UNDETERMINED
    assert combined['summary']['images_without_lesion'] == 1
    assert combined['texture']['has_bleeding'] is False


def test_questionnaire_suggestions():
    analyses = [
        analyzer.analyze_image(make_circle()),
        analyzer.analyze_image(make_circle(color=(190, 30, 35))),
        analyzer.analyze_image(make_skin()),
    ]

    suggestions = build_suggestions(analyses)

    assert suggestions['colors'] == ['brown', 'red']
    assert 'round' in suggestions['looks']
    assert suggestions['feels'] == []
    assert suggestions['redFlags'] == ['bleeding']
    assert suggestions['image_count'] == 3
    assert suggestions['images_without_lesion'] == 1


def test_questionnaire_limits_looks_to_three_per_image():
    suggestions = build_suggestions([analyzer.analyze_image(make_l_shape())])

    assert 1 <= len(suggestions['looks']) <= 3
    assert 'irregular' in suggestions['looks']

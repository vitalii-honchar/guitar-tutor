import numpy as np

from guitar_tutor.features.chord.templates import (
    CHORD_NAMES,
    PITCH_CLASSES,
    TEMPLATES,
    templates_matrix,
)


def test_all_nine_chords_defined():
    expected = {"C", "G", "D", "A", "E", "Am", "Em", "Dm", "F"}
    assert set(CHORD_NAMES) == expected


def test_every_template_is_12_dim_triad():
    for name, vec in TEMPLATES.items():
        assert vec.shape == (12,), name
        assert vec.sum() == 3, f"{name} should be a triad (3 pitch classes)"


def test_templates_matrix_is_l2_normalized():
    names, mat = templates_matrix()
    assert mat.shape == (len(names), 12)
    norms = np.linalg.norm(mat, axis=1)
    assert np.allclose(norms, 1.0, atol=1e-5)


def test_pitch_classes_are_canonical():
    assert PITCH_CLASSES[0] == "C"
    assert PITCH_CLASSES[11] == "B"
    assert len(PITCH_CLASSES) == 12

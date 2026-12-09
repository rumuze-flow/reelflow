import os, sys
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from reelflow import media


def test_whole_clip_is_the_default():
    assert media.window(0.0, None, None, 5.0) == (0.0, 5.0)


def test_from_moves_the_in_point_and_shortens_the_slice():
    assert media.window(2.0, None, None, 5.0) == (2.0, 3.0)


def test_to_is_an_absolute_end():
    assert media.window(2.0, None, 4.0, 5.0) == (2.0, 2.0)


def test_seconds_is_a_length_from_the_in_point():
    assert media.window(1.0, 2.0, None, 5.0) == (1.0, 2.0)


def test_bad_windows_are_named():
    with pytest.raises(SystemExit) as err:
        media.window(1.0, 2.0, 4.0, 5.0)
    assert "not both" in str(err.value)
    with pytest.raises(SystemExit) as err:
        media.window(3.0, None, 2.0, 5.0)
    assert "must be after" in str(err.value)
    with pytest.raises(SystemExit) as err:
        media.window(6.0, None, None, 5.0)
    assert "past the end" in str(err.value)
    with pytest.raises(SystemExit) as err:
        media.window(0.0, None, 9.0, 5.0)
    assert "past the end" in str(err.value)
    with pytest.raises(SystemExit) as err:
        media.window(0.0, 0.0, None, 5.0)
    assert "more than zero" in str(err.value)

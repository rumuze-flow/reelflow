import os, sys
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from reelflow.cli import parse_band


def test_parse_band():
    assert parse_band("740:602") == (740, 602)


def test_parse_band_rejects_garbage():
    with pytest.raises(SystemExit):
        parse_band("740x602")

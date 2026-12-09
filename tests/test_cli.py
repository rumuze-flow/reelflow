import os, re, sys
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import reelflow
from reelflow import cli, config
from reelflow.cli import parse_band


def test_parse_band():
    assert parse_band("740:602") == (740, 602)


def test_parse_band_rejects_garbage():
    with pytest.raises(SystemExit):
        parse_band("740x602")


def test_init_copies_an_editable_pack(tmp_path):
    target = tmp_path / "brand"
    cli.main(["init", str(target)])
    cfg = config.load(str(target))
    assert os.path.exists(cfg["assets"]["plate"])
    assert (target / "config.json").exists()


def test_init_refuses_to_clobber_a_pack(tmp_path):
    cli.main(["init", str(tmp_path)])
    with pytest.raises(SystemExit) as err:
        cli.main(["init", str(tmp_path)])
    assert "--force" in str(err.value)


def test_the_reported_version_matches_pyproject():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    pyproject = os.path.join(root, "pyproject.toml")
    if not os.path.exists(pyproject):
        pytest.skip("running from an installed copy, with no pyproject.toml")
    version = re.search(r'^version = "(.*)"$', open(pyproject, encoding="utf-8").read(), re.M).group(1)
    assert reelflow.__version__ == version

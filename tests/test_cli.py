import os, sys
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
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

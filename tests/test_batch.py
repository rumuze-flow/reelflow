import json, os, sys
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from reelflow import batch


def plan(tmp_path, payload):
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return str(path)


def test_load_resolves_outputs_against_out_dir(tmp_path):
    path = plan(tmp_path, {"jobs": [{"in": "a.mp4", "text": "hi", "out": "a_out.mp4"}]})
    jobs = batch.load(path, out_dir=str(tmp_path / "reels"))
    assert jobs[0]["out"] == str(tmp_path / "reels" / "a_out.mp4")
    assert jobs[0]["inp"] == str(tmp_path / "a.mp4")


def test_inputs_and_captions_resolve_against_the_plan_directory(tmp_path):
    path = plan(tmp_path, {"jobs": [{"in": "clips/a.mp4", "captions": "caps/a.json", "out": "a.mp4"}]})
    jobs = batch.load(path, out_dir=str(tmp_path / "reels"))
    assert jobs[0]["inp"] == str(tmp_path / "clips" / "a.mp4")
    assert jobs[0]["captions"] == str(tmp_path / "caps" / "a.json")
    assert jobs[0]["out"] == str(tmp_path / "reels" / "a.mp4")


def test_urls_are_left_alone(tmp_path):
    path = plan(tmp_path, {"jobs": [{"in": "https://example.com/reel/1", "out": "a.mp4", "text": "x"}]})
    assert batch.load(path)[0]["inp"] == "https://example.com/reel/1"


def test_unknown_key_names_the_row(tmp_path):
    path = plan(tmp_path, {"jobs": [{"in": "a.mp4", "out": "a.mp4", "text": "x", "bubbl_y": 300}]})
    with pytest.raises(SystemExit) as err:
        batch.load(path)
    assert "row 1" in str(err.value) and "unknown key" in str(err.value)


def test_missing_output_and_bad_number_and_double_caption(tmp_path):
    for payload, needle in [
        ({"jobs": [{"in": "a.mp4", "text": "x"}]}, 'missing "out"'),
        ({"jobs": [{"in": "a.mp4", "out": "a.mp4", "text": "x", "from": "later"}]}, "must be a number"),
        ({"jobs": [{"in": "a.mp4", "out": "a.mp4", "text": "x", "captions": "c.json"}]}, "one or the other"),
        ({"jobs": []}, "non-empty"),
    ]:
        with pytest.raises(SystemExit) as err:
            batch.load(plan(tmp_path, payload))
        assert needle in str(err.value)


def test_two_rows_writing_the_same_file_are_rejected(tmp_path):
    path = plan(tmp_path, {"jobs": [
        {"in": "a.mp4", "out": "same.mp4", "text": "x"},
        {"in": "b.mp4", "out": "same.mp4", "text": "y"},
    ]})
    with pytest.raises(SystemExit) as err:
        batch.load(path)
    assert "row 2" in str(err.value) and "already writes" in str(err.value)


def test_run_writes_each_reel_and_renames_from_part(tmp_path):
    jobs = [{"inp": "a.mp4", "out": str(tmp_path / "a.mp4")},
            {"inp": "b.mp4", "out": str(tmp_path / "b.mp4")}]
    seen = []

    def fake_build(ns):
        seen.append(ns.out)
        assert ".part" in os.path.basename(ns.out), "builds must write to a .part path"
        open(ns.out, "w").close()

    written = batch.run(jobs, fake_build, {"config": None}, str(tmp_path))
    assert written == [str(tmp_path / "a.mp4"), str(tmp_path / "b.mp4")]
    assert all(os.path.exists(path) for path in written)
    assert not any(".part" in path for path in os.listdir(str(tmp_path)))


def test_a_successful_row_cleans_its_work_dir_and_reports_the_final_path(tmp_path, capsys):
    jobs = [{"inp": "a.mp4", "out": str(tmp_path / "a.mp4")}]

    def fake_build(ns):
        open(ns.out, "w").close()
        os.makedirs(ns.out + ".work")
        open(os.path.join(ns.out + ".work", "overlay.png"), "w").close()

    batch.run(jobs, fake_build, {"config": None}, str(tmp_path))
    out = capsys.readouterr().out
    assert not os.path.exists(str(tmp_path / "a.part.mp4.work"))
    assert "wrote %s" % (tmp_path / "a.mp4") in out
    assert ".part" not in out.splitlines()[-1]
    assert os.listdir(str(tmp_path)) == ["a.mp4"]


def test_a_failed_row_keeps_its_work_dir(tmp_path):
    jobs = [{"inp": "a.mp4", "out": str(tmp_path / "a.mp4")}]

    def fake_build(ns):
        open(ns.out, "w").close()
        os.makedirs(ns.out + ".work")
        raise SystemExit("encode failed")

    with pytest.raises(SystemExit) as err:
        batch.run(jobs, fake_build, {"config": None}, str(tmp_path))
    assert os.path.isdir(str(tmp_path / "a.part.mp4.work"))
    assert "working directory is kept" in str(err.value)


def test_a_failing_row_stops_the_run_and_leaves_no_final_file(tmp_path):
    jobs = [{"inp": "a.mp4", "out": str(tmp_path / "a.mp4")},
            {"inp": "b.mp4", "out": str(tmp_path / "b.mp4")},
            {"inp": "c.mp4", "out": str(tmp_path / "c.mp4")}]
    calls = []

    def fake_build(ns):
        calls.append(ns.out)
        if "b.part" in os.path.basename(ns.out):
            open(ns.out, "w").close()
            raise SystemExit("ffmpeg died")
        open(ns.out, "w").close()

    with pytest.raises(SystemExit) as err:
        batch.run(jobs, fake_build, {"config": None}, str(tmp_path))
    message = str(err.value)
    assert "row 2" in message and "ffmpeg died" in message
    assert len(calls) == 2, "row 3 must not run"
    assert os.path.exists(str(tmp_path / "a.mp4"))
    assert not os.path.exists(str(tmp_path / "b.mp4"))
    assert os.path.exists(str(tmp_path / "b.part.mp4"))
    assert not os.path.exists(str(tmp_path / "c.mp4"))


def test_a_row_can_carry_inline_captions(tmp_path):
    path = plan(tmp_path, {"jobs": [{"in": "a.mp4", "out": "a.mp4",
                                     "captions": [{"text": "inline", "in": 0, "out": 1}]}]})
    jobs = batch.load(path)
    assert isinstance(jobs[0]["captions"], list)


def test_inline_captions_are_not_treated_as_paths(tmp_path):
    path = plan(tmp_path, {"jobs": [{"in": "a.mp4", "out": "a.mp4",
                                     "captions": [{"text": "inline"}]}]})
    jobs = batch.load(path)
    assert jobs[0]["captions"][0]["text"] == "inline"


def test_inline_captions_must_be_a_list_of_objects(tmp_path):
    path = plan(tmp_path, {"jobs": [{"in": "a.mp4", "out": "a.mp4", "captions": ["nope"]}]})
    with pytest.raises(SystemExit) as err:
        batch.load(path)
    assert "row 1" in str(err.value)


def test_a_row_can_carry_a_word_list(tmp_path):
    path = plan(tmp_path, {"jobs": [{"in": "a.mp4", "out": "a.mp4", "chunk": 2,
                                     "words": [{"word": "one", "start": 0, "end": 0.4},
                                               {"word": "two", "start": 0.5, "end": 0.9}]}]})
    jobs = batch.load(path)
    assert isinstance(jobs[0]["captions"], dict)
    assert jobs[0]["captions"]["chunk"] == 2
    assert len(jobs[0]["captions"]["words"]) == 2

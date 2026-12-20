from zimo_scribe import formats

VTT_ROLLING = """WEBVTT

00:00:00.000 --> 00:00:02.000
hello there

00:00:02.000 --> 00:00:04.000
hello there
how are you

00:00:04.000 --> 00:00:06.000
how are you
fine thanks
"""


def test_vtt_rolling_dedupe():
    segs = formats.parse_vtt(VTT_ROLLING)
    assert [s["text"] for s in segs] == ["hello there", "how are you", "fine thanks"]


def test_json3():
    data = '{"events":[{"tStartMs":1000,"dDurationMs":2000,"segs":[{"utf8":"Hi "},{"utf8":"you"}]},' \
           '{"tStartMs":3000,"dDurationMs":500,"segs":[{"utf8":"\\n"}]},{"tStartMs":4000,"dDurationMs":1000,"aAppend":1,"segs":[{"utf8":"x"}]}]}'
    segs = formats.parse_json3(data)
    assert len(segs) == 1 and segs[0]["text"] == "Hi you" and segs[0]["start"] == 1.0


def test_srt_roundtrip_and_cue_split():
    segs = [formats.seg(0, 10, "This is a long sentence that goes on and on. Then another sentence follows here, ok? "
                               "And a third one to be sure about splitting.")]
    srt = formats.to_srt(segs)
    parsed = formats.parse_srt(srt)
    assert len(parsed) >= 2
    assert all(len(p["text"].replace("\n", " ")) <= 90 for p in parsed)
    assert parsed[0]["start"] == 0 and abs(parsed[-1]["end"] - 10) < 0.05
    assert "-->" in formats.to_vtt(segs)


def test_cjk_hard_split():
    segs = [formats.seg(0, 4, "好" * 200)]
    assert len(formats.cues(segs)) >= 3


def test_merge_and_loops():
    segs = [formats.seg(i, i + 0.9, f"word{i}") for i in range(6)]
    m = formats.merge_for_reading(segs)
    assert len(m) == 1 and m[0]["end"] == 5.9
    loop = [formats.seg(i, i + 1, "thank you") for i in range(10)]
    assert len(formats.dedupe_loops(loop)) == 3


def test_speakers_in_text_and_docx(tmp_path):
    segs = [dict(formats.seg(0, 2, "Salam"), speaker="A"), formats.seg(2, 4, "Bye")]
    assert formats.to_text(segs, True, {"A": "Ali"}).startswith("[0:00] Ali: Salam")
    p = tmp_path / "x.docx"
    formats.to_docx(p, {"title": "T", "language": "fa", "duration": 4}, segs, {"summary": "**TL;DR:** ok\n- a"}, {"A": "Ali"})
    assert p.stat().st_size > 2000

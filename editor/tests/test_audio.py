import subprocess

import pytest

from reel_editor import EditError, clean_track, has_audio, mix_filter, prepare_audio
from reel_editor.audio import _tempo, duration


def _tone(path, seconds=2, hz=440):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency={hz}:duration={seconds}",
                    str(path)], check=True)


def test_tracks_are_checked(tmp_path):
    tone = tmp_path / "t.wav"
    _tone(tone)
    assert clean_track({"volume": 1.5}, tone)["volume"] == 1.5
    for bad in ({"volume": 3}, {"fadeIn": 20}, {"kind": "radio"}, {"start": -1}, {"offset": "x"}):
        with pytest.raises(EditError):
            clean_track(bad, tone)
    with pytest.raises(EditError):
        clean_track({}, tmp_path / "missing.wav")


def test_tempo_chains_big_changes():
    assert _tempo(1.5) == "atempo=1.5000"
    assert _tempo(4) == "atempo=2.0000,atempo=2.0000"
    assert _tempo(0.25) == "atempo=0.5000,atempo=0.5000"


def test_prepare_offsets_loops_and_limits(tmp_path):
    tone = tmp_path / "t.wav"
    _tone(tone, 2)
    assert has_audio(tone)
    cut, seconds = prepare_audio(tone, tmp_path, "a", offset=1.0, room=10)
    assert abs(seconds - 1.0) < 0.05 and abs(duration(cut) - 1.0) < 0.05
    looped, seconds = prepare_audio(tone, tmp_path, "b", offset=1.0, loop=True, room=3.5)
    assert abs(duration(looped) - 3.5) < 0.05 and abs(seconds - 3.5) < 0.05
    fast, seconds = prepare_audio(tone, tmp_path, "c", speed=2, room=10)
    assert abs(seconds - 1.0) < 0.1
    with pytest.raises(EditError):
        prepare_audio(tone, tmp_path, "d", offset=5, room=3)


def test_mix_has_volume_fades_delay_and_a_final_fade(tmp_path):
    tone = tmp_path / "t.wav"
    _tone(tone)
    track = clean_track({"volume": 0.5, "fadeIn": 1, "fadeOut": 1, "start": 1.5}, tone)
    chain = mix_filter([(track, 2.0)], 6)
    for part in ("volume=0.500", "afade=t=in", "afade=t=out:st=1.000", "adelay=1500:all=1", "amix=inputs=1", "[mix]"):
        assert part in chain
    out = tmp_path / "mix.m4a"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tone), "-filter_complex", chain.replace("[1:a]", "[0:a]"),
                    "-map", "[mix]", str(out)], check=True)
    assert abs(duration(out) - 6) < 0.15

"""bg_color is embedded in an FFmpeg filtergraph, so it must be a plain hex color."""

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from tools.video.green_screen_processor import (  # noqa: E402
    GreenScreenProcessor,
    normalize_bg_color,
)


@pytest.mark.parametrize(
    "value, expected",
    [
        ("#0E172A", "0E172A"),
        ("0e172a", "0E172A"),
        ("#fff", "FFFFFF"),
        (" #00ff00 ", "00FF00"),
    ],
)
def test_normalize_bg_color_accepts_hex(value, expected):
    assert normalize_bg_color(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "",
        "#",
        "#12345",
        "#1234567",
        "red",
        "#0E172A:size=1x1",
        "000000[bg];[0:v]drawtext=text=x",
        "#00ff00,format=gray",
        None,
        123,
    ],
)
def test_normalize_bg_color_rejects_non_hex(value):
    with pytest.raises(ValueError):
        normalize_bg_color(value)


def test_execute_rejects_bad_bg_color_before_ffmpeg(tmp_path, monkeypatch):
    src = tmp_path / "in.mp4"
    src.write_bytes(b"stub")
    called = []
    monkeypatch.setattr(
        GreenScreenProcessor, "run_command", lambda self, cmd, **kw: called.append(cmd)
    )
    monkeypatch.setattr(
        GreenScreenProcessor, "_probe_video", lambda self, p: called.append(p) or None
    )
    result = GreenScreenProcessor().execute(
        {
            "input_path": str(src),
            "output_path": str(tmp_path / "out.mp4"),
            "bg_color": "000000[bg];[0:v]null",
        }
    )
    assert result.success is False
    assert "bg_color" in (result.error or "")
    assert called == []
    assert not (tmp_path / "out.mp4").exists()


def test_chromakey_filter_uses_normalized_color(tmp_path, monkeypatch):
    captured = []

    class _R:
        returncode = 0
        stdout = ""
        stderr = ""

    monkeypatch.setattr(
        GreenScreenProcessor,
        "run_command",
        lambda self, cmd, **kw: captured.append(list(cmd)) or _R(),
    )
    frames = tmp_path / "frames"
    processed = tmp_path / "processed"
    frames.mkdir()
    processed.mkdir()
    (frames / "frame_000001.png").write_bytes(b"stub")
    GreenScreenProcessor()._process_chromakey(frames, processed, "#abc", 1, 320, 240)
    assert captured
    assert "color=c=0xAABBCC:size=320x240" in captured[0]


def test_chromakey_rejects_unsafe_color_directly(tmp_path):
    with pytest.raises(ValueError):
        GreenScreenProcessor()._process_chromakey(
            tmp_path, tmp_path, "000000:size=1x1", 1, 320, 240
        )

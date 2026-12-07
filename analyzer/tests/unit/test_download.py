"""Tests for download.py."""

import pytest

from reel_analyzer.download import normalize_url
from reel_analyzer.exceptions import InvalidURLError


@pytest.mark.parametrize("path", ["reel/Ab_1-x/", "reels/Ab_1-x", "p/Ab_1-x/?igsh=zz"])
def test_normalizes_reel_links(path):
    url = f"https://instagram.com/{path}"
    assert normalize_url(url) == "https://www.instagram.com/reel/Ab_1-x/"


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/reel/abc/",
        "https://instagram.com.evil.test/reel/abc/",
        "http://instagram.com/reel/abc/",
        "https://instagram.com/someuser/",
    ],
)
def test_rejects_other_links(url):
    with pytest.raises(InvalidURLError):
        normalize_url(url)

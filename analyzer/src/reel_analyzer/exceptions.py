"""Project-specific errors."""


class ReelAnalyzerError(Exception):
    """Base class for errors shown to the user."""


class InvalidURLError(ReelAnalyzerError):
    """The link is not an Instagram reel."""


class DownloadError(ReelAnalyzerError):
    """The reel could not be downloaded."""


class MediaError(ReelAnalyzerError):
    """The video could not be read."""

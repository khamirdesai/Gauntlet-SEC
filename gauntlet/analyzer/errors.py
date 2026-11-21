"""Analyzer errors."""


class AnalyzerError(RuntimeError):
    """The repository could not be analysed (bad commit, failed build, baseline that never ran)."""

"""Repository analysis: environment build, baseline test runs (P2P set, flaky list) and the
affordance scan driven by the `signals:` in docs/TEMPLATES.yaml. SPEC 3.1, phase 1."""

from gauntlet.analyzer.core import Analysis, analyze_repo
from gauntlet.analyzer.errors import AnalyzerError

__all__ = ["Analysis", "AnalyzerError", "analyze_repo"]

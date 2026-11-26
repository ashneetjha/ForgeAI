"""Factory vs. Human Baseline comparison (Stretch Goal S4)."""

from backend.baseline.comparator import BaselineComparator
from backend.baseline.hr_manual_baseline import build_manual_hr_baseline_definition

__all__ = ["BaselineComparator", "build_manual_hr_baseline_definition"]

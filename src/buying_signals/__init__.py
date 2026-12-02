"""buying_signals: find a current, believable reason to reach out to a dormant contact."""

from .burn import BurnLedger, drop_burned
from .dedup import RuleJudge, dedupe
from .function_fit import fits, function_lane
from .hook import best_hook
from .models import Contact, Hook, Position, Signal
from .refresh import run_refresh, select_window

__all__ = [
    "BurnLedger", "drop_burned", "RuleJudge", "dedupe", "fits", "function_lane",
    "best_hook", "Contact", "Hook", "Position", "Signal", "run_refresh", "select_window",
]
__version__ = "0.1.0"

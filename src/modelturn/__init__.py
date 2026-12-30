"""Take turns on one machine's memory."""
from .lock import Status, Turn, TurnTimeout, status, turn

__version__ = "0.1.0"
__all__ = ["Status", "Turn", "TurnTimeout", "status", "turn"]

"""Manage a robot's skills over the current connection."""
from .skills import check, deploy, ls, rm

__all__ = ["check", "deploy", "ls", "rm"]

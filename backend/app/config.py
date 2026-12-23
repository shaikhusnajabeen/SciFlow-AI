"""Application configuration entry point.

Re-exports centralized settings from ``app.core.settings`` for convenient imports.
"""

from app.core.settings import Settings, get_settings, settings

__all__ = ["Settings", "get_settings", "settings"]

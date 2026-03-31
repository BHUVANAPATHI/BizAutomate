"""
core/config.py
━━━━━━━━━━━━━━
Configuration management for BizAutomate.

Loads YAML config with environment variable overrides.
Provides typed access to all system settings.
"""

import os
import json
from pathlib import Path
from datetime import datetime
from core.logger import get_logger

logger = get_logger("config")


class Config:
    """
    Central configuration manager.

    Priority order (highest → lowest):
      1. Environment variables  (BIZAUTOMATE_*)
      2. YAML config file
      3. Built-in defaults
    """

    DEFAULTS = {
        # Paths
        "paths": {
            "data_input":  "data/input",
            "data_output": "data/output",
            "archive":     "data/archive",
            "reports":     "reports",
            "logs":        "logs",
        },
        # File processing
        "file_processing": {
            "watch_extensions": [".csv", ".xlsx", ".json", ".txt", ".pdf"],
            "archive_after_days": 7,
            "max_file_size_mb": 100,
            "enable_deduplication": True,
        },
        # Data pipeline
        "data_pipeline": {
            "batch_size": 1000,
            "anomaly_threshold": 2.5,      # std deviations
            "missing_value_strategy": "mean",  # mean | median | drop | zero
            "date_format": "%Y-%m-%d",
        },
        # Report generation
        "reports": {
            "company_name": "Acme Corporation",
            "logo_text": "AC",
            "formats": ["excel", "html"],
            "chart_style": "modern",
        },
        # Scheduling
        "scheduler": {
            "file_processing_cron":  "0 6 * * *",    # 6am daily
            "data_pipeline_cron":    "0 7 * * *",    # 7am daily
            "report_generation_cron":"0 8 * * 1",    # 8am Monday
            "system_monitor_cron":   "*/30 * * * *", # every 30 min
        },
        # System monitoring
        "monitoring": {
            "cpu_alert_threshold":    85.0,
            "memory_alert_threshold": 80.0,
            "disk_alert_threshold":   90.0,
        },
        # Email digest
        "email_digest": {
            "max_items":    50,
            "lookback_days": 1,
        },
    }

    def __init__(self, config_path: str = "config/settings.yaml"):
        self._data = self._deep_copy(self.DEFAULTS)
        self._load_yaml(config_path)
        self._apply_env_overrides()
        self._ensure_dirs()
        logger.info(f"Config loaded (source: {config_path})")

    # ── Loading ────────────────────────────────────────────────

    def _load_yaml(self, path: str):
        """Load YAML config if present (no external dependency — use json fallback)."""
        p = Path(path)
        if not p.exists():
            logger.debug(f"Config file not found: {path} — using defaults")
            return
        try:
            # Try PyYAML first; fall back to JSON
            try:
                import yaml
                data = yaml.safe_load(p.read_text())
            except ImportError:
                data = json.loads(p.read_text())
            if data:
                self._deep_merge(self._data, data)
            logger.debug(f"Config merged from {path}")
        except Exception as e:
            logger.warning(f"Could not parse config file: {e} — using defaults")

    def _apply_env_overrides(self):
        """Apply BIZAUTOMATE_* environment variable overrides."""
        prefix = "BIZAUTOMATE_"
        for key, value in os.environ.items():
            if key.startswith(prefix):
                parts = key[len(prefix):].lower().split("__")
                node = self._data
                for part in parts[:-1]:
                    node = node.setdefault(part, {})
                node[parts[-1]] = value
                logger.debug(f"Env override applied: {key}")

    def _ensure_dirs(self):
        """Create all configured directories."""
        for path in self._data.get("paths", {}).values():
            Path(path).mkdir(parents=True, exist_ok=True)

    # ── Access ─────────────────────────────────────────────────

    def get(self, *keys, default=None):
        """
        Dot-path access to nested config values.

        Example:
            config.get("data_pipeline", "batch_size")  →  1000
        """
        node = self._data
        for key in keys:
            if not isinstance(node, dict) or key not in node:
                return default
            node = node[key]
        return node

    def __getitem__(self, key):
        return self._data[key]

    @property
    def paths(self) -> dict:
        return self._data["paths"]

    @property
    def run_timestamp(self) -> str:
        return datetime.now().strftime("%Y%m%d_%H%M%S")

    # ── Utilities ──────────────────────────────────────────────

    @staticmethod
    def _deep_copy(d: dict) -> dict:
        import copy
        return copy.deepcopy(d)

    @staticmethod
    def _deep_merge(base: dict, override: dict):
        """Recursively merge override into base."""
        for key, value in override.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                Config._deep_merge(base[key], value)
            else:
                base[key] = value

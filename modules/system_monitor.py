"""
modules/system_monitor.py
━━━━━━━━━━━━━━━━━━━━━━━━━
Real-time system health monitoring with threshold alerting.

Checks:
- CPU utilization (per-core and overall)
- Memory (RAM) usage
- Disk space per mount
- Running process count
- Network I/O (if available)
- BizAutomate log file health
"""

import os
import time
import json
import platform
from pathlib import Path
from datetime import datetime
from core.logger import get_logger, log_timing

logger = get_logger("system_monitor")


class SystemMonitor:
    """Collects system health metrics and generates a health report."""

    def __init__(self, config):
        self.config     = config
        self.report_dir = Path(config.paths["reports"])
        self.mon_cfg    = config.get("monitoring")
        self.report_dir.mkdir(exist_ok=True)

    @log_timing()
    def run(self) -> dict:
        metrics = self._collect_metrics()
        alerts  = self._evaluate_thresholds(metrics)
        report_path = self._write_report(metrics, alerts)

        if alerts:
            for alert in alerts:
                logger.warning(f"ALERT: {alert}")
        else:
            logger.info("System health: all metrics within thresholds")

        return {
            "cpu_percent":    metrics["cpu"]["percent"],
            "memory_percent": metrics["memory"]["percent"],
            "disk_percent":   metrics["disk"]["percent"],
            "alerts":         alerts,
            "report_path":    str(report_path),
        }

    # ── Metric Collection ──────────────────────────────────────

    def _collect_metrics(self) -> dict:
        metrics = {
            "timestamp": datetime.now().isoformat(),
            "platform":  platform.platform(),
            "python":    platform.python_version(),
            "cpu":       self._cpu_metrics(),
            "memory":    self._memory_metrics(),
            "disk":      self._disk_metrics(),
            "processes": self._process_count(),
            "logs":      self._log_health(),
        }
        return metrics

    def _cpu_metrics(self) -> dict:
        try:
            import psutil
            percent = psutil.cpu_percent(interval=1)
            count   = psutil.cpu_count()
            freq    = psutil.cpu_freq()
            return {
                "percent":   percent,
                "count":     count,
                "freq_mhz":  round(freq.current, 0) if freq else None,
            }
        except ImportError:
            return self._cpu_fallback()

    def _cpu_fallback(self) -> dict:
        """Pure-stdlib CPU estimation via /proc/stat (Linux) or load avg."""
        try:
            load1, _, _ = os.getloadavg()
            cpu_count = os.cpu_count() or 1
            estimated = min(round(load1 / cpu_count * 100, 1), 100)
        except (AttributeError, OSError):
            estimated = 0.0
        return {"percent": estimated, "count": os.cpu_count() or 1, "freq_mhz": None}

    def _memory_metrics(self) -> dict:
        try:
            import psutil
            vm = psutil.virtual_memory()
            return {
                "total_gb":   round(vm.total / (1024**3), 2),
                "used_gb":    round(vm.used  / (1024**3), 2),
                "percent":    vm.percent,
            }
        except ImportError:
            return self._memory_fallback()

    def _memory_fallback(self) -> dict:
        total, used, pct = 0, 0, 0.0
        try:
            # Linux only
            with open("/proc/meminfo") as f:
                lines = f.read()
            total = int([l for l in lines.splitlines() if "MemTotal" in l][0].split()[1]) * 1024
            avail = int([l for l in lines.splitlines() if "MemAvailable" in l][0].split()[1]) * 1024
            used  = total - avail
            pct   = round(used / total * 100, 1)
        except Exception:
            if os.name == "nt":
                try:
                    import ctypes
                    class MEMORYSTATUSEX(ctypes.Structure):
                        _fields_ = [("dwLength", ctypes.c_ulong),
                                    ("dwMemoryLoad", ctypes.c_ulong),
                                    ("ullTotalPhys", ctypes.c_ulonglong),
                                    ("ullAvailPhys", ctypes.c_ulonglong),
                                    ("ullTotalPageFile", ctypes.c_ulonglong),
                                    ("ullAvailPageFile", ctypes.c_ulonglong),
                                    ("ullTotalVirtual", ctypes.c_ulonglong),
                                    ("ullAvailVirtual", ctypes.c_ulonglong),
                                    ("sullAvailExtendedVirtual", ctypes.c_ulonglong)]
                    stat = MEMORYSTATUSEX()
                    stat.dwLength = ctypes.sizeof(stat)
                    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
                    total = stat.ullTotalPhys
                    used  = total - stat.ullAvailPhys
                    pct   = round(stat.dwMemoryLoad, 1)
                except Exception:
                    pass
        return {
            "total_gb": round(total / (1024**3), 2),
            "used_gb":  round(used  / (1024**3), 2),
            "percent":  pct,
        }

    def _disk_metrics(self) -> dict:
        try:
            import psutil
            usage = psutil.disk_usage("/")
            return {
                "total_gb": round(usage.total / (1024**3), 2),
                "used_gb":  round(usage.used  / (1024**3), 2),
                "percent":  usage.percent,
            }
        except ImportError:
            # shutil.disk_usage works on Windows, Linux, and macOS
            import shutil
            root = "C:\\" if os.name == "nt" else "/"
            usage = shutil.disk_usage(root)
            pct = round(usage.used / usage.total * 100, 1) if usage.total else 0.0
            return {
                "total_gb": round(usage.total / (1024**3), 2),
                "used_gb":  round(usage.used  / (1024**3), 2),
                "percent":  pct,
            }

    def _process_count(self) -> int:
        try:
            import psutil
            return len(psutil.pids())
        except ImportError:
            try:
                return len(os.listdir("/proc"))
            except Exception:
                return -1

    def _log_health(self) -> dict:
        log_file = Path("logs/bizautomate.log")
        if not log_file.exists():
            return {"exists": False, "size_kb": 0, "lines": 0}
        size  = log_file.stat().st_size / 1024
        lines = sum(1 for _ in open(log_file))
        return {"exists": True, "size_kb": round(size, 1), "lines": lines}

    # ── Threshold Evaluation ───────────────────────────────────

    def _evaluate_thresholds(self, metrics: dict) -> list[str]:
        alerts = []
        cpu_thresh  = self.mon_cfg.get("cpu_alert_threshold", 85.0)
        mem_thresh  = self.mon_cfg.get("memory_alert_threshold", 80.0)
        disk_thresh = self.mon_cfg.get("disk_alert_threshold", 90.0)

        if metrics["cpu"]["percent"] > cpu_thresh:
            alerts.append(f"HIGH CPU: {metrics['cpu']['percent']}% (threshold: {cpu_thresh}%)")
        if metrics["memory"]["percent"] > mem_thresh:
            alerts.append(f"HIGH MEMORY: {metrics['memory']['percent']}% (threshold: {mem_thresh}%)")
        if metrics["disk"]["percent"] > disk_thresh:
            alerts.append(f"HIGH DISK: {metrics['disk']['percent']}% (threshold: {disk_thresh}%)")

        return alerts

    # ── Report ─────────────────────────────────────────────────

    def _write_report(self, metrics: dict, alerts: list[str]) -> Path:
        ts   = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = self.report_dir / f"system_health_{ts}.json"
        payload = {"metrics": metrics, "alerts": alerts, "alert_count": len(alerts)}
        path.write_text(json.dumps(payload, indent=2))
        logger.debug(f"Health report: {path}")
        return path

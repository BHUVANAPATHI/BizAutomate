"""
core/batch_runner.py
━━━━━━━━━━━━━━━━━━━━
JSON-driven batch job executor for BizAutomate.

Batch config format (jobs.json):
{
  "batch_name": "Nightly Processing",
  "on_failure": "continue",
  "jobs": [
    {"task": "files",   "params": {}},
    {"task": "sales",   "params": {"source": "data/input/sales.csv"}},
    {"task": "report",  "params": {}},
    {"task": "monitor", "params": {}}
  ]
}
"""

import json
import time
from pathlib import Path
from datetime import datetime
from typing import Any
from core.logger import get_logger

logger = get_logger("batch_runner")


class BatchRunner:
    """Execute a sequence of automation tasks from a JSON definition."""

    VALID_TASKS = {"files", "sales", "report", "email", "monitor"}

    def __init__(self, config):
        self.config = config

    def run(self, batch_config_path: str):
        """
        Load and execute a batch job file.

        Args:
            batch_config_path: Path to JSON batch definition file.
        """
        config_path = Path(batch_config_path)
        if not config_path.exists():
            logger.error(f"Batch config not found: {batch_config_path}")
            raise FileNotFoundError(f"Batch config not found: {batch_config_path}")

        try:
            batch = json.loads(config_path.read_text())
        except json.JSONDecodeError as e:
            logger.error(f"Invalid batch JSON: {e}")
            raise

        batch_name  = batch.get("batch_name", "Unnamed Batch")
        on_failure  = batch.get("on_failure", "stop")   # stop | continue
        jobs        = batch.get("jobs", [])

        logger.info(f"Batch '{batch_name}' started — {len(jobs)} jobs (on_failure={on_failure})")
        print(f"\n\033[36m  ▶ Batch: {batch_name} ({len(jobs)} jobs)\033[0m")

        results = []
        start_total = time.perf_counter()

        for i, job_def in enumerate(jobs, 1):
            task   = job_def.get("task", "")
            params = job_def.get("params", {})
            label  = job_def.get("label", task)

            print(f"\n  [{i}/{len(jobs)}] {label}...", end=" ", flush=True)

            if task not in self.VALID_TASKS:
                msg = f"Unknown task: '{task}'"
                logger.warning(msg)
                results.append({"task": task, "status": "skipped", "reason": msg})
                print("\033[33mSKIPPED\033[0m")
                continue

            t0 = time.perf_counter()
            try:
                self._execute_task(task, params)
                elapsed = time.perf_counter() - t0
                results.append({"task": task, "status": "success", "duration": elapsed})
                print(f"\033[32mOK ({elapsed:.1f}s)\033[0m")
                logger.info(f"Batch job '{label}' succeeded in {elapsed:.1f}s")
            except Exception as e:
                elapsed = time.perf_counter() - t0
                results.append({"task": task, "status": "failed", "error": str(e), "duration": elapsed})
                print(f"\033[31mFAILED: {e}\033[0m")
                logger.error(f"Batch job '{label}' failed: {e}")
                if on_failure == "stop":
                    logger.warning("on_failure=stop — halting batch")
                    break

        total = time.perf_counter() - start_total
        self._write_batch_report(batch_name, results, total)
        self._print_summary(results, total)

    def _execute_task(self, task: str, params: dict[str, Any]):
        """Dispatch task to the appropriate module."""
        from modules.file_processor   import FileProcessor
        from modules.data_pipeline    import DataPipeline
        from modules.report_generator import ReportGenerator
        from modules.email_digest     import EmailDigest
        from modules.system_monitor   import SystemMonitor

        dispatch = {
            "files":   lambda: FileProcessor(self.config).run(**params),
            "sales":   lambda: DataPipeline(self.config).run(**params),
            "report":  lambda: ReportGenerator(self.config).run(**params),
            "email":   lambda: EmailDigest(self.config).run(**params),
            "monitor": lambda: SystemMonitor(self.config).run(**params),
        }
        dispatch[task]()

    def _write_batch_report(self, name: str, results: list, total: float):
        """Persist batch execution results as JSON."""
        report_dir = Path("reports")
        report_dir.mkdir(exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = report_dir / f"batch_report_{ts}.json"
        payload = {
            "batch_name": name,
            "timestamp":  datetime.now().isoformat(),
            "total_duration_s": round(total, 3),
            "jobs": results,
            "summary": {
                "total":   len(results),
                "success": sum(1 for r in results if r["status"] == "success"),
                "failed":  sum(1 for r in results if r["status"] == "failed"),
                "skipped": sum(1 for r in results if r["status"] == "skipped"),
            },
        }
        path.write_text(json.dumps(payload, indent=2))
        logger.info(f"Batch report saved: {path}")

    def _print_summary(self, results: list, total: float):
        success = sum(1 for r in results if r["status"] == "success")
        failed  = sum(1 for r in results if r["status"] == "failed")
        print(f"\n  \033[32m✓ Batch complete in {total:.1f}s — "
              f"{success} OK, {failed} failed\033[0m\n")

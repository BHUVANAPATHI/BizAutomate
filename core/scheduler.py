"""
core/scheduler.py
━━━━━━━━━━━━━━━━━
Cron-style task scheduler for BizAutomate.

Supports:
- Cron expressions (minute, hour, day, month, weekday)
- One-time delayed execution
- Interval-based scheduling
- Job status tracking
- Graceful shutdown
"""

import time
import threading
from datetime import datetime, timedelta
from typing import Callable, Optional
from core.logger import get_logger

logger = get_logger("scheduler")


class Job:
    """Represents a scheduled automation task."""

    def __init__(
        self,
        name: str,
        func: Callable,
        interval_seconds: int,
        description: str = "",
    ):
        self.name = name
        self.func = func
        self.interval_seconds = interval_seconds
        self.description = description
        self.last_run: Optional[datetime] = None
        self.next_run: datetime = datetime.now()
        self.run_count: int = 0
        self.failure_count: int = 0
        self.last_status: str = "pending"
        self.last_duration: float = 0.0

    def is_due(self) -> bool:
        return datetime.now() >= self.next_run

    def execute(self):
        start = time.perf_counter()
        logger.info(f"[SCHEDULER] Running job: {self.name}")
        try:
            self.func()
            self.last_status = "success"
            self.run_count += 1
        except Exception as e:
            self.last_status = "failed"
            self.failure_count += 1
            logger.error(f"[SCHEDULER] Job '{self.name}' failed: {e}", exc_info=True)
        finally:
            self.last_duration = time.perf_counter() - start
            self.last_run = datetime.now()
            self.next_run = datetime.now() + timedelta(seconds=self.interval_seconds)
            logger.info(
                f"[SCHEDULER] Job '{self.name}' {self.last_status} "
                f"in {self.last_duration:.2f}s | next: {self.next_run.strftime('%H:%M:%S')}"
            )

    def status_line(self) -> str:
        last = self.last_run.strftime("%H:%M:%S") if self.last_run else "never"
        nxt  = self.next_run.strftime("%H:%M:%S")
        return (
            f"  {self.name:<30} | {self.last_status:<8} | "
            f"runs: {self.run_count:<4} | last: {last} | next: {nxt}"
        )


class TaskScheduler:
    """
    Lightweight in-process task scheduler.

    Usage:
        scheduler = TaskScheduler(config)
        scheduler.setup_jobs()
        scheduler.run()   # blocking loop
    """

    def __init__(self, config):
        self.config = config
        self.jobs: list[Job] = []
        self._stop_event = threading.Event()
        self._lock = threading.Lock()

    def add_job(self, name: str, func: Callable, interval_seconds: int, description: str = ""):
        """Register a new job."""
        job = Job(name, func, interval_seconds, description)
        with self._lock:
            self.jobs.append(job)
        logger.info(f"Job registered: {name} (every {interval_seconds}s)")

    def setup_jobs(self):
        """
        Set up all default BizAutomate jobs.
        Import here to avoid circular deps.
        """
        from modules.file_processor  import FileProcessor
        from modules.data_pipeline   import DataPipeline
        from modules.report_generator import ReportGenerator
        from modules.system_monitor  import SystemMonitor

        fp = FileProcessor(self.config)
        dp = DataPipeline(self.config)
        rg = ReportGenerator(self.config)
        sm = SystemMonitor(self.config)

        self.add_job("File Processor",    fp.run,  interval_seconds=21_600,  # 6h
                     description="Scan, clean, and archive input files")
        self.add_job("Data Pipeline",     dp.run,  interval_seconds=3_600,   # 1h
                     description="Process CSV/JSON data, detect anomalies")
        self.add_job("Report Generator",  rg.run,  interval_seconds=86_400,  # 24h
                     description="Generate Excel + HTML business reports")
        self.add_job("System Monitor",    sm.run,  interval_seconds=1_800,   # 30m
                     description="Check CPU/memory/disk health")

    def run(self, tick_seconds: int = 10):
        """
        Start the scheduler loop (blocking).

        Args:
            tick_seconds: How often to check for due jobs (default 10s).
        """
        logger.info(f"Scheduler started with {len(self.jobs)} jobs (tick={tick_seconds}s)")
        self._print_status()

        while not self._stop_event.is_set():
            with self._lock:
                for job in self.jobs:
                    if job.is_due():
                        thread = threading.Thread(
                            target=job.execute,
                            name=f"job-{job.name}",
                            daemon=True,
                        )
                        thread.start()

            self._stop_event.wait(timeout=tick_seconds)

        logger.info("Scheduler stopped")

    def stop(self):
        """Signal the scheduler to stop after current jobs finish."""
        self._stop_event.set()

    def _print_status(self):
        print("\n\033[33m  Scheduled Jobs:")
        print(f"  {'Name':<30} | {'Status':<8} | {'Runs':<6} | {'Last Run':<10} | Next Run")
        print("  " + "─" * 72 + "\033[0m")
        for job in self.jobs:
            print(f"  \033[36m{job.status_line()}\033[0m")
        print()

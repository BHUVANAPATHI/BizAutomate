#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════════════╗
║          BizAutomate - Industry Python Automation System      ║
║          Version 1.0.0 | Enterprise Business Operations       ║
╚══════════════════════════════════════════════════════════════╝

Entry point for the BizAutomate system.
Supports CLI execution, scheduled runs, and batch processing.

Usage:
    python main.py                    # Interactive menu
    python main.py --task all         # Run all automation tasks
    python main.py --task sales       # Run sales report only
    python main.py --task files       # Run file processing only
    python main.py --task email       # Run email digest only
    python main.py --schedule         # Start scheduler daemon
    python main.py --batch jobs.json  # Run batch from config
"""

import sys
import argparse
import time
from pathlib import Path
from datetime import datetime

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from core.logger import get_logger
from core.config import Config
from core.scheduler import TaskScheduler
from core.batch_runner import BatchRunner
from modules.file_processor import FileProcessor
from modules.data_pipeline import DataPipeline
from modules.report_generator import ReportGenerator
from modules.email_digest import EmailDigest
from modules.system_monitor import SystemMonitor

logger = get_logger("main")


def print_banner():
    """Display application banner."""
    banner = """
\033[36m╔══════════════════════════════════════════════════════════════════╗
║                                                                  ║
║   ██████╗ ██╗███████╗ █████╗ ██╗   ██╗████████╗ ██████╗         ║
║   ██╔══██╗██║╚══███╔╝██╔══██╗██║   ██║╚══██╔══╝██╔═══██╗        ║
║   ██████╔╝██║  ███╔╝ ███████║██║   ██║   ██║   ██║   ██║        ║
║   ██╔══██╗██║ ███╔╝  ██╔══██║██║   ██║   ██║   ██║   ██║        ║
║   ██████╔╝██║███████╗██║  ██║╚██████╔╝   ██║   ╚██████╔╝        ║
║   ╚═════╝ ╚═╝╚══════╝╚═╝  ╚═╝ ╚═════╝    ╚═╝    ╚═════╝         ║
║                                                                  ║
║        Industry-Oriented Python Automation System v1.0           ║
║        Business Operations | Reporting | Scheduling              ║
╚══════════════════════════════════════════════════════════════════╝\033[0m
    """
    print(banner)


def run_interactive_menu(config: Config):
    """Interactive CLI menu for manual task execution."""
    tasks = {
        "1": ("📁 File Processing & Archival", run_file_processing),
        "2": ("📊 Sales Data Pipeline & Analysis", run_data_pipeline),
        "3": ("📈 Report Generation (PDF + Excel)", run_report_generation),
        "4": ("📧 Email Digest Compilation", run_email_digest),
        "5": ("🖥  System Health Monitor", run_system_monitor),
        "6": ("🚀 Run ALL Tasks (Full Pipeline)", run_all_tasks),
        "7": ("⏰ Start Task Scheduler", run_scheduler),
        "8": ("📋 View Recent Logs", view_logs),
        "0": ("❌ Exit", None),
    }

    while True:
        print("\n\033[33m━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
        print("       AUTOMATION TASK MENU")
        print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\033[0m")
        for key, (label, _) in tasks.items():
            print(f"  [{key}] {label}")
        print()

        choice = input("\033[32m  Select task: \033[0m").strip()

        if choice == "0":
            print("\n\033[36m  Goodbye! All operations logged.\033[0m\n")
            break
        elif choice in tasks:
            label, func = tasks[choice]
            if func:
                print(f"\n\033[35m  ▶ Starting: {label}\033[0m")
                logger.info(f"Manual task started: {label}")
                try:
                    func(config)
                    logger.info(f"Manual task completed: {label}")
                except Exception as e:
                    logger.error(f"Task failed: {label} — {e}")
                    print(f"\n\033[31m  ✗ Task failed: {e}\033[0m")
        else:
            print("\033[31m  Invalid selection.\033[0m")


def run_file_processing(config: Config):
    """Execute file processing module."""
    processor = FileProcessor(config)
    result = processor.run()
    print(f"\n  \033[32m✓ Files processed: {result['processed']}")
    print(f"  ✓ Files archived: {result['archived']}")
    print(f"  ✓ Duplicates removed: {result['duplicates_removed']}\033[0m")


def run_data_pipeline(config: Config):
    """Execute data pipeline module."""
    pipeline = DataPipeline(config)
    result = pipeline.run()
    print(f"\n  \033[32m✓ Records processed: {result['records_processed']}")
    print(f"  ✓ Anomalies detected: {result['anomalies']}")
    print(f"  ✓ Output saved: {result['output_file']}\033[0m")


def run_report_generation(config: Config):
    """Execute report generation module."""
    generator = ReportGenerator(config)
    result = generator.run()
    print(f"\n  \033[32m✓ Excel report: {result['excel_path']}")
    print(f"  ✓ HTML report:  {result['html_path']}\033[0m")


def run_email_digest(config: Config):
    """Execute email digest module."""
    digest = EmailDigest(config)
    result = digest.run()
    print(f"\n  \033[32m✓ Digest compiled: {result['items_count']} items")
    print(f"  ✓ Saved to: {result['output_path']}\033[0m")


def run_system_monitor(config: Config):
    """Execute system monitor module."""
    monitor = SystemMonitor(config)
    result = monitor.run()
    print(f"\n  \033[32m✓ CPU: {result['cpu_percent']}%")
    print(f"  ✓ Memory: {result['memory_percent']}%")
    print(f"  ✓ Disk: {result['disk_percent']}%")
    print(f"  ✓ Report: {result['report_path']}\033[0m")


def run_all_tasks(config: Config):
    """Run the complete automation pipeline."""
    print("\n  \033[33mRunning full pipeline...\033[0m")
    start = time.time()
    tasks = [
        ("File Processing",    run_file_processing),
        ("Data Pipeline",      run_data_pipeline),
        ("Report Generation",  run_report_generation),
        ("Email Digest",       run_email_digest),
        ("System Monitor",     run_system_monitor),
    ]
    passed = 0
    for name, func in tasks:
        try:
            print(f"\n  \033[34m▶ {name}...\033[0m", end="", flush=True)
            func(config)
            passed += 1
        except Exception as e:
            logger.error(f"Pipeline task {name} failed: {e}")
            print(f"  \033[31m✗ Failed: {e}\033[0m")

    elapsed = time.time() - start
    print(f"\n  \033[32m✓ Pipeline complete: {passed}/{len(tasks)} tasks in {elapsed:.1f}s\033[0m")
    logger.info(f"Full pipeline done in {elapsed:.1f}s — {passed}/{len(tasks)} passed")


def run_scheduler(config: Config):
    """Start the task scheduler daemon."""
    scheduler = TaskScheduler(config)
    scheduler.setup_jobs()
    print("\n  \033[32m✓ Scheduler started. Press Ctrl+C to stop.\033[0m")
    try:
        scheduler.run()
    except KeyboardInterrupt:
        print("\n  \033[33mScheduler stopped.\033[0m")
        logger.info("Scheduler stopped by user")


def view_logs(config: Config):
    """Display recent log entries."""
    log_file = Path("logs") / "bizautomate.log"
    if log_file.exists():
        lines = log_file.read_text().splitlines()
        recent = lines[-30:] if len(lines) > 30 else lines
        print("\n\033[90m" + "\n".join(recent) + "\033[0m")
    else:
        print("  No logs found yet.")


def parse_args():
    parser = argparse.ArgumentParser(
        description="BizAutomate — Python Business Automation System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    parser.add_argument("--task", choices=["all","files","sales","report","email","monitor"],
                        help="Run a specific task non-interactively")
    parser.add_argument("--schedule", action="store_true", help="Start scheduler daemon")
    parser.add_argument("--batch", metavar="CONFIG", help="Run batch jobs from JSON config")
    parser.add_argument("--config", default="config/settings.yaml", help="Path to config file")
    return parser.parse_args()


def main():
    print_banner()
    args = parse_args()
    config = Config(args.config)

    logger.info("=" * 60)
    logger.info(f"BizAutomate started at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info(f"Mode: {'batch' if args.batch else 'schedule' if args.schedule else args.task or 'interactive'}")

    try:
        if args.batch:
            runner = BatchRunner(config)
            runner.run(args.batch)
        elif args.schedule:
            run_scheduler(config)
        elif args.task:
            task_map = {
                "all":     run_all_tasks,
                "files":   run_file_processing,
                "sales":   run_data_pipeline,
                "report":  run_report_generation,
                "email":   run_email_digest,
                "monitor": run_system_monitor,
            }
            task_map[args.task](config)
        else:
            run_interactive_menu(config)
    except KeyboardInterrupt:
        print("\n\n  \033[33mInterrupted. Exiting cleanly.\033[0m\n")
        logger.info("BizAutomate interrupted by user")
    except Exception as e:
        logger.critical(f"Fatal error: {e}", exc_info=True)
        print(f"\n\033[31m  FATAL ERROR: {e}\033[0m")
        sys.exit(1)

    logger.info("BizAutomate session ended")


if __name__ == "__main__":
    main()

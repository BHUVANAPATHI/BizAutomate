# BizAutomate
### Industry-Oriented Python Automation System for Business Operations

---

## Overview

BizAutomate is a production-grade Python automation framework that eliminates
manual effort in file handling, data processing, report generation, and system
monitoring. Built entirely on the Python standard library (with optional
enhancements), it is deployable with zero external dependencies.

---

## Architecture

```
BizAutomate/
├── main.py                    # Entry point — CLI, interactive menu
├── requirements.txt
├── config/
│   ├── settings.yaml          # YAML configuration (overrides defaults)
│   └── jobs.json              # Batch job definitions
├── core/
│   ├── config.py              # Config management (YAML + env overrides)
│   ├── logger.py              # Rotating file + color console logging
│   ├── scheduler.py           # Cron-style task scheduler
│   └── batch_runner.py        # JSON-driven batch executor
├── modules/
│   ├── file_processor.py      # File scan, dedup, archive (ZIP)
│   ├── data_pipeline.py       # Ingest → Clean → Enrich → Anomaly detect
│   ├── report_generator.py    # Excel (.xlsx) + HTML reports with charts
│   ├── email_digest.py        # Daily operations digest (HTML)
│   └── system_monitor.py      # CPU/memory/disk health + alerting
├── tests/
│   └── test_suite.py          # 20+ unit tests (stdlib unittest)
├── data/
│   ├── input/                 # Drop files here for processing
│   ├── output/                # Processed output files
│   └── archive/               # ZIP archives of old files
├── reports/                   # Generated Excel, HTML, JSON reports
└── logs/
    ├── bizautomate.log        # Main rotating log (30-day retention)
    └── errors.log             # Error-only log (5MB rolling)
```

---

## Quick Start

```bash
# 1. Clone / unzip the project
cd BizAutomate

# 2. Install optional dependencies (core works without them)
pip install -r requirements.txt

# 3. Run interactive mode
python main.py

# 4. Run a specific task
python main.py --task all       # Full pipeline
python main.py --task files     # File processing only
python main.py --task sales     # Data pipeline
python main.py --task report    # Report generation
python main.py --task monitor   # System health check

# 5. Batch mode (from JSON config)
python main.py --batch config/jobs.json

# 6. Scheduler daemon
python main.py --schedule

# 7. Run test suite
python tests/test_suite.py
```

---

## Modules

### 1. File Processor (`modules/file_processor.py`)
- Recursively scans `data/input/` for configured extensions
- SHA-256 content-based deduplication (removes byte-identical files)
- Timestamps and copies valid files to `data/output/`
- ZIP-archives output files older than N days → `data/archive/`
- Generates a CSV catalog of every file action

### 2. Data Pipeline (`modules/data_pipeline.py`)
**5-stage pipeline:**
1. **Ingest** — Load CSV and JSON files
2. **Clean** — Type coercion, missing value imputation (mean/median)
3. **Enrich** — Derive KPIs: gross margin, profit, revenue-per-unit, delta%
4. **Detect** — Z-score anomaly detection on all numeric columns
5. **Export** — Timestamped CSV output + anomaly report

### 3. Report Generator (`modules/report_generator.py`)
- **Excel (.xlsx)** — KPI dashboard, formatted data sheet, product summary,
  bar chart (requires `openpyxl`; falls back to CSV)
- **HTML** — Self-contained report with Chart.js bar and line charts,
  KPI cards, and top-transactions table. Opens in any browser.

### 4. Email Digest (`modules/email_digest.py`)
- Aggregates recent report events and error log entries
- Produces a styled HTML digest file for forwarding via SMTP

### 5. System Monitor (`modules/system_monitor.py`)
- Collects CPU, memory, and disk metrics (uses `psutil` if installed,
  falls back to `/proc` on Linux)
- Threshold alerting with configurable limits
- JSON health report per run

---

## Configuration

Settings are loaded in priority order:
1. **Environment variables** — `BIZAUTOMATE_SECTION__KEY=value`
2. **`config/settings.yaml`**
3. **Built-in defaults** (no file needed)

```bash
# Example env override:
export BIZAUTOMATE_REPORTS__COMPANY_NAME="My Company"
export BIZAUTOMATE_DATA_PIPELINE__ANOMALY_THRESHOLD=3.0
```

---

## Logging

| File | Content | Retention |
|---|---|---|
| `logs/bizautomate.log` | All levels (DEBUG+) | 30 days (daily rotation) |
| `logs/errors.log` | ERROR + CRITICAL only | 5 MB rolling |

All module loggers inherit from `bizautomate.*` and emit color-coded
output to the console (INFO+) and full detail to file (DEBUG+).

---

## Testing

```bash
# Run all 20+ unit tests
python tests/test_suite.py

# With pytest (optional)
pip install pytest
pytest tests/ -v
```

Test coverage includes config, file processor, data pipeline,
report generator, and system monitor.

---

## Scheduling

The built-in scheduler uses Python `threading` — no cron or external
dependency required.

| Job | Default Interval |
|---|---|
| File Processor | Every 6 hours |
| Data Pipeline | Every 1 hour |
| Report Generator | Every 24 hours |
| System Monitor | Every 30 minutes |

For production deployment, wrap `python main.py --schedule` in a
systemd service or Docker container.

---

## Industry Relevance

This project demonstrates skills directly relevant to:
- **Python Developer** — clean OOP, stdlib mastery, type hints, logging
- **Automation Engineer** — pipeline design, scheduling, error handling
- **Software Engineer** — modular architecture, config management, testing
- **Data Engineer** — ETL pipeline, anomaly detection, KPI computation

---

## Requirements

- Python 3.10+
- `openpyxl` (optional) — Excel report generation
- `psutil` (optional) — Enhanced system metrics
- `PyYAML` (optional) — YAML config file support

---

*BizAutomate v1.0 — Built for job-ready Python portfolio demonstration*

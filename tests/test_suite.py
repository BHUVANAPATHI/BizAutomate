"""
tests/test_suite.py
━━━━━━━━━━━━━━━━━━━
Automated test suite for BizAutomate.

Run:  python tests/test_suite.py
      python -m pytest tests/ -v  (if pytest installed)
"""

import sys
import os
import tempfile
import csv
import json
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.config import Config
from core.logger import get_logger

logger = get_logger("test_suite")


class TestConfig(unittest.TestCase):
    """Tests for configuration management."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.config = Config.__new__(Config)
        self.config._data = Config._deep_copy(Config.DEFAULTS)
        # Override paths to use temp dir
        for k in self.config._data["paths"]:
            path = Path(self.tmpdir) / k
            path.mkdir(parents=True, exist_ok=True)
            self.config._data["paths"][k] = str(path)

    def test_default_values(self):
        batch_size = self.config.get("data_pipeline", "batch_size")
        self.assertEqual(batch_size, 1000)

    def test_get_missing_key_returns_default(self):
        result = self.config.get("nonexistent", "key", default="fallback")
        self.assertEqual(result, "fallback")

    def test_paths_accessible(self):
        paths = self.config.paths
        self.assertIn("data_input", paths)
        self.assertIn("data_output", paths)
        self.assertIn("reports", paths)

    def test_env_override(self):
        with patch.dict(os.environ, {"BIZAUTOMATE_DATA_PIPELINE__BATCH_SIZE": "500"}):
            self.config._apply_env_overrides()
            self.assertEqual(self.config.get("data_pipeline", "batch_size"), "500")


class TestFileProcessor(unittest.TestCase):
    """Tests for file processing module."""

    def setUp(self):
        self.config = self._make_config()

    def _make_config(self):
        tmpdir = tempfile.mkdtemp()
        config = Config.__new__(Config)
        config._data = Config._deep_copy(Config.DEFAULTS)
        for k in ("data_input", "data_output", "archive", "reports", "logs"):
            path = Path(tmpdir) / k
            path.mkdir(parents=True, exist_ok=True)
            config._data["paths"][k] = str(path)
        return config

    def test_run_returns_expected_keys(self):
        from modules.file_processor import FileProcessor
        processor = FileProcessor(self.config)
        result = processor.run()
        self.assertIn("processed", result)
        self.assertIn("archived", result)
        self.assertIn("duplicates_removed", result)

    def test_sha256_consistency(self):
        from modules.file_processor import FileProcessor
        p = Path(tempfile.mktemp())
        p.write_text("hello world")
        h1 = FileProcessor._sha256(p)
        h2 = FileProcessor._sha256(p)
        self.assertEqual(h1, h2)
        p.unlink()

    def test_deduplication_removes_copies(self):
        from modules.file_processor import FileProcessor
        processor = FileProcessor(self.config)
        # Create a genuine duplicate
        content = "same content"
        f1 = Path(self.config.paths["data_input"]) / "original.txt"
        f2 = Path(self.config.paths["data_input"]) / "copy.txt"
        f1.write_text(content)
        f2.write_text(content)
        result = processor.run()
        self.assertGreaterEqual(result["duplicates_removed"], 1)

    def test_unique_path_no_collision(self):
        from modules.file_processor import FileProcessor
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "file.txt"
            p.write_text("x")
            unique = FileProcessor._unique_path(p)
            self.assertNotEqual(unique, p)
            self.assertFalse(unique.exists())


class TestDataPipeline(unittest.TestCase):
    """Tests for data processing pipeline."""

    def setUp(self):
        self.config = self._make_config()

    def _make_config(self):
        tmpdir = tempfile.mkdtemp()
        config = Config.__new__(Config)
        config._data = Config._deep_copy(Config.DEFAULTS)
        for k in ("data_input", "data_output", "archive", "reports", "logs"):
            path = Path(tmpdir) / k
            path.mkdir(parents=True, exist_ok=True)
            config._data["paths"][k] = str(path)
        return config

    def test_run_returns_expected_keys(self):
        from modules.data_pipeline import DataPipeline
        pipeline = DataPipeline(self.config)
        result = pipeline.run()
        self.assertIn("records_processed", result)
        self.assertIn("anomalies", result)
        self.assertIn("kpis", result)

    def test_coerce_numeric(self):
        from modules.data_pipeline import DataPipeline
        dp = DataPipeline(self.config)
        self.assertEqual(dp._coerce("revenue", "1234.5"), 1234.5)
        self.assertEqual(dp._coerce("revenue", "1,234.50"), 1234.50)
        self.assertIsNone(dp._coerce("revenue", ""))
        self.assertIsNone(dp._coerce("revenue", "N/A"))

    def test_anomaly_detection(self):
        from modules.data_pipeline import DataPipeline
        dp = DataPipeline(self.config)
        records = [{"revenue": float(i * 10)} for i in range(1, 20)]
        records.append({"revenue": 9999.0})  # Obvious outlier
        anomalies = dp._detect_anomalies(records)
        self.assertGreater(len(anomalies), 0)

    def test_kpi_computation(self):
        from modules.data_pipeline import DataPipeline
        dp = DataPipeline(self.config)
        records = [
            {"revenue": 100.0, "profit": 30.0},
            {"revenue": 200.0, "profit": 60.0},
        ]
        kpis = dp._compute_kpis(records)
        self.assertEqual(kpis["total_revenue"], 300.0)
        self.assertEqual(kpis["total_profit"], 90.0)
        self.assertEqual(kpis["record_count"], 2)

    def test_pipeline_with_custom_csv(self):
        from modules.data_pipeline import DataPipeline
        csv_path = Path(self.config.paths["data_input"]) / "test_sales.csv"
        csv_path.write_text(
            "date,product,quantity,revenue,cost\n"
            "2024-01-01,Widget,10,500.0,200.0\n"
            "2024-01-02,Gadget,5,300.0,150.0\n"
        )
        dp = DataPipeline(self.config)
        result = dp.run()
        self.assertGreaterEqual(result["records_processed"], 2)


class TestReportGenerator(unittest.TestCase):
    """Tests for report generation."""

    def setUp(self):
        self.config = self._make_config()
        self._seed_pipeline_output()

    def _make_config(self):
        tmpdir = tempfile.mkdtemp()
        config = Config.__new__(Config)
        config._data = Config._deep_copy(Config.DEFAULTS)
        for k in ("data_input", "data_output", "archive", "reports", "logs"):
            path = Path(tmpdir) / k
            path.mkdir(parents=True, exist_ok=True)
            config._data["paths"][k] = str(path)
        return config

    def _seed_pipeline_output(self):
        path = Path(self.config.paths["data_output"]) / "pipeline_output_test.csv"
        rows = [
            {"date": "2024-01-01", "product": "Widget A", "quantity": 10,
             "revenue": 500.0, "cost": 200.0, "profit": 300.0, "gross_margin_pct": 60.0}
        ]
        with open(path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)

    def test_html_report_generated(self):
        from modules.report_generator import ReportGenerator
        gen = ReportGenerator(self.config)
        result = gen.run()
        self.assertIn("html_path", result)
        self.assertTrue(Path(result["html_path"]).exists())

    def test_html_contains_company_name(self):
        from modules.report_generator import ReportGenerator
        gen = ReportGenerator(self.config)
        result = gen.run()
        html = Path(result["html_path"]).read_text()
        self.assertIn("Acme Corporation", html)


class TestSystemMonitor(unittest.TestCase):
    """Tests for system monitoring."""

    def setUp(self):
        self.config = self._make_config()

    def _make_config(self):
        tmpdir = tempfile.mkdtemp()
        config = Config.__new__(Config)
        config._data = Config._deep_copy(Config.DEFAULTS)
        for k in ("data_input", "data_output", "archive", "reports", "logs"):
            path = Path(tmpdir) / k
            path.mkdir(parents=True, exist_ok=True)
            config._data["paths"][k] = str(path)
        return config

    def test_run_returns_metrics(self):
        from modules.system_monitor import SystemMonitor
        monitor = SystemMonitor(self.config)
        result = monitor.run()
        self.assertIn("cpu_percent", result)
        self.assertIn("memory_percent", result)
        self.assertIn("disk_percent", result)
        self.assertIn("report_path", result)

    def test_cpu_percent_in_range(self):
        from modules.system_monitor import SystemMonitor
        monitor = SystemMonitor(self.config)
        result = monitor.run()
        self.assertGreaterEqual(result["cpu_percent"], 0)
        self.assertLessEqual(result["cpu_percent"], 100)

    def test_alert_triggered_at_threshold(self):
        from modules.system_monitor import SystemMonitor
        monitor = SystemMonitor(self.config)
        metrics = {
            "cpu":    {"percent": 95.0},
            "memory": {"percent": 30.0},
            "disk":   {"percent": 40.0},
        }
        alerts = monitor._evaluate_thresholds(metrics)
        self.assertTrue(any("CPU" in a for a in alerts))


# ── Test Runner ────────────────────────────────────────────────

def run_tests():
    """Run all tests with detailed output."""
    print("\n\033[36m━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    print("  BizAutomate Test Suite")
    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\033[0m\n")

    loader = unittest.TestLoader()
    suite  = unittest.TestSuite()

    test_classes = [
        TestConfig,
        TestFileProcessor,
        TestDataPipeline,
        TestReportGenerator,
        TestSystemMonitor,
    ]
    for cls in test_classes:
        suite.addTests(loader.loadTestsFromTestCase(cls))

    runner = unittest.TextTestRunner(verbosity=2, stream=sys.stdout)
    result = runner.run(suite)

    print("\n\033[36m━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    total   = result.testsRun
    passed  = total - len(result.failures) - len(result.errors)
    color   = "\033[32m" if result.wasSuccessful() else "\033[31m"
    print(f"  {color}Result: {passed}/{total} tests passed\033[0m")
    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\033[0m\n")

    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(run_tests())

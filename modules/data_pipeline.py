"""
modules/data_pipeline.py
━━━━━━━━━━━━━━━━━━━━━━━━
Business data ingestion, cleaning, transformation, and anomaly detection.

Pipeline stages:
  1. Ingest  — load CSV/JSON files from input directory
  2. Clean   — handle missing values, normalize types, remove junk rows
  3. Enrich  — calculate derived KPIs (margins, growth rates, rolling averages)
  4. Detect  — statistical anomaly detection (Z-score based)
  5. Export  — write cleaned + enriched data to output CSV
"""

import csv
import json
import math
import statistics
from pathlib import Path
from datetime import datetime
from typing import Any
from core.logger import get_logger, log_timing

logger = get_logger("data_pipeline")


class DataPipeline:
    """Processes raw business data through a multi-stage pipeline."""

    def __init__(self, config):
        self.config     = config
        self.input_dir  = Path(config.paths["data_input"])
        self.output_dir = Path(config.paths["data_output"])
        self.dp_cfg     = config.get("data_pipeline")

    @log_timing()
    def run(self, source: str = None) -> dict:
        """
        Run the full data pipeline.

        Args:
            source: Optional specific input file path.

        Returns:
            dict with records_processed, anomalies, output_file, kpis
        """
        self._seed_demo_data()

        # Stage 1: Ingest
        raw_records = self._ingest(source)
        if not raw_records:
            logger.warning("No records to process")
            return {"records_processed": 0, "anomalies": 0, "output_file": "", "kpis": {}}

        logger.info(f"Ingested {len(raw_records)} raw records")

        # Stage 2: Clean
        clean_records = self._clean(raw_records)
        logger.info(f"Cleaned: {len(clean_records)} valid records")

        # Stage 3: Enrich
        enriched = self._enrich(clean_records)
        logger.info("Enrichment complete")

        # Stage 4: Anomaly detection
        anomalies = self._detect_anomalies(enriched)
        logger.info(f"Anomalies detected: {len(anomalies)}")

        # Stage 5: Export
        output_file = self._export(enriched)
        anomaly_file = self._export_anomalies(anomalies) if anomalies else ""

        # Stage 6: Compute KPIs
        kpis = self._compute_kpis(enriched)

        stats = {
            "records_processed": len(enriched),
            "anomalies": len(anomalies),
            "output_file": str(output_file),
            "anomaly_file": anomaly_file,
            "kpis": kpis,
        }
        logger.info(f"Pipeline complete: {stats}")
        return stats

    # ── Stage 1: Ingest ────────────────────────────────────────

    def _ingest(self, source: str = None) -> list[dict]:
        """Load records from CSV or JSON files."""
        records = []
        if source:
            files = [Path(source)]
        else:
            files = list(self.input_dir.glob("*.csv")) + list(self.input_dir.glob("*.json"))

        for fpath in files:
            try:
                if fpath.suffix == ".csv":
                    records.extend(self._read_csv(fpath))
                elif fpath.suffix == ".json":
                    records.extend(self._read_json(fpath))
            except Exception as e:
                logger.error(f"Ingest error ({fpath.name}): {e}")

        return records

    def _read_csv(self, path: Path) -> list[dict]:
        rows = []
        with open(path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                row["_source"] = path.name
                rows.append(row)
        logger.debug(f"CSV loaded: {path.name} ({len(rows)} rows)")
        return rows

    def _read_json(self, path: Path) -> list[dict]:
        data = json.loads(path.read_text())
        if isinstance(data, list):
            rows = data
        elif isinstance(data, dict):
            rows = data.get("records", data.get("data", data.get("items", [data])))
        else:
            rows = []
        for r in rows:
            if isinstance(r, dict):
                r["_source"] = path.name
        logger.debug(f"JSON loaded: {path.name} ({len(rows)} records)")
        return rows

    # ── Stage 2: Clean ─────────────────────────────────────────

    def _clean(self, records: list[dict]) -> list[dict]:
        """Normalize, coerce types, and handle missing values."""
        strategy = self.dp_cfg.get("missing_value_strategy", "mean")
        cleaned = []

        for row in records:
            clean = {}
            for k, v in row.items():
                if k.startswith("_"):
                    clean[k] = v
                    continue
                clean[k] = self._coerce(k, v)
            if self._is_valid_row(clean):
                cleaned.append(clean)

        if strategy in ("mean", "median"):
            self._impute(cleaned, strategy)

        return cleaned

    def _coerce(self, key: str, value: Any) -> Any:
        """Attempt numeric/date coercion."""
        if value in (None, "", "NULL", "N/A", "nan"):
            return None
        # Try float
        try:
            return float(str(value).replace(",", ""))
        except ValueError:
            pass
        # Try date
        for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y"):
            try:
                return datetime.strptime(str(value), fmt).strftime("%Y-%m-%d")
            except ValueError:
                pass
        return str(value).strip()

    def _is_valid_row(self, row: dict) -> bool:
        """Reject completely empty rows."""
        values = [v for k, v in row.items() if not k.startswith("_")]
        return any(v is not None for v in values)

    def _impute(self, records: list[dict], strategy: str):
        """Fill None numeric values with column mean or median."""
        columns: dict[str, list[float]] = {}
        for row in records:
            for k, v in row.items():
                if isinstance(v, float):
                    columns.setdefault(k, []).append(v)

        fill_values = {}
        for col, vals in columns.items():
            if strategy == "mean":
                fill_values[col] = statistics.mean(vals)
            else:
                fill_values[col] = statistics.median(vals)

        for row in records:
            for k in fill_values:
                if row.get(k) is None:
                    row[k] = fill_values[k]

    # ── Stage 3: Enrich ────────────────────────────────────────

    def _enrich(self, records: list[dict]) -> list[dict]:
        """Add derived KPI columns."""
        for i, row in enumerate(records):
            revenue  = row.get("revenue")
            cost     = row.get("cost")
            quantity = row.get("quantity")

            if isinstance(revenue, float) and isinstance(cost, float) and cost > 0:
                row["gross_margin_pct"] = round((revenue - cost) / revenue * 100, 2)
                row["profit"] = round(revenue - cost, 2)

            if isinstance(revenue, float) and isinstance(quantity, float) and quantity > 0:
                row["revenue_per_unit"] = round(revenue / quantity, 2)

            # Period-over-period delta
            if i > 0:
                prev_rev = records[i - 1].get("revenue")
                if isinstance(revenue, float) and isinstance(prev_rev, float) and prev_rev > 0:
                    row["revenue_delta_pct"] = round((revenue - prev_rev) / prev_rev * 100, 2)

            row["_processed_at"] = datetime.now().isoformat()

        return records

    # ── Stage 4: Anomaly Detection ─────────────────────────────

    def _detect_anomalies(self, records: list[dict]) -> list[dict]:
        """Z-score anomaly detection on numeric columns."""
        threshold = self.dp_cfg.get("anomaly_threshold", 2.5)
        anomalies = []

        # Find numeric columns
        num_cols = [
            k for k in (records[0].keys() if records else [])
            if not k.startswith("_") and isinstance(records[0].get(k), float)
        ]

        for col in num_cols:
            values = [r[col] for r in records if isinstance(r.get(col), float)]
            if len(values) < 3:
                continue
            mean = statistics.mean(values)
            try:
                std = statistics.stdev(values)
            except statistics.StatisticsError:
                continue
            if std == 0:
                continue

            for i, row in enumerate(records):
                val = row.get(col)
                if not isinstance(val, float):
                    continue
                z = abs(val - mean) / std
                if z > threshold:
                    anomalies.append({
                        "row_index": i,
                        "column":    col,
                        "value":     val,
                        "z_score":   round(z, 3),
                        "mean":      round(mean, 3),
                        "std":       round(std, 3),
                        "source":    row.get("_source", ""),
                    })
                    logger.debug(f"Anomaly: col={col}, val={val}, z={z:.2f}")

        return anomalies

    # ── Stage 5: Export ────────────────────────────────────────

    def _export(self, records: list[dict]) -> Path:
        """Write enriched records to timestamped CSV."""
        if not records:
            return Path()
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = self.output_dir / f"pipeline_output_{ts}.csv"

        all_keys = list(dict.fromkeys(
            k for row in records for k in row if not k.startswith("_")
        ))
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=all_keys, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(records)

        logger.info(f"Pipeline output written: {path}")
        return path

    def _export_anomalies(self, anomalies: list[dict]) -> str:
        """Write anomaly report to CSV."""
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = Path(self.config.paths["reports"]) / f"anomalies_{ts}.csv"
        path.parent.mkdir(exist_ok=True)
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=anomalies[0].keys())
            writer.writeheader()
            writer.writerows(anomalies)
        logger.info(f"Anomaly report: {path}")
        return str(path)

    # ── Stage 6: KPIs ──────────────────────────────────────────

    def _compute_kpis(self, records: list[dict]) -> dict:
        """Summarize key performance indicators."""
        revenues = [r["revenue"] for r in records if isinstance(r.get("revenue"), float)]
        profits  = [r.get("profit", 0) for r in records if isinstance(r.get("profit"), float)]

        return {
            "total_revenue":  round(sum(revenues), 2),
            "avg_revenue":    round(statistics.mean(revenues), 2) if revenues else 0,
            "total_profit":   round(sum(profits), 2),
            "record_count":   len(records),
            "max_revenue":    round(max(revenues), 2) if revenues else 0,
            "min_revenue":    round(min(revenues), 2) if revenues else 0,
        }

    # ── Demo Data ──────────────────────────────────────────────

    def _seed_demo_data(self):
        """Generate realistic demo sales data if input is empty."""
        import random
        random.seed(42)
        products = ["Widget A", "Widget B", "Gadget Pro", "Service Pack", "Enterprise License"]
        path = self.input_dir / "sales_data.csv"
        if path.exists():
            return

        rows = ["date,product,quantity,revenue,cost"]
        base_date = datetime(2024, 1, 1)
        for i in range(90):
            date = (base_date.replace(day=1) if i == 0
                    else datetime(2024, 1 + i // 30, (i % 30) + 1)
                    if (i % 30) + 1 <= 28 else datetime(2024, 1 + i // 30, 28))
            product  = random.choice(products)
            qty      = random.randint(10, 500)
            revenue  = round(qty * random.uniform(10, 200), 2)
            cost     = round(revenue * random.uniform(0.3, 0.7), 2)
            # Inject occasional anomaly
            if random.random() < 0.05:
                revenue *= 10
            rows.append(f"{date.strftime('%Y-%m-%d')},{product},{qty},{revenue},{cost}")

        path.write_text("\n".join(rows))
        logger.debug("Demo sales data seeded")

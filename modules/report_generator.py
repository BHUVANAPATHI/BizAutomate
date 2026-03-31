"""
modules/report_generator.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━
Automated business report generation.

Outputs:
  - Excel (.xlsx)  — formatted workbook with charts, KPI dashboard
  - HTML           — self-contained interactive report with charts

No external charting library required — uses pure HTML/CSS for HTML report
and openpyxl for Excel (falls back to CSV if not installed).
"""

import csv
import json
import statistics
import os
from pathlib import Path
from datetime import datetime
from collections import defaultdict
from core.logger import get_logger, log_timing

logger = get_logger("report_generator")


class ReportGenerator:
    """Reads pipeline output and generates formatted business reports."""

    def __init__(self, config):
        self.config      = config
        self.output_dir  = Path(config.paths["data_output"])
        self.report_dir  = Path(config.paths["reports"])
        self.report_dir.mkdir(exist_ok=True)
        self.rpt_cfg     = config.get("reports")
        self.company     = self.rpt_cfg.get("company_name", "Acme Corporation")

    @log_timing()
    def run(self) -> dict:
        """Generate all configured report formats."""
        data = self._load_latest_pipeline_output()

        if not data:
            logger.warning("No pipeline data found — running pipeline first")
            from modules.data_pipeline import DataPipeline
            DataPipeline(self.config).run()
            data = self._load_latest_pipeline_output()

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        kpis    = self._compute_kpis(data)
        by_prod = self._group_by_product(data)
        by_date = self._group_by_date(data)

        results = {"excel_path": "", "html_path": ""}

        # Excel report
        excel_path = self.report_dir / f"business_report_{ts}.xlsx"
        try:
            self._generate_excel(excel_path, data, kpis, by_prod)
            results["excel_path"] = str(excel_path)
        except Exception as e:
            logger.warning(f"Excel generation failed ({e}), writing CSV instead")
            csv_path = excel_path.with_suffix(".csv")
            self._write_csv_fallback(csv_path, data)
            results["excel_path"] = str(csv_path)

        # HTML report
        html_path = self.report_dir / f"business_report_{ts}.html"
        self._generate_html(html_path, data, kpis, by_prod, by_date)
        results["html_path"] = str(html_path)

        logger.info(f"Reports generated: excel={results['excel_path']}, html={results['html_path']}")
        return results

    # ── Data Loading ───────────────────────────────────────────

    def _load_latest_pipeline_output(self) -> list[dict]:
        """Load the most recent pipeline output CSV."""
        files = sorted(self.output_dir.glob("pipeline_output_*.csv"), reverse=True)
        if not files:
            return []
        path = files[0]
        rows = []
        with open(path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                converted = {}
                for k, v in row.items():
                    try:
                        converted[k] = float(v)
                    except (ValueError, TypeError):
                        converted[k] = v
                rows.append(converted)
        logger.debug(f"Loaded {len(rows)} records from {path.name}")
        return rows

    # ── Aggregations ───────────────────────────────────────────

    def _compute_kpis(self, data: list[dict]) -> dict:
        revenues = [r["revenue"] for r in data if isinstance(r.get("revenue"), float)]
        profits  = [r.get("profit", 0) for r in data if isinstance(r.get("profit"), (int, float))]
        margins  = [r.get("gross_margin_pct", 0) for r in data if isinstance(r.get("gross_margin_pct"), float)]
        return {
            "total_revenue":   round(sum(revenues), 2),
            "total_profit":    round(sum(profits), 2),
            "avg_margin_pct":  round(statistics.mean(margins), 1) if margins else 0,
            "record_count":    len(data),
            "avg_revenue":     round(statistics.mean(revenues), 2) if revenues else 0,
            "revenue_stdev":   round(statistics.stdev(revenues), 2) if len(revenues) > 1 else 0,
        }

    def _group_by_product(self, data: list[dict]) -> dict:
        groups = defaultdict(lambda: {"revenue": 0, "profit": 0, "count": 0})
        for r in data:
            prod = str(r.get("product", "Unknown"))
            groups[prod]["revenue"] += r.get("revenue", 0) or 0
            groups[prod]["profit"]  += r.get("profit", 0) or 0
            groups[prod]["count"]   += 1
        return dict(groups)

    def _group_by_date(self, data: list[dict]) -> dict:
        groups = defaultdict(float)
        for r in data:
            date = str(r.get("date", ""))[:7]  # YYYY-MM
            groups[date] += r.get("revenue", 0) or 0
        return dict(sorted(groups.items()))

    # ── Excel Generation ───────────────────────────────────────

    def _generate_excel(self, path: Path, data, kpis, by_prod):
        import openpyxl
        from openpyxl.styles import (Font, PatternFill, Alignment, Border, Side)
        from openpyxl.utils import get_column_letter
        from openpyxl.chart import BarChart, Reference

        wb = openpyxl.Workbook()

        # ── KPI Dashboard sheet ──
        ws_kpi = wb.active
        ws_kpi.title = "KPI Dashboard"
        ws_kpi.sheet_view.showGridLines = False

        # Header
        ws_kpi.merge_cells("A1:F1")
        header = ws_kpi["A1"]
        header.value = f"{self.company} — Business Report {datetime.now().strftime('%B %Y')}"
        header.font      = Font(name="Calibri", size=16, bold=True, color="FFFFFF")
        header.fill      = PatternFill("solid", fgColor="1E3A5F")
        header.alignment = Alignment(horizontal="center", vertical="center")
        ws_kpi.row_dimensions[1].height = 40

        # KPI boxes
        kpi_items = [
            ("Total Revenue",  f"${kpis['total_revenue']:,.2f}"),
            ("Total Profit",   f"${kpis['total_profit']:,.2f}"),
            ("Avg Margin",     f"{kpis['avg_margin_pct']}%"),
            ("Records",        str(kpis['record_count'])),
            ("Avg Revenue",    f"${kpis['avg_revenue']:,.2f}"),
        ]
        accent = PatternFill("solid", fgColor="2E86AB")
        label_font = Font(name="Calibri", size=10, color="AAAAAA")
        value_font = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
        thin_border = Border(
            left=Side(style="thin", color="1E3A5F"),
            right=Side(style="thin", color="1E3A5F"),
            top=Side(style="thin", color="1E3A5F"),
            bottom=Side(style="thin", color="1E3A5F"),
        )

        for col_i, (label, value) in enumerate(kpi_items, 1):
            lbl_cell = ws_kpi.cell(row=3, column=col_i, value=label)
            val_cell = ws_kpi.cell(row=4, column=col_i, value=value)
            lbl_cell.font = label_font
            val_cell.font = value_font
            val_cell.fill = accent
            val_cell.alignment = Alignment(horizontal="center")
            val_cell.border = thin_border
            ws_kpi.column_dimensions[get_column_letter(col_i)].width = 20
        ws_kpi.row_dimensions[4].height = 35

        # ── Data Sheet ──
        ws_data = wb.create_sheet("Raw Data")
        if data:
            headers = [k for k in data[0].keys() if not k.startswith("_")]
            for col_i, h in enumerate(headers, 1):
                cell = ws_data.cell(row=1, column=col_i, value=h.replace("_", " ").title())
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="1E3A5F")
                cell.alignment = Alignment(horizontal="center")

            for row_i, row in enumerate(data, 2):
                for col_i, h in enumerate(headers, 1):
                    ws_data.cell(row=row_i, column=col_i, value=row.get(h))
                    if row_i % 2 == 0:
                        ws_data.cell(row=row_i, column=col_i).fill = PatternFill("solid", fgColor="F0F4F8")

        # ── Product Summary Sheet ──
        ws_prod = wb.create_sheet("By Product")
        ws_prod.cell(row=1, column=1, value="Product").font = Font(bold=True)
        ws_prod.cell(row=1, column=2, value="Revenue").font = Font(bold=True)
        ws_prod.cell(row=1, column=3, value="Profit").font = Font(bold=True)
        ws_prod.cell(row=1, column=4, value="Transactions").font = Font(bold=True)
        for i, (prod, vals) in enumerate(by_prod.items(), 2):
            ws_prod.cell(row=i, column=1, value=prod)
            ws_prod.cell(row=i, column=2, value=round(vals["revenue"], 2))
            ws_prod.cell(row=i, column=3, value=round(vals["profit"], 2))
            ws_prod.cell(row=i, column=4, value=vals["count"])

        # Bar chart
        if len(by_prod) > 1:
            chart = BarChart()
            chart.title = "Revenue by Product"
            chart.style = 10
            chart.y_axis.title = "Revenue ($)"
            chart.x_axis.title = "Product"
            n = len(by_prod)
            data_ref  = Reference(ws_prod, min_col=2, min_row=1, max_row=n + 1)
            cats_ref  = Reference(ws_prod, min_col=1, min_row=2, max_row=n + 1)
            chart.add_data(data_ref, titles_from_data=True)
            chart.set_categories(cats_ref)
            chart.shape = 4
            ws_prod.add_chart(chart, "F2")

        wb.save(path)
        logger.info(f"Excel report saved: {path}")

    def _write_csv_fallback(self, path: Path, data: list[dict]):
        if not data:
            return
        headers = [k for k in data[0].keys() if not k.startswith("_")]
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=headers, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(data)

    # ── HTML Generation ────────────────────────────────────────

    def _generate_html(self, path: Path, data, kpis, by_prod, by_date):
        """Generate a self-contained HTML report with inline charts."""
        now = datetime.now().strftime("%B %d, %Y %H:%M")

        # Prepare chart data
        prod_labels = json.dumps(list(by_prod.keys()))
        prod_revenues = json.dumps([round(v["revenue"], 2) for v in by_prod.values()])
        prod_profits  = json.dumps([round(v["profit"], 2) for v in by_prod.values()])
        date_labels   = json.dumps(list(by_date.keys()))
        date_revenues = json.dumps([round(v, 2) for v in by_date.values()])

        # Top 10 records for table
        top_rows = sorted(data, key=lambda r: r.get("revenue", 0) or 0, reverse=True)[:10]
        rows_html = ""
        for r in top_rows:
            rows_html += f"""
            <tr>
                <td>{r.get('date','')}</td>
                <td>{r.get('product','')}</td>
                <td class="num">{r.get('quantity','')}</td>
                <td class="num">${(r.get('revenue') or 0):,.2f}</td>
                <td class="num">${(r.get('profit') or 0):,.2f}</td>
                <td class="num">{(r.get('gross_margin_pct') or 0):.1f}%</td>
            </tr>"""

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{self.company} — Business Report</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<style>
  :root {{
    --primary: #1E3A5F; --accent: #2E86AB; --success: #27AE60;
    --warning: #F39C12; --bg: #F5F7FA; --card: #FFFFFF;
    --text: #2C3E50; --muted: #7F8C8D; --border: #E8EDF3;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: 'Segoe UI', system-ui, sans-serif; background: var(--bg);
          color: var(--text); min-height: 100vh; }}
  .header {{ background: linear-gradient(135deg, var(--primary) 0%, #2E5090 100%);
             color: white; padding: 32px 48px; }}
  .header h1 {{ font-size: 1.8rem; font-weight: 700; letter-spacing: -0.5px; }}
  .header p  {{ color: rgba(255,255,255,.65); font-size: .9rem; margin-top: 4px; }}
  .container {{ max-width: 1200px; margin: 0 auto; padding: 32px 24px; }}
  .kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px,1fr));
               gap: 16px; margin-bottom: 32px; }}
  .kpi-card {{ background: var(--card); border-radius: 12px; padding: 20px;
               border: 1px solid var(--border); box-shadow: 0 2px 8px rgba(0,0,0,.06); }}
  .kpi-card .label {{ font-size: .75rem; text-transform: uppercase; letter-spacing: 1px;
                      color: var(--muted); margin-bottom: 8px; }}
  .kpi-card .value {{ font-size: 1.6rem; font-weight: 700; color: var(--primary); }}
  .kpi-card .sub   {{ font-size: .75rem; color: var(--muted); margin-top: 4px; }}
  .charts-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 24px; margin-bottom: 32px; }}
  .chart-card  {{ background: var(--card); border-radius: 12px; padding: 24px;
                  border: 1px solid var(--border); box-shadow: 0 2px 8px rgba(0,0,0,.06); }}
  .chart-card h3 {{ font-size: .95rem; font-weight: 600; margin-bottom: 16px; color: var(--primary); }}
  .table-section {{ background: var(--card); border-radius: 12px; padding: 24px;
                    border: 1px solid var(--border); box-shadow: 0 2px 8px rgba(0,0,0,.06); }}
  .table-section h3 {{ margin-bottom: 16px; color: var(--primary); }}
  table {{ width: 100%; border-collapse: collapse; font-size: .875rem; }}
  th {{ background: var(--primary); color: white; padding: 10px 14px;
        text-align: left; font-weight: 600; }}
  td {{ padding: 10px 14px; border-bottom: 1px solid var(--border); }}
  tr:last-child td {{ border-bottom: none; }}
  tr:nth-child(even) {{ background: #F8FAFC; }}
  .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  .footer {{ text-align: center; padding: 24px; color: var(--muted); font-size: .8rem; }}
  @media(max-width:768px) {{ .charts-grid {{ grid-template-columns: 1fr; }} }}
</style>
</head>
<body>
<div class="header">
  <h1>📊 {self.company} — Business Intelligence Report</h1>
  <p>Generated: {now} &nbsp;|&nbsp; {kpis['record_count']:,} records analyzed</p>
</div>

<div class="container">
  <!-- KPI Cards -->
  <div class="kpi-grid">
    <div class="kpi-card">
      <div class="label">Total Revenue</div>
      <div class="value">${kpis['total_revenue']:,.0f}</div>
      <div class="sub">All periods combined</div>
    </div>
    <div class="kpi-card">
      <div class="label">Total Profit</div>
      <div class="value">${kpis['total_profit']:,.0f}</div>
      <div class="sub">After direct costs</div>
    </div>
    <div class="kpi-card">
      <div class="label">Avg Gross Margin</div>
      <div class="value">{kpis['avg_margin_pct']}%</div>
      <div class="sub">Revenue − Cost / Revenue</div>
    </div>
    <div class="kpi-card">
      <div class="label">Avg Transaction</div>
      <div class="value">${kpis['avg_revenue']:,.0f}</div>
      <div class="sub">Mean revenue per record</div>
    </div>
    <div class="kpi-card">
      <div class="label">Records</div>
      <div class="value">{kpis['record_count']:,}</div>
      <div class="sub">Processed transactions</div>
    </div>
  </div>

  <!-- Charts -->
  <div class="charts-grid">
    <div class="chart-card">
      <h3>Revenue & Profit by Product</h3>
      <canvas id="prodChart" height="280"></canvas>
    </div>
    <div class="chart-card">
      <h3>Monthly Revenue Trend</h3>
      <canvas id="trendChart" height="280"></canvas>
    </div>
  </div>

  <!-- Top Transactions Table -->
  <div class="table-section">
    <h3>Top 10 Transactions by Revenue</h3>
    <table>
      <thead>
        <tr>
          <th>Date</th><th>Product</th>
          <th class="num">Qty</th><th class="num">Revenue</th>
          <th class="num">Profit</th><th class="num">Margin</th>
        </tr>
      </thead>
      <tbody>{rows_html}</tbody>
    </table>
  </div>
</div>

<div class="footer">BizAutomate v1.0 — Generated {now}</div>

<script>
const COLORS = ['#2E86AB','#1E3A5F','#27AE60','#F39C12','#8E44AD','#E74C3C'];

// Product Chart
new Chart(document.getElementById('prodChart'), {{
  type: 'bar',
  data: {{
    labels: {prod_labels},
    datasets: [
      {{ label: 'Revenue', data: {prod_revenues},
         backgroundColor: COLORS.map(c => c + 'CC'), borderRadius: 4 }},
      {{ label: 'Profit',  data: {prod_profits},
         backgroundColor: COLORS.map(c => c + '66'), borderRadius: 4 }}
    ]
  }},
  options: {{
    responsive: true,
    plugins: {{ legend: {{ position: 'top' }} }},
    scales: {{ y: {{ beginAtZero: true,
      ticks: {{ callback: v => '$' + v.toLocaleString() }} }} }}
  }}
}});

// Trend Chart
new Chart(document.getElementById('trendChart'), {{
  type: 'line',
  data: {{
    labels: {date_labels},
    datasets: [{{
      label: 'Monthly Revenue',
      data: {date_revenues},
      borderColor: '#2E86AB',
      backgroundColor: 'rgba(46,134,171,0.15)',
      borderWidth: 2.5,
      pointRadius: 4,
      fill: true,
      tension: 0.35
    }}]
  }},
  options: {{
    responsive: true,
    plugins: {{ legend: {{ position: 'top' }} }},
    scales: {{ y: {{ beginAtZero: false,
      ticks: {{ callback: v => '$' + v.toLocaleString() }} }} }}
  }}
}});
</script>
</body>
</html>"""

        path.write_text(html, encoding="utf-8")
        logger.info(f"HTML report saved: {path}")

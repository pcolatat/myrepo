"""Step 4 (Python): assemble the R outputs into one self-contained HTML report.

Also writes output/summary.md, which the GitHub Actions workflow appends to
the job summary so the headline numbers show on the run page.
"""

import base64
import csv
import json
import os
import subprocess
from datetime import datetime, timezone
from html import escape
from pathlib import Path

OUT = Path("output")


def read_csv(name: str) -> list[dict]:
    with (OUT / name).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def img(name: str) -> str:
    b64 = base64.b64encode((OUT / name).read_bytes()).decode()
    return f'<img src="data:image/png;base64,{b64}" alt="{escape(name)}">'


def git_info() -> str:
    try:
        sha = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"],
                                      text=True).strip()
        branch = subprocess.check_output(["git", "rev-parse", "--abbrev-ref", "HEAD"],
                                         text=True).strip()
        return f"{branch} @ {sha}"
    except Exception:
        return "unknown"


def fmt(x: str, d: int = 2) -> str:
    return f"{float(x):.{d}f}"


def fmt_p(x: str) -> str:
    p = float(x)
    return "&lt;0.001" if p < 0.001 else f"{p:.3f}"


def table(headers: list[str], rows: list[list[str]], highlight=None) -> str:
    th = "".join(f"<th>{h}</th>" for h in headers)
    body = ""
    for i, r in enumerate(rows):
        cls = ' class="hl"' if highlight and highlight(i) else ""
        body += f"<tr{cls}>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>"
    return f"<table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>"


def main() -> None:
    log = json.loads(Path("data/cleaning_log.json").read_text())
    alpha = read_csv("alpha.csv")[0]
    drop = read_csv("alpha_if_deleted.csv")
    dept = read_csv("dept_means.csv")
    reg = read_csv("regression.csv")
    fitm = read_csv("model_fit.csv")[0]

    a = float(alpha["alpha"])
    a_status = "good" if a >= 0.8 else "acceptable" if a >= 0.7 else "low"
    sig_terms = [r for r in reg if r["term"] != "(Intercept)" and float(r["p"]) < 0.05]
    run_env = "GitHub Actions" if os.getenv("GITHUB_ACTIONS") else "local"
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    tiles = [
        ("Responses analyzed", f'{log["kept_responses"]}',
         f'of {log["raw_responses"]} ({log["dropped_unfinished"]} unfinished dropped)'),
        ("Cronbach's α", f"{a:.3f}", f"{a_status} reliability, {alpha['k']} items"),
        ("Model R²", fmt(fitm["r_squared"], 3), f'engagement ~ tenure + dept, n={fitm["n"]}'),
        ("Significant predictors", str(len(sig_terms)), "p &lt; 0.05, excluding intercept"),
    ]
    tiles_html = "".join(
        f'<div class="tile"><div class="k">{k}</div><div class="v">{v}</div>'
        f'<div class="s">{s}</div></div>' for k, v, s in tiles)

    dept_tbl = table(["Department", "n", "Mean", "SD", "95% CI"],
                     [[d["department"], d["n"], fmt(d["mean"]), fmt(d["sd"]),
                       f'{fmt(d["ci_low"])} – {fmt(d["ci_high"])}'] for d in dept])
    reg_tbl = table(["Term", "Estimate", "SE", "t", "p", "95% CI"],
                    [[escape(r["term"].replace("Department", "Dept: ")),
                      fmt(r["estimate"], 3), fmt(r["std_error"], 3), fmt(r["t"]),
                      fmt_p(r["p"]), f'{fmt(r["ci_low"], 3)} – {fmt(r["ci_high"], 3)}']
                     for r in reg],
                    highlight=lambda i: reg[i]["term"] != "(Intercept)"
                    and float(reg[i]["p"]) < 0.05)
    drop_tbl = table(["Item", "α if deleted", "Item–rest r"],
                     [[d["item"], fmt(d["alpha_if_deleted"], 3), fmt(d["item_rest_r"], 3)]
                      for d in drop],
                     highlight=lambda i: float(drop[i]["alpha_if_deleted"]) > a)

    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Engagement Survey Report</title>
<style>
:root {{ --navy:#003057; --yellow:#FAD141; --ink:#1A1A1A; --mid:#6B7280;
         --light:#EAECF0; --off:#F5F7FA; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--off); color:var(--ink);
        font:16px/1.5 Georgia, serif; }}
header {{ background:var(--navy); color:#fff; padding:28px 16px; }}
header h1 {{ margin:0; font:bold 28px Calibri, 'Segoe UI', sans-serif; }}
header p {{ margin:6px 0 0; color:#C9D3DF; font-size:14px; }}
main {{ max-width:960px; margin:0 auto; padding:24px 16px 48px; }}
h2 {{ font:bold 20px Calibri, 'Segoe UI', sans-serif; color:var(--navy);
      border-bottom:2px solid var(--light); padding-bottom:4px; margin-top:36px; }}
.tiles {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); gap:12px; }}
.tile {{ background:#fff; border-top:4px solid var(--navy); padding:14px 16px; }}
.tile:nth-child(2) {{ border-top-color:var(--yellow); }}
.tile .k {{ font:600 13px Calibri, sans-serif; color:var(--mid); text-transform:uppercase; }}
.tile .v {{ font:bold 30px Calibri, sans-serif; color:var(--navy); }}
.tile .s {{ font-size:13px; color:var(--mid); }}
img {{ max-width:100%; height:auto; background:#fff; display:block; }}
.scroll {{ overflow-x:auto; }}
table {{ border-collapse:collapse; width:100%; background:#fff; font-size:14px; }}
th {{ background:var(--navy); color:#fff; text-align:left; padding:8px 10px;
      font:600 13px Calibri, sans-serif; }}
td {{ padding:7px 10px; border-bottom:1px solid var(--light); }}
tr.hl td {{ background:#FEF6D8; }}
.note {{ font-size:13px; color:var(--mid); }}
footer {{ font-size:12px; color:var(--mid); margin-top:40px; }}
</style></head><body>
<header><h1>Engagement Survey Report</h1>
<p>Synthetic data · Python → R → Python pipeline · {escape(git_info())} · {run_env} · {stamp}</p></header>
<main>
<div class="tiles">{tiles_html}</div>

<h2>Item responses</h2>
{img("likert.png")}

<h2>Engagement by department</h2>
{img("dept_means.png")}
<div class="scroll">{dept_tbl}</div>

<h2>Regression: engagement ~ tenure + department</h2>
<div class="scroll">{reg_tbl}</div>
<p class="note">Reference department: Operations. Highlighted rows: p &lt; 0.05.
Adj. R² = {fmt(fitm["adj_r_squared"], 3)}; F p-value = {fmt_p(fitm["f_p"])}.</p>

<h2>Scale reliability</h2>
<div class="scroll">{drop_tbl}</div>
<p class="note">Highlighted rows would raise α if removed. α computed on
{alpha["n_complete"]} complete cases.</p>

<h2>Data cleaning</h2>
<p class="note">{log["raw_responses"]} raw responses; {log["dropped_unfinished"]}
unfinished dropped; {log["missing_item_cells"]} blank item cells kept as NA;
reverse-coded: {", ".join(log["reverse_coded_items"])}. Engagement score = mean of
answered items, requiring at least 8 of 10.</p>
<footer>Generated by python/build_report.py from outputs of R/analyze_survey.R.</footer>
</main></body></html>"""
    (OUT / "report.html").write_text(html, encoding="utf-8")

    summary = [
        "## Engagement survey pipeline",
        f"- Run: `{git_info()}` ({run_env}, {stamp})",
        f"- Responses analyzed: **{log['kept_responses']}** of {log['raw_responses']}",
        f"- Cronbach's α: **{a:.3f}** ({a_status})",
        f"- Model R²: **{fmt(fitm['r_squared'], 3)}**",
        "- Department means: " + ", ".join(f"{d['department']} {fmt(d['mean'])}" for d in dept),
        "",
        "Download the `survey-report` artifact for the full HTML report.",
    ]
    (OUT / "summary.md").write_text("\n".join(summary) + "\n", encoding="utf-8")
    print(f"[report] wrote {OUT / 'report.html'}")


if __name__ == "__main__":
    main()

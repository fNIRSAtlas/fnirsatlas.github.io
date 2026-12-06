"""Build the benchmark results tables in index.html, their CSVs, and the critical difference diagram from the paper's results.

Usage: python scripts/benchmark_results.py ../fNIRSAtlas-paper/results
"""

import csv
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "index.html"
# Protocol key: (title, what the per-task std is computed over).
PROTOCOLS = {
    "cross": ("Cross-subject", "cross-validation folds"),
    "within": ("Within-subject", "subjects"),
}
START, END = "<!-- results:start -->", "<!-- results:end -->"
SUITES = {
    "Motor": ["Buccino2016", "Bak2019", "Ortega2020", "Luke2021", "Cockx2023", "Guevara2024", "Luke2024b", "Gao2024"],
    "Mental arithmetic": ["Bnci", "Shin2016 (ma)", "Shin2018b", "Shin2019 (ma)"],
    "Motor imagery": ["Shin2016 (mi)", "Shin2019 (mi)", "Yi2025"],
    "N-back": ["Herff2014", "Shin2018 (nback)", "Huang2021"],
    "Emotion": ["Nemo (empe)", "Nemo (afim)"],
    "Misc": ["Shin2018 (wg)", "Shader2021", "Luke2024a"],
}
ABBREVIATIONS = {"MRH": "MultiRocketHydra"}


def parse_table(path):
    """Parse a results table.

    Returns
    -------
    models : list of str
    rows : list of (dataset, n_classes, list of (mean, std))
        One (mean, std) per model.
    means : list of float
        The table's mean accuracy per model.
    """
    lines = [l.strip() for l in path.read_text().splitlines()]
    header = next(l for l in lines if l.startswith("Dataset"))
    models = re.findall(r"\\shortstack\{(\S+)", header)
    rows, means = [], None
    for line in lines:
        cells = [re.sub(r"\\textbf\{(.*)\}", r"\1", c.strip()) for c in line.rstrip("\\ ").split("&")]
        if len(cells) != len(models) + 2 or cells[0] == "Dataset":
            continue
        if cells[0] == "Mean":
            means = [float(c) for c in cells[2:]]
            continue
        scores = [tuple(float(x) for x in c.split("±")) for c in cells[2:]]
        rows.append((cells[0], int(cells[1]), scores))
    if not rows or means is None:
        raise ValueError(f"No result rows or Mean row in {path}")
    return models, rows, means


def render_head(rows):
    """Two header rows: suites, then datasets. Every sortable column carries its sort direction."""
    datasets = [d for d, _, _ in rows]
    order = [d for names in SUITES.values() for d in names]
    if datasets != order:
        raise ValueError(f"Datasets do not match SUITES order: {datasets}")
    suites = "".join(f'<th colspan="{len(names)}" class="suite">{s}</th>' for s, names in SUITES.items())
    sort = 'class="num sortable" data-sort="desc"'
    cells = "".join(f'<th {sort}>{d} <span class="muted">({k})</span></th>' for d, k, _ in rows)
    return (
        f'<thead><tr><th rowspan="2" class="sortable" data-sort="asc">Model</th>'
        f'<th rowspan="2" {sort} aria-sort="descending">Mean</th>{suites}</tr>'
        f"<tr>{cells}</tr></thead>"
    )


def render_row(model, values, labels, is_best):
    """One model row. Cells carry their numeric value for client-side sorting."""
    name = f'<abbr title="{ABBREVIATIONS[model]}">{model}</abbr>' if model in ABBREVIATIONS else model
    tds = "".join(
        f'<td class="num" data-value="{v}">{"<b>" + l + "</b>" if b else l}</td>'
        for v, l, b in zip(values, labels, is_best)
    )
    return f'<tr><th data-value="{model}">{name}</th>{tds}</tr>'


def render_table(models, rows, means):
    """HTML table: one row per model, sorted by mean accuracy, best value per column in bold."""
    columns = [means] + [[s[0] for s in r[2]] for r in rows]
    best = [max(c) for c in columns]
    body = []
    for i in sorted(range(len(models)), key=lambda i: -means[i]):
        values = [c[i] for c in columns]
        labels = [f"{means[i]:.1f}"]
        labels += [f"{r[2][i][0]:.1f}<small>±{r[2][i][1]:.1f}</small>" for r in rows]
        body.append(render_row(models[i], values, labels, [v == b for v, b in zip(values, best)]))
    return (
        f'<div class="table-wrap wide"><table class="results">{render_head(rows)}'
        f"<tbody>{''.join(body)}</tbody></table></div>"
    )


def write_csv(path, models, rows):
    """Long-format results: one line per (dataset, model)."""
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["dataset", "n_classes", "model", "accuracy_mean", "accuracy_std"])
        for dataset, n_classes, scores in rows:
            for model, (mean, std) in zip(models, scores):
                w.writerow([dataset, n_classes, ABBREVIATIONS.get(model, model), mean, std])


def main(results_dir):
    parts = [START]
    for key, (title, std_over) in PROTOCOLS.items():
        models, rows, means = parse_table(results_dir / f"results_table_{key}.tex")
        csv_path = ROOT / "assets" / f"results_{key}.csv"
        write_csv(csv_path, models, rows)
        parts.append(f'<h3>{title} <a class="csv" href="./assets/{csv_path.name}" download>CSV</a></h3>')
        parts.append(f'<p class="muted note">Task cells: accuracy (%), mean ± std over {std_over}.</p>')
        parts.append(render_table(models, rows, means))
    shutil.copyfile(results_dir / "cd_diagram_cross_within_side_by_side.png", ROOT / "assets" / "cd-diagram.png")
    parts.append(END)
    html = SITE.read_text()
    pattern = re.compile(re.escape(START) + ".*?" + re.escape(END), re.S)
    if not pattern.search(html):
        raise ValueError(f"Markers {START} ... {END} not found in {SITE}")
    SITE.write_text(pattern.sub(lambda _: "\n".join(parts), html))


if __name__ == "__main__":
    main(Path(sys.argv[1]))

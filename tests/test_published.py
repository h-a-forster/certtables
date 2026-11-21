"""README.md and REPORT.md publish copies of rows rendered from committed results.

`certtables report` writes results/published.md; CI reruns it and fails on a diff. A row in a
document must start with the cells of a published row; cells after them are prose. The
four-library study's per-defect figures are rendered from its claims.csv into defects.md.
"""

import csv
from pathlib import Path

import pytest

from certtables import published

ROOT = Path(__file__).resolve().parents[1]
PUBLISHED = ROOT / "results" / "published.md"
CLAIMS = ROOT / published.STUDY / "claims.csv"
DEFECTS = ROOT / published.STUDY / "defects.md"
SETTINGS = ("| Target | Relative tolerance |",)  # declared tolerances, not results


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _rows(path: Path) -> list[str]:
    rows, skipping = [], False
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            skipping = False
        elif line.startswith(SETTINGS):
            skipping = True
        elif line.startswith("| ") and not skipping:
            rows.append(line)
    return rows


def test_published_tables_render_from_the_committed_results():
    assert PUBLISHED.read_text(encoding="utf-8") == published.render(ROOT)
    assert DEFECTS.read_text(encoding="utf-8") == published.render_defects(CLAIMS)


def test_defect_figures_are_counted_from_the_claims(tmp_path):
    """Per API, not per class: the class alone would add the beta extension to table v1."""
    figures = published.defect_figures(CLAIMS)
    with CLAIMS.open(encoding="utf-8", newline="") as f:
        claims = list(csv.DictReader(f))
    sf = [r for r in claims if r["library"] == "tfp" and r["class"].startswith("P-sf:")]
    table_v1 = [r for r in sf if r["precision"] == "binary64" and not r["input"].startswith("beta")]
    assert 0 < len(table_v1) < len(sf)
    assert figures["tfp-sf"] == str(len(table_v1))

    worst = max(
        (r for r in claims if r["class"].startswith("T-pi:")), key=lambda r: float(r["ulps"])
    )

    def write(rows: list[dict[str, str]]) -> Path:
        path = tmp_path / "claims.csv"
        with path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(claims[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        return path

    changed = published.defect_figures(write([r for r in claims if r is not worst]))
    assert int(changed["torch-pi"]) == int(figures["torch-pi"]) - 1
    assert changed["torch-pi-ulp"] != figures["torch-pi-ulp"]

    unnamed = {**worst, "function": "special.gammainc"}  # a T-pi API no defect names
    with pytest.raises(ValueError, match="special.gammainc"):
        published.defect_figures(write([*claims, unnamed]))


def test_every_table_row_starts_with_a_published_row():
    source = [_cells(line) for line in _rows(PUBLISHED)]
    for doc in ("README.md", "REPORT.md"):
        rows = _rows(ROOT / doc)
        assert rows, doc
        unmatched = [row for row in rows if not any(_cells(row)[: len(s)] == s for s in source)]
        assert unmatched == [], doc


def test_figures_quoted_in_prose_are_the_rendered_ones():
    text = " ".join(
        " ".join((ROOT / doc).read_text(encoding="utf-8").split())
        for doc in ("README.md", "REPORT.md")
    )
    figures = published.prose_figures(ROOT)
    assert [f for f in figures if f not in text] == []
    single = PUBLISHED.read_text(encoding="utf-8").split("Single precision (grid, random): ")[1]
    assert "Single precision (grid, random): " + single.splitlines()[0] in text

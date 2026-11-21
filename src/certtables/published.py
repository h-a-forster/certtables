"""The tables README.md and REPORT.md publish, rendered from committed results.

`certtables report` writes them to `results/published.md`. A published row may have fewer
columns than the copy in a document: the copy must start with the row's cells, and any further
cells (a status, a defect described in words) are prose. `tests/test_published.py` holds
README.md and REPORT.md to this file, and CI rebuilds it and fails on a diff.

Sources: `results/census-*.csv` (the census `certtables report` writes),
`results/upstream-checks.json` (`scripts/upstream_checks.py`), the table CSVs under `data/` and
`studies/libs-2026-11-09/data/`: `census.md` (that study's own scoring, which needs the four
libraries and is not rerun here) and `claims.csv` (its wrong values), from which `certtables
report` also writes `defects.md` beside them, the per-defect figures of REPORT's last table.
"""

from __future__ import annotations

import csv
import re
from collections import Counter
from pathlib import Path

TARGETS = {
    "scipy": "SciPy",
    "statsmodels": "statsmodels",
    "jax": "JAX",
    "mpmath": "mpmath (15 digits)",
    "spotify": "spotify-confidence",
    "printed": "printed",
}
FAMILIES = {
    "norm": "normal",
    "t": "t",
    "chi2": "chi-square",
    "f": "F",
    "cp": "Clopper-Pearson",
    "binom": "binomial",
    "fisher": "Fisher",
    "wilcoxon": "Wilcoxon",
    "mannwhitney": "Mann-Whitney",
    "ks": "Kolmogorov-Smirnov",
    "gst": "boundaries, certified",
}
# README: one row per target and group of families.
README_ROWS = [
    ("scipy", ["norm"]),
    ("scipy", ["t"]),
    ("scipy", ["chi2"]),
    ("scipy", ["f"]),
    ("scipy", ["cp"]),
    ("scipy", ["binom", "fisher", "wilcoxon", "mannwhitney"]),
    ("scipy", ["ks"]),
    ("statsmodels", ["cp", "binom"]),
    ("jax", ["norm"]),
    ("jax", ["chi2"]),
    ("spotify", ["gst"]),
]
README_TARGETS = {**TARGETS, "spotify": "spotify-confidence"}
README_FAMILY = {"gst": "certified boundaries"}
LIBRARIES = [
    ("torch", "PyTorch"),
    ("jax", "JAX"),
    ("tfp", "TFP"),
    ("distributionsjl", "Distributions.jl"),
]
STUDY = Path("studies") / "libs-2026-11-09" / "data"
# A defect REPORT names: library, precision, the class code before the colon in claims.csv,
# and the APIs (the `function` column). claims.csv has no column for the run, so the APIs are
# what keeps the beta extension out of a table v1 count.
CHI2 = ("scipy.stats.chi2.cdf", "scipy.stats.chi2.sf")
DEFECTS = {
    "torch-pi": ("torch", "binary64", "T-pi", ("distributions.Chi2.cdf", "special.gammaincc")),
    "torch-icdf": ("torch", "binary64", "T-icdf", ("distributions.Normal.icdf",)),
    "torch-cancel": ("torch", "binary64", "T-cancel", ("distributions.Normal.cdf", "special.ndtr")),
    "jax-large-a": ("jax", "binary64", "J-large-a", CHI2),
    "jax-large-a-f32": ("jax", "binary32", "J-large-a", CHI2),
    "tfp-sf-chi2": ("tfp", "binary64", "P-sf", ("Chi2.survival_function",)),
    "tfp-sf-binom": ("tfp", "binary64", "P-sf", ("Binomial.survival_function",)),
    "tfp-sf-beta": ("tfp", "binary64", "P-sf", ("Beta.survival_function",)),
    "tfp-t-quantile": ("tfp", "binary64", "P-t-quantile", ("StudentT.quantile",)),
    "djl-ks": ("distributionsjl", "binary64", "D-ks-durbin", ("cdf(KSDist)", "ccdf(KSDist)")),
}
# The Kolmogorov-Smirnov "body": points whose exact cdf is at least this. A descriptive cut,
# set after the results were known, so the worst error below it is reported beside it.
KS_BODY = 1e-6
JAX_F32_POINT = "chi2.sf(df=1000000.0;x=1000000.0)"


def _read(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _row(cells: list[str]) -> str:
    return "| " + " | ".join(cells) + " |"


def _table(header: list[str], rows: list[list[str]]) -> list[str]:
    return [_row(header), "|" + "---|" * len(header), *(_row(r) for r in rows), ""]


def _order(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    targets, families = list(TARGETS), list(FAMILIES)
    return sorted(rows, key=lambda r: (targets.index(r["target"]), families.index(r["family"])))


def _join(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _pct(x: str) -> str:
    return f"{100 * float(x):.2f}"


def census_tables(results: Path) -> list[str]:
    grid = {(r["target"], r["family"]): r for r in _read(results / "census-grid.csv")}
    rand = {(r["target"], r["family"]): r for r in _read(results / "census-random.csv")}
    out = ["## README: grid and random draws", ""]
    body = []
    for target, fams in README_ROWS:
        wrong = sum(int(grid[target, f]["wrong"]) for f in fams)
        scored = sum(int(grid[target, f]["scored"]) for f in fams)
        drawn = [rand[target, f] for f in fams if (target, f) in rand]
        if len(drawn) > 1:
            raise ValueError(f"{target}: a README row can show one random family, not {len(drawn)}")
        shown = (
            f"{_pct(drawn[0]['rate'])}% ({_pct(drawn[0]['ci_lo'])} to {_pct(drawn[0]['ci_hi'])})"
            if drawn
            else "not drawn"
        )
        names = [README_FAMILY.get(f, FAMILIES[f]) for f in fams]
        family = ", ".join(names) if len(fams) > 2 else _join(names).replace(" and ", ", ")
        body.append([README_TARGETS[target], family, f"{wrong} / {scored}", shown])
    out += _table(
        ["Target", "Family", "Grid: wrong / scored", "Random draws: failure rate (95% CI)"], body
    )

    out += ["## REPORT: deterministic grid", ""]
    body = [
        [TARGETS[r["target"]], FAMILIES[r["family"]], r["scored"], r["wrong"], r["undecided"],
         r["lre_points"], r["lre_lt_6"], r["lre_lt_10"], r["lre_lt_13"]]
        for r in _order(list(grid.values()))
    ]  # fmt: skip
    out += _table(
        ["Target", "Family", "Scored", "Wrong", "Undecided", "LRE pts", "LRE < 6", "LRE < 10",
         "LRE < 13"], body)  # fmt: skip

    out += ["## REPORT: random draws", ""]
    body = [
        [TARGETS[r["target"]], FAMILIES[r["family"]], r["scored"], r["wrong"], r["rate"],
         f"{r['ci_lo']} to {r['ci_hi']}"]
        for r in _order(list(rand.values()))
    ]  # fmt: skip
    out += _table(["Target", "Family", "Scored", "Wrong", "Rate", "95% CI"], body)
    return out


def kinds_table(data: Path) -> list[str]:
    kinds: Counter[str] = Counter()
    for name in ("certtables-v1.csv", "certtables-v1-random.csv"):
        kinds.update(r["kind"] for r in _read(data / name))
    out = ["## README: kinds of row", ""]
    body = [[f"`{k}`", f"{kinds[k]:,}"] for k in ("exact", "certified", "reference")]
    if sum(kinds.values()) != sum(int(n.replace(",", "")) for _, n in body):
        raise ValueError(f"rows of an unknown kind: {sorted(kinds)}")
    return out + _table(["Kind", "Rows"], body)


def causes_table(results: Path) -> list[str]:
    import json

    checks = json.loads((results / "upstream-checks.json").read_text(encoding="utf-8"))
    kinds = checks["t_quantile"]["kinds"]
    lo, hi = checks["t_quantile"]["factor_range"]
    other = checks["other_wrong"]
    ppf = sum(n for k, n in other.items() if k.startswith("f.ppf/"))
    chi2 = sum(n for k, n in other.items() if k.startswith("chi2."))
    ks = sum(n for k, n in other.items() if k.startswith("ks."))
    if ppf + chi2 + ks != sum(other.values()):
        raise ValueError(f"a cause the table does not name: {sorted(other)}")
    rows = [
        ("`f.isf` is `ppf(1 - q)`", checks["f_isf"]["wrong"]),
        ("`t` quantile: stuck near `sqrt(df / DBL_MIN)`",
         kinds["finite, stuck near sqrt(df / DBL_MIN)"]),
        ("`t` quantile: infinite with the wrong sign", kinds["infinite, wrong sign"]),
        (f"`t` quantile: finite, off by a factor of {lo:.1f} to {hi:.1f}",
         kinds["finite, off by a factor below 3"]),
        ("`f.ppf` `nan` or lost digits at tiny `p`", ppf),
        (f"Marginal or edge cases (chi-square {chi2}, Kolmogorov-Smirnov {ks})", chi2 + ks),
    ]  # fmt: skip
    total = sum(n for _, n in rows)
    out = ["## REPORT: root causes of SciPy's wrong points", ""]
    body = [[cause, str(n), f"{round(100 * n / total)}%"] for cause, n in rows]
    return out + _table(["Cause", "Points", f"Share of {total}"], body)


def _versions(claims: Path) -> dict[str, str]:
    """`torch 2.15.0+cpu` -> `2.15.0+cpu`; TFP also names its TensorFlow."""
    out = {}
    for r in _read(claims):
        numbers = re.findall(r"\d+(?:\.\d+)+(?:\+\w+)?", r["version"])
        tf = f", TF {numbers[1]}" if r["library"] == "tfp" else ""
        out[r["library"]] = numbers[0] + tf
    return out


def _sci(x: float, digits: int) -> str:
    """`1.15e7`, not `1.15e+07`."""
    mantissa, exponent = f"{x:.{digits}e}".split("e")
    return f"{mantissa}e{int(exponent)}"


def _exact(r: dict[str, str]) -> float:
    return (float(r["lo"]) + float(r["hi"])) / 2


def _defects(claims: Path) -> dict[str, list[dict[str, str]]]:
    """The claims behind each of `DEFECTS`. Every API of a named class must be named too."""
    named: dict[tuple[str, str, str], set[str]] = {}
    for lib, precision, code, apis in DEFECTS.values():
        named.setdefault((lib, precision, code), set()).update(apis)
    out: dict[str, list[dict[str, str]]] = {key: [] for key in DEFECTS}
    for r in _read(claims):
        where = (r["library"], r["precision"], r["class"].split(":")[0])
        if where in named and r["function"] not in named[where]:
            raise ValueError(f"{where}: no defect names the API {r['function']}")
        for key, (*spec, apis) in DEFECTS.items():
            if where == tuple(spec) and r["function"] in apis:
                out[key].append(r)
    empty = [key for key, found in out.items() if not found]
    if empty:
        raise ValueError(f"no claim matches {empty}")
    return out


def defect_figures(claims: Path) -> dict[str, str]:
    """Every figure REPORT quotes for a defect of the four libraries, as it is printed."""
    found = _defects(claims)
    fig = {key: str(len(rows)) for key, rows in found.items()}
    fig["tfp-sf"] = str(len(found["tfp-sf-chi2"]) + len(found["tfp-sf-binom"]))
    fig["torch-cancel-inputs"] = str(len({r["input"] for r in found["torch-cancel"]}))

    worst = max(found["torch-pi"], key=lambda r: float(r["ulps"]))
    fig["torch-pi-ulp"] = _sci(float(worst["ulps"]), 2)
    fig["torch-pi-worst"] = f"`{worst['input']}` ({worst['function']})"

    def p(r: dict[str, str]) -> float:
        return float(re.search(r"p=([^;)]+)", r["input"])[1])

    inf = [p(r) for r in found["torch-icdf"] if r["returned"] == "-inf"]
    finite = [p(r) for r in found["torch-icdf"] if r["returned"] != "-inf"]
    if not inf or not finite or max(inf) >= min(finite):
        raise ValueError("Normal.icdf: `-inf` is no longer exactly the smallest p")
    fig["torch-icdf-inf"] = str(len(inf))
    fig["torch-icdf-inf-p"] = _sci(max(inf), 2)
    fig["torch-icdf-finite-p"] = _sci(min(finite), 2)

    fig["jax-lre"] = f"{min(float(r['lre']) for r in found['jax-large-a']):.2f}"
    (single,) = [r for r in found["jax-large-a-f32"] if r["input"] == JAX_F32_POINT]
    fig["jax-f32-returned"] = f"{float(single['returned']):.4f}"
    fig["jax-f32-exact"] = f"{_exact(single):.4f}"

    def off(r: dict[str, str]) -> float:
        return abs(float(r["returned"]) - _exact(r)) / _exact(r)

    cdf = [r for r in found["djl-ks"] if r["function"] == "cdf(KSDist)"]
    body = max((r for r in cdf if _exact(r) >= KS_BODY), key=off)
    tail = max((r for r in cdf if _exact(r) < KS_BODY), key=off)
    fig["djl-ks-body"] = f"{100 * off(body):.0f}%"
    fig["djl-ks-body-at"] = f"`{body['input']}`, exact cdf {_sci(_exact(body), 1)}"
    fig["djl-ks-tail"] = f"{float(tail['returned']) / _exact(tail):.1f}"
    fig["djl-ks-tail-cdf"] = _sci(_exact(tail), 0)
    fig["djl-ks-tail-at"] = f"`{tail['input']}`"

    hangs = [r for r in _read(claims) if r["returned"] == "HANG"]
    if [r["library"] for r in hangs] != ["distributionsjl"]:
        raise ValueError(f"{len(hangs)} inputs hang; REPORT says one, in Distributions.jl")
    fig["djl-hang"] = f"`{hangs[0]['input']}` ({hangs[0]['function']})"
    return fig


def main_defects(claims: Path) -> dict[str, str]:
    """REPORT's "Main defect" cell per library."""
    f = defect_figures(claims)
    return {
        "torch": "single-precision pi in the double `gammainc` asymptotic series "
        f"({f['torch-pi']} points, up to {f['torch-pi-ulp']} ulp); `Normal.icdf` is "
        f"`erfinv(2p - 1)` ({f['torch-icdf']}; `-inf` at the {f['torch-icdf-inf']} with p up to "
        f"{f['torch-icdf-inf-p']}); `Normal.cdf` and `special.ndtr` are `(1 + erf)/2` "
        f"({f['torch-cancel']} values at {f['torch-cancel-inputs']} inputs, known)",
        "jax": f"`gammainc` at large `a`: at least {f['jax-lre']} digits in double, but "
        f"`chi2.sf(1e6, 1e6)` = {f['jax-f32-returned']} in the default float32 "
        f"(true {f['jax-f32-exact']})",
        "tfp": "`survival_function` falls back to `1 - cdf` for Chi2 and Binomial "
        f"({f['tfp-sf']} points: Chi2 {f['tfp-sf-chi2']}, Binomial {f['tfp-sf-binom']}), Beta "
        f"({f['tfp-sf-beta']}, outside table v1) and, by the same code path, Gamma (no table v1 "
        f"point); far-tail `StudentT.quantile` ({f['tfp-t-quantile']})",
        "distributionsjl": "`KSDist` cdf misses a power in `cdf_durbin` (up to "
        f"{f['djl-ks-body']} off where the exact cdf is at least {_sci(KS_BODY, 0)}, "
        f"{f['djl-ks-tail']} times the exact value at {f['djl-ks-tail-cdf']}); t and F quantiles "
        "and tails through `beta_inc` and `beta_inc_inv` (StatsFuns, SpecialFunctions); one "
        "input hangs",
    }


def render_defects(claims: Path) -> str:
    """`defects.md`: the filter, counts and figures behind each defect REPORT names."""
    found, f = _defects(claims), defect_figures(claims)
    names = dict(LIBRARIES)

    def split(rows: list[dict[str, str]], column: str) -> str:
        return ", ".join(f"{k} {n}" for k, n in sorted(Counter(r[column] for r in rows).items()))

    body = [
        [names[lib], precision, code, str(len(found[key])),
         str(len({r["input"] for r in found[key]})), split(found[key], "set"),
         split(found[key], "function")]
        for key, (lib, precision, code, _) in DEFECTS.items()
    ]  # fmt: skip
    out = [
        "# Defects quoted in REPORT.md",
        "",
        "Generated by `certtables report` from [claims.csv](claims.csv); the last column of",
        'REPORT.md\'s "Four more libraries" table copies its figures from here. Do not edit by',
        "hand.",
        "",
        "A row is the claims of one library and precision whose `class` starts with the code",
        "shown, at the APIs shown (the `function` column). Values are rows of claims.csv, one per",
        "API and input; inputs are distinct `input` strings. claims.csv has no column for the run,",
        "so the beta extension (outside table v1) is told apart by its API.",
        "",
    ]
    out += _table(["Library", "Precision", "Class", "Values", "Inputs", "By set", "By API"], body)
    out += [
        "## Figures",
        "",
        f"- PyTorch T-pi: worst error {f['torch-pi-ulp']} ulp, at {f['torch-pi-worst']}.",
        f"- PyTorch T-icdf: {f['torch-icdf-inf']} of {f['torch-icdf']} return `-inf`, every one "
        f"with p up to {f['torch-icdf-inf-p']}; the smallest p with a finite wrong value is "
        f"{f['torch-icdf-finite-p']}.",
        f"- JAX J-large-a: least LRE in binary64 {f['jax-lre']}; in binary32 `{JAX_F32_POINT}` "
        f"returns {f['jax-f32-returned']}, exact {f['jax-f32-exact']}.",
        f"- TFP P-sf inside table v1 (Chi2 and Binomial): {f['tfp-sf']} values.",
        f"- Distributions.jl D-ks-durbin, `cdf(KSDist)`: relative error up to {f['djl-ks-body']} "
        f"where the exact cdf is at least {_sci(KS_BODY, 0)} (at {f['djl-ks-body-at']}); below "
        f"that, {f['djl-ks-tail']} times the exact value {f['djl-ks-tail-cdf']} "
        f"(at {f['djl-ks-tail-at']}). The {_sci(KS_BODY, 0)} cut is descriptive, chosen after the "
        "results were known, which is why the worst value below it is given too.",
        f"- Distributions.jl: one input never returned (`HANG`): {f['djl-hang']}.",
    ]
    return "\n".join(out) + "\n"


def libraries_table(census: Path) -> list[str]:
    """Wrong / scored per library in double precision, summed over every scored API."""
    versions = _versions(census.parent / "claims.csv")
    defects = main_defects(census.parent / "claims.csv")
    sums: dict[tuple[str, str, str], list[int]] = {}
    section = None
    for line in census.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            heading = re.match(r"### (\S+) (f32|f64)$", line)
            section = heading.groups() if heading else None  # "ext" APIs are outside table v1
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if section and line.startswith("| ") and cells[2] in ("grid", "random"):
            total = sums.setdefault((*section, cells[2]), [0, 0])
            total[0] += int(cells[4])
            total[1] += int(cells[3])
    out = ["## REPORT: four more libraries", ""]
    body = []
    for key, name in LIBRARIES:
        grid, rand = sums[key, "f64", "grid"], sums[key, "f64", "random"]
        body.append([name, versions[key], f"{grid[0]} / {grid[1]:,}", f"{rand[0]} / {rand[1]:,}",
                     defects[key]])  # fmt: skip
    out += _table(
        ["Library", "Version", "Double: grid wrong", "Double: random wrong", "Main defect"], body
    )
    single = []
    for key, name in LIBRARIES:
        if (key, "f32", "grid") in sums:
            g, r = sums[key, "f32", "grid"], sums[key, "f32", "random"]
            single.append(f"{name} {g[0]} / {g[1]:,} and {r[0]} / {r[1]:,}")
    out += ["Single precision (grid, random): " + ", ".join(single) + ".", ""]
    return out


def prose_figures(root: Path) -> list[str]:
    """Figures the README and REPORT summaries state in sentences, in their words."""
    import json

    results, data = root / "results", root / "data"
    grid = {(r["target"], r["family"]): r for r in _read(results / "census-grid.csv")}
    rand = {(r["target"], r["family"]): r for r in _read(results / "census-random.csv")}
    manifest = json.loads((data / "MANIFEST.json").read_text(encoding="utf-8"))
    rows = [r for n in ("certtables-v1.csv", "certtables-v1-random.csv") for r in _read(data / n)]
    kinds = Counter(r["kind"] for r in rows)
    below = sum(r["method"].endswith(";below-2^-1100") for r in rows)
    left_out = {s: manifest[s]["grid_points"] - manifest[s]["rows"] for s in ("grid", "random")}
    scipy = [r for (t, _), r in grid.items() if t == "scipy"]

    def total(field: str, rs=scipy) -> int:
        return sum(int(r[field]) for r in rs)

    clean = [r for r in scipy if r["wrong"] == "0"]
    wrong = total("wrong")
    if any(r["undecided"] != "0" for r in grid.values()):
        raise ValueError("a scored point came out undecided")

    def rate(key: tuple[str, str], digits: int) -> str:
        r = rand[key]
        lo, hi = 100 * float(r["ci_lo"]), 100 * float(r["ci_hi"])
        return f"{100 * float(r['rate']):.{digits}f}%", f"({lo:.{digits}f} to {hi:.{digits}f})"

    f_rate, f_ci = rate(("scipy", "f"), 1)
    t_rate, t_ci = rate(("scipy", "t"), 1)
    chi_rate, chi_ci = rate(("scipy", "chi2"), 2)
    jax_rate, jax_ci = rate(("jax", "chi2"), 1)
    zero = [rand["scipy", f] for f in ("norm", "cp")]
    if {r["wrong"] for r in zero} != {"0"} or len({r["scored"] for r in zero}) != 1:
        raise ValueError("SciPy normal and Clopper-Pearson draws are no longer 0 of the same n")
    isf = json.loads((results / "upstream-checks.json").read_text(encoding="utf-8"))["f_isf"]
    if isf["candidate_breaks_correct_rows"]:
        raise ValueError("the f.isf candidate fix now breaks correct rows")
    sm = [grid["statsmodels", f] for f in ("cp", "binom")]
    sm_rand = rand["statsmodels", "cp"]
    if total("wrong", sm) or sm_rand["wrong"] != "0":
        raise ValueError("statsmodels is no longer clean")
    return [
        f"{len(rows):,} rows: {kinds['certified']:,} certified Arb enclosures, "
        f"{kinds['exact']:,} exact rationals and {kinds['reference']}",
        f"({below} rows are instead the bound `[0, 2^-1100]`)",
        f"hold {len(rows):,} rows",
        f"{sum(left_out.values())} quantiles ({left_out['grid']} grid, "
        f"{left_out['random']} random)",
        f"{sum(left_out.values())} quantiles lie outside",
        f"On the deterministic grid of {total('scored'):,} scored points",
        f"no certified-wrong point ({total('scored', clean):,} points). {wrong} points were wrong "
        f"({100 * wrong / total('scored'):.1f}%), and of the {total('lre_points'):,} points with a "
        f"normal-range reference, {total('lre_lt_6')} had fewer than 6 correct digits, "
        f"{total('lre_lt_10')} fewer than 10 and {total('lre_lt_13')} fewer than 13.",
        f"`F` failed at **{f_rate}** {f_ci[:-1]}, 95% Clopper-Pearson) and `t` at **{t_rate}** "
        f"{t_ci}; chi-square at {chi_rate} {chi_ci}, normal and Clopper-Pearson at 0 of "
        f"{int(zero[0]['scored']):,} each.",
        f"{isf['wrong']} of {isf['scored']} points are wrong, {isf['values']['inf']} of them "
        f"`inf`. A one-function change fixes {isf['candidate_fixes']} of those and breaks none of "
        f"the {isf['scored'] - isf['wrong']} correct ones.",
        f"0 wrong of {total('scored', sm):,} grid and {int(sm_rand['scored']):,} random points",
        f"{jax_rate} {jax_ci} on chi-square, all with at least "
        f"{float(grid['jax', 'chi2']['min_lre_lo']):.2f} digits right",
    ]


def render(root: Path) -> str:
    results = root / "results"
    out = [
        "# Published tables",
        "",
        "Generated by `certtables report`; README.md and REPORT.md copy these rows (a copy may add",
        "cells of prose after them). Do not edit by hand.",
        "",
    ]
    out += census_tables(results)
    out += kinds_table(root / "data")
    out += causes_table(results)
    out += libraries_table(root / STUDY / "census.md")
    out += ["## Figures quoted in prose", "", *(f"- {f}" for f in prose_figures(root)), ""]
    return "\n".join(out).rstrip("\n") + "\n"

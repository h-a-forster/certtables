# Upstream reports and outcomes

Issues filed from certtables findings. State read from GitHub on 2026-12-13.

| Project | Issue | Filed | State | Outcome |
|---|---|---|---|---|
| SciPy | [scipy#26692](https://github.com/scipy/scipy/issues/26692): `stats.f.isf` loses the upper tail | 2026-11-12 | open | labelled `defect`, `scipy.stats`; contributor fix [PR #26696](https://github.com/scipy/scipy/pull/26696) (spawned Boost PRs #1667/#1676; Boost 1.93 bump [PR #26702](https://github.com/scipy/scipy/pull/26702) and [PR #27134](https://github.com/scipy/scipy/pull/27134) open); from [upstream/scipy-f-isf.md](upstream/scipy-f-isf.md) |
| Distributions.jl | [Distributions.jl#2111](https://github.com/JuliaStats/Distributions.jl/issues/2111): `KSDist` cdf missing a power in `cdf_durbin` | 2026-11-09 | closed, completed | fixed by [PR #2112](https://github.com/JuliaStats/Distributions.jl/pull/2112), merged 2026-11-09, 2 h 35 min after filing; released in [v0.25.135](https://github.com/JuliaStats/Distributions.jl/releases/tag/v0.25.135) on 2026-11-17 (the study measured v0.25.134) |
| TensorFlow Probability | [tfp#2040](https://github.com/tensorflow/probability/issues/2040): Chi2, Gamma, Beta and Binomial `survival_function` fall back to `1 - cdf` | 2026-11-09 | open | another contributor opened fix [PR #2043](https://github.com/tensorflow/probability/pull/2043) on 2026-11-19, open and not merged; no maintainer response yet |
| PyTorch | [pytorch#204127](https://github.com/pytorch/pytorch/issues/204127): `gammainc`/`gammaincc` use single-precision pi in the double asymptotic series | 2026-11-09 | open | labelled `triaged`, `module: special`, `module: numerical-stability` and `module: windows` and assigned; open non-draft fix [PR #208750](https://github.com/pytorch/pytorch/pull/208750) (replacing earlier closed draft PR #204792) |
| JAX | [jax#42458](https://github.com/jax-ml/jax/issues/42458): `gammainc`/`gammaincc` lose accuracy for large `a` (prefactor cancellation) | 2026-11-09 | open | one maintainer asked on 2026-11-09 whether it duplicates jax#41201, and another maintainer assigned the issue to themselves on 2026-11-10; no reply from us yet ([isolation script](../studies/libs-2026-11-09/scripts/repro/jax_isolate.py)) |

The last four come from the 2026-11-09 study of four more libraries
([studies/libs-2026-11-09/](../studies/libs-2026-11-09/), REPORT.md "Four more libraries").
On 2026-11-21 the counts these four issues quote were recounted from the study's `claims.csv`
by `certtables report` ([defects.md](../studies/libs-2026-11-09/data/defects.md)), and none
differs: pytorch#204127's 51 (`T-pi`), tfp#2040's 103 chi-square, 72 binomial and 64 beta
(`P-sf`), jax#42458's 11 grid and 12 random in float64 and 5 and 4 in float32 (`J-large-a`),
and Distributions.jl#2111's 74 sweep points (the `cdf(KSDist)` half of the 148 `D-ks-durbin`
sweep values). The denominators were recounted from the study's `census.md`
and agree: jax#42458's 612 grid and 979 random chi-square points (each precision), tfp#2040's
758 chi-square, 378 beta and 296 binomial survival points and its clean 1,002 `StudentT` and
529 `Normal` survival points, and Distributions.jl#2111's 254 sweep points. Its split of
those 254 into 135 with h > 1/2 and 119 without is in no committed file, nor are the issues'
"after the fix" counts, which come from the repro scripts; those were not recounted.

Not filed, with the reason:

- [upstream/scipy-t-quantile.md](upstream/scipy-t-quantile.md): the two new `t.ppf` modes were not
  tested on Boost develop, which SciPy maintainers asked for after large incomplete-beta
  changes; rerun the census after SciPy's next Boost update first.
- [upstream/scipy-f-ppf.md](upstream/scipy-f-ppf.md): covered by scipy#26531, where a maintainer
  found the Boost inverse already fixed on develop.
- [upstream/spotify-confidence-bounds.md](upstream/spotify-confidence-bounds.md): real but
  harmless (about 5e-6 in tail probability).

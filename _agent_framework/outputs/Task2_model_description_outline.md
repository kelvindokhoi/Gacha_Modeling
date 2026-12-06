# Task 2: Model Description, facts and outline

Task text (tasks.txt): written, detailed description of the model; detailed structure (equations, representations, algorithms); submit programs; at least one paragraph on the development process (why this approach, how tested, changes along the way, easy parts, challenges).
Rubric rows (Task 3 rubric.pdf): Description of mathematical approach; Model structure; Model implementation; Quality of writing; Use of technology.

Notation used throughout (defined once):

| Symbol | Meaning | Code name (gacha_sim.py) |
|---|---|---|
| $b$ | base top-rarity rate per regular pull | `base_rate` |
| $s$ | soft-pity start (`None` = no soft pity) | `soft_pity_start` |
| $\delta$ | soft-pity step per pull | `soft_pity_step` |
| $H$ | hard pity | `hard_pity` |
| $q$ | featured probability on an unguaranteed drop (the 50/50) | `featured_prob` |
| $m$ | number of other top-rarity characters in the loss pool | `number_of_other_high_quality_char` |
| $\gamma$ | guarantee after a lost 50/50 (1 = yes) | `guarantee_after_loss` |
| $F$ | failsafe flag (re-roll a lost 50/50) | `failsafe5050` |
| $\pi$ | pity before the current pull = regular pulls since the last top-rarity drop, not counting this one | `self.pity` at the start of `pull()` |
| $k = \pi + 1$ | index of the current pull since the last drop | — |
| $n$ | regular pulls made on the current banner (after increment) | `pull_number` |
| $g$ | guarantee flag | `guaranteed` |
| $x$ | paid pulls per patch (budget) | `pulls_per_patch` (simulations.py) |
| $N$ | Monte Carlo trials per configuration | `NUM_TRIALS` |
| $z$ | normal quantile, 1.96 | `DEFAULT_Z_SCORE` (monte_carlo_sim.py) |

---

## 1. Include detailed structure (equations, representations, algorithms)
What this part has to show: complete model structure with correct math (rubric "Model structure", "Description of mathematical approach").

### 1a. Conceptual framing (facts for the opening of the section)
- Unit of simulation: one player, one banner, one pull at a time; repeated $N$ times (proposal §5 "How we will build the simulation"; source: Monte Carlo Modeling of Gacha Systems.txt).
- Proposal statement of why pulls are not plain Bernoulli trials: "several stateful mechanisms interact on every attempt" (pity, 50/50 + guarantee, milestones, carryover) (source: Monte Carlo Modeling of Gacha Systems.txt, §3 Important Factors).
- Three layers, each one file (source: ADR/ADR-002_monte_carlo_module.md, Context):
  - `gacha_sim.py`: game engine, how one pull works (`GachaSystem`, `HSR_params`, `AE_params`).
  - `monte_carlo_sim.py`: game-agnostic Monte Carlo math (never imports `gacha_sim`).
  - `simulations.py`: experiments (what one trial is, budgets, accounting A/B, patches, plots, CSVs).
- One parametrised engine for both games, not one function per game as the proposal planned (`simulate_czn()`, `simulate_endfield()`, `simulate_hsr()`, proposal §5). Game differences are only in the parameter dicts (source: gacha_sim.py, HSR_params / AE_params; ADR/ADR-003_project_scope.md, Games: "adding it later only needs a new parameter set").
- Scope: HSR and Arknights: Endfield, limited character banners; CZN and duplicate refunds dropped (source: ADR/ADR-003_project_scope.md, Decision).

### 1b. State variables of `GachaSystem` (source: gacha_sim.py, GachaSystem.__init__)

| Variable | Initial | Meaning | Changed by | Kept by `new_season()`? |
|---|---|---|---|---|
| `pity` | 0 | regular pulls since the last top-rarity drop ($\pi$) | +1 every regular pull; set to 0 on any top-rarity drop (won or lost) and on the Endfield pull-120 guarantee | kept |
| `guaranteed` | False | next top-rarity drop is featured ($g$); set after a lost 50/50 only if $\gamma$ = True (HSR) | `wins_featured` | kept |
| `tokens` | 0 | Endfield potential tokens from the 240, 480, … milestones; never add copies | `claim_bonus` | kept |
| `pull_number` | 0 | regular pulls on the current banner ($n$); milestones and the 120 guarantee are checked against it | +1 every regular pull | reset to 0 |
| `featured_copy` | 0 | featured copies this banner, from regular + urgent drops | `record_win`, `record_extra_win` | reset |
| `won_featured_on_regular_pull` | False | a featured copy came from a regular pull (urgent wins do not count), used by the 120 guarantee | `record_win` | reset |
| `first_copy_milestone` | None | `pull_number` at the first featured copy; an urgent win records the triggering regular pull (30 or 60) | `record_win`, `record_extra_win` | reset |
| `extra_pull_count` | 0 | urgent (free) pulls executed this banner | `urgent_pulls` | reset |
| `history` | [] | list of (`pull_number`, won) for each regular top-rarity drop | `record_history` | reset |
| `extra_history` | [] | list of (`pull_number`, urgent index, won) for urgent drops | `record_extra_history` | reset |
| `season` | 0 | banner counter | `new_season` (+1) | incremented |
| `failsafe5050` | constructor arg | flag $F$ | — | — |

- Carryover verified by tracing: `new_season()` keeps `guaranteed`, `pity`, `tokens`; resets `extra_history`, `extra_pull_count`, `featured_copy`, `first_copy_milestone`, `history`, `pull_number`, `won_featured_on_regular_pull` (source: engine_diagrams.py, carryover_after_new_season; re-run for HSR and Endfield, same result for both).
- Reason pity and guarantee carry: they carry between banners in both games; tokens are kept by the player; `pull_number` reset restarts the milestones and the 120 guarantee (source: ADR/ADR-001_gacha_sim_fixes.md, "Starting a new banner").
- `history`/`extra_history` are cleared because their pull numbers restart, so callers must read them before `new_season()` (source: ADR/ADR-001_gacha_sim_fixes.md, same section).

### 1c. Per-pull chance equation (source: gacha_sim.py, current_rate and pull)
- Code computes the rate from pity **before** the increment, then increments `pull_number` and `pity`, then tests hard pity on the incremented pity.
- Rate as coded:
$$
r(\pi) = \min\Bigl(b + \mathbf{1}[s \neq \text{None},\ \pi \ge s]\,(\pi - s)\,\delta,\ 1\Bigr)
$$
- Drop rule on the pull with pity-before $\pi$ (after increment, pity $= \pi+1 = k$):
$$
\text{drop} \iff k \ge H \ \text{ or } \ U < r(\pi), \qquad U \sim \mathrm{Uniform}(0,1)\ (\texttt{random.random()})
$$
- Same rule indexed by pull since last drop, $k = \pi + 1$ (as used in simulations.py, chance_on_pull):
$$
p_k = \begin{cases} 1, & k \ge H \\ \min\bigl(b + \delta\,\max(0,\ k-1-s),\ 1\bigr), & k < H,\ s \neq \text{None} \\ b, & k < H,\ s = \text{None}\end{cases}
$$
- Offset: at $\pi = s$ the bonus is $(s-s)\delta = 0$, so the first boosted pull is $k = s + 2$ (source: ADR/ADR-001_gacha_sim_fixes.md, bug 6 "Kept as is"; simulations.py, soft_pity_start_for_first_boost returns first_boosted_pull − 2).
- Worked values (computed from `chance_on_pull`, re-run for this pack):
  - Endfield baseline ($b$ = 0.008, $s$ = 65, $\delta$ = 0.05, $H$ = 80): pulls 1–66 at 0.8%; pull 67 at 5.8%; +5 points per pull up to pull 79 at 65.8%; pull 80 forced.
  - HSR first boost 74 ($s$ = 72, $\delta$ = 0.06): pulls 1–73 at 0.6%; pull 74 at 6.6%; pull 89 at 96.6%; pull 90 forced.
  - HSR baseline: 0.6% on pulls 1–89, pull 90 forced.
- Rate cap `min(..., 1)` added in ADR-001 bug 7; ADR notes it never exceeded 1 in practice (source: ADR/ADR-001_gacha_sim_fixes.md, bug 7).

### 1d. Waiting time to a top-rarity drop (exact formulas the code uses as checks)
- Distribution of $K$ = pull index of the next drop:
$$
P(K = k) = p_k \prod_{j=1}^{k-1} (1 - p_j), \qquad k = 1, \dots, H
$$
- Exact mean (source: simulations.py, exact_average_pity):
$$
E[K] = \sum_{k=1}^{H} \prod_{j=1}^{k-1} (1 - p_j)
$$
  Values: HSR 69.70, HSR first boost 74 62.30, HSR first boost 75 62.92, HSR first boost 76 63.55, Endfield 54.47, Endfield first boost 66 53.90 (re-run of `exact_average_pity`; the rounded values also appear in the validation table below as "expected").
- Chance of reaching hard pity (source: engine_diagrams.py, chance_of_reaching_hard_pity):
$$
P(K = H) = \prod_{j=1}^{H-1} (1 - p_j)
$$
  Values (re-run): HSR 0.585 ($0.994^{89}$); HSR first boost 74 $7.2\times10^{-8}$; first boost 75 $2.1\times10^{-6}$; first boost 76 $2.2\times10^{-5}$; Endfield $1.0\times10^{-3}$; Endfield first boost 66 $3.0\times10^{-4}$.

### 1e. Featured decision (source: gacha_sim.py, wins_featured)
- Order of checks on every top-rarity drop (regular, hard-pity, or urgent; one method for all):
  1. If $g$ = True: clear it, featured.
  2. Else featured with probability $q$.
  3. Else, if $F$: featured with probability $1/(1+m)$ (failsafe: featured kept in the loss pool).
  4. Else lost; set $g \leftarrow \gamma$ (HSR True, Endfield False).
- Probability an unguaranteed drop is featured:
$$
w = q + F\,(1-q)\,\frac{1}{1+m}
$$
  HSR: $0.5 + 0.5\cdot\tfrac18 = 0.5625$; Endfield: $0.5 + 0.5\cdot\tfrac19 \approx 0.5556$ (source: ADR/ADR-001_gacha_sim_fixes.md, bug 14; memory.md "failsafe … 56.25% HSR, 55.6% Endfield").
- Hard pity only forces a top-rarity drop; it still goes through the 50/50 (source: ADR/ADR-001_gacha_sim_fixes.md, bug 4).

### 1f. Endfield-only mechanics
- **120 first-featured guarantee** (source: gacha_sim.py, first_featured_guarantee_due and pull): if $n = 120$ and `won_featured_on_regular_pull` is False, pull 120 gives the featured character and resets pity. This check runs before the hard-pity/random check. Urgent-pull wins do not use it up. Resets per banner via `pull_number` (source: ADR/ADR-001_gacha_sim_fixes.md, bug 10). Assumption that the forced drop resets pity follows the Talos Wiki; still an open question (ADR-001, Open questions).
- **Milestones** (source: gacha_sim.py, AE_params bonus_pull and claim_bonus): checked after the regular pull's result, against $n$:
  - $n$ = 30 and $n$ = 60: urgent ten-pull, `urgent_pulls(min(10, urgent_pull_limit))`.
  - $n$ = 240, 480, …, 2400 (10 entries): `tokens += 1`.
- **Urgent pulls** (source: gacha_sim.py, urgent_pulls): each at rate $b$ (no soft/hard pity), do not change `pity` or `pull_number`, same `wins_featured` check; `extra_pull_count += 1` each.
- Simplification: the 60-pull reward is really ten next-banner tickets; modelled as an immediate urgent ten-pull, ruled not to matter for the project's questions (source: ADR/ADR-001_gacha_sim_fixes.md, bug 9; memory.md).
- First-copy counting: first-copy pull is counted in regular pulls; an urgent win counts as the regular pull that triggered it (30 or 60) (source: memory.md; ADR-001 bug 12).

### 1g. Representations
- **Markov chain on (pity, guarantee)**, for regular pulls only. State $X = (\pi, g)$, $\pi \in \{0,\dots,H-1\}$, $g \in \{0,1\}$; $h_\pi = p_{\pi+1}$:
$$
\begin{aligned}
(\pi, g) &\to (\pi+1, g) && \text{w.p. } 1 - h_\pi \\
(\pi, 1) &\to (0, 0) && \text{w.p. } h_\pi \quad \text{(guaranteed featured)}\\
(\pi, 0) &\to (0, 0) && \text{w.p. } h_\pi\, w \quad \text{(won)}\\
(\pi, 0) &\to (0, \gamma) && \text{w.p. } h_\pi\,(1-w) \quad \text{(lost)}
\end{aligned}
$$
  - HSR ($\gamma$ = 1): two copies of the pity chain, N (no guarantee) and G (guaranteed).
  - Endfield ($\gamma$ = 0): $g$ is always 0, one chain. The 120 guarantee and milestones depend on $n$ and `won_featured_on_regular_pull`, so the full Endfield state needs $(\pi, n, \text{won-regular flag})$ and the chain is not time-homogeneous in $(\pi, g)$ alone (fact from gacha_sim.py, first_featured_guarantee_due / claim_bonus).
- **Lumped zone diagrams** (N/G × base/soft/hard). Zone of a pull from pity-before $\pi$: hard if $\pi+1 \ge H$; soft if $r(\pi) > b$; else base (source: engine_diagrams.py, zone_before_pull). Diagram edge percentages are traced frequencies (4,000 banners × 160 pulls, seed 305; source: engine_diagrams.py, TRACE_BANNERS / PULLS_PER_TRACED_BANNER / TRACE_SEED), not exact transition probabilities.
  - `diagrams/pity_states_HSR.png`: 4 states (N_base pulls 1–89, N_hard pull 90, G_base, G_hard), 9 transitions; e.g. N_base→G_base "drop, lost 50/50 0.30%", N_hard→G_base 50.35%, G_hard→N_base 100% (source: diagrams/pity_states_HSR.json).
  - `diagrams/pity_states_HSR_first_boost_74.png`: 4 states (N_base pulls 1–73, N_soft pulls 74–86, G_base, G_soft), 11 transitions; no hard-pity state observed (source: diagrams/pity_states_HSR_first_boost_74.json).
  - `diagrams/pity_states_Endfield.png`: 3 states (N_base pulls 1–66, N_soft 67–79, N_hard 80), 6 transitions; includes "first-copy guarantee pull, featured" events (source: diagrams/pity_states_Endfield.json).
  - Each also has `.dot`, `.mmd` (Mermaid) and `.json` versions in `diagrams/`.
- **Flowchart** `diagrams/pull_flowchart.png`: `pull()` → rate → increment → 120-guarantee check → drop check → pity reset → guarantee / 50/50 / failsafe → win/loss → `claim_bonus()` → urgent pulls or token (source: engine_diagrams.py, pull_flowchart_dot).
- **Banner timelines** `diagrams/banner_timeline_HSR.png`, `diagrams/banner_timeline_Endfield.png`: events by regular pull number (Endfield: urgent pulls at 30 and 60, tokens at 240/480, first copy certain by 120) plus the `new_season()` keep/reset box (source: engine_diagrams.py, trace_banner_timeline / timeline_dot).
- Optional: `results/01_pull_chance.png` shows $p_k$ per model against the observed per-pull rate from tracker data.

### 1h. Algorithms (pseudocode-level; source file in brackets)

**`pull(urgent_pull_limit = 10)`** [gacha_sim.py, GachaSystem.pull]
```
r ← current_rate()                       # uses pity BEFORE the increment
pull_number ← pull_number + 1
pity ← pity + 1
if first_featured_guarantee_due():       # Endfield: pull_number = 120 and no regular featured win
    pity ← 0; record_win(); record_history(won)
else if pity ≥ H or U < r:
    pity ← 0                              # on every drop, won or lost
    if wins_featured(): record_win(); record_history(won)
    else: record_history(lost)
claim_bonus(urgent_pull_limit)            # milestones by pull_number
```
`claim_bonus(limit)`: if `pull_number` is a milestone → reward 10: `urgent_pulls(min(10, limit))`; reward "char": `tokens += 1`.
`urgent_pulls(c)`: repeat c times: `extra_pull_count += 1`; if `U < b`: `wins_featured()` → `record_extra_win()` + extra history, else extra history (lost).

**One patch, `play_patch(engine, x, accounting, saved)`** [simulations.py]
```
paid ← saved + x
limit ← x if accounting = A else ∞
attempts ← 0; regular ← 0
while attempts < limit and paid > 0:
    u_limit ← min(10, limit − attempts − 1) if A else 10     # reserve 1 attempt for the regular pull
    engine.pull(urgent_pull_limit = u_limit)
    paid ← paid − 1; regular ← regular + 1
    attempts ← attempts + 1 + (urgent pulls just executed)
return copies, first_copy_pull, attempts, regular, urgent_pulls, paid_pulls_left = paid
```
- A: total attempts (regular + urgent) capped at $x$; urgent pulls that don't fit are never simulated (Nguyen's `urgent_pull_limit` truncation, commit cdd08c9). Example: budget 31 → 30 regular + 1 urgent (source: ADR/ADR-003_project_scope.md, "What accounting A and B mean now").
- B: spends all $x$ paid pulls; urgent pulls come on top.
- HSR has no free pulls, so A = B; the code runs only A for HSR and copies it to the B rows with note "same as A: no free pulls in this game" (source: simulations.py, run_budget_experiment / has_free_pulls).
- Under A, paid pulls displaced by urgent pulls are carried as `saved` but the per-patch cap is still $x$: Endfield 55.6% featured, Monthly Pass, 31 pulls, A: average paid pulls left after patch 1 1.0 (source: results/04_budget_results.csv, Endfield 55.6% featured / Monthly Pass / 31 / A / 1, average_paid_pulls_left); after patch 2 2.0 (source: results/04_budget_results.csv, Endfield 55.6% featured / Monthly Pass / 31 / A / 2, average_paid_pulls_left).

**One trial, `two_patch_trial(model, x, accounting)`** [simulations.py]
```
engine ← GachaSystem(params, failsafe); saved ← 0
for patch in 1..2:                         # PATCH_COUNT = 2
    if patch > 1: engine.new_season()      # keeps pity, guarantee, tokens
    result ← play_patch(engine, x, accounting, saved)
    saved ← result.paid_pulls_left
return [result_patch1, result_patch2]
```
- Other trial functions: `unlimited_first_copy_trial` (pull until first copy, no budget), `pity_at_drop_trial` (pity at the first top-rarity drop), `urgent_comparison_trial` (Endfield, paired first-drop waits with urgent pulls excluded vs included) (source: simulations.py).

**Monte Carlo loop** [monte_carlo_sim.py + simulations.py, run_budget_experiment]
```
SEED ← 6767 + Σ ord(c) over "HUSS! HUSS! HUSS!" = 7899
for each model, each (budget type, x):
    seed ← seed_from_labels(SEED, model name, budget type, x)
    for accounting in {A, B}:              # same seed for A and B (paired comparison)
        trials ← run_trials(lambda: two_patch_trial(model, x, accounting), N, seed)
    for each patch: summarize (below)
```
- `run_trials`: `random.seed(seed)` on the global generator, then calls the trial function $N$ times; global generator because `GachaSystem.pull_helper` calls `random.random()` directly (source: ADR/ADR-002_monte_carlo_module.md, Running trials).
- `seed_from_labels`: seed = first 16 hex digits (64 bits) of SHA-256 of `"base|label1|label2|…"`, as an integer; each scenario gets its own repeatable stream, adding scenarios doesn't shift old ones; Python `hash` rejected because it changes between runs for strings (source: monte_carlo_sim.py, seed_from_labels; ADR-002).
$$
\text{seed} = \Bigl\lfloor \mathrm{SHA256}(\text{labels}) / 2^{192} \Bigr\rfloor
$$
- Trial counts: $N$ = 10,000 per configuration (source: gacha_sim.py, NUM_TRIALS); 100,000 drops per model for the pity comparison (source: simulations.py, PITY_TRIALS); 40,000 for the geometric check (source: simulations.py, GEOMETRIC_TRIALS).

**Statistics** (source: monte_carlo_sim.py; $z = 1.96$)
- Proportion with Wilson 95% interval (`proportion_with_confidence`), $\hat p = S/N$:
$$
\tilde p = \frac{\hat p + \frac{z^2}{2N}}{1 + \frac{z^2}{N}}, \qquad
\text{margin} = \frac{z\sqrt{\frac{\hat p(1-\hat p)}{N} + \frac{z^2}{4N^2}}}{1 + \frac{z^2}{N}}, \qquad
[\max(\tilde p - \text{margin}, 0),\ \min(\tilde p + \text{margin}, 1)]
$$
  Used for: chance of $\ge 1$ featured copy within budget. Chosen over $\hat p \pm z\sqrt{\hat p(1-\hat p)/N}$ because some budgets give chances near 0% or 100% (ADR-002, Statistics).
- Mean with normal-approximation 95% interval (`mean_with_confidence`):
$$
\bar X \pm z\,\frac{s}{\sqrt N}, \qquad s^2 = \frac{1}{N-1}\sum_{i=1}^N (X_i - \bar X)^2
$$
  Used for: expected duplicates $E[\max(\text{copies}-1, 0)]$, mean first-copy pull.
- Percentiles 50/75/90/95 via `numpy.percentile` (default linear interpolation) (`percentiles`, `summarize`).
- Empirical CDF from a count histogram $\{v: c_v\}$: $\hat F(v) = \sum_{u \le v} c_u / \sum_u c_u$ (`cumulative_distribution`).
- KS distance on the shared support $v_1 < \dots < v_M$ (`kolmogorov_smirnov_distance`):
$$
D_{KS} = \max_i \bigl|F_1(v_i) - F_2(v_i)\bigr|
$$
- Wasserstein-1 distance, in pulls (`wasserstein_distance`):
$$
W_1 = \sum_{i=1}^{M-1} \bigl|F_1(v_i) - F_2(v_i)\bigr|\,(v_{i+1} - v_i)
$$
  Both take count histograms, because the observed HSR data is aggregate counts per pity value; distances reported, not p-values (millions of self-selected tracker records) (source: ADR/ADR-002_monte_carlo_module.md, Comparing distributions).
- Sample-size formulas (`trials_needed_for_proportion`, `trials_needed_for_mean`):
$$
N_p = \Bigl\lceil \frac{z^2\,p(1-p)}{E^2} \Bigr\rceil, \qquad N_\mu = \Bigl\lceil \Bigl(\frac{z\sigma}{E}\Bigr)^2 \Bigr\rceil
$$
  $E$ = ±1%, $p$ = 0.5 gives 9,604 (source: ADR/ADR-002_monte_carlo_module.md, How we tested it) — supports $N$ = 10,000.
- `running_mean` (mean after each trial) exists to check convergence (ADR-002 table).
- Per-patch outputs (source: simulations.py, summarize_patch): chance of featured % + Wilson CI; first-copy mean/median/p75/p90/p95 among successes; expected dupes + CI; % of trials with 0/1/2/3+ copies; average attempts, urgent pulls, paid pulls left.

### 1i. Parameter table (source: gacha_sim.py, HSR_params / AE_params; fact_sheet.md "Engine parameters")

| Parameter | Symbol | HSR | Endfield | Unit | Source of the value |
|---|---|---|---|---|---|
| `base_rate` | $b$ | 0.006 | 0.008 | probability per pull | proposal §4 rules: HoYoverse help center [4]; Gryphline notices [2],[3] |
| `soft_pity_start` | $s$ | None (no soft pity in baseline) | 65 (first boosted pull 67) | pity value | HSR: not published, ADR-001 bug 15; Endfield: Game8 numbers point to 65, Talos Wiki says 66 (ADR-001 bug 6) |
| `soft_pity_step` | $\delta$ | 0.06 (used only by the variants) | 0.05 | probability per pull | HSR: community rumour "6% after pull 74" (proposal §4, ref [7]); Endfield: gacha_sim.py value, no source in code |
| `hard_pity` | $H$ | 90 | 80 | pulls | proposal §4 rules |
| `featured_prob` | $q$ | 0.5 | 0.5 | probability | proposal §4 rules |
| `number_of_other_high_quality_char` | $m$ | 7 | 8 | characters | gacha_sim.py; only used by the failsafe |
| `guarantee_after_loss` | $\gamma$ | True | False | — | ADR-001 bug 5 |
| `first_featured_guarantee` | — | None | 120 | regular pulls | proposal §4; ADR-001 bug 10 |
| `bonus_pull` milestones | — | None | 30, 60 → urgent ten-pull; 240, 480, …, 2400 → token | regular pulls | proposal §4; ADR-001 bugs 8, 9, 11 |
| `pull_budget` F2P | $x$ | 100 | 21 | pulls per patch | HSR: uu-top.com/en/blog/honkai-star-rail-4-6-pull-count; Endfield: playerauctions.com pity-system guide (URLs in gacha_sim.py comments; commit 5832567) |
| `pull_budget` Monthly Pass | $x$ | 125 | 31 | pulls per patch | same as above |
| Equal-pull budgets | $x$ | 40, 80, 120, 160, 200, 240 | same | pulls per patch | simulations.py, EQUAL_BUDGETS |
| Patches per trial | — | 2 | 2 | — | simulations.py, PATCH_COUNT |
| Accounting versions | — | A, B (B = A) | A, B | — | simulations.py, ACCOUNTING_VERSIONS |
| Trials | $N$ | 10,000 | 10,000 | — | gacha_sim.py, NUM_TRIALS |
| Base seed | — | 7899 | 7899 | — | gacha_sim.py, SEED (6767 + Σ ord of "HUSS! HUSS! HUSS!") |
| Diagram trace seed | — | 305 | 305 | — | engine_diagrams.py, TRACE_SEED |
| Observed data | — | Star Rail Station, 16,777,012 five-star results at pity 1–90 | TrackMyPulls, 30,119 six-star pity observations | — | README.md; files in simulations.py HSR_OBSERVED_FILE / ENDFIELD_OBSERVED_FILE |

### 1j. Model variants (source: simulations.py, MODELS; fact_sheet.md "Models")

| Model | Game | Change from baseline | First boosted pull | Why it exists |
|---|---|---|---|---|
| HSR | HSR | — | none | baseline, published rules only |
| HSR first boost 74 | HSR | `soft_pity_start` = 72 | 74 | community soft-pity hypothesis (proposal §4) |
| HSR first boost 75 | HSR | `soft_pity_start` = 73 | 75 | sensitivity to where the boost starts (ADR-001 bug 6) |
| HSR first boost 76 | HSR | `soft_pity_start` = 74 | 76 | = rumour value 74 put straight into the code formula |
| HSR 56.25% featured | HSR | `failsafe5050` = True | none | "featured kept in the 50/50 loss" rumour (proposal §4) |
| Endfield | Endfield | — | 67 | baseline ($s$ = 65) |
| Endfield first boost 66 | Endfield | `soft_pity_start` = 64 | 66 | Talos Wiki value (ADR-001 bug 6) |
| Endfield 55.6% featured | Endfield | `failsafe5050` = True | 67 | failsafe tested on Endfield too (ADR-001 bug 14) |

- Variants set the first boosted pull directly via `soft_pity_start_for_first_boost(pull) = pull − 2` (source: simulations.py; memory.md).

---

## 2. Submit any programs or relevant software files
What this part has to show: the code that implements the model (rubric "Model implementation", "Use of technology").

| File | Lines | Role |
|---|---|---|
| `gacha_sim.py` | 144 | engine: `GachaSystem`, `HSR_params`, `AE_params`, `NUM_TRIALS`, `SEED` |
| `monte_carlo_sim.py` | 131 | game-agnostic Monte Carlo math: seeding, trial loop, Wilson/mean CIs, percentiles, histograms/CDFs, KS, Wasserstein, sample-size formulas |
| `simulations.py` | 749 | experiments: `MODELS`, trial functions, budgets, accounting A/B, two patches, validation checks, observed-data comparison, CSV/PNG output to `results/` |
| `engine_diagrams.py` | 382 | traces the engine and draws `diagrams/` (state charts, flowchart, banner timelines); compares traced charts with `diagrams/intended/*.json` and exits with an error on any difference |
| `test_budget_accounting.py` | 61 | 3 unit tests for accounting A/B caps and urgent-pull counting (added in cdd08c9) |
| `diagrams/intended/HSR.json`, `HSR_first_boost_74.json`, `Endfield.json` | — | hand-written intended state machines |
| `starrailstation_data_2026-12-04/download.py`, `trackmypulls_endfield_data_2026-12-04/download.py` | — | standard-library downloaders for the observed data (README.md) |
| `results/` | — | all outputs (00–07) |

- Line counts from `wc -l` on the working tree.
- Run commands (from argparse in each file): `python simulations.py [--trials 10000] [--seed 7899] [--output results]`; `python engine_diagrams.py [--seed 305]`; `python -m unittest test_budget_accounting`.
- Dependencies: Python standard library (`random`, `hashlib`, `csv`, `json`), NumPy, Matplotlib; Graphviz `dot` optional for PNGs (engine_diagrams.py, render). Framework venv had numpy 2.5.5, matplotlib 3.11.2 (source: _agent_framework/log.md).
- Technology choices vs proposal: proposal planned a Jupyter Notebook and NumPy/Matplotlib/SciPy; SciPy not used, formulas written out "to keep the math visible for the Task 2 write-up" and because SciPy's KS expects raw samples, not count histograms (source: ADR/ADR-002_monte_carlo_module.md, Alternatives considered). First commit ebcc584 had `Gacha_Modeling.ipynb`; removed in 168fc1b (source: _agent_framework/workspace/history.md).

---

## 3. Process for developing the model (at least one paragraph)
What this part has to show: the development story (rubric "Quality of writing").
**[Group answers in own words]** Facts, in time order (source: _agent_framework/workspace/history.md unless noted):
- Dec 2: ebcc584 first commit (Nguyen Do): notebook, `gacha_model.py` (371 lines), `test_gacha_model.py`, `income_ledgers.json`, results. 168fc1b replaced these with a 25-line `gacha_sim.py` (parameters). 03257d8 "pull logic done" (+101 lines).
- Dec 3: 5844456 added `monte_carlo_simulation.py` (671 lines) with its own game rules; 195c427 added `task2_model_data.py` (603 lines) and set Endfield soft pity start to 66; fe14577 applied first ADR-001 fixes; f33e1a3 first full results (10,000 trials, 25/25 checks).
- Dec 4: b6c0a1c HSR public pull data; f59e10b reverted to 03257d8 keeping only the HSR data (removed the 671-line module, `task2_model_data.py`, ADR-001, `task2_results/`).
- Dec 4: 892d00e and 11b36c0 fixed the two crash bugs; 0cb569c re-applied the engine fixes with ADR-001; aa24398 `monte_carlo_sim.py` + ADR-002; c66643a ADR-003 (scope); c0521dc `simulations.py`; 5832567 sourced pull budgets; 8a47e11/e9e437d `engine_diagrams.py` and diagrams; cdd08c9 accounting-A urgent-pull truncation, urgent-pull comparison, `test_budget_accounting.py`, full results.
- Decisions recorded as ADRs (ADR-001 engine, ADR-002 Monte Carlo layer, ADR-003 scope) before the experiments file was written.
- Final run: 36 of 36 validation checks pass (source: results/00_headline_numbers.txt).

## 4. Why did you choose the approach you did?
What this part has to show: justification of the mathematical approach (rubric "Description of mathematical approach").
**[Group answers in own words]** Facts:
- Proposal reasoning: pulls are "not a series of independent Bernoulli trials"; pity, 50/50 + guarantee, refunds, milestones and carryover interact on every attempt (source: Monte Carlo Modeling of Gacha Systems.txt, §3).
- What has a closed form: the single-drop waiting time $K$ (1d) and its mean; the code computes them exactly but only uses them as checks (simulations.py, exact_average_pity).
- What breaks a simple closed form (from the model structure): HSR guarantee doubles the state space (1g); Endfield's 120 guarantee and 30/60 urgent pulls depend on $n$, not $\pi$; urgent drops don't reset pity; budgets cap attempts (A) or add free pulls (B); two patches carry pity/guarantee; outputs needed are full distributions (percentiles, copy shares, duplicates), not only means.
- Monte Carlo gives every metric from one engine; uncertainty is quantified with Wilson/mean CIs at $N$ = 10,000 (9,604 needed for ±1% at $p$ = 0.5; ADR-002).
- Three-layer split so pull rules exist in one place: the reverted `monte_carlo_simulation.py` had its own copy of the rules, so "a fix in one didn't reach the other" (source: ADR/ADR-002_monte_carlo_module.md, Context; commit f59e10b). Consequence: Monte Carlo layer testable on known-answer problems (ADR-002, Consequences).
- One parametrised class instead of per-game functions: shared pity/guarantee/milestone logic; a new game = a new parameter dict (ADR-003, Games).
- Distances (KS, Wasserstein) instead of p-values for the observed-data comparison (ADR-002).
- Global RNG seeding instead of per-trial generators so the engine didn't need changing (ADR-002, Alternatives considered).

## 5. How did you test your model?
What this part has to show: verification and validation (rubric "Model implementation: correct").

### 5a. Validation checks run with every full simulation (results/05_validation_checks.csv; 36 rows, all PASS)
Pass rules (source: simulations.py, geometric_check / model_checks / budget_check_rows):
- Geometric: exact $1-(1-0.02)^{50}$ must lie inside the simulated Wilson 95% interval (40,000 trials, no pity, featured_prob 1).
- Longest wait ≤ $H$; average pity within $4\times$ standard error of the exact $E[K]$ (1d); first boosted pull equals $s+2$ (or none); slowest first copy ≤ cap.
- Accounting: A never exceeds the budget; B leaves no paid pulls; B attempts − budget ≥ 0.

| # | Check | Model | Expected | Simulated | Result |
|---|---|---|---|---|---|
| 1 | No pity, 2% per pull: chance of a drop within 50 pulls | test case | 0.6358 (source: results/05_validation_checks.csv, test case, expected) | 0.6361 (95% 0.6314-0.6408) (csv cell is text; row model = test case) | PASS |
| 2 | Longest wait for a top-rarity drop | HSR | at most 90 (hard pity; source: gacha_sim.py, HSR_params hard_pity) | 90 (source: results/05_validation_checks.csv, Longest wait for a top-rarity drop / HSR, simulated) | PASS |
| 3 | Average pity at a top-rarity drop vs exact value from the rate curve | HSR | 69.7 (source: results/05_validation_checks.csv, Average pity at a top-rarity drop vs exact value from the rate curve / HSR, expected) | 69.76 (source: results/05_validation_checks.csv, Average pity at a top-rarity drop vs exact value from the rate curve / HSR, simulated) | PASS |
| 4 | First pull with a soft-pity boost | HSR | none (soft_pity_start = None; source: gacha_sim.py, HSR_params) | none (csv cell is text; row: First pull with a soft-pity boost, model HSR) | PASS |
| 5 | Slowest first featured copy (regular pulls) | HSR | at most 180 (2 × hard pity: lost 50/50 then guaranteed; source: simulations.py, FIRST_COPY_CAPS) | 180 (source: results/05_validation_checks.csv, Slowest first featured copy (regular pulls) / HSR, simulated) | PASS |
| 6 | Longest wait for a top-rarity drop | HSR first boost 74 | at most 90 (hard pity; source: gacha_sim.py, HSR_params hard_pity) | 89 (source: results/05_validation_checks.csv, Longest wait for a top-rarity drop / HSR first boost 74, simulated) | PASS |
| 7 | Average pity at a top-rarity drop vs exact value from the rate curve | HSR first boost 74 | 62.3 (source: results/05_validation_checks.csv, Average pity at a top-rarity drop vs exact value from the rate curve / HSR first boost 74, expected) | 62.37 (source: results/05_validation_checks.csv, Average pity at a top-rarity drop vs exact value from the rate curve / HSR first boost 74, simulated) | PASS |
| 8 | First pull with a soft-pity boost | HSR first boost 74 | 74 (source: results/05_validation_checks.csv, First pull with a soft-pity boost / HSR first boost 74, expected) | 74 (source: results/05_validation_checks.csv, First pull with a soft-pity boost / HSR first boost 74, simulated) | PASS |
| 9 | Slowest first featured copy (regular pulls) | HSR first boost 74 | at most 180 (2 × hard pity: lost 50/50 then guaranteed; source: simulations.py, FIRST_COPY_CAPS) | 166 (source: results/05_validation_checks.csv, Slowest first featured copy (regular pulls) / HSR first boost 74, simulated) | PASS |
| 10 | Longest wait for a top-rarity drop | HSR first boost 75 | at most 90 (hard pity; source: gacha_sim.py, HSR_params hard_pity) | 89 (source: results/05_validation_checks.csv, Longest wait for a top-rarity drop / HSR first boost 75, simulated) | PASS |
| 11 | Average pity at a top-rarity drop vs exact value from the rate curve | HSR first boost 75 | 62.92 (source: results/05_validation_checks.csv, Average pity at a top-rarity drop vs exact value from the rate curve / HSR first boost 75, expected) | 63.0 (source: results/05_validation_checks.csv, Average pity at a top-rarity drop vs exact value from the rate curve / HSR first boost 75, simulated) | PASS |
| 12 | First pull with a soft-pity boost | HSR first boost 75 | 75 (source: results/05_validation_checks.csv, First pull with a soft-pity boost / HSR first boost 75, expected) | 75 (source: results/05_validation_checks.csv, First pull with a soft-pity boost / HSR first boost 75, simulated) | PASS |
| 13 | Slowest first featured copy (regular pulls) | HSR first boost 75 | at most 180 (2 × hard pity: lost 50/50 then guaranteed; source: simulations.py, FIRST_COPY_CAPS) | 169 (source: results/05_validation_checks.csv, Slowest first featured copy (regular pulls) / HSR first boost 75, simulated) | PASS |
| 14 | Longest wait for a top-rarity drop | HSR first boost 76 | at most 90 (hard pity; source: gacha_sim.py, HSR_params hard_pity) | 90 (source: results/05_validation_checks.csv, Longest wait for a top-rarity drop / HSR first boost 76, simulated) | PASS |
| 15 | Average pity at a top-rarity drop vs exact value from the rate curve | HSR first boost 76 | 63.55 (source: results/05_validation_checks.csv, Average pity at a top-rarity drop vs exact value from the rate curve / HSR first boost 76, expected) | 63.57 (source: results/05_validation_checks.csv, Average pity at a top-rarity drop vs exact value from the rate curve / HSR first boost 76, simulated) | PASS |
| 16 | First pull with a soft-pity boost | HSR first boost 76 | 76 (source: results/05_validation_checks.csv, First pull with a soft-pity boost / HSR first boost 76, expected) | 76 (source: results/05_validation_checks.csv, First pull with a soft-pity boost / HSR first boost 76, simulated) | PASS |
| 17 | Slowest first featured copy (regular pulls) | HSR first boost 76 | at most 180 (2 × hard pity: lost 50/50 then guaranteed; source: simulations.py, FIRST_COPY_CAPS) | 174 (source: results/05_validation_checks.csv, Slowest first featured copy (regular pulls) / HSR first boost 76, simulated) | PASS |
| 18 | Longest wait for a top-rarity drop | HSR 56.25% featured | at most 90 (hard pity; source: gacha_sim.py, HSR_params hard_pity) | 90 (source: results/05_validation_checks.csv, Longest wait for a top-rarity drop / HSR 56.25% featured, simulated) | PASS |
| 19 | Average pity at a top-rarity drop vs exact value from the rate curve | HSR 56.25% featured | 69.7 (source: results/05_validation_checks.csv, Average pity at a top-rarity drop vs exact value from the rate curve / HSR 56.25% featured, expected) | 69.72 (source: results/05_validation_checks.csv, Average pity at a top-rarity drop vs exact value from the rate curve / HSR 56.25% featured, simulated) | PASS |
| 20 | First pull with a soft-pity boost | HSR 56.25% featured | none (soft_pity_start = None; source: gacha_sim.py, HSR_params) | none (csv cell is text; row: First pull with a soft-pity boost, model HSR 56.25% featured) | PASS |
| 21 | Slowest first featured copy (regular pulls) | HSR 56.25% featured | at most 180 (2 × hard pity: lost 50/50 then guaranteed; source: simulations.py, FIRST_COPY_CAPS) | 180 (source: results/05_validation_checks.csv, Slowest first featured copy (regular pulls) / HSR 56.25% featured, simulated) | PASS |
| 22 | Longest wait for a top-rarity drop | Endfield | at most 80 (hard pity; source: gacha_sim.py, AE_params hard_pity) | 80 (source: results/05_validation_checks.csv, Longest wait for a top-rarity drop / Endfield, simulated) | PASS |
| 23 | Average pity at a top-rarity drop vs exact value from the rate curve | Endfield | 54.47 (source: results/05_validation_checks.csv, Average pity at a top-rarity drop vs exact value from the rate curve / Endfield, expected) | 54.57 (source: results/05_validation_checks.csv, Average pity at a top-rarity drop vs exact value from the rate curve / Endfield, simulated) | PASS |
| 24 | First pull with a soft-pity boost | Endfield | 67 (source: results/05_validation_checks.csv, First pull with a soft-pity boost / Endfield, expected) | 67 (source: results/05_validation_checks.csv, First pull with a soft-pity boost / Endfield, simulated) | PASS |
| 25 | Slowest first featured copy (regular pulls) | Endfield | at most 120 (120-pull first-featured guarantee; source: simulations.py, FIRST_COPY_CAPS) | 120 (source: results/05_validation_checks.csv, Slowest first featured copy (regular pulls) / Endfield, simulated) | PASS |
| 26 | Longest wait for a top-rarity drop | Endfield first boost 66 | at most 80 (hard pity; source: gacha_sim.py, AE_params hard_pity) | 80 (source: results/05_validation_checks.csv, Longest wait for a top-rarity drop / Endfield first boost 66, simulated) | PASS |
| 27 | Average pity at a top-rarity drop vs exact value from the rate curve | Endfield first boost 66 | 53.9 (source: results/05_validation_checks.csv, Average pity at a top-rarity drop vs exact value from the rate curve / Endfield first boost 66, expected) | 53.82 (source: results/05_validation_checks.csv, Average pity at a top-rarity drop vs exact value from the rate curve / Endfield first boost 66, simulated) | PASS |
| 28 | First pull with a soft-pity boost | Endfield first boost 66 | 66 (source: results/05_validation_checks.csv, First pull with a soft-pity boost / Endfield first boost 66, expected) | 66 (source: results/05_validation_checks.csv, First pull with a soft-pity boost / Endfield first boost 66, simulated) | PASS |
| 29 | Slowest first featured copy (regular pulls) | Endfield first boost 66 | at most 120 (120-pull first-featured guarantee; source: simulations.py, FIRST_COPY_CAPS) | 120 (source: results/05_validation_checks.csv, Slowest first featured copy (regular pulls) / Endfield first boost 66, simulated) | PASS |
| 30 | Longest wait for a top-rarity drop | Endfield 55.6% featured | at most 80 (hard pity; source: gacha_sim.py, AE_params hard_pity) | 80 (source: results/05_validation_checks.csv, Longest wait for a top-rarity drop / Endfield 55.6% featured, simulated) | PASS |
| 31 | Average pity at a top-rarity drop vs exact value from the rate curve | Endfield 55.6% featured | 54.47 (source: results/05_validation_checks.csv, Average pity at a top-rarity drop vs exact value from the rate curve / Endfield 55.6% featured, expected) | 54.56 (source: results/05_validation_checks.csv, Average pity at a top-rarity drop vs exact value from the rate curve / Endfield 55.6% featured, simulated) | PASS |
| 32 | First pull with a soft-pity boost | Endfield 55.6% featured | 67 (source: results/05_validation_checks.csv, First pull with a soft-pity boost / Endfield 55.6% featured, expected) | 67 (source: results/05_validation_checks.csv, First pull with a soft-pity boost / Endfield 55.6% featured, simulated) | PASS |
| 33 | Slowest first featured copy (regular pulls) | Endfield 55.6% featured | at most 120 (120-pull first-featured guarantee; source: simulations.py, FIRST_COPY_CAPS) | 120 (source: results/05_validation_checks.csv, Slowest first featured copy (regular pulls) / Endfield 55.6% featured, simulated) | PASS |
| 34 | Accounting A: pulls over the budget | all | 0 (source: results/05_validation_checks.csv, Accounting A: pulls over the budget / all, expected) | 0 (source: results/05_validation_checks.csv, Accounting A: pulls over the budget / all, simulated) | PASS |
| 35 | Accounting B: paid pulls left unspent | all | 0 (source: results/05_validation_checks.csv, Accounting B: paid pulls left unspent / all, expected) | 0 (source: results/05_validation_checks.csv, Accounting B: paid pulls left unspent / all, simulated) | PASS |
| 36 | Accounting B: pulls made minus budget (never below 0) | all | at least 0 (source: simulations.py, budget_check_rows) | 0 (source: results/05_validation_checks.csv, Accounting B: pulls made minus budget (never below 0) / all, simulated) | PASS |

### 5b. Engine tests (source: ADR/ADR-001_gacha_sim_fixes.md, How we tested it; run directly on the engine)
- Longest gap between drops (300,000 pulls each): 90 HSR, 80 Endfield.
- Average gap HSR baseline: 69.4 simulated vs 69.7 exact.
- Featured share without a guarantee: HSR 0.512 (expected 0.5), HSR failsafe 0.569 (0.5625), Endfield 0.504 (0.5), Endfield failsafe 0.555 (0.556).
- HSR drops right after a loss: 2,359 of 2,359 featured.
- Slowest first copy, 20,000 trials: 180 HSR (two hard pities), 120 Endfield.
- First boosted pull: 76 for start 74, 67 for start 65 ($s+2$).
- Rate capped at 1 at very high pity; HSR baseline rate at pity 89 = 0.6%.
- Endfield rewards over 480 regular pulls: 20 urgent pulls, 2 tokens.
- All 717 urgent-only winners had `first_copy_milestone` = 30.
- Featured copies = regular + urgent featured wins; tokens add no copies.
- `new_season`, 20,000 HSR trials: pity, guarantee, tokens unchanged; per-banner counters 0; in 4,739 trials carrying a guarantee the next drop was featured every time.
- Endfield second banner: slowest first copy 120 (guarantee resets per banner); 60 pulls give 20 urgent pulls and 1 carried token.

### 5c. Monte Carlo known-answer tests (source: ADR/ADR-002_monte_carlo_module.md, How we tested it)
- Same seed twice → identical trials; same labels → same seed, different labels → different seed.
- 40,000 trials, 2%, 50 pulls: Wilson interval 0.6299–0.6393 contains exact 0.6358.
- 0 successes in 100: interval 0 to 0.037 (inside [0, 1], non-zero width).
- 2,000 samples of 200 from a known mean: 95% interval covered the true mean 94.4% of the time.
- Summary of 1..10: mean 5.5, median 5.5, min 1, max 10, SD matches formula.
- Histogram/probability/CDF match hand values; probabilities sum to 1; CDF ends at 1.
- KS: 0 for same shape, 1 for no overlap. Wasserstein: 1 for a 1-pull shift, 10 for a 10-pull shift.
- Trials for ±1% at $p$ = 0.5: 9,604.
- End-to-end at the time of ADR-002: 10,000 HSR first-copy trials, mean 104.0 (95% 103.0–105.0), median 90, max 180, 55.5% within 90 pulls.

### 5d. Accounting unit tests (source: test_budget_accounting.py; re-run for this pack: 3 tests, OK)
- `test_caps_across_milestones_and_two_patches`: HSR and Endfield, A and B, every budget 1–260, two patches: A attempts = budget; B regular pulls = budget and 0 paid left; attempts = regular + urgent.
- `test_excess_bonus_wins_never_enter_results`: forced outcomes where every urgent pull wins, budget 31: A runs 1 urgent pull (1 copy, 31 attempts, first copy at 30), B runs 10.
- `test_urgent_comparison_counts_events_in_order`: paired waits (regular-only, total attempts) = (80, 31) urgent win, (80, 100) no early drop, (30, 30) regular win at 30.

### 5e. Intended vs traced state machines (source: engine_diagrams.py, compare_with_intended; re-run for this pack, seed 305)
- HSR: 4 states, 9 transitions, 0 differences from `diagrams/intended/HSR.json`.
- Endfield: 3 states, 6 transitions, 0 differences from `diagrams/intended/Endfield.json`.
- HSR first boost 74: 4 states, 11 transitions, 0 differences; 5 intended edges touching hard pity (N_soft→N_hard, N_hard→N_base, N_hard→G_base, G_soft→G_hard, G_hard→N_base) not observed, reported as notes because reaching hard pity has probability $7.2\times10^{-8}$ (below `UNREACHABLE_PROBABILITY` = $10^{-6}$).

### 5f. Comparison with observed data (validation of variants; details belong to Task 3)
- HSR first boost 74 is closest to Star Rail Station data: Wasserstein 2.296 (source: results/06_pity_comparison.csv, HSR first boost 74, wasserstein_distance_pulls) pulls; KS 0.0465 (source: results/06_pity_comparison.csv, HSR first boost 74, ks_distance).
- Endfield first boost 66 is closest to TrackMyPulls data: Wasserstein 7.496 (source: results/06_pity_comparison.csv, Endfield first boost 66, wasserstein_distance_pulls) pulls.
- Suggested figure: results/06_pity_comparison.png.

## 6. What changes or adjustments did you have to make along the way?
What this part has to show: iterations to the model (rubric "Quality of writing").
**[Group answers in own words]** Facts:
- **15 problems found in the first engine** (ADR-001, Context). Two already fixed: `NUM_TRIALS = 10,000` made a tuple (892d00e); milestone code called `.find` on a list, crashing every Endfield run at 30 pulls (11b36c0).
- Fixed (ADR-001, Decisions):
  - bug 3: pity reset only in `record_win`, so a lost 50/50 left pity climbing → reset on every drop in `pull`.
  - bug 4: hard pity handed out the featured character directly → goes through the 50/50.
  - bug 5: no HSR guarantee after a loss → `guarantee_after_loss`, `self.guaranteed`, single `wins_featured`.
  - bug 7: rate cap `min(base + bonus, 1)`.
  - bug 8: milestones checked against `pity` (30/60 could fire repeatedly, 240 never) → checked against `pull_number`.
  - bug 10: Endfield 120 guarantee missing → `first_featured_guarantee`, `won_featured_on_regular_pull`.
  - bug 11: 240 reward added a copy → `tokens` counter.
  - bug 12: urgent wins didn't set `first_copy_milestone` → `record_extra_win`.
  - bug 13: `extra_pull_count` never incremented.
  - bug 15: HSR baseline had soft pity → `soft_pity_start` = None; hypothesis moved to variants.
  - new `new_season()` for two patches.
- Kept as is (ADR-001): bug 6 soft-pity offset ($s+2$), handled by setting first boosted pull directly in variants (74/75/76 HSR, 66 Endfield); bug 9 both early milestones as urgent ten-pulls; bug 14 failsafe on both games.
- ADR-001 consequence: results from the old engine not usable; `pull` split into small methods (`current_rate`, `wins_featured`, `first_featured_guarantee_due`, `urgent_pulls`, `claim_bonus`, `new_season`).
- **Duplicate engine reverted**: `monte_carlo_simulation.py` (671 lines) mixed engine, Monte Carlo and experiments; reverted in f59e10b; replaced by the three-layer split (ADR-002).
- **Scope cuts** (ADR-003): CZN left out (no parameters in engine); duplicate refunds dropped (needs sourced refund/shop tables per game; matters only after duplicates; main question barely touched), so the proposal's `refund_impact` metric and "refund-impact comparisons" deliverable are gone; accounting A/B now differ only by Endfield urgent pulls.
- **Accounting A overshoot fixed**: old loop checked A's cap only after all ten urgent pulls, overshooting by up to ten attempts; fix enforces the cap before urgent pulls via `urgent_pull_limit` (Nguyen Do, commit cdd08c9; ADR-003). Checked by row 34 of the validation table and by `test_budget_accounting.py`.
- **Budgets**: ADR-003 first had F2P/monthly placeholders of 90 and 110; commit 5832567 set sourced values HSR 100/125, Endfield 21/31 (gacha_sim.py comments; memory.md).
- **Endfield soft pity start**: 195c427 set it to 66 in the reverted code; current engine 65 (first boost 67) with 66 as a variant (ADR-001 bug 6).
- **Observed-data counting (still open)**: unknown whether TrackMyPulls includes urgent pulls in its pity histogram; two conventions reported in `results/07_urgent_pull_*` (urgent excluded vs included immediately), exploratory (ADR-003, Still open).

## 7. What were the easy parts?
What this part has to show: honest reflection (rubric "Quality of writing").
**[Group answers in own words]** Facts that may be relevant (no judgement made here):
- `monte_carlo_sim.py` (131 lines) was added in one commit (aa24398) with no later changes in the history; all ADR-002 known-answer tests listed as passing.
- Parts of the engine kept unchanged through ADR-001: existing names (`featured_copy`, `history`, `extra_history`, `first_copy_milestone`, `pull_helper`) (ADR-001, Code shape); the soft-pity formula (bug 6).
- Adding a model variant is one dict entry in `MODELS` (simulations.py).
- Observed HSR data was retrievable from public JSON endpoints without login, using only the standard library (README.md).
- Parameters the sources agree on: base rates, hard pity, 50/50, 120 guarantee, milestones (proposal §4 table).

## 8. What were the challenges?
What this part has to show: honest reflection (rubric "Quality of writing").
**[Group answers in own words]** Facts:
- 15 engine bugs; several changed results ("make the featured character harder to get than the old code said") (ADR-001, Consequences).
- Duplicate rule implementations across two files; reverted (f59e10b; ADR-002).
- Sources disagree on soft pity: HSR rumour 74; Endfield Talos Wiki 66 vs Game8 → 65 (ADR-001 bug 6); HoYoverse publishes no soft-pity curve (bug 15).
- HSR baseline (no soft pity) is far from observed data: KS 0.5994 (source: results/06_pity_comparison.csv, HSR / 69.76, ks_distance)
- HSR baseline Wasserstein distance 9.678 (source: results/06_pity_comparison.csv, HSR / 69.76, wasserstein_distance_pulls) pulls; observed average pity 60.08 vs simulated 69.76 (source: results/06_pity_comparison.csv, HSR / 69.76, simulated_average_pity).
- Endfield observed pre-soft-pity drop rate ≈ 1.3% vs model 0.8%; run as is, reported as a limitation (memory.md).
- Endfield tracker data: totals don't reconcile (six-star count exceeds histogram by 1,153; phase pulls exceed total by 3,214); no per-pity exposure; `fiftyFifty` null (README.md).
- Unknown tracker counting of urgent pulls (ADR-003, Still open).
- Accounting A overshoot by up to ten attempts, found and fixed (ADR-003; cdd08c9).
- Budgets per patch needed outside sources; placeholders until 5832567.
- Open engine question: does the forced 120th drop reset pity? Assumed yes (ADR-001, Open questions).
- HSR first boost 74 never reaches hard pity in traces (probability $7.2\times10^{-8}$), so its hard-pity edges can't be checked by tracing (5e).

---

## Figures and tables to include

| File | What it shows | Where it fits |
|---|---|---|
| diagrams/pull_flowchart.png | `pull()` decision flow | 1h Algorithms |
| diagrams/pity_states_HSR.png | HSR (pity zone × guarantee) state machine, traced | 1g Representations |
| diagrams/pity_states_HSR_first_boost_74.png | same with soft pity; no hard-pity state reached | 1g; 5e |
| diagrams/pity_states_Endfield.png | Endfield state machine (no guarantee states) | 1g |
| diagrams/banner_timeline_HSR.png | HSR banner events and `new_season()` keep/reset | 1f/1b |
| diagrams/banner_timeline_Endfield.png | Endfield urgent pulls 30/60, tokens 240/480, 120 guarantee, carryover | 1f |
| results/01_pull_chance.png | $p_k$ per model vs observed per-pull rate | 1c |
| results/05_validation_checks.csv | 36 checks, expected vs simulated | 5a (as table) |
| results/06_pity_comparison.png | simulated vs observed pity at drop | 5f |
| results/07_urgent_pull_comparison.png | Endfield urgent-pull counting conventions (exploratory) | 6 / 8 |
| Table: notation | symbols ↔ code names | start of section |
| Table: state variables (1b) | engine state | 1b |
| Table: parameters (1i) | values + sources | 1i |
| Table: model variants (1j) | 8 models | 1j |
| Table: programs (2) | files and roles | 2 |

## Rubric mapping

| Rubric row | Headings that support it |
|---|---|
| Description of mathematical approach | 1a, 1c, 1d, 1e, 1g, 1h (Monte Carlo loop, statistics), 4 |
| Model structure (complete, attention to detail, math correct) | 1b, 1c–1f, 1g, 1i, 1j, 5a, 5e |
| Model implementation (correct and efficient) | 1h, 2, 5a–5e, 6 |
| Quality of writing (math techniques and application integrated) | 3, 4, 6, 7, 8 (group prose); notation table |
| Use of technology (to its full potential) | 1h (SHA-256 seeding, Wilson, KS/W1), 2 (Python, NumPy, Matplotlib, Graphviz, unit tests, data downloaders), 1g diagrams generated from the engine |

## Open points for the group
- Write all prose for 3, 4, 6, 7, 8; "easy parts" has only neutral facts — the group decides what was easy.
- ADR-003 "Budgets" text still calls F2P/monthly amounts placeholders (90/110); code now has sourced 100/125 and 21/31 (5832567). Update ADR-003 or mention in the report.
- Endfield `soft_pity_step` = 0.05 has no source in the code or ADRs; add one.
- Whether to present the lumped zone diagram as a Markov chain: transitions within a zone depend on exact pity, so the exact chain is on $(\pi, g)$ (1g).
- Whether the forced 120th Endfield drop resets pity (assumed yes; ADR-001 open question).
- Validation rows 1, 4, 20 have text cells ("0.6361 (95% 0.6314-0.6408)", "none"), so they can't be checked by `check_numbers.py`; check by hand.

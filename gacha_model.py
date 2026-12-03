"""Reproducible HSR / Endfield Monte Carlo model. See README for assumptions."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field, replace, asdict
from copy import deepcopy
import argparse
import csv
import json
from pathlib import Path
import numpy as np


@dataclass(frozen=True)
class Rules:
    game: str
    base_rate: float
    hard_pity: int
    featured_prob: float = 0.5
    soft_start: int | None = None
    soft_step: float = 0.0
    loss_guarantee: bool = False
    first_cap: int | None = None
    bonus_at: int | None = None
    bonus_size: int = 0
    dossier_at: int | None = None
    dossier_size: int = 0
    token_every: int | None = None
    # Explicit abstract pool: no claims about current banner roster / weights.
    off_banner_pool: tuple[str, ...] = tuple(f'standard_{i}' for i in range(7))
    refund_by_prior_copies: tuple[int, ...] = (0,)
    refund_cost: int = 20
    refund_shop_limit: int | None = None
    refund_label: str = 'disabled: incomplete source tables'

    def __post_init__(self):
        if self.game not in ('HSR', 'Endfield'):
            raise ValueError('Supported games: HSR and Endfield')
        if not 0 <= self.base_rate <= 1 or not 0 <= self.featured_prob <= 1:
            raise ValueError('Probabilities must lie in [0, 1]')
        for value in (self.hard_pity, self.soft_start, self.first_cap,
                      self.bonus_at, self.dossier_at, self.token_every):
            if value is not None and (not isinstance(value, int) or value < 1):
                raise ValueError('Pity and milestone thresholds must be positive integers')
        if self.soft_step < 0 or not np.isfinite(self.soft_step):
            raise ValueError('Invalid soft-pity step')
        if self.soft_start and self.soft_start > self.hard_pity:
            raise ValueError('Soft pity must begin by hard pity')
        if not self.off_banner_pool or not self.refund_by_prior_copies:
            raise ValueError('Pool and refund table cannot be empty')
        for value in (*self.refund_by_prior_copies, self.bonus_size, self.dossier_size):
            if not isinstance(value, int) or value < 0:
                raise ValueError('Rewards must be nonnegative integers')
        if not isinstance(self.refund_cost, int) or self.refund_cost <= 0:
            raise ValueError('Refund exchange cost must be a positive integer')
        if self.refund_shop_limit is not None and self.refund_shop_limit < 0:
            raise ValueError('Shop limit cannot be negative')

    def probability(self, pull_number: int) -> float:
        """One-based pull number: soft_start receives the first increment."""
        if pull_number >= self.hard_pity:
            return 1.0
        ramp = max(0, pull_number - self.soft_start + 1) if self.soft_start else 0
        return min(1.0, self.base_rate + ramp * self.soft_step)


HSR = Rules('HSR', 0.006, 90, loss_guarantee=True)
ENDFIELD = Rules('Endfield', 0.008, 80, first_cap=120, bonus_at=30,
                bonus_size=10, dossier_at=60, dossier_size=10, token_every=240)


@dataclass
class State:
    pity: int = 0
    guaranteed: bool = False
    currency: int = 0
    owned: dict[str, int] = field(default_factory=dict)
    saved_pulls: int = 0
    next_banner_tickets: int = 0


@dataclass
class Result:
    target: str
    copies: int
    tokens: int
    first_copy_pull: int | None
    pulls: int
    regular_pulls: int
    bonus_pulls: int
    refund_earned: int
    refund_redeemed: int
    initial_pulls_spent: int
    state: State


def simulate(rules: Rules, budget: int, version: str, rng,
             state: State | None = None, target: str = 'featured_patch_1',
             stop_at_first: bool = False, safety_limit: int = 100000) -> Result:
    """Simulate a banner. Returned state is ready for the NEXT banner.

    Version A caps *all* attempts at budget; B reinvests earned attempts.
    Tickets/refunds are spent before initial pulls. Unspent ordinary pulls
    carry; unused urgent pulls and current-banner dossier tickets expire.
    Only top-rarity identities are modeled; see refund limitations in README.
    """
    if not isinstance(budget, int) or budget < 0 or version not in ('A', 'B'):
        raise ValueError('budget must be a nonnegative integer; version must be A or B')
    s = deepcopy(state) if state else State()
    if not 0 <= s.pity < rules.hard_pity or min(s.currency, s.saved_pulls, s.next_banner_tickets) < 0:
        raise ValueError('Invalid carried state')
    initial = budget + s.saved_pulls
    tickets = s.next_banner_tickets
    s.saved_pulls = s.next_banner_tickets = 0
    bonus = regular = pulls = copies = tokens = earned = redeemed = used_initial = 0
    first = None
    regular_featured_obtained = False

    def acquire(character):
        nonlocal copies, first, earned
        prior = s.owned.get(character, 0)
        reward = rules.refund_by_prior_copies[min(prior, len(rules.refund_by_prior_copies) - 1)]
        s.currency += reward
        earned += reward
        s.owned[character] = prior + 1
        if character == target:
            copies += 1
            if first is None:
                first = pulls

    while version == 'B' or pulls < budget:
        can_exchange = (s.currency >= rules.refund_cost and
                        (rules.refund_shop_limit is None or redeemed < rules.refund_shop_limit))
        is_bonus = bonus > 0
        if is_bonus:
            bonus -= 1
        elif tickets > 0:
            tickets -= 1
        elif can_exchange:
            s.currency -= rules.refund_cost
            redeemed += 1
        elif initial > 0:
            initial -= 1
            used_initial += 1
        else:
            break
        if pulls >= safety_limit:
            raise RuntimeError('Safety limit reached: check self-sustaining refund settings')
        pulls += 1
        if not is_bonus:
            regular += 1
        force_featured = (not is_bonus and rules.first_cap is not None and
                          regular >= rules.first_cap and not regular_featured_obtained)
        # Urgent recruitment has independent BASE top-rarity odds and no pity effects.
        top = force_featured or rng.random() < (rules.base_rate if is_bonus else rules.probability(s.pity + 1))
        if top:
            featured = (force_featured or (not is_bonus and rules.loss_guarantee and s.guaranteed)
                        or rng.random() < rules.featured_prob)
            acquire(target if featured else str(rng.choice(rules.off_banner_pool)))
            if not is_bonus:
                s.pity = 0
                s.guaranteed = rules.loss_guarantee and not featured
                regular_featured_obtained |= featured
        elif not is_bonus:
            s.pity += 1
        if not is_bonus:
            if regular == rules.bonus_at:
                bonus += rules.bonus_size
            if regular == rules.dossier_at:
                s.next_banner_tickets += rules.dossier_size
            if rules.token_every and regular % rules.token_every == 0:
                # A potential token is NOT a character drop and earns no dupe refund.
                tokens += 1
        if stop_at_first and first is not None:
            break
    s.saved_pulls = initial
    return Result(target, copies, tokens, first, pulls, regular, pulls - regular,
                  earned, redeemed, used_initial, s)


def simulate_hsr(budget, version='A', rng=None, **kwargs):
    return simulate(HSR, budget, version, rng if rng is not None else np.random.default_rng(), **kwargs)


def simulate_endfield(budget, version='A', rng=None, **kwargs):
    return simulate(ENDFIELD, budget, version, rng if rng is not None else np.random.default_rng(), **kwargs)


def distribution(values):
    a = np.asarray(values, dtype=float)
    if not len(a):
        return dict(n=0, mean=None, median=None, p75=None, p90=None, p95=None)
    q = np.percentile(a, [50, 75, 90, 95])
    return dict(n=len(a), mean=float(a.mean()), **dict(zip(('median', 'p75', 'p90', 'p95'), map(float, q))))


def summarize(results):
    n = len(results)
    if not n:
        raise ValueError('At least one trial is required')
    successes = sum(r.copies > 0 for r in results)
    p = successes / n
    z = 1.959963984540054
    center = (p + z*z/(2*n)) / (1 + z*z/n)
    half = z * np.sqrt(p*(1-p)/n + z*z/(4*n*n)) / (1 + z*z/n)
    return dict(trials=n, prob_at_least_one=p, probability_ci95=[center-half, center+half],
                first_copy_conditional=distribution([r.first_copy_pull for r in results if r.first_copy_pull is not None]),
                censored_trials=n-successes,
                copy_distribution={str(k): v/n for k, v in sorted(Counter(r.copies for r in results).items())},
                expected_copies=float(np.mean([r.copies for r in results])),
                expected_dupes=float(np.mean([max(r.copies-1, 0) for r in results])),
                expected_tokens=float(np.mean([r.tokens for r in results])),
                mean_pulls=float(np.mean([r.pulls for r in results])),
                mean_refund_earned=float(np.mean([r.refund_earned for r in results])),
                mean_refund_pulls=float(np.mean([r.refund_redeemed for r in results])),
                mean_refund_leftover=float(np.mean([r.state.currency for r in results])),
                mean_initial_pulls_spent=float(np.mean([r.initial_pulls_spent for r in results])))


def experiment(rules, budgets, version, trials=10000, seed=2026):
    if trials < 1 or not budgets:
        raise ValueError('Positive trial count and at least one patch budget required')
    rng = np.random.default_rng(seed)
    patches = [[] for _ in budgets]
    for _ in range(trials):
        state = None
        for patch, budget in enumerate(budgets):
            result = simulate(rules, budget, version, rng, state, f'featured_patch_{patch+1}')
            patches[patch].append(result)
            state = result.state
    return patches


def first_copy_trials(rules, trials=10000, seed=2026):
    # Finite mathematical upper bound: HSR two hard pities; Endfield cap + bonus.
    bound = (2*rules.hard_pity if rules.loss_guarantee else rules.first_cap)
    if bound is None:
        raise ValueError('No deterministic first-copy bound configured')
    rng = np.random.default_rng(seed)
    out = [simulate(rules, bound + rules.bonus_size, 'A', rng, stop_at_first=True).first_copy_pull
           for _ in range(trials)]
    if any(value is None for value in out):
        raise AssertionError('First-copy bound violated')
    return np.asarray(out)


def income_budget(ledger, monthly=False):
    """Ledger entries are already normalized to pulls; fractional balances retained externally."""
    entries = ledger['recurring'] + ledger.get('allowances', [])
    if monthly:
        entries += ledger.get('monthly_pass', [])
    if any(e['count'] < 0 or e['pulls_per_occurrence'] < 0 for e in entries):
        raise ValueError('Income cannot be negative')
    return int(np.floor(sum(e['count'] * e['pulls_per_occurrence'] for e in entries)))


def compare_observed(path, rules=HSR, trials=10000, seed=2026):
    """Compare COMPLETE top-rarity intervals, not first-featured counts or censored histories."""
    from scipy.stats import ks_2samp, wasserstein_distance
    with open(path, newline='', encoding='utf-8-sig') as f:
        observed = np.array([int(row['pity']) for row in csv.DictReader(f)])
    if not len(observed) or np.any((observed < 1) | (observed > rules.hard_pity)):
        raise ValueError('CSV must contain complete top-rarity intervals in column pity')
    rng = np.random.default_rng(seed)
    simulated = []
    for _ in range(trials):
        for pull in range(1, rules.hard_pity+1):
            if rng.random() < rules.probability(pull):
                simulated.append(pull)
                break
    # Discrete data and uploader selection invalidate a naive continuous KS p-value.
    return dict(observed_n=len(observed), simulated_n=len(simulated),
                ks_distance=float(ks_2samp(observed, simulated).statistic),
                wasserstein_pulls=float(wasserstein_distance(observed, simulated)),
                observed_mean=float(observed.mean()), simulated_mean=float(np.mean(simulated)))


def run_matrix(trials=10000, seed=2026, output='results', ledger_path=None):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    ledger_path = Path(ledger_path) if ledger_path else Path(__file__).with_name('income_ledgers.json')
    ledgers = json.loads(ledger_path.read_text(encoding='utf-8'))
    records, samples = [], {}
    variants = [('published_baseline', HSR), ('published_baseline', ENDFIELD),
                ('soft_74_hypothesis', replace(HSR, soft_start=74, soft_step=.06)),
                ('soft_75_hypothesis', replace(HSR, soft_start=75, soft_step=.06)),
                ('featured_56_25_hypothesis', replace(HSR, featured_prob=.5625))]
    streams = iter(np.random.SeedSequence(seed).spawn(1000))
    def next_seed():
        return int(next(streams).generate_state(1)[0])
    for variant, rules in variants:
        print(f'Running {rules.game}: {variant} ({trials:,} trials/configuration)', flush=True)
        scenarios = [(f'equal_{x}', x) for x in (30, 60, 90, 120, 180, 240)]
        scenarios += [('f2p_example', income_budget(ledgers[rules.game])),
                      ('monthly_example', income_budget(ledgers[rules.game], True))]
        for scenario, budget in scenarios:
            for version in ('A', 'B'):
                child_seed = next_seed()
                patches = experiment(rules, [budget, budget], version, trials, child_seed)
                for patch, results in enumerate(patches, 1):
                    records.append(dict(game=rules.game, variant=variant, scenario=scenario,
                                        budget=budget, accounting=version, patch=patch,
                                        seed=child_seed, **summarize(results)))
        child_seed = next_seed()
        sample = first_copy_trials(rules, trials, child_seed)
        key = rules.game + '_' + variant
        samples[key] = sample
        records.append(dict(game=rules.game, variant=variant, scenario='uncensored_first_copy',
                            seed=child_seed, first_copy_uncensored=distribution(sample)))
    # Illustrative refund experiment: selected top-rarity duplicates only.
    for base in (HSR, ENDFIELD):
        print(f'Running {base.game}: illustrative refund sensitivity', flush=True)
        illustrative = replace(base, refund_by_prior_copies=(0, 5, 5, 5, 5, 5, 20),
                               refund_shop_limit=10, refund_label='ILLUSTRATIVE top-rarity-only')
        for version in ('A', 'B'):
            for label, rules in [('disabled', base), ('illustrative', illustrative)]:
                child_seed = next_seed()
                results = experiment(rules, [240], version, trials, child_seed)[0]
                records.append(dict(game=rules.game, variant='refund_' + label, scenario='refund_sensitivity',
                                    budget=240, accounting=version, patch=1, seed=child_seed,
                                    **summarize(results)))
    (output / 'summary.json').write_text(json.dumps(records, indent=2), encoding='utf-8')
    (output / 'run_config.json').write_text(json.dumps(dict(seed=seed, trials=trials,
        rules=[dict(variant=name, **asdict(r)) for name, r in variants],
        illustrative_refund=dict(table=[0, 5, 5, 5, 5, 5, 20], cost=20, shop_limit=10),
        income_ledgers=ledgers, numpy_version=np.__version__), indent=2), encoding='utf-8')
    np.savez_compressed(output / 'first_copy_samples.npz', **samples)
    flat = [{k: v for k, v in row.items() if not isinstance(v, (dict, list))} for row in records]
    with (output / 'summary.csv').open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=sorted(set().union(*(r.keys() for r in flat))))
        writer.writeheader()
        writer.writerows(flat)
    make_figures(records, samples, output)
    return records


def make_figures(records, samples, output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator
    fig, axes = plt.subplots(len(samples), 1, figsize=(10, 2.6 * len(samples)),
                             sharex=True, squeeze=False)
    maximum = max(int(np.max(values)) for values in samples.values())
    bins = np.arange(0.5, maximum + 1.5, 1)
    for ax, (name, values) in zip(axes.flat, samples.items()):
        counts, _ = np.histogram(values, bins=bins)
        assert counts.sum() == len(values)
        ax.bar(np.arange(1, maximum + 1), counts, width=0.9, color='#2878B5')
        ax.set(title=f'{name.replace("_", " ")} | {len(values):,} trials',
               ylabel='Count (trials)', xlim=(0, maximum + 1))
        ax.yaxis.set_major_locator(MaxNLocator(integer=True))
        ax.grid(axis='y', alpha=0.2)
        ax.set_axisbelow(True)
    axes[-1, 0].set_xlabel('Number of pulls to first featured character (including bonus pulls)')
    fig.tight_layout()
    fig.savefig(Path(output) / 'first_copy_histogram.png', dpi=160)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(8, 5))
    for game in ('HSR', 'Endfield'):
        for version in ('A', 'B'):
            rows = [r for r in records if r['game'] == game and r['variant'] == 'published_baseline'
                    and r['scenario'].startswith('equal_') and r['patch'] == 1 and r['accounting'] == version]
            ax.plot([r['budget'] for r in rows], [r['prob_at_least_one'] for r in rows], 'o-', label=f'{game} {version}')
    ax.set(xlabel='Budget in pulls', ylabel='Probability of at least one featured character', ylim=(0, 1.03))
    ax.legend()
    fig.tight_layout()
    fig.savefig(Path(output) / 'budget_success.png', dpi=160)
    plt.close(fig)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--trials', type=int, default=10000)
    parser.add_argument('--seed', type=int, default=2026)
    parser.add_argument('--output', default='results')
    parser.add_argument('--ledgers')
    args = parser.parse_args()
    records = run_matrix(args.trials, args.seed, args.output, args.ledgers)
    print(f'Saved {len(records)} summaries and figures to {Path(args.output).resolve()}')

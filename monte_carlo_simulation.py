import argparse
import csv
import json
import math
import random
from collections import namedtuple
from pathlib import Path

import numpy


class GameRules:
    def __init__(
        self,
        game_name,
        model_name,
        base_rate,
        hard_pity,
        soft_pity_start=None,
        soft_pity_step=0.0,
        featured_probability=0.5,
        guarantee_after_lost_featured_roll=True,
        featured_included_in_lost_roll_pool=False,
        off_banner_character_count=7,
        first_featured_guarantee_pulls=None,
        bonus_attempts_milestone=None,
        bonus_attempts_count=0,
        next_banner_tickets_milestone=None,
        next_banner_tickets_count=0,
        featured_token_interval=None,
        refund_by_prior_copies=(),
        refund_cost_per_pull=None,
        refund_exchange_limit=0,
    ):
        self.game_name = game_name
        self.model_name = model_name
        self.base_rate = base_rate
        self.hard_pity = hard_pity
        self.soft_pity_start = soft_pity_start
        self.soft_pity_step = soft_pity_step
        self.featured_probability = featured_probability
        self.guarantee_after_lost_featured_roll = guarantee_after_lost_featured_roll
        self.featured_included_in_lost_roll_pool = featured_included_in_lost_roll_pool
        self.off_banner_character_count = off_banner_character_count
        self.first_featured_guarantee_pulls = first_featured_guarantee_pulls
        self.bonus_attempts_milestone = bonus_attempts_milestone
        self.bonus_attempts_count = bonus_attempts_count
        self.next_banner_tickets_milestone = next_banner_tickets_milestone
        self.next_banner_tickets_count = next_banner_tickets_count
        self.featured_token_interval = featured_token_interval
        self.refund_by_prior_copies = refund_by_prior_copies
        self.refund_cost_per_pull = refund_cost_per_pull
        self.refund_exchange_limit = refund_exchange_limit
        self.check_settings()

    def check_settings(self):
        probabilities = (self.base_rate, self.soft_pity_step, self.featured_probability)
        if any(not 0 <= probability <= 1 for probability in probabilities):
            raise ValueError(f"{self.model_name}: probabilities must be between 0 and 1")
        if self.off_banner_character_count < 1:
            raise ValueError(f"{self.model_name}: at least one off-banner character is required")

    def with_changes(self, **changes):
        settings = dict(vars(self))
        settings.update(changes)
        return GameRules(**settings)


CZN_RULES = GameRules(
    game_name="CZN",
    model_name="CZN",
    base_rate=0.01,
    hard_pity=70,
    soft_pity_start=58,
    soft_pity_step=0.045,
    guarantee_after_lost_featured_roll=True,
)

ENDFIELD_RULES = GameRules(
    game_name="Endfield",
    model_name="Endfield",
    base_rate=0.008,
    hard_pity=80,
    soft_pity_start=65,
    soft_pity_step=0.05,
    guarantee_after_lost_featured_roll=False,
    off_banner_character_count=8,
    first_featured_guarantee_pulls=120,
    bonus_attempts_milestone=30,
    bonus_attempts_count=10,
    next_banner_tickets_milestone=60,
    next_banner_tickets_count=10,
    featured_token_interval=240,
)

HSR_RULES = GameRules(
    game_name="HSR",
    model_name="HSR",
    base_rate=0.006,
    hard_pity=90,
    guarantee_after_lost_featured_roll=True,
    off_banner_character_count=7,
)

HSR_SOFT_PITY_HYPOTHESIS = HSR_RULES.with_changes(
    model_name="HSR soft pity from 74",
    soft_pity_start=74,
    soft_pity_step=0.06,
)

HSR_FEATURED_IN_LOSS_POOL_HYPOTHESIS = HSR_RULES.with_changes(
    model_name="HSR 56.25% featured",
    featured_included_in_lost_roll_pool=True,
)

ILLUSTRATIVE_REFUND_SETTINGS = {
    "refund_by_prior_copies": (0, 5, 5, 5, 5, 5, 20),
    "refund_cost_per_pull": 20,
    "refund_exchange_limit": 10,
}

DEFAULT_MODELS = (
    CZN_RULES,
    ENDFIELD_RULES,
    HSR_RULES,
    HSR_SOFT_PITY_HYPOTHESIS,
    HSR_FEATURED_IN_LOSS_POOL_HYPOTHESIS,
)

EQUAL_PULL_BUDGETS = (40, 80, 120, 160, 200, 240)

PLACEHOLDER_INCOME_PER_PATCH = {
    "CZN": {"F2P": 90, "Monthly Pass": 110},
    "Endfield": {"F2P": 90, "Monthly Pass": 110},
    "HSR": {"F2P": 90, "Monthly Pass": 110},
}

ACCOUNTING_VERSIONS = ("A", "B")

DEFAULT_TRIALS = 10_000
DEFAULT_SEED = 6767 + sum(ord(character) for character in "HUSS! HUSS! HUSS!")
DEFAULT_PATCH_COUNT = 2


def with_illustrative_refunds(rules):
    return rules.with_changes(model_name=f"{rules.model_name} + refunds", **ILLUSTRATIVE_REFUND_SETTINGS)


def top_rarity_chance(rules, pull_number_since_last_top_rarity):
    if rules.hard_pity is not None and pull_number_since_last_top_rarity >= rules.hard_pity:
        return 1.0
    chance = rules.base_rate
    if rules.soft_pity_start is not None and pull_number_since_last_top_rarity >= rules.soft_pity_start:
        increments = pull_number_since_last_top_rarity - rules.soft_pity_start + 1
        chance += rules.soft_pity_step * increments
    return min(chance, 1.0)


def refund_for_new_copy(rules, prior_copies):
    if not rules.refund_by_prior_copies:
        return 0.0
    last_listed_index = len(rules.refund_by_prior_copies) - 1
    return rules.refund_by_prior_copies[min(prior_copies, last_listed_index)]


class PlayerState:
    def __init__(self):
        self.pity_count = 0
        self.featured_guaranteed = False
        self.copies_owned = {}
        self.refund_currency = 0.0
        self.saved_paid_pulls = 0
        self.next_banner_tickets = 0


BannerResult = namedtuple(
    "BannerResult",
    [
        "featured_copies",
        "first_copy_pull",
        "pulls_made",
        "regular_pulls",
        "paid_pulls_spent",
        "bonus_attempts_used",
        "tickets_used",
        "refund_pulls_redeemed",
        "refund_currency_earned",
        "refund_currency_left",
        "featured_tokens",
        "paid_pulls_left",
        "tickets_carried_to_next_banner",
    ],
)


class BannerSimulation:
    def __init__(
        self,
        rules,
        player,
        featured_character,
        new_paid_pulls,
        accounting_version,
        random_generator,
        stop_after_first_copy=False,
    ):
        if accounting_version not in ACCOUNTING_VERSIONS:
            raise ValueError(f"accounting_version must be one of {ACCOUNTING_VERSIONS}")
        self.rules = rules
        self.player = player
        self.featured_character = featured_character
        self.random_generator = random_generator
        self.stop_after_first_copy = stop_after_first_copy
        self.off_banner_characters = [
            f"off_banner_{number}" for number in range(1, rules.off_banner_character_count + 1)
        ]

        self.attempt_limit = new_paid_pulls if accounting_version == "A" else math.inf
        self.paid_pulls_available = player.saved_paid_pulls + new_paid_pulls
        self.tickets_available = player.next_banner_tickets
        self.tickets_earned_for_next_banner = 0
        self.bonus_attempts_available = 0

        self.pulls_made = 0
        self.regular_pulls = 0
        self.paid_pulls_spent = 0
        self.bonus_attempts_used = 0
        self.tickets_used = 0
        self.refund_pulls_redeemed = 0
        self.refund_currency_earned = 0.0

        self.featured_copies = 0
        self.featured_obtained_by_regular_pull = False
        self.first_copy_pull = None
        self.featured_tokens = 0

    def run(self):
        while self.can_attempt():
            self.perform_next_attempt()
            if self.stop_after_first_copy and self.first_copy_pull is not None:
                break
        self.player.saved_paid_pulls = self.paid_pulls_available
        self.player.next_banner_tickets = self.tickets_earned_for_next_banner
        return BannerResult(
            featured_copies=self.featured_copies,
            first_copy_pull=self.first_copy_pull,
            pulls_made=self.pulls_made,
            regular_pulls=self.regular_pulls,
            paid_pulls_spent=self.paid_pulls_spent,
            bonus_attempts_used=self.bonus_attempts_used,
            tickets_used=self.tickets_used,
            refund_pulls_redeemed=self.refund_pulls_redeemed,
            refund_currency_earned=self.refund_currency_earned,
            refund_currency_left=self.player.refund_currency,
            featured_tokens=self.featured_tokens,
            paid_pulls_left=self.paid_pulls_available,
            tickets_carried_to_next_banner=self.tickets_earned_for_next_banner,
        )

    def can_attempt(self):
        if self.pulls_made >= self.attempt_limit:
            return False
        return (
            self.bonus_attempts_available > 0
            or self.tickets_available > 0
            or self.can_exchange_refund_for_pull()
            or self.paid_pulls_available > 0
        )

    def can_exchange_refund_for_pull(self):
        if self.rules.refund_cost_per_pull is None:
            return False
        has_enough_currency = self.player.refund_currency >= self.rules.refund_cost_per_pull
        under_exchange_limit = self.refund_pulls_redeemed < self.rules.refund_exchange_limit
        return has_enough_currency and under_exchange_limit

    def perform_next_attempt(self):
        if self.bonus_attempts_available > 0:
            self.bonus_attempts_available -= 1
            self.bonus_attempts_used += 1
            self.perform_bonus_attempt()
        elif self.tickets_available > 0:
            self.tickets_available -= 1
            self.tickets_used += 1
            self.perform_regular_pull()
        elif self.can_exchange_refund_for_pull():
            self.player.refund_currency -= self.rules.refund_cost_per_pull
            self.refund_pulls_redeemed += 1
            self.perform_regular_pull()
        else:
            self.paid_pulls_available -= 1
            self.paid_pulls_spent += 1
            self.perform_regular_pull()

    def perform_bonus_attempt(self):
        self.pulls_made += 1
        if self.random_generator.random() < self.rules.base_rate:
            self.receive_character(self.choose_top_rarity_character())

    def perform_regular_pull(self):
        self.pulls_made += 1
        self.regular_pulls += 1
        pull_number_since_last_top_rarity = self.player.pity_count + 1

        if self.first_featured_guarantee_is_due():
            self.player.pity_count = 0
            self.player.featured_guaranteed = False
            self.featured_obtained_by_regular_pull = True
            self.receive_character(self.featured_character)
        elif self.random_generator.random() < top_rarity_chance(self.rules, pull_number_since_last_top_rarity):
            self.player.pity_count = 0
            character = self.choose_top_rarity_character()
            if character == self.featured_character:
                self.featured_obtained_by_regular_pull = True
            self.receive_character(character)
        else:
            self.player.pity_count = pull_number_since_last_top_rarity

        self.claim_milestone_rewards()

    def first_featured_guarantee_is_due(self):
        guarantee_pulls = self.rules.first_featured_guarantee_pulls
        if guarantee_pulls is None or self.featured_obtained_by_regular_pull:
            return False
        return self.regular_pulls == guarantee_pulls

    def choose_top_rarity_character(self):
        if self.player.featured_guaranteed:
            self.player.featured_guaranteed = False
            return self.featured_character
        if self.random_generator.random() < self.rules.featured_probability:
            return self.featured_character

        lost_roll_pool = list(self.off_banner_characters)
        if self.rules.featured_included_in_lost_roll_pool:
            lost_roll_pool.append(self.featured_character)
        character = self.random_generator.choice(lost_roll_pool)

        lost_to_off_banner = character != self.featured_character
        if self.rules.guarantee_after_lost_featured_roll and lost_to_off_banner:
            self.player.featured_guaranteed = True
        return character

    def receive_character(self, character):
        prior_copies = self.player.copies_owned.get(character, 0)
        refund = refund_for_new_copy(self.rules, prior_copies)
        self.player.refund_currency += refund
        self.refund_currency_earned += refund
        self.player.copies_owned[character] = prior_copies + 1

        if character == self.featured_character:
            self.featured_copies += 1
            if self.first_copy_pull is None:
                self.first_copy_pull = self.pulls_made

    def claim_milestone_rewards(self):
        if self.regular_pulls == self.rules.bonus_attempts_milestone:
            self.bonus_attempts_available += self.rules.bonus_attempts_count
        if self.regular_pulls == self.rules.next_banner_tickets_milestone:
            self.tickets_earned_for_next_banner += self.rules.next_banner_tickets_count
        token_interval = self.rules.featured_token_interval
        if token_interval is not None and self.regular_pulls % token_interval == 0:
            self.featured_tokens += 1


def simulate_patches(rules, paid_pulls_per_patch, accounting_version, random_generator, patch_count=DEFAULT_PATCH_COUNT):
    player = PlayerState()
    patch_results = []
    for patch_number in range(1, patch_count + 1):
        banner = BannerSimulation(
            rules=rules,
            player=player,
            featured_character=f"featured_patch_{patch_number}",
            new_paid_pulls=paid_pulls_per_patch,
            accounting_version=accounting_version,
            random_generator=random_generator,
        )
        patch_results.append(banner.run())
    return patch_results


def simulate_czn(paid_pulls_per_patch, accounting_version="B", random_generator=None, patch_count=DEFAULT_PATCH_COUNT):
    random_generator = random_generator or random.Random(DEFAULT_SEED)
    return simulate_patches(CZN_RULES, paid_pulls_per_patch, accounting_version, random_generator, patch_count)


def simulate_endfield(paid_pulls_per_patch, accounting_version="B", random_generator=None, patch_count=DEFAULT_PATCH_COUNT):
    random_generator = random_generator or random.Random(DEFAULT_SEED)
    return simulate_patches(ENDFIELD_RULES, paid_pulls_per_patch, accounting_version, random_generator, patch_count)


def simulate_hsr(
    paid_pulls_per_patch,
    accounting_version="B",
    random_generator=None,
    patch_count=DEFAULT_PATCH_COUNT,
    rules=HSR_RULES,
):
    random_generator = random_generator or random.Random(DEFAULT_SEED)
    return simulate_patches(rules, paid_pulls_per_patch, accounting_version, random_generator, patch_count)


def simulate_first_copy_waiting_times(rules, trial_count, random_generator):
    waiting_times = []
    for _ in range(trial_count):
        banner = BannerSimulation(
            rules=rules,
            player=PlayerState(),
            featured_character="featured_patch_1",
            new_paid_pulls=math.inf,
            accounting_version="B",
            random_generator=random_generator,
            stop_after_first_copy=True,
        )
        waiting_times.append(banner.run().first_copy_pull)
    return waiting_times


def wilson_interval(successes, trials, z_score=1.96):
    if trials == 0:
        return math.nan, math.nan
    proportion = successes / trials
    denominator = 1 + z_score**2 / trials
    center = (proportion + z_score**2 / (2 * trials)) / denominator
    spread = proportion * (1 - proportion) / trials + z_score**2 / (4 * trials**2)
    margin = z_score * math.sqrt(spread) / denominator
    return center - margin, center + margin


def distribution_statistics(label, values):
    if not values:
        return {f"{label}_{statistic}": math.nan for statistic in ("mean", "median", "p75", "p90", "p95")}
    values = numpy.asarray(values, dtype=float)
    return {
        f"{label}_mean": float(values.mean()),
        f"{label}_median": float(numpy.median(values)),
        f"{label}_p75": float(numpy.percentile(values, 75)),
        f"{label}_p90": float(numpy.percentile(values, 90)),
        f"{label}_p95": float(numpy.percentile(values, 95)),
    }


def copy_distribution(featured_copy_counts):
    trial_count = len(featured_copy_counts)
    counts_by_copies = {}
    for copies in featured_copy_counts:
        counts_by_copies[copies] = counts_by_copies.get(copies, 0) + 1
    return {copies: counts_by_copies[copies] / trial_count for copies in sorted(counts_by_copies)}


def average_of(results, attribute_name):
    return float(numpy.mean([getattr(result, attribute_name) for result in results]))


def summarize_patch_results(patch_results, uncensored_waiting_times):
    trial_count = len(patch_results)
    successful_first_copy_pulls = [
        result.first_copy_pull for result in patch_results if result.first_copy_pull is not None
    ]
    success_count = len(successful_first_copy_pulls)
    wilson_low, wilson_high = wilson_interval(success_count, trial_count)
    featured_copy_counts = [result.featured_copies for result in patch_results]
    duplicate_counts = [max(copies - 1, 0) for copies in featured_copy_counts]

    summary = {
        "trials": trial_count,
        "prob_at_least_one": success_count / trial_count,
        "prob_at_least_one_wilson_low": wilson_low,
        "prob_at_least_one_wilson_high": wilson_high,
    }
    summary.update(distribution_statistics("first_copy_pull_successful", successful_first_copy_pulls))
    summary.update(distribution_statistics("first_copy_pull_uncensored", uncensored_waiting_times))
    summary.update(
        {
            "expected_featured_copies": float(numpy.mean(featured_copy_counts)),
            "expected_dupes": float(numpy.mean(duplicate_counts)),
            "copy_distribution": copy_distribution(featured_copy_counts),
            "mean_pulls_made": average_of(patch_results, "pulls_made"),
            "mean_regular_pulls": average_of(patch_results, "regular_pulls"),
            "mean_paid_pulls_spent": average_of(patch_results, "paid_pulls_spent"),
            "mean_paid_pulls_left": average_of(patch_results, "paid_pulls_left"),
            "mean_bonus_attempts_used": average_of(patch_results, "bonus_attempts_used"),
            "mean_tickets_used": average_of(patch_results, "tickets_used"),
            "mean_tickets_carried_to_next_banner": average_of(patch_results, "tickets_carried_to_next_banner"),
            "mean_featured_tokens": average_of(patch_results, "featured_tokens"),
            "mean_refund_currency_earned": average_of(patch_results, "refund_currency_earned"),
            "mean_refund_pulls_redeemed": average_of(patch_results, "refund_pulls_redeemed"),
            "mean_refund_currency_left": average_of(patch_results, "refund_currency_left"),
        }
    )
    return summary


def scenario_random_generator(seed, *scenario_labels):
    return random.Random("|".join(str(label) for label in (seed, *scenario_labels)))


def run_scenario(
    rules,
    scenario_name,
    paid_pulls_per_patch,
    accounting_version,
    trial_count,
    seed,
    uncensored_waiting_times,
    patch_count=DEFAULT_PATCH_COUNT,
):
    random_generator = scenario_random_generator(
        seed, rules.model_name, scenario_name, paid_pulls_per_patch, accounting_version
    )
    results_by_patch = [[] for _ in range(patch_count)]
    for _ in range(trial_count):
        patch_results = simulate_patches(
            rules, paid_pulls_per_patch, accounting_version, random_generator, patch_count
        )
        for patch_index, result in enumerate(patch_results):
            results_by_patch[patch_index].append(result)

    rows = []
    for patch_index, results in enumerate(results_by_patch):
        row = {
            "game": rules.game_name,
            "model": rules.model_name,
            "budget_scenario": scenario_name,
            "paid_pulls_per_patch": paid_pulls_per_patch,
            "accounting_version": accounting_version,
            "patch": patch_index + 1,
        }
        row.update(summarize_patch_results(results, uncensored_waiting_times))
        rows.append(row)
    return rows


def budget_scenarios_for(rules, include_equal_pulls=True, include_income=True):
    scenarios = []
    if include_equal_pulls:
        scenarios.extend(("Equal pulls", budget) for budget in EQUAL_PULL_BUDGETS)
    if include_income:
        scenarios.extend(PLACEHOLDER_INCOME_PER_PATCH[rules.game_name].items())
    return scenarios


def run_model(rules, scenarios, trial_count, seed, patch_count=DEFAULT_PATCH_COUNT, progress=print):
    uncensored_waiting_times = simulate_first_copy_waiting_times(
        rules, trial_count, scenario_random_generator(seed, rules.model_name, "uncensored")
    )
    rows = []
    for scenario_name, paid_pulls_per_patch in scenarios:
        for accounting_version in ACCOUNTING_VERSIONS:
            if progress:
                progress(f"{rules.model_name} | {scenario_name} {paid_pulls_per_patch} | accounting {accounting_version}")
            rows.extend(
                run_scenario(
                    rules,
                    scenario_name,
                    paid_pulls_per_patch,
                    accounting_version,
                    trial_count,
                    seed,
                    uncensored_waiting_times,
                    patch_count,
                )
            )
    return rows


def run_experiment_matrix(
    models=DEFAULT_MODELS,
    trial_count=DEFAULT_TRIALS,
    seed=DEFAULT_SEED,
    patch_count=DEFAULT_PATCH_COUNT,
    include_refund_sensitivity=True,
    progress=print,
):
    rows = []
    for rules in models:
        rows.extend(run_model(rules, budget_scenarios_for(rules), trial_count, seed, patch_count, progress))

    if include_refund_sensitivity:
        for rules in (CZN_RULES, ENDFIELD_RULES, HSR_RULES):
            refund_rules = with_illustrative_refunds(rules)
            income_scenarios = budget_scenarios_for(refund_rules, include_equal_pulls=False)
            rows.extend(run_model(refund_rules, income_scenarios, trial_count, seed, patch_count, progress))
    return rows


def simulate_top_rarity_intervals(rules, interval_count, random_generator):
    intervals = []
    pulls_since_last_top_rarity = 0
    while len(intervals) < interval_count:
        pulls_since_last_top_rarity += 1
        if random_generator.random() < top_rarity_chance(rules, pulls_since_last_top_rarity):
            intervals.append(pulls_since_last_top_rarity)
            pulls_since_last_top_rarity = 0
    return intervals


def empirical_cumulative_distribution(intervals, largest_interval):
    counts = numpy.bincount(numpy.asarray(intervals, dtype=int), minlength=largest_interval + 1)
    return numpy.cumsum(counts[1 : largest_interval + 1]) / len(intervals)


def compare_with_observed_intervals(observed_intervals, rules, simulated_count=100_000, seed=DEFAULT_SEED):
    simulated_intervals = simulate_top_rarity_intervals(
        rules, simulated_count, scenario_random_generator(seed, rules.model_name, "observed comparison")
    )
    largest_interval = max(max(observed_intervals), max(simulated_intervals))
    observed_distribution = empirical_cumulative_distribution(observed_intervals, largest_interval)
    simulated_distribution = empirical_cumulative_distribution(simulated_intervals, largest_interval)
    distribution_gaps = numpy.abs(observed_distribution - simulated_distribution)
    return {
        "model": rules.model_name,
        "observed_count": len(observed_intervals),
        "observed_mean_interval": float(numpy.mean(observed_intervals)),
        "simulated_mean_interval": float(numpy.mean(simulated_intervals)),
        "ks_distance": float(distribution_gaps.max()),
        "wasserstein_distance_in_pulls": float(distribution_gaps.sum()),
    }


def load_observed_intervals(csv_path, column_name="pity"):
    with open(csv_path, newline="", encoding="utf-8") as csv_file:
        return [int(row[column_name]) for row in csv.DictReader(csv_file) if row[column_name].strip()]


def write_rows_to_csv(rows, csv_path):
    column_names = list(rows[0].keys())
    with open(csv_path, "w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=column_names)
        writer.writeheader()
        for row in rows:
            printable_row = dict(row)
            printable_row["copy_distribution"] = json.dumps(row["copy_distribution"])
            writer.writerow(printable_row)


def write_run_configuration(json_path, models, trial_count, seed, patch_count):
    configuration = {
        "trials_per_configuration": trial_count,
        "seed": seed,
        "patch_count": patch_count,
        "accounting_versions": ACCOUNTING_VERSIONS,
        "equal_pull_budgets": EQUAL_PULL_BUDGETS,
        "placeholder_income_per_patch": PLACEHOLDER_INCOME_PER_PATCH,
        "illustrative_refund_settings": ILLUSTRATIVE_REFUND_SETTINGS,
        "models": [vars(rules) for rules in models],
    }
    with open(json_path, "w", encoding="utf-8") as json_file:
        json.dump(configuration, json_file, indent=2)


def main():
    parser = argparse.ArgumentParser(description="Monte Carlo simulation of gacha banner systems")
    parser.add_argument("--trials", type=int, default=DEFAULT_TRIALS)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--patches", type=int, default=DEFAULT_PATCH_COUNT)
    parser.add_argument("--output", default="results")
    arguments = parser.parse_args()

    output_folder = Path(arguments.output)
    output_folder.mkdir(parents=True, exist_ok=True)
    rows = run_experiment_matrix(trial_count=arguments.trials, seed=arguments.seed, patch_count=arguments.patches)
    write_rows_to_csv(rows, output_folder / "summary.csv")
    write_run_configuration(
        output_folder / "run_config.json", DEFAULT_MODELS, arguments.trials, arguments.seed, arguments.patches
    )
    print(f"Wrote {len(rows)} summary rows to {output_folder / 'summary.csv'}")


if __name__ == "__main__":
    main()

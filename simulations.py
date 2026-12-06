import argparse
import csv
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy

import gacha_sim
import monte_carlo_sim as mc
from gacha_sim import AE_params, HSR_params, GachaSystem

PROJECT_FOLDER = Path(__file__).resolve().parent
HSR_OBSERVED_FILE = PROJECT_FOLDER / "starrailstation_data_2026-12-04" / "character_banners" / "completed_character_distribution.json"
ENDFIELD_OBSERVED_FILE = PROJECT_FOLDER / "trackmypulls_endfield_data_2026-12-04" / "character_banners" / "six_star_distribution.json"

EQUAL_BUDGETS = [40, 80, 120, 160, 200, 240]
ACCOUNTING_VERSIONS = ["A", "B"]
PATCH_COUNT = 2
PITY_TRIALS = 100_000
GEOMETRIC_RATE = 0.02
GEOMETRIC_PULLS = 50
GEOMETRIC_TRIALS = 40_000
FIRST_COPY_CAPS = {"HSR": 180, "Endfield": 120}
HEADLINE_BUDGETS = [80, 120, 160]


def soft_pity_start_for_first_boost(first_boosted_pull):
    return first_boosted_pull - 2


MODELS = [
    {"name": "HSR", "game": "HSR", "params": HSR_params, "failsafe": False, "baseline": True},
    {
        "name": "HSR first boost 74",
        "game": "HSR",
        "params": {**HSR_params, "soft_pity_start": soft_pity_start_for_first_boost(74)},
        "failsafe": False,
        "baseline": False,
    },
    {
        "name": "HSR first boost 75",
        "game": "HSR",
        "params": {**HSR_params, "soft_pity_start": soft_pity_start_for_first_boost(75)},
        "failsafe": False,
        "baseline": False,
    },
    {
        "name": "HSR first boost 76",
        "game": "HSR",
        "params": {**HSR_params, "soft_pity_start": soft_pity_start_for_first_boost(76)},
        "failsafe": False,
        "baseline": False,
    },
    {"name": "HSR 56.25% featured", "game": "HSR", "params": HSR_params, "failsafe": True, "baseline": False},
    {"name": "Endfield", "game": "Endfield", "params": AE_params, "failsafe": False, "baseline": True},
    {
        "name": "Endfield first boost 66",
        "game": "Endfield",
        "params": {**AE_params, "soft_pity_start": soft_pity_start_for_first_boost(66)},
        "failsafe": False,
        "baseline": False,
    },
    {"name": "Endfield 55.6% featured", "game": "Endfield", "params": AE_params, "failsafe": True, "baseline": False},
]


def make_engine(model):
    return GachaSystem(model["params"], model["failsafe"])


def has_free_pulls(model):
    return model["params"]["bonus_pull"] is not None


def chance_on_pull(model, pull_number):
    if pull_number >= model["params"]["hard_pity"]:
        return 1.0
    engine = make_engine(model)
    engine.pity = pull_number - 1
    return engine.current_rate()


def first_boosted_pull(model):
    base_rate = model["params"]["base_rate"]
    for pull_number in range(1, model["params"]["hard_pity"]):
        if chance_on_pull(model, pull_number) > base_rate:
            return pull_number
    return None


def exact_average_pity(model):
    chance_no_drop_yet = 1.0
    average = 0.0
    for pull_number in range(1, model["params"]["hard_pity"] + 1):
        average += chance_no_drop_yet
        chance_no_drop_yet *= 1 - chance_on_pull(model, pull_number)
    return average


def budget_scenarios(model):
    scenarios = [("Equal pulls", budget, False) for budget in EQUAL_BUDGETS]
    scenarios += [(name, budget, True) for name, budget in model["params"]["pull_budget"].items()]
    return scenarios


def play_patch(engine, new_paid_pulls, accounting, saved_paid_pulls):
    paid_pulls_available = saved_paid_pulls + new_paid_pulls
    attempt_limit = new_paid_pulls if accounting == "A" else math.inf
    attempts = 0
    regular_pulls = 0
    while attempts < attempt_limit and paid_pulls_available > 0:
        urgent_pulls_before = engine.extra_pull_count
        # Reserve one attempt for the regular pull. Only simulate bonus pulls
        # that fit under A's cap, so excess wins never enter the distribution.
        urgent_pull_limit = min(10, attempt_limit - attempts - 1) if accounting == "A" else 10
        engine.pull(urgent_pull_limit=urgent_pull_limit)
        paid_pulls_available -= 1
        regular_pulls += 1
        attempts += 1 + engine.extra_pull_count - urgent_pulls_before
    return {
        "copies": engine.featured_copy,
        "first_copy_pull": engine.first_copy_milestone,
        "attempts": attempts,
        "regular_pulls": regular_pulls,
        "urgent_pulls": engine.extra_pull_count,
        "paid_pulls_left": paid_pulls_available,
    }


def two_patch_trial(model, pulls_per_patch, accounting):
    engine = make_engine(model)
    saved_paid_pulls = 0
    patches = []
    for patch_index in range(PATCH_COUNT):
        if patch_index > 0:
            engine.new_season()
        patch = play_patch(engine, pulls_per_patch, accounting, saved_paid_pulls)
        saved_paid_pulls = patch["paid_pulls_left"]
        patches.append(patch)
    return patches


def unlimited_first_copy_trial(model):
    engine = make_engine(model)
    while engine.first_copy_milestone is None:
        engine.pull()
    return engine.first_copy_milestone


def pity_at_drop_trial(model):
    engine = make_engine(model)
    while not engine.history:
        engine.pull()
    return engine.history[0][0]


def urgent_comparison_trial(model):
    """Paired first-drop waits: regular-only pity and all attempts in order."""
    engine = make_engine(model)
    first_including_urgent = None
    while not engine.history:
        urgent_before = engine.extra_pull_count
        extra_wins_before = len(engine.extra_history)
        engine.pull()
        if first_including_urgent is None:
            # The regular pull happens before its milestone reward.
            if engine.history:
                first_including_urgent = engine.pull_number + urgent_before
            elif len(engine.extra_history) > extra_wins_before:
                _, urgent_index, _ = engine.extra_history[extra_wins_before]
                first_including_urgent = engine.pull_number + urgent_before + urgent_index + 1
    return engine.history[0][0], first_including_urgent


def run_urgent_comparison(observed_counts, base_seed, output_folder, trial_count=PITY_TRIALS):
    rows, distributions = [], []
    figure, axes = plt.subplots(1, 3, figsize=(16, 4.8), sharey=True)
    models = [model for model in MODELS if model["game"] == "Endfield"]
    observed = observed_counts["Endfield"]
    observed_cdf = mc.cumulative_distribution(observed)
    for axis, model in zip(axes, models):
        seed = mc.seed_from_labels(base_seed, model["name"], "urgent inclusion sensitivity")
        trials = mc.run_trials(lambda: urgent_comparison_trial(model), trial_count, seed)
        axis.step(list(observed_cdf), [100 * x for x in observed_cdf.values()], where="post", color="black", label="Tracker: counting unknown")
        for index, label, units in (
            (0, "Excluded", "regular pulls"),
            (1, "Included immediately", "total attempts"),
        ):
            values = [trial[index] for trial in trials]
            counts = mc.histogram(values)
            cumulative = mc.cumulative_distribution(counts)
            rows.append({
                "model": model["name"], "urgent_pulls": label, "waiting_time_unit": units,
                "trials": trial_count, "mean_wait": rounded(float(numpy.mean(values)), 3),
                "ks_distance": rounded(mc.kolmogorov_smirnov_distance(counts, observed), 4),
                "wasserstein_distance": rounded(mc.wasserstein_distance(counts, observed), 3),
                "comparison_status": "exploratory: tracker counting convention unverified",
            })
            for wait, count in sorted(counts.items()):
                distributions.append({"model": model["name"], "urgent_pulls": label,
                    "waiting_time_unit": units, "wait": wait, "count": count,
                    "probability": count / trial_count})
            axis.step(list(cumulative), [100 * x for x in cumulative.values()], where="post", label=f"{label} ({units})")
        axis.set(title=model["name"], xlabel="Attempts to first top-rarity drop", ylabel="Cumulative share (%)")
        axis.grid(alpha=0.3)
        axis.legend(fontsize=7)
    figure.suptitle("Urgent-pull sensitivity: regular-only pity vs total attempts (different counting conventions)")
    figure.tight_layout()
    figure.savefig(output_folder / "07_urgent_pull_comparison.png", dpi=150)
    plt.close(figure)
    write_csv(rows, output_folder / "07_urgent_pull_comparison.csv")
    write_csv(distributions, output_folder / "07_urgent_pull_distributions.csv")
    return rows


def rounded(value, digits=1):
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    return round(value, digits)


def percent(value):
    return rounded(100 * value, 1)


def summarize_patch(model, budget_type, pulls_per_patch, placeholder, accounting, patch_number, patches, note=""):
    trial_count = len(patches)
    copies = [patch["copies"] for patch in patches]
    successful_first_pulls = [patch["first_copy_pull"] for patch in patches if patch["first_copy_pull"] is not None]
    chance = mc.proportion_with_confidence(len(successful_first_pulls), trial_count)
    duplicates = mc.mean_with_confidence([max(copy_count - 1, 0) for copy_count in copies])
    copy_shares = mc.probability_distribution(mc.histogram([min(copy_count, 3) for copy_count in copies]))
    first_copy = mc.summarize(successful_first_pulls) if successful_first_pulls else {}
    return {
        "model": model["name"],
        "game": model["game"],
        "budget_type": budget_type,
        "pulls_per_patch": pulls_per_patch,
        "income_budget": "yes" if placeholder else "no",
        "accounting": accounting,
        "patch": patch_number,
        "chance_of_featured_percent": percent(chance["proportion"]),
        "chance_low_95_percent": percent(chance["low"]),
        "chance_high_95_percent": percent(chance["high"]),
        "first_copy_mean_if_obtained": rounded(first_copy.get("mean")),
        "first_copy_median_if_obtained": rounded(first_copy.get("percentile_50")),
        "first_copy_p75_if_obtained": rounded(first_copy.get("percentile_75")),
        "first_copy_p90_if_obtained": rounded(first_copy.get("percentile_90")),
        "first_copy_p95_if_obtained": rounded(first_copy.get("percentile_95")),
        "expected_dupes": rounded(duplicates["mean"], 3),
        "expected_dupes_low_95": rounded(duplicates["low"], 3),
        "expected_dupes_high_95": rounded(duplicates["high"], 3),
        "percent_0_copies": percent(copy_shares.get(0, 0.0)),
        "percent_1_copy": percent(copy_shares.get(1, 0.0)),
        "percent_2_copies": percent(copy_shares.get(2, 0.0)),
        "percent_3_or_more_copies": percent(copy_shares.get(3, 0.0)),
        "average_pulls_made": rounded(float(numpy.mean([patch["attempts"] for patch in patches]))),
        "average_urgent_pulls": rounded(float(numpy.mean([patch["urgent_pulls"] for patch in patches]))),
        "average_paid_pulls_left": rounded(float(numpy.mean([patch["paid_pulls_left"] for patch in patches]))),
        "trials": trial_count,
        "note": note,
    }


def run_budget_experiment(model, trial_count, base_seed, budget_checks):
    rows = []
    for budget_type, pulls_per_patch, placeholder in budget_scenarios(model):
        seed = mc.seed_from_labels(base_seed, model["name"], budget_type, pulls_per_patch)
        trials_by_accounting = {}
        for accounting in ACCOUNTING_VERSIONS:
            if accounting == "B" and not has_free_pulls(model):
                continue
            trials_by_accounting[accounting] = mc.run_trials(
                lambda: two_patch_trial(model, pulls_per_patch, accounting), trial_count, seed
            )
        for accounting in ACCOUNTING_VERSIONS:
            note = ""
            trials = trials_by_accounting.get(accounting)
            if trials is None:
                trials = trials_by_accounting["A"]
                note = "same as A: no free pulls in this game"
            for patch_index in range(PATCH_COUNT):
                patches = [trial[patch_index] for trial in trials]
                rows.append(
                    summarize_patch(model, budget_type, pulls_per_patch, placeholder, accounting, patch_index + 1, patches, note)
                )
                attempts = [patch["attempts"] for patch in patches]
                if accounting == "A":
                    budget_checks["most_pulls_over_budget_under_A"] = max(
                        budget_checks["most_pulls_over_budget_under_A"], max(attempts) - pulls_per_patch
                    )
                else:
                    budget_checks["most_paid_pulls_left_under_B"] = max(
                        budget_checks["most_paid_pulls_left_under_B"], max(patch["paid_pulls_left"] for patch in patches)
                    )
                    budget_checks["fewest_pulls_under_B_minus_budget"] = min(
                        budget_checks["fewest_pulls_under_B_minus_budget"], min(attempts) - pulls_per_patch
                    )
    return rows


def run_unlimited_first_copy(model, trial_count, base_seed):
    seed = mc.seed_from_labels(base_seed, model["name"], "unlimited first copy")
    first_copy_pulls = mc.run_trials(lambda: unlimited_first_copy_trial(model), trial_count, seed)
    summary = mc.summarize(first_copy_pulls)
    row = {
        "model": model["name"],
        "game": model["game"],
        "trials": trial_count,
        "mean": rounded(summary["mean"]),
        "mean_low_95": rounded(summary["mean_low"]),
        "mean_high_95": rounded(summary["mean_high"]),
        "median": rounded(summary["percentile_50"]),
        "p75": rounded(summary["percentile_75"]),
        "p90": rounded(summary["percentile_90"]),
        "p95": rounded(summary["percentile_95"]),
        "fastest": int(summary["minimum"]),
        "slowest": int(summary["maximum"]),
    }
    for threshold in (80, 90, 120, 160, 180):
        row[f"percent_within_{threshold}_pulls"] = percent(mc.chance_at_most(first_copy_pulls, threshold))
    distribution_rows = []
    counts = mc.histogram(first_copy_pulls)
    cumulative = mc.cumulative_distribution(counts)
    for pull_number, count in counts.items():
        distribution_rows.append(
            {
                "model": model["name"],
                "first_copy_on_pull": pull_number,
                "trials": count,
                "percent_of_trials": rounded(100 * count / trial_count, 3),
                "cumulative_percent": rounded(100 * cumulative[pull_number], 2),
            }
        )
    return row, distribution_rows, first_copy_pulls


def load_observed_counts():
    hsr_data = json.loads(HSR_OBSERVED_FILE.read_text(encoding="utf-8"))
    endfield_data = json.loads(ENDFIELD_OBSERVED_FILE.read_text(encoding="utf-8"))
    return {
        "HSR": {row["pity"]: row["five_star_count"] for row in hsr_data["distribution"]},
        "Endfield": {row["pity"]: row["count"] for row in endfield_data["distribution"]},
    }


def hazard_from_counts(counts_by_pity):
    remaining = sum(counts_by_pity.values())
    hazards = {}
    for pity, count in sorted(counts_by_pity.items()):
        hazards[pity] = count / remaining if remaining else math.nan
        remaining -= count
    return hazards


def run_pity_comparison(model, observed_counts, base_seed):
    seed = mc.seed_from_labels(base_seed, model["name"], "pity at drop")
    pities = mc.run_trials(lambda: pity_at_drop_trial(model), PITY_TRIALS, seed)
    simulated_counts = mc.histogram(pities)
    observed = observed_counts[model["game"]]
    return simulated_counts, {
        "model": model["name"],
        "game": model["game"],
        "first_boosted_pull": first_boosted_pull(model) or "none",
        "simulated_drops": PITY_TRIALS,
        "observed_drops": sum(observed.values()),
        "simulated_average_pity": rounded(float(numpy.mean(pities)), 2),
        "observed_average_pity": rounded(sum(pity * count for pity, count in observed.items()) / sum(observed.values()), 2),
        "ks_distance": rounded(mc.kolmogorov_smirnov_distance(simulated_counts, observed), 4),
        "wasserstein_distance_pulls": rounded(mc.wasserstein_distance(simulated_counts, observed), 3),
    }


def check_row(check, model_name, expected, simulated, passed):
    return {"check": check, "model": model_name, "expected": expected, "simulated": simulated, "result": "PASS" if passed else "FAIL"}


def geometric_check(base_seed):
    params = {
        **HSR_params,
        "base_rate": GEOMETRIC_RATE,
        "soft_pity_start": None,
        "hard_pity": 10**9,
        "featured_prob": 1.0,
        "bonus_pull": None,
        "guarantee_after_loss": False,
        "first_featured_guarantee": None,
    }

    def trial():
        engine = GachaSystem(params)
        for _ in range(GEOMETRIC_PULLS):
            engine.pull()
        return engine.featured_copy > 0

    hits = mc.run_trials(trial, GEOMETRIC_TRIALS, mc.seed_from_labels(base_seed, "geometric"))
    chance = mc.proportion_with_confidence(sum(hits), len(hits))
    exact = 1 - (1 - GEOMETRIC_RATE) ** GEOMETRIC_PULLS
    return check_row(
        f"No pity, {GEOMETRIC_RATE:.0%} per pull: chance of a drop within {GEOMETRIC_PULLS} pulls",
        "test case",
        round(exact, 4),
        f"{chance['proportion']:.4f} (95% {chance['low']:.4f}-{chance['high']:.4f})",
        chance["low"] <= exact <= chance["high"],
    )


def model_checks(model, simulated_pity_counts, unlimited_first_copy_pulls):
    rows = []
    hard_pity = model["params"]["hard_pity"]
    largest_pity = max(simulated_pity_counts)
    rows.append(check_row("Longest wait for a top-rarity drop", model["name"], f"at most {hard_pity}", largest_pity, largest_pity <= hard_pity))

    pities = [pity for pity, count in simulated_pity_counts.items() for _ in range(count)]
    average = mc.mean_with_confidence(pities)
    exact = exact_average_pity(model)
    margin = 4 * average["standard_error"]
    rows.append(
        check_row(
            "Average pity at a top-rarity drop vs exact value from the rate curve",
            model["name"],
            round(exact, 2),
            round(average["mean"], 2),
            abs(average["mean"] - exact) <= margin,
        )
    )

    soft_pity_start = model["params"]["soft_pity_start"]
    expected_boost = soft_pity_start + 2 if soft_pity_start is not None else None
    actual_boost = first_boosted_pull(model)
    rows.append(
        check_row(
            "First pull with a soft-pity boost",
            model["name"],
            expected_boost if expected_boost is not None else "none",
            actual_boost if actual_boost is not None else "none",
            actual_boost == expected_boost,
        )
    )

    cap = FIRST_COPY_CAPS[model["game"]]
    slowest = max(unlimited_first_copy_pulls)
    rows.append(check_row("Slowest first featured copy (regular pulls)", model["name"], f"at most {cap}", slowest, slowest <= cap))
    return rows


def budget_check_rows(budget_checks):
    return [
        check_row("Accounting A: pulls over the budget", "all", 0, budget_checks["most_pulls_over_budget_under_A"], budget_checks["most_pulls_over_budget_under_A"] <= 0),
        check_row("Accounting B: paid pulls left unspent", "all", 0, budget_checks["most_paid_pulls_left_under_B"], budget_checks["most_paid_pulls_left_under_B"] == 0),
        check_row("Accounting B: pulls made minus budget (never below 0)", "all", "at least 0", budget_checks["fewest_pulls_under_B_minus_budget"], budget_checks["fewest_pulls_under_B_minus_budget"] >= 0),
    ]


def write_csv(rows, path):
    with open(path, "w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def rate_curve_rows(observed_counts):
    rows = []
    observed_hazards = {game: hazard_from_counts(counts) for game, counts in observed_counts.items()}
    for model in MODELS:
        for pull_number in range(1, model["params"]["hard_pity"] + 1):
            observed = observed_hazards[model["game"]].get(pull_number)
            rows.append(
                {
                    "model": model["name"],
                    "game": model["game"],
                    "pull_since_last_top_rarity": pull_number,
                    "model_chance_percent": rounded(100 * chance_on_pull(model, pull_number), 3),
                    "observed_chance_percent": rounded(100 * observed, 3) if observed is not None else "",
                }
            )
    return rows


def plot_rate_curves(curve_rows, path):
    figure, axes = plt.subplots(1, 2, figsize=(13, 4.8))
    for axis, game in zip(axes, ["HSR", "Endfield"]):
        game_rows = [row for row in curve_rows if row["game"] == game]
        observed_rows = [row for row in game_rows if row["model"] == game and row["observed_chance_percent"] != ""]
        axis.scatter(
            [row["pull_since_last_top_rarity"] for row in observed_rows],
            [row["observed_chance_percent"] for row in observed_rows],
            color="black",
            s=10,
            label="Observed (tracker data)",
            zorder=3,
        )
        for model in MODELS:
            if model["game"] != game or model["failsafe"]:
                continue
            rows = [row for row in game_rows if row["model"] == model["name"]]
            axis.plot([row["pull_since_last_top_rarity"] for row in rows], [row["model_chance_percent"] for row in rows], label=model["name"])
        axis.set(title=f"{game}: top-rarity chance on each pull", xlabel="Pulls since last top-rarity drop", ylabel="Chance (%)")
        axis.set_yscale("log")
        axis.grid(alpha=0.3)
        axis.legend(fontsize=8)
    figure.tight_layout()
    figure.savefig(path, dpi=150)
    plt.close(figure)


def plot_first_copy(first_copy_by_model, path):
    figure, axes = plt.subplots(1, 2, figsize=(13, 4.8), sharey=True)
    for axis, game in zip(axes, ["HSR", "Endfield"]):
        for model in MODELS:
            if model["game"] != game:
                continue
            cumulative = mc.cumulative_distribution(mc.histogram(first_copy_by_model[model["name"]]))
            axis.step(list(cumulative.keys()), [100 * share for share in cumulative.values()], where="post", label=model["name"])
        for level in (50, 90):
            axis.axhline(level, color="grey", linestyle=":", linewidth=1)
        axis.set(title=f"{game}: pulls until the first featured copy (no budget limit)", xlabel="Regular pulls", ylabel="Players with a copy (%)")
        axis.grid(alpha=0.3)
        axis.legend(fontsize=8)
    figure.tight_layout()
    figure.savefig(path, dpi=150)
    plt.close(figure)


def plot_budget_success(budget_rows, path):
    figure, axes = plt.subplots(PATCH_COUNT, 2, figsize=(13, 8.5), sharey=True)
    colors = plt.rcParams["axes.prop_cycle"].by_key()["color"]
    for patch_index in range(PATCH_COUNT):
        for game_index, game in enumerate(["HSR", "Endfield"]):
            axis = axes[patch_index][game_index]
            game_models = [model for model in MODELS if model["game"] == game]
            for color, model in zip(colors, game_models):
                accountings = ACCOUNTING_VERSIONS if has_free_pulls(model) else ["A"]
                for accounting in accountings:
                    rows = [
                        row
                        for row in budget_rows
                        if row["model"] == model["name"]
                        and row["accounting"] == accounting
                        and row["patch"] == patch_index + 1
                        and row["budget_type"] == "Equal pulls"
                    ]
                    label = model["name"] if len(accountings) == 1 else f"{model['name']} ({accounting})"
                    axis.plot(
                        [row["pulls_per_patch"] for row in rows],
                        [row["chance_of_featured_percent"] for row in rows],
                        "-" if accounting == "A" else "--",
                        color=color,
                        marker="o",
                        markersize=3,
                        label=label,
                    )
            axis.set(title=f"{game}, patch {patch_index + 1}", xlabel="Paid pulls per patch", ylabel="Chance of the featured character (%)")
            axis.grid(alpha=0.3)
            axis.legend(fontsize=7)
    figure.suptitle("Equal-pull budgets. Endfield: solid = A (urgent pulls count against the budget), dashed = B (urgent pulls on top)")
    figure.tight_layout()
    figure.savefig(path, dpi=150)
    plt.close(figure)


def plot_pity_comparison(simulated_counts_by_model, observed_counts, path):
    figure, axes = plt.subplots(1, 2, figsize=(13, 4.8))
    for axis, game in zip(axes, ["HSR", "Endfield"]):
        observed = mc.probability_distribution(observed_counts[game])
        axis.bar(list(observed.keys()), [100 * share for share in observed.values()], color="lightgrey", label="Observed (tracker data)")
        for model in MODELS:
            if model["game"] != game or model["failsafe"]:
                continue
            simulated = mc.probability_distribution(simulated_counts_by_model[model["name"]])
            axis.plot(list(simulated.keys()), [100 * share for share in simulated.values()], label=model["name"])
        axis.set(title=f"{game}: pity at each top-rarity drop", xlabel="Pity", ylabel="Share of drops (%)")
        axis.grid(alpha=0.3)
        axis.legend(fontsize=8)
    figure.tight_layout()
    figure.savefig(path, dpi=150)
    plt.close(figure)


def find_budget_row(budget_rows, model_name, budget_type, pulls_per_patch, accounting, patch):
    return next(
        row
        for row in budget_rows
        if row["model"] == model_name
        and row["budget_type"] == budget_type
        and row["pulls_per_patch"] == pulls_per_patch
        and row["accounting"] == accounting
        and row["patch"] == patch
    )


def headline_text(trial_count, base_seed, validation_rows, first_copy_rows, budget_rows, comparison_rows):
    failures = [row for row in validation_rows if row["result"] == "FAIL"]
    lines = [
        "HEADLINE NUMBERS",
        f"Trials per configuration: {trial_count}. Pity comparison: {PITY_TRIALS} simulated drops per model. Seed: {base_seed}.",
        "First-copy pulls are regular pulls; an Endfield urgent-pull win counts as the pull that triggered it.",
        "",
        f"VALIDATION: {len(validation_rows) - len(failures)} of {len(validation_rows)} checks passed (05_validation_checks.csv)",
    ]
    for row in failures:
        lines.append(f"  FAILED: {row['check']} [{row['model']}] expected {row['expected']}, got {row['simulated']}")

    lines += ["", "PULLS UNTIL THE FIRST FEATURED COPY, NO BUDGET LIMIT (02_first_copy_unlimited.csv)"]
    for row in first_copy_rows:
        lines.append(
            f"  {row['model']}: mean {row['mean']} (95% {row['mean_low_95']}-{row['mean_high_95']}), "
            f"median {row['median']}, 90% of players by {row['p90']}, slowest {row['slowest']}"
        )

    lines += ["", "CHANCE OF THE FEATURED CHARACTER IN PATCH 1, EQUAL PULLS (04_budget_results.csv)"]
    for model in MODELS:
        parts = []
        for budget in HEADLINE_BUDGETS:
            a_row = find_budget_row(budget_rows, model["name"], "Equal pulls", budget, "A", 1)
            if has_free_pulls(model):
                b_row = find_budget_row(budget_rows, model["name"], "Equal pulls", budget, "B", 1)
                parts.append(f"{budget} pulls: A {a_row['chance_of_featured_percent']}% / B {b_row['chance_of_featured_percent']}%")
            else:
                parts.append(f"{budget} pulls: {a_row['chance_of_featured_percent']}%")
        lines.append(f"  {model['name']}: " + "; ".join(parts))

    lines += ["", "PATCH 1 -> PATCH 2 WITH 120 PULLS PER PATCH (unspent pulls carry over)"]
    for model in MODELS:
        if not model["baseline"]:
            continue
        for accounting in (ACCOUNTING_VERSIONS if has_free_pulls(model) else ["A"]):
            first = find_budget_row(budget_rows, model["name"], "Equal pulls", 120, accounting, 1)
            second = find_budget_row(budget_rows, model["name"], "Equal pulls", 120, accounting, 2)
            label = f"{model['name']} ({accounting})" if has_free_pulls(model) else model["name"]
            lines.append(
                f"  {label}: chance {first['chance_of_featured_percent']}% -> {second['chance_of_featured_percent']}%, "
                f"expected dupes {first['expected_dupes']} -> {second['expected_dupes']}"
            )

    lines += ["", "WHICH MODEL MATCHES THE OBSERVED PITY DATA (06_pity_comparison.csv; smaller is closer)"]
    for game in ["HSR", "Endfield"]:
        game_rows = [row for row in comparison_rows if row["game"] == game]
        best = min(game_rows, key=lambda row: row["wasserstein_distance_pulls"])
        for row in game_rows:
            marker = "  <- closest" if row is best else ""
            lines.append(
                f"  {row['model']}: Wasserstein {row['wasserstein_distance_pulls']} pulls, KS {row['ks_distance']}, "
                f"average pity {row['simulated_average_pity']} vs observed {row['observed_average_pity']}{marker}"
            )

    lines += ["", "INCOME BUDGETS, PATCH 1 -> PATCH 2 (pulls per patch from the sources in gacha_sim.py)"]
    for model in MODELS:
        if not model["baseline"]:
            continue
        for budget_type, pulls_per_patch in model["params"]["pull_budget"].items():
            for accounting in (ACCOUNTING_VERSIONS if has_free_pulls(model) else ["A"]):
                first = find_budget_row(budget_rows, model["name"], budget_type, pulls_per_patch, accounting, 1)
                second = find_budget_row(budget_rows, model["name"], budget_type, pulls_per_patch, accounting, 2)
                label = f"{model['name']} ({accounting})" if has_free_pulls(model) else model["name"]
                lines.append(
                    f"  {label}, {budget_type} ({pulls_per_patch}/patch): chance {first['chance_of_featured_percent']}% -> "
                    f"{second['chance_of_featured_percent']}%"
                )

    lines += [
        "",
        "FILES",
        "  01_pull_chance.csv / .png          model chance on each pull, with the observed rate from tracker data",
        "  02_first_copy_unlimited.csv        first-copy statistics with no budget limit",
        "  03_first_copy_distribution.csv     share of trials getting the first copy on each pull",
        "  02_first_copy_unlimited.png        cumulative share of players with a copy",
        "  04_budget_results.csv / .png       chance, first-copy stats, dupes and copy shares by budget, accounting and patch",
        "  05_validation_checks.csv           every check with expected vs simulated and PASS/FAIL",
        "  06_pity_comparison.csv / .png      simulated vs observed pity at each top-rarity drop",
        "  07_urgent_pull_comparison.csv / .png  Endfield urgent pulls excluded vs included immediately; exploratory",
        "  07_urgent_pull_distributions.csv    first top-rarity waiting-time distributions under both conventions",
    ]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description="Run the full gacha experiments with gacha_sim.py and monte_carlo_sim.py")
    parser.add_argument("--trials", type=int, default=gacha_sim.NUM_TRIALS)
    parser.add_argument("--seed", type=int, default=gacha_sim.SEED)
    parser.add_argument("--output", default=str(PROJECT_FOLDER / "results"))
    arguments = parser.parse_args()

    output_folder = Path(arguments.output)
    output_folder.mkdir(parents=True, exist_ok=True)
    trial_count = arguments.trials
    base_seed = arguments.seed
    observed_counts = load_observed_counts()

    curve_rows = rate_curve_rows(observed_counts)
    write_csv(curve_rows, output_folder / "01_pull_chance.csv")
    plot_rate_curves(curve_rows, output_folder / "01_pull_chance.png")
    print("Pull chance curves done", flush=True)

    first_copy_rows = []
    distribution_rows = []
    first_copy_by_model = {}
    for model in MODELS:
        row, distribution, first_copy_pulls = run_unlimited_first_copy(model, trial_count, base_seed)
        first_copy_rows.append(row)
        distribution_rows += distribution
        first_copy_by_model[model["name"]] = first_copy_pulls
        print(f"Unlimited first copy done: {model['name']}", flush=True)
    write_csv(first_copy_rows, output_folder / "02_first_copy_unlimited.csv")
    write_csv(distribution_rows, output_folder / "03_first_copy_distribution.csv")
    plot_first_copy(first_copy_by_model, output_folder / "02_first_copy_unlimited.png")

    comparison_rows = []
    simulated_counts_by_model = {}
    for model in MODELS:
        simulated_counts, row = run_pity_comparison(model, observed_counts, base_seed)
        simulated_counts_by_model[model["name"]] = simulated_counts
        comparison_rows.append(row)
        print(f"Pity comparison done: {model['name']}", flush=True)
    write_csv(comparison_rows, output_folder / "06_pity_comparison.csv")
    plot_pity_comparison(simulated_counts_by_model, observed_counts, output_folder / "06_pity_comparison.png")
    run_urgent_comparison(observed_counts, base_seed, output_folder)

    budget_checks = {
        "most_pulls_over_budget_under_A": -math.inf,
        "most_paid_pulls_left_under_B": 0,
        "fewest_pulls_under_B_minus_budget": math.inf,
    }
    budget_rows = []
    for model in MODELS:
        budget_rows += run_budget_experiment(model, trial_count, base_seed, budget_checks)
        print(f"Budget experiments done: {model['name']}", flush=True)
    write_csv(budget_rows, output_folder / "04_budget_results.csv")
    plot_budget_success(budget_rows, output_folder / "04_budget_results.png")

    validation_rows = [geometric_check(base_seed)]
    for model in MODELS:
        validation_rows += model_checks(model, simulated_counts_by_model[model["name"]], first_copy_by_model[model["name"]])
    validation_rows += budget_check_rows(budget_checks)
    write_csv(validation_rows, output_folder / "05_validation_checks.csv")

    headline = headline_text(trial_count, base_seed, validation_rows, first_copy_rows, budget_rows, comparison_rows)
    (output_folder / "00_headline_numbers.txt").write_text(headline, encoding="utf-8")
    print()
    print(headline)


if __name__ == "__main__":
    main()

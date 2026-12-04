import argparse
import csv
import math
import random
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy

import gacha_sim
import monte_carlo_simulation as reference
from gacha_sim import AE_params, HSR_params, GachaSystem

MODELS = [
    {
        "name": "HSR",
        "params": HSR_params,
        "featured_in_loss_pool": False,
        "reference_rules": reference.HSR_RULES,
        "featured_share_expected": 0.5,
        "first_copy_cap": 180,
    },
    {
        "name": "HSR soft pity from 74",
        "params": {**HSR_params, "soft_pity_start": 74, "soft_pity_step": 0.06},
        "featured_in_loss_pool": False,
        "reference_rules": reference.HSR_SOFT_PITY_HYPOTHESIS,
        "featured_share_expected": 0.5,
        "first_copy_cap": 180,
    },
    {
        "name": "HSR 56.25% featured",
        "params": HSR_params,
        "featured_in_loss_pool": True,
        "reference_rules": reference.HSR_FEATURED_IN_LOSS_POOL_HYPOTHESIS,
        "featured_share_expected": 0.5625,
        "first_copy_cap": 180,
    },
    {
        "name": "Endfield",
        "params": AE_params,
        "featured_in_loss_pool": False,
        "reference_rules": reference.ENDFIELD_RULES,
        "featured_share_expected": 0.5,
        "first_copy_cap": 120,
    },
]

EQUAL_BUDGETS = [40, 80, 120, 160, 200, 240]
ACCOUNTING_VERSIONS = ["A", "B"]
PATCH_COUNT = 2
WITHIN_PULL_MARKS = [80, 90, 120, 160, 180]
GAP_CHECK_PULLS = 200_000
GEOMETRIC_RATE = 0.02
GEOMETRIC_PULLS = 50


def seed_for(base_seed, *labels):
    random.seed("|".join(str(label) for label in (base_seed, *labels)))


def new_engine(model):
    return GachaSystem(model["params"], failsafe5050=model["featured_in_loss_pool"])


def top_rarity_chance(model, pull_number):
    if pull_number >= model["params"]["hard_pity"]:
        return 1.0
    engine = new_engine(model)
    engine.pity = pull_number
    return engine.current_rate()


def rate_curve(model):
    rows = []
    chance_nothing_yet = 1.0
    expected_pulls = 0.0
    for pull_number in range(1, model["params"]["hard_pity"] + 1):
        chance = top_rarity_chance(model, pull_number)
        expected_pulls += chance_nothing_yet
        chance_nothing_yet *= 1 - chance
        rows.append(
            {
                "model": model["name"],
                "pull_since_last_top_rarity": pull_number,
                "chance_this_pull_percent": round(100 * chance, 2),
                "chance_by_this_pull_percent": round(100 * (1 - chance_nothing_yet), 2),
            }
        )
    return rows, expected_pulls


def pull_and_track(engine, banner):
    copies_before = engine.featured_copy
    history_length_before = len(engine.history)
    urgent_history_length_before = len(engine.extra_history)
    urgent_count_before = engine.extra_pull_count
    attempts_before = banner["attempts"]

    engine.pull()

    urgent_pulls_now = engine.extra_pull_count - urgent_count_before
    banner["attempts"] += 1 + urgent_pulls_now
    banner["urgent_pulls"] += urgent_pulls_now

    if copies_before == 0 and engine.featured_copy > 0:
        new_regular_entries = engine.history[history_length_before:]
        if new_regular_entries and new_regular_entries[-1][1]:
            banner["first_copy_attempt"] = attempts_before + 1
        else:
            new_urgent_entries = engine.extra_history[urgent_history_length_before:]
            winning_index = next(entry[1] for entry in new_urgent_entries if entry[2])
            banner["first_copy_attempt"] = attempts_before + 1 + winning_index + 1
        banner["first_copy_regular_pull"] = engine.first_copy_milestone
    return urgent_pulls_now


def new_banner_record():
    return {
        "attempts": 0,
        "urgent_pulls": 0,
        "tickets_used": 0,
        "paid_pulls_spent": 0,
        "first_copy_attempt": None,
        "first_copy_regular_pull": None,
    }


def run_until_first_copy(model):
    engine = new_engine(model)
    banner = new_banner_record()
    while banner["first_copy_attempt"] is None:
        pull_and_track(engine, banner)
    return banner


def run_patch(engine, new_paid_pulls, accounting, saved_paid_pulls):
    banner = new_banner_record()
    tickets = engine.next_banner_tickets
    engine.next_banner_tickets = 0
    tokens_before = engine.tokens
    paid_pulls_available = saved_paid_pulls + new_paid_pulls
    attempt_limit = new_paid_pulls if accounting == "A" else math.inf

    while banner["attempts"] < attempt_limit:
        if tickets > 0:
            tickets -= 1
            banner["tickets_used"] += 1
        elif paid_pulls_available > 0:
            paid_pulls_available -= 1
            banner["paid_pulls_spent"] += 1
        else:
            break
        pull_and_track(engine, banner)

    banner["featured_copies"] = engine.featured_copy
    banner["tokens"] = engine.tokens - tokens_before
    banner["paid_pulls_left"] = paid_pulls_available
    return banner


def run_two_patches(model, pulls_per_patch, accounting):
    engine = new_engine(model)
    saved_paid_pulls = 0
    banners = []
    for patch_number in range(1, PATCH_COUNT + 1):
        if patch_number > 1:
            engine.new_season()
        banner = run_patch(engine, pulls_per_patch, accounting, saved_paid_pulls)
        saved_paid_pulls = banner["paid_pulls_left"]
        banners.append(banner)
    return banners


def percent(value):
    return round(100 * value, 1)


def first_copy_tables(model, trial_count, base_seed):
    seed_for(base_seed, model["name"], "first copy")
    banners = [run_until_first_copy(model) for _ in range(trial_count)]
    attempts = numpy.array([banner["first_copy_attempt"] for banner in banners])
    regular_pulls = numpy.array([banner["first_copy_regular_pull"] for banner in banners])

    summary = {
        "model": model["name"],
        "trials": trial_count,
        "average_pulls": round(float(attempts.mean()), 1),
        "median_pulls": float(numpy.median(attempts)),
        "half_of_players_by": float(numpy.percentile(attempts, 50)),
        "three_quarters_by": float(numpy.percentile(attempts, 75)),
        "ninety_percent_by": float(numpy.percentile(attempts, 90)),
        "ninety_five_percent_by": float(numpy.percentile(attempts, 95)),
        "fastest": int(attempts.min()),
        "slowest": int(attempts.max()),
    }
    for mark in WITHIN_PULL_MARKS:
        summary[f"percent_within_{mark}_pulls"] = percent(float((attempts <= mark).mean()))
    summary["average_regular_pulls_only"] = round(float(regular_pulls.mean()), 1)
    summary["slowest_regular_pulls_only"] = int(regular_pulls.max())

    distribution = []
    counts = numpy.bincount(attempts)
    running_total = 0
    for pull_number in range(1, len(counts)):
        running_total += counts[pull_number]
        if counts[pull_number] == 0:
            continue
        distribution.append(
            {
                "model": model["name"],
                "first_copy_on_pull": pull_number,
                "trials": int(counts[pull_number]),
                "percent_of_trials": round(100 * counts[pull_number] / trial_count, 3),
                "cumulative_percent": round(100 * running_total / trial_count, 2),
            }
        )
    return summary, distribution, attempts, regular_pulls


def budget_table(model, trial_count, base_seed):
    scenarios = [("Equal pulls", budget) for budget in EQUAL_BUDGETS]
    scenarios += list(model["params"]["pull_budget"].items())
    rows = []
    worst_overspend_under_a = 0
    for budget_type, pulls_per_patch in scenarios:
        for accounting in ACCOUNTING_VERSIONS:
            seed_for(base_seed, model["name"], budget_type, pulls_per_patch)
            trials = [run_two_patches(model, pulls_per_patch, accounting) for _ in range(trial_count)]
            for patch_index in range(PATCH_COUNT):
                banners = [trial[patch_index] for trial in trials]
                successes = sum(banner["featured_copies"] > 0 for banner in banners)
                low, high = reference.wilson_interval(successes, trial_count)
                copies = numpy.array([banner["featured_copies"] for banner in banners])
                if accounting == "A":
                    most_attempts = max(banner["attempts"] for banner in banners)
                    worst_overspend_under_a = max(worst_overspend_under_a, most_attempts - pulls_per_patch)
                rows.append(
                    {
                        "model": model["name"],
                        "budget_type": budget_type,
                        "pulls_per_patch": pulls_per_patch,
                        "accounting": accounting,
                        "patch": patch_index + 1,
                        "chance_of_featured_percent": percent(successes / trial_count),
                        "chance_low_95_percent": percent(low),
                        "chance_high_95_percent": percent(high),
                        "average_featured_copies": round(float(copies.mean()), 2),
                        "average_duplicates": round(float(numpy.maximum(copies - 1, 0).mean()), 2),
                        "chance_of_duplicate_percent": percent(float((copies >= 2).mean())),
                        "average_pulls_made": round(numpy.mean([banner["attempts"] for banner in banners]), 1),
                        "average_paid_pulls_left": round(numpy.mean([banner["paid_pulls_left"] for banner in banners]), 1),
                        "average_urgent_pulls": round(numpy.mean([banner["urgent_pulls"] for banner in banners]), 1),
                        "average_tickets_used": round(numpy.mean([banner["tickets_used"] for banner in banners]), 1),
                        "average_tokens": round(numpy.mean([banner["tokens"] for banner in banners]), 3),
                    }
                )
    return rows, worst_overspend_under_a


def check_row(check, model_name, expected, simulated, passed, note=""):
    return {
        "check": check,
        "model": model_name,
        "expected": expected,
        "simulated": simulated,
        "result": "PASS" if passed else "FAIL",
        "note": note,
    }


def geometric_check(trial_count, base_seed):
    geometric_params = {
        **HSR_params,
        "base_rate": GEOMETRIC_RATE,
        "soft_pity_start": None,
        "hard_pity": 10**9,
        "featured_prob": 1.0,
        "bonus_pull": None,
        "guarantee_after_loss": False,
        "first_featured_guarantee": None,
    }
    geometric_model = {"name": "geometric", "params": geometric_params, "featured_in_loss_pool": False}
    seed_for(base_seed, "geometric")
    hits = 0
    for _ in range(trial_count):
        engine = new_engine(geometric_model)
        for _ in range(GEOMETRIC_PULLS):
            engine.pull()
        hits += engine.featured_copy > 0
    expected = 1 - (1 - GEOMETRIC_RATE) ** GEOMETRIC_PULLS
    simulated = hits / trial_count
    tolerance = 4 * math.sqrt(expected * (1 - expected) / trial_count)
    return check_row(
        f"Chance of a drop within {GEOMETRIC_PULLS} pulls at {GEOMETRIC_RATE:.0%} with no pity",
        "no-pity test case",
        round(expected, 4),
        round(simulated, 4),
        abs(simulated - expected) <= tolerance,
        "formula 1 - (1 - p)^n",
    )


def gap_and_share_checks(model, expected_gap, base_seed):
    seed_for(base_seed, model["name"], "gaps")
    engine = new_engine(model)
    gaps = []
    featured_results_without_guarantee = []
    guarantee_active = False
    guarantee_after_loss = model["params"]["guarantee_after_loss"]
    for _ in range(GAP_CHECK_PULLS):
        pity_before = engine.pity
        history_length_before = len(engine.history)
        engine.pull()
        if len(engine.history) > history_length_before:
            gaps.append(pity_before + 1)
            won = engine.history[-1][1]
            if not guarantee_active:
                featured_results_without_guarantee.append(won)
            guarantee_active = guarantee_after_loss and not won
    gaps = numpy.array(gaps)
    gap_tolerance = 4 * gaps.std() / math.sqrt(len(gaps))
    share = float(numpy.mean(featured_results_without_guarantee))
    expected_share = model["featured_share_expected"]
    share_tolerance = 4 * math.sqrt(expected_share * (1 - expected_share) / len(featured_results_without_guarantee))
    hard_pity = model["params"]["hard_pity"]
    return [
        check_row(
            "Average pulls between top-rarity drops",
            model["name"],
            round(expected_gap, 2),
            round(float(gaps.mean()), 2),
            abs(gaps.mean() - expected_gap) <= gap_tolerance,
            "exact value from the rate curve",
        ),
        check_row(
            "Longest gap between top-rarity drops",
            model["name"],
            f"at most {hard_pity}",
            int(gaps.max()),
            gaps.max() <= hard_pity,
            "hard pity",
        ),
        check_row(
            "Featured share of top-rarity drops without a guarantee",
            model["name"],
            expected_share,
            round(share, 4),
            abs(share - expected_share) <= share_tolerance,
            "50/50, or 0.5 + 0.5/8 for the 56.25% hypothesis",
        ),
    ]


def endfield_reward_checks():
    model = next(model for model in MODELS if model["name"] == "Endfield")
    engine = new_engine(model)
    for _ in range(240):
        engine.pull()
    return [
        check_row("Urgent pulls after 240 regular pulls", "Endfield", 10, engine.extra_pull_count, engine.extra_pull_count == 10, "one urgent ten-pull at 30"),
        check_row("Next-banner tickets after 240 regular pulls", "Endfield", 10, engine.next_banner_tickets, engine.next_banner_tickets == 10, "ten tickets at 60"),
        check_row("Tokens after 240 regular pulls", "Endfield", 1, engine.tokens, engine.tokens == 1, "one token every 240"),
    ]


def cross_engine_check(model, engine_attempts, trial_count, base_seed):
    reference_attempts = numpy.array(
        reference.simulate_first_copy_waiting_times(
            model["reference_rules"], trial_count, random.Random(f"{base_seed}|{model['name']}|reference")
        )
    )
    standard_error = math.sqrt(engine_attempts.var() / len(engine_attempts) + reference_attempts.var() / trial_count)
    difference = abs(engine_attempts.mean() - reference_attempts.mean())
    return check_row(
        "Average first-copy pulls: gacha_sim.py vs monte_carlo_simulation.py",
        model["name"],
        round(float(reference_attempts.mean()), 2),
        round(float(engine_attempts.mean()), 2),
        difference <= 4 * standard_error,
        "two separately written engines should agree",
    )


def write_csv(rows, path):
    with open(path, "w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def plot_rate_curves(curve_rows, path):
    figure, (chance_axis, cumulative_axis) = plt.subplots(1, 2, figsize=(12, 4.5))
    for model in MODELS:
        rows = [row for row in curve_rows if row["model"] == model["name"]]
        pulls = [row["pull_since_last_top_rarity"] for row in rows]
        chance_axis.plot(pulls, [row["chance_this_pull_percent"] for row in rows], label=model["name"])
        cumulative_axis.plot(pulls, [row["chance_by_this_pull_percent"] for row in rows], label=model["name"])
    chance_axis.set(title="Top-rarity chance on each pull", xlabel="Pulls since last top-rarity drop", ylabel="Chance (%)")
    cumulative_axis.set(title="Chance of a top-rarity drop by this pull", xlabel="Pulls since last top-rarity drop", ylabel="Cumulative chance (%)")
    for axis in (chance_axis, cumulative_axis):
        axis.grid(alpha=0.3)
        axis.legend()
    figure.tight_layout()
    figure.savefig(path, dpi=150)
    plt.close(figure)


def plot_first_copy(attempts_by_model, path):
    figure, (histogram_axis, cumulative_axis) = plt.subplots(1, 2, figsize=(12, 4.5))
    for model_name, attempts in attempts_by_model.items():
        largest = int(attempts.max())
        histogram_axis.hist(attempts, bins=range(1, largest + 2), histtype="step", label=model_name)
        sorted_attempts = numpy.sort(attempts)
        cumulative_axis.step(sorted_attempts, 100 * numpy.arange(1, len(sorted_attempts) + 1) / len(sorted_attempts), where="post", label=model_name)
    for level in (50, 90):
        cumulative_axis.axhline(level, color="grey", linestyle=":", linewidth=1)
    histogram_axis.set(title="Pulls needed for the first featured copy", xlabel="Pulls", ylabel="Number of trials")
    cumulative_axis.set(title="Share of players with the featured character", xlabel="Pulls", ylabel="Players with a copy (%)")
    for axis in (histogram_axis, cumulative_axis):
        axis.grid(alpha=0.3)
        axis.legend()
    figure.tight_layout()
    figure.savefig(path, dpi=150)
    plt.close(figure)


def plot_budget_success(budget_rows, path):
    figure, axes = plt.subplots(1, PATCH_COUNT, figsize=(12, 4.5), sharey=True)
    colors = plt.rcParams["axes.prop_cycle"].by_key()["color"]
    for patch_index, axis in enumerate(axes):
        for color, model in zip(colors, MODELS):
            for accounting, line_style in (("A", "-"), ("B", "--")):
                rows = [
                    row
                    for row in budget_rows
                    if row["model"] == model["name"]
                    and row["accounting"] == accounting
                    and row["patch"] == patch_index + 1
                    and row["budget_type"] == "Equal pulls"
                ]
                axis.plot(
                    [row["pulls_per_patch"] for row in rows],
                    [row["chance_of_featured_percent"] for row in rows],
                    line_style,
                    color=color,
                    marker="o",
                    markersize=3,
                    label=f"{model['name']} ({accounting})",
                )
        axis.set(title=f"Patch {patch_index + 1}", xlabel="Paid pulls per patch", ylabel="Chance of the featured character (%)")
        axis.grid(alpha=0.3)
    axes[-1].legend(fontsize=7)
    figure.suptitle("Solid = accounting A (budget caps every pull), dashed = accounting B (free pulls on top)")
    figure.tight_layout()
    figure.savefig(path, dpi=150)
    plt.close(figure)


def find_row(rows, model_name, pulls_per_patch, accounting, patch, budget_type="Equal pulls"):
    return next(
        row
        for row in rows
        if row["model"] == model_name
        and row["pulls_per_patch"] == pulls_per_patch
        and row["accounting"] == accounting
        and row["patch"] == patch
        and row["budget_type"] == budget_type
    )


def headline_text(trial_count, base_seed, first_copy_summaries, expected_gaps, budget_rows, validation_rows):
    lines = [
        "TASK 2 HEADLINE NUMBERS",
        f"Trials per configuration: {trial_count}. Seed: {base_seed}.",
        "Pulls count every attempt, including Endfield's 10 urgent pulls.",
        "",
        "VALIDATION",
    ]
    failures = [row for row in validation_rows if row["result"] == "FAIL"]
    lines.append(f"{len(validation_rows) - len(failures)} of {len(validation_rows)} checks passed (see 05_validation_checks.csv).")
    for row in failures:
        lines.append(f"  FAILED: {row['check']} [{row['model']}] expected {row['expected']}, got {row['simulated']}")
    lines += ["", "PULLS BETWEEN TOP-RARITY DROPS (exact, from the rate curve)"]
    for model_name, expected_gap in expected_gaps.items():
        lines.append(f"  {model_name}: {expected_gap:.1f} pulls on average")
    lines += ["", "FIRST FEATURED COPY, NO BUDGET LIMIT"]
    for summary in first_copy_summaries:
        lines.append(
            f"  {summary['model']}: average {summary['average_pulls']}, median {summary['median_pulls']:.0f}, "
            f"90% of players by {summary['ninety_percent_by']:.0f}, slowest {summary['slowest']}"
        )
    lines += ["", "CHANCE OF THE FEATURED CHARACTER IN PATCH 1 (accounting A / accounting B)"]
    for model in MODELS:
        parts = []
        for budget in (80, 120, 160):
            a_row = find_row(budget_rows, model["name"], budget, "A", 1)
            b_row = find_row(budget_rows, model["name"], budget, "B", 1)
            parts.append(f"{budget} pulls {a_row['chance_of_featured_percent']}% / {b_row['chance_of_featured_percent']}%")
        lines.append(f"  {model['name']}: " + ", ".join(parts))
    lines += ["", "PLACEHOLDER INCOME TIERS, ACCOUNTING B (patch 1 -> patch 2, savings carried)"]
    for model in MODELS:
        for budget_type, pulls_per_patch in model["params"]["pull_budget"].items():
            first = find_row(budget_rows, model["name"], pulls_per_patch, "B", 1, budget_type)
            second = find_row(budget_rows, model["name"], pulls_per_patch, "B", 2, budget_type)
            lines.append(
                f"  {model['name']}, {budget_type} ({pulls_per_patch}/patch): "
                f"{first['chance_of_featured_percent']}% -> {second['chance_of_featured_percent']}%"
            )
    lines += [
        "",
        "FILES",
        "  01_rate_curve.csv / .png        chance of a top-rarity drop on each pull",
        "  02_first_copy_summary.csv        averages, percentiles, percent within N pulls",
        "  03_first_copy_distribution.csv   how many trials got the first copy on each pull",
        "  02_first_copy.png                histogram and cumulative share",
        "  04_budget_success.csv / .png     chance, copies and duplicates by budget, accounting and patch",
        "  05_validation_checks.csv         every test with expected vs simulated and PASS/FAIL",
    ]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description="Task 2 data: run gacha_sim.GachaSystem through the Monte Carlo experiments")
    parser.add_argument("--trials", type=int, default=gacha_sim.NUM_TRIALS)
    parser.add_argument("--seed", type=int, default=gacha_sim.SEED)
    parser.add_argument("--output", default=str(Path(__file__).resolve().parent / "task2_results"))
    arguments = parser.parse_args()

    output_folder = Path(arguments.output)
    output_folder.mkdir(parents=True, exist_ok=True)
    trial_count = arguments.trials
    base_seed = arguments.seed

    curve_rows = []
    expected_gaps = {}
    for model in MODELS:
        rows, expected_gap = rate_curve(model)
        curve_rows += rows
        expected_gaps[model["name"]] = expected_gap
    write_csv(curve_rows, output_folder / "01_rate_curve.csv")
    plot_rate_curves(curve_rows, output_folder / "01_rate_curve.png")
    print("Rate curves done")

    first_copy_summaries = []
    distribution_rows = []
    attempts_by_model = {}
    regular_pulls_by_model = {}
    for model in MODELS:
        summary, distribution, attempts, regular_pulls = first_copy_tables(model, trial_count, base_seed)
        first_copy_summaries.append(summary)
        distribution_rows += distribution
        attempts_by_model[model["name"]] = attempts
        regular_pulls_by_model[model["name"]] = regular_pulls
        print(f"First copy done: {model['name']}")
    write_csv(first_copy_summaries, output_folder / "02_first_copy_summary.csv")
    write_csv(distribution_rows, output_folder / "03_first_copy_distribution.csv")
    plot_first_copy(attempts_by_model, output_folder / "02_first_copy.png")

    budget_rows = []
    worst_overspend_under_a = 0
    for model in MODELS:
        rows, overspend = budget_table(model, trial_count, base_seed)
        budget_rows += rows
        worst_overspend_under_a = max(worst_overspend_under_a, overspend)
        print(f"Budgets done: {model['name']}")
    write_csv(budget_rows, output_folder / "04_budget_success.csv")
    plot_budget_success(budget_rows, output_folder / "04_budget_success.png")

    validation_rows = [geometric_check(trial_count, base_seed)]
    for model in MODELS:
        validation_rows += gap_and_share_checks(model, expected_gaps[model["name"]], base_seed)
        cap = model["first_copy_cap"]
        slowest = int(regular_pulls_by_model[model["name"]].max())
        validation_rows.append(
            check_row("Slowest first copy in regular pulls", model["name"], f"at most {cap}", slowest, slowest <= cap, "guarantee cap")
        )
        validation_rows.append(cross_engine_check(model, attempts_by_model[model["name"]], trial_count, base_seed))
    validation_rows += endfield_reward_checks()
    validation_rows.append(
        check_row(
            "Pulls over budget under accounting A",
            "all",
            0,
            worst_overspend_under_a,
            worst_overspend_under_a == 0,
            "A caps every pull, free or paid",
        )
    )
    write_csv(validation_rows, output_folder / "05_validation_checks.csv")
    print("Validation done")

    headline = headline_text(trial_count, base_seed, first_copy_summaries, expected_gaps, budget_rows, validation_rows)
    (output_folder / "00_headline_numbers.txt").write_text(headline, encoding="utf-8")
    print()
    print(headline)


if __name__ == "__main__":
    main()

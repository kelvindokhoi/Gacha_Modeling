import hashlib
import math
import random
from collections import Counter

import numpy

DEFAULT_Z_SCORE = 1.96
DEFAULT_PERCENTILES = (50, 75, 90, 95)


def seed_from_labels(base_seed, *labels):
    text = "|".join(str(part) for part in (base_seed, *labels))
    return int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:16], 16)


def run_trials(trial_function, trial_count, seed):
    random.seed(seed)
    return [trial_function() for _ in range(trial_count)]


def mean_with_confidence(values, z_score=DEFAULT_Z_SCORE):
    values = numpy.asarray(values, dtype=float)
    count = len(values)
    mean = float(values.mean())
    standard_error = float(values.std(ddof=1) / math.sqrt(count)) if count > 1 else math.nan
    return {
        "mean": mean,
        "standard_error": standard_error,
        "low": mean - z_score * standard_error,
        "high": mean + z_score * standard_error,
    }


def proportion_with_confidence(successes, trial_count, z_score=DEFAULT_Z_SCORE):
    if trial_count == 0:
        return {"proportion": math.nan, "low": math.nan, "high": math.nan}
    proportion = successes / trial_count
    z_squared = z_score**2
    denominator = 1 + z_squared / trial_count
    center = (proportion + z_squared / (2 * trial_count)) / denominator
    spread = proportion * (1 - proportion) / trial_count + z_squared / (4 * trial_count**2)
    margin = z_score * math.sqrt(spread) / denominator
    return {"proportion": proportion, "low": max(center - margin, 0.0), "high": min(center + margin, 1.0)}


def percentiles(values, levels=DEFAULT_PERCENTILES):
    values = numpy.asarray(values, dtype=float)
    return {level: float(numpy.percentile(values, level)) for level in levels}


def summarize(values, levels=DEFAULT_PERCENTILES, z_score=DEFAULT_Z_SCORE):
    values = numpy.asarray(values, dtype=float)
    mean_summary = mean_with_confidence(values, z_score)
    summary = {
        "count": len(values),
        "mean": mean_summary["mean"],
        "standard_error": mean_summary["standard_error"],
        "mean_low": mean_summary["low"],
        "mean_high": mean_summary["high"],
        "standard_deviation": float(values.std(ddof=1)) if len(values) > 1 else math.nan,
        "minimum": float(values.min()),
        "maximum": float(values.max()),
    }
    for level, value in percentiles(values, levels).items():
        summary[f"percentile_{level}"] = value
    return summary


def histogram(values):
    return dict(sorted(Counter(values).items()))


def probability_distribution(counts_by_value):
    total = sum(counts_by_value.values())
    return {value: count / total for value, count in sorted(counts_by_value.items())}


def cumulative_distribution(counts_by_value):
    total = sum(counts_by_value.values())
    running_count = 0
    cumulative = {}
    for value, count in sorted(counts_by_value.items()):
        running_count += count
        cumulative[value] = running_count / total
    return cumulative


def chance_at_most(values, threshold):
    values = numpy.asarray(values, dtype=float)
    return float((values <= threshold).mean())


def running_mean(values):
    values = numpy.asarray(values, dtype=float)
    return numpy.cumsum(values) / numpy.arange(1, len(values) + 1)


def cumulative_on_shared_support(first_counts, second_counts):
    support = sorted(set(first_counts) | set(second_counts))
    first_cumulative = cumulative_distribution(first_counts)
    second_cumulative = cumulative_distribution(second_counts)
    first_values = []
    second_values = []
    first_running = 0.0
    second_running = 0.0
    for value in support:
        first_running = first_cumulative.get(value, first_running)
        second_running = second_cumulative.get(value, second_running)
        first_values.append(first_running)
        second_values.append(second_running)
    return support, numpy.array(first_values), numpy.array(second_values)


def kolmogorov_smirnov_distance(first_counts, second_counts):
    _, first_cumulative, second_cumulative = cumulative_on_shared_support(first_counts, second_counts)
    return float(numpy.abs(first_cumulative - second_cumulative).max())


def wasserstein_distance(first_counts, second_counts):
    support, first_cumulative, second_cumulative = cumulative_on_shared_support(first_counts, second_counts)
    gaps_between_values = numpy.diff(numpy.asarray(support, dtype=float))
    return float((numpy.abs(first_cumulative - second_cumulative)[:-1] * gaps_between_values).sum())


def trials_needed_for_proportion(margin, expected_proportion=0.5, z_score=DEFAULT_Z_SCORE):
    return math.ceil(z_score**2 * expected_proportion * (1 - expected_proportion) / margin**2)


def trials_needed_for_mean(margin, standard_deviation, z_score=DEFAULT_Z_SCORE):
    return math.ceil((z_score * standard_deviation / margin) ** 2)

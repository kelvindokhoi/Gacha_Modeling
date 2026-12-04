import argparse
import json
import random
import shutil
import subprocess
from collections import defaultdict
from pathlib import Path

from gacha_sim import GachaSystem
from simulations import MODELS, chance_on_pull

PROJECT_FOLDER = Path(__file__).resolve().parent
DIAGRAM_FOLDER = PROJECT_FOLDER / "diagrams"
INTENDED_FOLDER = DIAGRAM_FOLDER / "intended"
CHARTED_MODELS = ["HSR", "HSR first boost 74", "Endfield"]
TRACE_BANNERS = 4000
PULLS_PER_TRACED_BANNER = 160
TIMELINE_BANNERS = 3000
TIMELINE_PULLS = 480
TRACE_SEED = 305

UNREACHABLE_PROBABILITY = 1e-6

ZONE_NAMES = {"base": "base rate", "soft": "soft pity", "hard": "hard pity"}
EVENT_ORDER = [
    "no drop",
    "drop, won 50/50",
    "drop, lost 50/50",
    "drop, guaranteed featured",
    "first-copy guarantee pull, featured",
]


def file_name_for(model_name):
    return model_name.replace(" ", "_").replace("%", "pct").replace(".", "_")


def zone_before_pull(model, pity_before):
    params = model["params"]
    if pity_before + 1 >= params["hard_pity"]:
        return "hard"
    probe = GachaSystem(params, model["failsafe"])
    probe.pity = pity_before
    return "soft" if probe.current_rate() > params["base_rate"] else "base"


def state_id(zone, guaranteed):
    return f"{'G' if guaranteed else 'N'}_{zone}"


def describe_drop(engine, guaranteed_before, had_regular_featured_before, guarantee_pull_numbers):
    won = engine.history[-1][1]
    if guaranteed_before:
        return "drop, guaranteed featured"
    if won and not had_regular_featured_before and engine.pull_number in guarantee_pull_numbers:
        return "first-copy guarantee pull, featured"
    return "drop, won 50/50" if won else "drop, lost 50/50"


def find_guarantee_pull_numbers(model, seed):
    random.seed(seed)
    attempts_without_featured = defaultdict(int)
    featured_results = defaultdict(int)
    for _ in range(TIMELINE_BANNERS):
        engine = GachaSystem(model["params"], model["failsafe"])
        while engine.pull_number < TIMELINE_PULLS and not engine.won_featured_on_regular_pull:
            history_length = len(engine.history)
            engine.pull()
            if len(engine.history) > history_length:
                attempts_without_featured[engine.pull_number] += 1
                featured_results[engine.pull_number] += engine.history[-1][1]
    return sorted(
        pull_number
        for pull_number, attempts in attempts_without_featured.items()
        if attempts >= 50 and featured_results[pull_number] == attempts
    )


def trace_pity_states(model, seed):
    guarantee_pull_numbers = find_guarantee_pull_numbers(model, seed)
    random.seed(seed)
    transition_counts = defaultdict(lambda: defaultdict(int))
    pulls_seen_in_state = defaultdict(set)
    engine = GachaSystem(model["params"], model["failsafe"])
    for banner_index in range(TRACE_BANNERS):
        if banner_index > 0:
            engine.new_season()
        for _ in range(PULLS_PER_TRACED_BANNER):
            pity_before = engine.pity
            guaranteed_before = engine.guaranteed
            had_regular_featured_before = engine.won_featured_on_regular_pull
            from_state = state_id(zone_before_pull(model, pity_before), guaranteed_before)
            history_length = len(engine.history)
            engine.pull()
            pulls_seen_in_state[from_state].add(pity_before + 1)
            if len(engine.history) > history_length:
                event = describe_drop(engine, guaranteed_before, had_regular_featured_before, guarantee_pull_numbers)
            else:
                event = "no drop"
            to_state = state_id(zone_before_pull(model, engine.pity), engine.guaranteed)
            transition_counts[(from_state, to_state)][event] += 1
    return transition_counts, pulls_seen_in_state, guarantee_pull_numbers


def state_label(state, pulls_seen):
    guarantee_text = "Guaranteed featured" if state.startswith("G") else "No guarantee"
    zone = state.split("_")[1]
    first_pull, last_pull = min(pulls_seen), max(pulls_seen)
    pull_range = f"pull {first_pull}" if first_pull == last_pull else f"pulls {first_pull}-{last_pull}"
    return f"{guarantee_text}\n{ZONE_NAMES[zone]}\n({pull_range} since last drop)"


def build_implemented_spec(model, transition_counts, pulls_seen_in_state):
    totals_from_state = defaultdict(int)
    for (from_state, _), events in transition_counts.items():
        totals_from_state[from_state] += sum(events.values())
    state_order = [state_id(zone, guaranteed) for guaranteed in (False, True) for zone in ("base", "soft", "hard")]
    states = [state for state in state_order if state in pulls_seen_in_state]
    transitions = []
    for (from_state, to_state), events in sorted(transition_counts.items(), key=lambda item: (states.index(item[0][0]), states.index(item[0][1]))):
        total = totals_from_state[from_state]
        event_parts = [
            f"{event} {100 * events[event] / total:.2f}%"
            for event in EVENT_ORDER
            if event in events
        ]
        transitions.append(
            {
                "from": from_state,
                "to": to_state,
                "label": "; ".join(event_parts),
                "p": sum(events.values()) / total,
            }
        )
    return {
        "title": f"{model['name']}: pity and guarantee state per pull (traced from gacha_sim.py)",
        "states": [{"id": state, "label": state_label(state, pulls_seen_in_state[state])} for state in states],
        "initial": "N_base",
        "transitions": transitions,
    }


def chance_of_reaching_hard_pity(model):
    chance = 1.0
    for pull_number in range(1, model["params"]["hard_pity"]):
        chance *= 1 - chance_on_pull(model, pull_number)
    return chance


def compare_with_intended(model, implemented_spec):
    intended_path = INTENDED_FOLDER / f"{file_name_for(model['name'])}.json"
    if not intended_path.exists():
        return [f"no intended spec at {intended_path.name}"], []
    intended_spec = json.loads(intended_path.read_text(encoding="utf-8"))
    intended_edges = {(edge["from"], edge["to"]) for edge in intended_spec["transitions"]}
    implemented_edges = {(edge["from"], edge["to"]) for edge in implemented_spec["transitions"]}
    hard_pity_chance = chance_of_reaching_hard_pity(model)
    differences = []
    notes = []
    for start, end in sorted(intended_edges - implemented_edges):
        touches_hard_pity = start.endswith("_hard") or end.endswith("_hard")
        if touches_hard_pity and hard_pity_chance < UNREACHABLE_PROBABILITY:
            notes.append(f"not observed: {start} -> {end} (reaching hard pity has probability {hard_pity_chance:.1e})")
        else:
            differences.append(f"missing from engine: {start} -> {end}")
    differences += [f"not in intended spec: {start} -> {end}" for start, end in sorted(implemented_edges - intended_edges)]
    return differences, notes


def quoted(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def pity_chart_dot(spec):
    lines = [
        "digraph pity_states {",
        "  rankdir=LR;",
        f"  label={quoted(spec['title'])}; labelloc=t; fontsize=16; fontname=Helvetica;",
        "  node [shape=box, style=\"rounded,filled\", fontname=Helvetica, fontsize=11];",
        "  edge [fontname=Helvetica, fontsize=9];",
        "  start [shape=point, width=0.15];",
        f"  start -> {spec['initial']};",
    ]
    for state in spec["states"]:
        color = "#fde2c8" if state["id"].startswith("G") else "#d6e6f5"
        lines.append(f"  {state['id']} [label={quoted(state['label'])}, fillcolor=\"{color}\"];")
    for edge in spec["transitions"]:
        label = edge["label"].replace("; ", "\n")
        style = "dashed" if edge["label"].startswith("no drop") and "drop," not in edge["label"] else "solid"
        lines.append(f"  {edge['from']} -> {edge['to']} [label={quoted(label)}, style={style}];")
    lines.append("}")
    return "\n".join(lines) + "\n"


def pity_chart_mermaid(spec):
    lines = ["stateDiagram-v2", f"    [*] --> {spec['initial']}"]
    for state in spec["states"]:
        lines.append(f"    state \"{state['label'].replace(chr(10), '<br/>')}\" as {state['id']}")
    for edge in spec["transitions"]:
        lines.append(f"    {edge['from']} --> {edge['to']} : {edge['label'].replace('; ', '<br/>')}")
    return "\n".join(lines) + "\n"


def trace_banner_timeline(model, seed):
    random.seed(seed)
    event_pulls = defaultdict(set)
    for _ in range(TIMELINE_BANNERS // 10):
        engine = GachaSystem(model["params"], model["failsafe"])
        for _ in range(TIMELINE_PULLS):
            urgent_before = engine.extra_pull_count
            tokens_before = engine.tokens
            engine.pull()
            if engine.extra_pull_count > urgent_before:
                event_pulls[engine.pull_number].add(f"+{engine.extra_pull_count - urgent_before} urgent pulls (base rate, pity unchanged)")
            if engine.tokens > tokens_before:
                event_pulls[engine.pull_number].add(f"+{engine.tokens - tokens_before} potential token")
    for pull_number in find_guarantee_pull_numbers(model, seed):
        event_pulls[pull_number].add("first featured copy certain by this pull")
    return dict(sorted(event_pulls.items()))


def carryover_after_new_season(model):
    engine = GachaSystem(model["params"], model["failsafe"])
    markers = {}
    for name in vars(engine):
        if name in ("params", "failsafe5050", "season"):
            continue
        markers[name] = object()
        setattr(engine, name, markers[name])
    engine.new_season()
    kept = sorted(name for name, marker in markers.items() if getattr(engine, name) is marker)
    reset = sorted(name for name, marker in markers.items() if getattr(engine, name) is not marker)
    return kept, reset


def timeline_dot(model, event_pulls, kept, reset):
    title = f"{model['name']}: one banner, counted in regular pulls (traced from gacha_sim.py)"
    lines = [
        "digraph banner_timeline {",
        "  rankdir=TB;",
        f"  label={quoted(title)}; labelloc=t; fontsize=16; fontname=Helvetica;",
        "  node [shape=box, style=\"rounded,filled\", fillcolor=\"#d6e6f5\", fontname=Helvetica, fontsize=11];",
        "  edge [fontname=Helvetica, fontsize=9];",
        "  banner_start [label=\"Banner starts\\npull_number = 0\", fillcolor=\"#e8e8e8\"];",
    ]
    previous_node = "banner_start"
    previous_pull = 0
    for pull_number, events in event_pulls.items():
        segment_node = f"pulls_{previous_pull + 1}_{pull_number - 1}"
        if pull_number - 1 >= previous_pull + 1:
            lines.append(f"  {segment_node} [label={quoted(f'Pulls {previous_pull + 1}-{pull_number - 1}')}];")
            lines.append(f"  {previous_node} -> {segment_node};")
            previous_node = segment_node
        event_node = f"event_{pull_number}"
        event_text = f"Pull {pull_number}\n" + "\n".join(sorted(events))
        lines.append(f"  {event_node} [label={quoted(event_text)}, fillcolor=\"#fde2c8\"];")
        lines.append(f"  {previous_node} -> {event_node};")
        previous_node = event_node
        previous_pull = pull_number
    lines.append(f"  continue_pulling [label={quoted(f'Pulls {previous_pull + 1}+')}];")
    lines.append(f"  {previous_node} -> continue_pulling;")
    carry_text = "new_season()\nkeeps: " + ", ".join(kept) + "\nresets: " + ", ".join(reset[:4]) + "\n" + ", ".join(reset[4:])
    lines.append(f"  next_banner [label={quoted(carry_text)}, fillcolor=\"#e8e8e8\"];")
    lines.append("  continue_pulling -> next_banner [label=\"banner ends\"];")
    lines.append("  next_banner -> banner_start [style=dashed, constraint=false, label=\"next banner\"];")
    lines.append("}")
    return "\n".join(lines) + "\n"


def pull_flowchart_dot():
    hsr = next(model for model in MODELS if model["name"] == "HSR")["params"]
    endfield = next(model for model in MODELS if model["name"] == "Endfield")["params"]
    rate_text = (
        "chance = base_rate + soft_pity_step x (pity - soft_pity_start), capped at 1\n"
        f"HSR: {hsr['base_rate']:.1%}, soft pity {hsr['soft_pity_start']}\n"
        f"Endfield: {endfield['base_rate']:.1%} + {endfield['soft_pity_step']:.0%} x (pity - {endfield['soft_pity_start']})"
    )
    nodes = {
        "start": ("pull()", "oval", "#e8e8e8"),
        "rate": (rate_text, "box", "#d6e6f5"),
        "count": ("pull_number += 1\npity += 1", "box", "#d6e6f5"),
        "guarantee_due": (f"first_featured_guarantee_due()?\n(Endfield: pull {endfield['first_featured_guarantee']}, no regular featured yet)", "diamond", "#fff4c2"),
        "forced_featured": ("pity = 0\nrecord_win()", "box", "#cdebd3"),
        "drop": (f"pity >= hard_pity ({hsr['hard_pity']} / {endfield['hard_pity']})\nor random < chance?", "diamond", "#fff4c2"),
        "reset_pity": ("pity = 0", "box", "#d6e6f5"),
        "guaranteed": ("guaranteed?", "diamond", "#fff4c2"),
        "fifty_fifty": (f"random < featured_prob ({hsr['featured_prob']:.0%})?", "diamond", "#fff4c2"),
        "failsafe": ("failsafe5050 and\nrandom < 1/(1 + others)?", "diamond", "#fff4c2"),
        "win": ("record_win()\nfeatured_copy += 1", "box", "#cdebd3"),
        "loss": ("guaranteed = guarantee_after_loss\n(HSR True, Endfield False)\nrecord_history(False)", "box", "#f6d0d0"),
        "bonus": ("claim_bonus()\nmilestone at this pull_number?", "diamond", "#fff4c2"),
        "urgent": ("urgent_pulls(): 10 pulls at base rate,\nsame 50/50 check, pity unchanged", "box", "#fde2c8"),
        "token": ("tokens += 1", "box", "#fde2c8"),
        "end": ("return", "oval", "#e8e8e8"),
    }
    edges = [
        ("start", "rate", ""),
        ("rate", "count", ""),
        ("count", "guarantee_due", ""),
        ("guarantee_due", "forced_featured", "yes"),
        ("guarantee_due", "drop", "no"),
        ("drop", "reset_pity", "yes"),
        ("drop", "bonus", "no"),
        ("reset_pity", "guaranteed", ""),
        ("guaranteed", "win", "yes, clear it"),
        ("guaranteed", "fifty_fifty", "no"),
        ("fifty_fifty", "win", "yes"),
        ("fifty_fifty", "failsafe", "no"),
        ("failsafe", "win", "yes"),
        ("failsafe", "loss", "no"),
        ("forced_featured", "bonus", ""),
        ("win", "bonus", ""),
        ("loss", "bonus", ""),
        ("bonus", "urgent", "Endfield 30, 60"),
        ("bonus", "token", "Endfield 240, 480, ..."),
        ("bonus", "end", "none"),
        ("urgent", "end", ""),
        ("token", "end", ""),
    ]
    lines = [
        "digraph pull_flow {",
        "  label=\"GachaSystem.pull() in gacha_sim.py\"; labelloc=t; fontsize=16; fontname=Helvetica;",
        "  node [style=filled, fontname=Helvetica, fontsize=10];",
        "  edge [fontname=Helvetica, fontsize=9];",
    ]
    for node_name, (label, shape, color) in nodes.items():
        lines.append(f"  {node_name} [label={quoted(label)}, shape={shape}, fillcolor=\"{color}\"];")
    for start, end, label in edges:
        lines.append(f"  {start} -> {end} [label={quoted(label)}];")
    lines.append("}")
    return "\n".join(lines) + "\n"


def render(dot_text, output_stem):
    dot_path = output_stem.with_suffix(".dot")
    dot_path.write_text(dot_text, encoding="utf-8")
    dot_program = shutil.which("dot")
    if dot_program is None:
        return f"{dot_path.name} (install Graphviz to get the PNG)"
    subprocess.run([dot_program, "-Tpng", "-Gdpi=150", str(dot_path), "-o", str(output_stem.with_suffix(".png"))], check=True)
    return output_stem.with_suffix(".png").name


def main():
    parser = argparse.ArgumentParser(description="Draw the game engine's states by tracing gacha_sim.GachaSystem")
    parser.add_argument("--seed", type=int, default=TRACE_SEED)
    arguments = parser.parse_args()
    DIAGRAM_FOLDER.mkdir(exist_ok=True)

    all_differences = 0
    for model_name in CHARTED_MODELS:
        model = next(model for model in MODELS if model["name"] == model_name)
        transition_counts, pulls_seen_in_state, guarantee_pull_numbers = trace_pity_states(model, arguments.seed)
        spec = build_implemented_spec(model, transition_counts, pulls_seen_in_state)
        stem = DIAGRAM_FOLDER / f"pity_states_{file_name_for(model_name)}"
        stem.with_suffix(".json").write_text(json.dumps(spec, indent=2), encoding="utf-8")
        stem.with_suffix(".mmd").write_text(pity_chart_mermaid(spec), encoding="utf-8")
        rendered = render(pity_chart_dot(spec), stem)
        differences, notes = compare_with_intended(model, spec)
        all_differences += len(differences)
        print(f"{model_name}: {len(spec['states'])} states, {len(spec['transitions'])} transitions -> {rendered}")
        for difference in differences:
            print(f"  DIFF {difference}")
        for note in notes:
            print(f"  NOTE {note}")
        if not differences:
            print("  matches the intended spec")

    for model_name in ["HSR", "Endfield"]:
        model = next(model for model in MODELS if model["name"] == model_name)
        event_pulls = trace_banner_timeline(model, arguments.seed)
        kept, reset = carryover_after_new_season(model)
        rendered = render(timeline_dot(model, event_pulls, kept, reset), DIAGRAM_FOLDER / f"banner_timeline_{file_name_for(model_name)}")
        print(f"{model_name} banner timeline: events at pulls {list(event_pulls)} -> {rendered}")

    print(f"pull() flowchart -> {render(pull_flowchart_dot(), DIAGRAM_FOLDER / 'pull_flowchart')}")
    if all_differences:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

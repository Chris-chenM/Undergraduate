"""Run independent training seeds and report mean +/- sample SD (not a CI)."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from demo_utils import plot_budget_frontier, write_csv, write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, nargs="+", default=[7, 17, 27])
    parser.add_argument("--device", default="auto")
    parser.add_argument("--outdir", default="outputs/multi_obstacle_seeds")
    parser.add_argument("--evaluate-only", action="store_true")
    args, extra = parser.parse_known_args()
    forbidden = {"--seed", "--outdir", "--device", "--stage"}
    if any(token.split("=", 1)[0] in forbidden for token in extra):
        parser.error("Do not override stage/seed/outdir/device in forwarded arguments.")
    if len(set(args.seeds)) != len(args.seeds):
        parser.error("Training seeds must be distinct.")
    root = Path(args.outdir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    reports = []
    for seed in args.seeds:
        destination = root / f"seed{seed}"
        command = [sys.executable, "-B", str(Path(__file__).with_name("run_demo.py")),
                   "--stage", "evaluate" if args.evaluate_only else "all", "--seed", str(seed), "--device", args.device,
                   "--outdir", str(destination), *extra]
        subprocess.run(command, check=True)
        reports.append(json.loads((destination / "evaluation" / "comparison.json").read_text(encoding="utf-8")))
    rows = []
    for row_index, row in enumerate(reports[0]["rows"]):
        combined = {"method": row["method"], "training_seeds": len(reports)}
        for metric in ["feasible_rate", "task_success_rate", "mean_reward", "mean_clearance",
                       "mean_length_feasible", "length_ratio_feasible", "upper_route_fraction_feasible",
                       "mean_route_entropy_bits_feasible", "within_route_pairwise_rms_distance_feasible"]:
            raw_values = [report["rows"][row_index].get(metric) for report in reports]
            if any(value is None for value in raw_values):
                combined[metric + "_mean"] = None
                combined[metric + "_sd"] = None
                continue
            values = np.array(raw_values, dtype=float)
            combined[metric + "_mean"] = float(values.mean())
            combined[metric + "_sd"] = float(values.std(ddof=1)) if len(values) > 1 else 0.
        rows.append(combined)
    write_csv(root / "multiple_seed_summary.csv", rows)
    write_json(root / "multiple_seed_summary.json", {"seeds": args.seeds, "rows": rows,
               "note": "Mean and sample standard deviation over independently trained models; not confidence intervals."})
    budgets = []
    for index, row in enumerate(reports[0]["budget_frontier"]):
        values = np.array([report["budget_frontier"][index]["task_success_rate"] for report in reports])
        budgets.append({"policy": row["policy"], "sampler": row["sampler"],
                        "candidates_per_output": row["candidates_per_output"],
                        "task_success_rate": float(values.mean()),
                        "task_success_sd": float(values.std(ddof=1)) if len(values) > 1 else 0.})
    write_csv(root / "multiple_seed_budget.csv", budgets)
    plot_budget_frontier(budgets, root / "multiple_seed_budget.png")
    for row in rows:
        print(f"{row['method']:42s} margin={row['task_success_rate_mean']:.1%} "
              f"+/- {row['task_success_rate_sd']:.1%}")


if __name__ == "__main__":
    main()

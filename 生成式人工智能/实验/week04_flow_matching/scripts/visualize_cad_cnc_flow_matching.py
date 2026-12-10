import argparse
import json
from pathlib import Path

import numpy as np

try:
    import matplotlib.pyplot as plt
except Exception:
    plt = None


def sample_noise_params(rng: np.random.Generator) -> dict:
    return {
        "width": float(rng.normal(0.0, 8.0)),
        "height": float(rng.normal(0.0, 6.0)),
        "extrude_depth": float(rng.normal(0.0, 2.0)),
        "feed_rate": float(rng.normal(0.0, 250.0)),
        "cut_depth": float(rng.normal(0.0, 1.0)),
        "spindle_rpm": float(rng.normal(0.0, 4000.0)),
    }


def target_params() -> dict:
    return {
        "width": 28.0,
        "height": 14.0,
        "extrude_depth": 6.0,
        "feed_rate": 750.0,
        "cut_depth": -1.8,
        "spindle_rpm": 14000.0,
    }


def interpolate(noise: dict, target: dict, t: float) -> dict:
    return {key: float((1.0 - t) * noise[key] + t * target[key]) for key in target}


def velocity(noise: dict, target: dict) -> dict:
    return {key: float(target[key] - noise[key]) for key in target}


def validate_target_like(params: dict) -> list[str]:
    issues = []
    if params["width"] <= 0:
        issues.append("width is not positive yet")
    if params["height"] <= 0:
        issues.append("height is not positive yet")
    if params["extrude_depth"] <= 0:
        issues.append("extrude_depth is not positive yet")
    if params["feed_rate"] <= 0:
        issues.append("feed_rate is not positive yet")
    return issues


def plot(records: list[dict], outdir: Path) -> None:
    if plt is None:
        print("matplotlib is not available; skipped cad_cnc_fm_path.png")
        return

    times = np.array([item["t"] for item in records])
    keys = ["width", "height", "extrude_depth", "feed_rate", "cut_depth"]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.1))

    for key in keys:
        values = np.array([item["params"][key] for item in records])
        axes[0].plot(times, values, marker="o", label=key)
    axes[0].set_title("Flow Matching parameter path")
    axes[0].set_xlabel("t")
    axes[0].grid(True, alpha=0.25)
    axes[0].legend(fontsize=8)

    for item in [records[0], records[len(records) // 2], records[-1]]:
        p = item["params"]
        w = max(p["width"], 0.2)
        h = max(p["height"], 0.2)
        axes[1].plot([0, w, w, 0, 0], [0, 0, h, h, 0], marker="o", label=f"t={item['t']:.2f}")
    axes[1].set_title("rectangle sketch along FM path")
    axes[1].set_aspect("equal")
    axes[1].grid(True, alpha=0.25)
    axes[1].legend()

    fig.tight_layout()
    fig.savefig(outdir / "cad_cnc_fm_path.png", dpi=180)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Week 04 CAD/CNC Flow Matching parameter demo")
    parser.add_argument("--steps", type=int, default=8)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--outdir", default="outputs/cad_cnc_fm")
    args = parser.parse_args()

    rng = np.random.default_rng(args.seed)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    noise = sample_noise_params(rng)
    target = target_params()
    vel = velocity(noise, target)
    records = []
    for t in np.linspace(0.0, 1.0, args.steps + 1):
        params = interpolate(noise, target, float(t))
        records.append({
            "t": float(t),
            "params": params,
            "velocity": vel,
            "issues": validate_target_like(params),
        })

    payload = {
        "note": "Flow Matching learns velocity from noisy parameters to target CAD/CNC parameters.",
        "noise_params": noise,
        "target_params": target,
        "target_velocity": vel,
        "records": records,
    }
    (outdir / "cad_cnc_fm_path.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    plot(records, outdir)
    print(f"Saved results to {outdir.resolve()}")


if __name__ == "__main__":
    main()


import csv
import json
from pathlib import Path
import time

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Circle
import numpy as np
import torch

from flow_policy import sample_paths
from trajectory_task import decode_paths, score_latents


def synchronize(device):
    if torch.device(device).type == "cuda":
        torch.cuda.synchronize(device)


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")


def write_csv(path, rows):
    if not rows:
        return
    keys = list(dict.fromkeys(key for row in rows for key in row))
    with Path(path).open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)


def save_checkpoint(path, model, config, args, stage, step, **extra):
    torch.save({"model": model.state_dict(), "hidden": model.hidden,
                "task_config": config.to_dict(), "args": vars(args),
                "stage": stage, "step": step, **extra}, path)


@torch.no_grad()
def evaluate_pool(model, scenes, config, candidates=64, steps=40, sampler="ode",
                  noise_level=0.7, seed=1001, scene_batch=8):
    warmup_generator = torch.Generator(device=scenes.device).manual_seed(seed + 1)
    sample_paths(model, scenes[:2], min(steps, 4), sampler, noise_level, warmup_generator)
    generator = torch.Generator(device=scenes.device).manual_seed(seed)
    all_paths, all_z, all_metrics = [], [], []
    synchronize(scenes.device)
    begin = time.perf_counter()
    for c in scenes.split(scene_batch):
        conditions = c.repeat_interleave(candidates, dim=0)
        z = sample_paths(model, conditions, steps, sampler, noise_level, generator)
        paths, metrics = score_latents(z, conditions, config)
        all_z.append(z.reshape(len(c), candidates, -1).cpu())
        all_paths.append(paths.reshape(len(c), candidates, paths.shape[1], 2).cpu())
        all_metrics.append({k: v.reshape(len(c), candidates).cpu() for k, v in metrics.items()})
    synchronize(scenes.device)
    duration = time.perf_counter() - begin
    return {"z": torch.cat(all_z), "paths": torch.cat(all_paths),
            "metrics": {k: torch.cat([m[k] for m in all_metrics]) for k in all_metrics[0]},
            "seconds": duration}


def best_of_indices(rewards, n):
    if n < 1 or rewards.shape[1] % n:
        raise ValueError("Candidate count must be divisible by best-of-N.")
    grouped = rewards.reshape(len(rewards), -1, n)
    offsets = torch.arange(grouped.shape[1], device=rewards.device) * n
    return grouped.argmax(dim=-1) + offsets[None, :]


def select_metrics(metrics, n):
    indices = best_of_indices(metrics["reward"], n)
    return {k: v.gather(1, indices) for k, v in metrics.items()}, indices


def summarize(metrics, label, candidates_per_output=1, seconds=0., seed=991, paths=None):
    per_scene = metrics["task_success"].float().mean(dim=1).numpy()
    rng = np.random.default_rng(seed)
    resamples = rng.integers(0, len(per_scene), size=(1000, len(per_scene)))
    low, high = np.quantile(per_scene[resamples].mean(axis=1), [0.025, 0.975])
    feasible = metrics["feasible"]
    successful = metrics["task_success"]

    def masked_mean(value, mask):
        return float(value[mask].float().mean()) if mask.any() else None

    upper_fraction = masked_mean(metrics["upper_route"], feasible)
    valid_counts = feasible.sum(1)
    routes = metrics.get("route_id", metrics["upper_route"].long())
    entropy = torch.zeros(len(feasible))
    family_counts = torch.zeros(len(feasible))
    for index, (scene_routes, valid) in enumerate(zip(routes, feasible)):
        if valid.any():
            _, counts = torch.unique(scene_routes[valid], return_counts=True)
            probabilities = counts.float() / counts.sum()
            entropy[index] = -(probabilities * probabilities.log2()).sum()
            family_counts[index] = len(counts)
    result = {
        "method": label, "scenes": len(per_scene),
        "outputs_per_scene": metrics["reward"].shape[1],
        "candidates_per_output": candidates_per_output,
        "feasible_rate": float(feasible.float().mean()),
        "task_success_rate": float(successful.float().mean()),
        "task_success_ci_low": float(low), "task_success_ci_high": float(high),
        "mean_reward": float(metrics["reward"].mean()),
        "mean_clearance": float(metrics["clearance"].mean()),
        "mean_length_feasible": masked_mean(metrics["length"], feasible),
        "length_ratio_feasible": masked_mean(metrics["length_ratio"], feasible),
        "length_ratio_task_success": masked_mean(metrics["length_ratio"], successful),
        "turning_feasible": masked_mean(metrics["turning"], feasible),
        "upper_route_fraction_feasible": upper_fraction,
        "mean_route_entropy_bits_feasible": masked_mean(entropy, valid_counts >= 2),
        "mean_route_families_feasible": masked_mean(family_counts, valid_counts >= 2),
        "seconds_per_output_including_scoring": seconds / metrics["reward"].numel(),
    }
    if paths is not None:
        distances, within_route_distances = [], []
        for scene_paths, valid, scene_routes in zip(paths, feasible, routes):
            selected = scene_paths[valid]
            if len(selected) >= 2:
                rms = torch.pdist(selected.flatten(1)) / selected.shape[1] ** .5
                distances.append(float(rms.mean()))
            for route in torch.unique(scene_routes[valid]):
                selected = scene_paths[valid & (scene_routes == route)]
                if len(selected) >= 2:
                    rms = torch.pdist(selected.flatten(1)) / selected.shape[1] ** .5
                    within_route_distances.append(float(rms.mean()))
        result["within_scene_pairwise_rms_distance_feasible"] = float(np.mean(distances)) if distances else None
        result["within_route_pairwise_rms_distance_feasible"] = (float(np.mean(within_route_distances))
                                                                 if within_route_distances else None)
    return result


def paired_improvement(base_metrics, tuned_metrics, seed=991):
    delta = (tuned_metrics["task_success"].float().mean(1)
             - base_metrics["task_success"].float().mean(1)).numpy()
    rng = np.random.default_rng(seed)
    indices = rng.integers(0, len(delta), size=(1000, len(delta)))
    low, high = np.quantile(delta[indices].mean(1), [0.025, 0.975])
    return {"task_success_delta": float(delta.mean()),
            "paired_scene_bootstrap_95_ci": [float(low), float(high)]}


def draw_scene(ax, scene, config):
    for cx, cy, radius in scene[4:].reshape(-1, 3):
        ax.add_patch(Circle((cx, cy), radius, facecolor="#d6d6d6", edgecolor="#777777", zorder=3))
        ax.add_patch(Circle((cx, cy), radius + config.robot_radius + config.target_clearance,
                            fill=False, edgecolor="#777777", linestyle="--", linewidth=1, zorder=3))
    ax.scatter(*scene[:2], color="#202020", marker="s", s=22, zorder=5)
    ax.scatter(*scene[2:4], color="#202020", marker="*", s=65, zorder=5)
    ax.set(xlim=(0, config.map_width), ylim=(0, config.map_height), aspect="equal")
    ax.set_xticks(np.linspace(0, config.map_width, 5 if config.scene_type == "multi" else 3))
    ax.set_yticks(np.linspace(0, config.map_height, 3))
    ax.tick_params(labelsize=8)
    ax.grid(alpha=.15)


def plot_demonstrations(data, conditions, config, samples_per_scene, outpath):
    scene_count = min(4, len(data) // samples_per_scene)
    fig, axes = plt.subplots(scene_count, 1, figsize=(8, 2.8 * scene_count), squeeze=False)
    for i, ax in enumerate(axes[:, 0]):
        begin = i * samples_per_scene
        z = data[begin:begin + min(24, samples_per_scene)]
        c = conditions[begin:begin + len(z)]
        paths, metrics = score_latents(z, c, config)
        draw_scene(ax, c[0].cpu().numpy(), config)
        for path, success in zip(paths.cpu(), metrics["task_success"].cpu()):
            ax.plot(path[:, 0], path[:, 1], color="#27816c" if success else "#cf8b25", alpha=.5, lw=1)
        ax.set_title(f"Training scene {i}: feasible synthetic demonstrations (not model samples)", fontsize=10)
    fig.tight_layout()
    fig.savefig(outpath, dpi=150)
    plt.close(fig)


def plot_comparison(base, tuned, scenes, config, outpath, planner_paths=None, sampler="ode", best_of=16):
    count = min(4, len(scenes))
    row_height = 2.7 if config.scene_type == "multi" else 3.1
    fig, axes = plt.subplots(count, 3, figsize=(12.5, row_height * count), squeeze=False)
    columns = ["Conditional FM: raw samples", "FM + GRPO: raw samples", f"Best-of-{best_of} / classical planner"]
    for row in range(count):
        for col in range(3):
            ax = axes[row, col]
            draw_scene(ax, scenes[row].numpy(), config)
            if row == 0:
                ax.set_title(columns[col], fontsize=11)
            if col < 2:
                pool = [base, tuned][col]
                for index in range(min(16, pool["paths"].shape[1])):
                    good = pool["metrics"]["task_success"][row, index]
                    feasible = pool["metrics"]["feasible"][row, index]
                    color = "#27816c" if good else ("#cf8b25" if feasible else "#c74045")
                    path = pool["paths"][row, index]
                    ax.plot(path[:, 0], path[:, 1], color=color, alpha=.60, lw=1.0)
                success = pool["metrics"]["task_success"][row].float().mean().item()
                feasible = pool["metrics"]["feasible"][row].float().mean().item()
                ax.set_xlabel(f"scene {row}: feasible {feasible:.0%}, margin {success:.0%}", fontsize=9)
            else:
                for pool, color, style in [(base, "#2876b8", "--"), (tuned, "#27816c", "-")]:
                    index = int(pool["metrics"]["reward"][row, :best_of].argmax())
                    path = pool["paths"][row, index]
                    ax.plot(path[:, 0], path[:, 1], color=color, linestyle=style, lw=2)
                if planner_paths is not None:
                    path = planner_paths[row]
                    ax.plot(path[:, 0], path[:, 1], color="#222222", linestyle=":", lw=1.8)
                ax.set_xlabel("same reward; no safety projection", fontsize=9)
    handles = [Line2D([0], [0], color=c, linestyle=s, label=l) for c, s, l in [
        ("#27816c", "-", "meets margin / GRPO selected"),
        ("#cf8b25", "-", "feasible but too close"), ("#c74045", "-", "collision / out of bounds"),
        ("#2876b8", "--", "FM selected"), ("#222222", ":", "grid A* (margin-aware)"),
    ]]
    fig.suptitle(f"Held-out scenes in fixed order | {sampler.upper()} | up to 16 raw paths shown; rates use all candidates\n"
                 "Dashed circles: required footprint margin", fontsize=11)
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, fontsize=9)
    fig.tight_layout(rect=(0, .065, 1, .965))
    fig.savefig(outpath, dpi=160)
    plt.close(fig)


def plot_distributions(base, tuned, config, outpath):
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.7))
    combined = {key: torch.cat([base["metrics"][key].flatten(), tuned["metrics"][key].flatten()]).numpy()
                for key in ["clearance", "length_ratio", "reward"]}
    limits = {"clearance": (-.1, .23), "length_ratio": (1., 1.7), "reward": (-8., 6.1)}
    bins = {key: np.linspace(min(float(values.min()) - .01, limits[key][0]),
                             max(float(values.max()) + .01, limits[key][1]), 60)
            for key, values in combined.items()}
    for pool, label, color in [(base, "FM", "#2876b8"), (tuned, "FM + GRPO", "#27816c")]:
        metrics = pool["metrics"]
        axes[0].hist(metrics["clearance"].flatten().numpy(), bins=bins["clearance"],
                     density=True, histtype="step", color=color, label=label, linewidth=1.8)
        valid = metrics["feasible"]
        if valid.any():
            axes[1].hist(metrics["length_ratio"][valid].numpy(), bins=bins["length_ratio"],
                         density=True, histtype="step", color=color, label=label, linewidth=1.8)
        axes[2].hist(metrics["reward"].flatten().numpy(), bins=bins["reward"],
                     density=True, histtype="step", color=color, label=label, linewidth=1.8)
    axes[0].axvline(config.target_clearance, color="#555555", linestyle="--", label="required margin")
    for ax, title, xlabel in zip(axes, ["Obstacle clearance", "Feasible paths only", "Task reward"],
                                ["surface gap after footprint inflation", "path length / direct distance", "reward"]):
        ax.set_title(title)
        ax.set_xlabel(xlabel, fontsize=9)
        ax.set_ylabel("density")
        ax.legend(fontsize=9, frameon=False)
    fig.tight_layout()
    fig.savefig(outpath, dpi=160)
    plt.close(fig)


def plot_training(rows, outpath):
    validation = [r for r in rows if "validation_success" in r]
    if not validation:
        return
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.4))
    x = [r["step"] for r in validation]
    axes[0].plot(x, [r["validation_success"] for r in validation], color="#27816c", label="new margin")
    axes[0].plot(x, [r["validation_feasible"] for r in validation], color="#2876b8", label="collision-free")
    axes[0].set(ylim=(0, 1.03), ylabel="rate", title="Validation (not test)")
    axes[0].legend(frameon=False)
    axes[1].plot(x, [r["validation_reward"] for r in validation], color="#27816c")
    axes[1].set(ylabel="mean reward", title="Validation reward")
    train = [r for r in rows if "kl" in r]
    axes[2].plot([r["step"] for r in train], [r["kl"] for r in train], color="#a05c9a")
    axes[2].set(ylabel="joint transition KL", title="Distance from pretrained policy")
    for ax in axes:
        ax.set_xlabel("GRPO iteration")
        ax.grid(alpha=.2)
    fig.tight_layout()
    fig.savefig(outpath, dpi=160)
    plt.close(fig)


def plot_budget_frontier(rows, outpath):
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.7))
    for ax, sampler in zip(axes, ["ode", "sde"]):
        for method, color in [("FM", "#2876b8"), ("FM+GRPO", "#27816c")]:
            values = [r for r in rows if r["policy"] == method and r["sampler"] == sampler]
            budgets = [r["candidates_per_output"] for r in values]
            success = np.array([r["task_success_rate"] for r in values])
            ax.plot(budgets, success, marker="o", color=color, label=method)
            if values and "task_success_sd" in values[0]:
                sd = np.array([r["task_success_sd"] for r in values])
                ax.fill_between(budgets, np.clip(success - sd, 0, 1),
                                np.clip(success + sd, 0, 1), color=color, alpha=.15)
        ax.set(xlabel="candidates per output", ylabel="new-margin success rate",
               title=f"Matched {sampler.upper()} candidate budgets", ylim=(0, 1.03))
        ax.set_xticks(sorted(set(r["candidates_per_output"] for r in rows)))
        ax.legend(frameon=False)
        ax.grid(alpha=.2)
    if rows and "task_success_sd" in rows[0]:
        fig.suptitle("Independent training seeds: mean and one sample standard deviation", fontsize=11)
    fig.tight_layout()
    fig.savefig(outpath, dpi=160)
    plt.close(fig)

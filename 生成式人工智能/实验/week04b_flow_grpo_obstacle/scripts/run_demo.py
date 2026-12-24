"""Run FM -> Flow-GRPO -> matched held-out evaluation. No dataset download."""

import argparse
import copy
from pathlib import Path
import time

import numpy as np
import torch

from demo_utils import (evaluate_pool, paired_improvement, plot_comparison,
                        plot_budget_frontier, plot_demonstrations, plot_distributions, plot_training, save_checkpoint,
                        select_metrics, summarize, synchronize, write_csv, write_json)
from flow_policy import (TrajectoryFlow, clipped_grpo_loss, collect_rollout, fm_loss,
                         gaussian_kl, gaussian_log_prob, group_advantages, sde_transition)
from planner import evaluate_planner
from trajectory_task import TaskConfig, make_demonstrations, make_scenes, score_latents


def pick_device(name):
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu") if name == "auto" else torch.device(name)
    if device.type == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA was requested but is not available. Use --device cpu.")
    return device


def load_model(path, device):
    checkpoint = torch.load(path, map_location=device, weights_only=True)
    config = TaskConfig(**checkpoint["task_config"])
    model = TrajectoryFlow(checkpoint["hidden"], config.latent_dim, config.condition_dim,
                           config.map_width, config.map_height).to(device)
    model.load_state_dict(checkpoint["model"])
    model.eval()
    return model, config, checkpoint


def validate(model, scenes, config, args):
    pool = evaluate_pool(model, scenes, config, candidates=args.validation_candidates,
                         steps=args.eval_steps, sampler="sde", noise_level=args.noise_level,
                         seed=args.seed + 50000)
    metrics = pool["metrics"]
    return {"validation_success": float(metrics["task_success"].float().mean()),
            "validation_feasible": float(metrics["feasible"].float().mean()),
            "validation_reward": float(metrics["reward"].mean())}


def validation_score(result):
    return (result["validation_success"] + 0.1 * result["validation_feasible"]
            + 0.02 * result["validation_reward"])


def train_fm(args, device, outdir):
    config = (TaskConfig.multi_obstacle(args.target_clearance) if args.task == "multi"
              else TaskConfig(target_clearance=args.target_clearance))
    scenes = make_scenes(args.train_scenes, args.seed + 100, device, config)#[B,16] B=256 default
    data, conditions = make_demonstrations(scenes, args.demos_per_scene, config, args.seed + 200)#[256*48=12288,16] [256*48,16]
    torch.save({"coefficients": data.cpu(), "conditions": conditions.cpu(),
                "task_config": config.to_dict()}, outdir / "demonstrations.pt")
    plot_demonstrations(data, conditions, config, args.demos_per_scene, outdir / "demonstrations.png")
    _, demonstration_metrics = score_latents(data, conditions, config)
    model = TrajectoryFlow(args.hidden, config.latent_dim, config.condition_dim,
                           config.map_width, config.map_height).to(device)
    ema = copy.deepcopy(model).eval().requires_grad_(False)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.fm_lr, weight_decay=1e-5)
    rows = []
    synchronize(device)
    begin = time.perf_counter()
    for step in range(1, args.fm_steps + 1):
        indices = torch.randint(len(data), (args.fm_batch,), device=device)
        loss = fm_loss(model, data[indices], conditions[indices])
        if not torch.isfinite(loss):
            raise FloatingPointError("Non-finite FM loss.")
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1., error_if_nonfinite=True)
        optimizer.step()
        with torch.no_grad():
            for target, source in zip(ema.parameters(), model.parameters()):
                target.lerp_(source, 1 - args.ema)
        if step == 1 or step % args.log_every == 0 or step == args.fm_steps:
            synchronize(device)
            row = {"step": step, "loss": float(loss.detach()), "seconds": time.perf_counter() - begin}
            rows.append(row)
            print(f"FM {step:5d}/{args.fm_steps}: loss={row['loss']:.4f}, elapsed={row['seconds']:.1f}s", flush=True)
    synchronize(device)
    seconds = time.perf_counter() - begin
    validation_scenes = make_scenes(args.validation_scenes, args.seed + 10100, device, config)
    result = validate(ema, validation_scenes, config, args)
    save_checkpoint(outdir / "fm.pt", ema, config, args, "fm", args.fm_steps,
                    training_seconds=seconds, validation=result)
    write_csv(outdir / "fm_training.csv", rows)
    metadata = {"parameter_count": sum(p.numel() for p in model.parameters()),
                "training_seconds": seconds, "demonstrations": len(data),
                "demonstration_feasible_rate": float(demonstration_metrics["feasible"].float().mean()),
                "demonstration_new_margin_success": float(demonstration_metrics["task_success"].float().mean()),
                "demonstration_mean_length": float(demonstration_metrics["length"].mean()),
                "task_config": config.to_dict(),
                **result}
    write_json(outdir / "fm_summary.json", metadata)
    print(f"FM validation: feasible={result['validation_feasible']:.1%}, "
          f"new margin={result['validation_success']:.1%}", flush=True)
    return ema, config


def train_grpo(args, device, outdir):
    model, config, fm_checkpoint = load_model(outdir / "fm.pt", device)
    if fm_checkpoint["args"]["seed"] != args.seed:
        raise ValueError("Use the FM checkpoint's --seed so the data splits stay consistent.")
    reference = copy.deepcopy(model).eval().requires_grad_(False)
    # No dropout/batch-dependent layers: rollout and recomputed densities agree.
    model.train()
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.grpo_lr, weight_decay=0)
    train_scenes = make_scenes(args.train_scenes, args.seed + 100, device, config)
    validation_scenes = make_scenes(args.validation_scenes, args.seed + 10100, device, config)
    initial_validation = validate(model, validation_scenes, config, args)
    best_score = validation_score(initial_validation)
    rows = [{"step": 0, **initial_validation}]
    save_checkpoint(outdir / "grpo_best.pt", model, config, args, "grpo", 0,
                    validation=initial_validation, selection_score=best_score)
    synchronize(device)
    begin = time.perf_counter()
    for iteration in range(1, args.grpo_steps + 1):
        scene_indices = torch.randint(len(train_scenes), (args.contexts_per_batch,), device=device)#[16]
        scenes = train_scenes[scene_indices].repeat_interleave(args.group_size, dim=0)#[16*16=256,16]
        rollout = collect_rollout(model, scenes, args.rollout_steps, args.noise_level)#rollout["states"] [256,12,16] ["actions"] [256, 12, 16] ["old_log_probs"] [256, 12] ["final"][256, 16]
        _, metrics = score_latents(rollout["final"], scenes, config)
        rewards = metrics["reward"].reshape(args.contexts_per_batch, args.group_size)#[16,16]
        advantages = group_advantages(rewards).reshape(-1)#[16,16]--> [256]

        # Every transition receives the final path's advantage. All old actions,
        # old densities and rewards are detached: this is a policy gradient.
        states = rollout["states"].reshape(-1, config.latent_dim)#[256,12,16]-->[3072,16]
        actions = rollout["actions"].reshape(-1, config.latent_dim)#[256,12,16]-->[3072,16]
        old_log_probs = rollout["old_log_probs"].reshape(-1)#[256,12]-->[3072]
        times = (torch.arange(args.rollout_steps, device=device) / args.rollout_steps)#[12]
        times = times[None, :].expand(len(scenes), -1).reshape(-1)#[3072]
        transition_scenes = scenes[:, None, :].expand(-1, args.rollout_steps, -1).reshape(-1, config.condition_dim)#[3072,16]
        transition_advantages = advantages[:, None].expand(-1, args.rollout_steps).reshape(-1)#[3072]
        with torch.no_grad():
            reference_mean, _ = sde_transition(reference, states, times, transition_scenes,
                                                1 / args.rollout_steps, args.noise_level)
        loss_total, kl_total, clipped_total, updates = 0., 0., 0., 0
        for _ in range(args.update_epochs):
            order = torch.randperm(len(states), device=device)
            for index in order.split(args.minibatch):
                mean, variance = sde_transition(model, states[index], times[index],
                                                transition_scenes[index], 1 / args.rollout_steps,
                                                args.noise_level)
                log_prob = gaussian_log_prob(actions[index], mean, variance)
                kl = gaussian_kl(mean, reference_mean[index], variance)
                loss, ratio = clipped_grpo_loss(log_prob, old_log_probs[index],
                                                transition_advantages[index], kl,
                                                args.clip, args.beta)
                if not torch.isfinite(loss):
                    raise FloatingPointError("Non-finite GRPO loss; lower --grpo-lr.")
                optimizer.zero_grad(set_to_none=True)
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1., error_if_nonfinite=True)
                optimizer.step()
                loss_total += float(loss.detach())
                kl_total += float(kl.detach().mean())
                clipped_total += float(((ratio.detach() - 1).abs() > args.clip).float().mean())
                updates += 1
        row = {"step": iteration, "loss": loss_total / updates,
               "kl": kl_total / updates, "clip_fraction": clipped_total / updates,
               "rollout_reward": float(rewards.mean()),
               "rollout_feasible": float(metrics["feasible"].float().mean()),
               "rollout_success": float(metrics["task_success"].float().mean())}
        if iteration % args.validate_every == 0 or iteration == args.grpo_steps:
            result = validate(model, validation_scenes, config, args)
            row.update(result)
            score = validation_score(result)
            if score > best_score:
                best_score = score
                save_checkpoint(outdir / "grpo_best.pt", model, config, args, "grpo", iteration,
                                validation=result, selection_score=score)
        rows.append(row)
        if iteration == 1 or iteration % args.log_every == 0 or iteration == args.grpo_steps:
            print(f"GRPO {iteration:4d}/{args.grpo_steps}: rollout reward={row['rollout_reward']:.3f}, "
                  f"margin={row['rollout_success']:.1%}, KL={row['kl']:.4f}", flush=True)
        if iteration % args.validate_every == 0 or iteration == args.grpo_steps:
            write_csv(outdir / "grpo_training.csv", rows)
    synchronize(device)
    seconds = time.perf_counter() - begin
    save_checkpoint(outdir / "grpo_last.pt", model, config, args, "grpo", args.grpo_steps,
                    training_seconds=seconds)
    write_csv(outdir / "grpo_training.csv", rows)
    plot_training(rows, outdir / "grpo_training.png")
    write_json(outdir / "grpo_summary.json", {
        "training_seconds_including_validation": seconds,
        "rollout_generated_paths": args.grpo_steps * args.contexts_per_batch * args.group_size,
        "rollout_nfe_per_path": args.rollout_steps,
        "reference_parameter_count": sum(p.numel() for p in reference.parameters()),
        "selection_rule": "validation_success + 0.1*validation_feasible + 0.02*validation_reward",
        "best_selection_score": best_score,
    })
    return load_model(outdir / "grpo_best.pt", device)[:2]


def evaluate(args, device, outdir):
    base, config, fm_checkpoint = load_model(outdir / "fm.pt", device)
    tuned, tuned_config, tuned_checkpoint = load_model(outdir / "grpo_best.pt", device)
    if config != tuned_config:
        raise ValueError("The two checkpoints have different trajectory tasks.")
    if fm_checkpoint["args"]["seed"] != args.seed:
        raise ValueError("Use the FM checkpoint's --seed so the test split stays independent.")
    scenes = make_scenes(args.test_scenes, args.seed + 20100, device, config)
    destination = outdir / "evaluation"
    destination.mkdir(parents=True, exist_ok=True)
    rows, budget_rows, paired_results = [], [], {}
    # Both policies are evaluated with BOTH samplers. SDE fine-tuning need not
    # transfer perfectly to deterministic ODE sampling, so do not hide that gap.
    planner_metrics, planner_paths, planner_seconds = (None, None, 0.)
    if not args.no_planner:
        planner_metrics, planner_paths, planner_seconds = evaluate_planner(scenes, config)
    for sampler in ["ode", "sde"]:
        pools = []
        for label, model in [("FM", base), ("FM+GRPO", tuned)]:
            # Matching initial seeds / stochastic innovations reduce comparison noise.
            pool = evaluate_pool(model, scenes, config, args.eval_candidates, args.eval_steps,
                                 sampler, args.noise_level, seed=args.seed + 30100)
            pools.append(pool)
            budgets = sorted({1, args.best_of} | {n for n in [2, 4, 8, 16, 32]
                                                if n <= args.best_of and args.eval_candidates % n == 0})
            for n in budgets:
                selected, indices = select_metrics(pool["metrics"], n)
                selected_paths = pool["paths"][torch.arange(len(scenes))[:, None], indices]
                row = summarize(selected, f"{label} {sampler} best-of-{n}", n, pool["seconds"],
                                paths=selected_paths)
                row["vector_field_evaluations_per_candidate"] = args.eval_steps * (2 if sampler == "ode" else 1)
                row["vector_field_evaluations_per_output"] = n * row["vector_field_evaluations_per_candidate"]
                if n in {1, args.best_of}:
                    rows.append(row)
                budget_rows.append({**row, "policy": label, "sampler": sampler})
            np.savez_compressed(destination / f"{label.replace('+', '_')}_{sampler}_samples.npz",
                                scenes=scenes.cpu().numpy(), coefficients=pool["z"].numpy(),
                                paths=pool["paths"].numpy(),
                                **{k: v.numpy() for k, v in pool["metrics"].items()})
        paired_results[sampler] = paired_improvement(pools[0]["metrics"], pools[1]["metrics"])
        plot_comparison(*pools, scenes.cpu(), config, destination / f"paths_{sampler}.png",
                        planner_paths, sampler, args.best_of)
        plot_distributions(*pools, config, destination / f"distributions_{sampler}.png")
    if planner_metrics is not None:
        row = summarize(planner_metrics, "Grid A* + safe shortcut (margin-aware)", 1, planner_seconds)
        row["vector_field_evaluations_per_candidate"] = 0
        row["vector_field_evaluations_per_output"] = 0
        rows.append(row)
        write_json(destination / "planner_paths.json", [p.tolist() for p in planner_paths])
    write_csv(destination / "comparison.csv", rows)
    write_csv(destination / "budget_frontier.csv", budget_rows)
    plot_budget_frontier(budget_rows, destination / "budget_frontier.png")
    report = {"seed": args.seed, "device": str(device),
              "parameter_count": sum(p.numel() for p in base.parameters()),
              "task_config": config.to_dict(), "grpo_selected_iteration": tuned_checkpoint["step"],
              "fm_training_steps": fm_checkpoint["step"], "evaluation_arguments": vars(args),
              "test_seed": args.seed + 20100, "paired_raw_sample_improvement": paired_results,
              "rows": rows, "budget_frontier": budget_rows,
              "timing_note": "Wall time includes sampling, scoring and CPU transfers; not a cross-hardware benchmark.",
              "scope": f"{config.obstacle_count} circles, {config.map_width}x{config.map_height} map, "
                       f"{config.modes} sine modes per coordinate; not general CNC planning.",
              "ci_note": "Scene-bootstrap intervals are conditional on this training seed, not across training seeds."}
    write_json(destination / "comparison.json", report)
    lines = ["# Held-Out Comparison", "", f"Parameters: {report['parameter_count']:,}; selected GRPO iteration: {tuned_checkpoint['step']}.",
             "", "| Method | Feasible | New Margin Success | Reward | Candidates/Output |", "|---|---:|---:|---:|---:|"]
    for row in rows:
        lines.append(f"| {row['method']} | {row['feasible_rate']:.2%} | {row['task_success_rate']:.2%} | {row['mean_reward']:.3f} | {row['candidates_per_output']} |")
        print(f"{row['method']:42s} feasible={row['feasible_rate']:.2%}, "
              f"margin={row['task_success_rate']:.2%}, reward={row['mean_reward']:.3f}", flush=True)
    lines.extend(["", "The test set is never used to select checkpoints. Best-of-N consumes N candidates per output.",
                  "A* is a real NetworkX grid search with the requested obstacle inflation, not a learned generator.",
                  "GRPO is not a safety guarantee; inspect feasibility, route balance and timing as well as reward."])
    (destination / "comparison.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=["all", "pretrain", "grpo", "evaluate"], default="all")
    parser.add_argument("--task", choices=["single", "multi"], default="multi")
    parser.add_argument("--outdir")
    parser.add_argument("--device", default="auto")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--hidden", type=int)
    parser.add_argument("--target-clearance", type=float, default=0.070)
    parser.add_argument("--train-scenes", type=int)
    parser.add_argument("--demos-per-scene", type=int, default=48)
    parser.add_argument("--fm-steps", type=int)
    parser.add_argument("--fm-batch", type=int, default=512)
    parser.add_argument("--fm-lr", type=float, default=1e-3)
    parser.add_argument("--ema", type=float, default=0.995)
    parser.add_argument("--grpo-steps", type=int)
    parser.add_argument("--contexts-per-batch", type=int, default=16)
    parser.add_argument("--group-size", type=int, default=16)
    parser.add_argument("--rollout-steps", type=int, default=12)
    parser.add_argument("--noise-level", type=float, default=0.7)
    parser.add_argument("--grpo-lr", type=float, default=1e-4)
    parser.add_argument("--update-epochs", type=int, default=2)
    parser.add_argument("--minibatch", type=int, default=1024)
    parser.add_argument("--clip", type=float, default=0.2)
    parser.add_argument("--beta", type=float, default=0.02)
    parser.add_argument("--validation-scenes", type=int, default=32)
    parser.add_argument("--validation-candidates", type=int, default=16)
    parser.add_argument("--validate-every", type=int, default=50)
    parser.add_argument("--test-scenes", type=int, default=64)
    parser.add_argument("--eval-candidates", type=int, default=64)
    parser.add_argument("--eval-steps", type=int, default=40)
    parser.add_argument("--best-of", type=int, default=16)
    parser.add_argument("--no-planner", action="store_true")
    parser.add_argument("--log-every", type=int, default=50)
    args = parser.parse_args()
    multi = args.task == "multi"
    defaults = {"hidden": 192 if multi else 128, "train_scenes": 256 if multi else 512,
                "fm_steps": 8000 if multi else 4000, "grpo_steps": 800 if multi else 500,
                "outdir": f"outputs/{'multi_obstacle' if multi else 'obstacle_grpo'}_seed{args.seed}"}
    for key, value in defaults.items():
        if getattr(args, key) is None:
            setattr(args, key, value)
    positive = ["threads", "hidden", "train_scenes", "demos_per_scene", "fm_steps", "fm_batch",
                "grpo_steps", "contexts_per_batch", "rollout_steps", "update_epochs", "minibatch",
                "validation_scenes", "validation_candidates", "validate_every", "test_scenes",
                "eval_candidates", "eval_steps", "best_of", "log_every"]
    if any(getattr(args, key) < 1 for key in positive) or args.group_size < 2:
        parser.error("Counts must be positive; group size must be at least two.")
    if args.eval_candidates % args.best_of:
        parser.error("--eval-candidates must be divisible by --best-of.")
    if args.noise_level <= 0 or args.target_clearance <= 0 or args.target_clearance >= .20:
        parser.error("Require noise-level > 0 and 0 < target-clearance < 0.20.")
    if not 0 <= args.ema < 1 or args.beta < 0 or not 0 < args.clip < 1:
        parser.error("Require 0 <= ema < 1, beta >= 0 and 0 < clip < 1.")
    return args


def main():
    args = parse_args()
    torch.set_num_threads(args.threads)
    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    device = pick_device(args.device)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    existing = outdir / "fm.pt"
    if args.stage in ["all", "pretrain"] and existing.exists():
        old = torch.load(existing, map_location="cpu", weights_only=True)
        if old["task_config"].get("scene_type", "single") != args.task:
            raise ValueError("This directory contains another task's checkpoint. Use a new --outdir; old weights are preserved.")
    print(f"Device: {device}; output: {outdir.resolve()}", flush=True)
    if args.stage in ["all", "pretrain"]:
        train_fm(args, device, outdir)
    if args.stage in ["all", "grpo"]:
        train_grpo(args, device, outdir)
    if args.stage in ["all", "evaluate"]:
        evaluate(args, device, outdir)


if __name__ == "__main__":
    main()

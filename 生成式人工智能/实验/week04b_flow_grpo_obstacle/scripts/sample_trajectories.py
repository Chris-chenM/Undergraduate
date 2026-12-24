"""Sample a saved model; optionally animate sample 0 without best-of-N selection."""

import argparse
from pathlib import Path
import time

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
from PIL import Image
import torch

from demo_utils import draw_scene, synchronize, write_json
from flow_policy import sample_paths
from run_demo import load_model, pick_device
from trajectory_task import decode_paths, make_scenes, score_latents


def status_color(feasible, success):
    return "#27816c" if success else ("#cf8b25" if feasible else "#c74045")


def save_animations(history, scene, config, outdir, sampler, frames):
    history = history.cpu()
    scene = scene.cpu()
    decoded = decode_paths(history[:, 0], scene.expand(len(history), -1), config).numpy()
    final = decoded[-1]
    _, metrics = score_latents(history[-1, :1], scene, config)
    feasible = bool(metrics["feasible"][0])
    success = bool(metrics["task_success"][0])
    color = status_color(feasible, success)
    title = f"raw sample 0: feasible={feasible}, margin={success}"

    def capture(ax, fig):
        fig.canvas.draw()
        return Image.fromarray(np.asarray(fig.canvas.buffer_rgba())[:, :, :3].copy())

    figure_size = (7.2, 4.4) if config.scene_type == "multi" else (5.2, 4.8)
    fig, ax = plt.subplots(figsize=figure_size, dpi=100)
    draw_scene(ax, scene[0].numpy(), config)
    ax.set(xlim=(-.15, config.map_width + .15), ylim=(-.15, config.map_height + .15))
    line, = ax.plot([], [], color="#2876b8", marker=".", markersize=2, linewidth=1.5)
    images = []
    for index in np.linspace(0, len(decoded) - 1, frames).astype(int):
        line.set_data(decoded[index, :, 0], decoded[index, :, 1])
        ax.set_title(f"{sampler.upper()} generation s={index / (len(decoded)-1):.2f}\n{title}", fontsize=10)
        images.append(capture(ax, fig))
    images[0].save(outdir / "generation_sample0.gif", save_all=True, append_images=images[1:],
                   duration=120, loop=0)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=figure_size, dpi=100)
    draw_scene(ax, scene[0].numpy(), config)
    ax.plot(final[:, 0], final[:, 1], color=color, linewidth=2)
    dot, = ax.plot([], [], marker="o", color="#222222", markersize=8)
    ax.set_title(f"Geometric playback (not a dynamics simulation)\n{title}", fontsize=10)
    distance = np.concatenate([[0.], np.linalg.norm(np.diff(final, axis=0), axis=-1).cumsum()])
    images = []
    for s in np.linspace(0, distance[-1], frames):
        point = [np.interp(s, distance, final[:, d]) for d in range(2)]
        dot.set_data([point[0]], [point[1]])
        images.append(capture(ax, fig))
    images[0].save(outdir / "playback_sample0.gif", save_all=True, append_images=images[1:],
                   duration=90, loop=0)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--outdir", default="outputs/trajectory_samples")
    parser.add_argument("--device", default="auto")
    parser.add_argument("--sampler", choices=["ode", "sde"], default="ode")
    parser.add_argument("--steps", type=int, default=40)
    parser.add_argument("--count", type=int, default=32)
    parser.add_argument("--scenes", type=int, default=4)
    parser.add_argument("--seed", type=int, default=1234)
    parser.add_argument("--scene-index", type=int, default=0)
    parser.add_argument("--noise-level", type=float)
    parser.add_argument("--animate", action="store_true")
    parser.add_argument("--frames", type=int, default=30)
    parser.add_argument("--threads", type=int, default=2)
    args = parser.parse_args()
    if min(args.steps, args.count, args.scenes, args.threads) < 1 or args.frames < 2 or args.scene_index < 0:
        parser.error("Counts must be positive, frames >= 2 and scene-index >= 0.")
    if args.noise_level is not None and args.noise_level <= 0:
        parser.error("noise-level must be positive")
    torch.set_num_threads(args.threads)
    device = pick_device(args.device)
    model, config, checkpoint = load_model(args.checkpoint, device)
    noise_level = args.noise_level if args.noise_level is not None else checkpoint["args"]["noise_level"]
    scenes = make_scenes(args.scene_index + args.scenes, checkpoint["args"]["seed"] + 20100, device, config)
    scenes = scenes[args.scene_index:]
    repeated = scenes.repeat_interleave(args.count, dim=0)
    generator = torch.Generator(device=device).manual_seed(args.seed)
    synchronize(device)
    begin = time.perf_counter()
    z, history = sample_paths(model, repeated, args.steps, args.sampler, noise_level,
                              generator=generator, keep_history=True)
    synchronize(device)
    seconds = time.perf_counter() - begin
    paths, metrics = score_latents(z, repeated, config)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(outdir / "samples.npz", scenes=repeated.cpu().numpy(),
                        coefficients=z.cpu().numpy(), paths=paths.cpu().numpy(),
                        generation_history=history.cpu().numpy(),
                        **{k: v.cpu().numpy() for k, v in metrics.items()})
    ncols = min(2, args.scenes)
    nrows = (args.scenes + ncols - 1) // ncols
    row_height = 3.6 if config.scene_type == "multi" else 4.6
    fig, axes = plt.subplots(nrows, ncols, figsize=(6 * ncols, row_height * nrows), squeeze=False)
    paths = paths.cpu()
    for scene_index, ax in enumerate(axes.flat):
        if scene_index >= len(scenes):
            ax.axis("off")
            continue
        draw_scene(ax, scenes[scene_index].cpu().numpy(), config)
        for j in range(args.count):
            index = scene_index * args.count + j
            color = status_color(bool(metrics["feasible"][index]), bool(metrics["task_success"][index]))
            ax.plot(paths[index, :, 0], paths[index, :, 1], color=color, alpha=.6, linewidth=1)
        ax.set_title(f"Held-out scene {args.scene_index+scene_index}; {args.count} raw samples")
    handles = [Line2D([0], [0], color=c, label=l) for c, l in [
        ("#27816c", "meets margin"), ("#cf8b25", "feasible, too close"), ("#c74045", "infeasible")]]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False)
    fig.tight_layout(rect=(0, .05, 1, 1))
    fig.savefig(outdir / "samples.png", dpi=160)
    plt.close(fig)
    write_json(outdir / "sampling_stats.json", {
        "checkpoint": str(Path(args.checkpoint).resolve()), "sampler": args.sampler,
        "seed": args.seed, "count": len(z), "sampling_seconds": seconds,
        "seconds_per_path": seconds / len(z),
        "feasible_rate": float(metrics["feasible"].float().mean()),
        "task_success_rate": float(metrics["task_success"].float().mean()),
        "parameter_count": sum(p.numel() for p in model.parameters()),
        "task_config": config.to_dict(),
        "animation_selection": "raw sample 0, no reward-based selection",
    })
    if args.animate:
        save_animations(history[:, :1], scenes[:1], config, outdir, args.sampler, args.frames)
    print(f"Saved {len(z)} raw paths to {outdir.resolve()}; sampling={seconds:.3f}s")


if __name__ == "__main__":
    main()

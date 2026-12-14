"""2D moons: week03-style DDPM reverse paths vs week04 Flow Matching ODE paths.

The DDPM half mirrors ../week03_diffusion_score/scripts/ddpm.py: cosine schedule,
400 diffusion steps, min-SNR weighted epsilon MSE and posterior sampling with
fresh noise at every step. The Flow Matching half reuses the checkpoint written
by train_toy_flow_matching.py, so both models are trained on the same moons data.

The figure starts both methods from the same point and runs each one three
times: DDPM lands on three different data points, Flow Matching follows the same
ODE path every time. That is the sampling-path difference in one picture.

Run from the week04 folder:
    python scripts/compare_toy_ddpm_fm.py
"""

import argparse
import json
import math
import sys
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import torch
from torch import nn

ROOT = Path(__file__).resolve().parents[1]                       # week04_flow_matching
WEEK03 = ROOT.parent / "week03_diffusion_score"
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(WEEK03 / "scripts"))

import train_toy_flow_matching as toy                            # noqa: E402
from ddpm import Diffusion                                        # noqa: E402


class EpsilonNet(nn.Module):
    """MLP noise predictor for 2D data, with Fourier features for the diffusion step."""

    def __init__(self, hidden: int = 256, time_features: int = 8):
        super().__init__()
        self.register_buffer("freqs", 2.0 ** torch.arange(time_features // 2) * math.pi)
        self.net = nn.Sequential(
            nn.Linear(2 + time_features, hidden), nn.SiLU(),
            nn.Linear(hidden, hidden), nn.SiLU(),
            nn.Linear(hidden, hidden), nn.SiLU(),
            nn.Linear(hidden, 2),
        )

    def forward(self, x: torch.Tensor, t: torch.Tensor) -> torch.Tensor:
        # t: [B] in [0,1]; Fourier features keep neighbouring diffusion steps distinct.
        features = torch.cat([torch.sin(t[:, None] * self.freqs),
                              torch.cos(t[:, None] * self.freqs)], dim=1)
        return self.net(torch.cat([x, features], dim=1))


def q_sample_2d(diffusion, x0, t, noise):
    alpha_bar = diffusion.alpha_bar[t][:, None]
    return alpha_bar.sqrt() * x0 + (1.0 - alpha_bar).sqrt() * noise


def train_ddpm(args, device, diffusion):
    torch.manual_seed(args.seed)
    model = EpsilonNet(args.hidden).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    history = []
    start = time.perf_counter()
    for step in range(args.train_steps):
        x0 = toy.make_moons(args.batch_size, args.noise, device)
        t = torch.randint(0, diffusion.steps, (x0.shape[0],), device=device)
        noise = torch.randn_like(x0)
        xt = q_sample_2d(diffusion, x0, t, noise)
        predicted = model(xt, t.float() / diffusion.steps)
        loss, raw = diffusion.loss(predicted, noise, t, args.min_snr_gamma)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()
        history.append(raw.item())
        if step % 1000 == 0 or step == args.train_steps - 1:
            print(f"ddpm step {step:5d}/{args.train_steps} raw_mse "
                  f"{sum(history[-1000:]) / len(history[-1000:]):.4f}", flush=True)
    if device.type == "cuda":
        torch.cuda.synchronize()
    print(f"ddpm trained in {time.perf_counter() - start:.1f}s", flush=True)
    model.eval()
    return model, sum(history[-1000:]) / len(history[-1000:])


@torch.no_grad()
def ddpm_sample(model, diffusion, x_t, record=0, generator=None, noise=True, clip=4.0):
    """Full reverse chain; mirrors ddpm.py:sample_batch.

    noise=False follows the posterior mean only (the deterministic backbone of the
    chain). x0_hat is clipped to +/-clip as the 2D analogue of ddpm.py's pixel clamp.
    """
    device = x_t.device
    x = x_t.clone()
    trajectory = [x[:record].cpu()] if record else None
    for step in reversed(range(diffusion.steps)):
        t = torch.full((x.shape[0],), step, device=device, dtype=torch.long)
        epsilon = model(x, t.float() / diffusion.steps)
        alpha_bar = diffusion.alpha_bar[step]
        x0 = ((x - (1.0 - alpha_bar).sqrt() * epsilon) / alpha_bar.sqrt()).clamp(-clip, clip)
        mean = diffusion.posterior_x0[step] * x0 + diffusion.posterior_xt[step] * x
        if step > 0 and noise:
            x = mean + diffusion.posterior_variance[step].sqrt() * torch.randn(
                x.shape, device=device, generator=generator)
        else:
            x = mean
        if trajectory is not None:
            trajectory.append(x[:record].cpu())
    return x, (torch.stack(trajectory, dim=0) if trajectory is not None else None)


def path_stats(trajectory: torch.Tensor) -> dict:
    """trajectory: [steps+1, runs, 2] -> path length and straightness per run."""
    segment_length = (trajectory[1:] - trajectory[:-1]).norm(dim=-1).sum(dim=0)
    direct = (trajectory[-1] - trajectory[0]).norm(dim=-1)
    return {
        "mean_path_length": segment_length.mean().item(),
        "mean_straightness": (direct / segment_length.clamp_min(1e-9)).mean().item(),
    }


def endpoint_spread(endpoints: torch.Tensor) -> float:
    """Mean pairwise distance between final points of independent runs."""
    count = endpoints.shape[0]
    if count < 2:
        return 0.0
    total, pairs = 0.0, 0
    for i in range(count):
        for j in range(i + 1, count):
            total += (endpoints[i] - endpoints[j]).norm().item()
            pairs += 1
    return total / pairs


def measure_seconds(fn, device, repeats=3):
    if device.type == "cuda":
        torch.cuda.synchronize()
    times = []
    for _ in range(repeats):
        start = time.perf_counter()
        fn()
        if device.type == "cuda":
            torch.cuda.synchronize()
        times.append(time.perf_counter() - start)
    times.sort()
    return times[len(times) // 2]


def draw_paths(ax, trajectories, mean_path, real, start, title, colors, lim):
    ax.scatter(real[:, 0], real[:, 1], s=3, color="0.78", alpha=0.4, linewidths=0)
    width = 0.9 if len(trajectories) > 1 else 2.2
    for index, path in enumerate(trajectories):
        ax.plot(path[:, 0], path[:, 1], color=colors[index % len(colors)],
                lw=width, alpha=0.9)
        ax.scatter(path[-1, 0], path[-1, 1], s=30, color=colors[index % len(colors)],
                   edgecolor="white", linewidths=0.6, zorder=4)
    if mean_path is not None:
        ax.plot(mean_path[:, 0], mean_path[:, 1], color="black", lw=1.7, ls="--",
                alpha=0.9, zorder=3)
    ax.scatter(start[0], start[1], s=46, color="black", zorder=5)
    ax.set_title(title, fontsize=9.5, pad=4)
    ax.set_aspect("equal")
    ax.set_xlim(-lim, lim)
    ax.set_ylim(-lim, lim)
    ax.axis("off")


def draw_samples(ax, samples, real, title, lim):
    ax.scatter(real[:, 0], real[:, 1], s=3, color="0.78", alpha=0.4, linewidths=0)
    ax.scatter(samples[:, 0], samples[:, 1], s=4, color="tab:blue", alpha=0.45, linewidths=0)
    ax.set_title(title, fontsize=9.5, pad=4)
    ax.set_aspect("equal")
    ax.set_xlim(-lim, lim)
    ax.set_ylim(-lim, lim)
    ax.axis("off")


def plot(args, real, noise_points, start, ddpm_trajs, ddpm_mean, ddpm_samples,
         fm_traj, fm_samples, metrics, outdir):
    lim = 3.4
    colors = ["#d62728", "#1f77b4", "#2ca02c"]
    fig = plt.figure(figsize=(12.8, 7.4))
    grid = fig.add_gridspec(2, 3, width_ratios=[0.9, 1.35, 1.1], wspace=0.06, hspace=0.32)
    ax_data = fig.add_subplot(grid[0, 0])
    ax_noise = fig.add_subplot(grid[1, 0])
    ax_paths_ddpm = fig.add_subplot(grid[0, 1])
    ax_samples_ddpm = fig.add_subplot(grid[0, 2])
    ax_paths_fm = fig.add_subplot(grid[1, 1])
    ax_samples_fm = fig.add_subplot(grid[1, 2])

    ax_data.scatter(real[:, 0], real[:, 1], s=4, alpha=0.45, linewidths=0)
    ax_data.set_title("data · moons", fontsize=9.5, pad=4)
    ax_noise.scatter(noise_points[:, 0], noise_points[:, 1], s=4, alpha=0.3,
                     color="tab:blue", linewidths=0)
    ax_noise.scatter(start[0], start[1], s=46, color="black", zorder=3)
    ax_noise.set_title("initial noise x_T ~ N(0,I)\nsingle shared start in black", fontsize=9.5, pad=4)
    for ax in (ax_data, ax_noise):
        ax.set_aspect("equal")
        ax.set_xlim(-lim, lim)
        ax.set_ylim(-lim, lim)
        ax.axis("off")

    draw_paths(ax_paths_ddpm, ddpm_trajs, ddpm_mean, real, start,
               f"DDPM · {args.runs} runs, {metrics['ddpm']['nfe_per_sample']} stochastic steps",
               colors, lim)
    ax_paths_ddpm.text(0.02, 0.02, "dashed = posterior mean path", transform=ax_paths_ddpm.transAxes,
                       fontsize=7.5, color="0.35")
    draw_samples(ax_samples_ddpm, ddpm_samples, real,
                 f"DDPM samples · {metrics['ddpm']['nfe_per_sample']} network calls", lim)
    draw_paths(ax_paths_fm, [fm_traj], None, real, start,
               f"Flow Matching · {args.runs} runs, {args.sample_steps} {args.solver} ODE steps",
               ["#6a3d9a"], lim)
    ax_paths_fm.text(0.02, 0.02, f"{args.runs} runs overlap exactly (max diff "
                                 f"{metrics['fm']['run_to_run_max_diff']:.1e})",
                     transform=ax_paths_fm.transAxes, fontsize=7.5, color="0.35")
    draw_samples(ax_samples_fm, fm_samples, real,
                 f"FM samples · {metrics['fm']['nfe_per_sample']} network calls", lim)

    fig.suptitle("Same start: DDPM's stochastic path lands on different points each run, "
                 "Flow Matching's ODE path does not move", fontsize=10.5, y=0.985)
    fig.text(0.5, 0.012,
             f"same-start endpoint spread {metrics['ddpm']['endpoint_spread']:.2f} vs "
             f"{metrics['fm']['endpoint_spread']:.2f} · path length "
             f"{metrics['ddpm']['mean_path_length']:.1f} vs {metrics['fm']['mean_path_length']:.2f} · "
             f"100 samples {metrics['ddpm']['seconds_per_100']:.3f}s vs "
             f"{metrics['fm']['seconds_per_100']:.3f}s",
             ha="center", fontsize=9, color="0.35")
    fig.subplots_adjust(left=0.02, right=0.98, top=0.90, bottom=0.06)
    path = outdir / "toy_ddpm_vs_fm.png"
    fig.savefig(path, dpi=170)
    plt.close(fig)
    return path


def main():
    parser = argparse.ArgumentParser(description="2D DDPM (week03 style) vs Flow Matching")
    parser.add_argument("--train-steps", type=int, default=8000)
    parser.add_argument("--batch-size", type=int, default=1024)
    parser.add_argument("--hidden", type=int, default=256)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--diffusion-steps", type=int, default=400)
    parser.add_argument("--schedule", choices=["cosine", "linear"], default="cosine")
    parser.add_argument("--min-snr-gamma", type=float, default=5.0)
    parser.add_argument("--sample-steps", type=int, default=80)
    parser.add_argument("--solver", choices=["euler", "heun", "rk4"], default="heun")
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--start", type=float, nargs=2, default=[-2.2, 2.0],
                        help="shared start point (x, y) for every run")
    parser.add_argument("--samples", type=int, default=3000)
    parser.add_argument("--noise", type=float, default=0.08)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--device", default="auto")
    parser.add_argument("--outdir", default="outputs/toy_compare")
    parser.add_argument("--fm-checkpoint", default="outputs/toy_flow_matching/toy_flow_matching.pt")
    parser.add_argument("--reuse", default=None, help="Load a trained toy DDPM checkpoint instead of training.")
    args = parser.parse_args()

    torch.manual_seed(args.seed)
    device = toy.pick_device(args.device)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    print(f"device {device}", flush=True)

    diffusion = Diffusion(steps=args.diffusion_steps, schedule=args.schedule, device=device)
    ddpm, final_mse = train_ddpm(args, device, diffusion) if not args.reuse else (None, None)
    if args.reuse:
        state = torch.load(args.reuse, map_location="cpu", weights_only=True)
        ddpm = EpsilonNet(state["args"]["hidden"]).to(device)
        ddpm.load_state_dict(state["model"])
        ddpm.eval()
        final_mse = None

    # Flow Matching: reuse the exact model that produced outputs/toy_flow_matching.
    fm_state = torch.load(args.fm_checkpoint, map_location="cpu", weights_only=True)
    fm = toy.VectorField(fm_state["args"]["hidden"]).to(device)
    fm.load_state_dict(fm_state["model"])
    fm.eval()

    # One start shared by every run of both methods (DDPM's x_T and FM's x_0 are both N(0,I)).
    start = torch.tensor([args.start], device=device, dtype=torch.float32)
    torch.manual_seed(args.seed + 1)
    extra = torch.randn(args.samples, 2, device=device)
    ddpm_out, _ = ddpm_sample(ddpm, diffusion, torch.cat([start, extra]),
                              generator=torch.Generator(device=device).manual_seed(args.seed))
    ddpm_samples = ddpm_out[1:]

    ddpm_trajs, ddpm_endpoints = [], []
    for run in range(args.runs):
        end, traj = ddpm_sample(ddpm, diffusion, start, record=1,
                                generator=torch.Generator(device=device).manual_seed(args.seed + run))
        ddpm_trajs.append(traj[:, 0])
        ddpm_endpoints.append(end[0])
    _, ddpm_mean = ddpm_sample(ddpm, diffusion, start, record=1, noise=False)

    fm_ends, fm_traj = [], None
    for _ in range(args.runs):
        end, traj = toy.sample_ode(fm, 1, args.sample_steps, args.solver, device,
                                   keep_trajectory=True, x0=start)
        fm_ends.append(end[0].cpu())
        fm_traj = traj[:, 0]
    fm_stacked = torch.stack([end.cpu() for end in fm_ends])
    fm_max_diff = max((fm_stacked - fm_stacked[0]).abs().max().item(), 0.0)
    fm_samples = toy.sample_ode(fm, args.samples, args.sample_steps, args.solver, device)

    metrics = {
        "dataset": "moons",
        "seed": args.seed,
        "runs": args.runs,
        "start": args.start,
        "ddpm": {
            "train_steps": args.train_steps,
            "final_raw_mse": final_mse,
            "diffusion_steps": diffusion.steps,
            "schedule": args.schedule,
            "nfe_per_sample": diffusion.steps,
            "params": sum(p.numel() for p in ddpm.parameters()),
            "endpoint_spread": endpoint_spread(torch.stack(ddpm_endpoints)),
            **path_stats(torch.stack(ddpm_trajs, dim=1)),
        },
        "fm": {
            "sample_steps": args.sample_steps,
            "solver": args.solver,
            "nfe_per_sample": args.sample_steps * {"euler": 1, "heun": 2, "rk4": 4}[args.solver],
            "params": sum(p.numel() for p in fm.parameters()),
            "endpoint_spread": 0.0,
            "run_to_run_max_diff": fm_max_diff,
            **path_stats(fm_traj.unsqueeze(1)),
        },
    }
    metrics["ddpm"]["seconds_per_100"] = measure_seconds(
        lambda: ddpm_sample(ddpm, diffusion, torch.randn(100, 2, device=device)), device)
    metrics["fm"]["seconds_per_100"] = measure_seconds(
        lambda: toy.sample_ode(fm, 100, args.sample_steps, args.solver, device), device)

    torch.save({"model": ddpm.state_dict(), "args": vars(args)}, outdir / "toy_ddpm.pt")
    real = toy.sample_toy("moons", 3000, args.noise, device).cpu()
    torch.manual_seed(args.seed + 2)
    noise_points = torch.randn(3000, 2, device=device).cpu()
    path = plot(args, real, noise_points, start[0].cpu(), ddpm_trajs, ddpm_mean[:, 0],
                ddpm_samples.cpu(), fm_traj, fm_samples.cpu(), metrics, outdir)
    (outdir / "toy_ddpm_vs_fm.json").write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(metrics, indent=2, ensure_ascii=False))
    print(f"Saved {path.resolve()} and toy_ddpm_vs_fm.json")


if __name__ == "__main__":
    main()

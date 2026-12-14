import argparse
import math
from pathlib import Path

import matplotlib.pyplot as plt
import torch
from torch import nn
from tqdm import trange


def pick_device(name: str) -> torch.device:
    if name == "auto":
        return torch.device("cuda" if torch.cuda.is_available() else "cpu")
    return torch.device(name)


def make_moons(batch_size: int, noise: float, device: torch.device) -> torch.Tensor:
    half = batch_size // 2
    theta1 = torch.rand(half, device=device) * math.pi
    theta2 = torch.rand(batch_size - half, device=device) * math.pi
    moon1 = torch.stack([torch.cos(theta1), torch.sin(theta1)], dim=1)
    moon2 = torch.stack([1.0 - torch.cos(theta2), -torch.sin(theta2) - 0.5], dim=1)
    x = torch.cat([moon1, moon2], dim=0)
    x = x + noise * torch.randn_like(x)
    x = x - x.mean(dim=0, keepdim=True)
    x = x / x.std(dim=0, keepdim=True).clamp_min(1e-4)
    return x


def make_rings(batch_size: int, noise: float, device: torch.device) -> torch.Tensor:
    labels = torch.randint(0, 3, (batch_size,), device=device)
    radii = torch.tensor([0.6, 1.2, 1.8], device=device)[labels]
    theta = torch.rand(batch_size, device=device) * 2.0 * math.pi
    x = torch.stack([radii * torch.cos(theta), radii * torch.sin(theta)], dim=1)
    return x + noise * torch.randn_like(x)


def make_checkerboard(batch_size: int, noise: float, device: torch.device) -> torch.Tensor:
    x1 = torch.rand(batch_size, device=device) * 4.0 - 2.0
    x2 = torch.rand(batch_size, device=device) * 4.0 - 2.0
    offset = ((torch.floor(x1) + torch.floor(x2)) % 2.0) * 0.5
    x = torch.stack([x1, x2 + offset], dim=1)
    x = x + noise * torch.randn_like(x)
    return x / 1.5


def sample_toy(kind: str, batch_size: int, noise: float, device: torch.device) -> torch.Tensor:
    if kind == "moons":
        return make_moons(batch_size, noise, device)
    if kind == "rings":
        return make_rings(batch_size, noise, device)
    if kind == "checkerboard":
        return make_checkerboard(batch_size, noise, device)
    raise ValueError(f"Unknown toy dataset: {kind}")


class VectorField(nn.Module):
    def __init__(self, hidden: int):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(3, hidden),
            nn.SiLU(),
            nn.Linear(hidden, hidden),
            nn.SiLU(),
            nn.Linear(hidden, hidden),
            nn.SiLU(),
            nn.Linear(hidden, 2),
        )

    def forward(self, x: torch.Tensor, t: torch.Tensor) -> torch.Tensor:
        if t.ndim == 1:
            t = t[:, None]
        return self.net(torch.cat([x, t], dim=1))


@torch.no_grad()
def predict(model: nn.Module, x: torch.Tensor, t_value: float) -> torch.Tensor:
    t = torch.full((x.shape[0],), t_value, device=x.device, dtype=x.dtype)
    return model(x, t)


@torch.no_grad()
def sample_ode(model: nn.Module, count: int, steps: int, solver: str, device: torch.device,
               keep_trajectory=False, x0: torch.Tensor | None = None):
    # x0 可用于复用同一批起点（例如与 DDPM 的 x_T 对比轨迹）；省略时按 count 抽高斯噪声。
    if x0 is None:
        x = torch.randn(count, 2, device=device)
    else:
        x = x0.to(device=device, dtype=torch.float32).clone()
        count = x.shape[0]
    trajectory = [x.detach().cpu()] if keep_trajectory else None
    dt = 1.0 / steps
    for i in range(steps):
        t = i * dt
        if solver == "euler":
            x = x + dt * predict(model, x, t)
        elif solver == "heun":
            k1 = predict(model, x, t)
            x_e = x + dt * k1
            k2 = predict(model, x_e, min(t + dt, 1.0))
            x = x + 0.5 * dt * (k1 + k2)
        elif solver == "rk4":
            k1 = predict(model, x, t)
            k2 = predict(model, x + 0.5 * dt * k1, min(t + 0.5 * dt, 1.0))
            k3 = predict(model, x + 0.5 * dt * k2, min(t + 0.5 * dt, 1.0))
            k4 = predict(model, x + dt * k3, min(t + dt, 1.0))
            x = x + dt * (k1 + 2.0 * k2 + 2.0 * k3 + k4) / 6.0
        else:
            raise ValueError(f"Unknown solver: {solver}")
        if keep_trajectory:
            trajectory.append(x.detach().cpu())
    if keep_trajectory:
        return x, torch.stack(trajectory, dim=0)
    return x


def save_plot(model: nn.Module, args: argparse.Namespace, device: torch.device, outdir: Path) -> None:
    model.eval()
    real = sample_toy(args.dataset, 3000, args.noise, device).detach().cpu()
    noise = torch.randn(3000, 2, device=device).detach().cpu()
    fake = sample_ode(model, 3000, args.sample_steps, args.solver, device).detach().cpu()
    _end, trajectory = sample_ode(model, 28, args.sample_steps, args.solver, device, keep_trajectory=True)

    fig, axes = plt.subplots(1, 4, figsize=(15, 3.8))
    for ax, title, points in [
        (axes[0], "data", real),
        (axes[1], "initial noise", noise),
        (axes[2], "FM samples", fake),
    ]:
        ax.scatter(points[:, 0], points[:, 1], s=4, alpha=0.45)
        ax.set_title(title)
        ax.set_aspect("equal")
        ax.set_xlim(-3.4, 3.4)
        ax.set_ylim(-3.4, 3.4)
        ax.axis("off")

    axes[3].set_title("ODE trajectories")
    for j in range(trajectory.shape[1]):
        path = trajectory[:, j, :]
        axes[3].plot(path[:, 0], path[:, 1], linewidth=1.0, alpha=0.75)
        axes[3].scatter(path[-1, 0], path[-1, 1], s=9)
    axes[3].set_aspect("equal")
    axes[3].set_xlim(-3.4, 3.4)
    axes[3].set_ylim(-3.4, 3.4)
    axes[3].axis("off")

    fig.tight_layout()
    fig.savefig(outdir / "toy_fm_result.png", dpi=180)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Week 04 2D Flow Matching")
    parser.add_argument("--dataset", choices=["moons", "rings", "checkerboard"], default="moons")
    parser.add_argument("--steps", type=int, default=8000)
    parser.add_argument("--batch-size", type=int, default=1024)
    parser.add_argument("--hidden", type=int, default=256)
    parser.add_argument("--sample-steps", type=int, default=80)
    parser.add_argument("--solver", choices=["euler", "heun", "rk4"], default="heun")
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--noise", type=float, default=0.08)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--device", default="auto")
    parser.add_argument("--outdir", default="outputs/toy_flow_matching")
    args = parser.parse_args()

    torch.manual_seed(args.seed)
    device = pick_device(args.device)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    model = VectorField(args.hidden).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    progress = trange(args.steps, desc="training 2D FM")

    for step in progress:
        x0 = torch.randn(args.batch_size, 2, device=device)
        x1 = sample_toy(args.dataset, args.batch_size, args.noise, device)
        t = torch.rand(args.batch_size, device=device)
        xt = (1.0 - t[:, None]) * x0 + t[:, None] * x1
        target_v = x1 - x0
        pred_v = model(xt, t)
        loss = (pred_v - target_v).pow(2).mean()

        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()

        if step % 100 == 0 or step == args.steps - 1:
            progress.set_postfix(mse=f"{loss.item():.4f}")

    torch.save({"model": model.state_dict(), "args": vars(args)}, outdir / "toy_flow_matching.pt")
    save_plot(model, args, device, outdir)
    print(f"Saved results to {outdir.resolve()}")


if __name__ == "__main__":
    main()


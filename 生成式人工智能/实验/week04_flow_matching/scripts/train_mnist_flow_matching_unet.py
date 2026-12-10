import argparse
import copy
import math
from pathlib import Path

import torch
from torch import nn
from torch.utils.data import DataLoader, Dataset, Subset
from torchvision import datasets, transforms, utils
from tqdm import tqdm


def pick_device(name: str) -> torch.device:
    if name == "auto":
        return torch.device("cuda" if torch.cuda.is_available() else "cpu")
    return torch.device(name)


class RandomDigitLikeDataset(Dataset):
    def __init__(self, length: int = 1024, image_size: int = 28):
        self.length = length
        self.image_size = image_size

    def __len__(self) -> int:
        return self.length

    def __getitem__(self, idx: int):
        generator = torch.Generator().manual_seed(idx)
        label = idx % 10
        image = torch.zeros(1, self.image_size, self.image_size)
        scale = self.image_size / 28.0
        y0 = int((3 + label % 4) * scale)
        y1 = int((12 + label % 4) * scale)
        x0 = int((5 + label) * scale)
        x1 = int((16 + label) * scale)
        image[:, y0:y1, x0:x1] = 1.0
        image = (image + 0.12 * torch.rand(image.shape, generator=generator)).clamp(0.0, 1.0)
        return image, label


def sinusoidal_embedding(t: torch.Tensor, dim: int) -> torch.Tensor:
    half = dim // 2
    freqs = torch.exp(
        -math.log(10000.0) * torch.arange(half, device=t.device, dtype=t.dtype) / max(half - 1, 1)
    )
    args = t[:, None] * freqs[None, :]
    emb = torch.cat([torch.sin(args), torch.cos(args)], dim=1)
    if dim % 2 == 1:
        emb = torch.cat([emb, torch.zeros_like(emb[:, :1])], dim=1)
    return emb


def norm_groups(channels: int) -> int:
    for groups in [32, 16, 8, 4, 2, 1]:
        if channels % groups == 0:
            return groups
    return 1


class ResBlock(nn.Module):
    def __init__(self, in_channels: int, out_channels: int, emb_dim: int, dropout: float):
        super().__init__()
        self.norm1 = nn.GroupNorm(norm_groups(in_channels), in_channels)
        self.conv1 = nn.Conv2d(in_channels, out_channels, kernel_size=3, padding=1)
        self.emb = nn.Sequential(nn.SiLU(), nn.Linear(emb_dim, out_channels * 2))
        self.norm2 = nn.GroupNorm(norm_groups(out_channels), out_channels)
        self.dropout = nn.Dropout(dropout)
        self.conv2 = nn.Conv2d(out_channels, out_channels, kernel_size=3, padding=1)
        self.skip = nn.Conv2d(in_channels, out_channels, kernel_size=1) if in_channels != out_channels else nn.Identity()

    def forward(self, x: torch.Tensor, emb: torch.Tensor) -> torch.Tensor:
        h = self.conv1(torch.nn.functional.silu(self.norm1(x)))
        scale, shift = self.emb(emb)[:, :, None, None].chunk(2, dim=1)
        h = self.norm2(h) * (1.0 + scale) + shift
        h = self.conv2(self.dropout(torch.nn.functional.silu(h)))
        return h + self.skip(x)


class MNISTFlowUNet(nn.Module):
    def __init__(self, base_channels: int = 96, time_dim: int = 256, label_dropout_token: int = 10, dropout: float = 0.05):
        super().__init__()
        self.time_dim = time_dim
        self.null_label = label_dropout_token
        self.time_mlp = nn.Sequential(
            nn.Linear(time_dim, time_dim * 4),
            nn.SiLU(),
            nn.Linear(time_dim * 4, time_dim),
        )
        self.label_emb = nn.Embedding(11, time_dim)

        c = base_channels
        self.conv_in = nn.Conv2d(1, c, kernel_size=3, padding=1)
        self.enc1a = ResBlock(c, c, time_dim, dropout)
        self.enc1b = ResBlock(c, c, time_dim, dropout)
        self.down1 = nn.Conv2d(c, c * 2, kernel_size=4, stride=2, padding=1)
        self.enc2a = ResBlock(c * 2, c * 2, time_dim, dropout)
        self.enc2b = ResBlock(c * 2, c * 2, time_dim, dropout)
        self.down2 = nn.Conv2d(c * 2, c * 4, kernel_size=4, stride=2, padding=1)

        self.mid1 = ResBlock(c * 4, c * 4, time_dim, dropout)
        self.mid2 = ResBlock(c * 4, c * 4, time_dim, dropout)

        self.up1 = nn.ConvTranspose2d(c * 4, c * 2, kernel_size=4, stride=2, padding=1)
        self.dec1a = ResBlock(c * 4, c * 2, time_dim, dropout)
        self.dec1b = ResBlock(c * 2, c * 2, time_dim, dropout)
        self.up2 = nn.ConvTranspose2d(c * 2, c, kernel_size=4, stride=2, padding=1)
        self.dec2a = ResBlock(c * 2, c, time_dim, dropout)
        self.dec2b = ResBlock(c, c, time_dim, dropout)
        self.out_norm = nn.GroupNorm(norm_groups(c), c)
        self.out = nn.Conv2d(c, 1, kernel_size=3, padding=1)

    def forward(self, x: torch.Tensor, t: torch.Tensor, labels: torch.Tensor) -> torch.Tensor:
        t_emb = sinusoidal_embedding(t, self.time_dim)
        emb = self.time_mlp(t_emb) + self.label_emb(labels)

        h0 = self.conv_in(x)
        h1 = self.enc1b(self.enc1a(h0, emb), emb)
        h2 = self.down1(h1)
        h2 = self.enc2b(self.enc2a(h2, emb), emb)
        h3 = self.down2(h2)

        h = self.mid2(self.mid1(h3, emb), emb)

        h = self.up1(h)
        h = torch.cat([h, h2], dim=1)
        h = self.dec1b(self.dec1a(h, emb), emb)
        h = self.up2(h)
        h = torch.cat([h, h1], dim=1)
        h = self.dec2b(self.dec2a(h, emb), emb)
        return self.out(torch.nn.functional.silu(self.out_norm(h)))


def normalize(x: torch.Tensor) -> torch.Tensor:
    return x * 2.0 - 1.0


def denormalize(x: torch.Tensor) -> torch.Tensor:
    return (x.clamp(-1.0, 1.0) + 1.0) / 2.0


def update_ema(ema_model: nn.Module, model: nn.Module, decay: float) -> None:
    with torch.no_grad():
        for ema_param, param in zip(ema_model.parameters(), model.parameters()):
            ema_param.data.mul_(decay).add_(param.data, alpha=1.0 - decay)
        for ema_buffer, buffer in zip(ema_model.buffers(), model.buffers()):
            ema_buffer.copy_(buffer)


def build_loader(args: argparse.Namespace) -> DataLoader:
    if args.dry_run:
        dataset = RandomDigitLikeDataset(args.max_train, args.image_size)
    else:
        transform = transforms.Compose([
            transforms.Resize((args.image_size, args.image_size)),
            transforms.ToTensor(),
        ])
        dataset = datasets.MNIST(root=args.data, train=True, download=True, transform=transform)
        if args.max_train > 0:
            dataset = Subset(dataset, list(range(min(args.max_train, len(dataset)))))
    return DataLoader(
        dataset,
        batch_size=args.batch_size,
        shuffle=True,
        num_workers=args.num_workers,
        pin_memory=torch.cuda.is_available(),
        drop_last=True,
    )


def maybe_drop_labels(labels: torch.Tensor, dropout: float, null_label: int) -> torch.Tensor:
    if dropout <= 0:
        return labels
    mask = torch.rand(labels.shape, device=labels.device) < dropout
    return torch.where(mask, torch.full_like(labels, null_label), labels)


def predict_velocity(
    model: nn.Module,
    x: torch.Tensor,
    t_value: float,
    labels: torch.Tensor,
    guidance_scale: float,
    null_label: int,
) -> torch.Tensor:
    t = torch.full((x.shape[0],), t_value, device=x.device, dtype=x.dtype)
    if guidance_scale == 1.0:
        return model(x, t, labels)

    null_labels = torch.full_like(labels, null_label)
    v_uncond = model(x, t, null_labels)
    v_cond = model(x, t, labels)
    return v_uncond + guidance_scale * (v_cond - v_uncond)


@torch.no_grad()
def sample_flow(model: nn.Module, args: argparse.Namespace, device: torch.device) -> torch.Tensor:
    model.eval()
    labels = torch.arange(10, device=device).repeat_interleave(args.samples_per_digit)
    x = torch.randn(labels.shape[0], 1, args.image_size, args.image_size, device=device)
    dt = 1.0 / args.sample_steps

    for i in range(args.sample_steps):
        t = i * dt
        if args.solver == "euler":
            v = predict_velocity(model, x, t, labels, args.guidance_scale, 10)
            x = x + dt * v
        elif args.solver == "heun":
            k1 = predict_velocity(model, x, t, labels, args.guidance_scale, 10)
            x_e = x + dt * k1
            k2 = predict_velocity(model, x_e, min(t + dt, 1.0), labels, args.guidance_scale, 10)
            x = x + 0.5 * dt * (k1 + k2)
        elif args.solver == "rk4":
            k1 = predict_velocity(model, x, t, labels, args.guidance_scale, 10)
            k2 = predict_velocity(model, x + 0.5 * dt * k1, min(t + 0.5 * dt, 1.0), labels, args.guidance_scale, 10)
            k3 = predict_velocity(model, x + 0.5 * dt * k2, min(t + 0.5 * dt, 1.0), labels, args.guidance_scale, 10)
            k4 = predict_velocity(model, x + dt * k3, min(t + dt, 1.0), labels, args.guidance_scale, 10)
            x = x + dt * (k1 + 2.0 * k2 + 2.0 * k3 + k4) / 6.0
        else:
            raise ValueError(f"Unknown solver: {args.solver}")

    return denormalize(x)


def main() -> None:
    parser = argparse.ArgumentParser(description="Week 04 MNIST Flow Matching U-Net")
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--batch-size", type=int, default=128)
    parser.add_argument("--image-size", type=int, default=28)
    parser.add_argument("--base-channels", type=int, default=96)
    parser.add_argument("--time-dim", type=int, default=256)
    parser.add_argument("--dropout", type=float, default=0.05)
    parser.add_argument("--label-dropout", type=float, default=0.1)
    parser.add_argument("--lr", type=float, default=2e-4)
    parser.add_argument("--max-train", type=int, default=60000)
    parser.add_argument("--num-workers", type=int, default=2)
    parser.add_argument("--ema-decay", type=float, default=0.999)
    parser.add_argument("--sample-steps", type=int, default=80)
    parser.add_argument("--solver", choices=["euler", "heun", "rk4"], default="heun")
    parser.add_argument("--guidance-scale", type=float, default=1.5)
    parser.add_argument("--samples-per-digit", type=int, default=10)
    parser.add_argument("--sample-every", type=int, default=5)
    parser.add_argument("--save-every", type=int, default=10)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--device", default="auto")
    parser.add_argument("--data", default="data")
    parser.add_argument("--outdir", default="outputs/mnist_fm_quality")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--amp", action="store_true")
    args = parser.parse_args()

    torch.manual_seed(args.seed)
    device = pick_device(args.device)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    log_path = outdir / "training_log.csv"
    if not log_path.exists():
        log_path.write_text("epoch,train_mse\n", encoding="utf-8")

    loader = build_loader(args)
    model = MNISTFlowUNet(args.base_channels, args.time_dim, 10, args.dropout).to(device)
    ema_model = copy.deepcopy(model).eval()
    for param in ema_model.parameters():
        param.requires_grad_(False)

    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    scaler = torch.cuda.amp.GradScaler(enabled=args.amp and device.type == "cuda")

    for epoch in range(1, args.epochs + 1):
        model.train()
        running = 0.0
        count = 0
        progress = tqdm(loader, desc=f"epoch {epoch}/{args.epochs}")
        for pixels, labels in progress:
            x1 = normalize(pixels.to(device, non_blocking=True))
            labels = labels.to(device, non_blocking=True)
            train_labels = maybe_drop_labels(labels, args.label_dropout, 10)
            x0 = torch.randn_like(x1)
            t = torch.rand(x1.shape[0], device=device).clamp(1e-4, 1.0 - 1e-4)
            xt = (1.0 - t[:, None, None, None]) * x0 + t[:, None, None, None] * x1
            target_v = x1 - x0

            optimizer.zero_grad(set_to_none=True)
            with torch.cuda.amp.autocast(enabled=args.amp and device.type == "cuda"):
                pred_v = model(xt, t, train_labels)
                loss = (pred_v - target_v).pow(2).mean()

            scaler.scale(loss).backward()
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(optimizer)
            scaler.update()
            if args.ema_decay > 0:
                update_ema(ema_model, model, args.ema_decay)

            running += loss.item()
            count += 1
            progress.set_postfix(mse=f"{running / count:.4f}")

        epoch_loss = running / max(count, 1)
        with log_path.open("a", encoding="utf-8") as f:
            f.write(f"{epoch},{epoch_loss:.8f}\n")

        if epoch % args.sample_every == 0 or epoch == args.epochs:
            sample_model = ema_model if args.ema_decay > 0 else model
            samples = sample_flow(sample_model, args, device)
            utils.save_image(samples, outdir / f"mnist_fm_samples_epoch_{epoch:03d}.png", nrow=args.samples_per_digit)

        if epoch % args.save_every == 0 or epoch == args.epochs:
            torch.save(
                {
                    "model": model.state_dict(),
                    "ema_model": ema_model.state_dict() if args.ema_decay > 0 else None,
                    "args": vars(args),
                    "epoch": epoch,
                },
                outdir / "mnist_flow_matching.pt",
            )

    print(f"Saved results to {outdir.resolve()}")


if __name__ == "__main__":
    main()

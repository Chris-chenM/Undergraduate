import argparse
import copy
import csv
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import torch
from torch.utils.data import DataLoader, Subset
from torchvision import datasets, transforms, utils
from tqdm import tqdm

from ddpm import Diffusion, generate, update_ema
from mnist_models import build_model
from training_utils import (assert_finite_model, assert_finite_optimizer, checked_optimizer_step,
                            restore_scaler, select_amp_dtype)
from experiment_stats import (elapsed_seconds, new_performance, print_training_summary,
                              sampling_record, save_performance, synchronized_time, training_record)


def build_loaders(args, device):
    # 阅读路线 1：DataLoader 给出 [B,1,28,28] 的 [0,1] 图像和 [B] 的数字标签。
    # 真正训练时才下载 MNIST；dry-run 的随机图只用来检查程序能否跑通。
    transform = transforms.ToTensor()
    if args.dry_run:
        # API smoke test only; never use these random pixels to judge digit quality.
        train = datasets.FakeData(min(args.max_train or 128, 128), (1, 28, 28), 10, transform)
        validation = datasets.FakeData(32, (1, 28, 28), 10, transform, random_offset=1000)
    else:
        train = datasets.MNIST(args.data, train=True, download=True, transform=transform)
        validation = datasets.MNIST(args.data, train=False, download=True, transform=transform)
        if args.max_train:
            train = Subset(train, range(min(args.max_train, len(train))))
        if args.max_test:
            validation = Subset(validation, range(min(args.max_test, len(validation))))
    options = dict(batch_size=args.batch_size, num_workers=args.num_workers,
                   pin_memory=device.type == "cuda", persistent_workers=args.num_workers > 0)
    return DataLoader(train, shuffle=True, **options), DataLoader(validation, shuffle=False, **options)


@torch.no_grad()
def evaluate(model, diffusion, loader, device, gamma, seed):
    model.eval()
    generator = torch.Generator(device=device).manual_seed(seed)
    total, raw_total, count = 0.0, 0.0, 0
    for images, labels in loader:
        x0, labels = 2 * images.to(device) - 1, labels.to(device)
        t = torch.randint(diffusion.steps, (x0.shape[0],), device=device, generator=generator)
        noise = torch.randn(x0.shape, device=device, generator=generator)
        xt = diffusion.q_sample(x0, t, noise)
        loss, raw = diffusion.loss(model(xt, t, labels), noise, t, gamma)
        if not torch.isfinite(loss) or not torch.isfinite(raw):
            raise RuntimeError("Non-finite EMA validation loss; training stopped without saving a bad checkpoint.")
        total += loss.item() * x0.shape[0]
        raw_total += raw.item() * x0.shape[0]
        count += x0.shape[0]
    return total / count, raw_total / count


def save_history(history, outdir):
    with (outdir / "training_log.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["epoch", "train_loss", "train_raw_mse", "validation_loss", "validation_raw_mse", "lr"])
        writer.writerows(history)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    epochs = [row[0] for row in history]
    axes[0].plot(epochs, [row[1] for row in history], label="Train objective")
    axes[0].plot(epochs, [row[3] for row in history], label="EMA validation objective")
    axes[1].plot(epochs, [row[2] for row in history], label="Train noise MSE")
    axes[1].plot(epochs, [row[4] for row in history], label="EMA validation noise MSE")
    for ax in axes:
        ax.set_xlabel("epoch")
        ax.legend()
        ax.grid(alpha=0.15)
    fig.tight_layout()
    fig.savefig(outdir / "training_curve.png", dpi=160)
    plt.close(fig)


def model_config_from_args(args):
    if args.arch == "unet":
        return dict(arch="unet", base_channels=args.base_channels, time_dim=args.time_dim,
                    dropout=0.05 if args.dropout is None else args.dropout)
    return dict(arch="transformer", width=args.width, depth=args.depth, heads=args.heads,
                mlp_ratio=args.mlp_ratio, patch_size=args.patch_size,
                dropout=0.0 if args.dropout is None else args.dropout)


def main():
    p = argparse.ArgumentParser(description="Compact MNIST DDPM: U-Net or pixel-space DiT")
    p.add_argument("--arch", choices=["unet", "transformer"], default=None)
    p.add_argument("--base-channels", type=int, default=32)
    p.add_argument("--time-dim", type=int, default=128)
    p.add_argument("--width", type=int, default=128)
    p.add_argument("--depth", type=int, default=6)
    p.add_argument("--heads", type=int, default=4)
    p.add_argument("--mlp-ratio", type=float, default=3.0)
    p.add_argument("--patch-size", type=int, default=2)
    p.add_argument("--dropout", type=float, default=None)
    p.add_argument("--epochs", type=int, default=None)
    p.add_argument("--batch-size", type=int, default=128)
    p.add_argument("--lr", type=float, default=None)
    p.add_argument("--weight-decay", type=float, default=None)
    p.add_argument("--lr-warmup-steps", type=int, default=None)
    p.add_argument("--lr-schedule", choices=["cosine", "constant"], default=None)
    p.add_argument("--ema-decay", type=float, default=None)
    p.add_argument("--label-dropout", type=float, default=None)
    p.add_argument("--min-snr-gamma", type=float, default=None)
    p.add_argument("--diffusion-steps", type=int, default=400)
    p.add_argument("--schedule", choices=["cosine", "linear"], default="cosine")
    p.add_argument("--sample-every", type=int, default=10)
    p.add_argument("--preview-sampler", choices=["ddpm", "ddim"], default="ddim")
    p.add_argument("--preview-steps", type=int, default=50)
    p.add_argument("--samples-per-digit", type=int, default=10)
    p.add_argument("--sample-batch-size", type=int, default=20)
    p.add_argument("--guidance-scale", type=float, default=1.5)
    p.add_argument("--data", default="../week00_setup/data")
    p.add_argument("--max-train", type=int, default=60000)
    p.add_argument("--max-test", type=int, default=2000)
    p.add_argument("--num-workers", type=int, default=2)
    p.add_argument("--device", default="auto")
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--outdir", default=None)
    p.add_argument("--resume", default=None)
    p.add_argument("--amp", action="store_true")
    p.add_argument("--amp-dtype", choices=["auto", "bf16", "fp16"], default=None)
    p.add_argument("--amp-init-scale", type=float, default=None)
    p.add_argument("--max-consecutive-amp-skips", type=int, default=16)
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    checkpoint = torch.load(args.resume, map_location="cpu", weights_only=True) if args.resume else None
    if checkpoint and checkpoint.get("format") != "mnist_ddpm_compact_v1":
        p.error("This checkpoint uses the archived architecture; new compact models require new training.")
    if checkpoint:
        config = checkpoint["model_config"]
        if args.arch and args.arch != config["arch"]:
            p.error("--arch conflicts with the checkpoint architecture.")
        args.arch = config["arch"]
        args.diffusion_steps = checkpoint["diffusion_config"]["steps"]
        args.schedule = checkpoint["diffusion_config"]["schedule"]
    else:
        args.arch = args.arch or "unet"
        config = model_config_from_args(args)
    saved_args = checkpoint["args"] if checkpoint else {}
    defaults = dict(epochs=50 if args.arch == "unet" else 80,
                    lr=2e-4 if args.arch == "unet" else 3e-4,
                    weight_decay=1e-4, lr_warmup_steps=500, lr_schedule="cosine",
                    ema_decay=0.999, label_dropout=0.1, min_snr_gamma=5.0,
                    amp_dtype="auto", amp_init_scale=4096.0)
    for name, default in defaults.items():
        if getattr(args, name) is None:
            setattr(args, name, saved_args.get(name, default))
    if min(args.epochs, args.batch_size, args.sample_every, args.samples_per_digit, args.sample_batch_size) < 1:
        p.error("Epochs, batch sizes and sample intervals must be positive.")
    if min(args.max_train, args.max_test, args.num_workers, args.lr_warmup_steps, args.min_snr_gamma) < 0:
        p.error("Dataset sizes, workers, warmup and gamma must be nonnegative.")
    if args.lr <= 0 or args.weight_decay < 0 or not 0 < args.ema_decay < 1 or not 0 <= args.label_dropout < 1:
        p.error("Invalid optimizer, EMA or label dropout configuration.")
    if args.guidance_scale < 0 or not 0 <= config["dropout"] < 1:
        p.error("Guidance must be nonnegative and dropout must lie in [0,1).")
    if args.amp_init_scale <= 0 or args.max_consecutive_amp_skips < 1:
        p.error("AMP initial scale and consecutive-skip limit must be positive.")
    if not all(math.isfinite(value) for value in (args.lr, args.weight_decay, args.ema_decay,
               args.label_dropout, args.min_snr_gamma, args.guidance_scale, args.amp_init_scale, config["dropout"])):
        p.error("Numerical hyperparameters must be finite, not NaN or Inf.")
    if args.preview_sampler == "ddim" and not 2 <= args.preview_steps <= args.diffusion_steps:
        p.error("DDIM preview-steps must lie in [2,diffusion-steps].")
    torch.manual_seed(args.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu") if args.device == "auto" else torch.device(args.device)
    try:
        amp_dtype = select_amp_dtype(device, args.amp, args.amp_dtype)
    except ValueError as error:
        p.error(str(error))
    run_start = synchronized_time(device)
    if device.type == "cuda":
        torch.backends.cudnn.benchmark = True
    outdir = Path(args.outdir or f"outputs/mnist_ddpm_{args.arch}_small")
    outdir.mkdir(parents=True, exist_ok=True)
    model = build_model(config).to(device)
    ema_model = copy.deepcopy(model).eval().requires_grad_(False)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=args.weight_decay)
    amp = amp_dtype != torch.float32
    # Original FP16-only default, retained for teaching comparison:
    # scaler = torch.amp.GradScaler("cuda", enabled=amp)
    # BF16 has FP32's exponent range and does not need FP16 loss scaling.
    scaler = torch.amp.GradScaler("cuda", enabled=amp_dtype == torch.float16, init_scale=args.amp_init_scale)
    diffusion_config = dict(steps=args.diffusion_steps, schedule=args.schedule)
    diffusion = Diffusion(**diffusion_config, device=device)
    start, global_step, history, best = 1, 0, [], float("inf")
    skipped_amp_steps = 0
    if checkpoint:
        model.load_state_dict(checkpoint["model"])
        ema_model.load_state_dict(checkpoint["ema_model"])
        optimizer.load_state_dict(checkpoint["optimizer"])
        restore_scaler(scaler, checkpoint.get("scaler", {}))
        assert_finite_model(model, "Checkpoint model")
        assert_finite_model(ema_model, "Checkpoint EMA model")
        assert_finite_optimizer(optimizer)
        start, global_step = checkpoint["epoch"] + 1, checkpoint["global_step"]
        skipped_amp_steps = checkpoint.get("skipped_amp_steps", 0)
        history, best = checkpoint["history"], checkpoint["best"]
        if start > args.epochs:
            p.error("--epochs is the TOTAL epoch count; increase it when resuming.")
    report = new_performance(model, device, args, checkpoint.get("training_records", []) if checkpoint else [], start - 1)
    report["environment"].update(training_amp_dtype=str(amp_dtype), grad_scaler_enabled=scaler.is_enabled())
    print(f"Model: {config}; diffusion: {diffusion_config}; device: {device}")
    print(f"Training precision: {amp_dtype}; GradScaler: {scaler.is_enabled()}; successful updates: {global_step}")
    if args.dry_run:
        print("DRY RUN: random pixels, no MNIST download; checks execution only, not generation quality.")
    train_loader, validation_loader = build_loaders(args, device)
    if checkpoint:
        torch.set_rng_state(checkpoint["rng"])
        if device.type == "cuda" and checkpoint.get("cuda_rng") is not None:
            torch.cuda.set_rng_state_all(checkpoint["cuda_rng"])
    (outdir / "config.json").write_text(json.dumps(dict(model=config, diffusion=diffusion_config, args=vars(args)), indent=2), encoding="utf-8")
    total_steps = args.epochs * len(train_loader)
    consecutive_amp_skips = 0
    for epoch in range(start, args.epochs + 1):
        model.train()
        total, raw_total, count = 0.0, 0.0, 0
        epoch_updates, epoch_skips = 0, 0
        train_start = synchronized_time(device)
        for images, labels in tqdm(train_loader, desc=f"{args.arch} {epoch}/{args.epochs}"):
            # 阅读路线 2：把像素映射到 [-1,1]，与采样末尾的逆变换对应。
            x0, labels = 2 * images.to(device, non_blocking=True) - 1, labels.to(device, non_blocking=True)
            # Failed AMP attempts must not advance warmup or cosine decay.
            next_step = global_step + 1
            warmup = min(1.0, next_step / max(1, args.lr_warmup_steps))
            progress = min(1.0, max(0, next_step - args.lr_warmup_steps) / max(1, total_steps - args.lr_warmup_steps))
            decay = 0.1 + 0.9 * 0.5 * (1 + math.cos(math.pi * progress)) if args.lr_schedule == "cosine" else 1.0
            lr = args.lr * warmup * decay
            for group in optimizer.param_groups:
                group["lr"] = lr
            t = torch.randint(diffusion.steps, (x0.shape[0],), device=device)
            noise = torch.randn_like(x0)
            # 每张图独立抽取 t 和标准高斯噪声；q_sample 可一次算出 x_t，
            # 无需真的从 0 循环加噪到 t。
            xt = diffusion.q_sample(x0, t, noise)
            # 阅读路线 3：10 是“空标签”。训练时随机丢弃标签，采样时才能
            # 用同一个模型同时得到有条件和无条件预测，实现 CFG。
            dropped = torch.rand(labels.shape, device=device) < args.label_dropout
            train_labels = torch.where(dropped, torch.full_like(labels, 10), labels)
            optimizer.zero_grad(set_to_none=True)
            with torch.amp.autocast(device_type=device.type, dtype=amp_dtype, enabled=amp):
                prediction = model(xt, t, train_labels)
            # 阅读路线 4：统一在 Diffusion.loss 中计算目标；前向可混合精度，
            # 平方误差、SNR 权重和归约仍在 FP32 中完成。raw 是未加权 MSE。
            loss, raw = diffusion.loss(prediction, noise, t, args.min_snr_gamma)
            if not torch.isfinite(loss) or not torch.isfinite(raw):
                raise RuntimeError(
                    f"Non-finite forward loss/noise MSE at epoch {epoch}, precision={amp_dtype}. "
                    "This is not just loss-scale overflow; omit --amp and/or reduce --lr."
                )
            scaler.scale(loss).backward()
            # Original sequence, retained for teaching comparison (raises before AMP can recover):
            # scaler.unscale_(optimizer)
            # torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0, error_if_nonfinite=True)
            # scaler.step(optimizer)
            # scaler.update()
            updated, _ = checked_optimizer_step(model, optimizer, scaler)
            if updated:
                # 只有优化器真正更新参数，才推进步数和 EMA；FP16 溢出跳步不计入。
                global_step += 1
                epoch_updates += 1
                consecutive_amp_skips = 0
                update_ema(ema_model, model, args.ema_decay, global_step)
            else:
                skipped_amp_steps += 1
                epoch_skips += 1
                consecutive_amp_skips += 1
                print(f"AMP overflow: skipped optimizer/EMA update; loss={loss.item():.5f}, "
                      f"new scale={scaler.get_scale():.1f}, total skipped={skipped_amp_steps}")
                if consecutive_amp_skips >= args.max_consecutive_amp_skips:
                    raise RuntimeError(
                        "Repeated FP16 gradient overflow; training stopped, not silently continued. "
                        "Use --amp --amp-dtype bf16 on supported GPUs, or omit --amp; also check --lr."
                    )
            total += loss.item() * x0.shape[0]
            raw_total += raw.item() * x0.shape[0]
            count += x0.shape[0]
        if epoch_updates == 0:
            raise RuntimeError("No successful optimizer updates this epoch; omit --amp and retry.")
        train_seconds = elapsed_seconds(train_start, device)
        evaluation_start = synchronized_time(device)
        validation_loss, validation_raw = evaluate(ema_model, diffusion, validation_loader, device, args.min_snr_gamma, args.seed + 2000)
        evaluation_seconds = elapsed_seconds(evaluation_start, device)
        history.append([epoch, total / count, raw_total / count, validation_loss, validation_raw, lr])
        record = training_record(epoch, epoch_updates, count, args.batch_size,
                                 train_seconds, evaluation_seconds, device)
        record.update(attempted_batches=len(train_loader), skipped_amp_steps=epoch_skips)
        report["training_records"].append(record)
        report["completed_epochs"] = epoch
        report["phase_seconds_current_run"]["training"] += train_seconds
        report["phase_seconds_current_run"]["evaluation_and_diagnostics"] += evaluation_seconds
        improved = validation_loss < best
        best = min(best, validation_loss)
        state = dict(format="mnist_ddpm_compact_v1", model_config=config, diffusion_config=diffusion_config,
                     model=model.state_dict(), ema_model=ema_model.state_dict(), optimizer=optimizer.state_dict(),
                     scaler=scaler.state_dict(), epoch=epoch, global_step=global_step, best=best, history=history,
                     skipped_amp_steps=skipped_amp_steps,
                     args=vars(args), training_records=report["training_records"], rng=torch.get_rng_state(),
                     cuda_rng=torch.cuda.get_rng_state_all() if device.type == "cuda" else None)
        artifact_start = synchronized_time(device)
        torch.save(state, outdir / "ddpm_last.pt")
        if improved:
            torch.save(state, outdir / "ddpm_best.pt")
        save_history(history, outdir)
        report["phase_seconds_current_run"]["artifacts"] += elapsed_seconds(artifact_start, device)
        if epoch == 1 or epoch % args.sample_every == 0 or epoch == args.epochs:
            sampling_start = synchronized_time(device)
            images, labels = generate(ema_model, diffusion, device, list(range(10)), args.samples_per_digit,
                                      args.sample_batch_size, args.seed + 1000, args.preview_sampler,
                                      args.preview_steps, args.guidance_scale)
            seconds = elapsed_seconds(sampling_start, device)
            record = sampling_record(f"epoch_{epoch:03d}", images.shape[0], args.sample_batch_size, 1.0, seconds)
            record.update(sampler=args.preview_sampler, steps=diffusion.steps if args.preview_sampler == "ddpm" else args.preview_steps,
                          guidance_scale=args.guidance_scale)
            report["sampling_records"].append(record)
            report["phase_seconds_current_run"]["sampling"] += seconds
            artifact_start = synchronized_time(device)
            utils.save_image(images.cpu(), outdir / f"samples_epoch_{epoch:03d}_{args.preview_sampler}.png", nrow=args.samples_per_digit)
            report["phase_seconds_current_run"]["artifacts"] += elapsed_seconds(artifact_start, device)
        report["wall_seconds_current_run"] = elapsed_seconds(run_start, device)
        save_performance(report, outdir)
        print(f"epoch {epoch}: loss={total/count:.5f}, noise MSE={raw_total/count:.5f}, "
              f"EMA val={validation_loss:.5f}, updates={epoch_updates}, AMP skipped={epoch_skips}, train={train_seconds:.2f}s")
    print_training_summary(report)
    print(f"Saved results to {outdir.resolve()}")


if __name__ == "__main__":
    main()

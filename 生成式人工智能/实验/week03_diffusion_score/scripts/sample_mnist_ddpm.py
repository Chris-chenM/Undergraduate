import argparse
from pathlib import Path

import torch
from torchvision import utils

from ddpm import Diffusion, generate
from mnist_models import build_model
from training_utils import assert_finite_model
from experiment_stats import (benchmark_sampling, elapsed_seconds, new_performance,
                              sampling_record, save_performance, synchronized_time)


def main():
    p = argparse.ArgumentParser(description="Sample a compact MNIST DDPM checkpoint without loading MNIST")
    p.add_argument("--checkpoint", required=True)
    p.add_argument("--sampler", choices=["ddpm", "ddim"], default="ddpm")
    p.add_argument("--sample-steps", type=int, default=None)
    p.add_argument("--eta", type=float, default=0.0)
    p.add_argument("--digits", type=int, nargs="+", default=list(range(10)))
    p.add_argument("--samples-per-digit", type=int, default=10)
    p.add_argument("--sample-batch-size", type=int, default=20)
    p.add_argument("--guidance-scale", type=float, default=1.5)
    p.add_argument("--raw-weights", action="store_true")
    p.add_argument("--benchmark-warmup", type=int, default=1)
    p.add_argument("--benchmark-repeats", type=int, default=0)
    p.add_argument("--device", default="auto")
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--outdir", default=None)
    args = p.parse_args()
    if args.benchmark_warmup < 0 or args.benchmark_repeats < 0:
        p.error("Benchmark counts must be nonnegative.")
    if min(args.sample_batch_size, args.samples_per_digit) < 1 or any(d not in range(10) for d in args.digits):
        p.error("Use digits 0-9 and positive sample counts/batch size.")
    if not 0 <= args.guidance_scale < float("inf") or not 0 <= args.eta <= 1:
        p.error("Guidance must be nonnegative; eta must lie in [0,1].")
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu") if args.device == "auto" else torch.device(args.device)
    run_start = synchronized_time(device)
    checkpoint = torch.load(args.checkpoint, map_location="cpu", weights_only=True)
    if checkpoint.get("format") != "mnist_ddpm_compact_v1":
        p.error("This file uses the archived architecture; it cannot be loaded into a new compact model.")
    config = checkpoint["model_config"]
    model = build_model(config).to(device).eval()
    model.load_state_dict(checkpoint["model"] if args.raw_weights else checkpoint["ema_model"])
    assert_finite_model(model, "Sampling checkpoint")
    diffusion = Diffusion(**checkpoint["diffusion_config"], device=device)
    if args.sampler == "ddpm":
        if args.sample_steps is not None and args.sample_steps != diffusion.steps:
            p.error("DDPM uses all training timesteps. Choose --sampler ddim for fewer steps.")
        steps = diffusion.steps
    else:
        steps = args.sample_steps if args.sample_steps is not None else min(50, diffusion.steps)
        if not 2 <= steps <= diffusion.steps:
            p.error("DDIM sample-steps must lie in [2,training diffusion steps].")
    if args.sampler == "ddpm" and args.eta != 0:
        p.error("eta is only an option for DDIM.")
    outdir = Path(args.outdir or f"outputs/samples_{config['arch']}_{args.sampler}")
    outdir.mkdir(parents=True, exist_ok=True)
    report = new_performance(model, device, args, checkpoint.get("training_records", []), checkpoint["epoch"])
    branches = 1 if args.guidance_scale == 1 else 2
    report["sampling_configuration"] = dict(sampler=args.sampler, steps=steps, guidance_scale=args.guidance_scale,
                                             network_evaluations_per_batch=branches * steps,
                                             weights="raw" if args.raw_weights else "EMA", model_config=config)

    def sample():
        return generate(model, diffusion, device, args.digits, args.samples_per_digit, args.sample_batch_size,
                        args.seed, args.sampler, steps, args.guidance_scale, args.eta)

    start = synchronized_time(device)
    images, labels = sample()
    seconds = elapsed_seconds(start, device)
    row = sampling_record("checkpoint", images.shape[0], args.sample_batch_size, 1.0, seconds)
    row.update(report["sampling_configuration"])
    report["sampling_records"].append(row)
    report["phase_seconds_current_run"]["sampling"] = seconds
    artifact_start = synchronized_time(device)
    utils.save_image(images.cpu(), outdir / "samples.png", nrow=args.samples_per_digit)
    torch.save(dict(images=images.cpu(), labels=labels.cpu(), sampling_configuration=report["sampling_configuration"]),
               outdir / "samples.pt")
    report["phase_seconds_current_run"]["artifacts"] = elapsed_seconds(artifact_start, device)
    report["sampling_benchmark"] = benchmark_sampling(sample, device, labels.numel(), args.sample_batch_size,
                                                      1.0, args.benchmark_warmup, args.benchmark_repeats)
    if report["sampling_benchmark"]:
        report["phase_seconds_current_run"]["sampling_warmup"] = report["sampling_benchmark"]["warmup_seconds"]
        report["phase_seconds_current_run"]["sampling_benchmark"] = sum(report["sampling_benchmark"]["repeat_seconds"])
    report["wall_seconds_current_run"] = elapsed_seconds(run_start, device)
    save_performance(report, outdir)
    print(f"{config['arch']} / {args.sampler}: {images.shape[0]} images, {steps} steps, "
          f"{seconds:.4f}s, {row['milliseconds_per_sample']:.3f}ms/image")
    print(f"Saved samples to {outdir.resolve()}")


if __name__ == "__main__":
    main()

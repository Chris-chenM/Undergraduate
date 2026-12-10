"""Small measurement helpers, kept local so each course directory is standalone."""

import csv
import json
import platform
import statistics
import time

import torch


def synchronized_time(device):
    # CUDA kernels are asynchronous: finish queued work BEFORE reading the clock.
    if device.type == "cuda":
        torch.cuda.synchronize(device)
    return time.perf_counter()


def elapsed_seconds(start, device):
    return synchronized_time(device) - start


def parameter_counts(model):
    total = sum(parameter.numel() for parameter in model.parameters())
    trainable = sum(parameter.numel() for parameter in model.parameters() if parameter.requires_grad)
    by_module = {
        name: sum(parameter.numel() for parameter in module.parameters())
        for name, module in model.named_children()
    }
    by_module["(root)"] = sum(parameter.numel() for parameter in model.parameters(recurse=False))
    return dict(total=total, trainable=trainable, by_module=by_module)


def new_performance(model, device, args, training_records=None, completed_epochs=0):
    counts = parameter_counts(model)
    print(f"Parameters: total={counts['total']:,} ({counts['total'] / 1e6:.3f} M), "
          f"trainable={counts['trainable']:,}")
    return {
        "model": model.__class__.__name__,
        "parameters": counts,
        "environment": {
            "device": str(device),
            "device_name": torch.cuda.get_device_name(device) if device.type == "cuda" else (platform.processor() or platform.machine()),
            "torch_version": str(torch.__version__),
            "python_version": platform.python_version(),
            "parameter_dtype": str(next(model.parameters()).dtype),
            "cpu_threads": torch.get_num_threads(),
            "cuda_matmul_allow_tf32": torch.backends.cuda.matmul.allow_tf32,
            "cudnn_allow_tf32": torch.backends.cudnn.allow_tf32,
            "cudnn_benchmark": torch.backends.cudnn.benchmark,
            "training_amp_enabled": bool(getattr(args, "amp", False) and device.type == "cuda"),
        },
        "configuration": dict(vars(args)),
        "training_records": list(training_records or []),
        "completed_epochs": completed_epochs,
        "sampling_records": [],
        "sampling_benchmark": None,
        "phase_seconds_current_run": {
            "training": 0.0, "evaluation_and_diagnostics": 0.0, "sampling": 0.0,
            "artifacts": 0.0, "sampling_warmup": 0.0, "sampling_benchmark": 0.0,
        },
        "timing_scope": {
            "training": "Data loading/creation, transfer, forward, loss, backward, optimizer and progress reporting; excludes evaluation, generation and file writes.",
            "sampling": "Random draws, generation network/inverse flow, finite checks, output transform and device concatenation; excludes CPU transfer, reconstruction and file writes. Float32 tensors, no AMP; TF32 settings are recorded.",
            "artifacts": "CPU transfer, plots, PNG and checkpoint writes; excludes final performance report writes.",
        },
    }


def training_record(epoch, steps, samples, batch_size, seconds, evaluation_seconds, device):
    return {
        "epoch": epoch,
        "optimizer_steps": steps,
        "training_samples": samples,
        "batch_size": batch_size,
        "training_seconds": seconds,
        "evaluation_seconds": evaluation_seconds,
        "samples_per_second": samples / seconds,
        "seconds_per_step": seconds / steps,
        "device": str(device),
        "device_name": torch.cuda.get_device_name(device) if device.type == "cuda" else (platform.processor() or platform.machine()),
    }


def sampling_record(tag, samples, batch_size, temperature, seconds):
    # ms/sample is an amortized batch cost, NOT single-request latency.
    return {
        "tag": tag, "sample_count": samples, "batch_size": min(batch_size, samples),
        "temperature": temperature, "seconds": seconds,
        "milliseconds_per_sample": 1000.0 * seconds / samples,
        "samples_per_second": samples / seconds,
    }


@torch.no_grad()
def benchmark_sampling(sample_function, device, samples, batch_size, temperature, warmup, repeats):
    if repeats == 0:
        return None
    warmup_start = synchronized_time(device)
    for _ in range(warmup):
        sample_function()
    warmup_seconds = elapsed_seconds(warmup_start, device)
    durations = []
    for _ in range(repeats):
        start = synchronized_time(device)
        sample_function()
        durations.append(elapsed_seconds(start, device))
    median = statistics.median(durations)
    result = sampling_record("benchmark", samples, batch_size, temperature, median)
    result.update(warmup_iterations=warmup, warmup_seconds=warmup_seconds, repeats=repeats,
                  repeat_seconds=durations, mean_seconds=statistics.mean(durations),
                  median_seconds=median, min_seconds=min(durations), max_seconds=max(durations))
    print(f"Sampling benchmark: {samples} samples, batch={result['batch_size']}, "
          f"median={median:.6f}s, {result['milliseconds_per_sample']:.3f}ms/sample, "
          f"{result['samples_per_second']:.1f} samples/s")
    return result


def save_performance(report, outdir):
    records = report["training_records"]
    seconds = sum(row["training_seconds"] for row in records)
    epochs_measured = sum(row["epoch"] is not None for row in records)
    report["training_summary"] = {
        "total_measured_seconds": seconds if records else None,
        "epochs_measured": epochs_measured,
        "epochs_without_timing": max(0, report["completed_epochs"] - epochs_measured),
        "optimizer_steps_measured": sum(row["optimizer_steps"] for row in records),
        "skipped_amp_steps_measured": sum(row.get("skipped_amp_steps", 0) for row in records),
        "samples_measured": sum(row["training_samples"] for row in records),
        "mean_seconds_per_measured_epoch": seconds / epochs_measured if epochs_measured else None,
    }
    benchmark = report["sampling_benchmark"] or {}
    measurement = benchmark
    if not measurement:
        # Even with benchmarking disabled, retain actual generation time in CSV.
        target_temperature = report["configuration"].get("temperature", 1.0)
        candidates = [row for row in report["sampling_records"] if row["temperature"] == target_temperature]
        measurement = candidates[-1] if candidates else {}
    summary = {
        "model": report["model"],
        "parameters_total": report["parameters"]["total"],
        "parameters_trainable": report["parameters"]["trainable"],
        "training_seconds_measured": report["training_summary"]["total_measured_seconds"],
        "epochs_measured": epochs_measured,
        "epochs_without_timing": report["training_summary"]["epochs_without_timing"],
        "training_seconds_current_run": report["phase_seconds_current_run"]["training"],
        "optimizer_steps_measured": report["training_summary"]["optimizer_steps_measured"],
        "skipped_amp_steps_measured": report["training_summary"]["skipped_amp_steps_measured"],
        "training_amp_dtype": report["environment"].get("training_amp_dtype", "torch.float32"),
        "sampling_measurement": "benchmark_median" if benchmark else "actual_generation",
        "sampling_count": measurement.get("sample_count"),
        "sampling_batch_size": measurement.get("batch_size"),
        "sampling_temperature": measurement.get("temperature"),
        "sampling_seconds": measurement.get("seconds"),
        "sampler": report.get("sampling_configuration", {}).get("sampler", measurement.get("sampler")),
        "sampling_steps": report.get("sampling_configuration", {}).get("steps", measurement.get("steps")),
        "guidance_scale": report.get("sampling_configuration", {}).get("guidance_scale", measurement.get("guidance_scale")),
        "sampling_median_seconds": benchmark.get("median_seconds"),
        "sampling_ms_per_sample": measurement.get("milliseconds_per_sample"),
        "sampling_samples_per_second": measurement.get("samples_per_second"),
        "device": report["environment"]["device"],
        "device_name": report["environment"]["device_name"],
        "wall_seconds_current_run": report.get("wall_seconds_current_run"),
    }
    (outdir / "performance.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    with (outdir / "performance.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(summary))
        writer.writeheader()
        writer.writerow(summary)


def print_training_summary(report):
    records = report["training_records"]
    seconds = sum(row["training_seconds"] for row in records)
    print(f"Training: current run={report['phase_seconds_current_run']['training']:.3f}s; "
          f"measured cumulative={seconds:.3f}s ({len(records)} recorded training blocks)")
    epochs_measured = sum(row["epoch"] is not None for row in records)
    unknown_epochs = max(0, report["completed_epochs"] - epochs_measured)
    if unknown_epochs:
        print(f"Historical training time is unavailable for {unknown_epochs} earlier epochs.")

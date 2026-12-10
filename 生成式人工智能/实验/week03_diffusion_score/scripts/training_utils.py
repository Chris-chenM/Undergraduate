"""Precision selection and numerically checked optimizer updates."""

import itertools
import math

import torch


def select_amp_dtype(device, enabled, requested="auto"):
    if not enabled or device.type != "cuda":
        return torch.float32
    if requested == "fp16":
        return torch.float16
    with torch.cuda.device(device):
        supports_bf16 = torch.cuda.is_bf16_supported()
    if requested == "bf16" and not supports_bf16:
        raise ValueError("This GPU does not support BF16; use --amp-dtype fp16 or omit --amp.")
    return torch.bfloat16 if supports_bf16 else torch.float16


def restore_scaler(scaler, state):
    # FP32/BF16 checkpoints have an empty scaler state. Switching precision is allowed.
    if scaler.is_enabled() and state:
        if not math.isfinite(state["scale"]) or state["scale"] <= 0:
            raise RuntimeError("Checkpoint GradScaler scale is invalid; use a healthy checkpoint or omit --amp.")
        scaler.load_state_dict(state)


@torch.no_grad()
def assert_finite_model(model, description):
    tensors = itertools.chain(model.named_parameters(), model.named_buffers())
    for name, value in tensors:
        if value.is_floating_point() and not torch.isfinite(value).all():
            raise RuntimeError(f"{description} contains non-finite values in {name}; use a healthy checkpoint.")


@torch.no_grad()
def assert_finite_optimizer(optimizer):
    for state in optimizer.state.values():
        for name, value in state.items():
            if torch.is_tensor(value) and not torch.isfinite(value).all():
                raise RuntimeError(f"Checkpoint optimizer state {name} is non-finite; use a healthy checkpoint.")


def checked_optimizer_step(model, optimizer, scaler, max_norm=1.0):
    """Return (updated, unclipped_norm); never clip NaN/Inf gradients into the model."""
    scaler.unscale_(optimizer)
    parameters = [p for p in model.parameters() if p.grad is not None]
    try:
        # Keep strict clipping: error_if_nonfinite=False alone can turn Inf*0 into NaN.
        norm = torch.nn.utils.clip_grad_norm_(parameters, max_norm, error_if_nonfinite=True)
    except RuntimeError as error:
        bad_name = next((name for name, p in model.named_parameters()
                         if p.grad is not None and not torch.isfinite(p.grad).all()), None)
        if bad_name is not None:
            if not scaler.is_enabled():
                raise RuntimeError(
                    f"Non-finite gradients in {bad_name} without FP16 loss scaling. "
                    "Training stopped before optimizer/EMA updates; omit --amp and/or reduce --lr."
                ) from error
            # unscale_ already recorded the Inf/NaN. GradScaler must SKIP AdamW,
            # then reduce its scale; do not update EMA or the successful-step counter.
            scaler.step(optimizer)
            scaler.update()
            optimizer.zero_grad(set_to_none=True)
            return False, float("inf")

        # Finite gradients can still overflow the FP32 sum of squares in ||g||_2.
        # Recheck the norm so an unrelated RuntimeError is not swallowed.
        if not parameters:
            raise
        norm32 = torch.stack([p.grad.detach().float().norm(2) for p in parameters]).norm(2)
        if torch.isfinite(norm32):
            raise
        norm = torch.stack([p.grad.detach().double().norm(2) for p in parameters]).norm(2)
        if not torch.isfinite(norm):
            raise RuntimeError("Gradient norm is non-finite even in FP64; training stopped.") from error
        # g_clipped = g * min(1, max_norm / (||g||_2 + 1e-6)).
        coefficient = (max_norm / (norm + 1e-6)).clamp(max=1.0)
        with torch.no_grad():
            for p in parameters:
                p.grad.mul_(coefficient.to(dtype=p.grad.dtype))
    scaler.step(optimizer)
    scaler.update()
    return True, norm

"""DDPM equations and an explicitly separate DDIM sampler."""

import math

import torch


class Diffusion:
    def __init__(self, steps=400, schedule="cosine", device="cpu"):
        # beta_t 是每一步加入的噪声比例；alpha_bar_t 是从第 0 步到 t 的
        # 信号保留比例。先用 float64 累乘，再转 float32，降低建表误差。
        if steps < 2:
            raise ValueError("At least two diffusion steps are required.")
        if schedule == "cosine":
            time = torch.arange(steps + 1, dtype=torch.float64) / steps
            cumulative = torch.cos((time + 0.008) / 1.008 * math.pi / 2) ** 2
            cumulative = cumulative / cumulative[0]
            beta = (1 - cumulative[1:] / cumulative[:-1]).clamp(1e-5, 0.999)
        elif schedule == "linear":
            beta = torch.linspace(1e-4, 0.02, steps, dtype=torch.float64)
        else:
            raise ValueError(f"Unknown schedule: {schedule}")
        alpha = 1 - beta
        alpha_bar = torch.cumprod(alpha, dim=0)
        alpha_bar_previous = torch.cat([torch.ones(1, dtype=torch.float64), alpha_bar[:-1]])
        # q(x_{t-1}|x_t,x_0): exact posterior variance and mean coefficients.
        posterior_variance = beta * (1 - alpha_bar_previous) / (1 - alpha_bar)
        posterior_x0 = beta * alpha_bar_previous.sqrt() / (1 - alpha_bar)     #ppt12,x0part
        posterior_xt = alpha.sqrt() * (1 - alpha_bar_previous) / (1 - alpha_bar)
        self.steps = steps
        for name, value in dict(beta=beta, alpha=alpha, alpha_bar=alpha_bar,
                                posterior_variance=posterior_variance,
                                posterior_x0=posterior_x0, posterior_xt=posterior_xt).items():
            setattr(self, name, value.float().to(device))

    def q_sample(self, x0, t, noise):
        # x0/noise: [B,1,28,28]，t: [B]；新增三个单维度用于按图广播。
        alpha_bar_t = self.alpha_bar[t][:, None, None, None]
        # x_t = sqrt(alpha_bar_t)*x_0 + sqrt(1-alpha_bar_t)*epsilon.
        return alpha_bar_t.sqrt() * x0 + (1 - alpha_bar_t).sqrt() * noise

    def loss(self, predicted_noise, target_noise, t, min_snr_gamma=5.0):
        # 模型预测的是 epsilon，不是干净图片 x0。先逐像素求平方误差，
        # 再对每张图的像素求均值，最后对 batch 求均值。
        # Library alternative retained for teaching:
        # mse_per_pixel = torch.nn.functional.mse_loss(predicted_noise, target_noise, reduction="none")
        squared_error = (predicted_noise.float() - target_noise.float()) ** 2
        mse_per_image = squared_error.flatten(1).mean(dim=1)
        if min_snr_gamma > 0:
            # Min-SNR 只改变时间步的训练权重，不改变加噪过程或采样公式。
            # gamma=0 时所有权重为 1，退回标准的 epsilon MSE。
            alpha_bar_t = self.alpha_bar[t]
            snr = alpha_bar_t / (1 - alpha_bar_t)
            # Epsilon prediction: w_t = min(SNR(t), gamma) / SNR(t).
            weights = torch.minimum(snr, torch.full_like(snr, min_snr_gamma)) / snr.clamp_min(1e-20)
        else:
            weights = torch.ones_like(mse_per_image)
        weighted_mse_per_image = weights * mse_per_image
        loss = weighted_mse_per_image.mean()  # Monte Carlo expectation over data,t,epsilon
        return loss, mse_per_image.mean()


def guided_noise(model, x, t, labels, guidance_scale):
    # CFG: epsilon = epsilon_empty + s*(epsilon_label-epsilon_empty)。
    # s=1 等于普通条件预测；s>1 会强化类别，但过大可能破坏笔画。
    conditional = model(x, t, labels)
    if guidance_scale == 1:
        return conditional
    unconditional = model(x, t, torch.full_like(labels, 10))
    return unconditional + guidance_scale * (conditional - unconditional)


@torch.no_grad()
def sample_batch(model, diffusion, labels, generator, sampler="ddpm", sample_steps=50,
                 guidance_scale=1.5, eta=0.0):
    # 阅读路线 5：从纯噪声 x_T 出发，按时间步倒序去噪。
    # DDPM 必须走完整链；DDIM 可以选择稀疏的时间步。
    model.eval()
    device = labels.device
    x = torch.randn(labels.numel(), 1, 28, 28, device=device, generator=generator)
    if sampler == "ddpm":
        indices = list(reversed(range(diffusion.steps)))
    elif sampler == "ddim":
        if not 2 <= sample_steps <= diffusion.steps:
            raise ValueError("DDIM sample_steps must lie in [2, diffusion.steps].")
        indices = torch.linspace(diffusion.steps - 1, 0, sample_steps).round().long().tolist()
    else:
        raise ValueError(f"Unknown sampler: {sampler}")
    for index, step in enumerate(indices):
        t = torch.full_like(labels, step)
        epsilon = guided_noise(model, x, t, labels, guidance_scale)
        # Check BEFORE clipping x0: clamp can hide Inf predictions as black/white pixels.
        if not torch.isfinite(epsilon).all():
            raise RuntimeError(f"Non-finite predicted noise at {sampler} step {step}; check model weights and guidance.")
        alpha_bar = diffusion.alpha_bar[step]
        # x0_hat = (x_t - sqrt(1-alpha_bar_t)*epsilon_theta) / sqrt(alpha_bar_t).
        x0 = ((x - (1 - alpha_bar).sqrt() * epsilon) / alpha_bar.sqrt()).clamp(-1, 1)
        if sampler == "ddpm":
            # 这里使用 q(x_{t-1}|x_t, x0_hat) 的后验均值和方差。
            mean = diffusion.posterior_x0[step] * x0 + diffusion.posterior_xt[step] * x
            if step > 0:
                noise = torch.randn(x.shape, device=device, generator=generator)
                x = mean + diffusion.posterior_variance[step].sqrt() * noise
            else:
                x = mean  # t=0: no extra noise
        else:
            # DDIM 直接跨到 previous_step；eta=0 为确定性更新。
            previous_step = indices[index + 1] if index + 1 < len(indices) else -1
            previous_alpha_bar = diffusion.alpha_bar[previous_step] if previous_step >= 0 else x.new_tensor(1.0)
            # Recompute epsilon after clipping x0 so the DDIM decomposition stays consistent.
            epsilon = (x - alpha_bar.sqrt() * x0) / (1 - alpha_bar).sqrt() #line86 clamp
            sigma = eta * ((1 - previous_alpha_bar) / (1 - alpha_bar)
                           * (1 - alpha_bar / previous_alpha_bar)).clamp_min(0).sqrt() #extended ppt page 3
            direction = (1 - previous_alpha_bar - sigma ** 2).clamp_min(0).sqrt() * epsilon
            x = previous_alpha_bar.sqrt() * x0 + direction
            if eta > 0 and previous_step >= 0:
                x = x + sigma * torch.randn(x.shape, device=device, generator=generator)
    if not torch.isfinite(x).all():
        raise RuntimeError(f"Non-finite {sampler} sample; refusing to save an invalid image.")
    return ((x.clamp(-1, 1) + 1) / 2).float()


@torch.no_grad()
def generate(model, diffusion, device, digits, samples_per_digit, batch_size, seed,
             sampler="ddpm", sample_steps=50, guidance_scale=1.5, eta=0.0):
    if samples_per_digit < 1 or batch_size < 1 or not digits or any(d < 0 or d > 9 for d in digits):
        raise ValueError("Use digits 0-9 and positive sample counts/batch size.")
    if not 0 <= guidance_scale < float("inf") or not 0 <= eta <= 1:
        raise ValueError("guidance_scale must be nonnegative; DDIM eta must lie in [0,1].")
    generator = torch.Generator(device=device).manual_seed(seed)
    labels = torch.tensor(digits, device=device).repeat_interleave(samples_per_digit)
    images = []
    for batch_labels in labels.split(batch_size):
        images.append(sample_batch(model, diffusion, batch_labels, generator, sampler,
                                   sample_steps, guidance_scale, eta))
    return torch.cat(images), labels


@torch.no_grad()
def update_ema(ema_model, model, decay, step):
    decay = min(decay, (1 + step) / (10 + step))
    for ema_parameter, parameter in zip(ema_model.parameters(), model.parameters()):
        ema_parameter.mul_(decay).add_(parameter, alpha=1 - decay)
    for ema_buffer, buffer in zip(ema_model.buffers(), model.buffers()):
        ema_buffer.copy_(buffer)


if __name__ == "__main__":
    print("ddpm.py 提供扩散公式和采样函数，不是训练入口。")
    print("请运行 scripts/train_mnist_ddpm.py 训练，或运行 scripts/sample_mnist_ddpm.py 从 checkpoint 采样。")

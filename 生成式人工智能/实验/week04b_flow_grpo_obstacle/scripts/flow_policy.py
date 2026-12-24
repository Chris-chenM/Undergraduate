"""Conditional FM and a marginal-preserving SDE family, with explicit densities."""

import math

import torch
from torch import nn


class TrajectoryFlow(nn.Module):
    def __init__(self, hidden=128, latent_dim=8, condition_dim=7, map_width=1., map_height=1.):
        super().__init__()
        self.hidden = hidden
        self.latent_dim = latent_dim
        self.condition_dim = condition_dim
        scales = [map_width, map_height, map_width, map_height]
        scales += [map_width, map_height, min(map_width, map_height)] * ((condition_dim - 4) // 3)
        self.register_buffer("condition_scale", torch.tensor(scales), persistent=False)
        self.register_buffer("frequencies", 2.0 ** torch.arange(8) * math.pi)#[8]
        self.net = nn.Sequential(
            nn.Linear(latent_dim + condition_dim + 16, hidden), nn.SiLU(),
            nn.Linear(hidden, hidden), nn.SiLU(),
            nn.Linear(hidden, hidden), nn.SiLU(), nn.Linear(hidden, latent_dim),
        )

    def forward(self, z, t, scenes):#z [B,16]
        angle = t.reshape(-1, 1) * self.frequencies[None, :]#[B,1]*[1,8]-->[B,8]
        time_features = torch.cat([angle.sin(), angle.cos()], dim=-1)#8+8=16  [B,16]
        condition = 2 * scenes / self.condition_scale - 1#[B,16]
        return self.net(torch.cat([z, condition, time_features], dim=-1))


def fm_loss(model, data, scenes):
    noise = torch.randn_like(data)#[B,16]
    t = torch.rand(len(data), device=data.device)
    z_t = (1 - t[:, None]) * noise + t[:, None] * data
    target_velocity = data - noise
    predicted_velocity = model(z_t, t, scenes)
    # L_FM = E[ ||v_theta(z_t,t,c) - (z_data - epsilon)||^2 / D ].
    return (predicted_velocity - target_velocity).square().mean()


def gaussian_log_prob(value, mean, variance):
    # JOINT log density: sum dimensions, never mean them inside the PPO ratio.
    return -0.5 * (((value - mean).square() / variance)
                   + torch.log(2 * math.pi * variance)).sum(dim=-1)


def gaussian_kl(mean, reference_mean, variance):
    # Same fixed covariance: KL(N(mu,V) || N(mu_ref,V)).
    return ((mean - reference_mean).square() / (2 * variance)).sum(dim=-1)


def sde_transition(model, z, t, scenes, dt, noise_level):
    """Time s increases from noise (0) to data (1), opposite to paper's t.

    score_s = -(z_s - s*v_s)/(1-s).
    Choose g(s)^2 = a^2*(1-s), so g^2*score/2 has NO endpoint singularity.
    This bounded schedule is in the paper's ODE-to-SDE family, but is NOT its
    SD3-specific schedule. Continuous marginals agree for the exact FM field;
    a finite Euler-Maruyama discretization only approximates that property.
    """
    if noise_level <= 0:
        raise ValueError("A positive noise level is required for GRPO densities.")
    velocity = model(z, t, scenes)
    a_squared = noise_level ** 2
    drift = velocity - 0.5 * a_squared * (z - t[:, None] * velocity)
    mean = z + dt * drift
    variance = a_squared * (1 - t[:, None]) * dt
    if not torch.all(variance > 0):
        raise ValueError("SDE transitions must start at s < 1 and have dt > 0.")
    return mean, variance


@torch.no_grad()
def sample_paths(model, scenes, steps=40, sampler="ode", noise_level=0.7,
                 generator=None, keep_history=False):
    if steps < 1:
        raise ValueError("steps must be positive")
    z = torch.randn(len(scenes), model.latent_dim, device=scenes.device, generator=generator)
    history = [z.clone()] if keep_history else None
    dt = 1 / steps
    for i in range(steps):
        t = torch.full((len(z),), i / steps, device=z.device)
        if sampler == "ode":
            # Heun; two vector-field evaluations per step.
            v0 = model(z, t, scenes)
            predicted = z + dt * v0
            v1 = model(predicted, t + dt, scenes)
            z = z + 0.5 * dt * (v0 + v1)
        elif sampler == "sde":
            mean, variance = sde_transition(model, z, t, scenes, dt, noise_level)
            epsilon = torch.randn(z.shape, device=z.device, generator=generator)
            z = mean + variance.sqrt() * epsilon
        else:
            raise ValueError(f"Unknown sampler: {sampler}")
        if keep_history:
            history.append(z.clone())
    if not torch.isfinite(z).all():
        raise FloatingPointError("Non-finite generated coefficients.")
    return (z, torch.stack(history)) if keep_history else z


@torch.no_grad()
def collect_rollout(model, scenes, steps, noise_level, generator=None):
    z = torch.randn(len(scenes), model.latent_dim, device=scenes.device, generator=generator)#[B,16]
    states, actions, log_probs = [], [], []
    dt = 1 / steps
    for i in range(steps):
        t = torch.full((len(z),), i / steps, device=z.device)
        mean, variance = sde_transition(model, z, t, scenes, dt, noise_level)
        action = mean + variance.sqrt() * torch.randn(z.shape, device=z.device, generator=generator)
        states.append(z)
        actions.append(action)
        log_probs.append(gaussian_log_prob(action, mean, variance))
        z = action
    return {"states": torch.stack(states, dim=1),#[b,steps,latent_dim]
            "actions": torch.stack(actions, dim=1),#[b,steps,latent_dim]
            "old_log_probs": torch.stack(log_probs, dim=1), "final": z}#[b,steps]


def group_advantages(rewards):
    # Input shape: [number of conditions, group size]. Equal rewards -> zero.
    centered = rewards - rewards.mean(dim=1, keepdim=True)#[number of conditions, 1]
    return centered / rewards.std(dim=1, keepdim=True, unbiased=False).clamp_min(1e-6)


def clipped_grpo_loss(new_log_prob, old_log_prob, advantages, kl, clip=0.2, beta=0.02):
    ratio = (new_log_prob - old_log_prob).exp()
    surrogate = torch.minimum(ratio * advantages,
                              ratio.clamp(1 - clip, 1 + clip) * advantages)
    loss = -surrogate.mean() + beta * kl.mean()
    return loss, ratio

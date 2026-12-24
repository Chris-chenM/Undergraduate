"""Smooth paths in either the original single-circle task or a longer slalom."""

from dataclasses import asdict, dataclass
import math

import torch


@dataclass
class TaskConfig:
    modes: int = 4
    intermediate_points: int = 32
    robot_radius: float = 0.015
    target_clearance: float = 0.070
    reward_buffer: float = 0.015
    scene_type: str = "single"
    obstacle_count: int = 1
    map_width: float = 1.0
    map_height: float = 1.0

    @classmethod
    def multi_obstacle(cls, target_clearance=0.070):
        return cls(modes=8, intermediate_points=96, robot_radius=0.025,
                   target_clearance=target_clearance, scene_type="multi",
                   obstacle_count=4, map_width=3.6, map_height=1.8)

    @property
    def latent_dim(self):
        return 2 * self.modes

    @property
    def condition_dim(self):
        return 4 + 3 * self.obstacle_count

    def to_dict(self):
        return asdict(self)


def make_scenes(count, seed, device="cpu", config=None):
    """Columns: Sx, Sy, Gx, Gy, then (cx, cy, r) for EVERY circle.

    Omitting config intentionally preserves the original single-circle API.
    """
    config = config or TaskConfig()
    generator = torch.Generator(device="cpu").manual_seed(seed)
    if config.scene_type == "multi":
        if config.obstacle_count != 4:
            raise ValueError("The multi preset contains four alternating circles.")
        u = torch.rand(count, 16, generator=generator)
        start_y = 0.86 + 0.08 * u[:, 0]
        goal_y = 0.86 + 0.08 * u[:, 1]
        phase = torch.where(u[:, 2] < .5, -1., 1.)
        fractions = torch.tensor([.125, .375, .625, .875])
        radii = torch.tensor([.35, .23, .30, .16]) + .035 * (u[:, 3:7] - .5)
        center_x = .12 + 3.36 * fractions + .04 * (u[:, 7:11] - .5)
        fraction = (center_x - .12) / 3.36
        straight_y = start_y[:, None] + fraction * (goal_y - start_y)[:, None]
        sides = phase[:, None] * torch.tensor([1., -1., 1., -1.])
        center_y = straight_y + sides * (radii - .065) + .015 * (u[:, 11:15] - .5)
        obstacles = torch.stack([center_x, center_y, radii], dim=-1).flatten(1)
        endpoints = torch.stack([torch.full_like(start_y, .12), start_y,
                                 torch.full_like(start_y, 3.48), goal_y], dim=-1)
        return torch.cat([endpoints, obstacles], dim=-1).to(device)
    if config.scene_type != "single":
        raise ValueError(f"Unknown scene type: {config.scene_type}")
    # Original construction is retained so old checkpoints see the same scenes.
    u = torch.rand(count, 5, generator=generator)
    start_y = 0.46 + 0.08 * u[:, 0]
    goal_y = 0.46 + 0.08 * u[:, 1]
    return torch.stack([
        torch.full_like(start_y, 0.08), start_y,
        torch.full_like(start_y, 0.92), goal_y,
        0.45 + 0.10 * u[:, 2],
        0.5 * (start_y + goal_y) + 0.05 * (u[:, 3] - 0.5),
        0.12 + 0.04 * u[:, 4],
    ], dim=-1).to(device)


def coefficient_scales(config, device, dtype):
    if config.scene_type == "multi" and config.modes == 8:
        return torch.tensor([[.040, .025, .016, .012, .008, .006, .004, .003],
                             [.080, .080, .060, .280, .040, .025, .018, .012]],
                            device=device, dtype=dtype)
    if config.modes != 4:
        raise ValueError("This demo uses four sine modes per coordinate (8 coefficients).")
    return torch.tensor([[0.035, 0.012, 0.006, 0.003],
                         [0.260, 0.035, 0.015, 0.007]], device=device, dtype=dtype)


def decode_paths(z, scenes, config):
    """Generate smooth basis coefficients, not an image or a guaranteed-safe path."""
    u = torch.linspace(0, 1, config.intermediate_points + 2, device=z.device, dtype=z.dtype)
    modes = torch.arange(1, config.modes + 1, device=z.device, dtype=z.dtype)
    basis = torch.sin(math.pi * u[:, None] * modes[None, :])
    coefficients = z.reshape(-1, 2, config.modes)
    coefficients = coefficients * coefficient_scales(config, z.device, z.dtype)
    offsets = torch.einsum("bcm,nm->bnc", coefficients, basis)
    start, goal = scenes[:, :2], scenes[:, 2:4]
    path = (1 - u[None, :, None]) * start[:, None, :] + u[None, :, None] * goal[:, None, :]
    path = path + offsets
    # Enforce the two endpoint equalities, not obstacle constraints.
    path[:, 0] = start
    path[:, -1] = goal
    return path


def path_metrics(paths, scenes, config):
    """Exact segment-circle distance for the EXECUTED POLYLINE, not point checks."""
    a, b = paths[:, :-1], paths[:, 1:]
    segment = b - a
    obstacles = scenes[:, 4:].reshape(len(scenes), -1, 3)
    center = obstacles[:, None, :, :2]
    # Shapes [batch, segment, obstacle, xy]: check every segment against every circle.
    delta = segment[:, :, None, :]
    projection = ((center - a[:, :, None, :]) * delta).sum(-1) / delta.square().sum(-1).clamp_min(1e-12)
    closest = a[:, :, None, :] + projection.clamp(0, 1)[..., None] * delta
    per_obstacle_clearance = ((closest - center).norm(dim=-1).amin(dim=1)
                              - obstacles[:, :, 2] - config.robot_radius)
    obstacle_clearance = per_obstacle_clearance.amin(dim=-1)
    bounds = paths.new_tensor([config.map_width, config.map_height])
    boundary_clearance = torch.minimum(paths, bounds - paths).amin(dim=(1, 2)) - config.robot_radius
    # The requested extra margin is to the obstacle. Walls only require that
    # the footprint stays inside, including the task's fixed endpoint x values.
    clearance = obstacle_clearance
    length = segment.norm(dim=-1).sum(-1)
    direct_length = (scenes[:, 2:4] - scenes[:, :2]).norm(dim=-1)
    left, right = segment[:, :-1], segment[:, 1:]
    cross = left[..., 0] * right[..., 1] - left[..., 1] * right[..., 0]
    dot = (left * right).sum(-1)
    turning = torch.atan2(cross.abs(), dot + 1e-12).sum(-1) / math.pi
    feasible = (clearance >= 0) & (boundary_clearance >= 0)
    task_success = feasible & (clearance >= config.target_clearance)
    index = (paths[:, :, None, 0] - obstacles[:, None, :, 0]).abs().argmin(dim=1)
    y_at_obstacle = paths[:, :, 1].gather(1, index)
    upper_at_obstacle = y_at_obstacle > obstacles[:, :, 1]
    bits = 2 ** torch.arange(obstacles.shape[1], device=paths.device)
    route_id = (upper_at_obstacle.long() * bits).sum(dim=1)
    return {
        "clearance": clearance, "obstacle_clearance": obstacle_clearance,
        "boundary_clearance": boundary_clearance, "length": length,
        "length_ratio": length / direct_length.clamp_min(1e-6),
        "turning": turning, "feasible": feasible, "task_success": task_success,
        "upper_route": upper_at_obstacle[:, 0], "route_id": route_id,
    }


def path_reward(metrics, config):
    """Feasibility first; saturating margin reward then efficiency and smoothness."""
    reward_target = config.target_clearance + config.reward_buffer
    margin_score = (metrics["clearance"] / reward_target).clamp(0, 1)
    efficiency_cost = (metrics["length_ratio"] - 1).clamp_min(0)
    valid_reward = 2 + 4 * margin_score - efficiency_cost - 0.05 * metrics["turning"]
    penetration = -torch.minimum(metrics["clearance"], metrics["boundary_clearance"])
    invalid_reward = -4 - 20 * penetration.clamp_min(0)
    return torch.where(metrics["feasible"], valid_reward, invalid_reward)


@torch.no_grad()
def score_latents(z, scenes, config):
    paths = decode_paths(z, scenes, config)
    metrics = path_metrics(paths, scenes, config)
    metrics["reward"] = path_reward(metrics, config)
    return paths, metrics


@torch.no_grad()
def make_demonstrations(scenes, samples_per_scene, config, seed=19):
    """Rejection-sampled feasible detours, without optimizing the NEW margin target.

    These are analytic synthetic demonstrations, not claimed to be optimal plans.
    Both route families and a broad range of positive clearances are included.
    """
    if config.scene_type == "multi":
        return make_multi_demonstrations(scenes, samples_per_scene, config, seed)
    generator = torch.Generator(device=scenes.device).manual_seed(seed)
    repeated = scenes.repeat_interleave(samples_per_scene, dim=0)
    z = torch.zeros(len(repeated), 8, device=scenes.device)
    pending = torch.arange(len(z), device=z.device)
    for _ in range(200):
        if not len(pending):
            break
        c = repeated[pending]
        candidate = 0.45 * torch.randn(len(c), 8, device=z.device, generator=generator)
        sign = torch.where(torch.rand(len(c), device=z.device, generator=generator) < 0.5, -1., 1.)
        # Data contain collision-free routes, not routes optimized for target_clearance.
        margin = 0.020 + 0.145 * torch.rand(len(c), device=z.device, generator=generator)
        fraction = (c[:, 4] - c[:, 0]) / (c[:, 2] - c[:, 0])
        straight_y = c[:, 1] + fraction * (c[:, 3] - c[:, 1])
        amplitude = (c[:, 6] + config.robot_radius + margin
                     + sign * (c[:, 5] - straight_y)) / torch.sin(math.pi * fraction)
        candidate[:, 4] = sign * amplitude / 0.260
        _, metrics = score_latents(candidate, c, config)
        accepted = metrics["feasible"] & (metrics["clearance"] >= 0.012)
        z[pending[accepted]] = candidate[accepted]
        pending = pending[~accepted]
    if len(pending):
        raise RuntimeError("Could not construct enough feasible demonstrations.")
    return z, repeated


@torch.no_grad()
def make_multi_demonstrations(scenes, samples_per_scene, config, seed):
    """A family of slalom demonstrations; not arbitrary-map optimal planning.

    The fourth sine mode supplies two full turns. Other coefficients vary the
    approach angles, individual gaps and small horizontal offsets. Rejection
    checks ALL four obstacles, but never optimizes the later target margin.
    """
    generator = torch.Generator(device=scenes.device).manual_seed(seed)
    repeated = scenes.repeat_interleave(samples_per_scene, dim=0)
    z = torch.zeros(len(repeated), config.latent_dim, device=scenes.device)
    pending = torch.arange(len(z), device=z.device)
    for _ in range(300):
        if not len(pending):
            break
        c = repeated[pending]
        candidate = .35 * torch.randn(len(c), config.latent_dim, device=z.device, generator=generator)
        first_fraction = (c[:, 4] - c[:, 0]) / (c[:, 2] - c[:, 0])
        first_straight_y = c[:, 1] + first_fraction * (c[:, 3] - c[:, 1])
        phase = torch.where(c[:, 5] > first_straight_y, 1., -1.)
        amplitude = .08 + .30 * torch.rand(len(c), device=z.device, generator=generator)
        candidate[:, config.modes + 3] = -phase * amplitude / .280
        _, metrics = score_latents(candidate, c, config)
        accepted = metrics["feasible"] & (metrics["clearance"] >= .012)
        z[pending[accepted]] = candidate[accepted]
        pending = pending[~accepted]
    if len(pending):
        raise RuntimeError("Could not construct feasible multi-obstacle demonstrations.")
    return z, repeated

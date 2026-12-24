"""A real classical baseline using NetworkX A*, not another neural policy."""

import time

import networkx as nx
import numpy as np
import torch

from trajectory_task import path_metrics, path_reward


def safe_segments(a, b, scene, inflated_radius, boundary, bounds=(1., 1.)):
    obstacles = scene[4:].reshape(-1, 3)#[4,3]
    delta = b - a#[E,2]
    centers = obstacles[None, :, :2]#[4,3] -> [1,4,2]
    t = ((centers - a[:, None]) * delta[:, None]).sum(-1) / np.maximum((delta * delta).sum(-1)[:, None], 1e-12)
    nearest = a[:, None] + np.clip(t, 0, 1)[..., None] * delta[:, None]#[E,4,2]
    clear = (np.linalg.norm(nearest - centers, axis=-1) >= inflated_radius).all(-1)#[E]
    upper = np.asarray(bounds) - boundary#[2] [3.6-0.002-0.025, 1.8-0.002-0.025] = [3.573, 1.773]
    inside = ((a >= boundary) & (a <= upper)
              & (b >= boundary) & (b <= upper)).all(-1)
    return clear & inside #[E]


def grid_astar(scene, config, resolution=51):
    """A* on an 8-connected grid; exact segment checks and safe shortcutting."""
    scene = np.asarray(scene, dtype=np.float64)
    boundary = config.robot_radius + 0.002
    bounds = (config.map_width, config.map_height)
    nx_points = int(np.ceil(resolution * config.map_width / config.map_height))
    ny_points = resolution#[102, 51]
    x_axis = np.linspace(boundary, config.map_width - boundary, nx_points)
    y_axis = np.linspace(boundary, config.map_height - boundary, ny_points)
    xx, yy = np.meshgrid(x_axis, y_axis)#[51,102]
    positions = np.stack([xx.ravel(), yy.ravel()], axis=-1)#[5202,2]
    positions = np.concatenate([positions, scene[None, :2], scene[None, 2:4]])#[5204,2]
    start, goal = len(positions) - 2, len(positions) - 1#(5202, 5203)
    ids = np.arange(nx_points * ny_points).reshape(ny_points, nx_points)
    edges = []
    for dy, dx in [(0, 1), (1, 0), (1, 1), (1, -1)]:
        y0, y1 = max(0, -dy), ny_points - max(0, dy)
        x0, x1 = max(0, -dx), nx_points - max(0, dx)
        edges.append(np.stack([ids[y0:y1, x0:x1].ravel(),
                               ids[y0 + dy:y1 + dy, x0 + dx:x1 + dx].ravel()], -1))
    for endpoint in [start, goal]:
        nearest = np.argsort(np.linalg.norm(positions[:-2] - positions[endpoint], axis=1))[:12]
        edges.append(np.stack([np.full(len(nearest), endpoint), nearest], -1))
    edges = np.concatenate(edges)
    radius = scene[4:].reshape(-1, 3)[:, 2] + config.robot_radius + config.target_clearance + config.reward_buffer
    valid = safe_segments(positions[edges[:, 0]], positions[edges[:, 1]], scene, radius, boundary, bounds)
    edges = edges[valid]
    weights = np.linalg.norm(positions[edges[:, 0]] - positions[edges[:, 1]], axis=-1)
    graph = nx.Graph()
    graph.add_nodes_from([start, goal])
    graph.add_weighted_edges_from((int(i), int(j), float(w)) for (i, j), w in zip(edges, weights))
    route = nx.astar_path(graph, start, goal,
                          heuristic=lambda a, b: float(np.linalg.norm(positions[a] - positions[b])))
    path = positions[route]
    # Remove grid zigzags only when the entire shortcut segment is collision-free.
    simplified = [path[0]]
    i = 0
    while i < len(path) - 1:
        candidates = path[i + 1:]
        possible = safe_segments(np.broadcast_to(path[i], candidates.shape), candidates,
                                 scene, radius, boundary, bounds)
        j = i + 1 + np.flatnonzero(possible)[-1]
        simplified.append(path[j])
        i = j
    return np.asarray(simplified, dtype=np.float32)


def evaluate_planner(scenes, config):
    metrics_list, paths = [], []
    begin = time.perf_counter()
    for scene in scenes.cpu():
        try:
            path = torch.from_numpy(grid_astar(scene.numpy(), config))
        except (nx.NetworkXNoPath, nx.NodeNotFound) as error:
            raise RuntimeError("The fixed teaching scene unexpectedly has no A* solution.") from error
        metrics = path_metrics(path[None], scene[None], config)
        metrics["reward"] = path_reward(metrics, config)
        paths.append(path.numpy())
        metrics_list.append(metrics)
    duration = time.perf_counter() - begin
    combined = {key: torch.cat([m[key] for m in metrics_list]).reshape(len(scenes), 1)
                for key in metrics_list[0]}
    return combined, paths, duration

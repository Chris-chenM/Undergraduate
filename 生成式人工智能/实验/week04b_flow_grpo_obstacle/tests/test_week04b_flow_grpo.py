import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from demo_utils import best_of_indices
from flow_policy import TrajectoryFlow, group_advantages, gaussian_kl
from planner import evaluate_planner
from run_demo import load_model
from trajectory_task import (TaskConfig, decode_paths, make_demonstrations,
                             make_scenes, path_metrics, score_latents)


class ObstacleTests(unittest.TestCase):
    def setUp(self):
        self.cfg = TaskConfig.multi_obstacle()
        self.scenes = make_scenes(3, 107, config=self.cfg)

    def test_endpoints(self):
        paths = decode_paths(torch.ones(3, 16), self.scenes, self.cfg)
        self.assertEqual(paths.shape, (3, 98, 2))
        self.assertTrue(torch.equal(paths[:, [0, -1]].flatten(1), self.scenes[:, :4]))

    def test_segment_crosses_third_circle(self):
        scene = self.scenes[:1]
        path = scene[:, None, 10:12] + torch.tensor([[-.4, 0.], [.4, 0.]])
        result = path_metrics(path, scene, self.cfg)
        self.assertFalse(result["feasible"].item())
        self.assertAlmostEqual(result["clearance"].item(),
                               -scene[0, 12].item() - self.cfg.robot_radius, places=5)

    def test_wall_and_robot_radius(self):
        path = torch.tensor([[[.1, 1.78], [.2, 1.78]]])
        result = path_metrics(path, self.scenes[:1], self.cfg)
        self.assertGreater(result["clearance"].item(), .07)
        self.assertFalse(result["task_success"].item())

    def test_obstacle_order(self):
        swapped = self.scenes.clone()
        swapped[:, 4:] = self.scenes[:, 4:].reshape(3, 4, 3).flip(1).flatten(1)
        paths = decode_paths(torch.zeros(3, 16), self.scenes, self.cfg)
        a, b = [path_metrics(paths, s, self.cfg) for s in (self.scenes, swapped)]
        torch.testing.assert_close(a["clearance"], b["clearance"])

    def test_slalom_demonstrations(self):
        z, conditions = make_demonstrations(self.scenes, 4, self.cfg)
        _, metrics = score_latents(z, conditions, self.cfg)
        self.assertEqual(z.shape, (12, 16))
        self.assertTrue(metrics["feasible"].all())
        self.assertTrue(set(metrics["route_id"].tolist()) <= {5, 10})

    def test_astar_margin(self):
        metrics, _, _ = evaluate_planner(self.scenes, self.cfg)
        self.assertTrue(metrics["task_success"].all())

    def test_group_normalization(self):
        a = group_advantages(torch.tensor([[3., 3.], [2., 8.]]))
        torch.testing.assert_close(a, torch.tensor([[0., 0.], [-1., 1.]]))

    def test_joint_kl(self):
        x = torch.ones(2, 16)
        torch.testing.assert_close(gaussian_kl(x, x * 0, x), torch.full((2,), 8.))

    def test_disjoint_candidate_groups(self):
        rewards = torch.tensor([[1., 2., 4., 3.]])
        self.assertEqual(best_of_indices(rewards, 2).tolist(), [[1, 2]])
        with self.assertRaises(ValueError):
            best_of_indices(rewards, 3)

    def test_legacy_checkpoint_defaults(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "legacy.pt"
            torch.save(dict(task_config={"modes": 4}, hidden=128,
                            model=TrajectoryFlow().state_dict()), path)
            model, cfg, _ = load_model(path, "cpu")
        self.assertEqual(cfg, TaskConfig())
        self.assertEqual(model(torch.zeros(2, 8), torch.zeros(2),
                               make_scenes(2, 7)).shape, (2, 8))

# Held-Out Comparison

Parameters: 86,608; selected GRPO iteration: 800.

| Method | Feasible | New Margin Success | Reward | Candidates/Output |
|---|---:|---:|---:|---:|
| FM ode best-of-1 | 96.46% | 72.02% | 4.811 | 1 |
| FM ode best-of-16 | 100.00% | 100.00% | 5.738 | 16 |
| FM+GRPO ode best-of-1 | 100.00% | 99.98% | 5.758 | 1 |
| FM+GRPO ode best-of-16 | 100.00% | 100.00% | 5.777 | 16 |
| FM sde best-of-1 | 96.90% | 73.29% | 4.870 | 1 |
| FM sde best-of-16 | 100.00% | 100.00% | 5.736 | 16 |
| FM+GRPO sde best-of-1 | 100.00% | 99.61% | 5.742 | 1 |
| FM+GRPO sde best-of-16 | 100.00% | 100.00% | 5.788 | 16 |
| Grid A* + safe shortcut (margin-aware) | 100.00% | 100.00% | 5.884 | 1 |

The test set is never used to select checkpoints. Best-of-N consumes N candidates per output.
A* is a real NetworkX grid search with the requested obstacle inflation, not a learned generator.
GRPO is not a safety guarantee; inspect feasibility, route balance and timing as well as reward.

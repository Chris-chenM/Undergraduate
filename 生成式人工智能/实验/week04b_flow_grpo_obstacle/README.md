# 条件 FM → Flow-GRPO：多障碍长路径 Demo（v2）

**当前默认已升级为 4 个大小不同的障碍物、3.6×1.8 长地图，以及连续 S 形绕行路径。**

新版本的完整参数、采样命令、旧权重兼容性与限制请先读 [MULTI_OBSTACLE_GUIDE.md](MULTI_OBSTACLE_GUIDE.md)。

本机运行见 [LOCAL_VSCODE_DEBUG.md](LOCAL_VSCODE_DEBUG.md)。[本次 CUDA 实验报告](实验报告.md) 包含训练结果、轨迹对比与复现命令。

```bash
cd /root/autodl-tmp/Flow/week04b_flow_grpo_obstacle
pip install -r requirements_autodl.txt
python scripts/run_demo.py --task multi --device cuda --outdir outputs/multi_seed7
python scripts/sample_trajectories.py --checkpoint outputs/multi_seed7/grpo_best.pt --device cuda --animate --outdir outputs/multi_seed7/samples
```

新默认模型为 86,608 参数，16 维曲线系数，96 个中间点加起终点。旧模型仍为 38,152 参数，原始 checkpoint 可直接采样；不能把旧单障碍权重拿来生成多障碍路径，需要重新训练新任务。默认输出目录已经分开，也会阻止把不同任务的 checkpoint 写进同一目录。

## 原始单障碍模式参考（v1，保留）

**以下尺寸、默认参数及实测说明均针对 `--task single`，不适用于当前默认的多障碍模式。**

这是第 4 周 FM 之后的独立选修案例，不修改任何已有周课程的代码。

**主题不是“FM 不会避障，GRPO 才会”，而是“从模仿可行路径，到按照新的任务评分优化生成分布”。**

## 1. 实验设定

- 输入条件：起点、终点、一个圆形障碍物的位置与半径。
- 生成对象：整条二维路径，不是图像，也不是逐时刻控制动作。
- 表示：模型预测 8 个正弦基系数，解码成 32 个中间路点，加上固定起终点，共 34 个点。模型不是直接输出之前讨论的 64 维自由路点向量。
- 场景范围：单位正方形、单个静态圆障碍、左右端点的 x 坐标固定。它不是任意地图的通用规划器。
- 有限尺寸物体：半径 `0.015`，碰撞检测会膨胀障碍物并检查所有完整线段，不能只检查路点。

**阶段 A：CFM 预训练。** 用解析构造、经过完整线段检测的可行示范训练。示范包含上下两种绕行方式和不同安全间距，并非最优路径。

**阶段 B：GRPO 后训练。** 不提供新的“最优路径”标签，只评价模型生成的路径。新要求是在不碰撞、不越界的前提下，额外保留 `0.070` 的障碍物净空，然后尽量缩短路径、减少转折。奖励在 `0.085` 净空处饱和，留出 `0.015` 的缓冲。

注意：净空指物体表面与障碍物表面的间距，已经扣除物体半径。墙边只要求物体不越界；额外 `0.070` 的净空要求针对圆障碍，而非地图边界。

这个设置适合观察 GRPO 的**单次采样可靠性**提升。它不会保证 GRPO 在路径长度、覆盖范围、总计算成本等每一项上都更好。

## 2. AutoDL 一键运行

在 AutoDL 已安装 CUDA 版 PyTorch 的环境中：

```bash
cd /root/autodl-tmp/Flow/week04b_flow_grpo_obstacle
pip install -r requirements_autodl.txt
python scripts/run_demo.py --task single --device cuda --outdir outputs/seed7
```

无需下载任何训练数据或预训练权重。默认 FP32，没有 AMP 和 ODE 求解器依赖。网络只有 **38,152 个可训练参数**，模型较小，CPU 也能运行；这种规模下 GPU 未必更快。

```bash
python scripts/run_demo.py --task single --device cpu --outdir outputs/cpu_seed7
```

默认推荐参数：

| 参数 | 数值 | 含义 |
|---|---:|---|
| `--fm-steps` | 4000 | FM 预训练更新次数 |
| `--fm-batch` | 512 | FM 批大小 |
| `--hidden` | 128 | MLP 隐藏宽度 |
| `--grpo-steps` | 500 | 在线采样与更新的轮数 |
| `--contexts-per-batch` | 16 | 每轮使用的场景数 |
| `--group-size` | 16 | 每个场景的候选路径数 G |
| `--rollout-steps` | 12 | 训练时的 SDE 生成步数 |
| `--eval-steps` | 40 | 测试时的生成步数 |
| `--grpo-lr` | 0.0001 | GRPO 学习率 |
| `--beta` | 0.02 | 对冻结 FM 参考策略的 KL 权重 |
| `--noise-level` | 0.7 | SDE 噪声强度 |
| `--best-of` | 16 | 展示的最大候选筛选预算 N |

`group-size`、`best-of` 和路径路点数是三个不同概念。G 用于训练时的组内优势，N 用于测试时的筛选预算。

## 3. 分阶段运行

以下命令使用同一个输出目录和种子。第一步不重复运行，就不会重新训练 FM。

```bash
python scripts/run_demo.py --task single --stage pretrain --device cuda --seed 7 --outdir outputs/seed7
python scripts/run_demo.py --task single --stage grpo --device cuda --seed 7 --outdir outputs/seed7
python scripts/run_demo.py --task single --stage evaluate --device cuda --seed 7 --outdir outputs/seed7
```

后两个阶段从 checkpoint 读取模型结构和任务设置。任务净空、示范规模等参数建议在 `--stage all` 时统一设置。`grpo_last.pt` 是最终模型权重，不是包含优化器与随机数状态的断点恢复包。

相同输出目录会更新本 Demo 的同名产物；不同实验请使用不同 `--outdir`。

## 4. 独立采样与两种动画

```bash
python scripts/sample_trajectories.py --checkpoint outputs/seed7/grpo_best.pt --device cuda --sampler ode --count 32 --scenes 4 --animate --outdir outputs/seed7/grpo_samples
python scripts/sample_trajectories.py --checkpoint outputs/seed7/fm.pt --device cuda --sampler ode --count 32 --scenes 4 --animate --outdir outputs/seed7/fm_samples
```

使用相同采样种子可进行配对观察。增加 `--sampler sde` 可查看训练时使用的随机采样器。

- `samples.png`：所有原始候选路径，没有筛选，也没有避障投影。
- `generation_sample0.gif`：**整条路径**随 FM 生成时间变化；中间状态不必满足约束。
- `playback_sample0.gif`：沿最终路径移动的圆点，只是几何回放，不是动力学仿真。
- 动画固定取原始第 0 个样本，不按奖励挑选；失败样本也会如实标注。
- `samples.npz`：坐标、系数、生成历史以及每条路径的评分。

## 5. 对比与评估

评估同时保留下列方法：

1. FM 单次采样。
2. FM best-of-N 候选筛选，N = 1、2、4、8、16。
3. FM + GRPO 单次采样，以及相同 N 下的候选筛选。
4. 传统基线：**NetworkX A\***、51×51 八连通网格、按新间距膨胀障碍物、完整线段安全捷径简化。它不使用神经网络。

每个测试场景默认各生成 64 个候选。单次采样指标使用全部原始样本估计，不做事后挑选；best-of-N 则把同一个池分为不重叠的 N 个一组，按同一奖励选择。不是只用 N=16 来放大对比，完整预算曲线也会保存。

ODE 用 Heun，每步两次网络调用；SDE 每步一次。只比较**同采样器、同预算**的模型。训练使用 12 步，评估使用 40 步，属于生成步数缩减，不改变执行路径的路点数。

数据与选择规则：

- 训练：512 个场景，每场景 48 条示范；GRPO 也只使用训练场景。
- 验证：32 个独立种子的场景，选择 GRPO checkpoint。
- 测试：64 个另一个种子的场景，只在最后评估，不参与 checkpoint 选择。
- 选择分数：`validation_success + 0.1 * validation_feasible + 0.02 * validation_reward`。
- 可视化固定展示测试集前 4 个场景，不按 GRPO 改进幅度筛选场景。

主要文件在 `evaluation/`：

| 文件 | 内容 |
|---|---|
| `comparison.md / csv / json` | 无碰撞率、新净空成功率、奖励、长度、转折、时间与候选预算 |
| `paths_ode.png / paths_sde.png` | 原始路径、筛选路径和 A* 路径的并排比较 |
| `distributions_*.png` | 净空、可行路径长度比和奖励的分布 |
| `budget_frontier.png / csv` | 两个模型在 N=1/2/4/8/16 下的成功率 |
| `*_samples.npz` | 全部测试候选，便于独立复核 |

上层目录保存 `fm_training.csv`、`grpo_training.csv/png`、模型参数量、训练时间及 checkpoint。日志中的 rollout 成功率来自 12 步训练采样，不能直接当作 40 步测试指标。

多样性指标包括有效路径上侧绕行比例、每场景路线熵、可行路径间的 RMS 距离，以及**同侧绕行路径之间**的 RMS 距离。后一个指标能避免“上下路线间距变大”掩盖同侧变化减少。安全裕度集中后，同侧路径的变化可能减少，这是需要展示的代价，不能只报告平均奖励。

时间是批量生成时的摊销墙钟时间，包含评分和数据传输，不是 batch=1 的请求延迟；测试前会预热采样器。不要把这些数值当作跨硬件基准。

## 6. 重复种子与消融

```bash
python scripts/run_multiple_seeds.py --seeds 7 17 27 --task single --device cuda --outdir outputs/multiple_seeds
```

可追加 `run_demo.py` 的参数，例如 `--fm-steps 6000 --grpo-steps 800`。输出各次独立训练的均值与样本标准差，而不是挑最好的一个种子。单次训练报告的场景 bootstrap 区间不等于跨训练种子的置信区间。

已有全部 checkpoint 后，可增加 `--evaluate-only` 只重新评估和汇总，不重新训练。

跨种子预算图保存在 `multiple_seed_budget.png`，阴影为一个样本标准差，不是置信区间。当前本机的实测结果与限制见 [VERIFIED_RESULTS.md](VERIFIED_RESULTS.md)。

可用 `--beta 0` 在**另一个输出目录**重跑，观察不约束参考策略时的奖励、多样性和稳定性。不要覆盖主实验后只展示最有利的结果。

## 7. 怎么判断 GRPO 是否值得？

重点观察：新净空成功率能否在单次采样下提高，以及增加的训练成本能否在后续重复使用中被摊薄。

FM best-of-16 或 A* 在这个简单任务上完全可能已经达到 100%。这不是实验失败，而是揭示两种不同路线：**推理时搜索/筛选**与**训练时调整生成分布**。不能从“16 倍候选数”直接推出“16 倍实际耗时”，GPU 批处理尤其如此；也不能因为 FM best-of-16 有效，就假设更小的 N 不够。

如果只需要偶尔生成一条路径，传统规划很可能更合适。这里的优势是一个可以观察和测量的教学现象，不是通用算法优越性结论。后训练也不是形式化安全保证。

## 8. 公式与参考阅读

请先读 [TEACHING_NOTES.md](TEACHING_NOTES.md)，然后对应源码：

- `trajectory_task.py`：曲线表示、数据、完整线段检测与显式奖励。
- `flow_policy.py`：FM 损失、ODE→SDE、联合高斯密度、解析 KL、组内优势与 clipped surrogate。
- `run_demo.py`：在线采样、冻结参考模型、更新与独立测试。

参考：

1. [Flow Matching for Generative Modeling](https://arxiv.org/abs/2210.02747)：复习 FM 与条件向量场训练。
2. [Flow-GRPO: Training Flow Matching Models via Online RL](https://arxiv.org/html/2505.05470v5)：重点看第 3、4 节，以及奖励、多样性与 KL 的分析。
3. [FlowMP: Learning Motion Fields for Robot Planning with Conditional Flow Matching](https://arxiv.org/abs/2503.06135)：理解“不用 GRPO，CFM 也能做运动规划”。本 Demo 并未复现它的二阶模型。

**复现边界：**本 Demo 将 Flow-GRPO 的关键机制迁移到低维轨迹任务，但使用了同族的有界噪声日程，非论文 SD3 默认日程，不是论文图像实验的逐项复现。未使用或复制官方训练代码。这个任务也没有实现真正 CNC 加工的材料去除、刀具姿态、速度/加速度、碰撞全几何等约束。

从仓库根目录运行针对性测试：

```bash
python -m unittest discover -s tests -p test_week04b_flow_grpo.py -v
```

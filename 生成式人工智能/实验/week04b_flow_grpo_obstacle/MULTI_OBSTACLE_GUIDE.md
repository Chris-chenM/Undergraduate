# v2：四障碍长路径

## 改了什么

| 项目 | 原单障碍模式 | 新多障碍模式 |
|---|---:|---:|
| 地图 | 1×1 | **3.6×1.8** |
| 障碍物 | 1 个圆 | **4 个大小不同的圆** |
| 典型障碍物半径 | 0.12–0.16 | **0.35、0.23、0.30、0.16，各有随机扰动** |
| 起终点水平距离 | 0.84 | **3.36** |
| 中间路点 | 32 | **96** |
| 曲线系数维度 | 8 | **16** |
| 网络宽度 | 128 | **192** |
| 模型参数量 | 38,152 | **86,608** |

障碍物沿长地图上下交错，数据中的路径连续交替绕行。地图还会随机上下翻转，并扰动端点、圆心和半径，因此不是只背诵一条固定轨迹。

只增加绘图中的圆不够：本次同步升级了条件编码、曲线表示、全部障碍的线段碰撞检测、矩形边界检测、A*、训练数据、路径统计与动画。

## AutoDL 推荐运行

```bash
cd /root/autodl-tmp/Flow/week04b_flow_grpo_obstacle
pip install -r requirements_autodl.txt
python scripts/run_demo.py --task multi --device cuda --seed 7 --outdir outputs/multi_seed7
```

`multi` 已是默认任务。建议使用新输出目录，不覆盖原始单障碍实验。

默认 FM 8,000 次更新，GRPO 800 轮，256 个训练场景、每场景 48 条可行示范。模型保持 FP32，不增加额外依赖。可用 `--device cpu` 运行；网络很小，GPU 不一定更快。

| 参数 | 多障碍默认值 |
|---|---:|
| `--hidden` | 192 |
| `--train-scenes` | 256 |
| `--fm-steps` | 8000 |
| `--grpo-steps` | 800 |
| `--group-size` | 16 |
| `--contexts-per-batch` | 16 |
| `--rollout-steps` / `--eval-steps` | 12 / 40 |
| `--grpo-lr` | 0.0001 |
| `--beta` | 0.02 |
| `--target-clearance` | 0.070 |

任务更复杂，建议先完整运行默认参数，不要直接沿用单障碍版的少量训练步数。如果需要比较更多训练量，请用独立目录并保留相同测试设置，不能按测试集挑最有利的结果。

分阶段运行：

```bash
python scripts/run_demo.py --task multi --stage pretrain --device cuda --outdir outputs/multi_seed7
python scripts/run_demo.py --task multi --stage grpo --device cuda --outdir outputs/multi_seed7
python scripts/run_demo.py --task multi --stage evaluate --device cuda --outdir outputs/multi_seed7
```

## 独立采样与动画

```bash
python scripts/sample_trajectories.py --checkpoint outputs/multi_seed7/grpo_best.pt --device cuda --sampler ode --count 32 --scenes 4 --animate --outdir outputs/multi_seed7/grpo_samples
python scripts/sample_trajectories.py --checkpoint outputs/multi_seed7/fm.pt --device cuda --sampler ode --count 32 --scenes 4 --animate --outdir outputs/multi_seed7/fm_samples
```

动画仍使用原始第 0 个样本，不按效果挑选。生成动画显示整条路径随生成时间的变化，回放动画显示沿最终折线的运动；后者不是动力学仿真。

训练前会生成 `demonstrations.png`，它明确标记为**示范，不是模型生成结果**。真正的生成路径在 `evaluation/paths_ode.png`、`paths_sde.png`，或独立采样的 `samples.png`。

## 检测与评估

对每条线段分别计算到全部 4 个圆心的最近距离，扣除对应圆半径和物体半径，再在“线段×障碍物”两个维度取最小值。不是只检查第一个圆、路点，或一条预设参考线。

物体半径为 0.025。额外 0.070 的净空针对全部障碍；地图边界要求整个物体不越界。

仍然比较 FM、GRPO、双方的 best-of-N，以及真实 NetworkX A*。长地图的默认 A* 网格相应扩展到约 102×51，并对所有膨胀障碍检查每条边与捷径。

除原有指标外，报告新增实际坐标单位下的 `mean_length_feasible`。路线分组改为每个障碍上下侧的组合编码，而不是只看第一个障碍。

**路线编码只是这个有序场景的粗粒度诊断，不是任意路径的严格同伦分类。**条件网络也不具有障碍顺序不变性：本场景按从左到右的固定障碍编号训练。

本版示范主要覆盖交替绕行的 slalom 路径族，并没有为每张地图穷举从所有障碍上方、下方绕过的所有路线。因此不应要求每个场景的路线熵都像单障碍版一样接近 1 bit，也不能拿不同场景汇总后的路线比例冒充单场景多样性。

## 旧模式和旧权重

原有 `week04b_flow_grpo_obstacle_demo.zip` 保留不变。新版单独提供多障碍代码包。

```bash
python scripts/run_demo.py --task single --device cuda --outdir outputs/single_seed7
python scripts/sample_trajectories.py --checkpoint outputs/cpu_multiseed/seed7/grpo_best.pt --device cpu --outdir outputs/old_checkpoint_samples
```

旧 checkpoint 没有新增的地图字段，加载时会自动采用旧的 1×1、1 圆、8 维设置。新 checkpoint 保存完整任务配置。旧权重不能直接迁移成 4 障碍、16 维模型，需要重新训练新任务。

## 测试与实测

```bash
python -m unittest discover -s tests -p "test_week04b*.py" -v
```

新测试覆盖第三个障碍碰撞、矩形边界、全部圆的顺序交换、98 点固定端点、长路径示范、动态模型维度、多障碍 A*、多障碍路线编码和旧 checkpoint 兼容性。

当前本机完整实验输出保存在 `outputs/multi_cpu_seed7/`。实际性能以该目录生成的 `evaluation/comparison.json` 为准，不沿用单障碍版的 99.4% 结论。AutoDL/CUDA 尚未实机验证。

### 本次实测（CPU，单个训练种子 7）

按上述默认参数完成 FM 8,000 次更新与 GRPO 800 轮；checkpoint 由验证集选中第 400 轮。64 个独立测试场景，每场景 64 个原始候选。下表为 ODE Heun 40 步结果：

| 方法 | 可行率 | 新净空成功率 | 可行路径平均长度 |
|---|---:|---:|---:|
| FM 单次采样 | 95.5% | 70.1% | 4.105 |
| FM + GRPO 单次采样 | 100.0% | 100.0% | 3.867 |
| FM best-of-16 | 100.0% | 100.0% | 3.931 |
| 网格 A* + 安全捷径 | 100.0% | 100.0% | 3.660 |

SDE 40 步下，GRPO 单次采样的新净空成功率为 99.3%。采样器分开评估，没有把 ODE 的数字作为 SDE 的结果。

本机 FM 训练约 65 秒，GRPO 含验证约 82 秒。这不是跨硬件性能基准。长度单位是地图坐标单位，不是米；新旧任务尺寸不同，不能把新旧长度直接当作算法优劣对比。

本次新测试 9 项，连同原有测试共 **68 项全部通过**。多障碍独立 ODE 采样与两种动画、以及真实 v1 checkpoint 的兼容采样均已运行。

这里只有一个训练种子，不是跨种子平均。有限测试中 100% 也不是安全证明。A* 仍可通过不同路线得到更短路径；生成模型主要覆盖示范中的连续交替绕行路径族。

这仍是结构化静态地图上的教学案例，不是任意障碍布局的通用规划器，也没有增加 CNC 动力学或真实工艺约束。Flow-GRPO 的公式和有界噪声日程仍见 `TEACHING_NOTES.md`。

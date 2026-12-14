# Week 04 - Flow Matching Core

第 4 周目标：正式进入 Flow Matching。

第 1 周我们用 CNF 做最大似然，需要 ODE 积分和散度。

第 3 周我们用 diffusion 学噪声预测：

```text
eps_theta(x_t, t) ≈ eps
```

第 4 周换成 Flow Matching 的核心训练目标：

```text
v_theta(x_t, t) ≈ u_t
```

也就是：**直接学习概率路径上的速度场**。

## 1. 核心公式

最简单的 noise-to-data 线性路径：

```text
x_0 ~ N(0, I)
x_1 ~ data
x_t = (1 - t) x_0 + t x_1
```

这条路径的真实速度是：

```text
u_t = d x_t / dt = x_1 - x_0
```

训练目标：

```text
L = E || v_theta(x_t, t) - (x_1 - x_0) ||^2
```

采样时从噪声开始，积分 ODE：

```text
d x / dt = v_theta(x, t)
x(0) ~ N(0, I)
x(1) ≈ data
```

和 DDPM 的差别：

```text
DDPM: 预测噪声 eps，然后逐步去噪
FM:   预测速度 v，然后沿 ODE 流动
```

## 2. 本周代码

```text
week04_flow_matching/
  requirements_autodl.txt
  scripts/
    train_toy_flow_matching.py
    compare_toy_ddpm_fm.py
    train_mnist_flow_matching_unet.py
    visualize_cad_cnc_flow_matching.py
```

## 3. 2D toy Flow Matching

```bash
cd /root/autodl-tmp/Flow/week04_flow_matching
pip install -r requirements_autodl.txt

python scripts/train_toy_flow_matching.py --steps 8000 --device cuda
```

输出：

```text
outputs/toy_flow_matching/toy_fm_result.png
outputs/toy_flow_matching/toy_flow_matching.pt
```

图里会包含：

- data
- initial noise
- generated samples
- ODE trajectories

### 与第 3 周 DDPM 的采样路径对比

```bash
python scripts/compare_toy_ddpm_fm.py
```

输出：

```text
outputs/toy_compare/toy_ddpm_vs_fm.png
outputs/toy_compare/toy_ddpm_vs_fm.json
outputs/toy_compare/toy_ddpm.pt
```

脚本用同一份 moons 数据和同一个起点，各跑三次 DDPM 和 Flow Matching。DDPM 一侧复用 `../week03_diffusion_score/scripts/ddpm.py` 的 `Diffusion`（cosine schedule、400 步、Min-SNR 5、后验均值/方差、每步加噪）；Flow Matching 一侧直接加载 `outputs/toy_flow_matching/toy_flow_matching.pt`，不重新训练。

图中黑点是共同起点：DDPM 三次落在三个不同数据点（endpoint spread ≈ 2.25），轨迹是随机游走；FM 三次路径完全重合（max diff = 0），轨迹是光滑 ODE 解。`x0_hat` 裁剪到 ±4 是第 3 周像素裁剪在连续 2D 数据上的类比；`--reuse outputs/toy_compare/toy_ddpm.pt` 可跳过 DDPM 训练。

## 4. MNIST 高质量 Flow Matching

这次 MNIST 脚本不是只验证流程的教学版。它包含：

- U-Net velocity model
- time embedding
- label conditioning
- classifier-free guidance
- EMA 权重
- Heun / RK4 ODE 采样
- 0-9 条件生成网格

先做快速烟雾测试：

```bash
python scripts/train_mnist_flow_matching_unet.py \
  --dry-run \
  --epochs 1 \
  --max-train 512 \
  --batch-size 64 \
  --base-channels 32 \
  --sample-steps 20 \
  --device cuda
```

推荐质量版：

```bash
python scripts/train_mnist_flow_matching_unet.py \
  --epochs 50 \
  --max-train 60000 \
  --batch-size 128 \
  --base-channels 96 \
  --lr 2e-4 \
  --ema-decay 0.999 \
  --label-dropout 0.1 \
  --sample-steps 80 \
  --solver heun \
  --guidance-scale 1.5 \
  --sample-every 5 \
  --device cuda \
  --outdir outputs/mnist_fm_quality
```

如果显存不够：

```bash
--base-channels 64 --batch-size 96
```

如果还不够：

```bash
--base-channels 48 --batch-size 64
```

输出：

```text
outputs/mnist_fm_quality/mnist_fm_samples_epoch_005.png
outputs/mnist_fm_quality/mnist_fm_samples_epoch_010.png
...
outputs/mnist_fm_quality/mnist_flow_matching.pt
```

样本网格默认每一行对应一个数字类别：

```text
row 0: digit 0
row 1: digit 1
...
row 9: digit 9
```

## 5. CAD/CNC Flow Matching 迁移

```bash
python scripts/visualize_cad_cnc_flow_matching.py
```

输出：

```text
outputs/cad_cnc_fm/cad_cnc_fm_path.json
outputs/cad_cnc_fm/cad_cnc_fm_path.png
```

这个 demo 展示：

```text
CAD 参数: width, height, extrude_depth
CNC 参数: feed_rate, cut_depth, spindle_rpm
```

在 Flow Matching 里，连续参数同样可以写成：

```text
param_t = (1 - t) param_noise + t param_target
velocity = param_target - param_noise
```

后续真正做 CAD/CNC 时，还需要处理离散 token，比如 `LINE`, `EXTRUDE`, `CUT`。本周只处理连续参数，先把速度场概念迁移过去。

## 6. 本周作业

1. 跑 2D Flow Matching，比较它和第 3 周 2D DDPM 的采样路径。
2. 跑 MNIST 质量版至少 30 epoch，观察样本是否比 DDPM lite 更快成形。
3. 把 `--solver` 从 `heun` 改成 `euler` 和 `rk4`，比较采样质量与速度。
4. 把 `--guidance-scale` 改成 `1.0, 1.5, 2.0`，观察数字是否更清晰或更僵硬。
5. 打开 CAD/CNC JSON，解释连续参数速度 `target - noise` 的含义。

## 7. 读论文时对应的位置

本周对应 Flow Matching 论文里的：

- Flow Matching objective
- Conditional Flow Matching
- Gaussian probability paths
- OT path 的动机

这周先用最简单的 linear path 跑通。下一周再讨论 CFM/OT-CFM 为什么能让路径更直、更高效。


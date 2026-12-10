# 第 3 周：MNIST DDPM，轻量 U-Net 与 Transformer

本周只保留 MNIST 的训练与独立采样。原来的源码、讲义和依赖文件完整归档到 `../archive/week03_diffusion_score_legacy/`；旧输出与 checkpoint 仍在原输出目录。新版模型改变了结构，需要重新训练，不能直接加载旧 `TinyDenoiser` 权重。

## 1. 本周代码

### 从代码学会这个项目

建议按下面顺序阅读。代码中的“阅读路线 1–5”中文批注对应这些步骤：

1. 从 `train_mnist_ddpm.py:build_loaders` 看输入：一批图像形状为 `[B,1,28,28]`，像素先由 `[0,1]` 映射到 `[-1,1]`；标签为 `[B]`。
2. 看 `ddpm.py:Diffusion.q_sample`：对每张图随机抽时间步 `t` 和噪声 `epsilon`，用闭式公式得到 `x_t`。这里是**前向加噪**，不需要训练参数。
3. 看 `mnist_models.py` 的两个 `forward`：输入 `(x_t,t,labels)`，输出与图像同形状的预测噪声。U-Net 借助卷积和跳跃连接；MNISTDiT 把图像切成 patch 后做注意力。
4. 回到 `train_mnist_ddpm.py` 的训练循环，再进入 `ddpm.py:Diffusion.loss`：比较预测噪声与真实噪声；`min_snr_gamma=0` 是普通 MSE，默认值 5 会按时间步加权。反向传播后，只有成功的优化器更新才更新 EMA。
5. 看 `ddpm.py:sample_batch`：从随机噪声倒序预测噪声、估计干净图像并更新到前一个时间步。`sample_mnist_ddpm.py` 负责加载 checkpoint、选择 DDPM/DDIM 并保存结果。

可以用三个问题检查是否理解：训练时网络预测的是 `x_0` 还是 `epsilon`？为什么标签 10 能用于 CFG？为什么 DDPM 采样不能只执行任意 50 步？答案分别在 `Diffusion.loss`、`guided_noise`、`sample_batch` 的批注和公式中。

第一次动手建议先运行第 4 节的 U-Net `--dry-run`，确认数据形状和模型接口；然后按第 5 节训练真实 MNIST，最后用第 6 节从 checkpoint 单独采样。`--dry-run` 使用随机像素，生成结果没有数字意义。

```text
scripts/
  mnist_models.py          CompactUNet 与 MNISTDiT
  ddpm.py                  加噪、损失、DDPM 后验与 DDIM 采样
  train_mnist_ddpm.py       统一训练入口，--arch 选择架构
  sample_mnist_ddpm.py      独立采样，无需加载 MNIST 数据
  experiment_stats.py      参数量、训练时间和采样时间
  training_utils.py        AMP 精度、溢出跳步与 checkpoint 数值检查
```

## 2. 参数量与结构取舍

两种网络均在原始 **28×28 像素空间**预测噪声，按数字类别条件生成，包含 0–9 与一个空标签。它们共享训练目标与扩散过程，区别只在噪声预测网络。

| 模型 | 主配置 | 精确参数量 | 相比旧推荐模型 |
|---|---|---:|---:|
| 归档旧 U-Net | base=96，time_dim=256 | 13,612,705 | 基准 |
| 新 CompactUNet | base=32，time_dim=128，通道倍率 1/2/3 | **1,162,241** | 减少约 91.5% |
| 新 MNISTDiT | width=128，depth=6，heads=4，MLP倍率3，patch=2 | **1,685,124** | 减少约 87.6% |

U-Net 保留两级 down/up、十个条件残差块和 skip connection，在 7×7 加入注意力；使用 nearest+conv 上采样和较窄的通道，减少参数并避免反卷积棋盘纹。归一化、残差连接与多尺度结构仍保留。

Transformer 使用 2×2 patch，共 196 个 token，保留细笔画；采用固定二维位置编码、时间/类别嵌入和 adaLN-Zero 条件残差块。Attention 使用 PyTorch 的 scaled-dot-product attention，代码旁保留公式；MNISTDiT 是适配像素 MNIST 的小型变体，并非原论文的潜空间大模型。

建议先跑 U-Net。Transformer 的图像归纳偏置较弱，安排更长训练；它的参数较少并不意味着训练或采样一定更快。这里的尺寸是质量与资源消耗的起始配置，本机尚未完成全量 GPU 训练，不能保证与旧大模型生成质量完全一致。

## 3. 损失与采样公式

```text
alpha_t = 1-beta_t
alpha_bar_t = product_{s<=t} alpha_s
x_t = sqrt(alpha_bar_t)*x_0 + sqrt(1-alpha_bar_t)*epsilon
epsilon ~ N(0,I)

L_simple = E[mean_pixels((epsilon_theta(x_t,t,y)-epsilon)^2)]
```

`ddpm.py` 用逐像素平方误差、逐图像平均、batch 平均展开损失，保留库函数替代写法作为注释。默认使用 Min-SNR 权重，控制不同时间步的相对影响：

```text
SNR(t) = alpha_bar_t / (1-alpha_bar_t)
w_t = min(SNR(t),gamma) / SNR(t)          epsilon prediction
L = E[w_t * mean_pixels((epsilon_theta-epsilon)^2)]
```

默认 gamma=5；设 `--min-snr-gamma 0` 即为标准 DDPM 简化噪声 MSE。日志同时记录加权目标和未加权 MSE，便于教学对照。默认 cosine schedule、400 个扩散步，使用 EMA、10% 标签丢弃、梯度裁剪、学习率预热和 cosine 学习率衰减。

完整 DDPM 从 `T-1` 到 `0` 每一步执行后验更新：

```text
x0_hat = clip((x_t-sqrt(1-alpha_bar_t)*epsilon_theta)/sqrt(alpha_bar_t), -1, 1)
beta_tilde = beta_t * (1-alpha_bar_previous)/(1-alpha_bar_t)
posterior_mean = coefficient_x0*x0_hat + coefficient_xt*x_t
x_previous = posterior_mean + sqrt(beta_tilde)*noise
```

最后一步不额外加噪。CFG 复用同一个网络预测条件/空标签噪声，不增加网络参数量。

**DDIM 是另外的采样方式**：可以使用 50/100 步快速预览同一个 DDPM 模型。训练过程默认每 10 轮用 DDIM-50 保存预览，最终评估建议先看完整 DDPM-400；不能直接把 DDPM 循环截成 50 步。DDIM 对裁剪后的 x0 重新计算对应 epsilon，保持更新分解一致。

## 4. AutoDL 环境与烟雾测试

建议 Python 3.10+、PyTorch 2.3+，保留 AutoDL 的匹配 CUDA torch/torchvision。上传整个新版 `week03_diffusion_score` 目录即可；新训练与采样不依赖其他周的代码。数据目录可通过 `--data` 修改。

```bash
cd /root/autodl-tmp/Flow/week03_diffusion_score
pip install -r requirements_autodl.txt

python scripts/train_mnist_ddpm.py --arch unet --dry-run \
  --epochs 1 --max-train 32 --batch-size 8 --base-channels 8 --time-dim 32 \
  --diffusion-steps 8 --preview-steps 4 --samples-per-digit 1 \
  --num-workers 0 --device cuda --outdir outputs/smoke_unet

python scripts/train_mnist_ddpm.py --arch transformer --dry-run \
  --epochs 1 --max-train 32 --batch-size 8 --width 32 --depth 2 \
  --diffusion-steps 8 --preview-steps 4 --samples-per-digit 1 \
  --num-workers 0 --device cuda --outdir outputs/smoke_transformer
```

`--dry-run` 只使用 torchvision 随机像素，验证接口，无需下载数据；不能用它判断手写数字质量，也不是额外的 toy 课程。

## 5. 推荐质量训练

两个命令都使用完整 60,000 张 MNIST；训练数据归一化为 [-1,1]，不把图像缩到 14×14。不要用 3 个 epoch 评判最终质量。

```bash
# 首选：约 1.16 M 参数 U-Net。
python scripts/train_mnist_ddpm.py --arch unet \
  --epochs 50 --batch-size 128 --base-channels 32 --time-dim 128 \
  --lr 2e-4 --diffusion-steps 400 --schedule cosine \
  --min-snr-gamma 5 --ema-decay 0.999 --label-dropout 0.1 \
  --sample-every 10 --preview-sampler ddim --preview-steps 50 \
  --guidance-scale 1.5 --amp --device cuda \
  --outdir outputs/mnist_ddpm_unet_small

# Transformer：约 1.69 M 参数，增加训练轮数。
python scripts/train_mnist_ddpm.py --arch transformer \
  --epochs 80 --batch-size 128 --width 128 --depth 6 --heads 4 \
  --mlp-ratio 3 --patch-size 2 --lr 3e-4 \
  --diffusion-steps 400 --schedule cosine --min-snr-gamma 5 \
  --sample-every 10 --preview-sampler ddim --preview-steps 50 \
  --guidance-scale 1.5 --amp --device cuda \
  --outdir outputs/mnist_ddpm_transformer_small
```

显存不足时先把 batch-size 降到 64/32，把 sample-batch-size 降到 10；尽量先保留模型容量与 patch=2。`--max-train` 不要缩小，否则很容易把训练不足误判为模型容量不足。

如果充分训练后仍欠拟合，可重新训练 U-Net `--base-channels 40`，或 Transformer `--width 160 --depth 8`，仍明显小于旧推荐网络。结构改变需要新的输出目录；不能用 resume 把旧权重直接变成更宽的模型。

## 6. 独立采样

采样脚本自动读取 checkpoint 中的架构、尺寸、扩散步数与 schedule，默认使用 EMA 权重，无需重新传网络参数或下载 MNIST：

```bash
# 完整 DDPM，两个架构均可；更换 checkpoint 路径即可。
python scripts/sample_mnist_ddpm.py \
  --checkpoint outputs/mnist_ddpm_unet_small/ddpm_best.pt \
  --sampler ddpm --samples-per-digit 10 --sample-batch-size 20 \
  --guidance-scale 1.5 --device cuda --outdir outputs/unet_ddpm_samples

python scripts/sample_mnist_ddpm.py \
  --checkpoint outputs/mnist_ddpm_transformer_small/ddpm_best.pt \
  --sampler ddpm --samples-per-digit 10 --sample-batch-size 20 \
  --guidance-scale 1.5 --device cuda --outdir outputs/transformer_ddpm_samples

# 同一个训练好的 DDPM 模型，用 DDIM-100 加快生成。
python scripts/sample_mnist_ddpm.py \
  --checkpoint outputs/mnist_ddpm_transformer_small/ddpm_best.pt \
  --sampler ddim --sample-steps 100 --eta 0 \
  --guidance-scale 1.5 --device cuda --outdir outputs/transformer_ddim_samples
```

网格按 `--digits` 的顺序排列，默认每行是 0–9 的一个类别。只生成 3 和 7 可用 `--digits 3 7`。保存 `samples.png`、`samples.pt`、`performance.json`、`performance.csv`。

默认只测实际生成时间，避免完整 DDPM 重复测速消耗过多时间。需要重复计时时加 `--benchmark-warmup 1 --benchmark-repeats 5`；比较两个架构时固定 sampler、步数、CFG、样本数和采样 batch。计时包含 CUDA 同步、随机噪声和全部反向迭代，排除图片转 CPU 和文件写入。

## 7. 续训与质量检查

```bash
# 总轮数从 50 继续到 80，网络结构与扩散配置自动恢复。
python scripts/train_mnist_ddpm.py \
  --resume outputs/mnist_ddpm_unet_small/ddpm_last.pt --epochs 80 \
  --amp --device cuda --outdir outputs/mnist_ddpm_unet_small
```

resume 会恢复模型、EMA、优化器、训练步数、随机状态及训练计时；FP16 续训时还恢复非空的 GradScaler 状态。允许在 FP32、BF16、FP16 之间切换，不再把空 scaler 状态加载到已启用的 scaler。延长总轮数会按新的总步数调整后续 cosine 学习率曲线；如要保持恒定学习率，可显式设置 `--lr-schedule constant`。数据目录、数据子集和 batch 等运行参数仍需按原实验配置传入。

| 输出 | 用途 |
|---|---|
| `ddpm_last.pt` | 接续训练 |
| `ddpm_best.pt` | EMA 验证目标最低的 checkpoint |
| `samples_epoch_010_ddim.png` | 低成本训练预览，不能当作完整 DDPM 的结果 |
| `training_log.csv` / `training_curve.png` | 同时观察加权目标和原始噪声 MSE |
| `performance.json` / `performance.csv` | 参数量、每轮训练时间与采样时间，保留计时口径 |

如果 DDIM 预览模糊，先对同一 checkpoint 使用完整 DDPM 采样，再决定是否加大模型。比较 guidance-scale=1、1.5、2；过大可能损害笔画与多样性。验证噪声 MSE 最低不保证视觉上最好，应同时检查每类可读性与变化程度。

课程默认用 2,000 张 test 图像作验证；正式研究应从训练集另划验证集，保留 test 集用于最终评估。当前没有完成两种模型的全量 GPU 训练或质量等价性评估，推荐参数需结合你在 AutoDL 上的随机生成结果判断。

### AMP 与 non-finite 梯度排查

`--amp` 默认等价于 `--amp --amp-dtype auto`：支持 BF16 的 GPU 优先使用 BF16，否则使用 FP16。网络参数、优化器状态、损失、SNR 权重、EMA、验证和采样仍使用 FP32；只有训练网络前向中的适用运算使用混合精度。BF16 不需要 GradScaler；FP16 使用较保守的初始 loss scale=4096，可用 `--amp-init-scale` 调整。

有限的 loss 不代表梯度一定有限。FP16 的放大梯度可能超出数值范围，此时应让 GradScaler 跳过 AdamW 并降低 scale，而不是让严格裁剪先抛错。新版保留严格裁剪和原代码注释，遇到 FP16 非有限梯度时不裁剪、不更新参数与 EMA、不推进学习率；下一 batch 重新尝试。日志会显示 `AMP overflow: skipped optimizer/EMA update`，每轮汇总成功更新数和跳过数。连续 16 次溢出或整轮没有任何成功更新会明确停止，防止无效训练。若每个梯度都有限而只有 FP32 范数累加溢出，则使用 FP64 重算范数后裁剪。

`performance.json` 中的 `optimizer_steps` 只统计真正执行的更新；`attempted_batches` 与 `skipped_amp_steps` 另行记录。训练时间与已处理样本数包含被跳过的 batch，训练损失也包含这些 batch 的有限前向损失。模型、EMA 或优化器状态损坏的 checkpoint 会在续训时被拒绝；验证和采样也会检查异常数值，避免把 Inf 裁成看似正常的图片。

```bash
# 支持 BF16 的 GPU 上，沿用原训练参数，只明确选择精度。
python scripts/train_mnist_ddpm.py --arch unet --epochs 50 \
  --amp --amp-dtype bf16 --device cuda --outdir outputs/mnist_ddpm_unet_small

# 排查数值问题：省略 --amp 即为 FP32，模型大小和损失定义不变。
python scripts/train_mnist_ddpm.py --arch unet --epochs 50 \
  --device cuda --outdir outputs/mnist_ddpm_unet_fp32

# 从最后一个正常 checkpoint 续训。--epochs 必须大于已保存轮数。
python scripts/train_mnist_ddpm.py \
  --resume outputs/mnist_ddpm_unet_small/ddpm_last.pt --epochs 80 \
  --amp --amp-dtype auto --device cuda --outdir outputs/mnist_ddpm_unet_small
```

如果没有启用 AMP，或者 FP32/BF16 下仍出现非有限 loss/梯度，不能简单把 `error_if_nonfinite` 改成 False。新版会停止并报告异常位置；先从正常 checkpoint 用 FP32 运行，必要时将学习率降到 U-Net `1e-4` / Transformer `1.5e-4`。模型结构与参数量没有因本次数值修复而改变。上传修复时请同步整个 `scripts/`，不要只替换训练入口。

## 8. 阅读与测试

1. Ho 等，2020，[Denoising Diffusion Probabilistic Models](https://arxiv.org/abs/2006.11239)：对照前向加噪、噪声 MSE、后验均值/方差。
2. Peebles 与 Xie，2023，[Scalable Diffusion Models with Transformers](https://arxiv.org/abs/2212.09748)：重点看 patch 化、时间/类别条件和 adaLN-Zero。本实现采用这些架构思想，但直接处理 MNIST 像素。
3. Hang 等，2023，[Efficient Diffusion Training via Min-SNR Weighting Strategy](https://arxiv.org/abs/2303.09556)：对照 epsilon 预测下的时间步权重；设 gamma=0 可回到普通 MSE。
4. Song 等，2021，[Denoising Diffusion Implicit Models](https://arxiv.org/abs/2010.02502)：理解 DDIM 与 DDPM 训练目标及采样方式的关系。

在整个 Flow 课程根目录执行：

```bash
python tests/test_week03_ddpm.py
python tests/test_week03_training.py
python tests/test_experiment_stats.py
python scripts/count_mnist_parameters.py
```

测试覆盖后验与 epsilon 公式、标准/Min-SNR 损失及梯度、patch 像素顺序、条件梯度、checkpoint、采样种子、DDIM 全步 eta=1 与 DDPM 的一致性；另用真实 CPU GradScaler 测试 Inf/NaN 跳步和恢复、FP64 范数回退、精度切换、BF16 前向、异常 checkpoint 拒绝及训练循环中 EMA/学习率/步数不随失败更新推进。CPU 测试不等于 CUDA 验证，也不能代表 MNIST 生成质量。

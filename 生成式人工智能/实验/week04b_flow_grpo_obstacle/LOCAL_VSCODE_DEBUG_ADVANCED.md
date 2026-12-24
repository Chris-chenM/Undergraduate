# 旧版多入口调试说明（存档）

这份说明已由 `LOCAL_VSCODE_DEBUG.md` 的简化步骤代替；旧配置保存在 `.vscode/launch_advanced.json`，不会自动显示为当前启动入口。

## 1. 使用已经验证的环境

本机已有环境，无需新建 Conda 环境或重装 PyTorch：

```text
C:\Users\32352\anaconda3\envs\cls_zjw\python.exe
```

已经检查到 Python 3.13.7、PyTorch 2.8.0+cu126，以及 numpy、matplotlib、networkx、pillow、debugpy。尽管 PyTorch 包名带 cu126，仍然可以使用 `--device cpu`。

本机也检测到了 VSCode 的 Python 与 Python Debugger 扩展安装目录；请在扩展面板确认它们没有被禁用。

## 2. 打开专用工作区

在 PowerShell 运行：

```powershell
code "D:\papers\Flow\week04b_flow_grpo_obstacle\flow-grpo-local.code-workspace"
```

也可在 VSCode 选择“文件 → 从文件打开工作区”，打开这个 `.code-workspace` 文件。只在确认这是自己的项目后接受工作区信任提示。

请打开上述工作区，不是只打开一个 `.py` 文件，也不是直接打开 `scripts` 子目录。调试配置位于本 Demo 的 `.vscode/launch.json`，其中已经固定正确的工作目录。

按 `Ctrl+Shift+P`，执行 `Python: Select Interpreter`。选择上述 `cls_zjw` 环境；列表里没有时，选择“输入解释器路径”。工作区已提供默认路径，但显式选择可以避免之前缓存的解释器影响。

本机路径只写入这个专用工作区，不修改全局 VSCode 设置，不修改现有 Python 环境，也不改变 AutoDL 训练脚本。

## 3. 第一次先跑快速调试

1. 按 `Ctrl+Shift+D` 打开“运行和调试”。
2. 在顶部下拉框选择 `01 CPU - Quick Debug (not quality evaluation)`。
3. 第一次可以不设断点，按 `F5`，确认终端正常完成。
4. 再设置断点，重新按 `F5` 跟踪变量。

该配置只训练 FM 20 步、GRPO 2 轮，模型宽度 64、8 个训练场景，并跳过 A*。它用于观察数据流、张量形状、采样与梯度，不用于评价生成质量。图像和成功率不好属于预期，甚至验证集可能选择第 0 轮 checkpoint。

输出保存在 `outputs/vscode_smoke/`。不会覆盖之前的 `outputs/multi_cpu_seed7/` 或原始单障碍模型。

## 4. 推荐的第一组断点

在代码行号左边点击即可设置断点。下面的“位置”指可执行语句，不是函数定义或注释。

| 目标 | 文件和位置 | 适合观察的变量 |
|---|---|---|
| 场景与示范 | `run_demo.py`，`data, conditions = make_demonstrations(...)` 执行后的下一行 | `scenes.shape`、`data.shape`、`conditions.shape` |
| 数据如何被构造 | `trajectory_task.py`，`make_multi_demonstrations()` 内的 `candidate[:, config.modes + 3] = ...` | `candidate`、`phase`、`amplitude` |
| 系数如何变成路径 | `trajectory_task.py`，`decode_paths()` 的 `return path` | `z.shape`、`basis.shape`、`path.shape` |
| FM 的监督目标 | `flow_policy.py`，`fm_loss()` 的 `return ...` | `t`、`z_t`、`target_velocity`、`predicted_velocity` |
| GRPO 候选与奖励 | `run_demo.py`，`advantages = group_advantages(rewards).reshape(-1)` | `rollout`、`metrics`、`rewards` |
| GRPO 更新 | `flow_policy.py`，`clipped_grpo_loss()` 的 `return loss, ratio` | `advantages`、`ratio`、`kl`、`loss` |

变量只有在相应赋值已经执行后才存在。例如停在 `advantages = ...` 这一行时，先按一次 F10，才观察新生成的 `advantages`。

完整训练时，建议在 `train_fm()` 循环内的 loss 行设置条件断点 `step == 1`，在 `train_grpo()` 循环内的 rollout 行设置 `iteration == 1`，然后用 F11 进入自己关心的函数。不要把这两个条件放在没有 `step` 或 `iteration` 局部变量的其他函数里。

## 5. 预期张量形状

快速配置中：

```text
scenes.shape                 [8, 16]
data.shape                   [64, 16]   = 8 个场景 × 每场景 8 条示范
conditions.shape             [64, 16]
z_t.shape                    [16, 16]   = FM batch × 系数维度
rollout["states"].shape       [8, 4, 16] = 2 个场景 × G=4, T=4, D=16
rewards.shape                [2, 4]
advantages.shape             [8]        = 展平后的路径级优势
```

路径解码时 `path.shape` 是 `[B, 98, 2]`。其中场景条件维度和系数维度都恰好为 16，但含义不同；98 个执行路点也不是 4 个生成步骤。

第一次策略更新前，同一模型重算旧动作的概率应使 `ratio` 接近 1，参考策略 KL 接近 0。归一化优势的均值接近 0，因此首次 loss 数值接近 0 不代表参数梯度也是 0。

## 6. 调试按键与控制台

- `F9`：切换断点。
- `F5`：启动或继续。
- `F10`：执行下一行，不进入函数。
- `F11`：进入函数。
- `Shift+F11`：跳出当前函数。
- `Shift+F5`：停止调试。

暂停时，在“调试控制台”查看当前栈帧已有的变量，例如：

```python
z_t.shape
target_velocity[0]
rewards
advantages
ratio.min().item(), ratio.max().item()
kl.mean().item()
```

上面的表达式分属不同函数，不会在同一位置全部可用。“监视”里暂时显示未定义通常是当前栈帧不包含该变量，不一定是代码错误。

`justMyCode: true` 默认跳过 PyTorch 等第三方库。希望观察 `TrajectoryFlow.forward()` 时，直接在该方法内部设断点，比追踪 `nn.Module.__call__` 更直接。

## 7. 完整训练和好质量采样

按顺序选择下列配置，各按 F5：

| 配置 | 操作与前提 |
|---|---|
| `02 CPU - FM Pretrain (full)` | 默认 8,000 次 FM 更新，输出 `outputs/vscode_full/fm.pt` |
| `03 CPU - GRPO Finetune (requires 02)` | 从 02 的 FM 模型开始，默认 800 轮 GRPO |
| `04 CPU - Evaluate (requires 02 and 03)` | 对双方模型进行 ODE/SDE 和 A* 评估 |
| `06 CPU - Sample My Full Model (requires 03)` | 从自己训练的 GRPO 模型采样并生成动画 |

02–04 共用 `outputs/vscode_full/`。03 或 04 找不到 checkpoint 时，先完成前一个阶段；快速配置的 `vscode_smoke` 权重不能代替完整训练结果。

本机前一次无调试器的完整运行中，FM 约 65 秒，GRPO 含验证约 82 秒。硬件负载、调试器和断点都会改变时间，这不是保证耗时。

如果想立即调试已经训练好的模型，选择 `05 CPU - Sample Trained Example (no training)`。本机的 `outputs/multi_cpu_seed7/grpo_best.pt` 已存在，它只会被读取，采样输出到新的 `outputs/vscode_trained_preview/`。若之后移动项目而没有带上已有权重，请使用 02、03、06。

## 8. 找到图片与常见问题

绘图使用 Agg 后端，不会弹出 Matplotlib 窗口。在 VSCode 资源管理器中打开相应输出目录的 `samples.png`、`evaluation/paths_ode.png` 等文件；GIF 可在浏览器查看。生成动画表示整条路径的生成过程，回放动画只是几何回放。

- 选择解释器后仍然缺包：检查调试状态栏中的 Python 路径，而不是只看终端显示的 Conda 环境名。
- 不出现调试配置：确认打开了本文件旁边的 `.code-workspace`，并启用了 Python Debugger 扩展。
- 不停命中断点：临时按 F9 取消循环中的断点，或使用上述条件断点。
- 找不到脚本或权重：确认没有修改 `cwd`，且使用对应配置的输出目录。
- `CUDA available: False`：本机 CPU 调试完全正常，所有配置都明确传入 `--device cpu`。
- 系统终端中的 `python` 指向其他环境：使用完整解释器路径，不需要为本 Demo 修改全局 PATH 或 PowerShell 执行策略。

官方说明：[Python 调试](https://code.visualstudio.com/docs/python/debugging)、[解释器选择](https://code.visualstudio.com/docs/python/environments)。

## 9. 本次验证范围

已经解析并检查全部 6 个配置的脚本路径和 CPU 参数，使用本机解释器通过 debugpy 命令行入口完成 01 的快速流程，并按照 05 的参数运行了已有模型采样，生成 PNG 和两种 GIF。

工具沙盒内启动独立调试适配器时发生过回环连接超时；随后在沙盒外、仅监听 127.0.0.1 的验证运行已成功。这个限制不属于训练脚本错误，也不需要你修改防火墙或开放外部端口。

没有代替你在 VSCode 界面中设置断点或按 F5；实际交互暂停和变量观察按上述步骤完成。02–04 使用原先已经完整验证过的训练与评估参数，本次没有重复训练完整模型。

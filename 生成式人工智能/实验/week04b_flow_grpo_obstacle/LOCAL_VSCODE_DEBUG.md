# 本机运行与调试

在项目根目录打开 PowerShell。当前电脑的 python 指向 D:\anaconda3\python.exe，已具备所需依赖。可用以下命令检查解释器和 GPU。

```powershell
python -c "import sys, torch; print(sys.executable, torch.__version__, torch.cuda.is_available())"
```

查看[已有实验报告](实验报告.md)，或用已训练的模型生成新样本。

```powershell
python scripts/sample_trajectories.py --checkpoint outputs/multi_seed7/grpo_best.pt --device auto --animate --outdir outputs/preview
```

重新训练和评估时使用独立目录。auto 会优先使用 CUDA。

```powershell
python scripts/run_demo.py --task multi --device auto --seed 7 --outdir outputs/local_run
```

VS Code 打开本目录后，启用 Python Debugger 扩展，按 F5 启动 Run CPU。该配置使用 PATH 中的 python，输出到 outputs/local_cpu。可在 train_fm 中用 step == 1 或在 train_grpo 中用 iteration == 1 设置条件断点。

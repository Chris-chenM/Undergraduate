# 从公式到代码

**版本说明：**v2 默认采用 4 障碍长地图，K=8 个正弦基/坐标、D=16 个系数、98 个执行路点。`--task single` 保留 v1 的 K=4、D=8、34 点。FM、SDE、高斯密度和 GRPO 公式不变；多障碍几何与命令见 `MULTI_OBSTACLE_GUIDE.md`。

## 1. 两个时间不要混淆

本 Demo 的生成时间用 s 表示：s=0 是高斯噪声，s=1 是生成好的曲线系数。

路径内部的参数用 u 表示：u=0 是起点，u=1 是终点。

`flow_policy.py` 中的速度是“曲线系数随生成时间的变化率”，不是机器人在地图上的物理速度。路径沿 u 的动画也没有加入真实运动学。

## 2. 为什么输出低维系数，而不是自由路点？

对 x、y 两个坐标分别使用 K 个正弦基（多障碍 K=8，单障碍 K=4）：

\[
p_d(u)=(1-u)S_d+uG_d+\sum_{k=1}^{K} a_{d,k}z_{d,k}\sin(k\pi u).
\]

正弦项在两端为零，所以起终点严格固定。`a` 是固定坐标尺度，不是可学习参数，也不是安全投影。

- 单障碍 x 尺度：`[0.035, 0.012, 0.006, 0.003]`。
- 单障碍 y 尺度：`[0.260, 0.035, 0.015, 0.007]`。
- 多障碍 x 尺度：`[0.040, 0.025, 0.016, 0.012, 0.008, 0.006, 0.004, 0.003]`。
- 多障碍 y 尺度：`[0.080, 0.080, 0.060, 0.280, 0.040, 0.025, 0.018, 0.012]`。

单障碍取 34 个 u，多障碍取 98 个 u 得到执行路点。执行对象定义为这些点组成的折线。碰撞检测检查这条折线的所有完整线段与全部圆障碍，而不是声称连续正弦曲线的每一点都已认证。

这种低维表示减少抖动和学习负担，也限制了表达能力。不能拿它的结果代表任意二维运动规划。

## 3. CFM 预训练

设 z 是示范系数，ε 为标准高斯噪声：

\[
z_s=(1-s)\epsilon+sz,\qquad
\mathcal L_{FM}=\mathbb E\left[\frac1D\sum_{d=1}^{D}
(v_{\theta,d}(z_s,s,c)-(z_d-\epsilon_d))^2\right].
\]

源码保留直接展开的形式：

```python
z_t = (1 - t[:, None]) * noise + t[:, None] * data
target_velocity = data - noise
loss = (predicted_velocity - target_velocity).square().mean()
```

模型除了使用 CFM 训练，还额外以地图 c 为条件。这两个“conditional”的含义不能混为一谈：CFM 的条件概率路径构造本身不会自动把障碍物信息输入网络。

## 4. ODE → SDE：不是直接在 Euler 后面乱加噪声

对上面的高斯插值路径，精确的边缘速度与 score 满足：

\[
\nabla\log p_s(z\mid c)=-\frac{z-sv_s(z,c)}{1-s}.
\]

在本 Demo 的正向生成时间约定下，同边缘分布的 SDE 家族为：

\[
dz_s=\left[v_s+\frac{g(s)^2}{2}\nabla\log p_s\right]ds+g(s)dW_s.
\]

选择有界日程 g(s)²=a²(1-s)，score 的分母消去：

\[
b_\theta(z,s,c)=v_\theta-\frac{a^2}{2}(z-sv_\theta),
\quad
z_{s+h}\mid z_s,c\sim\mathcal N(\mu_\theta,V_sI),
\]

\[
\mu_\theta=z_s+hb_\theta,\qquad V_s=a^2(1-s)h.
\]

最后一步从 s=1-h 开始，所以 V_s 仍为正；不会在 s=1 计算随机转移密度。网络可以在 s=1 被 ODE Heun 求值，但那里没有 score 除法。

论文按 t=1 为噪声、t=0 为数据的方向写公式，本 Demo 的 s=1-t。论文默认噪声日程换算后是 g(s)=a√((1-s)/s)，与本 Demo 的有界日程不同。核心 ODE→SDE 机制相同，但不应宣称完全相同的数值实现。

“边缘相同”需要精确速度场和连续时间；神经网络误差和有限步 Euler-Maruyama 都会引入偏差，所以评估同时报告 ODE 和 SDE，而非假设它们一定一致。

尤其在 GRPO 更新后，速度网络未必仍满足原 FM 插值分布的 score 关系。因此后训练模型的 ODE 和 SDE 输出更不能视为严格同分布；它们是分别测量的两种采样行为。随机策略的高斯转移密度依然由上述离散定义精确给出，可用于 GRPO。

## 5. 联合高斯对数密度与 KL

\[
\log\pi_\theta(z'\mid z,s,c)
=-\frac12\sum_{d=1}^{D}\left[
\frac{(z'_d-\mu_{\theta,d})^2}{V_s}+\log(2\pi V_s)\right].
\]

这里必须对维度求和，不能先取平均再用于重要性比率，否则优化的不是同一个联合策略。

\[
D_{KL}(\pi_\theta\Vert\pi_{ref})
=\frac{\sum_d(\mu_{\theta,d}-\mu_{ref,d})^2}{2V_s}.
\]

参考网络始终冻结为 FM checkpoint。它不是每轮都更新的旧策略。旧策略通过本轮 rollout 中存下来的 `old_log_probs` 表示。

## 6. 组内优势与 GRPO

同一个条件 c 下生成 G 条完整路径，按最终路径得到奖励 Rᵢ：

\[
A_i=\frac{R_i-\overline R}{\max(\operatorname{std}(R_1,\ldots,R_G),10^{-6})}.
\]

实现使用总体标准差 `unbiased=False`。整组奖励相同时优势为零，不制造虚假更新。

对生成步骤 j 的旧动作进行密度重算：

\[
r_{i,j}=\exp(\log\pi_\theta-\log\pi_{old}),
\]

\[
\mathcal L_{GRPO}
=-\operatorname{mean}_{i,j}
\min\left(r_{i,j}A_i,\operatorname{clip}(r_{i,j},1-\epsilon,1+\epsilon)A_i\right)
+\beta\operatorname{mean}_{i,j}D_{KL}(\pi_\theta\Vert\pi_{ref}).
\]

rollout、旧动作、奖励、优势都不带梯度。反向传播只经过新策略的转移密度和 KL；无需对碰撞检测求导，也没有通过整条 ODE 求解器反向传播。

## 7. 路径评分

设 q 是扣除物体半径后的最小障碍物净空；L 是折线长度，L₀ 是起终点直线距离；T 是所有相邻段方向变化的绝对角度之和除以 π。

路径可行时：

\[
R=2+4\operatorname{clip}\left(\frac{q}{0.070+0.015},0,1\right)
-\max\left(\frac{L}{L_0}-1,0\right)-0.05T.
\]

发生碰撞或越界时：

\[
R=-4-20\max(-\min(q,q_{wall}),0).
\]

这是教学任务人为定义的偏好，不是论文原始奖励。额外净空用于体现“示范分布”和“部署要求”的差异。T 只是几何转折指标，不是机器人的加速度或 CNC 工艺质量。

“新任务成功”另行定义为：可行且 q≥0.070。不用训练奖励本身代替所有评估指标。

## 8. 推荐观察顺序

1. 先看示范无碰撞率与 FM 原始路径，确认 FM 已有避障能力。
2. 看 `budget_frontier.png`：GRPO 的主要收益应出现在小候选预算，不能只比较 FM 一次与 GRPO 十六次。
3. 看同样 ODE/SDE 下的单次采样成功率与场景配对差异。
4. 看长度、安全间距、路线熵及 RMS 多样性，寻找收益与代价。
5. 看 A* 与 FM 筛选是否已经足够，并比较训练成本和后续复用次数。

如果 GRPO 未改善测试集指标，应保留该结果，再从验证集、训练稳定性和任务设置分析原因；不能按测试场景挑图或只换种子直到出现好结果。

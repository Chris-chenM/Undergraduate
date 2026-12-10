"""Two compact epsilon predictors for 28x28 MNIST."""

import math

import torch
from torch import nn
from torch.nn import functional as F


def timestep_embedding(t, dim):
    half = dim // 2
    frequencies = torch.exp(-math.log(10000.0) * torch.arange(half, device=t.device) / max(half - 1, 1))
    angles = t.float()[:, None] * frequencies[None, :]
    return torch.cat([angles.cos(), angles.sin()], dim=1)


def groups(channels):
    return next(g for g in (8, 4, 2, 1) if channels % g == 0)


class ResidualBlock(nn.Module):
    def __init__(self, incoming, outgoing, time_dim, dropout):
        super().__init__()
        self.norm1 = nn.GroupNorm(groups(incoming), incoming)
        self.conv1 = nn.Conv2d(incoming, outgoing, 3, padding=1)
        self.condition = nn.Sequential(nn.SiLU(), nn.Linear(time_dim, 2 * outgoing))
        self.norm2 = nn.GroupNorm(groups(outgoing), outgoing)
        self.dropout = nn.Dropout(dropout)
        self.conv2 = nn.Conv2d(outgoing, outgoing, 3, padding=1)
        self.skip = nn.Conv2d(incoming, outgoing, 1) if incoming != outgoing else nn.Identity()
        nn.init.zeros_(self.conv2.weight)
        nn.init.zeros_(self.conv2.bias)

    def forward(self, x, condition):
        h = self.conv1(F.silu(self.norm1(x)))
        scale, shift = self.condition(condition).chunk(2, dim=1)
        h = self.norm2(h) * (1 + scale[:, :, None, None]) + shift[:, :, None, None]#why (1+scale)? since initilized s=0 r=0
        h = self.conv2(self.dropout(F.silu(h)))
        return self.skip(x) + h


class SpatialAttention(nn.Module):
    def __init__(self, channels, heads=4):
        super().__init__()
        self.heads = heads
        self.norm = nn.GroupNorm(groups(channels), channels)
        self.qkv = nn.Conv1d(channels, channels * 3, 1)
        self.output = nn.Conv1d(channels, channels, 1)
        nn.init.zeros_(self.output.weight)
        nn.init.zeros_(self.output.bias)

    def forward(self, x):
        b, c, h, w = x.shape
        q, k, v = self.qkv(self.norm(x).flatten(2)).chunk(3, dim=1)
        q = q.reshape(b, self.heads, c // self.heads, h * w).transpose(2, 3)
        k = k.reshape(b, self.heads, c // self.heads, h * w).transpose(2, 3)
        v = v.reshape(b, self.heads, c // self.heads, h * w).transpose(2, 3)
        # Attention(Q,K,V) = softmax(Q*K^T/sqrt(d))*V.
        attended = F.scaled_dot_product_attention(q, k, v)
        attended = attended.transpose(2, 3).reshape(b, c, h * w)
        return x + self.output(attended).reshape(b, c, h, w)


class CompactUNet(nn.Module):
    """卷积去噪器：28→14→7→14→28，skip connection 保留笔画细节。"""
    def __init__(self, base_channels=32, time_dim=128, dropout=0.05):
        super().__init__()
        if base_channels < 4 or base_channels % 4 or time_dim < 4 or time_dim % 2:
            raise ValueError("base_channels must be a positive multiple of 4; time_dim must be even and >=4.")
        self.time_dim = time_dim
        self.time_mlp = nn.Sequential(nn.Linear(time_dim, 2 * time_dim), nn.SiLU(),
                                      nn.Linear(2 * time_dim, time_dim))
        self.label_embedding = nn.Embedding(11, time_dim)
        c = base_channels
        self.input = nn.Conv2d(1, c, 3, padding=1)
        self.enc1 = nn.ModuleList([ResidualBlock(c, c, time_dim, dropout) for _ in range(2)])
        self.down1 = nn.Conv2d(c, 2 * c, 3, stride=2, padding=1)
        self.enc2 = nn.ModuleList([ResidualBlock(2 * c, 2 * c, time_dim, dropout) for _ in range(2)])
        self.down2 = nn.Conv2d(2 * c, 3 * c, 3, stride=2, padding=1)
        self.mid1 = ResidualBlock(3 * c, 3 * c, time_dim, dropout)
        self.attention = SpatialAttention(3 * c)
        self.mid2 = ResidualBlock(3 * c, 3 * c, time_dim, dropout)
        self.up1 = nn.Conv2d(3 * c, 2 * c, 3, padding=1)
        self.dec1 = nn.ModuleList([ResidualBlock(4 * c, 2 * c, time_dim, dropout),
                                  ResidualBlock(2 * c, 2 * c, time_dim, dropout)])
        self.up2 = nn.Conv2d(2 * c, c, 3, padding=1)
        self.dec2 = nn.ModuleList([ResidualBlock(2 * c, c, time_dim, dropout),
                                  ResidualBlock(c, c, time_dim, dropout)])
        self.output_norm = nn.GroupNorm(groups(c), c)
        self.output = nn.Conv2d(c, 1, 3, padding=1)
        nn.init.zeros_(self.output.weight)
        nn.init.zeros_(self.output.bias)

    def forward(self, x, t, labels):
        # 时间嵌入告诉网络当前噪声强度，类别嵌入告诉网络要生成哪个数字。
        # 两者相加后注入每个残差块；输出形状仍是 [B,1,28,28] 的噪声。
        condition = self.time_mlp(timestep_embedding(t, self.time_dim)) + self.label_embedding(labels)
        h1 = self.input(x)
        for block in self.enc1:
            h1 = block(h1, condition)
        h2 = self.down1(h1)
        for block in self.enc2:
            h2 = block(h2, condition)
        h = self.mid1(self.down2(h2), condition)
        h = self.mid2(self.attention(h), condition)
        h = self.up1(F.interpolate(h, size=h2.shape[-2:], mode="nearest"))
        h = torch.cat([h, h2], dim=1)
        for block in self.dec1:
            h = block(h, condition)
        h = self.up2(F.interpolate(h, size=h1.shape[-2:], mode="nearest"))
        h = torch.cat([h, h1], dim=1)
        for block in self.dec2:
            h = block(h, condition)
        return self.output(F.silu(self.output_norm(h)))


def positional_embedding(side, width):
    y, x = torch.meshgrid(torch.arange(side), torch.arange(side), indexing="ij")
    frequencies = torch.exp(-math.log(10000.0) * torch.arange(width // 4) / max(width // 4 - 1, 1))
    x_angles = x.flatten()[:, None] * frequencies[None, :]
    y_angles = y.flatten()[:, None] * frequencies[None, :]
    return torch.cat([x_angles.sin(), x_angles.cos(), y_angles.sin(), y_angles.cos()], dim=1)[None]


class DiTBlock(nn.Module):
    def __init__(self, width, heads, mlp_ratio, dropout):
        super().__init__()
        self.heads = heads
        self.norm1 = nn.LayerNorm(width, elementwise_affine=False, eps=1e-6)
        self.qkv = nn.Linear(width, 3 * width)
        self.projection = nn.Linear(width, width)
        self.norm2 = nn.LayerNorm(width, elementwise_affine=False, eps=1e-6)
        self.mlp = nn.Sequential(nn.Linear(width, int(width * mlp_ratio)), nn.GELU(approximate="tanh"),
                                 nn.Dropout(dropout), nn.Linear(int(width * mlp_ratio), width))
        self.modulation = nn.Sequential(nn.SiLU(), nn.Linear(width, 6 * width))
        nn.init.zeros_(self.modulation[-1].weight)
        nn.init.zeros_(self.modulation[-1].bias)

    def forward(self, tokens, condition):
        shift1, scale1, gate1, shift2, scale2, gate2 = self.modulation(condition).chunk(6, dim=1)
        h = self.norm1(tokens) * (1 + scale1[:, None]) + shift1[:, None]
        b, n, d = h.shape
        qkv = self.qkv(h).reshape(b, n, 3, self.heads, d // self.heads).permute(2, 0, 3, 1, 4)
        q, k, v = qkv.unbind(dim=0)
        attended = F.scaled_dot_product_attention(q, k, v).transpose(1, 2).reshape(b, n, d)
        tokens = tokens + gate1[:, None] * self.projection(attended)
        h = self.norm2(tokens) * (1 + scale2[:, None]) + shift2[:, None]
        return tokens + gate2[:, None] * self.mlp(h)


class MNISTDiT(nn.Module):
    """Pixel-space DiT: 2x2 patches, 196 tokens, adaptive LayerNorm conditioning."""

    def __init__(self, width=128, depth=6, heads=4, mlp_ratio=3.0, patch_size=2, dropout=0.0):
        super().__init__()
        if width < 4 or width % 4 or heads < 1 or width % heads:
            raise ValueError("width must be divisible by 4 and heads.")
        if depth < 1 or patch_size < 1 or 28 % patch_size or mlp_ratio <= 0:
            raise ValueError("depth/ratio must be positive; patch_size must divide 28.")
        self.width, self.patch_size = width, patch_size
        self.patch_embedding = nn.Conv2d(1, width, patch_size, stride=patch_size)
        self.register_buffer("position", positional_embedding(28 // patch_size, width))
        self.time_mlp = nn.Sequential(nn.Linear(width, 2 * width), nn.SiLU(), nn.Linear(2 * width, width))
        self.label_embedding = nn.Embedding(11, width)
        self.blocks = nn.ModuleList([DiTBlock(width, heads, mlp_ratio, dropout) for _ in range(depth)])
        self.final_norm = nn.LayerNorm(width, elementwise_affine=False, eps=1e-6)
        self.final_modulation = nn.Sequential(nn.SiLU(), nn.Linear(width, 2 * width))
        self.output = nn.Linear(width, patch_size ** 2)
        nn.init.zeros_(self.final_modulation[-1].weight)
        nn.init.zeros_(self.final_modulation[-1].bias)
        nn.init.zeros_(self.output.weight)
        nn.init.zeros_(self.output.bias)

    def forward(self, x, t, labels):
        if x.shape[1:] != (1, 28, 28):
            raise ValueError("MNISTDiT expects [B,1,28,28].")
        # 28x28 / 2x2 = 196 个 token；位置编码让注意力知道图块所在坐标。
        tokens = self.patch_embedding(x).flatten(2).transpose(1, 2) + self.position
        condition = self.time_mlp(timestep_embedding(t, self.width)) + self.label_embedding(labels)
        for block in self.blocks:
            # adaLN-Zero 的门控初始为 0，起步时每块近似恒等映射。
            tokens = block(tokens, condition)
        shift, scale = self.final_modulation(condition).chunk(2, dim=1)
        patches = self.output(self.final_norm(tokens) * (1 + scale[:, None]) + shift[:, None])
        b = x.shape[0]
        p = self.patch_size
        side = 28 // p
        # [B,side,side,p,p] -> [B,1,28,28], keeping each patch's pixel order.
        return patches.reshape(b, side, side, p, p).permute(0, 1, 3, 2, 4).reshape(b, 1, 28, 28)


def build_model(config):
    kwargs = {key: value for key, value in config.items() if key != "arch"}
    if config["arch"] == "unet":
        return CompactUNet(**kwargs)
    if config["arch"] == "transformer":
        return MNISTDiT(**kwargs)
    raise ValueError(f"Unknown architecture: {config['arch']}")

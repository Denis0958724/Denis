"""LED indicator counter: MobileNetV3-Small features + two heads.

Input: float32 [N, 3, 80, 240] (letterboxed crop of the guide frame, ImageNet normalisation).
Outputs: `lit` logits over 0..5 lit segments, `total` logits over 2..5 segments.
"""
from __future__ import annotations

import torch
from torch import nn
from torchvision import models

LIT_CLASSES = 6        # 0..5
TOTAL_MIN, TOTAL_CLASSES = 2, 4   # 2..5


class LedCounter(nn.Module):
    def __init__(self, dropout: float = 0.2, pretrained: bool = True):
        super().__init__()
        w = models.MobileNet_V3_Small_Weights.IMAGENET1K_V1 if pretrained else None
        base = models.mobilenet_v3_small(weights=w)
        self.features = base.features            # 576 channels, stride 32
        self.pool = nn.AdaptiveAvgPool2d((1, 4))  # keep coarse left-to-right order
        self.neck = nn.Sequential(nn.Flatten(), nn.Linear(576 * 4, 384), nn.Hardswish(), nn.Dropout(dropout))
        self.lit = nn.Linear(384, LIT_CLASSES)
        self.total = nn.Linear(384, TOTAL_CLASSES)

    def forward(self, x: torch.Tensor):
        z = self.neck(self.pool(self.features(x)))
        return self.lit(z), self.total(z)


class LedCounterExport(nn.Module):
    """Single-output wrapper for ONNX: concatenated softmax probabilities [lit(6) | total(4)]."""

    def __init__(self, m: LedCounter):
        super().__init__()
        self.m = m

    def forward(self, x):
        a, b = self.m(x)
        return torch.cat([a.softmax(-1), b.softmax(-1)], dim=-1)

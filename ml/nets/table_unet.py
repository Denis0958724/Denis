"""Small U-Net for schedule tables: row boundaries, time-column boundaries and slot states.

Input: float32 [N, 3, H, W] (letterboxed RGB, ImageNet normalisation), H and W divisible by 16.
Output: [N, 6, H, W] logits: 0 row boundary, 1 column boundary (sigmoid each),
2..5 state classes background / on / off / maybe (softmax over these four).
Plain convolutions, batch norm, ReLU, max-pooling and nearest upsampling: exports to ONNX and runs
in onnxruntime-web and onnxruntime-react-native without custom operators.
"""
from __future__ import annotations

import torch
from torch import nn


def block(cin: int, cout: int) -> nn.Sequential:
    return nn.Sequential(
        nn.Conv2d(cin, cout, 3, padding=1, bias=False), nn.BatchNorm2d(cout), nn.ReLU(inplace=True),
        nn.Conv2d(cout, cout, 3, padding=1, bias=False), nn.BatchNorm2d(cout), nn.ReLU(inplace=True),
    )


class TableUNet(nn.Module):
    def __init__(self, ch=(16, 32, 64, 96, 128)):
        super().__init__()
        self.enc = nn.ModuleList()
        cin = 3
        for c in ch:
            self.enc.append(block(cin, c))
            cin = c
        self.pool = nn.MaxPool2d(2)
        # wide context at the bottom: dilated convolutions see a large part of the table at once
        def dilated(c: int, d: int) -> list[nn.Module]:
            return [nn.Conv2d(c, c, 3, padding=d, dilation=d, bias=False), nn.BatchNorm2d(c), nn.ReLU(inplace=True)]

        # Same nine layers in the same order as before, so trained checkpoints load unchanged.
        self.ctx = nn.Sequential(*dilated(ch[-1], 2), *dilated(ch[-1], 4), *dilated(ch[-1], 8))
        self.up = nn.Upsample(scale_factor=2, mode="nearest")
        self.dec = nn.ModuleList()
        for i in range(len(ch) - 1, 0, -1):
            self.dec.append(block(ch[i] + ch[i - 1], ch[i - 1]))
        self.head = nn.Conv2d(ch[0], 6, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        skips = []
        for i, e in enumerate(self.enc):
            x = e(x)
            if i < len(self.enc) - 1:
                skips.append(x)
                x = self.pool(x)
        x = self.ctx(x)
        for d in self.dec:
            x = d(torch.cat([self.up(x), skips.pop()], dim=1))
        return self.head(x)

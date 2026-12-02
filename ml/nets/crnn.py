"""Compact convolutional recognizer with CTC output for digits on displays, screenshots and tables.

Input: float32 [N, 1, 64, 192], grayscale scaled to 0..1 then normalized as (x - 0.5) / 0.5.
Output: log-probabilities [N, T=48, C] with C = 1 + len(CHARSET), index 0 is the CTC blank.

Only convolutions, batch norm, ReLU and pooling, so the ONNX graph runs on onnxruntime-web
(wasm) and onnxruntime-react-native without custom ops and quantizes cleanly to INT8.
"""
from __future__ import annotations

import torch
from torch import nn

CHARSET = "0123456789%.:-"
NUM_CLASSES = 1 + len(CHARSET)


def conv_bn(cin: int, cout: int, k=3, s=1, p=1, d=1) -> nn.Sequential:
    return nn.Sequential(nn.Conv2d(cin, cout, k, s, p, dilation=d, bias=False), nn.BatchNorm2d(cout), nn.ReLU(inplace=True))


class SeqBlock(nn.Module):
    """Residual dilated 1D convolution over the width axis (kept as Conv2d with 1xk kernels)."""

    def __init__(self, ch: int, dilation: int):
        super().__init__()
        self.conv = nn.Sequential(
            nn.Conv2d(ch, ch, (1, 3), padding=(0, dilation), dilation=(1, dilation), bias=False),
            nn.BatchNorm2d(ch), nn.ReLU(inplace=True),
            nn.Conv2d(ch, ch, 1, bias=False), nn.BatchNorm2d(ch),
        )
        self.act = nn.ReLU(inplace=True)

    def forward(self, x):
        return self.act(x + self.conv(x))


class DigitCRNN(nn.Module):
    def __init__(self, width: int = 1.0):
        super().__init__()
        c = [int(v * width) for v in (32, 64, 128, 192, 256)]
        self.features = nn.Sequential(
            conv_bn(1, c[0]), nn.MaxPool2d(2),                      # 32 x 96
            conv_bn(c[0], c[1]), nn.MaxPool2d(2),                   # 16 x 48
            conv_bn(c[1], c[2]), conv_bn(c[2], c[2]), nn.MaxPool2d((2, 1)),   # 8 x 48
            conv_bn(c[2], c[3]), conv_bn(c[3], c[3]), nn.MaxPool2d((2, 1)),   # 4 x 48
            conv_bn(c[3], c[4], k=(4, 3), p=(0, 1)),                # 1 x 48
        )
        self.seq = nn.Sequential(*[SeqBlock(c[4], d) for d in (1, 2, 4, 1)])
        self.head = nn.Conv2d(c[4], NUM_CLASSES, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        f = self.seq(self.features(x))          # N, C, 1, T
        logits = self.head(f).squeeze(2)        # N, K, T
        return logits.permute(0, 2, 1).log_softmax(-1)  # N, T, K


def encode(text: str) -> list[int]:
    return [CHARSET.index(c) + 1 for c in text if c in CHARSET]


def greedy_decode(logp: torch.Tensor) -> list[tuple[str, float]]:
    """Best-path CTC decoding. Confidence = minimum max-probability over emitted characters."""
    probs, idx = logp.exp().max(-1)  # N, T
    out = []
    for p_row, i_row in zip(probs.tolist(), idx.tolist()):
        s, conf, prev = [], 1.0, 0
        for p, i in zip(p_row, i_row):
            if i != 0 and i != prev:
                s.append(CHARSET[i - 1])
                conf = min(conf, p)
            prev = i
        out.append(("".join(s), conf if s else 0.0))
    return out

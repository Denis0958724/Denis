"""Photometric and geometric augmentations shared by the synthetic generators.

All functions take and return uint8 numpy arrays (H, W, 3) in RGB order and use an
explicit numpy Generator, so every generator stays reproducible with a fixed seed.
"""
from __future__ import annotations

import cv2
import numpy as np


def rand_perspective(img: np.ndarray, rng: np.random.Generator, strength: float = 0.08,
                     border_value=(0, 0, 0)) -> tuple[np.ndarray, np.ndarray]:
    """Random perspective warp. Returns the warped image and the 3x3 matrix."""
    h, w = img.shape[:2]
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    jitter = rng.uniform(-strength, strength, size=(4, 2)) * np.float32([w, h])
    dst = (src + jitter).astype(np.float32)
    m = cv2.getPerspectiveTransform(src, dst)
    out = cv2.warpPerspective(img, m, (w, h), flags=cv2.INTER_LINEAR,
                              borderMode=cv2.BORDER_CONSTANT, borderValue=border_value)
    return out, m


def rand_rotate(img: np.ndarray, rng: np.random.Generator, max_deg: float = 5.0,
                border_value=(0, 0, 0)) -> np.ndarray:
    h, w = img.shape[:2]
    ang = rng.uniform(-max_deg, max_deg)
    m = cv2.getRotationMatrix2D((w / 2, h / 2), ang, 1.0)
    return cv2.warpAffine(img, m, (w, h), flags=cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_CONSTANT, borderValue=border_value)


def gaussian_blur(img: np.ndarray, rng: np.random.Generator, max_sigma: float = 1.5) -> np.ndarray:
    s = rng.uniform(0.0, max_sigma)
    if s < 0.3:
        return img
    return cv2.GaussianBlur(img, (0, 0), s)


def motion_blur(img: np.ndarray, rng: np.random.Generator, max_len: int = 7) -> np.ndarray:
    n = int(rng.integers(1, max_len + 1))
    if n < 3:
        return img
    k = np.zeros((n, n), np.float32)
    k[n // 2, :] = 1.0
    m = cv2.getRotationMatrix2D((n / 2 - 0.5, n / 2 - 0.5), rng.uniform(0, 180), 1.0)
    k = cv2.warpAffine(k, m, (n, n))
    k /= max(k.sum(), 1e-6)
    return cv2.filter2D(img, -1, k)


def color_jitter(img: np.ndarray, rng: np.random.Generator, b: float = 0.3, c: float = 0.3,
                 gamma: float = 0.3, tint: float = 0.08) -> np.ndarray:
    x = img.astype(np.float32) / 255.0
    x = x * rng.uniform(1 - c, 1 + c) + rng.uniform(-b, b) * 0.5
    x = x * (1.0 + rng.uniform(-tint, tint, size=(1, 1, 3)).astype(np.float32))
    x = np.clip(x, 0, 1) ** rng.uniform(1 - gamma, 1 + gamma)
    return (np.clip(x, 0, 1) * 255).astype(np.uint8)


def add_noise(img: np.ndarray, rng: np.random.Generator, max_std: float = 12.0) -> np.ndarray:
    std = rng.uniform(0, max_std)
    if std < 1:
        return img
    n = rng.normal(0, std, size=img.shape).astype(np.float32)
    if rng.random() < 0.5:  # luminance-only noise, like a phone sensor in the dark
        n = np.repeat(n[..., :1], 3, axis=2)
    return np.clip(img.astype(np.float32) + n, 0, 255).astype(np.uint8)


def jpeg(img: np.ndarray, rng: np.random.Generator, q_min: int = 30, q_max: int = 95) -> np.ndarray:
    q = int(rng.integers(q_min, q_max + 1))
    ok, buf = cv2.imencode(".jpg", cv2.cvtColor(img, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, q])
    if not ok:
        return img
    return cv2.cvtColor(cv2.imdecode(buf, cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)


def glare(img: np.ndarray, rng: np.random.Generator, max_strength: float = 0.6) -> np.ndarray:
    """Soft elliptical specular highlight, like a lamp reflected in a glossy case or screen."""
    h, w = img.shape[:2]
    cy, cx = rng.uniform(0, h), rng.uniform(0, w)
    ry, rx = rng.uniform(0.1, 0.6) * h, rng.uniform(0.1, 0.6) * w
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = ((yy - cy) / ry) ** 2 + ((xx - cx) / rx) ** 2
    mask = np.exp(-d * rng.uniform(1.0, 3.0))[..., None]
    s = rng.uniform(0.1, max_strength)
    x = img.astype(np.float32) + mask * s * 255
    return np.clip(x, 0, 255).astype(np.uint8)


def vignette(img: np.ndarray, rng: np.random.Generator, max_strength: float = 0.5) -> np.ndarray:
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = ((yy - h / 2) / (h / 2)) ** 2 + ((xx - w / 2) / (w / 2)) ** 2
    s = rng.uniform(0, max_strength)
    mask = 1.0 - s * np.clip(d / 2, 0, 1)
    return np.clip(img.astype(np.float32) * mask[..., None], 0, 255).astype(np.uint8)


def low_light(img: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Dark room photographed with a phone: dim, warm or cold cast, strong noise."""
    x = img.astype(np.float32) * rng.uniform(0.25, 0.6)
    x = x * (1.0 + rng.uniform(-0.15, 0.15, size=(1, 1, 3)).astype(np.float32))
    x = np.clip(x, 0, 255).astype(np.uint8)
    return add_noise(x, rng, max_std=18)


def moire(img: np.ndarray, rng: np.random.Generator, max_strength: float = 0.12) -> np.ndarray:
    """Interference pattern that appears when a phone camera shoots another screen."""
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    f = rng.uniform(0.15, 0.45)
    a = rng.uniform(0, np.pi)
    pattern = np.sin((xx * np.cos(a) + yy * np.sin(a)) * f * 2 * np.pi)
    s = rng.uniform(0, max_strength)
    x = img.astype(np.float32) * (1 + s * pattern[..., None])
    return np.clip(x, 0, 255).astype(np.uint8)


def photo_pipeline(img: np.ndarray, rng: np.random.Generator, *, perspective: float = 0.06,
                   screen: bool = False, border_value=(0, 0, 0), max_rot: float = 4.0,
                   allow_low_light: bool = True,
                   aux: np.ndarray | None = None) -> np.ndarray | tuple[np.ndarray, np.ndarray]:
    """A random chain that turns a clean render into something that looks like a phone photo.

    `aux` is an optional uint8 mask stack (H, W, C) used by the LED generator to know where the
    indicator segments ended up: every geometric step is applied to it with nearest-neighbour
    interpolation, photometric steps (light, colour, blur, noise, JPEG) leave it untouched.
    With `aux` set the function returns (img, aux) instead of img; the random stream and the
    image are exactly the same as without it.
    """
    h, w = img.shape[:2]
    if rng.random() < 0.7:
        img, m = rand_perspective(img, rng, perspective, border_value)
        if aux is not None:
            aux = cv2.warpPerspective(aux, m, (w, h), flags=cv2.INTER_NEAREST,
                                      borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    if rng.random() < 0.5 and max_rot > 0:
        if aux is None:
            img = rand_rotate(img, rng, max_rot, border_value)
        else:  # same random draw as rand_rotate, but the mask follows the pixels
            ang = rng.uniform(-max_rot, max_rot)
            m = cv2.getRotationMatrix2D((w / 2, h / 2), ang, 1.0)
            img = cv2.warpAffine(img, m, (w, h), flags=cv2.INTER_LINEAR,
                                 borderMode=cv2.BORDER_CONSTANT, borderValue=border_value)
            aux = cv2.warpAffine(aux, m, (w, h), flags=cv2.INTER_NEAREST,
                                 borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    if screen and rng.random() < 0.5:
        img = moire(img, rng)
    if rng.random() < 0.3:
        img = glare(img, rng)
    if rng.random() < 0.3:
        img = vignette(img, rng)
    if allow_low_light and rng.random() < 0.25:
        img = low_light(img, rng)
    img = color_jitter(img, rng)
    if rng.random() < 0.5:
        img = gaussian_blur(img, rng)
    elif rng.random() < 0.3:
        img = motion_blur(img, rng)
    img = add_noise(img, rng)
    if rng.random() < 0.8:
        img = jpeg(img, rng)
    return img if aux is None else (img, aux)

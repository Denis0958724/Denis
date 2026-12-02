"""Face check for dataset images (privacy filter), OpenCV YuNet.

Model: face_detection_yunet_2023mar.onnx from github.com/opencv/opencv_zoo (MIT license),
stored outside git in data/_models/. Expected sha256 is checked before use.

    from faces import max_face_score
    score = max_face_score(pil_image)   # 0.0 if no face, else best detection score in [0, 1]
"""
import hashlib
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
MODEL = ROOT / "data" / "_models" / "face_detection_yunet_2023mar.onnx"
SHA256 = "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"
URL = "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"

_det = None


def _detector():
    global _det
    if _det is None:
        if not MODEL.exists():
            raise FileNotFoundError(f"download {URL} to {MODEL}")
        data = MODEL.read_bytes()
        if hashlib.sha256(data).hexdigest() != SHA256:
            raise ValueError(f"sha256 mismatch for {MODEL}")
        # loaded from memory: OpenCV cannot open files on paths with Cyrillic characters
        _det = cv2.FaceDetectorYN.create("onnx", np.frombuffer(data, np.uint8), np.array([], np.uint8),
                                         (320, 320), 0.6, 0.3, 50)
    return _det


def max_face_score(pil_image) -> float:
    """Best face score on the image (downscaled to <= 640 px). 0.0 when no face is found."""
    img = np.asarray(pil_image.convert("RGB"))[:, :, ::-1]
    h, w = img.shape[:2]
    s = min(1.0, 640 / max(h, w))
    if s < 1.0:
        img = cv2.resize(img, (max(1, round(w * s)), max(1, round(h * s))), interpolation=cv2.INTER_AREA)
    h, w = img.shape[:2]
    det = _detector()
    det.setInputSize((w, h))
    _, faces = det.detect(np.ascontiguousarray(img))
    if faces is None or len(faces) == 0:
        return 0.0
    return float(faces[:, -1].max())

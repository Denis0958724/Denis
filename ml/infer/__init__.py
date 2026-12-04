"""Server-side fallback inference with the same ONNX models and preprocessing as the app.

Used by server /v1/infer/* when on-device inference is not available (CONTRACTS section 5).
Depends only on numpy, opencv-python-headless and onnxruntime (no torch), so the server venv can
import it from the project root: `from ml.infer import Recognizer, decode_image`.
"""
from .runtime import Recognizer, decode_image  # noqa: F401

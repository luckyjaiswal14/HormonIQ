"""Ultrasound image loading + preprocessing (research methodology) + quality checks.

Inference path (deterministic):  resize 224x224 -> bilateral filter (d=5, sigma=75) -> CLAHE (clip 2.0, 8x8) -> normalise
Training-only path: `augment_for_training` (rotation ±15°, translation ±10 %, horizontal flip). It is never called at inference.
"""
from __future__ import annotations

import io
from dataclasses import dataclass

import cv2
import numpy as np
from PIL import Image

IMG_SIZE = 224
IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
IMAGENET_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)

ALLOWED_FORMATS = {"png", "jpg", "jpeg", "dcm"}
_MAGIC = {"png": b"\x89PNG\r\n\x1a\n", "jpg": b"\xff\xd8\xff"}


class ImageError(ValueError):
    pass


def sniff_format(data: bytes) -> str:
    if data.startswith(_MAGIC["png"]):
        return "png"
    if data.startswith(_MAGIC["jpg"]):
        return "jpg"
    if len(data) > 132 and data[128:132] == b"DICM":
        return "dcm"
    raise ImageError("Unrecognised file content. Only PNG, JPG/JPEG and DICOM files are accepted.")


def load_grayscale(data: bytes) -> tuple[np.ndarray, dict]:
    """Decode bytes -> uint8 grayscale array. For DICOM, PHI-bearing tags are never read into the returned metadata."""
    fmt = sniff_format(data)
    meta: dict = {}
    if fmt == "dcm":
        import pydicom
        try:
            ds = pydicom.dcmread(io.BytesIO(data), force=False)
            arr = ds.pixel_array.astype(np.float32)
        except Exception as e:  # noqa: BLE001
            raise ImageError(f"DICOM could not be decoded ({type(e).__name__}). Compressed transfer syntaxes may need extra codecs.") from e
        if arr.ndim == 3:  # multi-frame or colour: take first frame / luminance
            arr = arr[0] if arr.shape[-1] not in (3, 4) else arr[..., :3].mean(-1)
        lo, hi = float(arr.min()), float(arr.max())
        arr = ((arr - lo) / (hi - lo + 1e-9) * 255).astype(np.uint8)
        meta = {k: str(getattr(ds, k)) for k in ("Modality", "Rows", "Columns", "PhotometricInterpretation", "BitsAllocated") if hasattr(ds, k)}
        if hasattr(ds, "PixelSpacing"):
            meta["PixelSpacing"] = [float(x) for x in ds.PixelSpacing]
        return arr, {"format": "dcm", "dicom": meta}
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except Exception as e:  # noqa: BLE001
        raise ImageError("The image file is corrupt or cannot be decoded.") from e
    return np.asarray(img.convert("L"), dtype=np.uint8), {"format": fmt}


def preprocess(gray: np.ndarray) -> dict[str, np.ndarray]:
    """Deterministic inference preprocessing. Returns each stage so the UI can display the real intermediate images."""
    resized = cv2.resize(gray, (IMG_SIZE, IMG_SIZE), interpolation=cv2.INTER_AREA)
    filtered = cv2.bilateralFilter(resized, d=5, sigmaColor=75, sigmaSpace=75)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(filtered)
    return {"resized": resized, "bilateral": filtered, "clahe": clahe}


def to_model_tensor(clahe_img: np.ndarray) -> np.ndarray:
    """uint8 (224,224) -> float32 (3,224,224), ImageNet-normalised (grayscale replicated across channels)."""
    x = clahe_img.astype(np.float32) / 255.0
    x = np.stack([x, x, x], axis=-1)
    x = (x - IMAGENET_MEAN) / IMAGENET_STD
    return np.ascontiguousarray(x.transpose(2, 0, 1))


def augment_for_training(img: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """TRAINING ONLY spatial augmentation (±15° rotation, ±10 % translation, horizontal flip)."""
    h, w = img.shape[:2]
    ang = rng.uniform(-15, 15)
    tx, ty = rng.uniform(-0.1, 0.1) * w, rng.uniform(-0.1, 0.1) * h
    M = cv2.getRotationMatrix2D((w / 2, h / 2), ang, 1.0)
    M[:, 2] += (tx, ty)
    out = cv2.warpAffine(img, M, (w, h), borderMode=cv2.BORDER_REFLECT)
    return out[:, ::-1].copy() if rng.random() < 0.5 else out


@dataclass
class Quality:
    status: str  # pass | warn | fail
    metrics: dict
    reasons: list[str]


def quality_check(gray: np.ndarray) -> Quality:
    """Heuristic technical-quality screen (focus, contrast, exposure, resolution). Thresholds are engineering heuristics, not clinical standards."""
    h, w = gray.shape
    lap = float(cv2.Laplacian(cv2.resize(gray, (IMG_SIZE, IMG_SIZE), interpolation=cv2.INTER_AREA), cv2.CV_64F).var())
    mean, std = float(gray.mean()), float(gray.std())
    sat_dark, sat_bright = float((gray < 5).mean()), float((gray > 250).mean())
    hist = np.bincount(gray.ravel(), minlength=256).astype(float)
    p = hist / hist.sum()
    entropy = float(-(p[p > 0] * np.log2(p[p > 0])).sum())
    metrics = dict(width=w, height=h, sharpness_laplacian_var=round(lap, 2), mean_intensity=round(mean, 1), contrast_std=round(std, 1),
                   fraction_black=round(sat_dark, 3), fraction_saturated=round(sat_bright, 3), entropy_bits=round(entropy, 2))
    reasons, fails = [], 0
    if min(h, w) < 128:
        reasons.append(f"Low resolution ({w}×{h}); the image is upsampled less than half-way to 224 px."); fails += 1
    if std < 15:
        reasons.append("Very low contrast; the scan may be blank or heavily over/under-exposed."); fails += 1
    elif std < 30:
        reasons.append("Low contrast.")
    if lap < 15:
        reasons.append("Image appears blurry or lacks fine texture.")
    if mean < 25 or mean > 230:
        reasons.append("Extreme overall brightness."); fails += 1
    if sat_bright > 0.2:
        reasons.append("A large fraction of pixels is saturated (annotations or overexposure?).")
    if entropy < 4.0:
        reasons.append("Low information content (entropy).")
    status = "fail" if fails else ("warn" if reasons else "pass")
    return Quality(status, metrics, reasons)


def candidate_regions(clahe_img: np.ndarray) -> dict:
    """EXPLORATORY classical-CV overlay: dark, roughly round blobs in the preprocessed image.

    This is NOT a validated follicle detector and NOT a follicle count. It only visualises dark connected regions
    of plausible size so users can see the image-processing pipeline working. It is never fed into the risk model.
    """
    blur = cv2.GaussianBlur(clahe_img, (5, 5), 0)
    thr = cv2.adaptiveThreshold(blur, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 31, 8)
    thr = cv2.morphologyEx(thr, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    cnts, _ = cv2.findContours(thr, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    regions = []
    for c in cnts:
        a = cv2.contourArea(c)
        per = cv2.arcLength(c, True)
        if 30 <= a <= 1500 and per > 0 and 4 * np.pi * a / per**2 > 0.55:
            (x, y), r = cv2.minEnclosingCircle(c)
            regions.append({"x": round(float(x), 1), "y": round(float(y), 1), "radius_px": round(float(r), 1), "area_px": round(float(a), 1)})
    overlay = cv2.cvtColor(clahe_img, cv2.COLOR_GRAY2BGR)
    for r in regions:
        cv2.circle(overlay, (int(r["x"]), int(r["y"])), max(2, int(r["radius_px"])), (255, 200, 60), 1)
    return {"n_regions": len(regions), "regions": regions[:200], "overlay": overlay,
            "disclaimer": "Exploratory classical image-processing overlay (dark round regions). Not a validated follicle count; not used by the risk model."}


def encode_png(img: np.ndarray) -> bytes:
    ok, buf = cv2.imencode(".png", img)
    if not ok:
        raise ImageError("PNG encoding failed")
    return buf.tobytes()


def synthetic_phantom(seed: int = 0, n_follicles: int = 12) -> np.ndarray:
    """Procedural ultrasound-LIKE phantom (speckle + dark ellipses). SYNTHETIC; for pipeline demonstration only."""
    rng = np.random.default_rng(seed)
    H = W = 400
    yy, xx = np.mgrid[:H, :W]
    base = 70 + 40 * np.exp(-(((xx - 200) / 150) ** 2 + ((yy - 200) / 110) ** 2))
    img = base.astype(np.float32)
    for _ in range(n_follicles):
        cx, cy = rng.uniform(90, 310), rng.uniform(110, 290)
        rx, ry = rng.uniform(6, 14), rng.uniform(6, 14)
        mask = (((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2) < 1
        img[mask] *= 0.35
    speckle = rng.gamma(shape=4.0, scale=0.25, size=(H, W))
    img = img * speckle
    cone = ((xx - 200) ** 2 / 190**2 + (yy - 0) ** 2 / 400**2) <= 1
    img = np.where(cone, img, 0)
    img = cv2.GaussianBlur(img, (0, 0), 1.2)
    out = np.clip(img, 0, 255).astype(np.uint8)
    cv2.putText(out, "SYNTHETIC PHANTOM", (95, 385), cv2.FONT_HERSHEY_SIMPLEX, 0.6, 255, 1, cv2.LINE_AA)
    return out

"""A trained checkpoint dropped into MODEL_DIR must be picked up without code changes."""
import numpy as np
import torch

from app.config import get_settings
from app.ml.networks import MultimodalPCOSNet
from app.ml.risk_model import CHECKPOINT_NAME, DEMO_FEATURES, get_active_model


def test_registered_checkpoint_replaces_demo_model(tmp_path, monkeypatch):
    names = list(DEMO_FEATURES)[:6]
    net = MultimodalPCOSNet(len(names), embed_dim=16, backbone="tiny", n_heads=2)
    ref = np.random.default_rng(0).normal(size=(60, len(names)))
    torch.save({"config": {"embed_dim": 16, "backbone": "tiny", "n_heads": 2}, "state_dict": net.state_dict(), "feature_names": names, "preprocessor": None,
                "reference_sample": ref, "meta": {"name": "unit-test-ckpt", "version": "0.1", "clinically_validated": False}}, tmp_path / CHECKPOINT_NAME)
    monkeypatch.setattr(get_settings(), "model_dir", str(tmp_path))
    m = get_active_model()
    assert m.info.kind == "trained" and m.info.name == "unit-test-ckpt"
    out = m.predict({names[0]: 1.0, names[1]: 2.0, names[2]: 0.5, names[3]: 1.0})
    assert out.output_kind == "trained_model" and 0 <= out.score <= 1 and out.missing
    from app.ml import xai
    assert xai.gradcam_status()["available"] is True
    assert xai.local_shap({names[0]: 1.0, names[1]: 2.0, names[2]: 0.5})["status"] == "ok"

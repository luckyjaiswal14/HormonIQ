import numpy as np
import pandas as pd
import pytest
import torch
from scipy.stats import skew

from app.ml import image_preprocessing as ip
from app.ml import networks as nw
from app.ml import twin as tw
from app.ml.tabular_preprocessing import FeatureSpec, FeatureValidationError, TabularPreprocessor, balanced_cv_scores, dataset_version
from app.ml.xai import GradCAMPlusPlus


def _df(n=120, seed=0):
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({"amh": rng.lognormal(1.2, 0.8, n), "bmi": rng.normal(26, 4, n), "cycle": rng.choice(["regular", "irregular"], n)})
    df.loc[rng.choice(n, 15, replace=False), "bmi"] = np.nan
    return df


SPEC = FeatureSpec(numeric=["amh", "bmi"], categorical={"cycle": ["regular", "irregular"]}, ranges={"bmi": (10, 70)})


def test_tabular_pipeline_imputes_transforms_and_scales():
    df = _df(); pre = TabularPreprocessor(SPEC).fit(df); X = pre.transform(df)
    assert X.shape == (120, 4) and np.isfinite(X).all()
    assert abs(X[:, 0].mean()) < 1e-6 and abs(X[:, 0].std() - 1) < 1e-2          # z-score
    assert "amh" in pre.skewed_cols_ and abs(skew(X[:, 0])) < abs(skew(df["amh"]))  # Yeo-Johnson reduced skew
    assert pre.imputer_.n_neighbors == 5


def test_transform_never_changes_row_count_so_no_smote_on_patient_records():
    df = _df(); pre = TabularPreprocessor(SPEC).fit(df)
    assert pre.transform(df.iloc[:1]).shape[0] == 1


def test_feature_validation_rejects_implausible_values_and_unknown_categories():
    bad = _df().assign(bmi=500.0)
    with pytest.raises(FeatureValidationError):
        TabularPreprocessor(SPEC).fit(bad)
    with pytest.raises(FeatureValidationError):
        TabularPreprocessor(SPEC).fit(_df().assign(cycle="weird"))


def test_dataset_version_is_content_addressed():
    a, b = _df(), _df(seed=1)
    assert dataset_version(a, SPEC) == dataset_version(a.copy(), SPEC) != dataset_version(b, SPEC)


def test_smote_runs_inside_folds_only():
    from sklearn.linear_model import LogisticRegression
    rng = np.random.default_rng(0)
    X = np.vstack([rng.normal(0, 1, (80, 3)), rng.normal(1.5, 1, (20, 3))]); y = np.r_[np.zeros(80), np.ones(20)]
    scores = balanced_cv_scores(X, y, LogisticRegression(), n_splits=5)
    assert len(scores) == 5 and scores.mean() > 0.6


def test_image_preprocessing_is_deterministic_and_224():
    img = ip.synthetic_phantom(1)
    a, b = ip.preprocess(img), ip.preprocess(img)
    assert a["clahe"].shape == (224, 224) and np.array_equal(a["clahe"], b["clahe"])
    t = ip.to_model_tensor(a["clahe"]); assert t.shape == (3, 224, 224) and t.dtype == np.float32


def test_training_augmentation_is_separate_and_random():
    img = ip.preprocess(ip.synthetic_phantom(1))["clahe"]
    rng = np.random.default_rng(0)
    assert not np.array_equal(ip.augment_for_training(img, rng), ip.augment_for_training(img, rng))
    assert np.array_equal(ip.preprocess(ip.synthetic_phantom(1))["clahe"], img)  # inference path untouched


def test_quality_check_flags_blank_and_passes_phantom():
    assert ip.quality_check(np.zeros((300, 300), np.uint8)).status == "fail"
    assert ip.quality_check(ip.synthetic_phantom(2)).status in ("pass", "warn")


def test_sniff_rejects_non_images():
    with pytest.raises(ip.ImageError):
        ip.sniff_format(b"MZ\x90\x00 definitely not an image")


def test_cross_attention_shapes_and_softmax_rows():
    att = nw.MultiHeadCrossAttention(d_model=32, d_img=16, n_heads=4)
    ctx, w = att(torch.randn(3, 32), torch.randn(3, 7, 16), return_weights=True)
    assert ctx.shape == (3, 32) and w.shape == (3, 4, 1, 7)
    assert torch.allclose(w.sum(-1), torch.ones(3, 4, 1), atol=1e-5)


def test_multimodal_net_handles_missing_image_explicitly():
    net = nw.MultimodalPCOSNet(10, embed_dim=32, backbone="tiny", n_heads=4).eval()
    p_tab, _ = net(torch.randn(2, 10)); p_both, z = net(torch.randn(2, 10), torch.randn(2, 3, 64, 64))
    assert p_tab.shape == p_both.shape == (2,) and z.shape == (2, 32)
    with pytest.raises(ValueError):
        net(torch.randn(2, 9))  # wrong feature count -> shape check
    with pytest.raises(ValueError):
        net(torch.full((2, 10), float("nan")))  # NaN must be imputed first, never silently accepted


def test_resnet50_embedding_is_2048d():
    enc = nw.VisionEncoder("resnet50").eval()
    h, tokens = enc(torch.randn(1, 3, 224, 224))
    assert h.shape == (1, 2048) and tokens.shape == (1, 49, 2048)


def test_joint_loss_and_gru_rollout():
    net = nw.GRUTwinNet(z_dim=16)
    traj = net.rollout(torch.randn(2, 8), torch.randn(2, 6, 5), torch.randn(2, 16)); assert traj.shape == (2, 6, 8)
    loss = nw.joint_loss(torch.tensor([1., 0.]), torch.tensor([.8, .3]), torch.zeros(2, 8), torch.ones(2, 8), net.parameters())
    assert torch.isfinite(loss) and loss.item() > 0.5  # includes 0.5*MSE(=1)


def test_gradcam_pp_on_tiny_cnn_yields_normalised_map():
    cnn = torch.nn.Sequential(torch.nn.Conv2d(1, 4, 3, padding=1), torch.nn.ReLU(), torch.nn.Conv2d(4, 4, 3, padding=1), torch.nn.ReLU(),
                              torch.nn.AdaptiveAvgPool2d(1), torch.nn.Flatten(), torch.nn.Linear(4, 1))
    cam = GradCAMPlusPlus(cnn[2])
    try:
        out = cnn(torch.randn(1, 1, 16, 16, requires_grad=True)); m = cam(out.sum())
    finally:
        cam.remove()
    assert m.shape == (1, 16, 16) and m.min() >= 0 and m.max() <= 1 + 1e-6


STATE = dict(amh=7.0, lh=12.0, fsh=5.0, testosterone=60.0, glucose=95.0, insulin=18.0, homa_ir=95 * 18 / 405, bmi=29.0)


def test_baseline_twin_is_deterministic_and_baseline_scenario_is_flat():
    e = tw.BaselineTwinEngine()
    a = e.forecast(STATE, {}, tw.ScenarioParams(), None); b = e.forecast(STATE, {}, tw.ScenarioParams(), None)
    assert a == b
    for k in tw.STATE_KEYS:
        assert a["series"][k]["mean"][0] == pytest.approx(a["series"][k]["mean"][-1], rel=1e-3)


def test_research_scenario_reduces_insulin_homa_and_bmi_consistently():
    e = tw.BaselineTwinEngine()
    r = e.forecast(STATE, {}, tw.ScenarioParams(glycemic_load_change_pct=-30, activity_delta_met_min=1000), None)
    s = r["series"]
    assert s["insulin"]["mean"][-1] < s["insulin"]["mean"][0] and s["bmi"]["mean"][-1] < s["bmi"]["mean"][0]
    for i in range(7):  # HOMA-IR always equals glucose*insulin/405
        assert s["homa_ir"]["mean"][i] == pytest.approx(s["glucose"]["mean"][i] * s["insulin"]["mean"][i] / 405, rel=1e-3)
    assert r["series"]["insulin"]["lo"][-1] < r["series"]["insulin"]["mean"][-1] < r["series"]["insulin"]["hi"][-1]
    assert r["series"]["insulin"]["lo"][0] == r["series"]["insulin"]["hi"][0]  # observed state has no band
    assert any("not fitted" in a for a in r["assumptions"])


def test_twin_state_and_control_dimensions():
    assert len(tw.STATE_KEYS) == 8 and len(tw.CONTROL_KEYS) == 5

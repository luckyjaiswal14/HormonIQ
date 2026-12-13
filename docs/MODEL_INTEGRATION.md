# Plugging in a trained model

HormonIQ ships **no trained model**. Out of the box it uses `DemoRiskModel`, a fixed-weight transparent scorer whose output is labelled
"DEMONSTRATION ESTIMATE" everywhere (UI, API, PDF). When a checkpoint is present the app switches to it automatically and the demo label disappears;
the Grad-CAM++ view becomes available only in that case. No heatmap is ever produced without a trained network.

## Risk model: `backend/model_store/multimodal_pcos.pt`

A `torch.save` dict with:

| key | meaning |
|---|---|
| `config` | `{embed_dim:128, backbone:"resnet50", n_heads:4, attend_over:"gap"}` (see `app/ml/networks.py::MultimodalPCOSNet`) |
| `state_dict` | weights for `MultimodalPCOSNet(len(feature_names), ...)` |
| `feature_names` | ordered list of tabular feature keys (the keys used in `app/health_spec.py`) |
| `preprocessor` or `preprocessor_file` | fitted imputer/scaler (sklearn/joblib) applied to the tabular row |
| `reference_sample` | training-data background array (n x features) used by SHAP/LIME |
| `meta` | `{name, version, description, trained_on, metrics...}` shown on the model card |

Restart the API; `GET /api/research/model-card` shows what was loaded. If loading fails the log says why and the app falls back to the demo model.

**Security:** the loader uses `torch.load(weights_only=False)` (needed for the preprocessor object). Only load checkpoints you produced yourself; a malicious pickle executes code.

## Twin forecaster: `backend/model_store/twin_gru.pt`
If present, `GRUTwinEngine` (`GRUTwinNet`) replaces the deterministic `BaselineTwinEngine`. Otherwise the baseline (illustrative coefficients, 3-month metabolic and 6-month weight time constants) is used and flagged as such.

## Before you trust a checkpoint
Report patient-level splits (no scan or patient in more than one split), the data source and size, calibration, external validation, and subgroup performance. The source paper does not describe these; do not present this app's output as validation of that work.

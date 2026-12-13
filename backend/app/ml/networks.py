"""Multimodal PCOS architecture (PyTorch) following the research formulation.

    h_tab  = ReLU(W_t x_tab + b_t)                                  (Eq. 1)   tabular encoder (dense, ReLU, dropout)
    h_img  = GAP(F_img)           in R^2048 (ResNet-50)             (Eq. 2)   vision encoder
    Q = W_Q h_tab ; K = W_K h_img ; V = W_V h_img                   (Eq. 3)
    A_cross = softmax(Q K^T / sqrt(d_k)) V                          (Eq. 4)   multi-head cross-attention
    g = sigmoid(W_g1 h_tab + W_g2 A_cross + b_g)                    (Eq. 5)
    z_fused = g * (W_f1 h_tab) + (1-g) * (W_f2 A_cross)             (Eq. 6)   gated residual fusion
    y_hat = sigmoid(W_y [z_fused || S_t] + b_y)                     (Eq. 8)   risk head
    L_total = BCE + 0.5 * MSE(S_{t+1}) + 1e-4 * ||theta||^2         (Eq. 9)

IMPORTANT: this module defines the architecture only. No trained weights ship with this repository; until a trained
checkpoint is registered (docs/MODEL_INTEGRATION.md) the application uses a transparent demo predictor instead.

Missing modalities are handled explicitly: if no image is supplied the cross-attention branch is skipped and the
fusion gate is fixed to the tabular path (g = 1). Nothing is imputed with fabricated measurements.
"""
from __future__ import annotations

import math
from typing import Callable

import torch
import torch.nn as nn
import torch.nn.functional as F


def _check(t: torch.Tensor, shape: tuple[int | None, ...], name: str) -> None:
    ok = t.dim() == len(shape) and all(s is None or s == d for s, d in zip(shape, t.shape))
    if not ok:
        raise ValueError(f"{name}: expected shape {shape}, got {tuple(t.shape)}")


class TabularEncoder(nn.Module):
    """Structured clinical/hormonal/lifestyle/psychological features -> shared embedding space (default 128-D)."""

    def __init__(self, in_features: int, embed_dim: int = 128, hidden: int = 256, dropout: float = 0.2):
        super().__init__()
        self.in_features, self.embed_dim = in_features, embed_dim
        self.net = nn.Sequential(
            nn.Linear(in_features, hidden), nn.ReLU(), nn.Dropout(dropout),
            nn.Linear(hidden, embed_dim), nn.ReLU(), nn.Dropout(dropout),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        _check(x, (None, self.in_features), "x_tab")
        if not torch.isfinite(x).all():
            raise ValueError("x_tab contains NaN/inf: run the TabularPreprocessor (KNN imputation) before the encoder")
        return self.net(x)


class VisionEncoder(nn.Module):
    """CNN feature extractor returning a global-average-pooled embedding (2048-D for ResNet-50) and spatial tokens.

    `backbone` is a registry key. 'resnet50' (default) / 'resnet18' use torchvision with random init (weights=None) —
    load fine-tuned or CystNet weights through the checkpoint. 'torchscript:<path>' wraps a user-supplied
    feature-map extractor (e.g. exported CystNet) that returns (B, C, h, w).
    """

    def __init__(self, backbone: str = "resnet50", pretrained_path: str | None = None):
        super().__init__()
        self.backbone_name = backbone
        if backbone in ("resnet50", "resnet18"):
            import torchvision
            m = getattr(torchvision.models, backbone)(weights=None)
            self.features = nn.Sequential(*list(m.children())[:-2])  # drop avgpool + fc
            self.out_dim = 2048 if backbone == "resnet50" else 512
        elif backbone == "tiny":  # small CNN used in unit tests / CPU smoke tests
            self.features = nn.Sequential(nn.Conv2d(3, 8, 3, 2, 1), nn.ReLU(), nn.Conv2d(8, 16, 3, 2, 1), nn.ReLU())
            self.out_dim = 16
        elif backbone.startswith("torchscript:"):
            self.features = torch.jit.load(backbone.split(":", 1)[1])
            self.out_dim = -1  # resolved at first forward
        else:
            raise ValueError(f"Unknown backbone '{backbone}'")
        if pretrained_path:
            self.features.load_state_dict(torch.load(pretrained_path, map_location="cpu"), strict=False)
        self.pool = nn.AdaptiveAvgPool2d(1)  # global average pooling (Eq. 2)

    def forward(self, img: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        _check(img, (None, 3, None, None), "image")
        fmap = self.features(img)  # (B, C, h, w)
        h_img = self.pool(fmap).flatten(1)  # (B, C)
        tokens = fmap.flatten(2).transpose(1, 2)  # (B, h*w, C)
        return h_img, tokens


class MultiHeadCrossAttention(nn.Module):
    """Queries from the structured stream; Keys/Values from the image stream. softmax(QK^T/sqrt(d_k))V per head."""

    def __init__(self, d_model: int = 128, d_img: int = 2048, n_heads: int = 4, dropout: float = 0.1):
        super().__init__()
        if d_model % n_heads:
            raise ValueError("d_model must be divisible by n_heads")
        self.h, self.dk, self.d_model = n_heads, d_model // n_heads, d_model
        self.wq = nn.Linear(d_model, d_model)
        self.wk = nn.Linear(d_img, d_model)
        self.wv = nn.Linear(d_img, d_model)
        self.out = nn.Linear(d_model, d_model)
        self.drop = nn.Dropout(dropout)

    def forward(self, h_tab: torch.Tensor, img_tokens: torch.Tensor, return_weights: bool = False):
        _check(h_tab, (None, self.d_model), "h_tab")
        if img_tokens.dim() != 3:
            raise ValueError(f"img_tokens must be (B, N, d_img); got {tuple(img_tokens.shape)}")
        B, N, _ = img_tokens.shape
        q = self.wq(h_tab).view(B, 1, self.h, self.dk).transpose(1, 2)  # (B,h,1,dk)
        k = self.wk(img_tokens).view(B, N, self.h, self.dk).transpose(1, 2)  # (B,h,N,dk)
        v = self.wv(img_tokens).view(B, N, self.h, self.dk).transpose(1, 2)
        att = torch.softmax(q @ k.transpose(-2, -1) / math.sqrt(self.dk), dim=-1)  # (B,h,1,N)
        ctx = (self.drop(att) @ v).transpose(1, 2).reshape(B, self.d_model)  # (B, d_model)
        ctx = self.out(ctx)
        return (ctx, att) if return_weights else ctx


class GatedResidualFusion(nn.Module):
    def __init__(self, d_model: int = 128, d_fused: int = 128):
        super().__init__()
        self.g1, self.g2 = nn.Linear(d_model, d_fused, bias=True), nn.Linear(d_model, d_fused, bias=False)
        self.f1, self.f2 = nn.Linear(d_model, d_fused), nn.Linear(d_model, d_fused)

    def forward(self, h_tab: torch.Tensor, a_cross: torch.Tensor | None) -> torch.Tensor:
        if a_cross is None:  # missing image modality: explicit tabular-only path (g = 1)
            return self.f1(h_tab)
        g = torch.sigmoid(self.g1(h_tab) + self.g2(a_cross))
        return g * self.f1(h_tab) + (1 - g) * self.f2(a_cross)


class MultimodalPCOSNet(nn.Module):
    """End-to-end architecture. `attend_over='gap'` reproduces the paper (single 2048-D key/value);
    `attend_over='spatial'` attends over spatial feature-map tokens, which gives the softmax something to select."""

    def __init__(self, n_tab_features: int, embed_dim: int = 128, backbone: str = "resnet50", n_heads: int = 4,
                 state_dim: int = 8, dropout: float = 0.2, attend_over: str = "gap"):
        super().__init__()
        self.tab = TabularEncoder(n_tab_features, embed_dim, dropout=dropout)
        self.vision = VisionEncoder(backbone)
        d_img = self.vision.out_dim
        self.attend_over = attend_over
        self.cross = MultiHeadCrossAttention(embed_dim, d_img, n_heads)
        self.fusion = GatedResidualFusion(embed_dim, embed_dim)
        self.state_dim = state_dim
        self.head = nn.Linear(embed_dim + state_dim, 1)  # W_y [z_fused || S_t] + b_y

    def encode(self, x_tab: torch.Tensor, image: torch.Tensor | None = None) -> torch.Tensor:
        h_tab = self.tab(x_tab)
        a_cross = None
        if image is not None:
            h_img, tokens = self.vision(image)
            kv = h_img.unsqueeze(1) if self.attend_over == "gap" else tokens
            a_cross = self.cross(h_tab, kv)
        z = self.fusion(h_tab, a_cross)
        _check(z, (None, h_tab.shape[1]), "z_fused")
        return z

    def forward(self, x_tab: torch.Tensor, image: torch.Tensor | None = None, state: torch.Tensor | None = None):
        z = self.encode(x_tab, image)
        if state is None:  # state not available: head sees zeros for S_t (documented; train with the same convention)
            state = torch.zeros(z.shape[0], self.state_dim, device=z.device)
        _check(state, (None, self.state_dim), "S_t")
        logit = self.head(torch.cat([z, state], dim=1)).squeeze(1)
        return torch.sigmoid(logit), z


def joint_loss(y_true, y_prob, s_next_true, s_next_pred, params, lam1: float = 0.5, lam2: float = 1e-4):
    """L_total = L_BCE + lam1 * L_MSE + lam2 * ||theta||^2   (Eq. 9-11)."""
    bce = F.binary_cross_entropy(y_prob, y_true)
    mse = F.mse_loss(s_next_pred, s_next_true)
    l2 = sum((p ** 2).sum() for p in params)
    return bce + lam1 * mse + lam2 * l2


class GRUTwinNet(nn.Module):
    """Recurrent state-transition model f_twin: S_{t+1} = f(S_t, U_t, z_fused; theta) (+ noise at simulation time).

    The GRU cell consumes [S_t || U_t || z_fused] and emits a state increment, giving a residual update.
    """

    def __init__(self, state_dim: int = 8, control_dim: int = 5, z_dim: int = 128, hidden: int = 64):
        super().__init__()
        self.state_dim, self.control_dim, self.z_dim = state_dim, control_dim, z_dim
        self.cell = nn.GRUCell(state_dim + control_dim + z_dim, hidden)
        self.out = nn.Linear(hidden, state_dim)
        self.hidden = hidden

    def step(self, s: torch.Tensor, u: torch.Tensor, z: torch.Tensor, h: torch.Tensor | None = None):
        _check(s, (None, self.state_dim), "S_t"); _check(u, (None, self.control_dim), "U_t"); _check(z, (None, self.z_dim), "z_fused")
        h = self.cell(torch.cat([s, u, z], dim=1), h)
        return s + self.out(h), h

    def rollout(self, s0: torch.Tensor, controls: torch.Tensor, z: torch.Tensor) -> torch.Tensor:
        """controls: (B, T, 5) -> trajectory (B, T, 8)."""
        s, h, outs = s0, None, []
        for t in range(controls.shape[1]):
            s, h = self.step(s, controls[:, t], z, h)
            outs.append(s)
        return torch.stack(outs, dim=1)


BACKBONES: dict[str, Callable[..., VisionEncoder]] = {"resnet50": VisionEncoder, "resnet18": VisionEncoder, "tiny": VisionEncoder}

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..ml.risk_model import ModelInfo
from ..models import ModelVersion


def ensure_model_version(db: Session, info: ModelInfo) -> ModelVersion:
    mv = db.scalar(select(ModelVersion).where(ModelVersion.name == info.name, ModelVersion.version == info.version))
    if not mv:
        mv = ModelVersion(name=info.name, version=info.version, kind=info.kind, clinically_validated=info.clinically_validated,
                          description=info.description, meta={k: v for k, v in info.meta.items() if k != "reference_sample"})
        db.add(mv); db.commit()
    return mv

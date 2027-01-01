from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import current_session, database, require_write
from app.embedding import embed
from app.models import AdminSession, CatalogModel, ModelConnection, ModelReference
from app.provider_http import ProviderError

router = APIRouter(prefix="/api/models")


class ModelInput(BaseModel):
    connection_id: str = Field(min_length=1, max_length=36)
    model_name: str = Field(min_length=1, max_length=256)
    display_name: str = Field(min_length=1, max_length=128)
    enabled: bool = True
    capabilities: list[str] = Field(default_factory=list, max_length=50)
    input_modalities: list[str] = Field(default_factory=list, max_length=50)
    output_modalities: list[str] = Field(default_factory=list, max_length=50)
    embedding_dimension: int | None = Field(default=None, gt=0, strict=True)
    confirm_impact: bool = False

    @field_validator("model_name", "display_name")
    @classmethod
    def non_blank(cls, value):
        if not value.strip():
            raise ValueError("value must not be empty")
        return value.strip()

    @field_validator("capabilities", "input_modalities", "output_modalities")
    @classmethod
    def valid_items(cls, values):
        if any(not value.strip() or len(value) > 64 for value in values) or len(set(values)) != len(values):
            raise ValueError("invalid values")
        return values

    @model_validator(mode="after")
    def validate_embedding(self):
        if "embedding" in self.capabilities and self.embedding_dimension is None:
            raise ValueError("embedding dimension required")
        if "embedding" not in self.capabilities and self.embedding_dimension is not None:
            raise ValueError("embedding dimension requires embedding capability")
        return self


class ModelTestInput(BaseModel):
    text: str = Field(min_length=1, max_length=8192)


def public_model(model: CatalogModel):
    callable_capabilities = [capability for capability in model.capabilities if capability == "embedding"]
    return {"id": model.id, "connection_id": model.connection_id, "model_name": model.model_name, "display_name": model.display_name, "enabled": model.enabled, "capabilities": model.capabilities, "input_modalities": model.input_modalities, "output_modalities": model.output_modalities, "embedding_dimension": model.embedding_dimension, "callable_capabilities": callable_capabilities if model.enabled else []}


def apply_input(model: CatalogModel, body: ModelInput):
    for name in ("connection_id", "model_name", "display_name", "enabled", "capabilities", "input_modalities", "output_modalities", "embedding_dimension"):
        setattr(model, name, getattr(body, name))


def get_model(db: Session, model_id: str, lock: bool = False):
    query = select(CatalogModel).where(CatalogModel.id == model_id)
    model = db.scalar(query.with_for_update() if lock else query)
    if model is None:
        raise HTTPException(status_code=404)
    return model


@router.get("")
def list_models(callable_embedding: bool = False, _session: AdminSession = Depends(current_session), db: Session = Depends(database)):
    items = db.scalars(select(CatalogModel).order_by(CatalogModel.display_name, CatalogModel.id)).all()
    result = [public_model(model) for model in items]
    return [model for model in result if "embedding" in model["callable_capabilities"]] if callable_embedding else result


@router.post("", status_code=201)
def create_model(body: ModelInput, _session: AdminSession = Depends(require_write), db: Session = Depends(database)):
    if db.get(ModelConnection, body.connection_id) is None:
        raise HTTPException(status_code=422)
    model = CatalogModel()
    apply_input(model, body)
    db.add(model)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409) from exc
    return public_model(model)


@router.get("/{model_id}/references")
def model_references(model_id: str, _session: AdminSession = Depends(current_session), db: Session = Depends(database)):
    get_model(db, model_id)
    references = db.scalars(select(ModelReference).where(ModelReference.model_id == model_id).order_by(ModelReference.owner_type, ModelReference.owner_id)).all()
    return [{"owner_type": item.owner_type, "owner_id": item.owner_id} for item in references]


@router.post("/{model_id}/test")
def test_model(model_id: str, body: ModelTestInput, _session: AdminSession = Depends(require_write)):
    try:
        vectors = embed(model_id, [body.text])
    except ProviderError as exc:
        return {"ok": False, "error": exc.code}
    return {"ok": True, "dimension": len(vectors[0])}


@router.put("/{model_id}")
def update_model(model_id: str, body: ModelInput, _session: AdminSession = Depends(require_write), db: Session = Depends(database)):
    model = get_model(db, model_id, lock=True)
    if db.get(ModelConnection, body.connection_id) is None:
        raise HTTPException(status_code=422)
    affected = (model.enabled and not body.enabled) or any(getattr(model, field) != getattr(body, field) for field in ("connection_id", "model_name", "embedding_dimension", "capabilities", "input_modalities", "output_modalities"))
    referenced = db.scalar(select(ModelReference.id).where(ModelReference.model_id == model_id).limit(1)) is not None
    if affected and referenced and not body.confirm_impact:
        raise HTTPException(status_code=409)
    apply_input(model, body)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409) from exc
    return public_model(model)


@router.delete("/{model_id}")
def delete_model(model_id: str, _session: AdminSession = Depends(require_write), db: Session = Depends(database)):
    model = get_model(db, model_id, lock=True)
    db.delete(model)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409) from exc
    return {"ok": True}

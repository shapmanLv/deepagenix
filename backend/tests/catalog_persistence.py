"""Run seed, restart PostgreSQL, then run check in an isolated test database."""
import sys

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.db import SessionLocal
from app.models import CatalogModel, ModelConnection, ModelReference


def seed():
    with SessionLocal.begin() as db:
        db.add_all([
            ModelConnection(id="connection-1", name="One", protocol="openai", base_url="https://one.example/v1"),
            ModelConnection(id="connection-2", name="Two", protocol="openai", base_url="https://two.example/v1"),
        ])
        db.flush()
        db.add_all([
            CatalogModel(id="model-1", connection_id="connection-1", model_name="shared", display_name="First", enabled=True, capabilities=["embedding"], input_modalities=["text"], output_modalities=["vector"], embedding_dimension=3),
            CatalogModel(id="model-2", connection_id="connection-2", model_name="shared", display_name="Second", enabled=False, capabilities=["image"], input_modalities=["text"], output_modalities=["image"]),
        ])
        db.flush()
        db.add(ModelReference(id="reference-1", model_id="model-1", owner_type="test", owner_id="owner-1"))


def check():
    with SessionLocal() as db:
        connections = db.scalars(select(ModelConnection).order_by(ModelConnection.id)).all()
        models = db.scalars(select(CatalogModel).order_by(CatalogModel.id)).all()
        reference = db.get(ModelReference, "reference-1")
        assert [item.id for item in connections] == ["connection-1", "connection-2"]
        assert [(item.connection_id, item.model_name) for item in models] == [("connection-1", "shared"), ("connection-2", "shared")]
        assert models[0].embedding_dimension == 3 and models[1].capabilities == ["image"]
        assert reference.model_id == "model-1"
        db.delete(connections[0])
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
        else:
            raise AssertionError("Referenced connection was deleted")
        db.delete(db.get(CatalogModel, "model-1"))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
        else:
            raise AssertionError("Referenced model was deleted")


if __name__ == "__main__":
    {"seed": seed, "check": check}[sys.argv[1]]()
    print(f"catalog persistence {sys.argv[1]} passed")

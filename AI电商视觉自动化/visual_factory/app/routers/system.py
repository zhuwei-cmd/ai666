from fastapi import APIRouter

from app.adapters.registry import get_registry
from app.config import settings

router = APIRouter(prefix="/api/system", tags=["system"])


@router.get("/health")
def health():
    return {"status": "ok", "version": "0.1.0"}


@router.get("/generators")
def generators():
    registry = get_registry()
    return {
        "default": registry.default_name,
        "generators": [
            {"name": name, "description": adapter.description, "healthy": adapter.health_check()}
            for name, adapter in registry.generators.items()
        ],
    }


@router.get("/paths")
def paths():
    return {
        "data_dir": str(settings.data_dir.resolve()),
        "storage_dir": str(settings.storage_dir.resolve()),
        "generator_config": str(settings.generator_config.resolve()),
        "platform_config": str(settings.platform_config.resolve()),
    }

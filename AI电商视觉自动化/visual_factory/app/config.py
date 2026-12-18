from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="VF_", env_file=".env", extra="ignore")

    data_dir: Path = Path("./data")
    storage_dir: Path = Path("./storage")
    database_url: str = "sqlite:///./data/visual_factory.db"
    generator_config: Path = Path("./config/generators.json")
    platform_config: Path = Path("./config/platforms.json")
    default_generator: str = "mock"
    font_path: str = ""
    request_timeout: int = 30
    max_image_mb: int = 20

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.storage_dir.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_dirs()

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.db import Base, engine
from app.routers import competitors, jobs, learning, projects, rules, studio, system


def create_app() -> FastAPI:
    app = FastAPI(title="AI Visual Factory", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    Base.metadata.create_all(bind=engine)
    app.include_router(system.router)
    app.include_router(studio.router)
    app.include_router(projects.router)
    app.include_router(competitors.router)
    app.include_router(jobs.router)
    app.include_router(rules.router)
    app.include_router(learning.router)

    static_dir = Path(__file__).parent / "static"
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(str(static_dir / "studio.html"))

    @app.get("/manage", include_in_schema=False)
    def manage():
        return FileResponse(str(static_dir / "index.html"))

    return app


app = create_app()

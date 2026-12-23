from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from .contracts import Advice, Ask
from .pipeline import DependencyFailure, Settings, advise
from .telemetry import REG, observe


def create_app(settings: Settings | None = None, transport=None) -> FastAPI:
    config = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with httpx.AsyncClient(transport=transport, trust_env=False) as client:
            app.state.client = client
            yield

    app = FastAPI(title="MLOPS Project | Churn assistant", version="1.0.0", lifespan=lifespan)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError):
        # FastAPI's default validation response can echo private inputs.
        return JSONResponse(status_code=422, content={"detail": "Invalid request"})

    @app.exception_handler(DependencyFailure)
    async def failed_dependency(request: Request, exc: DependencyFailure):
        return JSONResponse(status_code=exc.status, content={"detail": f"{exc.service} failed"})

    app.middleware("http")(observe)

    @app.get("/metrics")
    async def metrics():
        return Response(generate_latest(REG), headers={"Content-Type": CONTENT_TYPE_LATEST})

    @app.get("/health")
    async def health():
        return {"status": "ok", "model": config.model}

    @app.post("/ask")
    async def ask(body: Ask, request: Request) -> Advice:
        return await advise(request.app.state.client, config, body)

    return app


app = create_app()

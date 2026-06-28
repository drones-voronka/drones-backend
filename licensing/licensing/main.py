from contextlib import asynccontextmanager

from fastapi import FastAPI
from prometheus_client import make_asgi_app

from licensing.db import init_db
from licensing.router import admin_router, public_router


# Жизненный цикл
@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_db()
    yield


app = FastAPI(title="Лицензионный сервер", version="0.1.0", lifespan=lifespan)

app.mount("/metrics", make_asgi_app())
app.include_router(admin_router)
app.include_router(public_router)


# Проверка живости
@app.get("/healthz", include_in_schema=False)
async def healthz():
    return {"status": "ok"}

from contextlib import asynccontextmanager

from fastapi import FastAPI, Response, status

from dbased import config
from dbased.db import SessionLocal, create_db_engine, default_data_dir, migrate
from dbased.routes import admin, auth

ready = False


@asynccontextmanager
async def lifespan(app: FastAPI):
    global ready
    data_dir = getattr(app.state, "data_dir", None) or default_data_dir()
    engine = create_db_engine(data_dir)
    migrate(engine)
    SessionLocal.configure(bind=engine)
    ready = True
    yield
    ready = False
    engine.dispose()


def include_routers(app: FastAPI) -> None:
    app.include_router(auth.router)
    if config.CONSOLE_ENABLED:
        app.include_router(admin.router)


app = FastAPI(lifespan=lifespan)
include_routers(app)


@app.get("/healthy")
def healthy():
    return {"status": "ok"}


@app.get("/ready")
def ready_check(response: Response):
    if not ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "not ready"}
    return {"status": "ready"}

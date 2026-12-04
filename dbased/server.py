from contextlib import asynccontextmanager

from fastapi import FastAPI, Response, status

from dbased import config, records, scheduler
from dbased.db import DataSessionLocal, SessionLocal, create_data_engine, create_db_engine, default_data_dir, migrate
from dbased.routes import admin, auth, documents
from dbased.routes import records as records_routes
from dbased.tasks import sessions  # noqa: F401

ready = False


@asynccontextmanager
async def lifespan(app: FastAPI):
    global ready
    data_dir = getattr(app.state, "data_dir", None) or default_data_dir()
    engine = create_db_engine(data_dir)
    migrate(engine)
    SessionLocal.configure(bind=engine)
    data_engine = create_data_engine(data_dir)
    DataSessionLocal.configure(bind=data_engine)
    with SessionLocal() as db, DataSessionLocal() as data_db:
        records.sync(db, data_db)
        data_db.commit()
    task_handles = await scheduler.start()
    ready = True
    yield
    ready = False
    await scheduler.stop(task_handles)
    data_engine.dispose()
    engine.dispose()


def include_routers(app: FastAPI) -> None:
    app.include_router(auth.router)
    app.include_router(records_routes.router)
    app.include_router(documents.router)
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

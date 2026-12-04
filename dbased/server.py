from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Response, status

from dbased.db import create_db_engine, init_db

ready = False


@asynccontextmanager
async def lifespan(app: FastAPI):
    global ready
    data_dir = getattr(app.state, "data_dir", Path.cwd() / "data")
    engine = create_db_engine(data_dir)
    init_db(engine)
    ready = True
    yield
    ready = False
    engine.dispose()


app = FastAPI(lifespan=lifespan)


@app.get("/healthy")
def healthy():
    return {"status": "ok"}


@app.get("/ready")
def ready_check(response: Response):
    if not ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "not ready"}
    return {"status": "ready"}

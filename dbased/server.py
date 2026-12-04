from contextlib import asynccontextmanager

from fastapi import FastAPI, Response, status

from dbased.db import SessionLocal, create_db_engine, default_data_dir, migrate
from dbased.routes import auth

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


app = FastAPI(lifespan=lifespan)
app.include_router(auth.router)


@app.get("/healthy")
def healthy():
    return {"status": "ok"}


@app.get("/ready")
def ready_check(response: Response):
    if not ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "not ready"}
    return {"status": "ready"}

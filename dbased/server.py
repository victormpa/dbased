from contextlib import asynccontextmanager

from fastapi import FastAPI, Response, status

ready = False


@asynccontextmanager
async def lifespan(app: FastAPI):
    global ready
    ready = True
    yield
    ready = False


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

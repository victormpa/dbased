from fastapi import APIRouter
from fastapi.responses import HTMLResponse

from dbased.routes.admin import auth, collections, tasks

router = APIRouter(prefix="/_")


@router.get("/", response_class=HTMLResponse)
def console():
    # Placeholder until the console UI is served from here.
    return "<!doctype html><title>dbased console</title>"


router.include_router(auth.router)
router.include_router(collections.router)
router.include_router(tasks.router)

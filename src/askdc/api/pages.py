"""GET / — HTML Pages."""

from fastapi import APIRouter, Request
from fastapi.templating import Jinja2Templates

router = APIRouter(tags=["Pages"])
templates = Jinja2Templates(directory="templates")


@router.get("/")
async def index(request: Request) -> object:
    return templates.TemplateResponse(request, "index.html")

from calendar import monthrange
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .draw import Draw, fortune, generate

app = FastAPI(title="七颗日签", version="2.0.0")


@app.exception_handler(RequestValidationError)
async def invalid_input(_: Request, exc: RequestValidationError):
    # 不将原始生日、心愿或其他请求内容回显给客户端。
    error = exc.errors()[0]
    reason = error.get("ctx", {}).get("error")
    return JSONResponse(status_code=422, content={"detail": str(reason or "请检查日期、注数及号码范围")})


@app.post("/api/v1/generate")
def generate_tickets(request: Draw):
    try:
        return generate(request)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/v1/calendar")
def month_calendar(year: int = Query(ge=1900, le=2100), month: int = Query(ge=1, le=12)):
    return [fortune(date(year, month, day)) for day in range(1, monthrange(year, month)[1] + 1)]


dist = Path(__file__).resolve().parents[1] / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")

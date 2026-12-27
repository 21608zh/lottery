import asyncio
import csv
import logging
import os
import sqlite3
from calendar import monthrange
from contextlib import asynccontextmanager, suppress
from typing import Literal
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from .draw import Draw, RULES, fortune, generate
from .analysis import analyze
from .history import Store, from_csv, to_csv
from .checks import Check, check
from .backtest import Trial, trial

Game = Literal["dlt", "ssq"]
store = Store(Path(__file__).resolve().parents[1] / "data" / "lottery.sqlite3")
log = logging.getLogger("uvicorn.error")


async def periodic():
    while True:
        for game in RULES:
            try:
                await asyncio.to_thread(store.sync, game)
            except Exception:
                log.exception("同步 %s 失败，下次自动重试", game)
        await asyncio.sleep(1800)


@asynccontextmanager
async def lifespan(app):
    task = None
    try:
        store.initialize()
        if os.getenv("LOTTERY_OFFLINE") != "1":
            task = asyncio.create_task(periodic())
    except (OSError,sqlite3.Error):
        log.exception("数据库不可用，已保留原文件，趣味选号仍可使用")
    try:
        yield
    finally:
        if task:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task


app = FastAPI(title="七颗日签", version="3.4.0", lifespan=lifespan)


@app.exception_handler(sqlite3.Error)
async def database_error(_: Request, exc: sqlite3.Error):
    log.error("SQLite: %s", exc)
    return JSONResponse(status_code=503,content={"detail":"数据库不可用，请检查 data 目录和数据库文件后重启。原数据未被重置。"})


@app.exception_handler(RequestValidationError)
async def invalid_input(_: Request, exc: RequestValidationError):
    # 不将原始生日、心愿或其他请求内容回显给客户端。
    error = exc.errors()[0]
    reason = error.get("ctx", {}).get("error")
    return JSONResponse(status_code=422, content={"detail": str(reason or "请检查日期、注数及号码范围")})


@app.post("/api/v1/generate")
def generate_tickets(request: Draw):
    try:
        cfg=request.strategy
        rows=store.read(request.lottery,cfg.window,cfg.start,cfg.end) if cfg else None
        return generate(request,rows)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/v1/history/{game}/status")
def status(game: Game):
    return store.status(game)


@app.get("/api/v1/history/{game}/issues")
def issues(game: Game):
    return [{"issue":r["issue"], "date":r["date"]} for r in store.read(game)]


@app.post("/api/v1/history/{game}/check")
def compare(game: Game, request: Check):
    try:
        rows = store.read(game, 0 if request.issue else request.window)
        return check(game, request, rows, store.bonuses() if game=="ssq" else {})
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc


@app.post("/api/v1/history/{game}/backtest")
def backtest(game: Game, request: Trial):
    try:
        rows = store.read(game, 0 if request.issue else request.window+request.periods)
        return trial(game, request, rows, store.bonuses() if game=="ssq" else {})
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc


@app.post("/api/v1/history/{game}/sync")
def synchronize(game: Game, deep: bool=False):
    store.sync(game,deep)
    return store.status(game)


@app.get("/api/v1/history/{game}/analysis")
def statistics(game: Game, zone: Literal["front","back"]="front", focus: int=1,
               window: Literal["10","30","50","100","300","0"]="100",
               start: date|None=None, end: date|None=None):
    try:
        rows=store.read(game,int(window),start,end)
        return analyze(rows,zone,RULES[game][int(zone=="back")],focus)
    except ValueError as e:
        raise HTTPException(422,str(e)) from e


@app.get("/api/v1/history/{game}/csv")
def export_history(game:Game):
    return Response(to_csv(game,store.read(game)),media_type="text/csv",
                    headers={"Content-Disposition":f'attachment; filename="{game}.csv"'})


@app.post("/api/v1/history/{game}/csv")
async def import_history(game:Game, request:Request):
    data=bytearray()
    async for chunk in request.stream():
        if len(data)+len(chunk)>4000000:
            raise HTTPException(413,"CSV 文件不能超过 4 MB")
        data.extend(chunk)
    try:
        rows=from_csv(game,data.decode("utf-8-sig"))
        added,_=await asyncio.to_thread(store.put,game,rows)
        return {"added":added,"duplicates":len(rows)-added}
    except (UnicodeError,csv.Error,sqlite3.IntegrityError) as e:
        raise HTTPException(422,"请检查 UTF-8 CSV 格式及日期是否重复") from e
    except ValueError as e:
        raise HTTPException(422,str(e)) from e


@app.get("/api/v1/calendar")
def month_calendar(year: int = Query(ge=1900, le=2100), month: int = Query(ge=1, le=12)):
    return [fortune(date(year, month, day)) for day in range(1, monthrange(year, month)[1] + 1)]


dist = Path(__file__).resolve().parents[1] / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")

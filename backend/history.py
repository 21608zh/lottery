"""Local draw archive. Only validated numbers enter the per-user SQLite file."""
import csv
import io
import json
import logging
import re
import sqlite3
import threading
import time
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx

from .draw import RULES, today

LOG = logging.getLogger("uvicorn.error")
TZ = timezone(timedelta(hours=8))
START = {"dlt": "07001", "ssq": "03001"}
SOURCES = {"dlt": "中国体彩网", "ssq": "中国福彩网"}
ARCHIVE = "500彩票网"
FIELDS = ["lottery", "issue", "date", "front", "back", "source"]


def stamp():
    return datetime.now(TZ).isoformat(timespec="seconds")


def record(game, issue, day, front, back, source):
    day = date.fromisoformat(day)
    if not re.fullmatch(r"(?:20)?\d{5}", issue):
        raise ValueError("期号应为 5 或 7 位数字")
    short = issue[-5:]
    if short < START[game] or day.year != 2000 + int(short[:2]) or day > today() or not 1 <= int(short[-3:]) <= 366:
        raise ValueError(f"{issue} 的期号或日期不正确")
    result = dict(issue=("20" if game == "ssq" else "") + short, date=day.isoformat(), source=source)
    for key, values, (limit, size) in zip(("front", "back"), (front, back), RULES[game]):
        nums = sorted(map(int, values))
        if len(nums) != size or len(set(nums)) != size or not 1 <= nums[0] <= nums[-1] <= limit:
            raise ValueError(f"{issue} 的号码个数、范围或重复情况不正确")
        result[key] = nums
    return result


def official(client, game, page=1):
    if game == "ssq":
        response = client.get("https://www.cwl.gov.cn/cwl_admin/front/cwlkj/search/kjxx/findDrawNotice",
            params=dict(name="ssq", issueCount="", issueStart="", issueEnd="", dayStart="", dayEnd="",
                        pageNo=page, pageSize=100, week="", systemType="PC"),
            headers={"Referer": "https://www.cwl.gov.cn/ygkj/wqkjgg/ssq/"})
        obj = response.raise_for_status().json()
        rows = [record(game, x["code"], x["date"][:10], x["red"].split(","), x["blue"].split(","), SOURCES[game])
                for x in obj["result"]]
        for row, item in zip(rows, obj["result"]):
            if row["issue"] >= "2026014":
                money = str(item.get("fyjMoney")).replace(",", "")
                if money.isdigit() and int(money) > 0:
                    row["fyj"] = True
                elif money == "" and item.get("fyjCount") == "" and item.get("prizegrades"):
                    row["fyj"] = False
        pages = int(obj["pageNum"])
    else:
        response = client.get("https://webapi.sporttery.cn/gateway/lottery/getHistoryPageListV1.qry",
            params=dict(gameNo=85, provinceId=0, pageSize=100, isVerify=1, pageNo=page),
            headers={"Referer": "https://www.lottery.gov.cn/"})
        obj = response.raise_for_status().json()["value"]
        rows = []
        for x in obj["list"]:
            balls = x["lotteryDrawResult"].split()
            rows.append(record(game, x["lotteryDrawNum"], x["lotteryDrawTime"][:10],
                               balls[:5], balls[5:], SOURCES[game]))
        pages = int(obj["pages"])
    if not rows or int(obj["pageNo"]) != page or not 1 <= pages <= 100:
        raise ValueError("官方接口未返回有效分页")
    return rows, pages


def archive(client, game):
    url = f"https://datachart.500.com/{game}/history/newinc/history.php?start={START[game]}"
    content = client.get(url, headers={"Referer": url}).raise_for_status().text
    body = re.sub(r"<!--.*?-->", "", content, flags=re.S)
    rows = []
    n = RULES[game][0][1]
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", body, re.I | re.S):
        cells = re.findall(r"<td[^>]*>\s*([^<]*?)\s*</td>", tr, re.I)
        if cells and re.fullmatch(r"\d{5}", cells[0]):
            rows.append(record(game, cells[0], cells[-1], cells[1:1+n], cells[1+n:8], ARCHIVE))
    if not rows:
        raise ValueError("历史来源无有效数据")
    return rows


def missing(game, rows):
    # 不假定每年开奖期数相同。跨年只核对新年首期，未知的年末尾段由全量同步覆盖。
    gaps = []
    last_year, last_index = START[game][:2], 0
    for r in reversed(rows):
        year, index = r["issue"][-5:-3], int(r["issue"][-3:])
        if year != last_year:
            gaps.extend(str(y) for y in range(2000+int(last_year)+1, 2000+int(year)))
            last_year, last_index = year, 0
        gaps.extend(("20" if game == "ssq" else "") + year + f"{n:03d}" for n in range(last_index+1,index))
        last_index = index
    return gaps


def to_csv(game, rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, FIELDS, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        formatted = {k: " ".join(f"{n:02d}" for n in row[k]) for k in ("front","back")}
        writer.writerow({**row, **formatted, "lottery":game})
    return "\ufeff" + buf.getvalue()


def from_csv(game, text):
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    if not set(FIELDS[:5]).issubset(reader.fieldnames or []):
        raise ValueError("CSV 需有 lottery,issue,date,front,back 五列")
    rows = []
    for line, r in enumerate(reader, 2):
        try:
            if r["lottery"] != game:
                raise ValueError("彩种与当前选择不符")
            issue = r["issue"].strip()
            if issue.isdigit() and len(issue) == 4:
                issue = issue.zfill(5)
            nums = [re.split(r"[\s,，]+", r[z].strip()) for z in ("front", "back")]
            rows.append(record(game, issue, r["date"].strip(), *nums, "CSV"))
        except (TypeError, ValueError, AttributeError) as e:
            raise ValueError(f"CSV 第 {line} 行错误，请检查日期、彩种与号码") from e
    if not rows:
        raise ValueError("文件中没有开奖记录")
    return rows


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.busy = {g: threading.Lock() for g in RULES}

    def connect(self):
        return sqlite3.connect(self.path, timeout=8)

    def initialize(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db, db:
            if db.execute("PRAGMA quick_check").fetchone() != ("ok",):
                raise sqlite3.DatabaseError("数据库校验未通过，请保留原文件并从备份恢复")
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS draws(
                    game TEXT, issue TEXT, day TEXT, front TEXT, back TEXT, source TEXT,
                    PRIMARY KEY(game,issue), UNIQUE(game,day));
                CREATE TABLE IF NOT EXISTS sync(
                    game TEXT PRIMARY KEY, checked TEXT, updated TEXT, note TEXT);
                CREATE TABLE IF NOT EXISTS ssq_bonus(issue TEXT PRIMARY KEY, active INTEGER NOT NULL);
            """)
            db.execute("SELECT issue,day,front,back,source FROM draws LIMIT 1")
            db.execute("SELECT checked,updated,note FROM sync LIMIT 1")
        LOG.info("SQLite %s ready: %s", sqlite3.sqlite_version, self.path)

    def read(self, game, limit=0, start=None, end=None):
        with closing(self.connect()) as db:
            cursor = db.execute("""SELECT issue,day,front,back,source FROM draws
                WHERE game=? AND day BETWEEN ? AND ? ORDER BY issue DESC LIMIT ?""",
                (game, start or "1900", end or "9999", limit or -1))
            return [dict(issue=i, date=d, front=json.loads(f), back=json.loads(b), source=s)
                    for i,d,f,b,s in cursor]

    def bonuses(self):
        with closing(self.connect()) as db:
            return dict(db.execute("SELECT issue, active FROM ssq_bonus"))

    def put(self, game, rows):
        changes = conflicts = 0
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            for r in rows:
                key = (game, r["issue"])
                if game == "ssq" and r["source"] == SOURCES[game] and "fyj" in r:
                    db.execute("INSERT OR REPLACE INTO ssq_bonus VALUES(?,?)", (r["issue"], r["fyj"]))
                old = db.execute("SELECT day,front,back,source FROM draws WHERE game=? AND issue=?", key).fetchone()
                values = (r["date"], json.dumps(r["front"]), json.dumps(r["back"]))
                if old:
                    differs = old[:3] != values
                    if differs and r["source"] == "CSV":
                        raise ValueError(f"第 {r['issue']} 期与库中记录冲突，未写入本文件")
                    if differs:
                        conflicts += 1
                    if r["source"] != SOURCES[game] or (not differs and old[3] == r["source"]):
                        continue
                db.execute("""INSERT INTO draws VALUES(?,?,?,?,?,?) ON CONFLICT(game,issue)
                    DO UPDATE SET day=excluded.day,front=excluded.front,back=excluded.back,source=excluded.source""",
                    (*key, *values, r["source"]))
                changes += 1
            if changes:
                dates = [d for d, in db.execute("SELECT day FROM draws WHERE game=? ORDER BY issue", (game,))]
                if dates != sorted(dates):
                    raise ValueError("期号与开奖日期顺序不一致")
                db.execute("""INSERT INTO sync(game,updated) VALUES(?,?) ON CONFLICT(game)
                    DO UPDATE SET updated=excluded.updated""", (game,stamp()))
        return changes, conflicts

    def status(self, game):
        rows = self.read(game)
        with closing(self.connect()) as db:
            checked, updated, note = db.execute("SELECT checked,updated,note FROM sync WHERE game=?",
                                               (game,)).fetchone() or (None,None,"")
        gaps = missing(game,rows)
        return dict(game=game,count=len(rows),latest=rows[0] if rows else None,
                    first=rows[-1]["issue"] if rows else None, checked=checked, updated=updated,
                    note=note or "", busy=self.busy[game].locked(), missing=gaps[:12], gap_count=len(gaps),
                    sources=sorted({r["source"] for r in rows}))

    def sync(self, game, deep=False):
        if not self.busy[game].acquire(blocking=False):
            return
        notes = []
        try:
            rows = self.read(game)
            need_history = deep or not rows or rows[-1]["issue"][-5:] != START[game] or missing(game,rows)
            failures = (httpx.HTTPError, KeyError, ValueError, IndexError, TypeError, AttributeError, sqlite3.IntegrityError)
            conflicts = 0
            with httpx.Client(timeout=10, follow_redirects=True, headers={"User-Agent":"Mozilla/5.0 LuckySeven/3.4"}) as client:
                try:
                    latest,pages = official(client,game)
                    conflicts += self.put(game,latest)[1]
                    if rows and rows[0]["date"] < latest[-1]["date"]:
                        need_history = True
                    if rows and rows[0]["date"] > latest[0]["date"]:
                        notes.append("官方来源暂时落后于本地记录")
                except failures as exc:
                    LOG.warning("%s official: %s",game,type(exc).__name__)
                    notes.append("官方来源暂不可用，尝试历史站点")
                    need_history, pages = True, 0
                if need_history:
                    try:
                        conflicts += self.put(game,archive(client, game))[1]
                    except failures as exc:
                        LOG.warning("%s archive: %s",game,type(exc).__name__)
                        notes.append("历史站点暂不可用")
                        deep = True
                last_page = pages if deep else 1
                if game == "ssq" and not deep and pages > 1:
                    known = self.bonuses()
                    for i, row in enumerate(self.read(game)):
                        if row["issue"] < "2026014":
                            break
                        if row["issue"] not in known:
                            last_page = min(pages, i // 100 + 1)
                if last_page > 1:
                    for page in range(2, last_page+1):
                        time.sleep(0.5)
                        try:
                            batch,_ = official(client, game, page)
                            conflicts += self.put(game,batch)[1]
                        except failures:
                            notes.append(f"官方第 {page} 页读取失败，稍后重试完整同步")
                            break
            if conflicts:
                notes.append(f"{conflicts} 条差异已按官方优先处理")
            with closing(self.connect()) as db, db:
                db.execute("""INSERT INTO sync(game,checked,note) VALUES(?,?,?) ON CONFLICT(game)
                    DO UPDATE SET checked=excluded.checked,note=excluded.note""",(game, stamp(), "；".join(notes)))
        finally:
            self.busy[game].release()

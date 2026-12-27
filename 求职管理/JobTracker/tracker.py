"""Shared transactional data access for the desktop and command-line clients."""
from __future__ import annotations

import argparse
from contextlib import closing
from datetime import date, datetime, timezone
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
from uuid import uuid4

HOME = Path(__file__).resolve().parent
ROOT = HOME.parent
DB = HOME / "tracker.sqlite3"
BASE = ROOT.parent / "Resume.pdf"
DOCS = ROOT / "岗位简历"
FIELDS = {
    "job": "company title city category priority status summary url source posted applied resume notes owner claimed verified availability proof",
    "event": "title day time city venue host category level cost booking url source summary status notes verified",
    "community": "title city level summary url source notes verified",
}
FIELDS = {k: v.split() for k, v in FIELDS.items()}
STATES = {"job": ["未投", "已投", "面试中", "Offer", "被拒", "放弃", "待确认"],
          "event": ["", "想去", "已报名", "去过", "不去"]}
AVAIL = ["待核实", "开放", "关闭"]
OWNERS = ["", "本人", "Codex", "Claude Code"]
LEVELS = ["Junior 友好", "中等", "进阶"]
SCHEMA = """
CREATE TABLE IF NOT EXISTS items(
 id INTEGER PRIMARY KEY, kind TEXT NOT NULL, uniq TEXT NOT NULL, rev INTEGER NOT NULL,
 data TEXT NOT NULL CHECK(json_valid(data)), UNIQUE(kind,uniq));
CREATE TABLE IF NOT EXISTS history(
 seq INTEGER PRIMARY KEY, item_id INTEGER, rev INTEGER, modified TEXT,
 actor TEXT, data TEXT, UNIQUE(item_id,rev));
CREATE TABLE IF NOT EXISTS meta(name TEXT PRIMARY KEY, value TEXT NOT NULL);
"""
def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def pack(x):
    return json.dumps(x, ensure_ascii=False, separators=(',', ':'))

def connect(path=DB, create=False):
    if not create and not path.is_file():
        raise ValueError("找不到数据库。首次使用请运行 setup.ps1 或 tracker.py init，已有数据请从备份恢复。")
    con = sqlite3.connect(path, timeout=5)
    con.row_factory = sqlite3.Row
    if create:
        con.execute("PRAGMA journal_mode=WAL")
        con.executescript(SCHEMA)
    return con

def init(path=DB):
    """Create an empty tracker. An existing database is left untouched."""
    if path.exists():
        return "数据库已存在，未作更改：" + str(path)
    connect(path, create=True).close()
    return "已创建空数据库：" + str(path)

def backup(path=DB):
    directory = path.parent / "backups"
    directory.mkdir(exist_ok=True)
    dest = directory / (datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid4().hex[:6] + ".sqlite3")
    with closing(connect(path)) as src, closing(sqlite3.connect(dest)) as out:
        src.backup(out)
    return dest

def empty(kind):
    item = dict.fromkeys(FIELDS[kind], "")
    if kind == "job":
        item.update(priority="2", status="未投", availability="待核实")
    return item

def canonical(url):
    u = urlsplit(url)
    if u.scheme not in ("https", "http") or not u.hostname or u.username or any(c.isspace() for c in url):
        raise ValueError("请提供有效的 http 或 https 原帖网址。")
    params = [(k, v) for k, v in parse_qsl(u.query, keep_blank_values=True)
              if not k.lower().startswith("utm_") and k.lower() not in {"ref","trackingid","gclid"}]
    path = u.path.rstrip("/")
    if u.hostname.endswith("seek.com.au") and re.fullmatch(r"/job/\d+", path):
        params = []
    return urlunsplit(("https", u.netloc.lower(), path, urlencode(sorted(params)), ""))

def key(kind, d):
    link = canonical(d["url"])
    if kind == "event":
        return pack([link, d["day"], d["city"].casefold(), d["title"].casefold()])
    return link

def docpath(value):
    if not value:
        return None
    path = (ROOT / value).resolve()
    if not path.is_relative_to(DOCS.resolve()) or path.suffix.lower() != ".pdf":
        raise ValueError("定制简历须为「岗位简历」目录下的 PDF。")
    return path

def validate(kind, data):
    if not data["title"] or not data["city"] or (kind == "job" and not data["company"]):
        raise ValueError("请补齐名称、城市和公司信息。")
    for field in ("day", "verified", "applied", "posted"):
        if data.get(field) or (kind == "event" and field == "day"):
            try:
                date.fromisoformat(data[field])
                if len(data[field]) != 10 or "W" in data[field]:
                    raise ValueError
            except ValueError:
                raise ValueError("日期请填写 YYYY-MM-DD，活动日期必填。") from None
    if kind in STATES and data["status"] not in STATES[kind]:
        raise ValueError("无效状态")
    if kind == "job":
        if data["priority"] not in ("1", "2", "3") or data["availability"] not in AVAIL or data["owner"] not in OWNERS:
            raise ValueError("优先级、核实状态或负责人无效。")
        if data["availability"] == "开放" and not data["verified"]:
            raise ValueError("请填写本次核实日期。")
        if data["status"] == "待确认" and not data["owner"]:
            raise ValueError("提交待确认时请保留负责人。")
        docpath(data["resume"])
    return key(kind, data)

def unpack(row):
    if not row:
        raise ValueError("找不到记录")
    return dict(json.loads(row["data"]), id=row["id"], kind=row["kind"], rev=row["rev"])

def get(con, ident):
    return unpack(con.execute("SELECT * FROM items WHERE id=?", (ident,)).fetchone())

def rows(con, kind=None):
    q = "SELECT * FROM items"
    return [unpack(x) for x in con.execute(q+" WHERE kind=?" if kind else q, (kind,) if kind else ())]

def record(con, kind, d, actor, ident=None, version=0):
    unique = validate(kind, d)
    data = pack(d)
    try:
        if ident is None:
            ident = con.execute("INSERT INTO items(kind,uniq,rev,data) VALUES(?,?,1,?)",
                                (kind, unique, data)).lastrowid
        else:
            result = con.execute("UPDATE items SET data=?,uniq=?,rev=rev+1 WHERE id=? AND rev=?",
                                 (data, unique, ident, version))
            if result.rowcount != 1:
                raise ValueError("记录已更新，请刷新后重试。")
    except sqlite3.IntegrityError as ex:
        raise ValueError("此记录已存在，请编辑原记录。") from ex
    con.execute("INSERT INTO history(item_id,rev,modified,actor,data) VALUES(?,?,?,?,?)",
                (ident, version+1, stamp(), actor, data))
    return get(con, ident)

def agent_session():
    session = (os.getenv("ORCA_AGENT_SESSION_ID") or os.getenv("JOB_TRACKER_SESSION")
               or os.getenv("CLAUDE_CODE_SESSION_ID") or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9._:-]{6,128}", session):
        raise ValueError("缺少有效会话 ID。请为当前会话单独设置 JOB_TRACKER_SESSION。")
    return session

def owner_label(row):
    session = row.get("claim_session")
    return row["owner"] + (" · " + session[:8] if session else "")

def save(con, kind, patch, actor, ident=None, version=0, action="edit"):
    if not isinstance(patch, dict) or set(patch)-set(FIELDS[kind]) or "claimed" in patch:
        raise ValueError("字段名不正确，不能直接修改认领时间。")
    if any(not isinstance(x, str) for x in patch.values()):
        raise ValueError("字段值应为字符串。")
    with con:
        con.execute("BEGIN IMMEDIATE")
        old = get(con, ident) if ident else None
        if old and (old["rev"] != version or old["kind"] != kind):
            raise ValueError("另一窗口已修改此记录。请重新打开最新记录再编辑。")
        d = {k: old[k] for k in FIELDS[kind]} if old else empty(kind)
        owner = d.get("owner", "")
        # Private claim metadata lives in the versioned job JSON, never in editable fields.
        session = (old or {}).get("claim_session")
        if kind == "job" and actor != "本人":
            if owner and owner != actor:
                raise ValueError("岗位已由 "+owner+" 认领，不能覆盖。")
            if owner and not session:
                raise ValueError("旧认领未绑定会话，请核对原负责人，由本人确认后交接。")
            if owner and session != agent_session():
                raise ValueError("岗位已由另一会话认领（"+owner_label(old)+"），不能代为修改或释放。")
            if "owner" in patch:
                raise ValueError("请使用 claim 或 release 管理认领。")
            if action == "claim":
                if not old or owner or d["status"] != "未投" or d["availability"] == "关闭":
                    raise ValueError("此岗位不可认领。")
                patch = {"owner": actor}
                session = agent_session()
            elif action == "release":
                if owner != actor or d["status"] != "未投":
                    raise ValueError("只能释放自己尚未提交的岗位。")
                patch = {"owner": ""}
            elif set(patch) & {"applied","resume","proof","status"} and not owner:
                raise ValueError("请先认领该岗位。")
            if d["status"] in {"待确认","已投","面试中","Offer","被拒","放弃"} and patch.get("status") == "未投":
                raise ValueError("不能自动重置投递状态。")
            if old and old["status"] not in {"未投","待确认"} and "resume" in patch and patch["resume"] != old["resume"]:
                raise ValueError("已投记录须保留实际提交的简历。")
            if patch.get("status") == "已投" and not (patch.get("proof") or d["proof"]).strip():
                raise ValueError("请记录成功页、确认邮件或申请编号等投递依据。")
        d.update({k:v.strip() for k,v in patch.items()})
        if kind == "job":
            if session and d["owner"] and (owner == d["owner"] or action == "claim"):
                d["claim_session"] = session
            if owner != d["owner"]:
                d["claimed"] = stamp() if d["owner"] else ""
            if d["status"] == "已投" and not d["applied"]:
                d["applied"] = date.today().isoformat()
            if d["resume"] and (not old or old["resume"] != d["resume"]) and not docpath(d["resume"]).is_file():
                raise ValueError("找不到所选的岗位简历。")
            if d["availability"] == "关闭" and d["owner"] and d["status"] == "未投":
                raise ValueError("请先与负责人核对并解除认领。")
        return record(con, kind, d, actor, ident, version)

def main():
    p = argparse.ArgumentParser(description="Job Tracker 本机数据接口，输出 JSON")
    p.add_argument("action", choices=["list","get","claim","release","add","update","history","backup","fields","init"])
    p.add_argument("id", type=int, nargs="?")
    p.add_argument("--kind", choices=FIELDS)
    p.add_argument("--actor", choices=OWNERS[2:])
    p.add_argument("--rev", type=int)
    p.add_argument("--file", help="UTF-8 JSON 文件，省略时使用标准输入")
    p.add_argument("--search", default="")
    p.add_argument("--full", action="store_true")
    a = p.parse_args()
    if a.action == "fields":
        return FIELDS
    if a.action == "init":
        return init()
    if a.action == "backup":
        return str(backup())
    with closing(connect()) as con:
        if a.action == "list":
            result = [r for r in rows(con,a.kind) if a.search.casefold() in pack(r).casefold()]
            if a.full:
                return result
            return [{k:r[k] for k in "id rev kind company title city status owner claim_session priority availability day verified".split() if k in r} for r in result]
        if a.action != "add" and not a.id:
            p.error("需要记录 ID")
        if a.action == "get":
            return get(con, a.id)
        if a.action == "history":
            return [dict(x) | {"data":json.loads(x["data"])} for x in con.execute("SELECT * FROM history WHERE item_id=? ORDER BY rev DESC",(a.id,))]
        if not a.actor or (a.action != "add" and not a.rev):
            p.error("写入需要 --actor，更新时还需 --rev")
        if a.action == "add" and (not a.kind or a.id):
            p.error("新增请提供 --kind，不指定 ID")
        kind = get(con,a.id)["kind"] if a.id else a.kind
        if a.action in ("claim","release") and kind != "job":
            p.error("只可认领岗位")
        data = {}
        if a.action in ("add","update"):
            data = json.loads(Path(a.file).read_text(encoding="utf-8-sig") if a.file else sys.stdin.buffer.read().decode("utf-8-sig"))
        return save(con, kind, data, a.actor, a.id, a.rev or 0, a.action)

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        print(pack(main()))
    except (ValueError, OSError, sqlite3.Error) as e:
        sys.exit(str(e))

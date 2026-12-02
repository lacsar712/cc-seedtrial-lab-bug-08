"""审定证书：正式须已封存 DUS；支持影子草案与升正。

升正正确性（乙路径落库）：草案先落影子区，正式表不动；齐套后服务端在
同一事务内「写正式行 + 删草案行」原子迁移，独留正式行。失败则整体回退，
正式册无脏影。升正口锁死「草案升正互斥」，禁止半修与旁岔。
"""
from __future__ import annotations

import sqlite3

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from auth import AuthHeader, require_dispatcher, require_user
from db import (
    cert_dual_shadow_keys,
    connect,
    now_iso,
    sealed_dus_for_variety,
    write_audit,
)
from i18n_labels import decorate_cert_item

router = APIRouter(tags=["certificate"])

PROMOTE_LOCK_KEY = "草案升正互斥"


class FormalCertIn(BaseModel):
    season_id: int
    variety_id: int
    conclusion: str = Field(min_length=2, max_length=200)


class DraftCertIn(BaseModel):
    season_id: int
    variety_id: int
    conclusion: str = Field(min_length=2, max_length=200)


class PromoteIn(BaseModel):
    season_id: int
    variety_id: int


def _next_cert_no(conn, season_id: int) -> str:
    n = conn.execute(
        "SELECT COUNT(*) c FROM certificates WHERE season_id=? AND cert_kind='formal'",
        (season_id,),
    ).fetchone()["c"]
    return f"CERT-{season_id}-{n + 1:04d}"


def _promote_lock_key(season_id: int, variety_id: int) -> str:
    """升正占位键：按季/品种占位，禁止同品种升正口旁岔。"""
    return f"{PROMOTE_LOCK_KEY}:{season_id}:{variety_id}"


def _acquire_promote_lock(conn: sqlite3.Connection, user: str, lock_key: str) -> None:
    """升正口互斥：占位键已存在即落败，败方只留争用痕，不写正式册。

    以 INSERT 的唯一键冲突做原子抢锁；占位键升正后保留，锁死该品种
    升正口，防止第二路再写正式册造成双影或旁岔。SQLite BEGIN IMMEDIATE
    已串行化两路写事务，因此冲突判定是确定性的。
    """
    try:
        conn.execute(
            """INSERT INTO row_locks(lock_key,holder,acquired_at,ttl_seconds)
               VALUES (?,?,?,?)""",
            (lock_key, user, now_iso(), 300),
        )
    except (sqlite3.IntegrityError, sqlite3.OperationalError):
        busy = conn.execute(
            "SELECT holder FROM row_locks WHERE lock_key=?", (lock_key,)
        ).fetchone()
        write_audit(
            conn,
            user,
            "争用失败",
            PROMOTE_LOCK_KEY,
            {"lock_key": lock_key, "holder": busy["holder"] if busy else None},
        )
        # 争用痕须落库：先提交，随后由外层抛 409
        conn.commit()
        raise HTTPException(409, "草案升正互斥：该品种升正口已被占位")


@router.get("/api/certificates")
def list_certs(authorization: AuthHeader, season_id: int | None = None):
    require_user(authorization)
    with connect() as conn:
        if season_id:
            rows = conn.execute(
                """SELECT c.*, v.code AS variety_code, v.name AS variety_name, ts.code AS season_code
                   FROM certificates c
                   JOIN varieties v ON v.id=c.variety_id
                   JOIN trial_seasons ts ON ts.id=c.season_id
                   WHERE c.season_id=? ORDER BY c.id DESC""",
                (season_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT c.*, v.code AS variety_code, v.name AS variety_name, ts.code AS season_code
                   FROM certificates c
                   JOIN varieties v ON v.id=c.variety_id
                   JOIN trial_seasons ts ON ts.id=c.season_id
                   ORDER BY c.id DESC LIMIT 200"""
            ).fetchall()
        dual = cert_dual_shadow_keys(conn)
    items = []
    for r in rows:
        item = decorate_cert_item(dict(r))
        item["dual_shadow"] = (r["season_id"], r["variety_id"]) in dual
        items.append(item)
    return {"items": items}


@router.post("/api/certificates/draft")
def draft_cert(body: DraftCertIn, authorization: AuthHeader):
    user = require_dispatcher(authorization)
    with connect() as conn:
        cur = conn.execute(
            """INSERT INTO certificates(season_id,variety_id,dus_id,cert_no,cert_kind,conclusion,created_at,created_by)
               VALUES (?,?,?,?,?,?,?,?)""",
            (body.season_id, body.variety_id, None, None, "draft", body.conclusion, now_iso(), user),
        )
        write_audit(conn, user, "审定草案", f"var:{body.variety_id}", {})
        conn.commit()
    return {"id": cur.lastrowid, "cert_kind": "draft"}


@router.post("/api/certificates/promote")
def promote_draft(body: PromoteIn, authorization: AuthHeader):
    """升正：同事务「删草案 + 写正式」，独留正式行；失败则正式册无脏影。

    升正口锁死「草案升正互斥:<季>:<品种>」占位：抢锁败方只留争用痕，
    不在正式册留双影，亦不开旁岔。
    """
    user = require_dispatcher(authorization)
    lock_key = _promote_lock_key(body.season_id, body.variety_id)
    with connect() as conn:
        try:
            conn.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError:
            # 抢写入口即被他人占据：记争用痕，禁止旁岔写正式册
            write_audit(conn, user, "争用失败", PROMOTE_LOCK_KEY,
                        {"lock_key": lock_key, "holder": None, "reason": "无法取得写入口"})
            conn.commit()
            raise HTTPException(409, "草案升正互斥：写入口争用")
        try:
            sealed = sealed_dus_for_variety(conn, body.season_id, body.variety_id)
            if not sealed:
                raise HTTPException(409, "无已封存 DUS，不可升正审定证")
            _acquire_promote_lock(conn, user, lock_key)
            drafts = conn.execute(
                """SELECT * FROM certificates WHERE season_id=? AND variety_id=? AND cert_kind='draft'""",
                (body.season_id, body.variety_id),
            ).fetchall()
            if not drafts:
                raise HTTPException(404, "无可升正草案")
            cert_no = _next_cert_no(conn, body.season_id)
            formal_nos: list[str] = []
            draft_nos: list[str] = []
            for d in drafts:
                # 草案若已有号则沿用核对；无号时以草案 id 生成待核号
                draft_no = d["cert_no"] or f"DRAFT-{body.season_id}-{d['id']:04d}"
                formal_no = f"{cert_no}-P{d['id']}"
                conn.execute(
                    """INSERT INTO certificates(season_id,variety_id,dus_id,cert_no,cert_kind,conclusion,created_at,created_by)
                       VALUES (?,?,?,?,?,?,?,?)""",
                    (body.season_id, body.variety_id, sealed["id"], formal_no,
                     "formal", d["conclusion"], now_iso(), user),
                )
                # 同事务删草案：独留正式行，杜绝双影
                conn.execute(
                    "DELETE FROM certificates WHERE id=? AND cert_kind='draft'",
                    (d["id"],),
                )
                formal_nos.append(formal_no)
                draft_nos.append(draft_no)
            write_audit(
                conn,
                user,
                "草案升正",
                f"season:{body.season_id}",
                {"count": len(formal_nos), "formal_nos": formal_nos, "draft_nos": draft_nos},
            )
            conn.commit()
        except HTTPException:
            conn.rollback()
            raise
        except Exception:
            conn.rollback()
            raise
    return {
        "promoted": len(formal_nos),
        "formal_nos": formal_nos,
        "draft_nos": draft_nos,
        "dual_shadow_clean": True,
    }


@router.post("/api/certificates/post_formal")
def post_formal(body: FormalCertIn, authorization: AuthHeader):
    """正式发证：未封存 DUS 则整笔拒写，正式证零增。"""
    user = require_dispatcher(authorization)
    with connect() as conn:
        sealed = sealed_dus_for_variety(conn, body.season_id, body.variety_id)
        if not sealed:
            raise HTTPException(409, "未封存 DUS，禁止正式审定证回写")
        before = conn.execute(
            """SELECT COUNT(*) c FROM certificates
               WHERE season_id=? AND variety_id=? AND cert_kind='formal'""",
            (body.season_id, body.variety_id),
        ).fetchone()["c"]
        cert_no = _next_cert_no(conn, body.season_id)
        cur = conn.execute(
            """INSERT INTO certificates(season_id,variety_id,dus_id,cert_no,cert_kind,conclusion,created_at,created_by)
               VALUES (?,?,?,?,?,?,?,?)""",
            (
                body.season_id,
                body.variety_id,
                sealed["id"],
                cert_no,
                "formal",
                body.conclusion,
                now_iso(),
                user,
            ),
        )
        after = conn.execute(
            """SELECT COUNT(*) c FROM certificates
               WHERE season_id=? AND variety_id=? AND cert_kind='formal'""",
            (body.season_id, body.variety_id),
        ).fetchone()["c"]
        write_audit(
            conn,
            user,
            "正式审定发证",
            cert_no,
            {"before": before, "after": after, "dus_id": sealed["id"]},
        )
        conn.commit()
    return {
        "id": cur.lastrowid,
        "cert_no": cert_no,
        "formal_before": before,
        "formal_after": after,
        "dus_id": sealed["id"],
    }

"""失败测乙：审定证书页把双影映成单正式假绿。

夹具制造 draft+formal 双影（模拟历史漏删残留），断言两个服务口径
（certificate_svc 证书列表、DUS/审定报表侧）都不得把双影读成单正式；
前端证书页与总览页也不得靠「只取正式行」绿掉。
"""
from __future__ import annotations

from db import connect, init_db, now_iso
import db as dbmod


def _seed_dual_shadow(client, auth, tmp_path):
    """直接写入 draft+formal 双影，绕过不完整的升正路径，制造历史残留。"""
    seasons = client.get("/api/trials/seasons", headers=auth).json()["items"]
    season = [s for s in seasons if s["code"] == "SQ-2025A"][0]
    vars_ = client.get("/api/trials/varieties", headers=auth).json()["items"]
    variety = [v for v in vars_ if v["code"] == "VN-RY-01"][0]
    up = client.post(
        "/api/dus/reviews",
        headers=auth,
        json={
            "season_id": season["id"],
            "variety_id": variety["id"],
            "specificity": 0.9,
            "uniformity": 0.88,
            "stability": 0.82,
        },
    )
    dus_id = up.json()["id"]
    client.post(f"/api/dus/{dus_id}/seal", headers=auth)
    with connect() as conn:
        conn.execute(
            """INSERT INTO certificates(season_id,variety_id,dus_id,cert_no,cert_kind,conclusion,created_at,created_by)
               VALUES (?,?,?,?,?,?,?,?)""",
            (season["id"], variety["id"], dus_id, None, "draft", "草案结论", now_iso(), "dispatcher"),
        )
        conn.execute(
            """INSERT INTO certificates(season_id,variety_id,dus_id,cert_no,cert_kind,conclusion,created_at,created_by)
               VALUES (?,?,?,?,?,?,?,?)""",
            (season["id"], variety["id"], dus_id, "CERT-LEAK-0001", "formal", "正式结论", now_iso(), "dispatcher"),
        )
        conn.commit()
    return season, variety


def test_cert_list_surfaces_dual_shadow_not_single_formal(client, auth):
    """证书列表读点须显式标出双影，禁把双影映成单正式假绿。"""
    season, variety = _seed_dual_shadow(client, auth, None)
    certs = client.get("/api/certificates", headers=auth, params={"season_id": season["id"]}).json()
    rows = [c for c in certs["items"] if c["variety_id"] == variety["id"]]
    formal = [c for c in rows if c["cert_kind"] == "formal"]
    draft = [c for c in rows if c["cert_kind"] == "draft"]
    assert len(formal) == 1 and len(draft) == 1, "夹具应制造 1 正式 + 1 草案双影"
    assert formal[0].get("dual_shadow") is True, "双影未在正式行上标出，页面会假绿"
    assert any(c.get("dual_shadow") is True for c in rows), "证书列表未暴露双影"


def test_ledger_reports_dual_shadow(client, auth):
    """审定报表 ledger 须把双影列入 suspect，不得只算正式数绿掉。"""
    season, variety = _seed_dual_shadow(client, auth, None)
    led = client.get(f"/api/reports/season/{season['id']}/cert_ledger", headers=auth).json()
    suspects = led.get("dual_shadow_suspects") or []
    codes = {s["variety_code"] for s in suspects}
    assert "VN-RY-01" in codes, f"ledger 未把双影列为 suspect: {suspects}"


def test_dashboard_does_not_green_dual_shadow(client, auth):
    """总览灯不得在有 draft+formal 双影时回报「口径已齐」。"""
    season, variety = _seed_dual_shadow(client, auth, None)
    ov = client.get("/api/dashboard/overview", headers=auth).json()
    assert ov["certs_draft"] >= 1 and ov["certs_formal"] >= 1, "总览计数应暴露双影两侧"
    paint = ov.get("paint_chip") or {}
    # 双影未消时口径不得绿
    assert paint.get("aligned") is not True or paint.get("chip") != "口径已齐", (
        f"双影未消却回报口径已齐假绿: {paint}"
    )
    assert ov.get("dual_shadow_clean") is False, "总览未给出双影未净标记"

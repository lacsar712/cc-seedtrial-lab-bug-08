"""失败测甲：升正后仍残留 draft 与 formal 双影。

埋雷夹具：草案 → DUS 封存 → 升正；断言升正后同一季/品种只留正式行，
草案行必须为 0，且正式号与草案号可逐一对上。
"""
from __future__ import annotations


def _ctx(client, auth):
    seasons = client.get("/api/trials/seasons", headers=auth).json()["items"]
    season = [s for s in seasons if s["code"] == "SQ-2025A"][0]
    vars_ = client.get("/api/trials/varieties", headers=auth).json()["items"]
    variety = [v for v in vars_ if v["code"] == "VN-RY-01"][0]
    return season, variety


def _draft_seal_promote(client, auth, conclusion="予以审定通过", drafts=1):
    season, variety = _ctx(client, auth)
    draft_ids = []
    for _ in range(drafts):
        r = client.post(
            "/api/certificates/draft",
            headers=auth,
            json={"season_id": season["id"], "variety_id": variety["id"], "conclusion": conclusion},
        )
        assert r.status_code == 200, r.text
        draft_ids.append(r.json()["id"])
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
    assert up.status_code == 200, up.text
    seal = client.post(f"/api/dus/{up.json()['id']}/seal", headers=auth)
    assert seal.status_code == 200, seal.text
    promo = client.post(
        "/api/certificates/promote",
        headers=auth,
        json={"season_id": season["id"], "variety_id": variety["id"]},
    )
    return season, variety, draft_ids, promo


def test_promote_leaves_no_draft_dual_image(client, auth):
    """升正后仍残留 draft+formal 双影 → 本测见红。"""
    season, variety, _draft_ids, promo = _draft_seal_promote(client, auth)
    assert promo.status_code == 200, promo.text

    certs = client.get("/api/certificates", headers=auth, params={"season_id": season["id"]}).json()
    rows = [c for c in certs["items"] if c["variety_id"] == variety["id"]]
    formal = [c for c in rows if c["cert_kind"] == "formal"]
    draft = [c for c in rows if c["cert_kind"] == "draft"]

    assert len(formal) == 1, f"升正后正式行应唯一，实得 {len(formal)}"
    assert len(draft) == 0, f"升正漏删草案：仍残留 {len(draft)} 条 draft 双影"
    assert all(c.get("dual_shadow") is False for c in formal), "正式行不应仍带双影标记"


def test_promote_numbers_verify_draft_and_formal(client, auth):
    """双写核对：多草案升正后正式号唯一，草案号可逐条核对且草案不应残留。"""
    season, variety, draft_ids, promo = _draft_seal_promote(client, auth, drafts=2)
    assert promo.status_code == 200, promo.text

    certs = client.get("/api/certificates", headers=auth, params={"season_id": season["id"]}).json()
    rows = [c for c in certs["items"] if c["variety_id"] == variety["id"]]
    formal_nos = [c["cert_no"] for c in rows if c["cert_kind"] == "formal"]
    draft_rows = [c for c in rows if c["cert_kind"] == "draft"]

    assert len(formal_nos) == 2, f"应升正 2 条正式行，实得 {len(formal_nos)}"
    assert len(set(formal_nos)) == len(formal_nos), f"正式号重复：{formal_nos}"
    assert all(no for no in formal_nos), "正式行缺 cert_no"
    assert len(draft_rows) == 0, f"升正后草案应全数消影，实剩 {len(draft_rows)}"
    # 升正回执须能核对草案号与正式号
    body = promo.json()
    assert body.get("promoted") == 2
    assert len(body.get("formal_nos") or []) == 2, "回执缺正式号核对"
    assert len(body.get("draft_nos") or []) == 2, "回执缺草案号核对"

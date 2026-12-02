"""争用失败测：两路抢「草案升正互斥」无锁双成算未收口。

两路升正同一季/品种（模拟双请求）。断言：
- 升正口「草案升正互斥」只允许一路成功；
- 另一路 409 落败，只在审计留争用痕；
- 正式册不得出现双影（draft 残留或双正式）。
"""
from __future__ import annotations

import threading


def _prep(client, auth):
    seasons = client.get("/api/trials/seasons", headers=auth).json()["items"]
    season = [s for s in seasons if s["code"] == "SQ-2025A"][0]
    vars_ = client.get("/api/trials/varieties", headers=auth).json()["items"]
    variety = [v for v in vars_ if v["code"] == "VN-RY-01"][0]
    client.post(
        "/api/certificates/draft",
        headers=auth,
        json={"season_id": season["id"], "variety_id": variety["id"], "conclusion": "予以审定通过"},
    )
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
    client.post(f"/api/dus/{up.json()['id']}/seal", headers=auth)
    return season, variety


def test_dual_promote_race_is_mutually_exclusive(client, auth):
    season, variety = _prep(client, auth)
    body = {"season_id": season["id"], "variety_id": variety["id"]}
    results: list[int] = []
    barrier = threading.Barrier(2)

    def race():
        barrier.wait()
        r = client.post("/api/certificates/promote", headers=auth, json=body)
        results.append(r.status_code)

    ts = [threading.Thread(target=race) for _ in range(2)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()

    ok = [c for c in results if c == 200]
    loser = [c for c in results if c == 409]
    assert len(results) == 2
    assert len(ok) == 1, f"升正互斥未收口，双成={ok} 全部={results}"
    assert len(loser) == 1, f"落败路应 409，全部={results}"

    certs = client.get("/api/certificates", headers=auth, params={"season_id": season["id"]}).json()
    rows = [c for c in certs["items"] if c["variety_id"] == variety["id"]]
    assert sum(1 for c in rows if c["cert_kind"] == "draft") == 0, "争用后仍残留草案双影"
    assert sum(1 for c in rows if c["cert_kind"] == "formal") == 1, "争用后正式行应唯一"
    assert all(c.get("dual_shadow") is False for c in rows), "争用后正式册仍带双影标记"

    logs = client.get("/api/audit/logs", headers=auth, params={"action": "争用失败"}).json()["items"]
    assert any(x["target"] == "草案升正互斥" for x in logs), "落败路应留争用痕"


def test_dual_promote_second_has_no_draft_dual_image(client, auth):
    """两路顺序进入（无并发重叠）：第二路不得把已消影的正式册写脏。"""
    season, variety = _prep(client, auth)
    body = {"season_id": season["id"], "variety_id": variety["id"]}
    first = client.post("/api/certificates/promote", headers=auth, json=body)
    assert first.status_code == 200, first.text
    second = client.post("/api/certificates/promote", headers=auth, json=body)
    assert second.status_code in (404, 409), f"无草案可升时应拒，实得 {second.status_code}"
    certs = client.get("/api/certificates", headers=auth, params={"season_id": season["id"]}).json()
    rows = [c for c in certs["items"] if c["variety_id"] == variety["id"]]
    assert sum(1 for c in rows if c["cert_kind"] == "draft") == 0
    assert sum(1 for c in rows if c["cert_kind"] == "formal") == 1

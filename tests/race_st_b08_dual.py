"""并发双请求脚本：两路同时升正同一季/品种，抢「草案升正互斥」。

用法：python3 tests/race_st_b08_dual.py
退出码 0 表示互斥收口且正式册零双影；非 0 表示缺陷未收口。
"""
from __future__ import annotations

import os
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

os.environ["SEEDTRIAL_DB"] = str(ROOT / "data" / "race_seedtrial.db")
os.environ["SEEDTRIAL_STATIC"] = str(ROOT / "frontend")

import db as dbmod  # noqa: E402
import app as appmod  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


def main() -> int:
    if Path(os.environ["SEEDTRIAL_DB"]).exists():
        Path(os.environ["SEEDTRIAL_DB"]).unlink()
    dbmod.init_db(force=True)
    with TestClient(appmod.app) as c:
        tok = c.post("/api/auth/login", json={"username": "dispatcher", "password": "seedtrial"}).json()["token"]
        auth = {"Authorization": f"Bearer {tok}"}
        seasons = c.get("/api/trials/seasons", headers=auth).json()["items"]
        season = [s for s in seasons if s["code"] == "SQ-2025A"][0]
        vars_ = c.get("/api/trials/varieties", headers=auth).json()["items"]
        variety = [v for v in vars_ if v["code"] == "VN-RY-01"][0]
        c.post("/api/certificates/draft", headers=auth,
               json={"season_id": season["id"], "variety_id": variety["id"], "conclusion": "予以审定通过"})
        up = c.post("/api/dus/reviews", headers=auth,
                    json={"season_id": season["id"], "variety_id": variety["id"],
                          "specificity": 0.9, "uniformity": 0.88, "stability": 0.82})
        c.post(f"/api/dus/{up.json()['id']}/seal", headers=auth)

        body = {"season_id": season["id"], "variety_id": variety["id"]}
        results: list[int] = []
        barrier = threading.Barrier(2)

        def race():
            barrier.wait()
            results.append(c.post("/api/certificates/promote", headers=auth, json=body).status_code)

        ts = [threading.Thread(target=race) for _ in range(2)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()

        certs = c.get("/api/certificates", headers=auth, params={"season_id": season["id"]}).json()["items"]
        rows = [x for x in certs if x["variety_id"] == variety["id"]]
        draft_n = sum(1 for x in rows if x["cert_kind"] == "draft")
        formal_n = sum(1 for x in rows if x["cert_kind"] == "formal")
        dual = any(x.get("dual_shadow") for x in rows)

        ok_n = sum(1 for r in results if r == 200)
        fail_n = sum(1 for r in results if r == 409)
        print(f"race results={results} ok={ok_n} conflict={fail_n}")
        print(f"formal={formal_n} draft={draft_n} dual_shadow={dual}")
        passed = ok_n == 1 and fail_n == 1 and formal_n == 1 and draft_n == 0 and not dual
        print("PASS" if passed else "FAIL")
        return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())

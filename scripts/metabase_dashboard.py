"""Create the project dashboard in an initialized local Metabase instance."""

import getpass
import os
from pathlib import Path

import requests
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent
BASE_URL = os.environ.get("METABASE_URL", "http://localhost:3000").rstrip("/")
DASHBOARD_NAME = "Thị trường việc làm công nghệ"
DATABASE_NAME = "Job Market (read-only)"
QUESTIONS = [
    (
        "Xu hướng kỹ năng theo ngày",
        "line",
        "select p.first_seen_date_key as ngay, s.skill as ky_nang, count(*) as so_tin "
        "from analytics_marts.fct_job_skills f "
        "join analytics_marts.fct_job_postings p on p.source_id=f.source_id "
        "join analytics_marts.dim_skill s on s.skill_key=f.skill_key "
        "where s.skill in (select skill from analytics_marts.mart_skill_demand "
        "order by jobs_first_seen_30d desc, skill limit 5) "
        "group by 1,2 order by 1,2",
        {"graph.dimensions": ["ngay", "ky_nang"], "graph.metrics": ["so_tin"]},
    ),
    (
        "Lương trung vị theo kỹ năng (VND/tháng)",
        "bar",
        "select skill as ky_nang, median_salary_mid as luong_trung_vi_vnd, "
        "jobs_with_salary as so_tin_co_luong from analytics_marts.mart_salary_by_skill "
        "where currency='VND' and salary_unit='MONTH' "
        "order by jobs_with_salary desc, skill limit 15",
        {"graph.dimensions": ["ky_nang"], "graph.metrics": ["luong_trung_vi_vnd"]},
    ),
    (
        "Công ty đăng nhiều tin nhất",
        "bar",
        "select company as cong_ty, job_count as so_tin "
        "from analytics_marts.mart_top_companies order by job_count desc, company limit 15",
        {"graph.dimensions": ["cong_ty"], "graph.metrics": ["so_tin"]},
    ),
]


def api(session, method, path, payload=None):
    response = session.request(method, BASE_URL + path, json=payload, timeout=120)
    response.raise_for_status()
    return response.json()


def unique(items, name):
    matches = [item for item in items if item.get("name") == name and not item.get("archived")]
    if len(matches) > 1:
        raise RuntimeError(f"Multiple active items named {name!r}; resolve duplicates first")
    return matches[0] if matches else None


def provision(session, local, secret):
    existing = unique(api(session, "GET", "/api/dashboard"), DASHBOARD_NAME)
    if existing:
        print(f"Dashboard already exists: {BASE_URL}/dashboard/{existing['id']}")
        return
    db = unique(api(session, "GET", "/api/database")["data"], DATABASE_NAME)
    if not db:
        db = api(
            session,
            "POST",
            "/api/database",
            {
                "name": DATABASE_NAME,
                "engine": "postgres",
                "details": {
                    "host": "postgres",
                    "port": 5432,
                    "dbname": local.get("POSTGRES_DB", "jobmarket"),
                    "user": "djm_metabase_reader",
                    "password": secret["DJM_METABASE_READER_PASSWORD"],
                },
                "is_full_sync": False,
                "schedules": {},
            },
        )
    existing_cards = api(session, "GET", "/api/card")
    for name, *_ in QUESTIONS:
        if unique(existing_cards, name):
            raise RuntimeError(f"Question {name!r} exists without the dashboard; inspect it first")
    cards = []
    for name, display, query, settings in QUESTIONS:
        card = api(
            session,
            "POST",
            "/api/card",
            {
                "name": name,
                "type": "question",
                "display": display,
                "visualization_settings": settings,
                "dataset_query": {
                    "database": db["id"],
                    "type": "native",
                    "native": {"query": query},
                },
            },
        )
        cards.append(card["id"])
    dashboard = api(
        session,
        "POST",
        "/api/dashboard",
        {
            "name": DASHBOARD_NAME,
            "description": "Dữ liệu quan sát từ TopDev; ngày là lần thấy đầu, không phải ngày đăng. "
            "Lương chỉ gồm tin có lương, theo VND/tháng.",
        },
    )
    dashcards = [
        {
            "id": -i - 1,
            "card_id": card,
            "row": 0 if i == 0 else 8,
            "col": 0 if i < 2 else 12,
            "size_x": 24 if i == 0 else 12,
            "size_y": 8,
        }
        for i, card in enumerate(cards)
    ]
    api(session, "PUT", f"/api/dashboard/{dashboard['id']}", {"dashcards": dashcards})
    print(f"Dashboard created: {BASE_URL}/dashboard/{dashboard['id']}")


def main():
    local = dotenv_values(ROOT / ".env")
    secret = dotenv_values(ROOT / ".env.metabase")
    email = os.environ.get("DJM_METABASE_ADMIN_EMAIL") or input("Metabase admin email: ")
    password = os.environ.get("DJM_METABASE_ADMIN_PASSWORD") or getpass.getpass(
        "Metabase admin password: "
    )
    with requests.Session() as session:
        session.headers["X-Metabase-Session"] = api(
            session, "POST", "/api/session", {"username": email, "password": password}
        )["id"]
        provision(session, local, secret)


if __name__ == "__main__":
    main()

from collections.abc import Generator
from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.cli.seed_demo import run_seed
from app.core.config import Settings
from app.core.database import get_db
from app.main import create_app
from app.services.auth import create_initial_admin


def _build_client(test_settings: Settings, db_session: Session) -> TestClient:
    app = create_app(test_settings)

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    return TestClient(app, base_url="http://testserver/api/v1")


def test_seed_demo_is_idempotent_and_generates_anomalies_and_insights(
    test_settings: Settings, db_session: Session
) -> None:
    admin_pw = "DemoAdminSecret#2026"
    create_initial_admin(
        db_session,
        email="seed.admin@energygrid.example",
        full_name="Seed Admin",
        password=admin_pw,
    )

    anchor = datetime(2026, 12, 5, 18, 0, tzinfo=UTC)
    with _build_client(test_settings, db_session) as client:
        first = run_seed(
            client=client,  # type: ignore[arg-type]
            email="seed.admin@energygrid.example",
            password=admin_pw,
            anchor_utc=anchor,
        )
        assert first.facilities_created == 2
        assert first.zones_created == 4
        assert first.meters_created == 8
        assert first.readings_inserted == 4 * (18 * 24) + 4 * 48
        assert first.readings_duplicates == 0
        assert first.anomalies_total >= 4
        assert first.anomalies_transitioned >= 2
        assert first.insights_total >= 3

        login = client.post(
            "/auth/login",
            json={"email": "seed.admin@energygrid.example", "password": admin_pw},
        ).json()
        headers = {"Authorization": f"Bearer {login['access_token']}"}
        all_anom = client.get("/anomalies", headers=headers, params={"page_size": 100}).json()["items"]
        severities = {item["severity"] for item in all_anom}
        statuses = {item["status"] for item in all_anom}
        assert {"Elevated", "High", "Critical"}.issubset(severities)
        assert {"Open", "Acknowledged", "Assigned"}.issubset(statuses)

        second = run_seed(
            client=client,  # type: ignore[arg-type]
            email="seed.admin@energygrid.example",
            password=admin_pw,
            anchor_utc=anchor,
        )
        assert second.facilities_created == 0
        assert second.zones_created == 0
        assert second.meters_created == 0
        assert second.readings_inserted == 0
        assert second.readings_duplicates == first.readings_inserted
        assert second.anomalies_transitioned == 0
        assert second.insights_transitioned == 0

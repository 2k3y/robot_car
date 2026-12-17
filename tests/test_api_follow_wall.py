import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from fastapi import FastAPI

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fastapi"))
from app.dependencies.runtime import get_runtime
from app.routers import hardware, movements

from services.movement_service import MovementBusyError


class StubMovement:
    def __init__(self, error=None, log_path=None):
        self.error = error
        self.last_log_path = log_path

    def start_follow_wall(self, duration_s):
        if self.error:
            raise self.error
        return SimpleNamespace(
            id=1,
            car_id=1,
            direction="forward",
            speed=0.5,
            target_distance=None,
            target_duration=duration_s,
            actual_duration=None,
            status="RUNNING",
            stop_reason=None,
            created_at="2026-01-01T00:00:00",
        )


def client_for(movement):
    app = FastAPI()
    app.include_router(movements.router)
    app.dependency_overrides[get_runtime] = lambda: SimpleNamespace(movement=movement)
    return TestClient(app)


def test_follow_wall_accepted():
    response = client_for(StubMovement()).post(
        "/movements/follow-wall", json={"duration_s": 5}
    )
    assert response.status_code == 202
    assert response.json()["target_duration"] == 5


@pytest.mark.parametrize(
    "error, code", [(MovementBusyError("едет"), 409), (ValueError("плохо"), 400)]
)
def test_follow_wall_errors(error, code):
    response = client_for(StubMovement(error=error)).post(
        "/movements/follow-wall", json={"duration_s": 5}
    )
    assert response.status_code == code


def test_last_log(tmp_path):
    assert (
        client_for(StubMovement()).get("/movements/follow-wall/last-log").status_code
        == 404
    )
    path = tmp_path / "wall.csv"
    path.write_text("k,t_s\n0,0.0\n", encoding="utf-8")
    response = client_for(StubMovement(log_path=path)).get(
        "/movements/follow-wall/last-log"
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert response.text.startswith("k,t_s")


def test_motors_apply_busy_during_movement():
    runtime = SimpleNamespace(
        movement=SimpleNamespace(status=lambda: "MOVING"),
        motor=SimpleNamespace(motor_ids=(1, 2, 3, 4)),
        settings_store=SimpleNamespace(
            all=lambda: {
                1: {"duty_percent": 50, "duration_s": 1, "direction": "forward"}
            }
        ),
    )
    app = FastAPI()
    app.include_router(hardware.router)
    app.dependency_overrides[get_runtime] = lambda: runtime
    response = TestClient(app).post("/motors/apply")
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "MOTOR_BUSY"

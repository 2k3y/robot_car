from sqlalchemy import select
from models.calibration import CalibrationPoint
class CalibrationRepository:
    def __init__(self, session_factory): self.session_factory=session_factory
    def all(self):
        with self.session_factory() as s:
            rows=list(s.scalars(select(CalibrationPoint).order_by(CalibrationPoint.speed)).all())
            for row in rows: s.expunge(row)
            return rows
    def add(self, point):
        with self.session_factory() as s:
            s.add(point); s.commit(); s.refresh(point); s.expunge(point); return point

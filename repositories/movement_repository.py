from models.movement import Movement
class MovementRepository:
    def __init__(self, session_factory): self.session_factory=session_factory
    def create(self, movement):
        with self.session_factory() as s:
            s.add(movement); s.commit(); s.refresh(movement); s.expunge(movement); return movement
    def get(self, movement_id):
        with self.session_factory() as s:
            item=s.get(Movement,movement_id)
            if item is not None: s.expunge(item)
            return item
    def finish(self, movement_id, status, reason, actual_s):
        with self.session_factory() as s:
            item=s.get(Movement,movement_id)
            if item:
                item.status,item.stop_reason,item.actual_duration=status,reason,actual_s
                s.commit()
    def fail_running(self):
        with self.session_factory() as s:
            rows=s.query(Movement).filter(Movement.status=='RUNNING').all()
            for row in rows: row.status,row.stop_reason='FAILED','ERROR'
            s.commit()

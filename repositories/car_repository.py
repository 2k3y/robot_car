from sqlalchemy import select
from models.car import Car
class CarRepository:
    def __init__(self, session_factory): self.session_factory=session_factory
    def get(self):
        with self.session_factory() as s:
            car=s.scalar(select(Car).order_by(Car.id))
            if car is None: raise LookupError('В таблице car нет записи о машинке')
            s.expunge(car); return car

from sqlalchemy import select
from sqlalchemy.orm import Session

from models.component import Component


class ComponentRepository:

    def __init__(self, session: Session):
        self.session = session

    def add(self, component: Component) -> Component:
        self.session.add(component)
        self._commit()
        self.session.refresh(component)

        return component

    def get(self, component_id: int) -> Component | None:
        return self.session.get(Component, component_id)

    def list(self) -> list[Component]:
        statement = select(Component).order_by(Component.id)

        return list(self.session.scalars(statement).all())

    def update(self, component: Component) -> Component:
        self.session.add(component)
        self._commit()
        self.session.refresh(component)

        return component

    def delete(self, component_id: int) -> bool:
        component = self.get(component_id)

        if component is None:
            return False

        self.session.delete(component)
        self._commit()

        return True

    def _commit(self):
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
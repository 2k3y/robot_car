from sqlalchemy import select
from sqlalchemy.orm import Session

from models.component import BaseEntity


class ComponentRepository:
    """
    Репозиторий общей базовой сущности.

    SQLAlchemy самостоятельно определяет конкретный класс
    компонента по полю type.
    """

    def __init__(self, session: Session):
        self.session = session

    def add(self, component: BaseEntity) -> BaseEntity:
        self.session.add(component)
        self._commit()

        self.session.refresh(component)

        return component

    def get(self, component_id: int) -> BaseEntity | None:
        return self.session.get(BaseEntity, component_id)

    def list(self) -> list[BaseEntity]:
        statement = (
            select(BaseEntity)
            .order_by(BaseEntity.id)
        )

        return list(self.session.scalars(statement).all())

    def update(self, component: BaseEntity) -> BaseEntity:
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

    def _commit(self) -> None:
        try:
            self.session.commit()

        except Exception:
            self.session.rollback()
            raise
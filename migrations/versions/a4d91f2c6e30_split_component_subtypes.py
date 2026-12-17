#Миграция для корневой базы. че делает: Проверяет старые записи.Создаёт три таблицы. Переносит данные. Удаляет специализированные колонки из component. Поддерживает обратный переход через downgrade().

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a4d91f2c6e30"

down_revision: Union[str, Sequence[str], None] = "3c8caa56f009"

branch_labels: Union[str, Sequence[str], None] = None

depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:

    bind = op.get_bind()

    # Проверяем, что в БД нет неизвестных типов.
    unknown_types = bind.execute(
        sa.text(
            "SELECT id, type FROM component "
            "WHERE type NOT IN ('motor', 'servo', 'sensor')"
        )
    ).fetchall()

    if unknown_types:
        raise RuntimeError(
            "Нельзя разделить component: найдены неизвестные типы "
            f"(id, type): {unknown_types}"
        )

    # Проверяем обязательные параметры моторов.
    invalid_motors = bind.execute(
        sa.text(
            "SELECT id FROM component WHERE type = 'motor' "
            "AND (pin_forward IS NULL "
            "OR pin_backward IS NULL "
            "OR pin_pwm IS NULL)"
        )
    ).fetchall()

    # Проверяем параметры серво.
    invalid_servos = bind.execute(
        sa.text(
            "SELECT id FROM component "
            "WHERE type = 'servo' AND pin_servo IS NULL"
        )
    ).fetchall()

    # Проверяем параметры датчиков.
    invalid_sensors = bind.execute(
        sa.text(
            "SELECT id FROM component WHERE type = 'sensor' "
            "AND (pin_trig IS NULL OR pin_echo IS NULL)"
        )
    ).fetchall()

    if invalid_motors or invalid_servos or invalid_sensors:

        raise RuntimeError(
            "Нельзя разделить component: найдены записи "
            "без обязательных пинов. "
            f"motors={invalid_motors}, "
            f"servos={invalid_servos}, "
            f"sensors={invalid_sensors}"
        )

    # Создаём таблицу моторов.
    op.create_table(
        "motor_component",

        sa.Column(
            "id",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "pin_forward",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "pin_backward",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "pin_pwm",
            sa.Integer(),
            nullable=False,
        ),

        sa.ForeignKeyConstraint(
            ["id"],
            ["component.id"],
            ondelete="CASCADE",
        ),

        sa.PrimaryKeyConstraint("id"),
    )

    # Создаём таблицу серво.
    op.create_table(
        "servo_component",

        sa.Column(
            "id",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "pin_servo",
            sa.Integer(),
            nullable=False,
        ),

        sa.ForeignKeyConstraint(
            ["id"],
            ["component.id"],
            ondelete="CASCADE",
        ),

        sa.PrimaryKeyConstraint("id"),
    )

    # Создаём таблицу датчиков.
    op.create_table(
        "sensor_component",

        sa.Column(
            "id",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "pin_trig",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "pin_echo",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "min_interval_ms",
            sa.Integer(),
            server_default=sa.text("60"),
            nullable=False,
        ),

        sa.ForeignKeyConstraint(
            ["id"],
            ["component.id"],
            ondelete="CASCADE",
        ),

        sa.PrimaryKeyConstraint("id"),
    )

    # Переносим моторы.
    op.execute(
        sa.text(
            "INSERT INTO motor_component "
            "(id, pin_forward, pin_backward, pin_pwm) "
            "SELECT id, pin_forward, pin_backward, pin_pwm "
            "FROM component WHERE type = 'motor'"
        )
    )

    # Переносим серво.
    op.execute(
        sa.text(
            "INSERT INTO servo_component (id, pin_servo) "
            "SELECT id, pin_servo "
            "FROM component WHERE type = 'servo'"
        )
    )

    # Переносим датчики.
    # Если min_interval_ms был NULL, устанавливаем 60.
    op.execute(
        sa.text(
            "INSERT INTO sensor_component "
            "(id, pin_trig, pin_echo, min_interval_ms) "
            "SELECT id, pin_trig, pin_echo, "
            "COALESCE(min_interval_ms, 60) "
            "FROM component WHERE type = 'sensor'"
        )
    )

    # Удаляем специфические поля из общей таблицы.
    # SQLite перестраивает таблицу.
    with op.batch_alter_table(
        "component",
        recreate="always",
    ) as batch_op:

        batch_op.drop_column("pin_forward")
        batch_op.drop_column("pin_backward")
        batch_op.drop_column("pin_pwm")

        batch_op.drop_column("pin_trig")
        batch_op.drop_column("pin_echo")

        batch_op.drop_column("pin_servo")
        batch_op.drop_column("min_interval_ms")


def downgrade() -> None:

    # Возвращаем старые nullable-поля.
    op.add_column(
        "component",
        sa.Column("pin_forward", sa.Integer(), nullable=True),
    )

    op.add_column(
        "component",
        sa.Column("pin_backward", sa.Integer(), nullable=True),
    )

    op.add_column(
        "component",
        sa.Column("pin_pwm", sa.Integer(), nullable=True),
    )

    op.add_column(
        "component",
        sa.Column("pin_trig", sa.Integer(), nullable=True),
    )

    op.add_column(
        "component",
        sa.Column("pin_echo", sa.Integer(), nullable=True),
    )

    op.add_column(
        "component",
        sa.Column("pin_servo", sa.Integer(), nullable=True),
    )

    op.add_column(
        "component",
        sa.Column("min_interval_ms", sa.Integer(), nullable=True),
    )

    # Возвращаем характеристики моторов.
    op.execute(
        sa.text(
            "UPDATE component SET "
            "pin_forward = "
            "(SELECT pin_forward FROM motor_component "
            "WHERE motor_component.id = component.id), "

            "pin_backward = "
            "(SELECT pin_backward FROM motor_component "
            "WHERE motor_component.id = component.id), "

            "pin_pwm = "
            "(SELECT pin_pwm FROM motor_component "
            "WHERE motor_component.id = component.id) "

            "WHERE type = 'motor'"
        )
    )

    # Возвращаем характеристики серво.
    op.execute(
        sa.text(
            "UPDATE component SET "
            "pin_servo = "
            "(SELECT pin_servo FROM servo_component "
            "WHERE servo_component.id = component.id) "

            "WHERE type = 'servo'"
        )
    )

    # Возвращаем характеристики датчиков.
    op.execute(
        sa.text(
            "UPDATE component SET "

            "pin_trig = "
            "(SELECT pin_trig FROM sensor_component "
            "WHERE sensor_component.id = component.id), "

            "pin_echo = "
            "(SELECT pin_echo FROM sensor_component "
            "WHERE sensor_component.id = component.id), "

            "min_interval_ms = "
            "(SELECT min_interval_ms FROM sensor_component "
            "WHERE sensor_component.id = component.id) "

            "WHERE type = 'sensor'"
        )
    )

    # Удаляем дочерние таблицы.
    op.drop_table("sensor_component")
    op.drop_table("servo_component")
    op.drop_table("motor_component")
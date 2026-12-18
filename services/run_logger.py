import csv
from pathlib import Path
from typing import ClassVar


class RunLogger:
    """CSV-лог одного заезда: одна строка на шаг цикла."""

    COLUMNS: ClassVar[list[str]] = [
        "k",
        "t_s",
        "distance_cm",
        "error_cm",
        "change_cm",
        "psi",
        "delta",
        "e_pred",
        "left_duty",
        "right_duty",
        "sensor_ok",
    ]

    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # Файл открыт весь заезд, закрывает close()
        self.file = open(self.path, "w", newline="", encoding="utf-8")  # noqa: SIM115
        self.writer = csv.writer(self.file)
        self.writer.writerow(self.COLUMNS)

    def log(
        self,
        k,
        t_s,
        distance_cm,
        error_cm,
        change_cm,
        psi,
        delta,
        e_pred,
        left_duty,
        right_duty,
        sensor_ok=True,
    ):
        self.writer.writerow(
            [
                k,
                round(t_s, 3),
                round(distance_cm, 1),
                round(error_cm, 1),
                round(change_cm, 1),
                round(psi, 4),
                round(delta, 4),
                round(e_pred, 1),
                round(left_duty, 1),
                round(right_duty, 1),
                int(sensor_ok),
            ]
        )
        # Строка сразу на диск: при падении лог не теряется
        self.file.flush()

    def close(self):
        if not self.file.closed:
            self.file.close()

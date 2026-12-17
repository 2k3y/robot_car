"""Атомарное файловое хранилище подготовленных настроек моторов."""
import json
import os
import threading
from pathlib import Path


class MotorSettingsStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()

    def all(self):
        with self._lock:
            if not self.path.exists():
                return {}
            try:
                raw = json.loads(self.path.read_text(encoding='utf-8'))
                if not isinstance(raw, dict):
                    raise ValueError('Корень JSON должен быть объектом')
                return {int(key): value for key, value in raw.items()}
            except (json.JSONDecodeError, TypeError, ValueError) as exc:
                raise ValueError(f'Файл настроек моторов повреждён: {exc}') from exc

    def put(self, motor_id, params):
        with self._lock:
            data = self.all()
            data[int(motor_id)] = params
            self._write(data)
            return data

    def clear_if_unchanged(self, expected):
        with self._lock:
            current = self.all()
            if current != expected:
                raise RuntimeError('Настройки изменились во время применения; файл не очищен')
            self._write({})

    def _write(self, data):
        temp = self.path.with_suffix(self.path.suffix + '.tmp')
        with temp.open('w', encoding='utf-8') as file:
            json.dump({str(k): v for k, v in sorted(data.items())}, file,
                      ensure_ascii=False, indent=2)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp, self.path)

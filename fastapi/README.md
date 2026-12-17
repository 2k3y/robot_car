# Robot Car FastAPI

FastAPI — только уровень L3. Он вызывает L2 (`MovementService`, `CalibrationService`) и L1 (`MotorService`, GPIO hardware). Эмуляторы Fake удалены: приложение работает только с реальным оборудованием через `gpiozero`.

## Запуск

Из каталога `fastapi/` на Raspberry Pi:

```bash
pip install -r ../requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

База SQLite: `fastapi/data/db.sqlite3`. Конфигурация GPIO, радиус колеса и параметры компонентов читаются из БД. `config.py` содержит только ограничения и параметры безопасности.

Если GPIO, драйвер, датчик, серво или конфигурация БД недоступны, приложение не падает при старте: API остаётся доступным для диагностики и управления записями компонентов, а эндпоинты, которым требуется железо, возвращают HTTP 503 с кодом `HARDWARE_UNAVAILABLE`. После исправления причины требуется перезапуск приложения.

## Моторы: подготовка и применение

`POST /motors/{motor_id}/run` теперь **не запускает мотор**. Он валидирует и сохраняет настройки указанного мотора в `fastapi/data/motor_settings.json`:

```json
{
  "duty_percent": 55,
  "duration_s": 3,
  "direction": "forward"
}
```

Пример запроса:

```http
POST /motors/1/run
Content-Type: application/json

{"duty_percent":55,"duration_s":3,"direction":"forward"}
```

Можно таким образом подготовить настройки для нескольких моторов. JSON записывается атомарно (временный файл + `os.replace` + `fsync`), поэтому подготовленные параметры переживают аварийное завершение сервера.

`POST /motors/apply` читает все сохранённые настройки, проверяет их и запускает все перечисленные моторы группой. После успешного запуска файл очищается. Если запуск не удался, настройки остаются в JSON. Пустой файл/набор настроек даёт HTTP 409 `NO_PENDING_SETTINGS`; занятые моторы — HTTP 409 `MOTOR_BUSY`; отсутствующий мотор — HTTP 404; некорректные параметры — HTTP 400; недоступное железо — HTTP 503.

`Idempotency-Key` поддерживается для подготовки настроек через `/motors/{motor_id}/run`. Стоп (`POST /motors/stop`) можно вызывать повторно.

## Остальные основные эндпоинты

- `POST /movements` — движение по угловой скорости и расстоянию либо времени.
- `POST /movements/stop` — остановка движения.
- `GET /movements/{id}` — запись движения.
- `GET /status` — состояние машинки.
- `GET /calibration`, `POST /calibration` — калибровка.
- `GET /distance` — измерение расстояния.
- `PUT /servo` — поворот серво.
- `POST /motors/stop` — остановка моторов.
- `GET/POST /components`, `PATCH /components/{id}` — компоненты и GPIO-пины.

Документация OpenAPI: `/docs`.

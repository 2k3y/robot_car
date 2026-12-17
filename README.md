# robot_car

Машинка на Raspberry Pi с четырьмя моторами и ультразвуковым датчиком. Умеет ехать с заданной скоростью и вдоль стены. Управляется по HTTP.

## Установка

```bash
python -m venv .venv
.venv\Scripts\activate          # на Raspberry Pi: source .venv/bin/activate
pip install -r requirements.txt
```

## База данных

Баз две: `robot_car.db` для скриптов в корне и `fastapi/data/db.sqlite3` для API. Таблицы создают миграции.

Первый раз:

```bash
alembic upgrade head
python -m db.seed
cd fastapi
alembic upgrade head
python seed_fastapi_db.py
```

После обновления кода достаточно `alembic upgrade head` в корне и в `fastapi`. Seed повторно не нужен.

Если база API создана старой версией без миграций (`alembic upgrade head` пишет `table ... already exists`), в папке `fastapi` сначала выполните `alembic stamp 3c8caa56f009`, потом `alembic upgrade head`.

## Запуск API (на Raspberry Pi)

```bash
cd fastapi
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Все запросы описаны на странице `http://<адрес Pi>:8000/docs`.

## Езда вдоль стены

Стена слева, машинка держит до неё 25 см. Настройки в `config.py` (`WALL_*`, `MODEL_*`), лог каждого заезда пишется в `logs/`.

Проверить без машинки:

```bash
python run_wall_follow.py --sim
```

## Тесты

```bash
pytest
```

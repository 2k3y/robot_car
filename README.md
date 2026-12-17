# robot_car

Машинка на Raspberry Pi с четырьмя моторами и ультразвуковым датчиком. Умеет ехать с заданной скоростью и вдоль стены. Управляется по HTTP.

## Установка

```bash
git clone https://github.com/2k3y/robot_car.git
cd robot_car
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

## Запуск на машинке (Raspberry Pi)

API на Raspberry Pi (к нему подключается гуишка):

```bash
cd fastapi
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Все запросы описаны на странице `http://<адрес Pi>:8000/docs`.

Езда вдоль стены без API (сам API при этом должен быть остановлен, иначе обе программы займут одни и те же пины):

```bash
python run_wall_follow.py --duration 10
```

Перед первой поездкой поднимите колёса и проверьте, что датчик поворачивается влево. Если он смотрит вправо, поставьте в `config.py` `SERVO_WALL_ANGLE = SERVO_MIN_ANGLE`.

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

# robot_car

Машинка на Raspberry Pi с четырьмя моторами и ультразвуковым датчиком. Умеет ехать с заданной скоростью и вдоль стены. Управляется по HTTP.

## Установка

```bash
python -m venv .venv
.venv\Scripts\activate          # на Raspberry Pi: source .venv/bin/activate
pip install -r requirements.txt
```

## Запуск на Raspberry Pi

```bash
cd fastapi
python seed_fastapi_db.py       # только первый раз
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

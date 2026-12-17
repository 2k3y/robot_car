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

ПО БД:
## Работа с бд и запуск проекта

В проекте используются две независимые SQLite-базы:

- `robot_car.db` — основная база, используемая корневыми сервисами и скриптами.
- `fastapi/data/db.sqlite3` — база, используемая FastAPI.

Структура моделей у обеих баз общая, но миграции и первоначальное заполнение выполняются отдельно.

### 1. Если скачиваете проект впервые

Клонируем рабочую ветку:

```powershell
git clone --branch feature/database https://github.com/2k3y/robot_car.git
cd robot_car
```

Создаём и активируем виртуальное окружение:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Устанавливаем зависимости:

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Создаём таблицы и применяем миграции основной базы:

```powershell
alembic upgrade head
```

Заполняем основную базу:

```powershell
python -m db.seed
```

Переходим к FastAPI:

```powershell
cd fastapi
```

Создаём таблицы и применяем миграции FastAPI-базы:

```powershell
alembic upgrade head
```

Заполняем FastAPI-базу:

```powershell
python seed_fastapi_db.py
```

Возвращаемся в корень проекта:

```powershell
cd ..
```

### 2. Если проект уже был скачан ранее (например, ветка fastapi)

Получаем последние изменения:

```powershell
git fetch origin
git switch feature/database
git pull --ff-only origin feature/database
```

Если локальной ветки `feature/database` ещё нет:

```powershell
git switch --track -c feature/database origin/feature/database
```

Активируем существующее виртуальное окружение:

```powershell
.\.venv\Scripts\Activate.ps1
```

Обновляем зависимости:

```powershell
pip install -r requirements.txt
```

Обновляем основную базу:

```powershell
alembic upgrade head
```

Обновляем FastAPI-базу:

```powershell
cd fastapi
alembic upgrade head
cd ..
```

Миграции сохраняют существующие записи и переносят параметры компонентов в новые таблицы.

**Важно:** если база уже заполнена, повторно запускать seed для обновления параметров не нужно. Сиды не синхронизируют существующие записи с `config.py`. Они предназначены для первоначального заполнения пустой базы. При наличии компонентов корневой сид пропускает заполнение.

Если у существующей базы нет таблицы `alembic_version`, перед миграцией нужно проверить её фактическую структуру. Не используйте `alembic stamp` без проверки соответствия старой схеме.

### 3. Тесты проекта

Все команды выполняются из корня проекта, если отдельно не указано иное.

```
python -m pytest -q
```

Запускает автоматические тесты проекта.

В частности, проверяются:

- CRUD компонентов: создание, получение, список, изменение и удаление;
- определение конкретного типа компонента через `BaseEntity`;
- обязательные параметры и корректность GPIO;
- обнаружение конфликтов GPIO между компонентами и внутри одного компонента;
- запрет изменения полей, не относящихся к типу компонента;
- сохранение контракта `get_hardware_configs()`;
- совместимость DTO со старыми запросами, содержащими посторонние `null`-поля;
- формирование компактных DTO без ненужных полей.

```
alembic current
alembic check
```

Проверяет текущую ревизию и соответствие основной базы ORM-моделям.

```
python check_db_data.py
```

Показывает содержимое основной базы: машинку, компоненты, движения и калибровки.

Для проверки FastAPI-базы:

```
cd fastapi
alembic current
alembic check
```

Для заполнения пустой FastAPI-базы:

```
python seed_fastapi_db.py
```

### 4. Запуск FastAPI где сваггер

Из папки `fastapi`:

```
python -m uvicorn app.main:app --reload
```
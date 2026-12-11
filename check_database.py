from sqlalchemy import inspect

from db.database import engine


def main():
    inspector = inspect(engine)

    tables = inspector.get_table_names()

    print("Таблицы в базе данных:")

    for table in tables:
        print(f"\n{table}:")

        columns = inspector.get_columns(table)

        for column in columns:
            print(
                f"  {column['name']} — {column['type']}"
            )


if __name__ == "__main__":
    main()
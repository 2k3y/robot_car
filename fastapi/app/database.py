from pathlib import Path
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from db.base import Base

DATA_DIR=Path(__file__).resolve().parents[1]/'data'
DATA_DIR.mkdir(parents=True, exist_ok=True)
DATABASE_URL=f"sqlite:///{DATA_DIR/'db.sqlite3'}"
engine=create_engine(DATABASE_URL, connect_args={'check_same_thread':False})
@event.listens_for(engine,'connect')
def _foreign_keys(connection, _):
    cursor=connection.cursor(); cursor.execute('PRAGMA foreign_keys=ON'); cursor.close()
SessionLocal=sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

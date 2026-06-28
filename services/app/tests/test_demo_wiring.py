import inspect

from app.core import db
from app import main


# init_db зовёт демо-сиды
def test_init_db_seeds_demo() -> None:
    src = inspect.getsource(db.init_db)
    assert "seed_demo" in src
    assert "seed_demo_aircraft" in src


# lifespan запускает демо-цикл
def test_lifespan_runs_demo() -> None:
    src = inspect.getsource(main.lifespan)
    assert "run_demo" in src
    assert "demo_task" in src

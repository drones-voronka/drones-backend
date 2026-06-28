import inspect

import app.core.db as db


# Сид без create_all
def test_init_db_does_not_create_all() -> None:
    source = inspect.getsource(db.init_db)
    assert "create_all" not in source


# Сид присутствует
def test_init_db_seeds_catalog() -> None:
    source = inspect.getsource(db.init_db)
    assert "seed_models" in source

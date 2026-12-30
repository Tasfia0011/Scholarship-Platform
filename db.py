"""Small helper layer over PyMySQL. All SQL is written by hand in routes/."""
from contextlib import contextmanager

import pymysql
from flask import g

import config


def get_db():
    if "db" not in g:
        g.db = pymysql.connect(
            host=config.DB_HOST, port=config.DB_PORT, user=config.DB_USER,
            password=config.DB_PASSWORD, database=config.DB_NAME,
            charset="utf8mb4", autocommit=True,
            cursorclass=pymysql.cursors.DictCursor,
            # reject bad values instead of silently changing them
            init_command="SET SESSION sql_mode='STRICT_ALL_TABLES,NO_ENGINE_SUBSTITUTION'",
        )
    return g.db


def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query(sql, args=()):
    """SELECT returning a list of rows (dicts)."""
    with get_db().cursor() as cur:
        cur.execute(sql, args)
        return list(cur.fetchall())


def query_one(sql, args=()):
    rows = query(sql, args)
    return rows[0] if rows else None


def execute(sql, args=()):
    """INSERT / UPDATE / DELETE. Returns the new AUTO_INCREMENT id, if any."""
    with get_db().cursor() as cur:
        cur.execute(sql, args)
        return cur.lastrowid


@contextmanager
def transaction():
    """Everything inside commits together or not at all."""
    db = get_db()
    db.begin()
    try:
        yield
        db.commit()
    except Exception:
        db.rollback()
        raise

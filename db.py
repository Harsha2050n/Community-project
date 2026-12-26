import sqlite3
from flask import g, current_app

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, password TEXT NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('volunteer','home','admin')),
  name TEXT NOT NULL, phone TEXT NOT NULL DEFAULT '', city TEXT NOT NULL DEFAULT '',
  area TEXT NOT NULL DEFAULT '', about TEXT NOT NULL DEFAULT '',
  skills TEXT NOT NULL DEFAULT '', languages TEXT NOT NULL DEFAULT '',
  days TEXT NOT NULL DEFAULT '', slots TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','verified','suspended')));
CREATE TABLE IF NOT EXISTS activities(
  id INTEGER PRIMARY KEY, home_id INTEGER NOT NULL REFERENCES users(id),
  kind TEXT NOT NULL CHECK(kind IN ('visit','event','support')),
  title TEXT NOT NULL, description TEXT NOT NULL, date TEXT NOT NULL,
  start TEXT NOT NULL, end TEXT NOT NULL, capacity INTEGER NOT NULL CHECK(capacity>0),
  skills TEXT NOT NULL DEFAULT '', languages TEXT NOT NULL DEFAULT '',
  cancelled INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS bookings(
  id INTEGER PRIMARY KEY, activity_id INTEGER NOT NULL REFERENCES activities(id),
  volunteer_id INTEGER NOT NULL REFERENCES users(id),
  status TEXT NOT NULL DEFAULT 'requested'
    CHECK(status IN ('requested','approved','declined','withdrawn','attended','absent')),
  hours REAL NOT NULL DEFAULT 0, feedback TEXT NOT NULL DEFAULT '',
  UNIQUE(activity_id, volunteer_id));
CREATE TABLE IF NOT EXISTS concerns(
  id INTEGER PRIMARY KEY, reporter_id INTEGER NOT NULL REFERENCES users(id),
  activity_id INTEGER NOT NULL REFERENCES activities(id), detail TEXT NOT NULL,
  created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, resolved INTEGER NOT NULL DEFAULT 0);
"""

def connect(path):
    con = sqlite3.connect(path, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con

def get():
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db

def q(sql, *a):
    return get().execute(sql, a).fetchall()

def one(sql, *a):
    return get().execute(sql, a).fetchone()

def run(sql, *a):
    cur = get().execute(sql, a)
    get().commit()
    return cur.lastrowid

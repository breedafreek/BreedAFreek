"""Remembers which deals were already checked, so you get each alert once."""

from __future__ import annotations

import sqlite3
import time


class Store:
    def __init__(self, path: str):
        self.db = sqlite3.connect(path)
        self.db.execute(
            """CREATE TABLE IF NOT EXISTS deals (
                id TEXT PRIMARY KEY, title TEXT, link TEXT, price REAL,
                resale REAL, profit REAL, alerted INTEGER, seen_at REAL)"""
        )
        self.db.commit()

    def seen(self, deal_id: str) -> bool:
        return self.db.execute("SELECT 1 FROM deals WHERE id = ?", (deal_id,)).fetchone() is not None

    def record(self, deal, resale, profit, alerted: bool):
        self.db.execute(
            "INSERT OR REPLACE INTO deals VALUES (?,?,?,?,?,?,?,?)",
            (deal.id, deal.title, deal.link, deal.price, resale, profit, int(alerted), time.time()),
        )
        self.db.commit()

    def recent_hits(self, limit: int = 20):
        return self.db.execute(
            "SELECT title, price, resale, profit, link FROM deals WHERE alerted = 1 "
            "ORDER BY seen_at DESC LIMIT ?",
            (limit,),
        ).fetchall()

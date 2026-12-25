"""The business dataset: a small sample table with one row per quarter."""

from __future__ import annotations

import sqlite3
import statistics

ROWS = [
    # year, quarter, region, product, revenue, cost, profit, customers, conversion_rate, channel
    (2023, 1, "North", "Core Platform", 120000.0, 76000.0, 44000.0, 1800, 0.12, "Enterprise"),
    (2023, 2, "North", "Core Platform", 135000.0, 82000.0, 53000.0, 1950, 0.13, "Enterprise"),
    (2023, 3, "South", "Analytics Suite", 98000.0, 61000.0, 37000.0, 1600, 0.11, "Self-serve"),
    (2023, 4, "South", "Analytics Suite", 110000.0, 67000.0, 43000.0, 1700, 0.12, "Self-serve"),
    (2024, 1, "North", "Core Platform", 148000.0, 90000.0, 58000.0, 2100, 0.14, "Enterprise"),
    (2024, 2, "North", "Core Platform", 162000.0, 96000.0, 66000.0, 2250, 0.15, "Enterprise"),
    (2024, 3, "South", "Analytics Suite", 127000.0, 76000.0, 51000.0, 2050, 0.17, "Self-serve"),
    (2024, 4, "South", "Analytics Suite", 142000.0, 83000.0, 59000.0, 2200, 0.18, "Self-serve"),
    (2025, 1, "North", "Core Platform", 181000.0, 103000.0, 78000.0, 2550, 0.18, "Enterprise"),
    (2025, 2, "North", "Core Platform", 195000.0, 110000.0, 85000.0, 2680, 0.19, "Enterprise"),
    (2025, 3, "South", "Analytics Suite", 154000.0, 89000.0, 65000.0, 2380, 0.2, "Self-serve"),
    (2025, 4, "South", "Analytics Suite", 171000.0, 96000.0, 75000.0, 2500, 0.21, "Self-serve"),
]
YEARS = range(ROWS[0][0], ROWS[-1][0] + 1)


class _Median:
    """MEDIAN() for SQLite, which has no such function in most versions."""

    def __init__(self):
        self.values = []

    def step(self, value):
        self.values.append(value)

    def finalize(self):
        return statistics.median(self.values) if self.values else None


def open_dataset() -> sqlite3.Connection:
    """Open a read-only copy of the dataset. It lives in memory, so the app needs no writable disk."""
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.create_aggregate("MEDIAN", 1, _Median)
    connection.execute(
        """
        CREATE TABLE revenue_metrics (
            year INTEGER NOT NULL,
            quarter INTEGER NOT NULL,
            region TEXT NOT NULL,
            product TEXT NOT NULL,
            revenue REAL NOT NULL,
            cost REAL NOT NULL,
            profit REAL NOT NULL,
            customers INTEGER NOT NULL,
            conversion_rate REAL NOT NULL,
            channel TEXT NOT NULL
        )
        """
    )
    connection.executemany("INSERT INTO revenue_metrics VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", ROWS)
    connection.commit()
    connection.execute("PRAGMA query_only = ON")
    return connection

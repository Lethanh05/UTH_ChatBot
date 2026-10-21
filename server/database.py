"""MySQL access with the same schema, bootstrap, and account seed."""

from dataclasses import dataclass

import pymysql
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

from server.config import settings
from server.security import encrypt


@dataclass
class WriteResult:
    lastrowid: int | None
    rowcount: int


class Database:
    def __init__(self):
        self.engine = create_engine(
            URL.create("mysql+pymysql", username=settings.db_user, password=settings.db_password,
                       host=settings.db_host, port=settings.db_port, database=settings.db_name),
            pool_size=10, max_overflow=0, pool_pre_ping=True,
            connect_args={"charset": "utf8mb4", "autocommit": True},
        )

    def _query(self, sql, params=(), fetch=None):
        connection = self.engine.raw_connection()
        try:
            with connection.cursor(pymysql.cursors.DictCursor) as cursor:
                cursor.execute(sql, params)
                if fetch == "all":
                    return list(cursor.fetchall())
                if fetch == "one":
                    return cursor.fetchone()
                return WriteResult(cursor.lastrowid, cursor.rowcount)
        finally:
            connection.close()

    def all(self, sql, params=()):
        return self._query(sql, params, "all")

    def one(self, sql, params=()):
        return self._query(sql, params, "one")

    def execute(self, sql, params=()):
        return self._query(sql, params)

    def close(self):
        self.engine.dispose()

    def initialize(self):
        settings.validate()
        connection = pymysql.connect(
            host=settings.db_host, port=settings.db_port, user=settings.db_user,
            password=settings.db_password, charset="utf8mb4", autocommit=True,
        )
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    f"CREATE DATABASE IF NOT EXISTS `{settings.db_name}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
        finally:
            connection.close()

        for statement in TABLES:
            self.execute(statement)
        for table, column, definition in (
            ("students", "portal_verified", "TINYINT(1) NOT NULL DEFAULT 0"),
            ("conversations", "is_pinned", "TINYINT(1) NOT NULL DEFAULT 0"),
            ("conversations", "pinned_at", "TIMESTAMP NULL DEFAULT NULL"),
        ):
            if not self.one(f"SHOW COLUMNS FROM {table} LIKE %s", (column,)):
                self.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
        if not self.one("SELECT id FROM students WHERE mssv = %s", ("admin",)):
            self.execute(
                "INSERT INTO students (mssv, password, display_name, faculty, portal_verified) "
                "VALUES (%s, %s, %s, %s, %s)", ("admin", encrypt("123456"), "Admin", None, 0),
            )


TABLES = (
    """CREATE TABLE IF NOT EXISTS students (
        id INT AUTO_INCREMENT PRIMARY KEY,
        mssv VARCHAR(20) UNIQUE NOT NULL,
        password VARCHAR(255) NOT NULL,
        display_name VARCHAR(100) NOT NULL,
        faculty VARCHAR(100),
        portal_verified TINYINT(1) NOT NULL DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE TABLE IF NOT EXISTS conversations (
        id INT AUTO_INCREMENT PRIMARY KEY,
        student_id INT NOT NULL,
        title VARCHAR(255) DEFAULT 'Đoạn chat mới',
        is_pinned TINYINT(1) NOT NULL DEFAULT 0,
        pinned_at TIMESTAMP NULL DEFAULT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
    )""",
    """CREATE TABLE IF NOT EXISTS messages (
        id INT AUTO_INCREMENT PRIMARY KEY,
        conversation_id INT NOT NULL,
        role ENUM('user', 'bot') NOT NULL,
        text TEXT NOT NULL,
        type ENUM('TEXT', 'TABLE') DEFAULT 'TEXT',
        data JSON,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
    )""",
)

db = Database()

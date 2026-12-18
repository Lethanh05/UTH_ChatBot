"""MySQL access and additive schema migrations."""

from contextlib import contextmanager
from dataclasses import dataclass

import pymysql
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

from server.config import settings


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

    @contextmanager
    def transaction(self):
        connection = self.engine.raw_connection()
        try:
            connection.begin()
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _query(self, sql, params=(), fetch=None, *, connection=None):
        owns_connection = connection is None
        if owns_connection:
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
            if owns_connection:
                connection.close()

    def all(self, sql, params=(), *, connection=None):
        return self._query(sql, params, "all", connection=connection)

    def one(self, sql, params=(), *, connection=None):
        return self._query(sql, params, "one", connection=connection)

    def execute(self, sql, params=(), *, connection=None):
        return self._query(sql, params, connection=connection)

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
            ("students", "app_password_hash", "VARCHAR(255) NULL"),
            ("app_sessions", "portal_confirmed", "TINYINT(1) NOT NULL DEFAULT 0"),
            ("student_portal_access", "session_source", "VARCHAR(8) NULL"),
            ("conversations", "is_pinned", "TINYINT(1) NOT NULL DEFAULT 0"),
            ("conversations", "pinned_at", "TIMESTAMP NULL DEFAULT NULL"),
            ("messages", "schedule_context", "JSON NULL"),
        ):
            if not self.one(f"SHOW COLUMNS FROM {table} LIKE %s", (column,)):
                try:
                    self.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
                except pymysql.err.OperationalError as error:
                    if error.args[0] != 1060:  # Another startup added the column.
                        raise
        legacy_password = self.one("SHOW COLUMNS FROM students LIKE 'password'")
        if legacy_password["Null"] == "NO":
            self.execute("ALTER TABLE students MODIFY COLUMN password VARCHAR(255) NULL")


TABLES = (
    """CREATE TABLE IF NOT EXISTS students (
        id INT AUTO_INCREMENT PRIMARY KEY,
        mssv VARCHAR(20) UNIQUE NOT NULL,
        password VARCHAR(255) NULL,
        app_password_hash VARCHAR(255) NULL,
        display_name VARCHAR(100) NOT NULL,
        faculty VARCHAR(100),
        portal_verified TINYINT(1) NOT NULL DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE TABLE IF NOT EXISTS portal_cache (
        student_id INT NOT NULL,
        resource VARCHAR(64) NOT NULL,
        payload MEDIUMBLOB NULL,
        fetched_at DATETIME(6) NULL,
        retry_after DATETIME(6) NULL,
        delete_at DATETIME(6) NOT NULL,
        PRIMARY KEY (student_id, resource),
        INDEX cache_cleanup (delete_at),
        FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
    )""",
    """CREATE TABLE IF NOT EXISTS student_portal_access (
        student_id INT PRIMARY KEY,
        verified_at DATETIME(6) NOT NULL,
        fallback_enabled TINYINT(1) NOT NULL DEFAULT 0,
        session_token BLOB NULL,
        session_expires_at DATETIME(6) NULL,
        session_source VARCHAR(8) NULL,
        FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
    )""",
    """CREATE TABLE IF NOT EXISTS app_sessions (
        token_hash BINARY(32) PRIMARY KEY,
        student_id INT NULL,
        login_method ENUM('portal', 'fallback', 'guest') NOT NULL,
        portal_confirmed TINYINT(1) NOT NULL DEFAULT 0,
        created_at DATETIME(6) NOT NULL,
        expires_at DATETIME(6) NOT NULL,
        idle_expires_at DATETIME(6) NULL,
        INDEX session_expiry (expires_at),
        INDEX session_idle_expiry (idle_expires_at),
        FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
    )""",
    """CREATE TABLE IF NOT EXISTS app_password_sync (
        student_id INT PRIMARY KEY,
        session_hash BINARY(32) NOT NULL,
        candidate_hash VARCHAR(255) NOT NULL,
        expires_at DATETIME(6) NOT NULL,
        INDEX password_sync_expiry (expires_at),
        FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
        FOREIGN KEY (session_hash) REFERENCES app_sessions(token_hash) ON DELETE CASCADE ON UPDATE CASCADE
    )""",
    """CREATE TABLE IF NOT EXISTS guest_turns (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        session_hash BINARY(32) NOT NULL,
        question TEXT NOT NULL,
        answer TEXT NOT NULL,
        expires_at DATETIME(6) NULL,
        INDEX guest_turn_order (session_hash, id),
        INDEX guest_turn_expiry (expires_at),
        FOREIGN KEY (session_hash) REFERENCES app_sessions(token_hash) ON DELETE CASCADE ON UPDATE CASCADE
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
        schedule_context JSON NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
    )""",
)

db = Database()

"""Local SQLite account storage for FinSentix."""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any


class AccountStore:
    """Manage local accounts and administrator roles."""

    _ITERATIONS = 310_000

    def __init__(self, database_path: str | Path | None = None) -> None:
        if database_path is None:
            data_directory = Path(
                os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share")
            ) / "FinSentix"
            data_directory.mkdir(parents=True, exist_ok=True)
            database_path = data_directory / "finsentix.sqlite3"
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with closing(self._connect()) as connection, connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    username TEXT PRIMARY KEY COLLATE NOCASE,
                    email TEXT NOT NULL,
                    address TEXT NOT NULL,
                    password_salt BLOB NOT NULL,
                    password_hash BLOB NOT NULL,
                    role TEXT NOT NULL CHECK (role IN ('admin', 'user')),
                    authorized INTEGER NOT NULL CHECK (authorized IN (0, 1)),
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(users)")
            }
            reset_code_columns = {
                "reset_code_salt",
                "reset_code_hash",
                "reset_code_expires_at",
            }
            if reset_code_columns.issubset(columns):
                connection.execute(
                    """
                    UPDATE users
                    SET reset_code_salt = NULL, reset_code_hash = NULL,
                        reset_code_expires_at = NULL
                    """
                )
            connection.execute("UPDATE users SET authorized = 1")

    @staticmethod
    def _password_hash(password: str, salt: bytes) -> bytes:
        return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, AccountStore._ITERATIONS)

    @staticmethod
    def _public_user(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "username": row["username"],
            "email": row["email"],
            "address": row["address"],
            "role": row["role"],
            "authorized": bool(row["authorized"]),
            "created_at": row["created_at"],
        }

    def create_user(
        self, username: str, email: str, address: str, password: str
    ) -> dict[str, Any]:
        username = username.strip()
        email = email.strip()
        if not username or not email or not password:
            raise ValueError("Username, email, and password are required.")
        if len(password) < 8:
            raise ValueError("Password must be at least 8 characters long.")

        salt = secrets.token_bytes(16)
        password_hash = self._password_hash(password, salt)
        with closing(self._connect()) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            if connection.execute(
                "SELECT 1 FROM users WHERE username = ?", (username,)
            ).fetchone():
                raise ValueError("That username is already registered.")
            has_admin = connection.execute(
                "SELECT 1 FROM users WHERE role = 'admin' LIMIT 1"
            ).fetchone()
            role = "user" if has_admin else "admin"
            authorized = 1
            connection.execute(
                """
                INSERT INTO users
                    (username, email, address, password_salt, password_hash, role, authorized)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (username, email, address.strip(), salt, password_hash, role, authorized),
            )
            row = connection.execute(
                "SELECT * FROM users WHERE username = ?", (username,)
            ).fetchone()
        return self._public_user(row)

    def authenticate(self, username: str, password: str) -> dict[str, Any]:
        with closing(self._connect()) as connection, connection:
            row = connection.execute(
                "SELECT * FROM users WHERE username = ?", (username.strip(),)
            ).fetchone()
        if row is None or not hmac.compare_digest(
            self._password_hash(password, row["password_salt"]), row["password_hash"]
        ):
            raise ValueError("Invalid username or password.")
        return self._public_user(row)

    def list_users(self) -> list[dict[str, Any]]:
        with closing(self._connect()) as connection, connection:
            rows = connection.execute(
                """
                SELECT username, email, address, role, authorized, created_at
                FROM users
                ORDER BY CASE role WHEN 'admin' THEN 0 ELSE 1 END, username COLLATE NOCASE
                """
            ).fetchall()
        return [self._public_user(row) for row in rows]

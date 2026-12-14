import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from finsentix.store import AccountStore


class AccountStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp_directory = tempfile.TemporaryDirectory()
        self.store = AccountStore(Path(self.temp_directory.name) / "accounts.sqlite3")

    def tearDown(self):
        self.temp_directory.cleanup()

    def test_new_accounts_can_sign_in_without_admin_approval(self):
        admin = self.store.create_user("owner", "owner@example.com", "", "securepass1")
        user = self.store.create_user("analyst", "analyst@example.com", "London", "securepass2")

        self.assertEqual((admin["role"], admin["authorized"]), ("admin", True))
        self.assertEqual((user["role"], user["authorized"]), ("user", True))
        self.assertEqual(self.store.authenticate("analyst", "securepass2")["username"], "analyst")

    def test_existing_pending_accounts_are_activated_on_store_upgrade(self):
        self.store.create_user("owner", "owner@example.com", "", "securepass1")
        self.store.create_user("analyst", "analyst@example.com", "", "securepass2")
        with closing(sqlite3.connect(self.store.database_path)) as connection, connection:
            connection.execute("UPDATE users SET authorized = 0 WHERE username = 'analyst'")

        upgraded_store = AccountStore(self.store.database_path)
        user = upgraded_store.authenticate("analyst", "securepass2")

        self.assertTrue(user["authorized"])

    def test_existing_database_remains_login_compatible(self):
        legacy_path = Path(self.temp_directory.name) / "legacy.sqlite3"
        salt = b"legacy-salt-1234"
        password_hash = AccountStore._password_hash("legacyPassword8", salt)
        with closing(sqlite3.connect(legacy_path)) as connection, connection:
            connection.execute(
                """
                CREATE TABLE users (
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
            connection.execute(
                """
                INSERT INTO users
                    (username, email, address, password_salt, password_hash, role, authorized)
                VALUES (?, ?, ?, ?, ?, 'admin', 1)
                """,
                ("owner", "owner@example.com", "", salt, password_hash),
            )

        upgraded_store = AccountStore(legacy_path)
        self.assertEqual(
            upgraded_store.authenticate("owner", "legacyPassword8")["username"],
            "owner",
        )

    def test_user_listing_never_contains_password_credentials(self):
        self.store.create_user("owner", "owner@example.com", "", "securepass1")
        users = self.store.list_users()

        for user in users:
            self.assertTrue({"password", "password_hash", "password_salt"}.isdisjoint(user))

    def test_old_reset_codes_are_invalidated_on_store_upgrade(self):
        self.store.create_user("owner", "owner@example.com", "", "securepass1")
        with closing(sqlite3.connect(self.store.database_path)) as connection, connection:
            connection.execute("ALTER TABLE users ADD COLUMN reset_code_salt BLOB")
            connection.execute("ALTER TABLE users ADD COLUMN reset_code_hash BLOB")
            connection.execute("ALTER TABLE users ADD COLUMN reset_code_expires_at TEXT")
            connection.execute(
                """
                UPDATE users
                SET reset_code_salt = ?, reset_code_hash = ?, reset_code_expires_at = ?
                WHERE username = 'owner'
                """,
                (b"salt", b"hash", "2099-01-01T00:00:00+00:00"),
            )

        AccountStore(self.store.database_path)
        with closing(sqlite3.connect(self.store.database_path)) as connection:
            row = connection.execute(
                """
                SELECT reset_code_salt, reset_code_hash, reset_code_expires_at
                FROM users WHERE username = 'owner'
                """
            ).fetchone()
        self.assertEqual(row, (None, None, None))

    def test_rejects_duplicate_usernames_and_short_passwords(self):
        self.store.create_user("owner", "owner@example.com", "", "securepass1")
        with self.assertRaises(ValueError):
            self.store.create_user("owner", "other@example.com", "", "securepass2")
        with self.assertRaises(ValueError):
            self.store.create_user("new-user", "new@example.com", "", "short")

    def test_bad_password_is_rejected(self):
        self.store.create_user("owner", "owner@example.com", "", "securepass1")
        with self.assertRaises(ValueError):
            self.store.authenticate("owner", "incorrect")


if __name__ == "__main__":
    unittest.main()

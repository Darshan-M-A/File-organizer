# core/security.py
"""
SecurityManager - simple user registration & authentication
Stores salted PBKDF2 password hashes in data/users.json

Usage:
    sm = SecurityManager(app_dir)
    sm.register_user("alice", "password123")
    ok = sm.authenticate("alice", "password123")
"""

import json
import os
import hashlib
import secrets
from pathlib import Path
from typing import Optional, Tuple

PBKDF2_ITERATIONS = 200_000
SALT_BYTES = 16
USER_FILE = "users.json"

class SecurityManager:
    def __init__(self, app_dir: Path):
        self.app_dir = Path(app_dir)
        self.data_dir = self.app_dir / "data"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.users_file = self.data_dir / USER_FILE
        if not self.users_file.exists():
            self._write_json({})

    def _read_json(self):
        try:
            with open(self.users_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def _write_json(self, obj):
        with open(self.users_file, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=2)

    def _hash_password(self, password: str, salt: bytes) -> str:
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
        return dk.hex()

    def register_user(self, username: str, password: str) -> Tuple[bool, str]:
        users = self._read_json()
        if username in users:
            return False, "Username already exists."
        if not username or not password:
            return False, "Username and password required."
        salt = secrets.token_bytes(SALT_BYTES)
        hashed = self._hash_password(password, salt)
        users[username] = {
            "salt": salt.hex(),
            "hash": hashed,
            "created_at": __import__("datetime").datetime.utcnow().isoformat() + "Z"
        }
        self._write_json(users)
        return True, "User registered."

    def authenticate(self, username: str, password: str) -> Tuple[bool, str]:
        users = self._read_json()
        u = users.get(username)
        if not u:
            return False, "User does not exist."
        salt = bytes.fromhex(u["salt"])
        hashed = self._hash_password(password, salt)
        if secrets.compare_digest(hashed, u["hash"]):
            return True, "Authenticated."
        return False, "Invalid credentials."

    def has_user(self) -> bool:
        users = self._read_json()
        return bool(users)

    def list_users(self):
        return list(self._read_json().keys())

    def reset_user(self, username: str) -> Tuple[bool, str]:
        """Remove a user (admin operation)."""
        users = self._read_json()
        if username not in users:
            return False, "User not found."
        users.pop(username)
        self._write_json(users)
        return True, "User removed."

# core/scanner.py
"""
Scanner - heuristic malware scanner and cleaner (quarantine)
Features:
 - extension-based suspicious checks
 - SHA256 hash lookup against a small blacklist (editable)
 - entropy check for packed/encrypted-looking files
 - suspicious string scanning (common malware markers)
 - quarantine (moves file to app_dir/quarantine) or delete

Usage:
    scanner = Scanner(app_dir)
    findings = scanner.scan_path("C:/Users/You/Downloads")
    scanner.quarantine_paths([p1, p2])
"""

import os
import shutil
import json
import hashlib
import math
from pathlib import Path
from typing import List, Dict, Any

BLACKLIST_FILE = "hash_blacklist.json"
QUARANTINE_DIR = "quarantine"

# Some default suspicious extensions and strings (edit as needed)
SUSPICIOUS_EXTS = {
    ".exe", ".scr", ".pif", ".bat", ".cmd", ".vbs", ".js", ".jar", ".ps1"
}
SUSPICIOUS_STRINGS = [
    "CreateRemoteThread", "VirtualAllocEx", "LoadLibraryA", "GetProcAddress",
    "Base64Decode", "WinExec", "ShellExecute", "powershell", "cmd.exe"
]

def sha256_of_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()

def entropy(data: bytes) -> float:
    if not data:
        return 0.0
    freq = {}
    for b in data:
        freq[b] = freq.get(b, 0) + 1
    ent = 0.0
    length = len(data)
    for v in freq.values():
        p = v / length
        ent -= p * math.log2(p)
    return ent

class Scanner:
    def __init__(self, app_dir: Path):
        self.app_dir = Path(app_dir)
        self.data_dir = self.app_dir / "data"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.blacklist_file = self.data_dir / BLACKLIST_FILE
        if not self.blacklist_file.exists():
            # create a small example blacklist (users should edit this)
            self._write_blacklist({"blacklisted_hashes": []})
        self.quarantine = self.app_dir / QUARANTINE_DIR
        self.quarantine.mkdir(parents=True, exist_ok=True)

    def _read_blacklist(self) -> Dict[str, Any]:
        try:
            with open(self.blacklist_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {"blacklisted_hashes": []}

    def _write_blacklist(self, obj):
        with open(self.blacklist_file, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=2)

    def add_hash_to_blacklist(self, h: str):
        data = self._read_blacklist()
        arr = data.get("blacklisted_hashes", [])
        if h not in arr:
            arr.append(h)
            data["blacklisted_hashes"] = arr
            self._write_blacklist(data)

    def is_hash_blacklisted(self, h: str) -> bool:
        data = self._read_blacklist()
        return h in data.get("blacklisted_hashes", [])

    def _scan_file(self, path: Path) -> Dict[str, Any]:
        result = {"path": str(path), "suspicious": False, "reasons": []}
        try:
            if not path.is_file():
                return result
            ext = path.suffix.lower()
            if ext in SUSPICIOUS_EXTS:
                result["suspicious"] = True
                result["reasons"].append(f"suspicious extension {ext}")

            file_hash = sha256_of_file(path)
            if self.is_hash_blacklisted(file_hash):
                result["suspicious"] = True
                result["reasons"].append("hash blacklisted")

            # entropy check - read first 64KiB
            with open(path, "rb") as f:
                sample = f.read(64 * 1024)
            e = entropy(sample)
            # heuristics: entropy > 7.5 often indicates compressed/encrypted/packed
            if e > 7.5:
                result["suspicious"] = True
                result["reasons"].append(f"high entropy {e:.2f}")

            # suspicious strings scan (text decode best-effort)
            try:
                text = sample.decode("utf-8", errors="ignore").lower()
                for s in SUSPICIOUS_STRINGS:
                    if s.lower() in text:
                        result["suspicious"] = True
                        result["reasons"].append(f"found suspicious string: {s}")
                        break
            except Exception:
                pass

            result["hash"] = file_hash
            result["entropy"] = e
        except Exception as ex:
            result["error"] = str(ex)
        return result

    def scan_path(self, path: str, recursive: bool = True) -> List[Dict[str, Any]]:
        """Scan a path (file or directory). Returns list of scan results for files inspected."""
        p = Path(path)
        findings = []
        if p.is_file():
            findings.append(self._scan_file(p))
            return findings
        for root, dirs, files in os.walk(p):
            for name in files:
                fpath = Path(root) / name
                findings.append(self._scan_file(fpath))
            if not recursive:
                break
        return [f for f in findings if f.get("suspicious")]

    def quarantine_paths(self, paths: List[str]) -> Dict[str, str]:
        """Move paths to quarantine. Returns mapping original -> new path (or error)."""
        mapping = {}
        for p in paths:
            try:
                src = Path(p)
                if not src.exists():
                    mapping[p] = "not found"
                    continue
                dest = self.quarantine / (src.name + "_" + hashlib.sha1(str(src).encode()).hexdigest()[:8])
                shutil.move(str(src), str(dest))
                mapping[p] = str(dest)
            except Exception as ex:
                mapping[p] = f"error: {ex}"
        return mapping

    def delete_paths(self, paths: List[str]) -> Dict[str, str]:
        mapping = {}
        for p in paths:
            try:
                src = Path(p)
                if not src.exists():
                    mapping[p] = "not found"
                    continue
                if src.is_file():
                    src.unlink()
                else:
                    shutil.rmtree(src)
                mapping[p] = "deleted"
            except Exception as ex:
                mapping[p] = f"error: {ex}"
        return mapping

"""
Database Management Module
Handles SQLite operations for logging and undo functionality
"""

import sqlite3
import json
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional

class DatabaseManager:
    """Manages SQLite database for file operation logging"""
    
    def __init__(self):
        self.db_dir = Path(__file__).parent.parent / "data"
        self.db_dir.mkdir(exist_ok=True)
        self.db_path = self.db_dir / "file_operations.db"
        self.conn: Optional[sqlite3.Connection] = None
    
    def initialize(self):
        """Initialize database connection and create tables"""
        self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._create_tables()
    
    def _create_tables(self):
        """Create necessary database tables"""
        assert self.conn, "Database connection not initialized"
        cursor = self.conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS file_operations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                operation_type TEXT NOT NULL,
                source_path TEXT NOT NULL,
                destination_path TEXT,
                file_size INTEGER,
                file_hash TEXT,
                category TEXT,
                success BOOLEAN,
                error_message TEXT,
                metadata TEXT
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS duplicate_files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                file_hash TEXT NOT NULL,
                file_path TEXT NOT NULL,
                file_size INTEGER,
                last_seen TEXT,
                UNIQUE(file_hash, file_path)
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                start_time TEXT NOT NULL,
                end_time TEXT,
                operations_count INTEGER DEFAULT 0,
                errors_count INTEGER DEFAULT 0
            )
        ''')
        
        self.conn.commit()
    
    def start_session(self) -> str:
        """Start a new organization session"""
        assert self.conn, "Database connection not initialized"
        session_id = f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT INTO sessions (session_id, start_time)
            VALUES (?, ?)
        ''', (session_id, datetime.now().isoformat()))
        self.conn.commit()
        return session_id
    
    def end_session(self, session_id: str):
        """End an organization session"""
        assert self.conn, "Database connection not initialized"
        cursor = self.conn.cursor()
        cursor.execute('''
            UPDATE sessions 
            SET end_time = ?,
                operations_count = (
                    SELECT COUNT(*) FROM file_operations 
                    WHERE session_id = ? AND success = 1
                ),
                errors_count = (
                    SELECT COUNT(*) FROM file_operations 
                    WHERE session_id = ? AND success = 0
                )
            WHERE session_id = ?
        ''', (datetime.now().isoformat(), session_id, session_id, session_id))
        self.conn.commit()
    
    def log_operation(
        self,
        session_id: str,
        operation_type: str,
        source_path: str,
        destination_path: Optional[str] = None,
        file_size: Optional[int] = None,
        file_hash: Optional[str] = None,
        category: Optional[str] = None,
        success: bool = True,
        error_message: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """Log a file operation"""
        assert self.conn, "Database connection not initialized"
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT INTO file_operations (
                session_id, timestamp, operation_type, source_path,
                destination_path, file_size, file_hash, category,
                success, error_message, metadata
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            session_id,
            datetime.now().isoformat(),
            operation_type,
            source_path,
            destination_path if destination_path else "",
            file_size if file_size is not None else 0,
            file_hash if file_hash else "",
            category if category else "",
            int(success),
            error_message if error_message else "",
            json.dumps(metadata) if metadata else "{}"
        ))
        self.conn.commit()
    
    def get_session_operations(self, session_id: str) -> List[Dict[str, Any]]:
        """Get all operations for a session"""
        assert self.conn, "Database connection not initialized"
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT * FROM file_operations 
            WHERE session_id = ? 
            ORDER BY timestamp DESC
        ''', (session_id,))
        
        rows = [dict(row) for row in cursor.fetchall()]
        for row in rows:
            if row.get("metadata"):
                try:
                    row["metadata"] = json.loads(row["metadata"])
                except Exception:
                    row["metadata"] = {}
        return rows
    
    def rollback_session(self, session_id: str) -> bool:
        """Rollback all successful operations in a session"""
        operations = self.get_session_operations(session_id)
        if not operations:
            return False
        
        rollback_count = 0
        
        for op in reversed(operations):
            if op['success'] and op['operation_type'] in ['move', 'organize']:
                try:
                    if op['destination_path']:
                        source = Path(op['destination_path'])
                        destination = Path(op['source_path'])
                        if source.exists():
                            destination.parent.mkdir(parents=True, exist_ok=True)
                            source.rename(destination)
                            rollback_count += 1
                            self.log_operation(
                                f"rollback_{session_id}",
                                "rollback",
                                str(source),
                                str(destination),
                                success=True
                            )
                except Exception as e:
                    self.log_operation(
                        f"rollback_{session_id}",
                        "rollback",
                        op.get('destination_path', ""),
                        op['source_path'],
                        success=False,
                        error_message=str(e)
                    )
        
        return rollback_count > 0
    
    def add_duplicate(self, file_hash: str, file_path: str, file_size: int):
        """Add or update duplicate file record"""
        assert self.conn, "Database connection not initialized"
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT INTO duplicate_files (file_hash, file_path, file_size, last_seen)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(file_hash, file_path) DO UPDATE SET last_seen=excluded.last_seen
        ''', (file_hash, file_path, file_size, datetime.now().isoformat()))
        self.conn.commit()
    
    def find_duplicates(self) -> Dict[str, List[str]]:
        """Find duplicate files by hash"""
        assert self.conn, "Database connection not initialized"
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT file_hash, GROUP_CONCAT(file_path) as paths
            FROM duplicate_files
            GROUP BY file_hash
            HAVING COUNT(*) > 1
        ''')
        
        duplicates = {}
        for row in cursor.fetchall():
            duplicates[row['file_hash']] = row['paths'].split(',')
        return duplicates
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get database statistics"""
        assert self.conn, "Database connection not initialized"
        cursor = self.conn.cursor()
        cursor.execute('SELECT COUNT(*) as total FROM file_operations')
        total_ops = cursor.fetchone()['total']
        
        cursor.execute('SELECT COUNT(*) as success FROM file_operations WHERE success = 1')
        success_ops = cursor.fetchone()['success']
        
        cursor.execute('''
            SELECT COUNT(*) as sessions 
            FROM sessions 
            WHERE start_time > datetime('now', '-30 days')
        ''')
        recent_sessions = cursor.fetchone()['sessions']
        
        cursor.execute('SELECT COUNT(DISTINCT file_hash) as duplicates FROM duplicate_files')
        duplicate_hashes = cursor.fetchone()['duplicates']
        
        return {
            'total_operations': total_ops,
            'successful_operations': success_ops,
            'recent_sessions': recent_sessions,
            'duplicate_file_groups': duplicate_hashes
        }
    
    def export_logs(self, format_type: str = 'json', session_id: Optional[str] = None) -> str:
        """Export logs to JSON or CSV format"""
        assert self.conn, "Database connection not initialized"
        cursor = self.conn.cursor()
        
        query = 'SELECT * FROM file_operations'
        params: tuple = ()
        
        if session_id:
            query += ' WHERE session_id = ?'
            params = (session_id,)
        
        query += ' ORDER BY timestamp DESC'
        cursor.execute(query, params)
        data = [dict(row) for row in cursor.fetchall()]
        
        if format_type.lower() == 'json':
            return json.dumps(data, indent=2)
        elif format_type.lower() == 'csv':
            if not data:
                return ""
            import csv
            import io
            output = io.StringIO()
            writer = csv.DictWriter(output, fieldnames=data[0].keys())
            writer.writeheader()
            writer.writerows(data)
            return output.getvalue()
        
        return ""
    
    def close(self):
        """Close database connection"""
        if self.conn:
            self.conn.close()
            self.conn = None

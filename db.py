import sqlite3
from typing import List, Tuple


class DB:
    def __init__(self, path: str = "data.db"):
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self._init()

    def _init(self):
        cur = self.conn.cursor()
        cur.execute(
            """
        CREATE TABLE IF NOT EXISTS warnings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER,
            user_id INTEGER,
            reason TEXT,
            created_by TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
        )
        cur.execute(
            """
        CREATE TABLE IF NOT EXISTS settings (
            chat_id INTEGER PRIMARY KEY,
            welcome TEXT,
            linked_channel TEXT,
            anti_link INTEGER DEFAULT 1,
            warn_limit INTEGER DEFAULT 3,
            mute_duration INTEGER DEFAULT 30,
            anti_spam_threshold INTEGER DEFAULT 5,
            anti_spam_window INTEGER DEFAULT 10
        )
        """
        )
        # migrate: ensure columns exist (safe if table pre-exists)
        cur.execute("PRAGMA table_info(settings)")
        cols = [r[1] for r in cur.fetchall()]
        alters = []
        if 'anti_link' not in cols:
            alters.append("ALTER TABLE settings ADD COLUMN anti_link INTEGER DEFAULT 1")
        if 'warn_limit' not in cols:
            alters.append("ALTER TABLE settings ADD COLUMN warn_limit INTEGER DEFAULT 3")
        if 'mute_duration' not in cols:
            alters.append("ALTER TABLE settings ADD COLUMN mute_duration INTEGER DEFAULT 30")
        if 'anti_spam_threshold' not in cols:
            alters.append("ALTER TABLE settings ADD COLUMN anti_spam_threshold INTEGER DEFAULT 5")
        if 'anti_spam_window' not in cols:
            alters.append("ALTER TABLE settings ADD COLUMN anti_spam_window INTEGER DEFAULT 10")
        for s in alters:
            try:
                cur.execute(s)
            except Exception:
                pass
        self.conn.commit()

    def add_warning(self, chat_id: int, user_id: int, reason: str, created_by: str = "system"):
        cur = self.conn.cursor()
        cur.execute(
            "INSERT INTO warnings (chat_id, user_id, reason, created_by) VALUES (?,?,?,?)",
            (chat_id, user_id, reason, created_by),
        )
        self.conn.commit()

    def count_warnings(self, chat_id: int, user_id: int) -> int:
        cur = self.conn.cursor()
        cur.execute(
            "SELECT COUNT(*) FROM warnings WHERE chat_id=? AND user_id=?", (chat_id, user_id)
        )
        return cur.fetchone()[0]

    def get_warnings(self, chat_id: int, user_id: int) -> List[Tuple]:
        cur = self.conn.cursor()
        cur.execute(
            "SELECT * FROM warnings WHERE chat_id=? AND user_id=? ORDER BY created_at DESC",
            (chat_id, user_id),
        )
        return cur.fetchall()

    def set_welcome(self, chat_id: int, text: str):
        self.set_setting(chat_id, 'welcome', text)

    def set_setting(self, chat_id: int, key: str, value):
        cur = self.conn.cursor()
        # use SQL that updates single column using excluded alias
        sql = f"INSERT INTO settings (chat_id, {key}) VALUES (?,?) ON CONFLICT(chat_id) DO UPDATE SET {key}=excluded.{key}"
        cur.execute(sql, (chat_id, value))
        self.conn.commit()

    def get_settings(self, chat_id: int):
        cur = self.conn.cursor()
        cur.execute("SELECT chat_id, welcome, linked_channel, anti_link, warn_limit, mute_duration, anti_spam_threshold, anti_spam_window FROM settings WHERE chat_id=?", (chat_id,))
        r = cur.fetchone()
        defaults = {
            'chat_id': chat_id,
            'welcome': None,
            'linked_channel': None,
            'anti_link': 1,
            'warn_limit': 3,
            'mute_duration': 30,
            'anti_spam_threshold': 5,
            'anti_spam_window': 10,
        }
        if not r:
            return defaults
        return {
            'chat_id': r[0],
            'welcome': r[1],
            'linked_channel': r[2],
            'anti_link': int(r[3]) if r[3] is not None else defaults['anti_link'],
            'warn_limit': int(r[4]) if r[4] is not None else defaults['warn_limit'],
            'mute_duration': int(r[5]) if r[5] is not None else defaults['mute_duration'],
            'anti_spam_threshold': int(r[6]) if r[6] is not None else defaults['anti_spam_threshold'],
            'anti_spam_window': int(r[7]) if r[7] is not None else defaults['anti_spam_window'],
        }

    def get_welcome(self, chat_id: int):
        cur = self.conn.cursor()
        cur.execute("SELECT welcome FROM settings WHERE chat_id=?", (chat_id,))
        r = cur.fetchone()
        return r[0] if r else None

    def set_linked_channel(self, chat_id: int, channel: str):
        self.set_setting(chat_id, 'linked_channel', channel)

    def get_linked_channel(self, chat_id: int):
        return self.get_settings(chat_id).get('linked_channel')

    def get_groups_by_linked_channel(self, channel: str):
        cur = self.conn.cursor()
        cur.execute("SELECT chat_id FROM settings WHERE linked_channel=?", (channel,))
        return [r[0] for r in cur.fetchall()]

    def get_all_groups(self):
        cur = self.conn.cursor()
        cur.execute("SELECT chat_id FROM settings")
        return [r[0] for r in cur.fetchall()]

    # Roles and permissions
    def _ensure_roles_tables(self):
        cur = self.conn.cursor()
        cur.execute(
            """
        CREATE TABLE IF NOT EXISTS roles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER,
            role_name TEXT,
            permissions TEXT,
            UNIQUE(chat_id, role_name)
        )
        """
        )
        cur.execute(
            """
        CREATE TABLE IF NOT EXISTS user_roles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER,
            user_id INTEGER,
            role_name TEXT
        )
        """
        )
        self.conn.commit()

    def create_role(self, chat_id: int, role_name: str, permissions: str = ""):
        self._ensure_roles_tables()
        cur = self.conn.cursor()
        cur.execute("INSERT OR IGNORE INTO roles (chat_id, role_name, permissions) VALUES (?,?,?)", (chat_id, role_name, permissions))
        self.conn.commit()

    def set_user_role(self, chat_id: int, user_id: int, role_name: str):
        self._ensure_roles_tables()
        cur = self.conn.cursor()
        cur.execute("INSERT INTO user_roles (chat_id, user_id, role_name) VALUES (?,?,?)", (chat_id, user_id, role_name))
        self.conn.commit()

    def get_user_role(self, chat_id: int, user_id: int):
        self._ensure_roles_tables()
        cur = self.conn.cursor()
        cur.execute("SELECT role_name FROM user_roles WHERE chat_id=? AND user_id=? ORDER BY id DESC LIMIT 1", (chat_id, user_id))
        r = cur.fetchone()
        return r[0] if r else None

    def get_roles(self, chat_id: int):
        self._ensure_roles_tables()
        cur = self.conn.cursor()
        cur.execute("SELECT role_name, permissions FROM roles WHERE chat_id=?", (chat_id,))
        return cur.fetchall()

    def get_role_permissions(self, chat_id: int, role_name: str):
        self._ensure_roles_tables()
        cur = self.conn.cursor()
        cur.execute("SELECT permissions FROM roles WHERE chat_id=? AND role_name=?", (chat_id, role_name))
        r = cur.fetchone()
        return r[0] if r else ""

    def get_linked_channel(self, chat_id: int):
        cur = self.conn.cursor()
        cur.execute("SELECT linked_channel FROM settings WHERE chat_id=?", (chat_id,))
        r = cur.fetchone()
        return r[0] if r else None

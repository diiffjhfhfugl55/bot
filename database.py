import sqlite3
import threading

class Database:
    def __init__(self, db_name="bot.db"):
        self.conn = sqlite3.connect(db_name, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.cursor = self.conn.cursor()
        self.lock = threading.Lock()
        self.create_tables()

    def create_tables(self):
        """إنشاء الجداول إذا لم تكن موجودة"""
        with self.lock:
            # جدول القنوات الخاصة بالمستخدمين
            self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_channels (
                user_id INTEGER,
                channel_id TEXT,
                channel_title TEXT,
                channel_username TEXT,
                PRIMARY KEY (user_id, channel_id)
            )
            """)

            # جدول المسابقات النشطة
            self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS contests (
                contest_id TEXT PRIMARY KEY,
                creator_id INTEGER,
                main_channel_id TEXT,
                main_channel_username TEXT,
                main_channel_title TEXT,
                channel_message_id INTEGER,
                contest_text TEXT,
                end_type TEXT,
                duration_hours INTEGER,
                target_votes INTEGER,
                end_time TEXT,
                is_active INTEGER DEFAULT 1
            )
            """)

            # جدول المشاركين في المسابقات
            self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS contest_participants (
                contest_id TEXT,
                user_id INTEGER,
                display_name TEXT,
                joined_time TEXT,
                PRIMARY KEY (contest_id, user_id)
            )
            """)

            # جدول التصويتات (حفظ كل تصويت)
            self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS contest_votes (
                contest_id TEXT,
                voter_id INTEGER,
                participant_id INTEGER,
                vote_time TEXT,
                PRIMARY KEY (contest_id, voter_id)
            )
            """)

            # جدول المسابقات المنتهية
            self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS finished_contests (
                contest_id TEXT PRIMARY KEY,
                winner_id INTEGER,
                winner_display_name TEXT,
                total_votes INTEGER,
                finished_time TEXT
            )
            """)
            
            self.conn.commit()

    # =============== دوال القنوات ===============
    def add_channel(self, user_id, channel_id, title, username):
        with self.lock:
            self.cursor.execute("""
            INSERT OR REPLACE INTO user_channels (user_id, channel_id, channel_title, channel_username)
            VALUES (?, ?, ?, ?)
            """, (user_id, str(channel_id), title, username))
            self.conn.commit()

    def get_user_channels(self, user_id):
        with self.lock:
            self.cursor.execute("SELECT * FROM user_channels WHERE user_id = ?", (user_id,))
            rows = self.cursor.fetchall()
            channels = {}
            for row in rows:
                channels[int(row['channel_id'])] = {
                    'title': row['channel_title'],
                    'username': row['channel_username']
                }
            return channels

    def delete_channel(self, user_id, channel_id):
        with self.lock:
            self.cursor.execute("DELETE FROM user_channels WHERE user_id = ? AND channel_id = ?", (user_id, str(channel_id)))
            self.conn.commit()

    # =============== دوال المسابقات ===============
    def save_contest(self, contest_id, creator_id, main_channel_id, main_channel_username, main_channel_title, channel_message_id, contest_text, end_type, duration_hours, target_votes, end_time):
        with self.lock:
            self.cursor.execute("""
            INSERT OR REPLACE INTO contests 
            (contest_id, creator_id, main_channel_id, main_channel_username, main_channel_title, channel_message_id, contest_text, end_type, duration_hours, target_votes, end_time, is_active)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
            """, (contest_id, creator_id, str(main_channel_id), main_channel_username, main_channel_title, channel_message_id, contest_text, end_type, duration_hours, target_votes, end_time))
            self.conn.commit()

    def get_active_contest(self, contest_id):
        with self.lock:
            self.cursor.execute("SELECT * FROM contests WHERE contest_id = ? AND is_active = 1", (contest_id,))
            row = self.cursor.fetchone()
            if row:
                return dict(row)
            return None

    def get_active_contests(self):
        with self.lock:
            self.cursor.execute("SELECT * FROM contests WHERE is_active = 1")
            rows = self.cursor.fetchall()
            return [dict(row) for row in rows]

    def end_contest(self, contest_id):
        with self.lock:
            self.cursor.execute("UPDATE contests SET is_active = 0 WHERE contest_id = ?", (contest_id,))
            self.conn.commit()

    # =============== دوال المشاركين ===============
    def add_participant(self, contest_id, user_id, display_name):
        with self.lock:
            from datetime import datetime
            self.cursor.execute("""
            INSERT OR REPLACE INTO contest_participants (contest_id, user_id, display_name, joined_time)
            VALUES (?, ?, ?, ?)
            """, (contest_id, user_id, display_name, datetime.now().isoformat()))
            self.conn.commit()

    def get_participants(self, contest_id):
        with self.lock:
            self.cursor.execute("SELECT user_id, display_name FROM contest_participants WHERE contest_id = ?", (contest_id,))
            rows = self.cursor.fetchall()
            return {row['user_id']: row['display_name'] for row in rows}

    # =============== دوال التصويتات ===============
    def add_vote(self, contest_id, voter_id, participant_id):
        with self.lock:
            from datetime import datetime
            self.cursor.execute("""
            INSERT OR REPLACE INTO contest_votes (contest_id, voter_id, participant_id, vote_time)
            VALUES (?, ?, ?, ?)
            """, (contest_id, voter_id, participant_id, datetime.now().isoformat()))
            self.conn.commit()

    def get_votes(self, contest_id):
        with self.lock:
            self.cursor.execute("SELECT voter_id, participant_id FROM contest_votes WHERE contest_id = ?", (contest_id,))
            rows = self.cursor.fetchall()
            votes = {}
            for row in rows:
                participant_id = row['participant_id']
                if participant_id not in votes:
                    votes[participant_id] = set()
                votes[participant_id].add(row['voter_id'])
            return votes

    def get_voter_participant(self, contest_id, voter_id):
        with self.lock:
            self.cursor.execute("SELECT participant_id FROM contest_votes WHERE contest_id = ? AND voter_id = ?", (contest_id, voter_id))
            row = self.cursor.fetchone()
            return row['participant_id'] if row else None

    # =============== دوال المسابقات المنتهية ===============
    def add_finished_contest(self, contest_id, winner_id, winner_name, total_votes):
        with self.lock:
            from datetime import datetime
            self.cursor.execute("""
            INSERT OR REPLACE INTO finished_contests (contest_id, winner_id, winner_display_name, total_votes, finished_time)
            VALUES (?, ?, ?, ?, ?)
            """, (contest_id, winner_id, winner_name, total_votes, datetime.now().isoformat()))
            self.conn.commit()

    def close(self):
        self.conn.close()

# مثال للاختبار لو شغلت الملف لوحده
if __name__ == "__main__":
    db = Database()
    print("✅ تم إنشاء قاعدة البيانات وتجهيز الجداول بنجاح!")

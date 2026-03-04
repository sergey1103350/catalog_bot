import sqlite3
import json
from datetime import datetime

class Database:
    def __init__(self, db_name="channels.db"):
        self.db_name = db_name
        self.init_db()
    
    def init_db(self):
        """Создание таблицы при первом запуске"""
        with sqlite3.connect(self.db_name) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS channels (
                    id TEXT PRIMARY KEY,
                    link TEXT NOT NULL,
                    description TEXT NOT NULL,
                    keywords TEXT,
                    user_id INTEGER,
                    user_name TEXT,
                    date TEXT,
                    approved INTEGER DEFAULT 0
                )
            """)
            conn.commit()
    
    def add_channel(self, channel_data):
        """Добавление нового канала"""
        with sqlite3.connect(self.db_name) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO channels (id, link, description, keywords, user_id, user_name, date, approved)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                channel_data['id'],
                channel_data['link'],
                channel_data['description'],
                channel_data.get('keywords', channel_data['description'].lower()),
                channel_data['user_id'],
                channel_data['user_name'],
                channel_data['date'],
                0  # not approved by default
            ))
            conn.commit()
    
    def get_pending(self):
        """Получение каналов на модерации"""
        with sqlite3.connect(self.db_name) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM channels WHERE approved = 0 ORDER BY date DESC")
            return cursor.fetchall()
    
    def get_approved(self, page=1, per_page=5):
        """Получение одобренных каналов с пагинацией"""
        offset = (page - 1) * per_page
        with sqlite3.connect(self.db_name) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM channels 
                WHERE approved = 1 
                ORDER BY date DESC 
                LIMIT ? OFFSET ?
            """, (per_page, offset))
            items = cursor.fetchall()
            
            cursor.execute("SELECT COUNT(*) FROM channels WHERE approved = 1")
            total = cursor.fetchone()[0]
            
            return items, total
    
    def search_channels(self, query):
        """Поиск по описанию и ключевым словам"""
        with sqlite3.connect(self.db_name) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM channels 
                WHERE approved = 1 AND (
                    description LIKE ? OR 
                    keywords LIKE ?
                )
                ORDER BY date DESC
                LIMIT 10
            """, (f'%{query}%', f'%{query}%'))
            return cursor.fetchall()
    
    def approve_channel(self, channel_id):
        """Одобрение канала"""
        with sqlite3.connect(self.db_name) as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE channels SET approved = 1 WHERE id = ?", (channel_id,))
            conn.commit()
            return cursor.rowcount > 0
    
    def reject_channel(self, channel_id):
        """Отклонение канала"""
        with sqlite3.connect(self.db_name) as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM channels WHERE id = ?", (channel_id,))
            conn.commit()
            return cursor.rowcount > 0
    
    def get_channel_by_id(self, channel_id):
        """Получение канала по ID"""
        with sqlite3.connect(self.db_name) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM channels WHERE id = ?", (channel_id,))
            return cursor.fetchone()
    
    def init_sample_data(self):
        """Инициализация тестовыми данными"""
        sample_channels = [
            {
                'id': 'ch_sample1',
                'link': 'https://t.me/durov',
                'description': 'Дуров, новости Telegram и не только',
                'keywords': 'дуров telegram новости павел',
                'user_id': 0,
                'user_name': 'System',
                'date': datetime.now().isoformat(),
                'approved': 1
            },
            {
                'id': 'ch_sample2',
                'link': 'https://t.me/topfilms',
                'description': 'Лучшие фильмы, киноновинки, трейлеры',
                'keywords': 'фильмы кино киноновинки трейлеры',
                'user_id': 0,
                'user_name': 'System',
                'date': datetime.now().isoformat(),
                'approved': 1
            },
            {
                'id': 'ch_sample3',
                'link': 'https://t.me/it_news',
                'description': 'IT новости, технологии, программирование',
                'keywords': 'айти технологии новости программирование',
                'user_id': 0,
                'user_name': 'System',
                'date': datetime.now().isoformat(),
                'approved': 1
            }
        ]
        
        for channel in sample_channels:
            try:
                self.add_channel(channel)
            except:
                pass  # если уже есть
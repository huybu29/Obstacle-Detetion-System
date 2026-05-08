import sqlite3
import os
import time
from datetime import datetime
DB_PATH = "database/traffic.db"

def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
  
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS warnings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            obj_name TEXT,
            distance REAL,
            image_path TEXT,
            status TEXT DEFAULT 'PENDING'
        )
    ''')

   
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS traffic_stats (
            obj_name TEXT PRIMARY KEY,
            total_count INTEGER DEFAULT 0
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS vehicle_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            obj_name TEXT
        )
    ''')
    conn.commit()
    conn.close()

def log_vehicle_passage(obj_name):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute('INSERT INTO vehicle_logs (timestamp, obj_name) VALUES (?, ?)', 
                   (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), obj_name))
    conn.commit()
    conn.close()
def get_traffic_flow_stats(limit_minutes=10):
    """Đếm số lượng xe trong mỗi phút của 10 phút gần nhất"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
   
    query = '''
        SELECT strftime('%H:%M', timestamp) as time_slot, COUNT(*) as count
        FROM vehicle_logs
        WHERE timestamp >= datetime('now', '-10 minutes', 'localtime')
        GROUP BY time_slot
        ORDER BY time_slot ASC
    '''
    cursor.execute(query)
    rows = cursor.fetchall() 
    conn.close()
    return rows
def insert_warning(timestamp, obj_name, distance, image_path):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO warnings (timestamp, obj_name, distance, image_path)
        VALUES (?, ?, ?, ?)
    ''', (timestamp, obj_name, distance, image_path))
    conn.commit()
    conn.close()

def get_recent_warnings(limit=20):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row 
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM warnings ORDER BY id DESC LIMIT ?', (limit,))
    rows = cursor.fetchall()
    conn.close()
    return rows

def update_traffic_count(obj_name):
    """Tăng số lượng xe loại obj_name lên 1"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute('SELECT total_count FROM traffic_stats WHERE obj_name = ?', (obj_name,))
    row = cursor.fetchone()
    
    if row:
     
        cursor.execute('UPDATE traffic_stats SET total_count = total_count + 1 WHERE obj_name = ?', (obj_name,))
    else:
      
        cursor.execute('INSERT INTO traffic_stats (obj_name, total_count) VALUES (?, 1)', (obj_name,))
        
    conn.commit()
    conn.close()

def get_traffic_stats():
    """Lấy dữ liệu để vẽ biểu đồ tròn"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM traffic_stats')
    rows = cursor.fetchall()
    conn.close()
    return rows


def get_danger_stats():
    """Lấy thống kê toàn bộ lịch sử để vẽ biểu đồ cột"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    

    cursor.execute("SELECT COUNT(*) FROM warnings WHERE distance < 5.0")
    danger_count = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM warnings WHERE distance >= 5.0")
    warning_count = cursor.fetchone()[0]
    
  
    cursor.execute("SELECT SUM(total_count) FROM traffic_stats")
    result = cursor.fetchone()[0]
    total_vehicles = result if result else 0
    
  
    safe_count = max(0, total_vehicles * 2 - (danger_count + warning_count)) 
   

    conn.close()
    return {
        "danger": danger_count,
        "warning": warning_count,
        "safe": safe_count
    }

def reset_session_data():
    """Xóa sạch dữ liệu trong DB để bắt đầu phiên mới"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    

    cursor.execute("DELETE FROM warnings")
    cursor.execute("DELETE FROM traffic_stats")
    cursor.execute("DELETE FROM vehicle_logs")
  
    cursor.execute("DELETE FROM sqlite_sequence WHERE name='warnings'")
    
    conn.commit()
    conn.close()
    print("🧹 Đã dọn dẹp Database cho phiên làm việc mới!")
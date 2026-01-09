"""
Utility functions
"""
from datetime import datetime, date, timedelta
import sys
from pathlib import Path
project_root = Path(__file__).parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from backend.database import get_db_connection

def log_action(user_id: int, action: str, entity_type: str = None, entity_id: int = None, details: str = None):
    """Log user actions"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        INSERT INTO logs (user_id, action, entity_type, entity_id, details)
        VALUES (?, ?, ?, ?, ?)
    """, (user_id, action, entity_type, entity_id, details))
    
    conn.commit()
    conn.close()

def calculate_collection_dates(start_date: date, duration: int, collection_type: str) -> list[tuple[int, date]]:
    """Calculate collection dates based on type and duration"""
    dates = []
    current_date = start_date
    
    for day_num in range(1, duration + 1):
        dates.append((day_num, current_date))
        
        if collection_type == "daily":
            current_date += timedelta(days=1)
        elif collection_type == "weekly":
            current_date += timedelta(weeks=1)
        elif collection_type == "monthly":
            # Approximate monthly (30 days)
            current_date += timedelta(days=30)
    
    return dates

def initialize_collections_for_customer(cursor, customer_id: int, start_date: date, duration: int, collection_type: str):
    """Initialize collection rows for a new customer"""
    dates = calculate_collection_dates(start_date, duration, collection_type)
    
    for day_number, collection_date in dates:
        cursor.execute("""
            INSERT INTO collections (customer_id, day_number, collection_date, status)
            VALUES (?, ?, ?, 'pending')
        """, (customer_id, day_number, collection_date))

def get_current_day_number(customer_id: int, today: date = None) -> int:
    """Auto-detect current day number based on date"""
    if today is None:
        today = date.today()
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT day_number FROM collections
        WHERE customer_id = ? AND collection_date = ?
        ORDER BY day_number LIMIT 1
    """, (customer_id, today))
    
    result = cursor.fetchone()
    conn.close()
    
    if result:
        return result[0]
    
    # If no exact match, find closest past date
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT day_number FROM collections
        WHERE customer_id = ? AND collection_date <= ?
        ORDER BY collection_date DESC LIMIT 1
    """, (customer_id, today))
    
    result = cursor.fetchone()
    conn.close()
    
    return result[0] if result else 1

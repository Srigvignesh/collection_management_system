"""
Dashboard routes for Admin, Owner, and Employee
"""
from fastapi import APIRouter, HTTPException, Header
from typing import List, Optional
from datetime import datetime, date, timedelta
import sys
from pathlib import Path
project_root = Path(__file__).parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from backend.models import DashboardStats, EmployeeCollectionStats
from backend.auth import require_auth
from backend.database import get_db_connection

router = APIRouter()

@router.get("/admin", response_model=dict)
async def admin_dashboard(
    session_token: str = Header(..., alias="X-Session-Token")
):
    """Admin dashboard - View all owners and employees"""
    user_info = require_auth(session_token, required_role="admin")
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get all owners
    cursor.execute("""
        SELECT id, mobile_number, created_at, is_active
        FROM users WHERE role = 'owner'
        ORDER BY created_at DESC
    """)
    owners = cursor.fetchall()
    
    # Get all employees
    cursor.execute("""
        SELECT u.id, u.mobile_number, u.owner_id, u.created_at, u.is_active,
               o.mobile_number as owner_mobile
        FROM users u
        LEFT JOIN users o ON u.owner_id = o.id
        WHERE u.role = 'employee'
        ORDER BY u.created_at DESC
    """)
    employees = cursor.fetchall()
    
    # System stats
    cursor.execute("SELECT COUNT(*) FROM customers")
    total_customers = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM collections WHERE status = 'paid'")
    total_paid = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM collections WHERE status = 'pending'")
    total_pending = cursor.fetchone()[0]
    
    cursor.execute("SELECT SUM(amount) FROM collections WHERE status = 'paid'")
    total_amount = cursor.fetchone()[0] or 0
    
    # Subscription stats
    cursor.execute("""
        SELECT COUNT(*) FROM subscriptions
        WHERE trial_end_date >= ? OR subscription_end_date >= ?
    """, (date.today(), date.today()))
    active_subscriptions = cursor.fetchone()[0]
    
    conn.close()
    
    return {
        "owners": [
            {
                "id": row[0],
                "mobile_number": row[1],
                "created_at": row[2],
                "is_active": bool(row[3])
            }
            for row in owners
        ],
        "employees": [
            {
                "id": row[0],
                "mobile_number": row[1],
                "owner_id": row[2],
                "owner_mobile": row[5],
                "created_at": row[3],
                "is_active": bool(row[4])
            }
            for row in employees
        ],
        "stats": {
            "total_customers": total_customers,
            "total_paid_collections": total_paid,
            "total_pending_collections": total_pending,
            "total_amount_collected": total_amount,
            "active_subscriptions": active_subscriptions
        }
    }

@router.get("/owner", response_model=dict)
async def owner_dashboard(
    session_token: str = Header(..., alias="X-Session-Token")
):
    """Owner dashboard - View customers and employee-wise collections"""
    user_info = require_auth(session_token, required_role="owner")
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    owner_id = user_info["user_id"]
    
    # Get customers
    cursor.execute("""
        SELECT id, name, mobile_number, total_amount, collection_type, employee_id
        FROM customers
        WHERE owner_id = ?
        ORDER BY created_at DESC
    """, (owner_id,))
    customers = cursor.fetchall()
    
    # Get employees
    cursor.execute("""
        SELECT id, mobile_number FROM users
        WHERE owner_id = ? AND role = 'employee'
    """, (owner_id,))
    employees = cursor.fetchall()
    
    # Employee-wise stats
    employee_stats = []
    for emp in employees:
        emp_id = emp[0]
        cursor.execute("""
            SELECT COUNT(*) FROM customers WHERE employee_id = ?
        """, (emp_id,))
        total_customers = cursor.fetchone()[0]
        
        cursor.execute("""
            SELECT COUNT(*) FROM collections c
            JOIN customers cust ON c.customer_id = cust.id
            WHERE cust.employee_id = ? AND c.collection_date = ?
        """, (emp_id, date.today()))
        collections_today = cursor.fetchone()[0]
        
        cursor.execute("""
            SELECT COALESCE(SUM(c.amount), 0) FROM collections c
            JOIN customers cust ON c.customer_id = cust.id
            WHERE cust.employee_id = ? AND c.status = 'paid'
        """, (emp_id,))
        total_collected = cursor.fetchone()[0] or 0
        
        employee_stats.append({
            "employee_id": emp_id,
            "employee_mobile": emp[1],
            "total_customers": total_customers,
            "collections_today": collections_today,
            "total_collected": total_collected
        })
    
    # Overall stats
    cursor.execute("SELECT COUNT(*) FROM customers WHERE owner_id = ?", (owner_id,))
    total_customers = cursor.fetchone()[0]
    
    cursor.execute("""
        SELECT COUNT(*) FROM collections c
        JOIN customers cust ON c.customer_id = cust.id
        WHERE cust.owner_id = ?
    """, (owner_id,))
    total_collections = cursor.fetchone()[0]
    
    cursor.execute("""
        SELECT COUNT(*) FROM collections c
        JOIN customers cust ON c.customer_id = cust.id
        WHERE cust.owner_id = ? AND c.status = 'pending'
    """, (owner_id,))
    pending_collections = cursor.fetchone()[0]
    
    cursor.execute("""
        SELECT COUNT(*) FROM collections c
        JOIN customers cust ON c.customer_id = cust.id
        WHERE cust.owner_id = ? AND c.status = 'paid'
    """, (owner_id,))
    paid_collections = cursor.fetchone()[0]
    
    cursor.execute("""
        SELECT COALESCE(SUM(c.amount), 0) FROM collections c
        JOIN customers cust ON c.customer_id = cust.id
        WHERE cust.owner_id = ? AND c.status = 'paid'
    """, (owner_id,))
    total_amount_collected = cursor.fetchone()[0] or 0
    
    cursor.execute("""
        SELECT COALESCE(SUM(cust.total_amount - COALESCE(paid.amount_sum, 0)), 0)
        FROM customers cust
        LEFT JOIN (
            SELECT customer_id, SUM(amount) as amount_sum
            FROM collections WHERE status = 'paid'
            GROUP BY customer_id
        ) paid ON cust.id = paid.customer_id
        WHERE cust.owner_id = ?
    """, (owner_id,))
    total_amount_pending = cursor.fetchone()[0] or 0
    
    conn.close()
    
    return {
        "customers": [
            {
                "id": row[0],
                "name": row[1],
                "mobile_number": row[2],
                "total_amount": row[3],
                "collection_type": row[4],
                "employee_id": row[5]
            }
            for row in customers
        ],
        "employee_stats": employee_stats,
        "stats": {
            "total_customers": total_customers,
            "total_collections": total_collections,
            "pending_collections": pending_collections,
            "paid_collections": paid_collections,
            "total_amount_collected": total_amount_collected,
            "total_amount_pending": total_amount_pending
        }
    }

@router.get("/employee", response_model=dict)
async def employee_dashboard(
    session_token: str = Header(..., alias="X-Session-Token")
):
    """Employee dashboard - View assigned customers and collections"""
    user_info = require_auth(session_token, required_role="employee")
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    employee_id = user_info["user_id"]
    
    # Get assigned customers
    cursor.execute("""
        SELECT id, name, mobile_number, total_amount, collection_type, start_date, duration
        FROM customers
        WHERE employee_id = ?
        ORDER BY created_at DESC
    """, (employee_id,))
    customers = cursor.fetchall()
    
    # Today's collections
    cursor.execute("""
        SELECT c.id, c.customer_id, c.day_number, c.collection_date, c.amount, c.status,
               c.remarks, cust.name as customer_name
        FROM collections c
        JOIN customers cust ON c.customer_id = cust.id
        WHERE cust.employee_id = ? AND c.collection_date = ?
        ORDER BY c.day_number
    """, (employee_id, date.today()))
    today_collections = cursor.fetchall()
    
    # Stats
    cursor.execute("SELECT COUNT(*) FROM customers WHERE employee_id = ?", (employee_id,))
    total_customers = cursor.fetchone()[0]
    
    cursor.execute("""
        SELECT COUNT(*) FROM collections c
        JOIN customers cust ON c.customer_id = cust.id
        WHERE cust.employee_id = ? AND c.collection_date = ?
    """, (employee_id, date.today()))
    collections_today = cursor.fetchone()[0]
    
    cursor.execute("""
        SELECT COUNT(*) FROM collections c
        JOIN customers cust ON c.customer_id = cust.id
        WHERE cust.employee_id = ? AND c.status = 'pending'
    """, (employee_id,))
    pending_collections = cursor.fetchone()[0]
    
    cursor.execute("""
        SELECT COUNT(*) FROM collections c
        JOIN customers cust ON c.customer_id = cust.id
        WHERE cust.employee_id = ? AND c.status = 'paid'
    """, (employee_id,))
    paid_collections = cursor.fetchone()[0]
    
    cursor.execute("""
        SELECT COALESCE(SUM(c.amount), 0) FROM collections c
        JOIN customers cust ON c.customer_id = cust.id
        WHERE cust.employee_id = ? AND c.status = 'paid'
    """, (employee_id,))
    total_collected = cursor.fetchone()[0] or 0
    
    conn.close()
    
    return {
        "customers": [
            {
                "id": row[0],
                "name": row[1],
                "mobile_number": row[2],
                "total_amount": row[3],
                "collection_type": row[4],
                "start_date": str(row[5]),
                "duration": row[6]
            }
            for row in customers
        ],
        "today_collections": [
            {
                "id": row[0],
                "customer_id": row[1],
                "customer_name": row[7],
                "day_number": row[2],
                "collection_date": str(row[3]),
                "amount": row[4],
                "status": row[5],
                "remarks": row[6]
            }
            for row in today_collections
        ],
        "stats": {
            "total_customers": total_customers,
            "collections_today": collections_today,
            "pending_collections": pending_collections,
            "paid_collections": paid_collections,
            "total_collected": total_collected
        }
    }

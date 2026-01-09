"""
Reports and export routes
"""
import sys
from pathlib import Path
project_root = Path(__file__).parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from fastapi import APIRouter, HTTPException, Header, Response
from typing import Optional, List
from datetime import datetime, date, timedelta
from backend.models import ReportRequest
from backend.auth import require_auth
from backend.database import get_db_connection
import json
import csv
import io

router = APIRouter()

@router.get("/export")
async def export_data(
    format: str = "json",
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    customer_id: Optional[int] = None,
    employee_id: Optional[int] = None,
    session_token: str = Header(..., alias="X-Session-Token")
):
    """Export collections data as CSV or JSON"""
    user_info = require_auth(session_token)
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Build query based on role and filters
    query = """
        SELECT c.id, c.customer_id, c.day_number, c.collection_date, c.amount,
               c.status, c.remarks, c.collected_by, c.collected_at,
               cust.name as customer_name, cust.mobile_number as customer_mobile,
               u.mobile_number as collector_mobile
        FROM collections c
        JOIN customers cust ON c.customer_id = cust.id
        LEFT JOIN users u ON c.collected_by = u.id
        WHERE 1=1
    """
    params = []
    
    # Apply role-based filtering
    if user_info["role"] == "owner":
        query += " AND cust.owner_id = ?"
        params.append(user_info["user_id"])
    elif user_info["role"] == "employee":
        query += " AND cust.employee_id = ?"
        params.append(user_info["user_id"])
    
    # Apply filters
    if customer_id:
        query += " AND c.customer_id = ?"
        params.append(customer_id)
    
    if employee_id:
        query += " AND cust.employee_id = ?"
        params.append(employee_id)
    
    if start_date:
        query += " AND c.collection_date >= ?"
        params.append(start_date)
    
    if end_date:
        query += " AND c.collection_date <= ?"
        params.append(end_date)
    
    query += " ORDER BY c.collection_date, c.day_number"
    
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    
    # Convert to list of dicts
    data = [
        {
            "id": row[0],
            "customer_id": row[1],
            "customer_name": row[9],
            "customer_mobile": row[10],
            "day_number": row[2],
            "collection_date": str(row[3]),
            "amount": row[4],
            "status": row[5],
            "remarks": row[6],
            "collected_by": row[7],
            "collector_mobile": row[11],
            "collected_at": str(row[8]) if row[8] else None
        }
        for row in rows
    ]
    
    if format.lower() == "csv":
        # Generate CSV
        output = io.StringIO()
        if data:
            writer = csv.DictWriter(output, fieldnames=data[0].keys())
            writer.writeheader()
            writer.writerows(data)
        
        return Response(
            content=output.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename=collections_{date.today()}.csv"}
        )
    else:
        # Return JSON
        return {
            "export_date": str(date.today()),
            "total_records": len(data),
            "data": data
        }

@router.get("/summary")
async def get_summary_report(
    period: str = "daily",  # daily, weekly, monthly
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    session_token: str = Header(..., alias="X-Session-Token")
):
    """Get summary report for a period"""
    user_info = require_auth(session_token)
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Determine date range
    if not start_date or not end_date:
        today = date.today()
        if period == "daily":
            start_date = today
            end_date = today
        elif period == "weekly":
            start_date = today - timedelta(days=today.weekday())
            end_date = start_date + timedelta(days=6)
        elif period == "monthly":
            start_date = date(today.year, today.month, 1)
            if today.month == 12:
                end_date = date(today.year + 1, 1, 1) - timedelta(days=1)
            else:
                end_date = date(today.year, today.month + 1, 1) - timedelta(days=1)
    
    # Build query
    query = """
        SELECT 
            c.collection_date,
            COUNT(*) as total_collections,
            SUM(CASE WHEN c.status = 'paid' THEN 1 ELSE 0 END) as paid_count,
            SUM(CASE WHEN c.status = 'pending' THEN 1 ELSE 0 END) as pending_count,
            SUM(CASE WHEN c.status = 'skipped' THEN 1 ELSE 0 END) as skipped_count,
            COALESCE(SUM(CASE WHEN c.status = 'paid' THEN c.amount ELSE 0 END), 0) as total_amount
        FROM collections c
        JOIN customers cust ON c.customer_id = cust.id
        WHERE c.collection_date >= ? AND c.collection_date <= ?
    """
    params = [start_date, end_date]
    
    # Apply role-based filtering
    if user_info["role"] == "owner":
        query += " AND cust.owner_id = ?"
        params.append(user_info["user_id"])
    elif user_info["role"] == "employee":
        query += " AND cust.employee_id = ?"
        params.append(user_info["user_id"])
    
    query += " GROUP BY c.collection_date ORDER BY c.collection_date"
    
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    
    return {
        "period": period,
        "start_date": str(start_date),
        "end_date": str(end_date),
        "summary": [
            {
                "date": str(row[0]),
                "total_collections": row[1],
                "paid_count": row[2],
                "pending_count": row[3],
                "skipped_count": row[4],
                "total_amount": row[5]
            }
            for row in rows
        ]
    }

@router.get("/customer/{customer_id}")
async def customer_report(
    customer_id: int,
    session_token: str = Header(..., alias="X-Session-Token")
):
    """Get customer-wise report"""
    user_info = require_auth(session_token)
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Verify access
    cursor.execute("SELECT owner_id, employee_id FROM customers WHERE id = ?", (customer_id,))
    customer = cursor.fetchone()
    
    if not customer:
        conn.close()
        raise HTTPException(status_code=404, detail="Customer not found")
    
    if user_info["role"] == "employee" and customer[1] != user_info["user_id"]:
        conn.close()
        raise HTTPException(status_code=403, detail="Access denied")
    if user_info["role"] == "owner" and customer[0] != user_info["user_id"]:
        conn.close()
        raise HTTPException(status_code=403, detail="Access denied")
    
    # Get customer info
    cursor.execute("""
        SELECT id, name, mobile_number, total_amount, collection_type, start_date, duration
        FROM customers WHERE id = ?
    """, (customer_id,))
    cust_info = cursor.fetchone()
    
    # Get collections
    cursor.execute("""
        SELECT day_number, collection_date, amount, status, remarks, collected_at
        FROM collections
        WHERE customer_id = ?
        ORDER BY day_number
    """, (customer_id,))
    collections = cursor.fetchall()
    
    # Calculate stats
    total_paid = sum(1 for c in collections if c[3] == "paid")
    total_pending = sum(1 for c in collections if c[3] == "pending")
    total_skipped = sum(1 for c in collections if c[3] == "skipped")
    amount_collected = sum(c[2] or 0 for c in collections if c[3] == "paid")
    
    conn.close()
    
    return {
        "customer": {
            "id": cust_info[0],
            "name": cust_info[1],
            "mobile_number": cust_info[2],
            "total_amount": cust_info[3],
            "collection_type": cust_info[4],
            "start_date": str(cust_info[5]),
            "duration": cust_info[6]
        },
        "collections": [
            {
                "day_number": c[0],
                "collection_date": str(c[1]),
                "amount": c[2],
                "status": c[3],
                "remarks": c[4],
                "collected_at": str(c[5]) if c[5] else None
            }
            for c in collections
        ],
        "stats": {
            "total_paid": total_paid,
            "total_pending": total_pending,
            "total_skipped": total_skipped,
            "amount_collected": amount_collected,
            "amount_pending": cust_info[3] - amount_collected
        }
    }

@router.get("/employee/{employee_id}")
async def employee_report(
    employee_id: int,
    session_token: str = Header(..., alias="X-Session-Token")
):
    """Get employee-wise report"""
    user_info = require_auth(session_token)
    
    # Only admin and owner can view employee reports
    if user_info["role"] == "employee":
        raise HTTPException(status_code=403, detail="Access denied")
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Verify employee belongs to owner (if owner)
    if user_info["role"] == "owner":
        cursor.execute("SELECT owner_id FROM users WHERE id = ?", (employee_id,))
        emp = cursor.fetchone()
        if not emp or emp[0] != user_info["user_id"]:
            conn.close()
            raise HTTPException(status_code=403, detail="Access denied")
    
    # Get employee info
    cursor.execute("SELECT id, mobile_number FROM users WHERE id = ?", (employee_id,))
    emp_info = cursor.fetchone()
    
    if not emp_info:
        conn.close()
        raise HTTPException(status_code=404, detail="Employee not found")
    
    # Get customers assigned to employee
    cursor.execute("""
        SELECT id, name, mobile_number, total_amount, collection_type
        FROM customers WHERE employee_id = ?
    """, (employee_id,))
    customers = cursor.fetchall()
    
    # Get collections
    cursor.execute("""
        SELECT c.customer_id, cust.name, COUNT(*) as total_collections,
               SUM(CASE WHEN c.status = 'paid' THEN 1 ELSE 0 END) as paid_count,
               COALESCE(SUM(CASE WHEN c.status = 'paid' THEN c.amount ELSE 0 END), 0) as total_amount
        FROM collections c
        JOIN customers cust ON c.customer_id = cust.id
        WHERE cust.employee_id = ?
        GROUP BY c.customer_id, cust.name
    """, (employee_id,))
    collection_stats = cursor.fetchall()
    
    conn.close()
    
    return {
        "employee": {
            "id": emp_info[0],
            "mobile_number": emp_info[1]
        },
        "customers": [
            {
                "id": c[0],
                "name": c[1],
                "mobile_number": c[2],
                "total_amount": c[3],
                "collection_type": c[4]
            }
            for c in customers
        ],
        "collection_stats": [
            {
                "customer_id": s[0],
                "customer_name": s[1],
                "total_collections": s[2],
                "paid_count": s[3],
                "total_amount": s[4]
            }
            for s in collection_stats
        ]
    }

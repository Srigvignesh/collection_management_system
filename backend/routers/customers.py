"""
Customer management routes
"""
from fastapi import APIRouter, HTTPException, Header
from typing import List, Optional
from datetime import datetime, date
import sys
from pathlib import Path
project_root = Path(__file__).parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from backend.models import CustomerCreate, CustomerUpdate, CustomerResponse
from backend.auth import require_auth
from backend.database import get_db_connection
from backend.utils import log_action, initialize_collections_for_customer

router = APIRouter()

@router.post("", response_model=CustomerResponse)
async def create_customer(
    customer: CustomerCreate,
    session_token: str = Header(..., alias="X-Session-Token")
):
    """Create a new customer"""
    user_info = require_auth(session_token)
    
    # Only owners and admins can create customers
    if user_info["role"] not in ["admin", "owner"]:
        raise HTTPException(status_code=403, detail="Access denied")
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Determine owner_id
    owner_id = user_info["user_id"] if user_info["role"] == "owner" else user_info.get("owner_id")
    if user_info["role"] == "admin":
        # Admin can specify owner_id via employee_id field, or use their own
        owner_id = customer.employee_id if customer.employee_id else user_info["user_id"]
    
    # Validate employee_id if provided
    if customer.employee_id:
        cursor.execute("SELECT role, owner_id FROM users WHERE id = ?", (customer.employee_id,))
        emp = cursor.fetchone()
        if not emp or emp[0] != "employee":
            conn.close()
            raise HTTPException(status_code=400, detail="Invalid employee_id")
        if emp[1] != owner_id:
            conn.close()
            raise HTTPException(status_code=400, detail="Employee does not belong to this owner")
    
    # Create customer
    cursor.execute("""
        INSERT INTO customers (owner_id, employee_id, name, mobile_number, total_amount, 
                              collection_type, start_date, duration)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        owner_id,
        customer.employee_id,
        customer.name,
        customer.mobile_number,
        customer.total_amount,
        customer.collection_type.value,
        customer.start_date,
        customer.duration
    ))
    
    customer_id = cursor.lastrowid
    
    # Initialize collection rows
    initialize_collections_for_customer(cursor, customer_id, customer.start_date, customer.duration, customer.collection_type.value)
    
    conn.commit()
    conn.close()
    
    log_action(user_info["user_id"], "create_customer", "customer", customer_id)
    
    # Return created customer
    return await get_customer(customer_id, session_token)

@router.get("", response_model=List[CustomerResponse])
async def list_customers(
    session_token: str = Header(..., alias="X-Session-Token"),
    employee_id: Optional[int] = None
):
    """List customers based on user role"""
    user_info = require_auth(session_token)
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    if user_info["role"] == "admin":
        # Admin sees all customers
        if employee_id:
            cursor.execute("""
                SELECT id, owner_id, employee_id, name, mobile_number, total_amount,
                       collection_type, start_date, duration, created_at
                FROM customers
                WHERE employee_id = ?
                ORDER BY created_at DESC
            """, (employee_id,))
        else:
            cursor.execute("""
                SELECT id, owner_id, employee_id, name, mobile_number, total_amount,
                       collection_type, start_date, duration, created_at
                FROM customers
                ORDER BY created_at DESC
            """)
    elif user_info["role"] == "owner":
        # Owner sees their customers
        if employee_id:
            cursor.execute("""
                SELECT id, owner_id, employee_id, name, mobile_number, total_amount,
                       collection_type, start_date, duration, created_at
                FROM customers
                WHERE owner_id = ? AND employee_id = ?
                ORDER BY created_at DESC
            """, (user_info["user_id"], employee_id))
        else:
            cursor.execute("""
                SELECT id, owner_id, employee_id, name, mobile_number, total_amount,
                       collection_type, start_date, duration, created_at
                FROM customers
                WHERE owner_id = ?
                ORDER BY created_at DESC
            """, (user_info["user_id"],))
    else:  # employee
        # Employee sees assigned customers
        cursor.execute("""
            SELECT id, owner_id, employee_id, name, mobile_number, total_amount,
                   collection_type, start_date, duration, created_at
            FROM customers
            WHERE employee_id = ?
            ORDER BY created_at DESC
        """, (user_info["user_id"],))
    
    customers = cursor.fetchall()
    conn.close()
    
    return [
        CustomerResponse(
            id=row[0],
            owner_id=row[1],
            employee_id=row[2],
            name=row[3],
            mobile_number=row[4],
            total_amount=row[5],
            collection_type=row[6],
            start_date=row[7],
            duration=row[8],
            created_at=row[9]
        )
        for row in customers
    ]

@router.get("/{customer_id}", response_model=CustomerResponse)
async def get_customer(
    customer_id: int,
    session_token: str = Header(..., alias="X-Session-Token")
):
    """Get customer by ID"""
    user_info = require_auth(session_token)
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT id, owner_id, employee_id, name, mobile_number, total_amount,
               collection_type, start_date, duration, created_at
        FROM customers WHERE id = ?
    """, (customer_id,))
    
    customer = cursor.fetchone()
    conn.close()
    
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    
    # Check access permissions
    if user_info["role"] == "employee" and customer[2] != user_info["user_id"]:
        raise HTTPException(status_code=403, detail="Access denied")
    if user_info["role"] == "owner" and customer[1] != user_info["user_id"]:
        raise HTTPException(status_code=403, detail="Access denied")
    
    return CustomerResponse(
        id=customer[0],
        owner_id=customer[1],
        employee_id=customer[2],
        name=customer[3],
        mobile_number=customer[4],
        total_amount=customer[5],
        collection_type=customer[6],
        start_date=customer[7],
        duration=customer[8],
        created_at=customer[9]
    )

@router.put("/{customer_id}", response_model=CustomerResponse)
async def update_customer(
    customer_id: int,
    customer_update: CustomerUpdate,
    session_token: str = Header(..., alias="X-Session-Token")
):
    """Update customer"""
    user_info = require_auth(session_token)
    
    # Check access
    customer = await get_customer(customer_id, session_token)
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Build update query
    updates = []
    values = []
    
    if customer_update.name is not None:
        updates.append("name = ?")
        values.append(customer_update.name)
    if customer_update.mobile_number is not None:
        updates.append("mobile_number = ?")
        values.append(customer_update.mobile_number)
    if customer_update.total_amount is not None:
        updates.append("total_amount = ?")
        values.append(customer_update.total_amount)
    if customer_update.collection_type is not None:
        updates.append("collection_type = ?")
        values.append(customer_update.collection_type.value)
    if customer_update.start_date is not None:
        updates.append("start_date = ?")
        values.append(customer_update.start_date)
    if customer_update.duration is not None:
        updates.append("duration = ?")
        values.append(customer_update.duration)
    if customer_update.employee_id is not None:
        # Validate employee
        if user_info["role"] == "owner":
            cursor.execute("SELECT owner_id FROM users WHERE id = ?", (customer_update.employee_id,))
            emp = cursor.fetchone()
            if not emp or emp[0] != user_info["user_id"]:
                conn.close()
                raise HTTPException(status_code=400, detail="Invalid employee_id")
        updates.append("employee_id = ?")
        values.append(customer_update.employee_id)
    
    if not updates:
        conn.close()
        return await get_customer(customer_id, session_token)
    
    values.append(customer_id)
    cursor.execute(f"""
        UPDATE customers SET {', '.join(updates)}, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
    """, values)
    
    conn.commit()
    conn.close()
    
    log_action(user_info["user_id"], "update_customer", "customer", customer_id)
    
    return await get_customer(customer_id, session_token)

@router.delete("/{customer_id}")
async def delete_customer(
    customer_id: int,
    session_token: str = Header(..., alias="X-Session-Token")
):
    """Delete customer"""
    user_info = require_auth(session_token)
    
    # Check access
    await get_customer(customer_id, session_token)
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Delete collections first
    cursor.execute("DELETE FROM collections WHERE customer_id = ?", (customer_id,))
    
    # Delete customer
    cursor.execute("DELETE FROM customers WHERE id = ?", (customer_id,))
    
    conn.commit()
    conn.close()
    
    log_action(user_info["user_id"], "delete_customer", "customer", customer_id)
    
    return {"message": "Customer deleted successfully"}

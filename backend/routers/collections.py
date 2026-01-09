"""
Collection tracking routes - Rotatable rows system
"""
from fastapi import APIRouter, HTTPException, Header
from typing import List, Optional
from datetime import datetime, date
import sys
from pathlib import Path
project_root = Path(__file__).parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from backend.models import CollectionCreate, CollectionUpdate, CollectionResponse, CollectionStatus
from backend.auth import require_auth
from backend.database import get_db_connection
from backend.utils import log_action, get_current_day_number

router = APIRouter()

@router.get("/customer/{customer_id}", response_model=List[CollectionResponse])
async def get_customer_collections(
    customer_id: int,
    session_token: str = Header(..., alias="X-Session-Token"),
    day_number: Optional[int] = None
):
    """Get collections for a customer (rotatable rows)"""
    user_info = require_auth(session_token)
    
    # Verify customer access
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT owner_id, employee_id FROM customers WHERE id = ?", (customer_id,))
    customer = cursor.fetchone()
    
    if not customer:
        conn.close()
        raise HTTPException(status_code=404, detail="Customer not found")
    
    # Check access permissions
    if user_info["role"] == "employee" and customer[1] != user_info["user_id"]:
        conn.close()
        raise HTTPException(status_code=403, detail="Access denied")
    if user_info["role"] == "owner" and customer[0] != user_info["user_id"]:
        conn.close()
        raise HTTPException(status_code=403, detail="Access denied")
    
    # Get collections
    if day_number:
        cursor.execute("""
            SELECT id, customer_id, day_number, collection_date, amount, status,
                   remarks, collected_by, collected_at, created_at, updated_at
            FROM collections
            WHERE customer_id = ? AND day_number = ?
            ORDER BY day_number
        """, (customer_id, day_number))
    else:
        cursor.execute("""
            SELECT id, customer_id, day_number, collection_date, amount, status,
                   remarks, collected_by, collected_at, created_at, updated_at
            FROM collections
            WHERE customer_id = ?
            ORDER BY day_number
        """, (customer_id,))
    
    collections = cursor.fetchall()
    conn.close()
    
    return [
        CollectionResponse(
            id=row[0],
            customer_id=row[1],
            day_number=row[2],
            collection_date=str(row[3]),
            amount=row[4],
            status=row[5],
            remarks=row[6],
            collected_by=row[7],
            collected_at=str(row[8]) if row[8] else None,
            created_at=str(row[9]),
            updated_at=str(row[10])
        )
        for row in collections
    ]

@router.get("/customer/{customer_id}/current-day")
async def get_current_collection_day(
    customer_id: int,
    session_token: str = Header(..., alias="X-Session-Token")
):
    """Auto-detect current day number for customer"""
    user_info = require_auth(session_token)
    
    # Verify customer access
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT owner_id, employee_id FROM customers WHERE id = ?", (customer_id,))
    customer = cursor.fetchone()
    
    if not customer:
        conn.close()
        raise HTTPException(status_code=404, detail="Customer not found")
    
    # Check access permissions
    if user_info["role"] == "employee" and customer[1] != user_info["user_id"]:
        conn.close()
        raise HTTPException(status_code=403, detail="Access denied")
    if user_info["role"] == "owner" and customer[0] != user_info["user_id"]:
        conn.close()
        raise HTTPException(status_code=403, detail="Access denied")
    
    current_day = get_current_day_number(customer_id)
    
    # Get collection for current day
    cursor.execute("""
        SELECT id, day_number, collection_date, amount, status, remarks
        FROM collections
        WHERE customer_id = ? AND day_number = ?
    """, (customer_id, current_day))
    
    collection = cursor.fetchone()
    conn.close()
    
    if collection:
        return {
            "current_day": current_day,
            "collection": {
                "id": collection[0],
                "day_number": collection[1],
                "collection_date": str(collection[2]),
                "amount": collection[3],
                "status": collection[4],
                "remarks": collection[5]
            }
        }
    
    return {"current_day": current_day, "collection": None}

@router.put("/{collection_id}", response_model=CollectionResponse)
async def update_collection(
    collection_id: int,
    collection_update: CollectionUpdate,
    session_token: str = Header(..., alias="X-Session-Token")
):
    """Update collection (mark paid/skipped, add amount, remarks)"""
    user_info = require_auth(session_token)
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get collection and verify access
    cursor.execute("""
        SELECT c.customer_id, c.day_number, cust.owner_id, cust.employee_id
        FROM collections c
        JOIN customers cust ON c.customer_id = cust.id
        WHERE c.id = ?
    """, (collection_id,))
    
    collection_info = cursor.fetchone()
    if not collection_info:
        conn.close()
        raise HTTPException(status_code=404, detail="Collection not found")
    
    customer_id, day_number, owner_id, employee_id = collection_info
    
    # Check access permissions
    if user_info["role"] == "employee" and employee_id != user_info["user_id"]:
        conn.close()
        raise HTTPException(status_code=403, detail="Access denied")
    if user_info["role"] == "owner" and owner_id != user_info["user_id"]:
        conn.close()
        raise HTTPException(status_code=403, detail="Access denied")
    
    # Build update query
    updates = []
    values = []
    
    if collection_update.amount is not None:
        updates.append("amount = ?")
        values.append(collection_update.amount)
    
    if collection_update.status is not None:
        updates.append("status = ?")
        values.append(collection_update.status.value)
        
        # If marking as paid, set collected_by and collected_at
        if collection_update.status == CollectionStatus.PAID:
            updates.append("collected_by = ?")
            updates.append("collected_at = ?")
            values.append(user_info["user_id"])
            values.append(datetime.now())
    
    if collection_update.remarks is not None:
        updates.append("remarks = ?")
        values.append(collection_update.remarks)
    
    if collection_update.collection_date is not None:
        updates.append("collection_date = ?")
        values.append(collection_update.collection_date)
    
    if not updates:
        conn.close()
        return await get_collection(collection_id, session_token)
    
    updates.append("updated_at = CURRENT_TIMESTAMP")
    values.append(collection_id)
    
    cursor.execute(f"""
        UPDATE collections SET {', '.join(updates)}
        WHERE id = ?
    """, values)
    
    conn.commit()
    conn.close()
    
    log_action(user_info["user_id"], "update_collection", "collection", collection_id)
    
    return await get_collection(collection_id, session_token)

@router.get("/{collection_id}", response_model=CollectionResponse)
async def get_collection(
    collection_id: int,
    session_token: str = Header(..., alias="X-Session-Token")
):
    """Get collection by ID"""
    user_info = require_auth(session_token)
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT c.id, c.customer_id, c.day_number, c.collection_date, c.amount, c.status,
               c.remarks, c.collected_by, c.collected_at, c.created_at, c.updated_at,
               cust.owner_id, cust.employee_id
        FROM collections c
        JOIN customers cust ON c.customer_id = cust.id
        WHERE c.id = ?
    """, (collection_id,))
    
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        raise HTTPException(status_code=404, detail="Collection not found")
    
    # Check access permissions
    if user_info["role"] == "employee" and row[12] != user_info["user_id"]:
        raise HTTPException(status_code=403, detail="Access denied")
    if user_info["role"] == "owner" and row[11] != user_info["user_id"]:
        raise HTTPException(status_code=403, detail="Access denied")
    
    return CollectionResponse(
        id=row[0],
        customer_id=row[1],
        day_number=row[2],
        collection_date=str(row[3]),
        amount=row[4],
        status=row[5],
        remarks=row[6],
        collected_by=row[7],
        collected_at=str(row[8]) if row[8] else None,
        created_at=str(row[9]),
        updated_at=str(row[10])
    )

@router.post("/batch-update")
async def batch_update_collections(
    updates: List[dict],
    session_token: str = Header(..., alias="X-Session-Token")
):
    """Batch update collections (for offline sync)"""
    user_info = require_auth(session_token)
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    updated_ids = []
    errors = []
    
    for update_data in updates:
        collection_id = update_data.get("collection_id")
        if not collection_id:
            errors.append({"error": "Missing collection_id", "data": update_data})
            continue
        
        try:
            # Verify access
            cursor.execute("""
                SELECT c.customer_id, cust.owner_id, cust.employee_id
                FROM collections c
                JOIN customers cust ON c.customer_id = cust.id
                WHERE c.id = ?
            """, (collection_id,))
            
            collection_info = cursor.fetchone()
            if not collection_info:
                errors.append({"error": "Collection not found", "collection_id": collection_id})
                continue
            
            customer_id, owner_id, employee_id = collection_info
            
            # Check access
            if user_info["role"] == "employee" and employee_id != user_info["user_id"]:
                errors.append({"error": "Access denied", "collection_id": collection_id})
                continue
            if user_info["role"] == "owner" and owner_id != user_info["user_id"]:
                errors.append({"error": "Access denied", "collection_id": collection_id})
                continue
            
            # Build update
            update_fields = []
            values = []
            
            if "amount" in update_data:
                update_fields.append("amount = ?")
                values.append(update_data["amount"])
            
            if "status" in update_data:
                update_fields.append("status = ?")
                values.append(update_data["status"])
                if update_data["status"] == "paid":
                    update_fields.append("collected_by = ?")
                    update_fields.append("collected_at = ?")
                    values.append(user_info["user_id"])
                    values.append(datetime.now())
            
            if "remarks" in update_data:
                update_fields.append("remarks = ?")
                values.append(update_data["remarks"])
            
            if update_fields:
                update_fields.append("updated_at = CURRENT_TIMESTAMP")
                values.append(collection_id)
                cursor.execute(f"""
                    UPDATE collections SET {', '.join(update_fields)}
                    WHERE id = ?
                """, values)
                updated_ids.append(collection_id)
        
        except Exception as e:
            errors.append({"error": str(e), "collection_id": collection_id})
    
    conn.commit()
    conn.close()
    
    log_action(user_info["user_id"], "batch_update_collections", "collection", None, f"Updated {len(updated_ids)} collections")
    
    return {
        "updated": len(updated_ids),
        "updated_ids": updated_ids,
        "errors": errors
    }

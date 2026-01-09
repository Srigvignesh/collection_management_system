"""
User management routes (Admin only)
"""
from fastapi import APIRouter, HTTPException, Header
from typing import List
import sys
from pathlib import Path
project_root = Path(__file__).parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from backend.models import UserCreate, UserResponse
from backend.auth import require_auth
from backend.database import get_db_connection
from backend.utils import log_action

router = APIRouter()

@router.post("", response_model=UserResponse)
async def create_user(
    user: UserCreate,
    session_token: str = Header(..., alias="X-Session-Token")
):
    """Create a new user (Admin only)"""
    user_info = require_auth(session_token, required_role="admin")
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check if mobile number already exists
    cursor.execute("SELECT id FROM users WHERE mobile_number = ?", (user.mobile_number,))
    if cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=400, detail="Mobile number already exists")
    
    # Validate owner_id if employee
    if user.role.value == "employee" and user.owner_id:
        cursor.execute("SELECT role FROM users WHERE id = ?", (user.owner_id,))
        owner = cursor.fetchone()
        if not owner or owner[0] != "owner":
            conn.close()
            raise HTTPException(status_code=400, detail="Invalid owner_id")
    
    # Create user
    cursor.execute("""
        INSERT INTO users (mobile_number, role, owner_id)
        VALUES (?, ?, ?)
    """, (user.mobile_number, user.role.value, user.owner_id))
    
    user_id = cursor.lastrowid
    conn.commit()
    conn.close()
    
    log_action(user_info["user_id"], "create_user", "user", user_id)
    
    # Return created user
    return await get_user(user_id, session_token)

@router.get("", response_model=List[UserResponse])
async def list_users(
    session_token: str = Header(..., alias="X-Session-Token"),
    role: str = None
):
    """List users (Admin only)"""
    user_info = require_auth(session_token, required_role="admin")
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    if role:
        cursor.execute("""
            SELECT id, mobile_number, role, owner_id, is_active, created_at
            FROM users WHERE role = ?
            ORDER BY created_at DESC
        """, (role,))
    else:
        cursor.execute("""
            SELECT id, mobile_number, role, owner_id, is_active, created_at
            FROM users
            ORDER BY created_at DESC
        """)
    
    users = cursor.fetchall()
    conn.close()
    
    return [
        UserResponse(
            id=row[0],
            mobile_number=row[1],
            role=row[2],
            owner_id=row[3],
            is_active=bool(row[4]),
            created_at=row[5]
        )
        for row in users
    ]

@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: int,
    session_token: str = Header(..., alias="X-Session-Token")
):
    """Get user by ID (Admin only)"""
    user_info = require_auth(session_token, required_role="admin")
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT id, mobile_number, role, owner_id, is_active, created_at
        FROM users WHERE id = ?
    """, (user_id,))
    
    user = cursor.fetchone()
    conn.close()
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    return UserResponse(
        id=user[0],
        mobile_number=user[1],
        role=user[2],
        owner_id=user[3],
        is_active=bool(user[4]),
        created_at=user[5]
    )

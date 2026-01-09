"""
Subscription management routes
"""
from fastapi import APIRouter, HTTPException, Header
from typing import Optional
from datetime import datetime, timedelta, date
import sys
from pathlib import Path
project_root = Path(__file__).parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from backend.models import SubscriptionResponse
from backend.auth import require_auth, check_subscription_access
from backend.database import get_db_connection
from backend.utils import log_action

router = APIRouter()

@router.get("/me", response_model=SubscriptionResponse)
async def get_my_subscription(
    session_token: str = Header(..., alias="X-Session-Token")
):
    """Get current user's subscription status"""
    user_info = require_auth(session_token)
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT id, user_id, trial_start_date, trial_end_date,
               subscription_start_date, subscription_end_date, is_active
        FROM subscriptions
        WHERE user_id = ? AND is_active = 1
        ORDER BY id DESC
        LIMIT 1
    """, (user_info["user_id"],))
    
    subscription = cursor.fetchone()
    conn.close()
    
    if not subscription:
        raise HTTPException(status_code=404, detail="Subscription not found")
    
    has_access, trial_days = check_subscription_access(user_info["user_id"])
    
    return SubscriptionResponse(
        id=subscription[0],
        user_id=subscription[1],
        trial_start_date=subscription[2],
        trial_end_date=subscription[3],
        subscription_start_date=subscription[4],
        subscription_end_date=subscription[5],
        is_active=bool(subscription[6]),
        trial_days_remaining=trial_days
    )

@router.post("/create-trial")
async def create_trial(
    user_id: int,
    session_token: str = Header(..., alias="X-Session-Token")
):
    """Create 14-day trial for a user (Admin only)"""
    user_info = require_auth(session_token, required_role="admin")
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check if user exists
    cursor.execute("SELECT id FROM users WHERE id = ?", (user_id,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail="User not found")
    
    # Deactivate existing subscriptions
    cursor.execute("""
        UPDATE subscriptions SET is_active = 0 WHERE user_id = ?
    """, (user_id,))
    
    # Create new trial
    trial_start = datetime.now()
    trial_end = trial_start + timedelta(days=14)
    
    cursor.execute("""
        INSERT INTO subscriptions (user_id, trial_start_date, trial_end_date, is_active)
        VALUES (?, ?, ?, 1)
    """, (user_id, trial_start, trial_end))
    
    conn.commit()
    conn.close()
    
    log_action(user_info["user_id"], "create_trial", "subscription", user_id)
    
    return {"message": "Trial created successfully", "trial_end_date": str(trial_end)}

@router.post("/create-subscription")
async def create_subscription(
    user_id: int,
    months: int = 1,
    session_token: str = Header(..., alias="X-Session-Token")
):
    """Create monthly subscription for a user (Admin only)"""
    user_info = require_auth(session_token, required_role="admin")
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check if user exists
    cursor.execute("SELECT id FROM users WHERE id = ?", (user_id,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail="User not found")
    
    # Deactivate existing subscriptions
    cursor.execute("""
        UPDATE subscriptions SET is_active = 0 WHERE user_id = ?
    """, (user_id,))
    
    # Create new subscription
    sub_start = datetime.now()
    sub_end = sub_start + timedelta(days=30 * months)
    
    cursor.execute("""
        INSERT INTO subscriptions (user_id, subscription_start_date, subscription_end_date, is_active)
        VALUES (?, ?, ?, 1)
    """, (user_id, sub_start, sub_end))
    
    conn.commit()
    conn.close()
    
    log_action(user_info["user_id"], "create_subscription", "subscription", user_id)
    
    return {
        "message": "Subscription created successfully",
        "subscription_end_date": str(sub_end),
        "months": months
    }

@router.get("/all")
async def get_all_subscriptions(
    session_token: str = Header(..., alias="X-Session-Token")
):
    """Get all subscriptions (Admin only)"""
    user_info = require_auth(session_token, required_role="admin")
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT s.id, s.user_id, u.mobile_number, u.role,
               s.trial_start_date, s.trial_end_date,
               s.subscription_start_date, s.subscription_end_date, s.is_active
        FROM subscriptions s
        JOIN users u ON s.user_id = u.id
        ORDER BY s.created_at DESC
    """)
    
    subscriptions = cursor.fetchall()
    conn.close()
    
    return [
        {
            "id": row[0],
            "user_id": row[1],
            "user_mobile": row[2],
            "user_role": row[3],
            "trial_start_date": row[4],
            "trial_end_date": row[5],
            "subscription_start_date": row[6],
            "subscription_end_date": row[7],
            "is_active": bool(row[8])
        }
        for row in subscriptions
    ]

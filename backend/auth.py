"""
Authentication utilities
"""
import secrets
import hashlib
from datetime import datetime, timedelta
from typing import Optional
import sys
from pathlib import Path
project_root = Path(__file__).parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from backend.database import get_db_connection

def generate_otp() -> str:
    """Generate a 6-digit OTP"""
    return str(secrets.randbelow(900000) + 100000)

def generate_session_token() -> str:
    """Generate a secure session token"""
    return secrets.token_urlsafe(32)

def hash_token(token: str) -> str:
    """Hash a token for storage"""
    return hashlib.sha256(token.encode()).hexdigest()

def verify_user_session(session_token: str) -> Optional[dict]:
    """Verify session token and return user info"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # In production, hash the token before comparing
    cursor.execute("""
        SELECT s.user_id, s.expires_at, u.role, u.owner_id, u.is_active
        FROM sessions s
        JOIN users u ON s.user_id = u.id
        WHERE s.session_token = ? AND s.expires_at > ? AND u.is_active = 1
    """, (session_token, datetime.now()))
    
    result = cursor.fetchone()
    conn.close()
    
    if result:
        return {
            "user_id": result[0],
            "role": result[2],
            "owner_id": result[3],
            "expires_at": result[1]
        }
    return None

def check_subscription_access(user_id: int) -> tuple[bool, Optional[int]]:
    """Check if user has active subscription/trial. Returns (has_access, days_remaining)"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT trial_start_date, trial_end_date, subscription_start_date, subscription_end_date, is_active
        FROM subscriptions
        WHERE user_id = ? AND is_active = 1
        ORDER BY id DESC
        LIMIT 1
    """, (user_id,))
    
    result = cursor.fetchone()
    conn.close()
    
    if not result:
        return (False, None)
    
    now = datetime.now().date()
    trial_start = datetime.fromisoformat(result[0]).date() if result[0] else None
    trial_end = datetime.fromisoformat(result[1]).date() if result[1] else None
    sub_start = datetime.fromisoformat(result[2]).date() if result[2] else None
    sub_end = datetime.fromisoformat(result[3]).date() if result[3] else None
    
    # Check active subscription first
    if sub_start and sub_end:
        if sub_start <= now <= sub_end:
            return (True, None)
    
    # Check trial period
    if trial_start and trial_end:
        if trial_start <= now <= trial_end:
            days_remaining = (trial_end - now).days
            return (True, days_remaining)
        elif now > trial_end:
            return (False, 0)
    
    # If no trial or subscription set, grant access (for admin or initial setup)
    return (True, None)

def require_auth(session_token: Optional[str], required_role: Optional[str] = None) -> dict:
    """Require authentication and optionally specific role"""
    if not session_token:
        raise ValueError("Authentication required")
    
    user_info = verify_user_session(session_token)
    if not user_info:
        raise ValueError("Invalid or expired session")
    
    if required_role and user_info["role"] != required_role:
        raise ValueError(f"Access denied. Required role: {required_role}")
    
    # Check subscription access (except for admin)
    if user_info["role"] != "admin":
        has_access, days_remaining = check_subscription_access(user_info["user_id"])
        if not has_access:
            raise ValueError("Subscription expired. Please renew your subscription.")
    
    return user_info

"""
Authentication routes
"""
from fastapi import APIRouter, HTTPException, Header
from typing import Optional
from datetime import datetime, timedelta
import sys

from pathlib import Path
project_root = Path(__file__).parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from backend.models import OTPRequest, OTPVerify, LoginResponse
from backend.auth import generate_otp, generate_session_token, verify_user_session, check_subscription_access
from backend.database import get_db_connection
from backend.utils import log_action

router = APIRouter()

# In-memory OTP storage (in production, use Redis or database)
otp_storage = {}

@router.post("/request-otp")
async def request_otp(request: OTPRequest):
    """Request OTP for login"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check if user exists
    cursor.execute("SELECT id FROM users WHERE mobile_number = ?", (request.mobile_number,))
    user = cursor.fetchone()
    
    if not user:
        conn.close()
        raise HTTPException(status_code=404, detail="User not found. Please contact admin.")
    
    # Generate OTP
    otp_code = generate_otp()
    expires_at = datetime.now() + timedelta(minutes=10)
    
    # Store OTP in database
    cursor.execute("""
        INSERT INTO otps (mobile_number, otp_code, expires_at)
        VALUES (?, ?, ?)
    """, (request.mobile_number, otp_code, expires_at))
    
    # Also store in memory for quick access
    otp_storage[request.mobile_number] = {
        "otp": otp_code,
        "expires_at": expires_at
    }
    
    conn.commit()
    conn.close()
    
    # In production, send OTP via SMS service
    print(f"OTP for {request.mobile_number}: {otp_code}")  # Remove in production
    
    return {"message": "OTP sent successfully", "otp": otp_code}  # Remove otp in production

@router.post("/verify-otp", response_model=LoginResponse)
async def verify_otp(request: OTPVerify):
    """Verify OTP and create session"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check OTP from memory or database
    stored_otp = otp_storage.get(request.mobile_number)
    if not stored_otp or stored_otp["expires_at"] < datetime.now():
        # Check database
        cursor.execute("""
            SELECT otp_code, expires_at FROM otps
            WHERE mobile_number = ? AND verified = 0 AND expires_at > ?
            ORDER BY created_at DESC LIMIT 1
        """, (request.mobile_number, datetime.now()))
        
        db_otp = cursor.fetchone()
        if not db_otp or db_otp[0] != request.otp_code:
            conn.close()
            raise HTTPException(status_code=400, detail="Invalid or expired OTP")
        
        # Mark as verified
        cursor.execute("""
            UPDATE otps SET verified = 1 WHERE mobile_number = ? AND otp_code = ?
        """, (request.mobile_number, request.otp_code))
    else:
        if stored_otp["otp"] != request.otp_code:
            conn.close()
            raise HTTPException(status_code=400, detail="Invalid OTP")
    
    # Get user info
    cursor.execute("""
        SELECT id, role, owner_id FROM users WHERE mobile_number = ? AND is_active = 1
    """, (request.mobile_number,))
    user = cursor.fetchone()
    
    if not user:
        conn.close()
        raise HTTPException(status_code=404, detail="User not found")
    
    user_id, role, owner_id = user
    
    # Check/create subscription
    cursor.execute("""
        SELECT id FROM subscriptions WHERE user_id = ? AND is_active = 1
    """, (user_id,))
    subscription = cursor.fetchone()
    
    if not subscription and role != "admin":
        # Create 14-day trial
        trial_start = datetime.now()
        trial_end = trial_start + timedelta(days=14)
        cursor.execute("""
            INSERT INTO subscriptions (user_id, trial_start_date, trial_end_date)
            VALUES (?, ?, ?)
        """, (user_id, trial_start, trial_end))
    
    # Create session
    session_token = generate_session_token()
    expires_at = datetime.now() + timedelta(days=30)
    
    cursor.execute("""
        INSERT INTO sessions (user_id, session_token, expires_at)
        VALUES (?, ?, ?)
    """, (user_id, session_token, expires_at))
    
    # Get trial days remaining
    has_access, trial_days = check_subscription_access(user_id)
    
    conn.commit()
    conn.close()
    
    # Clean up OTP from memory
    otp_storage.pop(request.mobile_number, None)
    
    log_action(user_id, "login", "user", user_id)
    
    return LoginResponse(
        session_token=session_token,
        user_id=user_id,
        role=role,
        owner_id=owner_id,
        trial_days_remaining=trial_days
    )

@router.post("/logout")
async def logout(session_token: str = Header(..., alias="X-Session-Token")):
    """Logout and invalidate session"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("DELETE FROM sessions WHERE session_token = ?", (session_token,))
    
    conn.commit()
    conn.close()
    
    return {"message": "Logged out successfully"}

@router.post("/logout-all")
async def logout_all_devices(session_token: str = Header(..., alias="X-Session-Token")):
    """Logout from all devices (Admin only)"""
    user_info = verify_user_session(session_token)
    if not user_info or user_info["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get user_id from session
    cursor.execute("SELECT user_id FROM sessions WHERE session_token = ?", (session_token,))
    session = cursor.fetchone()
    
    if session:
        cursor.execute("DELETE FROM sessions WHERE user_id = ?", (session[0],))
        conn.commit()
    
    conn.close()
    
    return {"message": "Logged out from all devices"}

@router.get("/me")
async def get_current_user(session_token: str = Header(..., alias="X-Session-Token")):
    """Get current user info"""
    user_info = verify_user_session(session_token)
    if not user_info:
        raise HTTPException(status_code=401, detail="Invalid session")
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT id, mobile_number, role, owner_id, is_active, created_at
        FROM users WHERE id = ?
    """, (user_info["user_id"],))
    
    user = cursor.fetchone()
    conn.close()
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    has_access, trial_days = check_subscription_access(user_info["user_id"])
    
    return {
        "id": user[0],
        "mobile_number": user[1],
        "role": user[2],
        "owner_id": user[3],
        "is_active": bool(user[4]),
        "created_at": user[5],
        "trial_days_remaining": trial_days
    }

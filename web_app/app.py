"""
Streamlit Web Application - Collection Management System
"""
import streamlit as st
import requests
from datetime import date, datetime
import pandas as pd

# Configuration
API_BASE_URL = "http://localhost:8000/api"

# Initialize session state
if "session_token" not in st.session_state:
    st.session_state.session_token = None
if "user_info" not in st.session_state:
    st.session_state.user_info = None
if "role" not in st.session_state:
    st.session_state.role = None

def make_request(method, endpoint, data=None, headers=None):
    """Make API request"""
    url = f"{API_BASE_URL}{endpoint}"
    request_headers = {"Content-Type": "application/json"}
    if st.session_state.session_token:
        request_headers["X-Session-Token"] = st.session_state.session_token
    if headers:
        request_headers.update(headers)
    
    try:
        if method == "GET":
            response = requests.get(url, headers=request_headers, params=data, timeout=10)
        elif method == "POST":
            response = requests.post(url, headers=request_headers, json=data, timeout=10)
        elif method == "PUT":
            response = requests.put(url, headers=request_headers, json=data, timeout=10)
        elif method == "DELETE":
            response = requests.delete(url, headers=request_headers, timeout=10)
        
        if response.status_code == 401:
            st.session_state.session_token = None
            st.session_state.user_info = None
            st.session_state.role = None
            st.rerun()
        
        return response
    except requests.exceptions.ConnectionError:
        st.error("❌ Cannot connect to backend server. Make sure the backend is running on http://localhost:8000")
        return None
    except requests.exceptions.Timeout:
        st.error("⏱️ Request timed out. Please try again.")
        return None
    except Exception as e:
        st.error(f"❌ API Error: {str(e)}")
        return None

def login_page():
    """Login page"""
    st.title("🔐 Collection Management System")
    st.subheader("Login")
    
    mobile_number = st.text_input("Mobile Number", max_chars=10)
    
    col1, col2 = st.columns(2)
    
    with col1:
        if st.button("Request OTP"):
            if len(mobile_number) == 10:
                response = make_request("POST", "/auth/request-otp", {"mobile_number": mobile_number})
                if response:
                    if response.status_code == 200:
                        data = response.json()
                        st.success("✅ OTP sent successfully!")
                        if "otp" in data:  # Development only
                            st.info(f"🔑 OTP: {data['otp']}")
                    else:
                        try:
                            error_data = response.json()
                            error_msg = error_data.get("detail", "Failed to send OTP")
                            st.error(f"❌ {error_msg}")
                        except:
                            st.error(f"❌ Failed to send OTP (Status: {response.status_code})")
                else:
                    st.error("❌ Failed to connect to server. Please check if backend is running.")
            else:
                st.error("Please enter a valid 10-digit mobile number")
    
    otp_code = st.text_input("Enter OTP", max_chars=6)
    
    if st.button("Login"):
        if mobile_number and otp_code:
            response = make_request("POST", "/auth/verify-otp", {
                "mobile_number": mobile_number,
                "otp_code": otp_code
            })
            if response and response.status_code == 200:
                data = response.json()
                st.session_state.session_token = data["session_token"]
                st.session_state.user_info = data
                st.session_state.role = data["role"]
                st.success("Login successful!")
                st.rerun()
            else:
                st.error("Invalid OTP or login failed")

def admin_dashboard():
    """Admin dashboard"""
    st.title("👑 Admin Dashboard")
    
    # Get dashboard data
    response = make_request("GET", "/dashboards/admin")
    if response and response.status_code == 200:
        data = response.json()
        
        # Stats
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Total Customers", data["stats"]["total_customers"])
        with col2:
            st.metric("Paid Collections", data["stats"]["total_paid_collections"])
        with col3:
            st.metric("Pending Collections", data["stats"]["total_pending_collections"])
        with col4:
            st.metric("Total Amount", f"₹{data['stats']['total_amount_collected']:.2f}")
        
        # Tabs
        tab1, tab2, tab3, tab4 = st.tabs(["Owners", "Employees", "Users", "Subscriptions"])
        
        with tab1:
            st.subheader("Owners")
            if data["owners"]:
                df = pd.DataFrame(data["owners"])
                st.dataframe(df, use_container_width=True)
            else:
                st.info("No owners found")
        
        with tab2:
            st.subheader("Employees")
            if data["employees"]:
                df = pd.DataFrame(data["employees"])
                st.dataframe(df, use_container_width=True)
            else:
                st.info("No employees found")
        
        with tab3:
            st.subheader("User Management")
            if st.button("Create New User"):
                st.session_state.show_create_user = True
            
            if st.session_state.get("show_create_user", False):
                with st.form("create_user_form"):
                    mobile = st.text_input("Mobile Number", max_chars=10)
                    role = st.selectbox("Role", ["admin", "owner", "employee"])
                    owner_id = st.number_input("Owner ID (for employees)", min_value=1, value=None)
                    
                    if st.form_submit_button("Create"):
                        user_data = {"mobile_number": mobile, "role": role}
                        if owner_id:
                            user_data["owner_id"] = int(owner_id)
                        
                        response = make_request("POST", "/users", user_data)
                        if response and response.status_code == 200:
                            st.success("User created successfully!")
                            st.session_state.show_create_user = False
                            st.rerun()
                        else:
                            st.error("Failed to create user")
        
        with tab4:
            st.subheader("Subscriptions")
            response = make_request("GET", "/subscriptions/all")
            if response and response.status_code == 200:
                subs = response.json()
                if subs:
                    df = pd.DataFrame(subs)
                    st.dataframe(df, use_container_width=True)
                else:
                    st.info("No subscriptions found")

def owner_dashboard():
    """Owner dashboard"""
    st.title("🏢 Owner Dashboard")
    
    # Get dashboard data
    response = make_request("GET", "/dashboards/owner")
    if response and response.status_code == 200:
        data = response.json()
        
        # Stats
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Total Customers", data["stats"]["total_customers"])
        with col2:
            st.metric("Pending Collections", data["stats"]["pending_collections"])
        with col3:
            st.metric("Paid Collections", data["stats"]["paid_collections"])
        with col4:
            st.metric("Total Collected", f"₹{data['stats']['total_amount_collected']:.2f}")
        
        # Tabs
        tab1, tab2, tab3 = st.tabs(["Customers", "Employee Stats", "Reports"])
        
        with tab1:
            st.subheader("My Customers")
            if st.button("Add New Customer"):
                st.session_state.show_create_customer = True
            
            if st.session_state.get("show_create_customer", False):
                with st.form("create_customer_form"):
                    name = st.text_input("Name")
                    mobile = st.text_input("Mobile Number", max_chars=10)
                    total_amount = st.number_input("Total Amount", min_value=0.0, step=0.01)
                    collection_type = st.selectbox("Collection Type", ["daily", "weekly", "monthly"])
                    start_date = st.date_input("Start Date", value=date.today())
                    duration = st.number_input("Duration (days)", min_value=1, value=70)
                    employee_id = st.number_input("Employee ID (optional)", min_value=1, value=None)
                    
                    if st.form_submit_button("Create"):
                        customer_data = {
                            "name": name,
                            "mobile_number": mobile,
                            "total_amount": float(total_amount),
                            "collection_type": collection_type,
                            "start_date": str(start_date),
                            "duration": int(duration)
                        }
                        if employee_id:
                            customer_data["employee_id"] = int(employee_id)
                        
                        response = make_request("POST", "/customers", customer_data)
                        if response and response.status_code == 200:
                            st.success("Customer created successfully!")
                            st.session_state.show_create_customer = False
                            st.rerun()
                        else:
                            st.error("Failed to create customer")
            
            if data["customers"]:
                df = pd.DataFrame(data["customers"])
                st.dataframe(df, use_container_width=True)
            else:
                st.info("No customers found")
        
        with tab2:
            st.subheader("Employee Collection Stats")
            if data["employee_stats"]:
                df = pd.DataFrame(data["employee_stats"])
                st.dataframe(df, use_container_width=True)
            else:
                st.info("No employee stats available")
        
        with tab3:
            st.subheader("Reports")
            report_type = st.selectbox("Report Type", ["Daily", "Weekly", "Monthly"])
            if st.button("Generate Report"):
                period = report_type.lower()
                response = make_request("GET", f"/reports/summary?period={period}")
                if response and response.status_code == 200:
                    report_data = response.json()
                    st.json(report_data)

def employee_dashboard():
    """Employee dashboard"""
    st.title("👤 Employee Dashboard")
    
    # Get dashboard data
    response = make_request("GET", "/dashboards/employee")
    if response and response.status_code == 200:
        data = response.json()
        
        # Stats
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Total Customers", data["stats"]["total_customers"])
        with col2:
            st.metric("Collections Today", data["stats"]["collections_today"])
        with col3:
            st.metric("Total Collected", f"₹{data['stats']['total_collected']:.2f}")
        
        # Tabs
        tab1, tab2 = st.tabs(["My Customers", "Today's Collections"])
        
        with tab1:
            st.subheader("Assigned Customers")
            if data["customers"]:
                df = pd.DataFrame(data["customers"])
                st.dataframe(df, use_container_width=True)
            else:
                st.info("No customers assigned")
        
        with tab2:
            st.subheader("Today's Collections")
            if data["today_collections"]:
                for collection in data["today_collections"]:
                    with st.expander(f"{collection['customer_name']} - Day {collection['day_number']}"):
                        st.write(f"**Date:** {collection['collection_date']}")
                        st.write(f"**Status:** {collection['status']}")
                        st.write(f"**Amount:** ₹{collection['amount'] or 0:.2f}")
                        st.write(f"**Remarks:** {collection['remarks'] or 'None'}")
                        
                        if collection['status'] == 'pending':
                            col1, col2 = st.columns(2)
                            with col1:
                                if st.button(f"Mark Paid", key=f"paid_{collection['id']}"):
                                    update_response = make_request("PUT", f"/collections/{collection['id']}", {
                                        "status": "paid",
                                        "amount": collection.get('amount', 0)
                                    })
                                    if update_response and update_response.status_code == 200:
                                        st.success("Marked as paid!")
                                        st.rerun()
                            with col2:
                                if st.button(f"Mark Skipped", key=f"skipped_{collection['id']}"):
                                    update_response = make_request("PUT", f"/collections/{collection['id']}", {
                                        "status": "skipped"
                                    })
                                    if update_response and update_response.status_code == 200:
                                        st.success("Marked as skipped!")
                                        st.rerun()
            else:
                st.info("No collections for today")

def main():
    """Main application"""
    # Sidebar
    with st.sidebar:
        if st.session_state.session_token:
            st.write(f"**Role:** {st.session_state.role.title()}")
            if st.session_state.user_info and st.session_state.user_info.get("trial_days_remaining"):
                st.info(f"Trial Days Remaining: {st.session_state.user_info['trial_days_remaining']}")
            
            if st.button("Logout"):
                make_request("POST", "/auth/logout")
                st.session_state.session_token = None
                st.session_state.user_info = None
                st.session_state.role = None
                st.rerun()
    
    # Main content
    if not st.session_state.session_token:
        login_page()
    else:
        role = st.session_state.role
        if role == "admin":
            admin_dashboard()
        elif role == "owner":
            owner_dashboard()
        elif role == "employee":
            employee_dashboard()
        else:
            st.error("Unknown role")

if __name__ == "__main__":
    main()

# Collection Management System

A comprehensive collection management system with role-based access control, trial/subscription management, and rotatable collection tracking.

## Features

### User Roles
- **Admin**: System-level access, user management, subscription management
- **Owner**: Customer management, employee oversight, reports
- **Employee**: Customer collection tracking, payment marking

### Authentication & Security
- Mobile number + OTP login
- Secure session management
- Role-based access control
- Logout from all devices (Admin)

### Trial & Subscription
- 14-day free trial for new users
- Monthly subscription after trial
- Access restriction when expired
- Trial days display in dashboard

### Customer & Collection Management
- Add, edit, delete customers
- Customer fields: S.NO, Name, Mobile Number, Total Amount, Collection Type (Daily/Weekly/Monthly), Start Date, Duration (default: 70 days)
- Rotatable collection tracking (rows-based, not columns)
- 70-day collection cycle support
- Track: Day number, Date, Amount collected, Status (Paid/Skipped/Pending), Remarks
- Auto-detect current day based on date

### Dashboards
- **Admin**: View all owners/employees, system reports, subscription management
- **Owner**: View customers, employee-wise collections, daily/weekly/monthly reports
- **Employee**: View assigned customers, collect payment, mark paid/skipped, offline entry support

### Reports & Export
- Export as CSV or JSON
- Daily/Weekly/Monthly summary
- Customer-wise and employee-wise reports

### Offline & Sync
- Mobile app supports offline data entry
- Auto-sync when internet available
- Conflict resolution handled by backend

## Project Structure

```
collection_management_system/
├── backend/
│   ├── routers/
│   │   ├── __init__.py
│   │   ├── auth.py          # Authentication routes
│   │   ├── customers.py     # Customer management
│   │   ├── collections.py   # Collection tracking
│   │   ├── dashboards.py    # Dashboard APIs
│   │   ├── reports.py        # Reports & exports
│   │   ├── subscriptions.py # Subscription management
│   │   └── users.py         # User management
│   ├── main.py              # FastAPI app entry point
│   ├── database.py          # Database setup
│   ├── models.py            # Pydantic models
│   ├── auth.py              # Auth utilities
│   └── utils.py             # Helper functions
├── web_app/
│   └── app.py               # Streamlit web application
├── requirements.txt
└── README.md
```

## Installation

### Option 1: Using Setup Script (Recommended)

1. **Navigate to project directory**:
```bash
cd /Users/srivignesh/collection_management_system
```

2. **Run the setup script**:
```bash
./setup.sh
```

3. **Activate virtual environment** (if not already activated):
```bash
source venv/bin/activate
```

### Option 2: Manual Installation

1. **Create virtual environment**:
```bash
python3 -m venv venv
source venv/bin/activate
```

2. **Install dependencies**:
```bash
pip install -r requirements.txt
```

**Note**: If you encounter "command not found: pip", use:
- `pip3` instead of `pip`
- Or `python3 -m pip install -r requirements.txt`

**Note**: If you get "externally-managed-environment" error, use the virtual environment method above.

### Running the Application

1. **Activate virtual environment** (if not already active):
```bash
source venv/bin/activate
```

2. **Start the backend server**:
```bash
cd backend
python main.py
```
Or using uvicorn:
```bash
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

3. **Run the Streamlit web app** (in a new terminal):
```bash
cd web_app
source ../venv/bin/activate  # Activate venv in new terminal
streamlit run app.py
```

## API Endpoints

### Authentication
- `POST /api/auth/request-otp` - Request OTP
- `POST /api/auth/verify-otp` - Verify OTP and login
- `POST /api/auth/logout` - Logout
- `POST /api/auth/logout-all` - Logout from all devices (Admin)
- `GET /api/auth/me` - Get current user info

### Customers
- `GET /api/customers` - List customers
- `POST /api/customers` - Create customer
- `GET /api/customers/{id}` - Get customer
- `PUT /api/customers/{id}` - Update customer
- `DELETE /api/customers/{id}` - Delete customer

### Collections
- `GET /api/collections/customer/{customer_id}` - Get customer collections
- `GET /api/collections/customer/{customer_id}/current-day` - Get current day
- `PUT /api/collections/{id}` - Update collection
- `POST /api/collections/batch-update` - Batch update (for offline sync)

### Dashboards
- `GET /api/dashboards/admin` - Admin dashboard
- `GET /api/dashboards/owner` - Owner dashboard
- `GET /api/dashboards/employee` - Employee dashboard

### Reports
- `GET /api/reports/export` - Export data (CSV/JSON)
- `GET /api/reports/summary` - Summary report
- `GET /api/reports/customer/{id}` - Customer report
- `GET /api/reports/employee/{id}` - Employee report

### Subscriptions
- `GET /api/subscriptions/me` - Get my subscription
- `POST /api/subscriptions/create-trial` - Create trial (Admin)
- `POST /api/subscriptions/create-subscription` - Create subscription (Admin)
- `GET /api/subscriptions/all` - Get all subscriptions (Admin)

### Users
- `GET /api/users` - List users (Admin)
- `POST /api/users` - Create user (Admin)
- `GET /api/users/{id}` - Get user (Admin)

## Database

The system uses SQLite by default (`collection_management.db`). The database is automatically initialized on first run.

### Tables
- `users` - User accounts
- `sessions` - Active sessions
- `otps` - OTP codes
- `subscriptions` - Trial and subscription data
- `customers` - Customer information
- `collections` - Collection tracking (rotatable rows)
- `logs` - Activity logs

## Default Admin User

Default admin user:
- Mobile: `9999999999`
- Role: `admin`

**Note**: In production, change the default admin credentials and implement proper OTP delivery via SMS service.

## Development Notes

- OTP is currently printed to console (for development)
- CORS is set to allow all origins (restrict in production)
- Session tokens are stored in plain text (hash in production)
- Database path is relative to backend directory

## Mobile App

The mobile app (Flutter/React Native) should use the same backend APIs. The backend supports:
- Offline data entry via batch update endpoint
- Conflict resolution
- Auto-sync when online

## License

This project is provided as-is for development purposes.
# collection_management_system

# Multi-Tenant Task Management System

A secure, role-based task management system built with Django and Django REST Framework. The system supports multiple companies with strict data isolation, role-based access control, and API rate limiting.

## ⚡ Refactored: Multi-App Architecture

The project has been **refactored into multiple Django apps** for better organization:

```
task_management/              # Django project
├── accounts/                 # 👤 Authentication & User Management
│   ├── models.py            # User, Company models
│   ├── views.py             # Auth views (register, login, logout)
│   ├── serializers.py       # User serializers
│   ├── permissions.py       # User-related permissions
│   ├── urls.py              # Auth & user URLs
│   └── admin.py             # User/Company admin
├── tasks/                    # 📋 Task Management
│   ├── models.py            # Task, TaskCategory, TaskStatusHistory
│   ├── views.py             # Task CRUD operations
│   ├── serializers.py       # Task serializers
│   ├── permissions.py       # Task-related permissions
│   ├── urls.py              # Task URLs
│   └── admin.py             # Task admin
├── core/                     # 🛠️ Shared Utilities
│   └── middleware.py        # Rate limiting middleware
└── task_management/          # ⚙️ Project settings
    ├── settings.py          # Configuration
    └── urls.py              # Main URL routing
```

### Architecture Benefits
✅ **Modularity** - Each app has a single, clear purpose  
✅ **Reusability** - `accounts` app can be reused in other projects  
✅ **Maintainability** - Easier to locate and fix bugs  
✅ **Scalability** - Apps can be deployed as separate services  
✅ **Team Collaboration** - Different teams can work on different apps  
✅ **Testing** - Easier to write isolated tests per app  

## Table of Contents

- [Features](#features)
- [System Architecture](#system-architecture)
- [Data Model](#data-model)
- [Role-Based Permissions](#role-based-permissions)
- [Multi-Tenant Isolation](#multi-tenant-isolation)
- [Rate Limiting](#rate-limiting)
- [Setup Instructions](#setup-instructions)
- [API Documentation](#api-documentation)
- [Testing](#testing)
- [Possible Improvements](#possible-improvements)

## Features

### Core Functionality
- ✅ Multi-tenant architecture with company-level data isolation
- ✅ Role-based access control (Manager/Reportee)
- ✅ JWT-based authentication
- ✅ Task management with status tracking
- ✅ Task categorization
- ✅ **Soft delete for tasks** (with restore functionality)
- ✅ Task status history/audit trail
- ✅ API rate limiting (IP and user-based)
- ✅ **Filtering and pagination** (search, ordering, status filters)
- ✅ Comprehensive permission system
- ✅ **Multi-app modular architecture**
- ✅ **Redis-based rate limiting** (optional, with in-memory fallback)

### User Roles

**Manager:**
- Sign up and create a company
- Create reportee accounts
- Create and assign tasks to reportees
- Update task status to any value (DEV/TEST/STUCK/COMPLETED)
- View all tasks in their company
- Soft delete and restore tasks
- View deleted tasks

**Reportee:**
- Log in with credentials provided by manager
- View only assigned tasks
- Update task status only to COMPLETED
- View task history

## System Architecture

### Technology Stack
- **Backend:** Django 4.2.7
- **API:** Django REST Framework 3.14.0
- **Authentication:** JWT (djangorestframework-simplejwt)
- **Database:** SQLite (easily switchable to PostgreSQL/MySQL)
- **Rate Limiting:** Django Cache Framework (memory/Redis)
- **Architecture:** Multi-app modular design

## Data Model

### Design Decisions

#### 1. Company Model (`accounts/models.py`)
```python
Company:
- name (unique)
- is_active
- created_at
- updated_at
```

**Rationale:** Central to multi-tenant architecture. Every user and task belongs to a company, ensuring data isolation.

#### 2. User Model (`accounts/models.py`)
```python
User (extends AbstractBaseUser):
- username (email/mobile, unique)
- password (hashed)
- role (MANAGER/REPORTEE)
- company (ForeignKey)
- created_by (self-reference for reportees)
- is_active
- is_staff
- created_at
- updated_at
```

**Rationale:**
- Custom user model for flexibility
- `company` ensures every user belongs to one organization
- `created_by` tracks which manager created a reportee
- Indexes on `username` and `company` for query optimization

#### 3. Task Model (`tasks/models.py`)
```python
Task:
- title
- description
- status (DEV/TEST/STUCK/COMPLETED)
- company (ForeignKey to accounts.Company)
- assigned_to (ForeignKey to accounts.User)
- created_by (ForeignKey to accounts.User)
- categories (ManyToMany to TaskCategory)
- is_deleted (soft delete)
- deleted_at
- created_at
- updated_at
```

**Rationale:**
- References `accounts.Company` and `accounts.User` for cross-app relationships
- **Soft delete** (`is_deleted`, `deleted_at`) preserves data for audit and recovery
- Composite indexes for efficient filtering
- Supports **pagination and filtering** via DRF's built-in features

#### 4. TaskCategory Model (`tasks/models.py`)
```python
TaskCategory:
- name
- company (ForeignKey to accounts.Company)
- created_at
```

#### 5. TaskStatusHistory Model (`tasks/models.py`)
```python
TaskStatusHistory:
- task (ForeignKey)
- previous_status
- new_status
- changed_by (ForeignKey to User)
- changed_at
- comment (optional)
```

**Rationale:**
- Complete audit trail for compliance and debugging
- Tracks who made changes and when
- Optional comment field for context

### Database Optimizations

1. **Indexes:**
   - `User`: (username, company), (role, company)
   - `Task`: (company, is_deleted), (assigned_to, status), (created_by, status)
   - Composite indexes for common query patterns

2. **Select Related / Prefetch Related:**
   - Task queries use `select_related('assigned_to', 'created_by', 'company')`
   - Reduces N+1 query problems

3. **Soft Delete:**
   - Preserves data integrity with `is_deleted` flag
   - Allows recovery via `restore()` method
   - Filtered by default in queries (`is_deleted=False`)
   - Managers can view and restore deleted tasks

4. **Filtering & Pagination:**
   - Search: By title and description
   - Filters: By status, assigned_to, company
   - Ordering: By created_at, updated_at, status
   - Pagination: 20 items per page (configurable in settings)

## Role-Based Permissions

### Permission Classes by App

#### accounts/permissions.py
- `IsManager` - Check if user is a Manager
- `IsReportee` - Check if user is a Reportee  
- `SameCompanyPermission` - Ensure company-level isolation

#### tasks/permissions.py
- `IsManagerOrReadOnly` - Full access for managers, read-only for reportees
- `IsTaskOwnerOrManager` - Task owner or manager can access
- `CanUpdateTaskStatus` - Role-based status update validation

### Permission Logic Flow

**Task Creation:**
```
1. Check IsAuthenticated
2. Check IsManager (from accounts.permissions)
3. Validate assigned_to is in same company
4. Set created_by and company automatically
```

**Task Update:**
```
1. Check IsAuthenticated
2. Check CanUpdateTaskStatus
3. If Reportee:
   - Must be assigned_to user
   - Can only set status to COMPLETED
4. If Manager:
   - Can update any field
   - Can update any status
5. Record status change in history
```

**Task Viewing:**
```
1. Check IsAuthenticated
2. Apply queryset filtering:
   - Managers: All tasks in company
   - Reportees: Only assigned tasks
3. Additional filters (status, assigned_to) applied
```

## Multi-Tenant Isolation

### Strategy: Row-Level Security with Foreign Keys

**Implementation:**
1. Every data model has a `company` ForeignKey (references `accounts.Company`)
2. All queries filtered by `company=request.user.company`
3. Object-level permissions verify company match
4. No cross-company references allowed

**Cross-App References:**
- `tasks.Task.company` → `accounts.Company`
- `tasks.Task.assigned_to` → `accounts.User`
- `tasks.Task.created_by` → `accounts.User`

**Enforcement Points:**

1. **Model Level:**
```python
class Task(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE)
    # Ensures every task belongs to a company
```

2. **QuerySet Level:**
```python
def get_queryset(self):
    return Task.objects.filter(company=self.request.user.company)
```

3. **Permission Level:**
```python
def has_object_permission(self, request, view, obj):
    return obj.company == request.user.company
```

4. **Serializer Level:**
```python
def validate_assigned_to(self, value):
    if value.company != self.context['request'].user.company:
        raise ValidationError("Cannot assign to user from different company")
```

### Isolation Benefits:
- **Security:** Impossible to access other company's data
- **Performance:** Indexes on company field optimize queries
- **Scalability:** Can shard by company in the future
- **Compliance:** Clear data boundaries for regulations

### Trade-offs:
- **Complexity:** Every query must filter by company
- **Joins:** Cross-company reporting not possible (by design)
- **Migration:** Moving data between companies requires careful handling

## Rate Limiting

### Implementation: Custom Middleware (`core/middleware.py`)

**Configuration (in settings.py):**
```python
RATE_LIMIT_AUTH = 10          # Requests per minute
RATE_LIMIT_TASK_CREATE = 30   # Requests per minute
RATE_LIMIT_TASK_LIST = 60     # Requests per minute
RATE_LIMIT_GENERAL = 100      # Requests per minute

# Redis support (optional)
USE_REDIS = False  # Set to True to enable Redis
REDIS_URL = 'redis://127.0.0.1:6379/1'
```

The middleware is now in the `core` app for better separation of concerns.

### Redis vs In-Memory Cache

The system supports **both Redis and in-memory caching** with automatic fallback:

| Feature | In-Memory (Default) | Redis (Optional) |
|---------|---------------------|------------------|
| **Setup** | None required | Install Redis server |
| **Performance** | Very Fast | Fast |
| **Distributed** | ❌ Single server only | ✅ Multi-server support |
| **Persistent** | ❌ Resets on restart | ✅ Survives restarts |
| **Production** | Development only | ✅ Recommended |

**To enable Redis:**
1. Install Redis server
2. Set `USE_REDIS=True` in `.env`
3. See [REDIS_SETUP.md](REDIS_SETUP.md) for detailed instructions

### How It Works:
```python
RATE_LIMIT_AUTH = 10          # Requests per minute
RATE_LIMIT_TASK_CREATE = 30   # Requests per minute
RATE_LIMIT_TASK_LIST = 60     # Requests per minute
RATE_LIMIT_GENERAL = 100      # Requests per minute
```

### How It Works:

1. **Identifier Generation:**
   - Unauthenticated: `ip_{IP_ADDRESS}`
   - Authenticated: `user_{USER_ID}_{IP_ADDRESS}`
   - Combines IP and user for granular control

2. **Algorithm: Fixed Window Counter**
   - Tracks requests per 60-second window
   - Uses Django cache (memory or Redis)
   - Key format: `rate_limit_{identifier}_{current_minute}`
   - Auto-expires after 60 seconds

3. **Categorization:**
   - `/api/auth/*` → AUTH limit (10/min)
   - `POST /api/tasks/` → TASK_CREATE limit (30/min)
   - `GET /api/tasks/` → TASK_LIST limit (60/min)
   - Others → GENERAL limit (100/min)

4. **Response:**
   - Within limit: Request proceeds
   - Exceeded: HTTP 429 with JSON error
   - Headers: `X-RateLimit-Limit`, `X-RateLimit-Remaining`

### Trade-offs:

| Approach | Pros | Cons | Our Choice |
|----------|------|------|------------|
| **Fixed Window** | Simple, efficient, easy to implement | Allows bursts at window boundaries | ✅ Selected |
| **Sliding Window** | More accurate, prevents boundary bursts | Complex, higher memory usage | Future |
| **Token Bucket** | Smooth traffic, allows controlled bursts | Complex to implement and explain | Future |
| **Leaky Bucket** | Steady rate enforcement | Drops requests, no burst tolerance | Not suitable |

**Memory Cache (Default):**
- ✅ Fast
- ✅ No external dependencies
- ✅ Perfect for development
- ❌ Not distributed (multi-server issues)
- ❌ Resets on restart

**Redis Cache (Production - Optional):**
```python
# In .env
USE_REDIS=True
REDIS_URL=redis://127.0.0.1:6379/1
```
- ✅ Distributed across multiple servers
- ✅ Persistent (survives restarts)
- ✅ Supports clustering
- ✅ Production-ready
- ❌ Requires Redis server installation

**See [REDIS_SETUP.md](REDIS_SETUP.md) for complete Redis setup instructions.**

### Bypassing Rate Limits:
- Admin panel (`/admin/`) is exempt
- Configure higher limits in `.env` for specific needs

## Setup Instructions

### Prerequisites
- Python 3.8+
- pip
- virtualenv (recommended)

### Installation

1. **Clone or download the project**
```bash
cd e:\s
```

2. **Create virtual environment**
```bash
python -m venv venv
venv\Scripts\activate  # Windows
# source venv/bin/activate  # Linux/Mac
```

3. **Install dependencies**
```bash
pip install -r requirements.txt
```

4. **Configure environment variables**
```bash
# Copy example env file
copy .env.example .env  # Windows
# cp .env.example .env  # Linux/Mac

# Edit .env and set:
# - SECRET_KEY (generate a secure one)
# - DEBUG (True for development)
# - Rate limiting values
```

5. **Run migrations**
```bash
python manage.py makemigrations accounts
python manage.py makemigrations tasks
python manage.py migrate
```

6. **Create superuser (optional)**
```bash
python manage.py createsuperuser
```

7. **Run development server**
```bash
python manage.py runserver
```

Server will start at `http://127.0.0.1:8000/`

### Optional: Redis for Rate Limiting

1. **Install Redis**
```bash
# Windows: Download from https://github.com/microsoftarchive/redis/releases
# Linux: sudo apt-get install redis-server
# Mac: brew install redis
# Docker: docker run -d -p 6379:6379 redis
```

2. **Install Python Redis packages**
```bash
pip install django-redis redis
```

3. **Update .env file**
```bash
USE_REDIS=True
REDIS_URL=redis://127.0.0.1:6379/1
```

4. **Test Redis connection**
```bash
redis-cli ping  # Should return: PONG
```

**See [REDIS_SETUP.md](REDIS_SETUP.md) for detailed setup instructions.**

## API Documentation

### Base URL
```
http://127.0.0.1:8000/api/
```

### Authentication
All endpoints except registration and login require JWT authentication.

**Header:**
```
Authorization: Bearer <access_token>
```

---

### 1. Authentication Endpoints (accounts app)

#### Register Manager
```http
POST /api/auth/register/
Content-Type: application/json

{
    "username": "manager@company.com",
    "password": "SecurePass123!",
    "password_confirm": "SecurePass123!",
    "company_name": "TechCorp"
}

Response: 201 Created
{
    "message": "Manager registered successfully",
    "user": {
        "id": 1,
        "username": "manager@company.com",
        "role": "MANAGER",
        "role_display": "Manager",
        "company_name": "TechCorp",
        "created_at": "2025-12-26T10:00:00Z"
    },
    "tokens": {
        "refresh": "...",
        "access": "..."
    }
}
```

#### Login
```http
POST /api/auth/login/
Content-Type: application/json

{
    "username": "manager@company.com",
    "password": "SecurePass123!"
}

Response: 200 OK
{
    "message": "Login successful",
    "user": {...},
    "tokens": {
        "refresh": "...",
        "access": "..."
    }
}
```

#### Logout
```http
POST /api/auth/logout/
Authorization: Bearer <token>

Response: 200 OK
{
    "message": "Logout successful"
}
```

---

### 2. User Management (accounts app - Manager Only)

#### Create Reportee
```http
POST /api/users/reportees/create/
Authorization: Bearer <manager_token>
Content-Type: application/json

{
    "username": "reportee@company.com",
    "password": "SecurePass123!"
}

Response: 201 Created
{
    "message": "Reportee created successfully",
    "user": {
        "id": 2,
        "username": "reportee@company.com",
        "role": "REPORTEE",
        "company_name": "TechCorp"
    }
}
```

#### List Reportees
```http
GET /api/users/reportees/
Authorization: Bearer <manager_token>

Response: 200 OK
[
    {
        "id": 2,
        "username": "reportee@company.com",
        "role": "REPORTEE",
        "company_name": "TechCorp",
        "created_at": "2025-12-26T10:05:00Z"
    }
]
```

---

### 3. Task Management (tasks app)

#### Create Task (Manager Only)
```http
POST /api/tasks/
Authorization: Bearer <manager_token>
Content-Type: application/json

{
    "title": "Implement user authentication",
    "description": "Add JWT authentication to the API",
    "status": "DEV",
    "assigned_to": 2,
    "category_names": ["Backend", "Security"]
}

Response: 201 Created
{
    "id": 1,
    "title": "Implement user authentication",
    "description": "Add JWT authentication to the API",
    "status": "DEV",
    "status_display": "Development",
    "assigned_to": 2,
    "assigned_to_username": "reportee@company.com",
    "created_by": 1,
    "created_by_username": "manager@company.com",
    "categories_display": [
        {"id": 1, "name": "Backend"},
        {"id": 2, "name": "Security"}
    ],
    "created_at": "2025-12-26T10:10:00Z"
}
```

#### List Tasks
```http
GET /api/tasks/
Authorization: Bearer <token>

# Filtering & Pagination examples:
GET /api/tasks/?status=DEV
GET /api/tasks/?assigned_to=2
GET /api/tasks/?search=authentication
GET /api/tasks/?ordering=-created_at
GET /api/tasks/?page=2

Response: 200 OK
{
    "count": 10,
    "next": "http://.../api/tasks/?page=2",
    "previous": null,
    "results": [...]
}
```

#### Get Task Details
```http
GET /api/tasks/1/
Authorization: Bearer <token>

Response: 200 OK
{
    "id": 1,
    "title": "...",
    "status_history": [
        {
            "previous_status": "DEV",
            "new_status": "TEST",
            "changed_by_username": "manager@company.com",
            "changed_at": "2025-12-26T11:00:00Z"
        }
    ],
    ...
}
```

#### Update Task Status
```http
PATCH /api/tasks/1/
Authorization: Bearer <token>
Content-Type: application/json

# Manager can update to any status:
{
    "status": "TEST"
}

# Reportee can only update to COMPLETED:
{
    "status": "COMPLETED"
}

Response: 200 OK
{
    "id": 1,
    "status": "TEST",
    ...
}
```

#### Delete Task (Soft Delete - Manager Only)
```http
DELETE /api/tasks/1/
Authorization: Bearer <manager_token>

Response: 200 OK
{
    "message": "Task deleted successfully"
}

Note: This performs a SOFT DELETE. Task is marked as deleted but not removed from database.
```

#### List Deleted Tasks (Manager Only)
```http
GET /api/tasks/deleted/
Authorization: Bearer <manager_token>

Response: 200 OK
[...]
```

#### Restore Task (Manager Only)
```http
POST /api/tasks/1/restore/
Authorization: Bearer <manager_token>

Response: 200 OK
{
    "message": "Task restored successfully",
    "task": {...}
}
```

#### Task Statistics
```http
GET /api/tasks/statistics/
Authorization: Bearer <token>

Response: 200 OK
{
    "total": 25,
    "by_status": {
        "dev": 10,
        "test": 5,
        "stuck": 2,
        "completed": 8
    }
}
```

---

### 4. Categories (tasks app)

#### List Categories
```http
GET /api/categories/
Authorization: Bearer <token>

Response: 200 OK
[
    {"id": 1, "name": "Backend", "created_at": "..."},
    {"id": 2, "name": "Frontend", "created_at": "..."}
]
```

#### Create Category
```http
POST /api/categories/
Authorization: Bearer <token>
Content-Type: application/json

{
    "name": "Database"
}

Response: 201 Created
{
    "id": 3,
    "name": "Database",
    "created_at": "2025-12-26T10:15:00Z"
}
```

---

### Error Responses

**401 Unauthorized:**
```json
{
    "detail": "Authentication credentials were not provided."
}
```

**403 Forbidden:**
```json
{
    "detail": "You do not have permission to perform this action."
}
```

**404 Not Found:**
```json
{
    "detail": "Not found."
}
```

**429 Too Many Requests:**
```json
{
    "error": "Rate limit exceeded",
    "message": "Too many requests. Limit: 30 requests per minute.",
    "retry_after": 60
}
```

**400 Bad Request:**
```json
{
    "field_name": ["Error message"]
}
```

## Testing

### Manual Testing with cURL

1. **Register Manager:**
```bash
curl -X POST http://127.0.0.1:8000/api/auth/register/ \
  -H "Content-Type: application/json" \
  -d '{"username":"manager@test.com","password":"Test123!","password_confirm":"Test123!","company_name":"TestCorp"}'
```

2. **Login:**
```bash
curl -X POST http://127.0.0.1:8000/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"username":"manager@test.com","password":"Test123!"}'
```

3. **Create Reportee:**
```bash
curl -X POST http://127.0.0.1:8000/api/users/reportees/create/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <token>" \
  -d '{"username":"reportee@test.com","password":"Test123!"}'
```

4. **Create Task:**
```bash
curl -X POST http://127.0.0.1:8000/api/tasks/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <token>" \
  -d '{"title":"Test Task","description":"Description","status":"DEV","assigned_to":2,"category_names":["Test"]}'
```

### Using Postman
1. Import the API endpoints
2. Set up environment variable for token
3. Test all endpoints
4. Verify rate limiting by rapid requests

### Django Admin
Access at `http://127.0.0.1:8000/admin/`
- View all data models
- Manually create/edit records
- Check audit trails

## Possible Improvements

### Already Implemented ✅
- ✅ **Soft delete for tasks** - Tasks marked as deleted, not removed
- ✅ **Filtering and pagination** - Search, status filters, ordering, pagination
- ✅ **Redis-based rate limiting** - Optional Redis support with fallback

### Security Enhancements
1. **Email Verification:** Verify manager emails during registration
2. **Password Reset:** Implement forgot password flow
3. **2FA:** Two-factor authentication for managers
4. **API Key Authentication:** Alternative to JWT for integrations
5. **HTTPS Only:** Enforce HTTPS in production
6. **CORS Configuration:** Restrict to specific domains
7. **Input Sanitization:** Add HTML/SQL injection protection
8. **Session Management:** Track active sessions, force logout

### Features
1. **Task Comments:** Allow users to comment on tasks
2. **File Attachments:** Upload files to tasks
3. **Task Dependencies:** Define task prerequisites
4. **Due Dates:** Add deadline tracking
5. **Notifications:** Email/SMS for task assignments and updates
6. **Task Templates:** Reusable task blueprints
7. **Bulk Operations:** Bulk task creation/updates
8. ~~**Task Archiving:** Separate from soft delete~~ ✅ Implemented as soft delete
9. **Custom Fields:** Dynamic fields per company
10. **Task Priority:** High/Medium/Low priority levels

### Performance
1. **Database Indexing:** Add more composite indexes
2. **Caching:** Cache frequently accessed data ~~(Redis)~~ ✅ Redis support added
3. **Query Optimization:** Use `only()`, `defer()`, `aggregate()`
4. **Database Connection Pooling:** For production
5. **Async Views:** Use Django async views for I/O operations
6. **Database Sharding:** Partition by company for scale
7. **CDN:** Serve static files via CDN

### Rate Limiting
1. ~~**Sliding Window:** More accurate rate limiting~~
2. ~~**Token Bucket:** Allow controlled bursts~~
3. **Per-Endpoint Customization:** Different limits per API
4. **Whitelist IPs:** Bypass for trusted IPs
5. **Dynamic Limits:** Adjust based on user tier
6. ~~**Distributed Rate Limiting:** Redis-based for multi-server~~ ✅ Redis support added

### Monitoring & Observability
1. **Logging:** Structured logging (JSON)
2. **Metrics:** Prometheus/Grafana integration
3. **Error Tracking:** Sentry integration
4. **Performance Monitoring:** Track slow queries
5. **Audit Logs:** Comprehensive action logging
6. **Health Checks:** `/health/` endpoint
7. **Rate Limit Metrics:** Track limit hits

### DevOps
1. **Docker:** Containerization
2. **CI/CD:** Automated testing and deployment
3. **Environment Management:** Dev/Staging/Prod configs
4. **Database Migrations:** Automated with rollback
5. **Backup Strategy:** Automated database backups
6. **Load Balancing:** Multi-instance deployment
7. **Auto-scaling:** Based on load

### Code Quality
1. **Unit Tests:** 80%+ coverage
2. **Integration Tests:** API endpoint tests
3. **Load Tests:** Stress testing with locust
4. **Code Linting:** flake8, black, isort
5. **Type Hints:** Full type annotation
6. **Documentation:** Auto-generated API docs (drf-spectacular)
7. **Code Reviews:** Pre-commit hooks

### User Experience
1. **API Versioning:** `/api/v1/`, `/api/v2/`
2. **GraphQL:** Alternative to REST
3. **WebSockets:** Real-time updates
4. **Webhooks:** Event notifications
5. **Export:** CSV/PDF export of tasks
6. ~~**Filtering:**Implemented
7. ~~**Sorting:**Implemented

### Compliance & Legal
1. **GDPR:** Data export, deletion rights
2. **Audit Trail:** Immutable logs
3. **Data Retention:** Configurable policies
4. **Terms of Service:** Legal agreements
5. **Privacy Policy:** Data usage disclosure

---

## App-Specific Documentation

### accounts/ App
**Purpose:** Authentication & User Management

**Contains:**
- User registration and login
- JWT token generation
- Manager-reportee relationship management
- Company management
- User-related permissions (`IsManager`, `IsReportee`, `SameCompanyPermission`)

**Key Files:**
- `models.py` - User, Company models
- `views.py` - Auth endpoints (register, login, logout, create/list reportees)
- `serializers.py` - User, Company, Registration serializers
- `permissions.py` - Role and company-based permissions
- `admin.py` - Admin interface for users and companies

### tasks/ App
**Purpose:** Task Management

**Contains:**
- Task CRUD operations
- Task categorization
- Status tracking and history
- Soft delete functionality
- Task-specific permissions

**Key Files:**
- `models.py` - Task, TaskCategory, TaskStatusHistory models
- `views.py` - Task and Category viewsets
- `serializers.py` - Task, Category serializers
- `permissions.py` - Task access permissions
- `admin.py` - Admin interface for tasks

### core/ App
**Purpose:** Shared Utilities

**Contains:**
- Rate limiting middleware
- Common utilities
- Shared constants

**Key Files:**
- `middleware.py` - RateLimitMiddleware for API protection

---

## License

MIT License

## Support

For issues or questions, please open an issue on the repository.

---

**Built with Django & DRF**


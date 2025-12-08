# Critical Issues Summary - Quick Reference

## 🚨 MUST FIX BEFORE PRODUCTION

### 1. Password Hashing (CRITICAL)
**File:** `app.py:1993`
```python
# CURRENT (INSECURE):
if user and user[2] == hashlib.sha256(password.encode()).hexdigest():

# FIX:
from flask_bcrypt import Bcrypt
bcrypt = Bcrypt(app)
if bcrypt.check_password_hash(user[2], password):
```

### 2. Session Secret Key (CRITICAL)
**File:** `app.py:31`
```python
# CURRENT:
app.secret_key = os.urandom(24)

# FIX:
app.secret_key = os.environ.get('SECRET_KEY')
if not app.secret_key:
    raise ValueError("SECRET_KEY must be set")
```

### 3. Default Secrets (CRITICAL)
**File:** `config.py:9, 26, 37`
```python
# CURRENT:
SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-key-change-in-production')

# FIX:
SECRET_KEY = os.environ.get('SECRET_KEY')
if not SECRET_KEY and not DEBUG:
    raise ValueError("SECRET_KEY must be set in production")
```

### 4. CSRF Protection (HIGH)
**File:** `app.py` (add at top)
```python
# ADD:
from flask_wtf.csrf import CSRFProtect
csrf = CSRFProtect(app)
```

### 5. Database Connection Leaks (MEDIUM-HIGH)
**File:** `app.py:1987-1991`
```python
# CURRENT:
conn = sqlite3.connect('data/trading.db')
cursor = conn.cursor()
# ... code ...
conn.close()

# FIX:
from contextlib import contextmanager
@contextmanager
def get_db_connection():
    conn = sqlite3.connect('data/trading.db')
    try:
        yield conn
        conn.commit()
    except:
        conn.rollback()
        raise
    finally:
        conn.close()

# Usage:
with get_db_connection() as conn:
    cursor = conn.cursor()
    # ... code ...
```

---

## 📋 QUICK FIXES CHECKLIST

- [ ] Replace SHA-256 with bcrypt for passwords
- [ ] Move secret key to environment variable
- [ ] Remove weak default secrets
- [ ] Add CSRF protection
- [ ] Fix database connection leaks
- [ ] Remove debug endpoints (`/api/debug/*`)
- [ ] Remove all `print()` statements
- [ ] Add input validation to API endpoints
- [ ] Create `.env.example` file
- [ ] Add error handling to all endpoints

---

## 🔧 IMMEDIATE ACTIONS

1. **Security Audit** - Run security scan on dependencies
2. **Environment Setup** - Create `.env.example` with all required variables
3. **Code Cleanup** - Remove debug code and unused files
4. **Testing** - Add basic tests for critical paths
5. **Documentation** - Document configuration requirements

---

## ⚠️ ARCHITECTURAL WARNINGS

1. **Dual Application Structure** - Two Flask apps exist, consolidate
2. **Monolithic File** - `app.py` is 2600+ lines, needs splitting
3. **File-Based Storage** - Using JSON/CSV files instead of database
4. **Thread Management** - No proper shutdown mechanism
5. **No Tests** - Zero test coverage

---

**See `CODE_ANALYSIS_REPORT.md` for full details.**


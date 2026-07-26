"""
Pre-flight check: run this BEFORE uvicorn to confirm all imports succeed.
Usage:  python preflight_check.py
"""
import sys
import os

# Set path so `app.*` imports resolve
sys.path.insert(0, os.path.dirname(__file__))

print("=" * 60)
print("  KSP Backend — Pre-flight Import Check")
print("=" * 60)

errors = []

def check(label, fn):
    try:
        fn()
        print(f"  [OK]  {label}")
    except Exception as e:
        print(f"  [FAIL] {label}")
        print(f"         ERROR: {e}")
        errors.append((label, str(e)))

check("fastapi",           lambda: __import__("fastapi"))
check("uvicorn",           lambda: __import__("uvicorn"))
check("sqlalchemy",        lambda: __import__("sqlalchemy"))
check("aiosqlite",         lambda: __import__("aiosqlite"))
check("python-jose (jwt)", lambda: __import__("jose"))
check("passlib",           lambda: __import__("passlib"))
check("python-dotenv",     lambda: __import__("dotenv"))
check("httpx",             lambda: __import__("httpx"))
check("pydantic",          lambda: __import__("pydantic"))

# Optional heavy packages — warn but don't fail
print()
print("  Optional packages (warn if missing, won't break login):")
check("numpy",             lambda: __import__("numpy"))
check("scikit-learn",      lambda: __import__("sklearn"))
check("neo4j-driver",      lambda: __import__("neo4j"))

print()
print("  App module imports:")
check("app.config",        lambda: __import__("app.config"))
check("app.database",      lambda: __import__("app.database"))
check("app.models",        lambda: __import__("app.models"))
check("app.schemas",       lambda: __import__("app.schemas"))
check("app.auth",          lambda: __import__("app.auth"))
check("app.analytics",     lambda: __import__("app.analytics"))
check("app.network",       lambda: __import__("app.network"))
check("app.predictive",    lambda: __import__("app.predictive"))
check("app.governance",    lambda: __import__("app.governance"))
check("app.chatbot",       lambda: __import__("app.chatbot"))
check("app.main",          lambda: __import__("app.main"))

print()
print("=" * 60)
if errors:
    print(f"  ❌  {len(errors)} issue(s) found. Fix these before starting uvicorn:")
    for label, err in errors:
        print(f"     - {label}: {err}")
    print()
    print("  Run:  pip install -r requirements.txt")
    sys.exit(1)
else:
    print("  ✅  All checks passed! Start with:")
    print("      uvicorn app.main:app --reload --port 8000 --host 0.0.0.0")
print("=" * 60)

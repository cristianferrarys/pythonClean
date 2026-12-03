import os

# Settings require a JWT secret. Provide a test-only one before any app import.
os.environ.setdefault("JWT_SECRET_KEY", "test-only-secret-key-not-for-production-use")

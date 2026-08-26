import os

# --- Application settings ---
# In a real deployment these would come from environment variables / a secrets manager.
# Defaults are provided so the project runs out-of-the-box for evaluation.

SECRET_KEY = os.getenv("GYM_APP_SECRET_KEY", "dev-secret-key-change-me-in-production")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 8  # 8 hour session

DATABASE_URL = os.getenv("GYM_APP_DATABASE_URL", "sqlite:///./gym_booking.db")

DEFAULT_SLOT_CAPACITY = 10

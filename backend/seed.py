"""
Seeds the database with a demo admin account and a set of gym slots for today,
so the app has data to show immediately after setup.

Run with:  python seed.py
"""
from datetime import datetime, timedelta

from app.auth import hash_password
from app.database import Base, SessionLocal, engine
from app.models import Slot, User

Base.metadata.create_all(bind=engine)

SLOT_DEFINITIONS = [
    ("6:00 AM - 7:00 AM", 6, 10),
    ("7:00 AM - 8:00 AM", 7, 10),
    ("8:00 AM - 9:00 AM", 8, 10),
    ("5:00 PM - 6:00 PM", 17, 10),
    ("6:00 PM - 7:00 PM", 18, 10),
    ("7:00 PM - 8:00 PM", 19, 10),
]


def run():
    db = SessionLocal()
    try:
        if not db.query(User).filter(User.username == "admin").first():
            admin = User(
                username="admin",
                email="admin@gmail.com",
                hashed_password=hash_password("admin123"),
                is_admin=True,
            )
            db.add(admin)
            print("Created admin user  ->  username: admin  password: admin123")

        if db.query(Slot).count() == 0:
            today = datetime.now().replace(minute=0, second=0, microsecond=0)
            for label, hour, capacity in SLOT_DEFINITIONS:
                start = today.replace(hour=hour)
                end = start + timedelta(hours=1)
                db.add(Slot(label=label, start_time=start, end_time=end, capacity=capacity, booked_count=0))
            print(f"Created {len(SLOT_DEFINITIONS)} demo slots for today")

        db.commit()
        print("Seeding complete.")
    finally:
        db.close()


if __name__ == "__main__":
    run()

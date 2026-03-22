from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.ext.declarative import declarative_base

# ตั้งชื่อไฟล์ฐานข้อมูลของเรา
SQLALCHEMY_DATABASE_URL = "sqlite:///./lms_database.db"

# สร้าง Engine สำหรับเชื่อมต่อ Database
engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)

# สร้าง Session สำหรับการใช้งาน Database ในแต่ละ Request
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# สร้าง Base Class ที่ให้ models.py เอาไปใช้สร้างตาราง
Base = declarative_base()

# ฟังก์ชันสำหรับดึง Database Session ไปใช้งานใน API
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
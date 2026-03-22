from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Boolean, Enum as SQLEnum
from sqlalchemy.orm import relationship
from datetime import datetime
import enum
from database import Base

class SystemRole(str, enum.Enum):
    ADMIN = "admin"
    TEACHER = "teacher"
    TA = "ta"
    STUDENT = "student"

class CourseRole(str, enum.Enum):
    TEACHER = "teacher"
    TA = "ta"
    STUDENT = "student"

class SystemSetting(Base):
    __tablename__ = "system_settings"
    id = Column(Integer, primary_key=True, index=True)
    platform_name = Column(String(100), default="SchoolLMS Pro")
    logo_url = Column(String(255), nullable=True)
    primary_color = Column(String(20), default="#161D2D")
    bg_image_url = Column(String(255), nullable=True)

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(100), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=True) 
    full_name = Column(String(150), nullable=False)
    phone_number = Column(String(20), nullable=True)
    student_id = Column(String(50), nullable=True, index=True)
    grade_level = Column(String(50), nullable=True)
    date_of_birth = Column(String(50), nullable=True)
    profile_img_url = Column(String(255), nullable=True)
    system_role = Column(SQLEnum(SystemRole), default=SystemRole.STUDENT)
    created_at = Column(DateTime, default=datetime.now)

class Category(Base):
    __tablename__ = "categories"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    abbreviation = Column(String(20), nullable=True) 
    parent_id = Column(Integer, ForeignKey("categories.id"), nullable=True)

class Course(Base):
    __tablename__ = "courses"
    id = Column(Integer, primary_key=True, index=True)
    course_code = Column(String(20), index=True) 
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    syllabus = Column(Text, nullable=True)
    cover_img_url = Column(String(255), nullable=True)
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=True)
    is_public = Column(Boolean, default=True)
    join_code = Column(String(10), unique=True, index=True)
    created_at = Column(DateTime, default=datetime.now)

class CourseEnrollment(Base):
    __tablename__ = "course_enrollments"
    id = Column(Integer, primary_key=True, index=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    role = Column(SQLEnum(CourseRole), default=CourseRole.STUDENT)
    enrolled_at = Column(DateTime, default=datetime.now)

class AttendanceSession(Base):
    __tablename__ = "attendance_sessions"
    id = Column(Integer, primary_key=True, index=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False)
    code = Column(String(5), unique=True, index=True, nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.now)

class AttendanceRecord(Base):
    __tablename__ = "attendance_records"
    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("attendance_sessions.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    status = Column(String(50), default="ตรงเวลา") 
    remark = Column(Text, nullable=True)
    check_in_time = Column(DateTime, default=datetime.now)

class ChatMessage(Base):
    __tablename__ = "chat_messages"
    id = Column(Integer, primary_key=True, index=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    message = Column(Text, nullable=True)
    image_url = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.now)

class Lesson(Base):
    __tablename__ = "lessons"
    id = Column(Integer, primary_key=True, index=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False)
    title = Column(String(200), nullable=False)
    content = Column(Text, nullable=True)
    video_url = Column(String(255), nullable=True)
    file_url = Column(String(255), nullable=True)
    order_num = Column(Integer, default=1)
    created_at = Column(DateTime, default=datetime.now)

class Quiz(Base):
    __tablename__ = "quizzes"
    id = Column(Integer, primary_key=True, index=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False)
    lesson_id = Column(Integer, ForeignKey("lessons.id"), nullable=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    is_pretest = Column(Boolean, default=False)
    start_time = Column(DateTime, nullable=True)
    end_time = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.now)

class QuizQuestion(Base):
    __tablename__ = "quiz_questions"
    id = Column(Integer, primary_key=True, index=True)
    quiz_id = Column(Integer, ForeignKey("quizzes.id"), nullable=False)
    question_text = Column(Text, nullable=False)
    q_type = Column(String(50), default="choice") 
    choice_a = Column(String(255), nullable=True)
    choice_b = Column(String(255), nullable=True)
    choice_c = Column(String(255), nullable=True)
    choice_d = Column(String(255), nullable=True)
    correct_answer = Column(String(255), nullable=False)
    image_url = Column(String(255), nullable=True)

class QuizSubmission(Base):
    __tablename__ = "quiz_submissions"
    id = Column(Integer, primary_key=True, index=True)
    quiz_id = Column(Integer, ForeignKey("quizzes.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    score = Column(Integer, default=0)
    total_questions = Column(Integer, default=0)
    student_answers_json = Column(Text, nullable=True)
    file_url = Column(String(255), nullable=True)
    submitted_at = Column(DateTime, default=datetime.now)

class Assignment(Base):
    __tablename__ = "assignments"
    id = Column(Integer, primary_key=True, index=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    file_urls = Column(Text, nullable=True) # เก็บเป็น JSON String ของ Array รูปแบบ ["url1", "url2"]
    due_date = Column(DateTime, nullable=False)
    max_score = Column(Integer, default=10)
    created_at = Column(DateTime, default=datetime.now)

class AssignmentSubmission(Base):
    __tablename__ = "assignment_submissions"
    id = Column(Integer, primary_key=True, index=True)
    assignment_id = Column(Integer, ForeignKey("assignments.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    student_comment = Column(Text, nullable=True) # คอมเมนต์จากนักเรียน
    file_urls = Column(Text, nullable=True) # ไฟล์ที่ส่งหลายไฟล์ (JSON String)
    score = Column(Integer, nullable=True)
    teacher_comment = Column(Text, nullable=True)
    is_late = Column(Boolean, default=False) # เช็คว่าส่งช้าหรือไม่
    submitted_at = Column(DateTime, default=datetime.now)

class SubmissionHistory(Base):
    __tablename__ = "submission_histories"
    id = Column(Integer, primary_key=True, index=True)
    submission_id = Column(Integer, ForeignKey("assignment_submissions.id"), nullable=False)
    student_comment = Column(Text, nullable=True)
    file_urls = Column(Text, nullable=True)
    is_late = Column(Boolean, default=False)
    submitted_at = Column(DateTime, default=datetime.now)
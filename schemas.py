from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime
from models import SystemRole, CourseRole

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class ResetPasswordSelfService(BaseModel):
    email: EmailStr
    old_password: str
    new_password: str
    confirm_new_password: str

class UserResponse(BaseModel):
    id: int
    email: str
    full_name: str
    student_id: Optional[str]
    grade_level: Optional[str]
    system_role: SystemRole
    created_at: datetime
    class Config:
        from_attributes = True

class AdminResetPassReq(BaseModel):
    new_password: str

class ManualUserCreate(BaseModel):
    full_name: str
    email: str
    password: str
    student_id: Optional[str] = None
    role: str = "student"

class CategoryCreate(BaseModel):
    name: str
    parent_id: Optional[int] = None

class CategoryResponse(BaseModel):
    id: int
    name: str
    abbreviation: Optional[str]
    class Config:
        from_attributes = True

class CourseResponse(BaseModel):
    id: int
    course_code: str
    title: str
    description: Optional[str]
    cover_img_url: Optional[str]
    category_id: Optional[int]
    class Config:
        from_attributes = True

class JoinCourseRequest(BaseModel):
    join_code: str

class SyllabusUpdate(BaseModel):
    syllabus: str

class EnrollmentCreate(BaseModel):
    email: EmailStr
    role: CourseRole = CourseRole.STUDENT

class GradeSubmission(BaseModel):
    score: int
    comment: Optional[str] = None 

class QuizSubmit(BaseModel):
    user_id: int
    score: int
    total_questions: int

class QuestionCreate(BaseModel):
    question_text: str
    q_type: str
    choice_a: Optional[str] = None
    choice_b: Optional[str] = None
    choice_c: Optional[str] = None
    choice_d: Optional[str] = None
    correct_answer: str

class QuizCreate(BaseModel):
    title: str
    description: Optional[str] = None
    is_pretest: bool = False
    lesson_id: Optional[int] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    questions: List[QuestionCreate]

class AttendanceSubmit(BaseModel):
    user_id: int
    code: str

class AttendanceUpdate(BaseModel):
    status: str
    remark: str
from fastapi import FastAPI, Depends, HTTPException, File, UploadFile, Form, status, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from sqlalchemy import or_, func
from typing import Optional, List
from pydantic import BaseModel
import os, shutil, io, time, random, string, json
from datetime import datetime
import pandas as pd

import models, schemas
from database import engine, get_db, SessionLocal

app = FastAPI(title="School LMS Pro API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for d in ["courses", "submissions", "profiles", "settings", "chat", "lessons", "quizzes"]:
    os.makedirs(f"uploads/{d}", exist_ok=True)
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

models.Base.metadata.create_all(bind=engine)

def generate_join_code(length=5): return ''.join(random.choices(string.ascii_uppercase + string.digits, k=length))
def generate_attendance_code(length=5): return ''.join(random.choices(string.ascii_uppercase + string.digits, k=length))

def init_system():
    db = SessionLocal()
    try:
        if db.query(models.Category).count() == 0:
            for cat in [{"name": "คณิตศาสตร์", "abbreviation": "MATH"}, {"name": "วิทยาศาสตร์", "abbreviation": "SCI"}]:
                db.add(models.Category(name=cat["name"], abbreviation=cat["abbreviation"]))
            db.commit()
        if not db.query(models.User).filter(models.User.email == "admin@school.com").first():
            db.add(models.User(email="admin@school.com", full_name="System Administrator", system_role=models.SystemRole.ADMIN, hashed_password="Admin_963"))
            db.commit()
        if db.query(models.SystemSetting).count() == 0:
            db.add(models.SystemSetting(platform_name="SchoolLMS Pro", primary_color="#161D2D"))
            db.commit()
    finally:
        db.close()

init_system()

@app.get("/api/settings", tags=["Settings"])
def get_settings(db: Session = Depends(get_db)): return db.query(models.SystemSetting).first()

@app.put("/api/admin/settings", tags=["Admin"])
def update_settings(platform_name: Optional[str] = Form(None), primary_color: Optional[str] = Form(None), logo_file: Optional[UploadFile] = File(None), bg_file: Optional[UploadFile] = File(None), delete_logo: Optional[str] = Form("false"), delete_bg: Optional[str] = Form("false"), db: Session = Depends(get_db)):
    settings = db.query(models.SystemSetting).first()
    if platform_name: settings.platform_name = platform_name
    if primary_color: settings.primary_color = primary_color
    if str(delete_logo).lower() == "true": settings.logo_url = None
    if str(delete_bg).lower() == "true": settings.bg_image_url = None
    timestamp = int(time.time())
    if logo_file and logo_file.filename:
        loc = f"uploads/settings/logo_{timestamp}_{logo_file.filename}"
        with open(loc, "wb+") as f: shutil.copyfileobj(logo_file.file, f)
        settings.logo_url = f"/{loc}"
    if bg_file and bg_file.filename:
        loc = f"uploads/settings/bg_{timestamp}_{bg_file.filename}"
        with open(loc, "wb+") as f: shutil.copyfileobj(bg_file.file, f)
        settings.bg_image_url = f"/{loc}"
    db.commit(); db.refresh(settings)
    return settings

@app.post("/api/auth/login", tags=["Auth"])
def login(req: schemas.LoginRequest, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == req.email).first()
    if not user or user.hashed_password != req.password: raise HTTPException(status_code=401, detail="อีเมลหรือรหัสผ่านไม่ถูกต้อง")
    return user

@app.post("/api/auth/reset-password-self-service", tags=["Auth"])
def reset_password_self(req: schemas.ResetPasswordSelfService, db: Session = Depends(get_db)):
    if req.new_password != req.confirm_new_password: raise HTTPException(status_code=400, detail="รหัสผ่านใหม่ไม่ตรงกัน")
    user = db.query(models.User).filter(models.User.email == req.email).first()
    if not user or user.hashed_password != req.old_password: raise HTTPException(status_code=400, detail="รหัสผ่านเดิมไม่ถูกต้อง")
    user.hashed_password = req.new_password
    db.commit()
    return {"message": "เปลี่ยนรหัสผ่านสำเร็จ"}

@app.get("/api/users", tags=["Users"])
def get_users(role: Optional[str] = None, search: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(models.User)
    if role and role.lower() != 'all': query = query.filter(models.User.system_role == role.lower())
    if search:
        search_param = f"%{search}%"
        query = query.filter(or_(models.User.full_name.ilike(search_param), models.User.email.ilike(search_param), models.User.student_id.ilike(search_param)))
    return query.all()

@app.put("/api/users/{user_id}/profile", tags=["Users"])
def update_user_profile(user_id: int, date_of_birth: Optional[str] = Form(None), profile_img: Optional[UploadFile] = File(None), delete_image: Optional[str] = Form("false"), db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user: raise HTTPException(status_code=404)
    if date_of_birth is not None and date_of_birth.strip() != "": user.date_of_birth = date_of_birth
    if str(delete_image).lower() == "true": user.profile_img_url = None
    if profile_img and profile_img.filename:
        loc = f"uploads/profiles/u{user_id}_{int(time.time())}_{profile_img.filename}"
        with open(loc, "wb+") as f: shutil.copyfileobj(profile_img.file, f)
        user.profile_img_url = f"/{loc}"
    db.commit(); db.refresh(user)
    return user

@app.put("/api/admin/update-role/{user_id}", tags=["Admin"])
def update_role(user_id: int, role: str, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    user.system_role = role.lower(); db.commit()
    return {"message": "Success"}

@app.post("/api/admin/users", tags=["Admin"])
def add_user_manual(req: schemas.ManualUserCreate, db: Session = Depends(get_db)):
    if db.query(models.User).filter(models.User.email == req.email).first(): raise HTTPException(status_code=400, detail="อีเมลนี้มีอยู่ในระบบแล้ว")
    roles = {"admin": models.SystemRole.ADMIN, "teacher": models.SystemRole.TEACHER, "ta": models.SystemRole.TA, "student": models.SystemRole.STUDENT}
    db.add(models.User(full_name=req.full_name.strip(), email=req.email.strip(), hashed_password=req.password, student_id=req.student_id, system_role=roles.get(req.role.lower(), models.SystemRole.STUDENT)))
    db.commit()
    return {"message": "Success"}

@app.delete("/api/admin/users/{user_id}", tags=["Admin"])
def delete_user(user_id: int, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if user.email == "admin@school.com": raise HTTPException(status_code=400, detail="ห้ามลบ Admin หลัก")
    db.query(models.CourseEnrollment).filter(models.CourseEnrollment.user_id == user_id).delete()
    db.query(models.AssignmentSubmission).filter(models.AssignmentSubmission.user_id == user_id).delete()
    db.delete(user); db.commit()
    return {"message": "Deleted"}

@app.post("/api/admin/bulk-import-users", tags=["Admin"])
async def bulk_import(file: UploadFile = File(...), db: Session = Depends(get_db)):
    try:
        content = await file.read()
        df = pd.read_csv(io.BytesIO(content), dtype=str) if file.filename.endswith('.csv') else pd.read_excel(io.BytesIO(content), dtype=str)
        df = df.fillna('')
        count = 0
        for _, row in df.iterrows():
            email = str(row.get('Email', '')).strip()
            if not email or db.query(models.User).filter(models.User.email == email).first(): continue
            role_str = str(row.get('บทบาท', 'student')).lower()
            sys_role = models.SystemRole.TEACHER if 'teacher' in role_str or 'อาจารย์' in role_str else models.SystemRole.TA if 'ta' in role_str or 'ผู้ช่วย' in role_str else models.SystemRole.ADMIN if 'admin' in role_str or 'แอดมิน' in role_str else models.SystemRole.STUDENT
            db.add(models.User(full_name=f"{row.get('ชื่อ','') } {row.get('นามสกุล','')}".strip(), email=email, student_id=str(row.get('รหัสประจำตัว', '')).split('.')[0], grade_level=str(row.get('ชั้น', '')), system_role=sys_role, hashed_password="AB123456"))
            count += 1
        db.commit()
        return {"message": f"นำเข้าสำเร็จ {count} รายการ"}
    except Exception as e: raise HTTPException(status_code=500, detail="รูปแบบไฟล์ไม่ถูกต้อง")

@app.get("/api/categories")
def get_categories(db: Session = Depends(get_db)): return db.query(models.Category).all()
@app.post("/api/categories")
def create_category(req: schemas.CategoryCreate, db: Session = Depends(get_db)):
    new_cat = models.Category(name=req.name, parent_id=req.parent_id)
    db.add(new_cat); db.commit(); db.refresh(new_cat); return new_cat
@app.delete("/api/categories/{cat_id}")
def delete_category(cat_id: int, db: Session = Depends(get_db)):
    cat = db.query(models.Category).filter(models.Category.id == cat_id).first()
    db.query(models.Course).filter(models.Course.category_id == cat_id).update({"category_id": None})
    db.query(models.Category).filter(models.Category.parent_id == cat_id).update({"parent_id": None})
    db.delete(cat); db.commit(); return {"message": "ลบหมวดหมู่สำเร็จ"}

@app.get("/api/courses", tags=["Courses"])
def get_courses(user_id: Optional[int] = None, db: Session = Depends(get_db)):
    if not user_id: return db.query(models.Course).filter(models.Course.is_public == True).all()
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user: return []
    if user.system_role == models.SystemRole.ADMIN: return db.query(models.Course).all()
    enrollments = db.query(models.CourseEnrollment.course_id).filter(models.CourseEnrollment.user_id == user_id).all()
    enrolled_course_ids = [e[0] for e in enrollments]
    return db.query(models.Course).filter(or_(models.Course.is_public == True, models.Course.id.in_(enrolled_course_ids))).all()

@app.get("/api/courses/{course_id}", tags=["Courses"])
def get_course(course_id: int, db: Session = Depends(get_db)):
    course = db.query(models.Course).filter(models.Course.id == course_id).first()
    if not course: raise HTTPException(status_code=404)
    return course

@app.post("/api/courses", tags=["Courses"])
def create_course(course_code: str = Form(...), title: str = Form(...), description: Optional[str] = Form(None), category_id: Optional[str] = Form(None), is_public: Optional[str] = Form("true"), creator_id: Optional[str] = Form(None), cover_image: Optional[UploadFile] = File(None), db: Session = Depends(get_db)):
    img_url = None
    if cover_image and cover_image.filename:
        loc = f"uploads/courses/{int(time.time())}_{cover_image.filename}"
        with open(loc, "wb+") as fo: shutil.copyfileobj(cover_image.file, fo)
        img_url = f"/{loc}"
    cat_id = int(category_id) if category_id and str(category_id).strip() != "" else None
    code = generate_join_code()
    while db.query(models.Course).filter(models.Course.join_code == code).first(): code = generate_join_code()
    
    new_course = models.Course(course_code=course_code, title=title, description=description, category_id=cat_id, is_public=str(is_public).lower()=="true", cover_img_url=img_url, join_code=code)
    db.add(new_course); db.commit(); db.refresh(new_course)
    if creator_id and str(creator_id).strip() != "":
        db.add(models.CourseEnrollment(course_id=new_course.id, user_id=int(creator_id), role=models.CourseRole.TEACHER))
        db.commit()
    return new_course

@app.post("/api/courses/join", tags=["Courses"])
def join_course(req: schemas.JoinCourseRequest, user_id: int = Query(...), db: Session = Depends(get_db)):
    course = db.query(models.Course).filter(models.Course.join_code == req.join_code.upper()).first()
    if not course: raise HTTPException(status_code=404, detail="ไม่พบรหัสห้องเรียนนี้")
    if db.query(models.CourseEnrollment).filter(models.CourseEnrollment.course_id == course.id, models.CourseEnrollment.user_id == user_id).first():
        raise HTTPException(status_code=400, detail="คุณอยู่ในห้องเรียนนี้อยู่แล้ว")
    db.add(models.CourseEnrollment(course_id=course.id, user_id=user_id, role=models.CourseRole.STUDENT))
    db.commit()
    return {"message": "เข้าร่วมคลาสสำเร็จ", "course_id": course.id}

@app.delete("/api/courses/{course_id}", tags=["Courses"])
def delete_course(course_id: int, db: Session = Depends(get_db)):
    course = db.query(models.Course).filter(models.Course.id == course_id).first()
    if not course: raise HTTPException(status_code=404)
    db.query(models.CourseEnrollment).filter(models.CourseEnrollment.course_id == course_id).delete()
    db.query(models.AttendanceSession).filter(models.AttendanceSession.course_id == course_id).delete()
    db.query(models.Assignment).filter(models.Assignment.course_id == course_id).delete()
    db.query(models.Lesson).filter(models.Lesson.course_id == course_id).delete()
    db.query(models.ChatMessage).filter(models.ChatMessage.course_id == course_id).delete()
    db.query(models.Quiz).filter(models.Quiz.course_id == course_id).delete()
    db.delete(course); db.commit()
    return {"message": "ลบรายวิชาสำเร็จ"}

@app.put("/api/courses/{course_id}/syllabus", tags=["Courses"])
def update_syllabus(course_id: int, req: schemas.SyllabusUpdate, db: Session = Depends(get_db)):
    course = db.query(models.Course).filter(models.Course.id == course_id).first()
    course.syllabus = req.syllabus
    db.commit(); return {"message": "อัปเดต Syllabus สำเร็จ"}

@app.post("/api/courses/{course_id}/members/manual", tags=["Members"])
def add_member_manual(course_id: int, req: schemas.EnrollmentCreate, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == req.email).first()
    if not user: raise HTTPException(status_code=404, detail="ไม่พบอีเมลนี้ในระบบ")
    if db.query(models.CourseEnrollment).filter(models.CourseEnrollment.course_id == course_id, models.CourseEnrollment.user_id == user.id).first(): raise HTTPException(status_code=400, detail="ผู้ใช้นี้อยู่ในรายวิชาแล้ว")
    db.add(models.CourseEnrollment(course_id=course_id, user_id=user.id, role=req.role)); db.commit()
    return {"message": "เพิ่มสมาชิกสำเร็จ"}

@app.post("/api/courses/{course_id}/enroll", tags=["Members"])
def enroll_user(course_id: int, req: schemas.EnrollmentCreate, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == req.email).first()
    if not user: raise HTTPException(status_code=404)
    db.add(models.CourseEnrollment(course_id=course_id, user_id=user.id, role=req.role)); db.commit()
    return {"message": "ลงทะเบียนสำเร็จ"}

@app.get("/api/courses/{course_id}/members", tags=["Members"])
def get_course_members(course_id: int, db: Session = Depends(get_db)):
    enrollments = db.query(models.CourseEnrollment).filter(models.CourseEnrollment.course_id == course_id).all()
    res = []
    for enr in enrollments:
        u = db.query(models.User).filter(models.User.id == enr.user_id).first()
        if u: res.append({ "id": enr.id, "user_id": u.id, "role": enr.role, "user_email": u.email, "user_name": u.full_name, "profile_img": u.profile_img_url })
    return res

@app.put("/api/courses/{course_id}/members/{user_id}/role", tags=["Members"])
def change_member_role(course_id: int, user_id: int, role: str = Query(...), db: Session = Depends(get_db)):
    enr = db.query(models.CourseEnrollment).filter(models.CourseEnrollment.course_id == course_id, models.CourseEnrollment.user_id == user_id).first()
    if not enr: raise HTTPException(status_code=404)
    enr.role = role
    db.commit()
    return {"message": "เปลี่ยนสถานะสำเร็จ"}

@app.get("/api/courses/{course_id}/student/{user_id}/details", tags=["Dashboard"])
def get_student_full_details(course_id: int, user_id: int, db: Session = Depends(get_db)):
    u = db.query(models.User).filter(models.User.id == user_id).first()
    enr = db.query(models.CourseEnrollment).filter(models.CourseEnrollment.course_id == course_id, models.CourseEnrollment.user_id == user_id).first()
    
    sessions = db.query(models.AttendanceSession).filter(models.AttendanceSession.course_id == course_id).all()
    attendance = []
    for s in sessions:
        rec = db.query(models.AttendanceRecord).filter(models.AttendanceRecord.session_id == s.id, models.AttendanceRecord.user_id == user_id).first()
        attendance.append({"date": s.created_at, "status": rec.status if rec else "ขาด", "check_in_time": rec.check_in_time if rec else None, "remark": rec.remark if rec else None})
        
    assigns = db.query(models.Assignment).filter(models.Assignment.course_id == course_id).all()
    assign_res = []
    for a in assigns:
        sub = db.query(models.AssignmentSubmission).filter(models.AssignmentSubmission.assignment_id == a.id, models.AssignmentSubmission.user_id == user_id).first()
        assign_res.append({"title": a.title, "score": sub.score if sub else None, "submitted": bool(sub)})
        
    quizzes = db.query(models.Quiz).filter(models.Quiz.course_id == course_id).all()
    quiz_res = []
    for q in quizzes:
        sub = db.query(models.QuizSubmission).filter(models.QuizSubmission.quiz_id == q.id, models.QuizSubmission.user_id == user_id).first()
        total_q = db.query(models.QuizQuestion).filter(models.QuizQuestion.quiz_id == q.id).count()
        quiz_res.append({"title": q.title, "is_pretest": q.is_pretest, "score": sub.score if sub else None, "total": total_q})
        
    return {
        "profile": {"full_name": u.full_name, "email": u.email, "student_id": u.student_id, "profile_img": u.profile_img_url, "role": enr.role if enr else "None"},
        "attendance": attendance,
        "assignments": assign_res,
        "quizzes": quiz_res
    }

@app.get("/api/courses/{course_id}/chat", tags=["Chat"])
def get_chat(course_id: int, db: Session = Depends(get_db)):
    chats = db.query(models.ChatMessage).filter(models.ChatMessage.course_id == course_id).order_by(models.ChatMessage.created_at.asc()).all()
    res = []
    for c in chats:
        u = db.query(models.User).filter(models.User.id == c.user_id).first()
        res.append({ "id": c.id, "message": c.message, "image_url": c.image_url, "created_at": c.created_at, "user_name": u.full_name if u else "Unknown", "user_role": u.system_role if u else "student", "profile_img_url": u.profile_img_url if u else None })
    return res

@app.post("/api/courses/{course_id}/chat", tags=["Chat"])
def post_chat(course_id: int, user_id: str = Form(...), message: Optional[str] = Form(None), image: Optional[UploadFile] = File(None), db: Session = Depends(get_db)):
    img_url = None
    if image and image.filename:
        loc = f"uploads/chat/{int(time.time())}_{image.filename}"
        with open(loc, "wb+") as f: shutil.copyfileobj(image.file, f)
        img_url = f"/{loc}"
    msg = models.ChatMessage(course_id=course_id, user_id=int(user_id), message=message, image_url=img_url)
    db.add(msg); db.commit()
    return {"message": "ส่งข้อความสำเร็จ"}

@app.get("/api/courses/{course_id}/lessons", tags=["Lessons"])
def get_lessons(course_id: int, db: Session = Depends(get_db)):
    return db.query(models.Lesson).filter(models.Lesson.course_id == course_id).order_by(models.Lesson.order_num).all()

@app.post("/api/courses/{course_id}/lessons", tags=["Lessons"])
def create_lesson(course_id: int, title: str = Form(...), content: Optional[str] = Form(None), video_file: Optional[UploadFile] = File(None), file: Optional[UploadFile] = File(None), db: Session = Depends(get_db)):
    vid_url = doc_url = None
    if video_file and video_file.filename:
        loc = f"uploads/lessons/vid_{int(time.time())}_{video_file.filename}"
        with open(loc, "wb+") as f: shutil.copyfileobj(video_file.file, f)
        vid_url = f"/{loc}"
    if file and file.filename:
        loc = f"uploads/lessons/doc_{int(time.time())}_{file.filename}"
        with open(loc, "wb+") as f: shutil.copyfileobj(file.file, f)
        doc_url = f"/{loc}"
    lesson = models.Lesson(course_id=course_id, title=title, content=content, video_url=vid_url, file_url=doc_url)
    db.add(lesson); db.commit()
    return {"message": "เพิ่มบทเรียนสำเร็จ"}

@app.put("/api/courses/{course_id}/lessons/{lesson_id}", tags=["Lessons"])
def update_lesson(course_id: int, lesson_id: int, title: Optional[str] = Form(None), content: Optional[str] = Form(None), db: Session = Depends(get_db)):
    lesson = db.query(models.Lesson).filter(models.Lesson.id == lesson_id, models.Lesson.course_id == course_id).first()
    if title: lesson.title = title
    if content is not None: lesson.content = content
    db.commit()
    return {"message": "แก้ไขบทเรียนสำเร็จ"}

@app.delete("/api/courses/{course_id}/lessons/{lesson_id}", tags=["Lessons"])
def delete_lesson(course_id: int, lesson_id: int, db: Session = Depends(get_db)):
    db.query(models.Lesson).filter(models.Lesson.id == lesson_id, models.Lesson.course_id == course_id).delete()
    db.query(models.Quiz).filter(models.Quiz.lesson_id == lesson_id).update({"lesson_id": None})
    db.commit()
    return {"message": "ลบบทเรียนสำเร็จ"}

# ===================== ASSIGNMENTS (รองรับหลายไฟล์) =====================

@app.get("/api/courses/{course_id}/assignments", tags=["Assignments"])
def get_assignments(course_id: int, db: Session = Depends(get_db)):
    return db.query(models.Assignment).filter(models.Assignment.course_id == course_id).order_by(models.Assignment.due_date.asc()).all()

@app.post("/api/courses/{course_id}/assignments", tags=["Assignments"])
async def create_assignment(
    course_id: int, 
    title: str = Form(...), 
    description: Optional[str] = Form(None), 
    due_date: str = Form(...), 
    files: List[UploadFile] = File(None), 
    db: Session = Depends(get_db)
):
    urls = []
    if files:
        for file in files:
            if file.filename:
                loc = f"uploads/submissions/task_{int(time.time())}_{file.filename}"
                with open(loc, "wb+") as f: shutil.copyfileobj(file.file, f)
                urls.append(f"/{loc}")
    
    parsed_date = datetime.strptime(due_date, "%Y-%m-%dT%H:%M")
    task = models.Assignment(
        course_id=course_id, title=title, description=description, 
        due_date=parsed_date, file_urls=json.dumps(urls) if urls else None
    )
    db.add(task); db.commit()
    return {"message": "สร้างการบ้านสำเร็จ"}

@app.delete("/api/courses/{course_id}/assignments/{assignment_id}", tags=["Assignments"])
def delete_assignment(course_id: int, assignment_id: int, db: Session = Depends(get_db)):
    db.query(models.SubmissionHistory).filter(models.SubmissionHistory.submission_id.in_(
        db.query(models.AssignmentSubmission.id).filter(models.AssignmentSubmission.assignment_id == assignment_id)
    )).delete(synchronize_session=False)
    db.query(models.AssignmentSubmission).filter(models.AssignmentSubmission.assignment_id == assignment_id).delete()
    db.query(models.Assignment).filter(models.Assignment.id == assignment_id, models.Assignment.course_id == course_id).delete()
    db.commit()
    return {"message": "ลบการบ้านสำเร็จ"}

@app.get("/api/assignments/{assignment_id}/submissions/{user_id}", tags=["Assignments"])
def get_submission(assignment_id: int, user_id: int, db: Session = Depends(get_db)):
    return db.query(models.AssignmentSubmission).filter(models.AssignmentSubmission.assignment_id == assignment_id, models.AssignmentSubmission.user_id == user_id).first()

@app.post("/api/assignments/{assignment_id}/submit", tags=["Assignments"])
async def submit_assignment(
    assignment_id: int, 
    user_id: str = Form(...), 
    files: List[UploadFile] = File(None), 
    student_comment: Optional[str] = Form(None),
    db: Session = Depends(get_db)
):
    assignment = db.query(models.Assignment).filter(models.Assignment.id == assignment_id).first()
    if not assignment: raise HTTPException(status_code=404, detail="ไม่พบการบ้าน")
    
    urls = []
    if files:
        for file in files:
            if file.filename:
                loc = f"uploads/submissions/ans_{int(time.time())}_{file.filename}"
                with open(loc, "wb+") as f_out: shutil.copyfileobj(file.file, f_out)
                urls.append(f"/{loc}")

    now = datetime.now()
    is_late = now > assignment.due_date
    sub = db.query(models.AssignmentSubmission).filter(models.AssignmentSubmission.assignment_id == assignment_id, models.AssignmentSubmission.user_id == int(user_id)).first()
    
    if sub:
        # บันทึกประวัติเก่าลง SubmissionHistory
        history = models.SubmissionHistory(
            submission_id=sub.id,
            student_comment=sub.student_comment,
            file_urls=sub.file_urls,
            is_late=sub.is_late,
            submitted_at=sub.submitted_at
        )
        db.add(history)
        # อัปเดตข้อมูลใหม่
        if urls: sub.file_urls = json.dumps(urls)
        if student_comment is not None: sub.student_comment = student_comment
        sub.submitted_at = now
        sub.is_late = is_late
    else:
        new_sub = models.AssignmentSubmission(
            assignment_id=assignment_id, user_id=int(user_id), 
            file_urls=json.dumps(urls) if urls else None, 
            student_comment=student_comment,
            is_late=is_late,
            submitted_at=now
        )
        db.add(new_sub)
        
    db.commit()
    return {"message": "ส่งงานสำเร็จ"}

@app.get("/api/assignments/{assignment_id}/dashboard", tags=["Assignments"])
def get_assignment_dashboard(assignment_id: int, db: Session = Depends(get_db)):
    assignment = db.query(models.Assignment).filter(models.Assignment.id == assignment_id).first()
    enrollments = db.query(models.CourseEnrollment).filter(models.CourseEnrollment.course_id == assignment.course_id, models.CourseEnrollment.role == models.CourseRole.STUDENT).all()
    results = []
    for e in enrollments:
        u = db.query(models.User).filter(models.User.id == e.user_id).first()
        sub = db.query(models.AssignmentSubmission).filter(models.AssignmentSubmission.assignment_id == assignment_id, models.AssignmentSubmission.user_id == u.id).first()
        
        histories = []
        if sub:
            h_recs = db.query(models.SubmissionHistory).filter(models.SubmissionHistory.submission_id == sub.id).order_by(models.SubmissionHistory.submitted_at.desc()).all()
            for h in h_recs:
                histories.append({"id": h.id, "file_urls": h.file_urls, "student_comment": h.student_comment, "is_late": h.is_late, "submitted_at": h.submitted_at})
                
        results.append({ "user_id": u.id, "student_id": u.student_id, "full_name": u.full_name, "submission": sub, "histories": histories })
        
    return {"assignment": assignment, "students": results}

@app.put("/api/assignments/submissions/{sub_id}/grade", tags=["Assignments"])
def grade_assignment(sub_id: int, req: schemas.GradeSubmission, db: Session = Depends(get_db)):
    sub = db.query(models.AssignmentSubmission).filter(models.AssignmentSubmission.id == sub_id).first()
    sub.score = req.score
    if req.comment is not None:
        sub.teacher_comment = req.comment
    db.commit()
    return {"message": "บันทึกคะแนนและคอมเมนต์สำเร็จ"}

# ===================== QUIZZES =====================

@app.get("/api/courses/{course_id}/quizzes", tags=["Quizzes"])
def get_quizzes(course_id: int, db: Session = Depends(get_db)):
    quizzes = db.query(models.Quiz).filter(models.Quiz.course_id == course_id).order_by(models.Quiz.is_pretest.desc(), models.Quiz.created_at.asc()).all()
    result = []
    for q in quizzes:
        questions = db.query(models.QuizQuestion).filter(models.QuizQuestion.quiz_id == q.id).all()
        result.append({
            "id": q.id, "title": q.title, "description": q.description, "is_pretest": q.is_pretest,
            "lesson_id": q.lesson_id, "start_time": q.start_time, "end_time": q.end_time, "questions": questions
        })
    return result

@app.post("/api/courses/{course_id}/quizzes/create-with-files", tags=["Quizzes"])
async def create_quiz_with_files(
    course_id: int,
    data: str = Form(...),
    files: List[UploadFile] = File(None),
    db: Session = Depends(get_db)
):
    try:
        quiz_data = json.loads(data)
        st = datetime.strptime(quiz_data.get('start'), "%Y-%m-%dT%H:%M") if quiz_data.get('start') else None
        et = datetime.strptime(quiz_data.get('end'), "%Y-%m-%dT%H:%M") if quiz_data.get('end') else None
        
        quiz = models.Quiz(course_id=course_id, title=quiz_data.get('title'), description=quiz_data.get('desc'), is_pretest=quiz_data.get('is_pretest', False), lesson_id=quiz_data.get('lesson_id'), start_time=st, end_time=et)
        db.add(quiz); db.commit(); db.refresh(quiz)
        
        file_index = 0
        for q in quiz_data.get('questions', []):
            img_url = None
            if q.get('has_file') and files and file_index < len(files):
                f = files[file_index]
                loc = f"uploads/quizzes/q_{int(time.time())}_{f.filename}"
                with open(loc, "wb+") as out: shutil.copyfileobj(f.file, out)
                img_url = f"/{loc}"
                file_index += 1
                
            db.add(models.QuizQuestion(
                quiz_id=quiz.id, question_text=q.get('question_text'), q_type=q.get('q_type'),
                choice_a=q.get('choice_a'), choice_b=q.get('choice_b'), choice_c=q.get('choice_c'), choice_d=q.get('choice_d'),
                correct_answer=q.get('correct_answer'), image_url=img_url
            ))
        db.commit()
        return {"message": "สร้างแบบทดสอบสำเร็จ"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.delete("/api/courses/{course_id}/quizzes/{quiz_id}", tags=["Quizzes"])
def delete_quiz(course_id: int, quiz_id: int, db: Session = Depends(get_db)):
    db.query(models.QuizSubmission).filter(models.QuizSubmission.quiz_id == quiz_id).delete()
    db.query(models.QuizQuestion).filter(models.QuizQuestion.quiz_id == quiz_id).delete()
    db.query(models.Quiz).filter(models.Quiz.id == quiz_id, models.Quiz.course_id == course_id).delete()
    db.commit()
    return {"message": "ลบแบบทดสอบสำเร็จ"}

@app.post("/api/quizzes/{quiz_id}/submit-with-files", tags=["Quizzes"])
async def submit_quiz_with_files(
    quiz_id: int,
    user_id: int = Form(...),
    score: int = Form(...),
    total_questions: int = Form(...),
    answers_json: str = Form(...),
    file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db)
):
    sub = db.query(models.QuizSubmission).filter(models.QuizSubmission.quiz_id == quiz_id, models.QuizSubmission.user_id == user_id).first()
    if sub: raise HTTPException(status_code=400, detail="คุณได้ทำแบบทดสอบนี้ไปแล้ว")
    
    f_url = None
    if file and file.filename:
        loc = f"uploads/submissions/quiz_{int(time.time())}_{file.filename}"
        with open(loc, "wb+") as f_out: shutil.copyfileobj(file.file, f_out)
        f_url = f"/{loc}"
        
    db.add(models.QuizSubmission(quiz_id=quiz_id, user_id=user_id, score=score, total_questions=total_questions, student_answers_json=answers_json, file_url=f_url))
    db.commit()
    return {"message": "ส่งคำตอบสำเร็จ"}

@app.put("/api/quizzes/submissions/{sub_id}/grade", tags=["Quizzes"])
def grade_quiz_manual(sub_id: int, req: schemas.GradeSubmission, db: Session = Depends(get_db)):
    sub = db.query(models.QuizSubmission).filter(models.QuizSubmission.id == sub_id).first()
    sub.score = req.score
    db.commit()
    return {"message": "อัปเดตคะแนนควิซสำเร็จ"}

@app.get("/api/quizzes/{quiz_id}/submission/{user_id}", tags=["Quizzes"])
def get_quiz_submission(quiz_id: int, user_id: int, db: Session = Depends(get_db)):
    return db.query(models.QuizSubmission).filter(models.QuizSubmission.quiz_id == quiz_id, models.QuizSubmission.user_id == user_id).first()

@app.get("/api/quizzes/{quiz_id}/dashboard", tags=["Quizzes"])
def get_quiz_dashboard(quiz_id: int, db: Session = Depends(get_db)):
    quiz = db.query(models.Quiz).filter(models.Quiz.id == quiz_id).first()
    enrollments = db.query(models.CourseEnrollment).filter(models.CourseEnrollment.course_id == quiz.course_id, models.CourseEnrollment.role == models.CourseRole.STUDENT).all()
    results = []
    for e in enrollments:
        u = db.query(models.User).filter(models.User.id == e.user_id).first()
        sub = db.query(models.QuizSubmission).filter(models.QuizSubmission.quiz_id == quiz_id, models.QuizSubmission.user_id == u.id).first()
        results.append({ "user_id": u.id, "student_id": u.student_id, "full_name": u.full_name, "submission": sub })
    return {"quiz": quiz, "students": results}

@app.get("/api/courses/{course_id}/student-dashboard/{user_id}")
def get_student_dashboard_data(course_id: int, user_id: int, db: Session = Depends(get_db)):
    assignments = db.query(models.Assignment).filter(models.Assignment.course_id == course_id).all()
    assign_data = []
    for a in assignments:
        sub = db.query(models.AssignmentSubmission).filter(models.AssignmentSubmission.assignment_id == a.id, models.AssignmentSubmission.user_id == user_id).first()
        assign_data.append({"title": a.title, "score": sub.score if sub else None, "submitted": bool(sub), "comment": sub.teacher_comment if sub else None, "is_late": sub.is_late if sub else False})
    
    quizzes = db.query(models.Quiz).filter(models.Quiz.course_id == course_id).all()
    quiz_data = []
    for q in quizzes:
        sub = db.query(models.QuizSubmission).filter(models.QuizSubmission.quiz_id == q.id, models.QuizSubmission.user_id == user_id).first()
        total_q = db.query(models.QuizQuestion).filter(models.QuizQuestion.quiz_id == q.id).count()
        quiz_data.append({"title": q.title, "is_pretest": q.is_pretest, "total": total_q, "score": sub.score if sub else None})
    
    return {"assignments": assign_data, "quizzes": quiz_data}

@app.post("/api/courses/{course_id}/attendance/start")
def start_attendance(course_id: int, db: Session = Depends(get_db)):
    try:
        active_sessions = db.query(models.AttendanceSession).filter(models.AttendanceSession.course_id == course_id, models.AttendanceSession.is_active == True).all()
        for s in active_sessions: s.is_active = False
        db.commit()
        while True:
            new_code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=5))
            if not db.query(models.AttendanceSession).filter(models.AttendanceSession.code == new_code).first(): break
        session = models.AttendanceSession(course_id=course_id, code=new_code)
        db.add(session); db.commit(); db.refresh(session)
        return {"session_id": session.id, "code": session.code}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/courses/{course_id}/attendance/stop")
def stop_attendance(course_id: int, db: Session = Depends(get_db)):
    db.query(models.AttendanceSession).filter(models.AttendanceSession.course_id == course_id, models.AttendanceSession.is_active == True).update({"is_active": False})
    db.commit(); return {"message": "ปิดระบบเช็คชื่อเรียบร้อย"}

@app.get("/api/courses/{course_id}/attendance/current")
def get_current_attendance(course_id: int, db: Session = Depends(get_db)):
    session = db.query(models.AttendanceSession).filter(models.AttendanceSession.course_id == course_id, models.AttendanceSession.is_active == True).first()
    if not session: return None
    return {"session_id": session.id, "code": session.code, "created_at": session.created_at}

@app.post("/api/courses/{course_id}/attendance/submit")
def submit_attendance(course_id: int, req: schemas.AttendanceSubmit, db: Session = Depends(get_db)):
    session = db.query(models.AttendanceSession).filter(models.AttendanceSession.course_id == course_id, models.AttendanceSession.is_active == True).first()
    if not session: raise HTTPException(status_code=400, detail="ไม่มีระบบเช็คชื่อที่เปิดรับอยู่ในขณะนี้")
    if session.code.upper() != req.code.upper(): raise HTTPException(status_code=400, detail="รหัสเช็คชื่อไม่ถูกต้อง")
    exists = db.query(models.AttendanceRecord).filter(models.AttendanceRecord.session_id == session.id, models.AttendanceRecord.user_id == req.user_id).first()
    if exists: raise HTTPException(status_code=400, detail="คุณได้เช็คชื่อไปแล้ว")
    record = models.AttendanceRecord(session_id=session.id, user_id=req.user_id, status="ตรงเวลา")
    db.add(record); db.commit(); return {"message": "เช็คชื่อสำเร็จ"}

@app.get("/api/courses/{course_id}/attendance/history/{user_id}")
def get_student_history(course_id: int, user_id: int, db: Session = Depends(get_db)):
    sessions = db.query(models.AttendanceSession).filter(models.AttendanceSession.course_id == course_id).order_by(models.AttendanceSession.created_at.desc()).all()
    history = []
    for s in sessions:
        record = db.query(models.AttendanceRecord).filter(models.AttendanceRecord.session_id == s.id, models.AttendanceRecord.user_id == user_id).first()
        history.append({"session_date": s.created_at, "status": record.status if record else "ขาด", "remark": record.remark if record else "-", "check_in_time": record.check_in_time if record else None})
    return history

@app.get("/api/courses/{course_id}/attendance/records")
def get_teacher_records(course_id: int, db: Session = Depends(get_db)):
    session = db.query(models.AttendanceSession).filter(models.AttendanceSession.course_id == course_id).order_by(models.AttendanceSession.created_at.desc()).first()
    if not session: return []
    enrollments = db.query(models.CourseEnrollment).filter(models.CourseEnrollment.course_id == course_id, models.CourseEnrollment.role == models.CourseRole.STUDENT).all()
    results = []
    for e in enrollments:
        u = db.query(models.User).filter(models.User.id == e.user_id).first()
        record = db.query(models.AttendanceRecord).filter(models.AttendanceRecord.session_id == session.id, models.AttendanceRecord.user_id == u.id).first()
        results.append({"user_id": u.id, "student_id": u.student_id, "full_name": u.full_name, "status": record.status if record else "ขาด", "remark": record.remark if record else ""})
    return {"session_date": session.created_at, "is_active": session.is_active, "records": results}

@app.put("/api/courses/{course_id}/attendance/records/{user_id}")
def update_student_record(course_id: int, user_id: int, req: schemas.AttendanceUpdate, db: Session = Depends(get_db)):
    session = db.query(models.AttendanceSession).filter(models.AttendanceSession.course_id == course_id).order_by(models.AttendanceSession.created_at.desc()).first()
    if not session: raise HTTPException(status_code=400, detail="ยังไม่มีการเปิดเช็คชื่อ")
    record = db.query(models.AttendanceRecord).filter(models.AttendanceRecord.session_id == session.id, models.AttendanceRecord.user_id == user_id).first()
    if record:
        record.status = req.status; record.remark = req.remark
    else:
        db.add(models.AttendanceRecord(session_id=session.id, user_id=user_id, status=req.status, remark=req.remark))
    db.commit(); return {"message": "อัปเดตข้อมูลสำเร็จ"}
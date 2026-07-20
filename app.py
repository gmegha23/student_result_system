from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os

# Initialize extensions
db = SQLAlchemy()
login_manager = LoginManager()

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here-change-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///student_results.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Initialize extensions with app
db.init_app(app)
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message_category = 'info'

# Models (same as before)
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128))
    role = db.Column(db.String(20), nullable=False, default='student')
    is_approved = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    student_profile = db.relationship('Student', backref='user', uselist=False)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def get_id(self):
        return str(self.id)
    
    @property
    def is_authenticated(self):
        return True
    
    @property
    def is_active(self):
        return True
    
    @property
    def is_anonymous(self):
        return False

class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.String(20), unique=True, nullable=False)
    full_name = db.Column(db.String(100), nullable=False)
    class_name = db.Column(db.String(50), nullable=False)
    date_of_birth = db.Column(db.Date)
    phone = db.Column(db.String(15))
    address = db.Column(db.Text)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    
    results = db.relationship('Result', backref='student', lazy=True)

class Subject(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    subject_code = db.Column(db.String(20), unique=True, nullable=False)
    subject_name = db.Column(db.String(100), nullable=False)
    credit_hours = db.Column(db.Integer, nullable=False)
    description = db.Column(db.Text)
    
    results = db.relationship('Result', backref='subject', lazy=True)

class Result(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey('subject.id'), nullable=False)
    marks = db.Column(db.Float, nullable=False)
    grade = db.Column(db.String(5))
    semester = db.Column(db.String(20), nullable=False)
    academic_year = db.Column(db.String(20), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def calculate_grade(self):
        if self.marks >= 90:
            return 'A+'
        elif self.marks >= 80:
            return 'A'
        elif self.marks >= 70:
            return 'B'
        elif self.marks >= 60:
            return 'C'
        elif self.marks >= 50:
            return 'D'
        else:
            return 'F'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Routes
@app.route('/')
def index():
    if current_user.is_authenticated:
        if current_user.role == 'admin':
            return redirect(url_for('admin_dashboard'))
        else:
            return redirect(url_for('student_dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            if user.role == 'student' and not user.is_approved:
                flash('Your account is pending approval from administrator.', 'warning')
                return render_template('login.html')
            
            login_user(user)
            flash('Login successful!', 'success')
            return redirect(url_for('index'))
        else:
            flash('Invalid username or password', 'danger')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        full_name = request.form.get('full_name')
        student_id = request.form.get('student_id')
        class_name = request.form.get('class_name')
        
        if password != confirm_password:
            flash('Passwords do not match!', 'danger')
            return render_template('register.html')
        
        if User.query.filter_by(username=username).first():
            flash('Username already exists!', 'danger')
            return render_template('register.html')
        
        if User.query.filter_by(email=email).first():
            flash('Email already exists!', 'danger')
            return render_template('register.html')
        
        if Student.query.filter_by(student_id=student_id).first():
            flash('Student ID already exists!', 'danger')
            return render_template('register.html')
        
        user = User(
            username=username,
            email=email,
            role='student',
            is_approved=False
        )
        user.set_password(password)
        
        db.session.add(user)
        db.session.commit()
        
        student = Student(
            student_id=student_id,
            full_name=full_name,
            class_name=class_name,
            user_id=user.id
        )
        
        db.session.add(student)
        db.session.commit()
        
        flash('Registration successful! Please wait for admin approval.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

@app.route('/admin/dashboard')
@login_required
def admin_dashboard():
    if current_user.role not in ['admin', 'teacher']:
        flash('Access denied!', 'danger')
        return redirect(url_for('student_dashboard'))
    
    total_students = Student.query.count()
    total_subjects = Subject.query.count()
    total_results = Result.query.count()
    pending_approvals = User.query.filter_by(role='student', is_approved=False).count()
    
    return render_template('admin_dashboard.html', 
                         total_students=total_students,
                         total_subjects=total_subjects,
                         total_results=total_results,
                         pending_approvals=pending_approvals)

@app.route('/student/dashboard')
@login_required
def student_dashboard():
    if current_user.role not in ['student']:
        flash('Access denied!', 'danger')
        return redirect(url_for('admin_dashboard'))
    
    student = Student.query.filter_by(user_id=current_user.id).first()
    if not student:
        flash('Student profile not found!', 'danger')
        return redirect(url_for('logout'))
    
    results = Result.query.filter_by(student_id=student.id).all()
    return render_template('student_dashboard.html', student=student, results=results)

# MISSING ROUTES - ADD THESE
@app.route('/admin/students')
@login_required
def manage_students():
    if current_user.role not in ['admin', 'teacher']:
        flash('Access denied!', 'danger')
        return redirect(url_for('student_dashboard'))
    
    students = Student.query.all()
    return render_template('manage_students.html', students=students)

@app.route('/admin/pending-approvals')
@login_required
def pending_approvals():
    if current_user.role not in ['admin', 'teacher']:
        flash('Access denied!', 'danger')
        return redirect(url_for('student_dashboard'))
    
    pending_students = User.query.filter_by(role='student', is_approved=False).all()
    return render_template('pending_approvals.html', pending_students=pending_students)

@app.route('/admin/approve-student/<int:user_id>')
@login_required
def approve_student(user_id):
    if current_user.role not in ['admin', 'teacher']:
        flash('Access denied!', 'danger')
        return redirect(url_for('student_dashboard'))
    
    user = User.query.get_or_404(user_id)
    if user.role != 'student':
        flash('Invalid user!', 'danger')
        return redirect(url_for('pending_approvals'))
    
    user.is_approved = True
    db.session.commit()
    flash(f'Student {user.username} has been approved!', 'success')
    return redirect(url_for('pending_approvals'))

@app.route('/admin/reject-student/<int:user_id>')
@login_required
def reject_student(user_id):
    if current_user.role not in ['admin', 'teacher']:
        flash('Access denied!', 'danger')
        return redirect(url_for('student_dashboard'))
    
    user = User.query.get_or_404(user_id)
    if user.role != 'student':
        flash('Invalid user!', 'danger')
        return redirect(url_for('pending_approvals'))
    
    # Delete associated student record and user
    student = Student.query.filter_by(user_id=user_id).first()
    if student:
        db.session.delete(student)
    db.session.delete(user)
    db.session.commit()
    
    flash('Student registration has been rejected and removed!', 'success')
    return redirect(url_for('pending_approvals'))

@app.route('/admin/upload-marks', methods=['GET', 'POST'])
@login_required
def upload_marks():
    if current_user.role not in ['admin', 'teacher']:
        flash('Access denied!', 'danger')
        return redirect(url_for('student_dashboard'))
    
    if request.method == 'POST':
        student_id = request.form.get('student_id')
        subject_id = request.form.get('subject_id')
        marks = float(request.form.get('marks'))
        semester = request.form.get('semester')
        academic_year = request.form.get('academic_year')
        
        result = Result(
            student_id=student_id,
            subject_id=subject_id,
            marks=marks,
            semester=semester,
            academic_year=academic_year
        )
        result.grade = result.calculate_grade()
        
        db.session.add(result)
        db.session.commit()
        flash('Marks uploaded successfully!', 'success')
        return redirect(url_for('upload_marks'))
    
    students = Student.query.all()
    subjects = Subject.query.all()
    return render_template('upload_marks.html', students=students, subjects=subjects)

@app.route('/student/results')
@login_required
def view_results():
    if current_user.role not in ['student']:
        flash('Access denied!', 'danger')
        return redirect(url_for('admin_dashboard'))
    
    student = Student.query.filter_by(user_id=current_user.id).first()
    if not student:
        flash('Student profile not found!', 'danger')
        return redirect(url_for('logout'))
    
    semester = request.args.get('semester', '')
    academic_year = request.args.get('academic_year', '')
    
    query = Result.query.filter_by(student_id=student.id)
    
    if semester:
        query = query.filter_by(semester=semester)
    if academic_year:
        query = query.filter_by(academic_year=academic_year)
    
    results = query.all()
    
    # Get unique semesters and academic years for filter
    semesters = db.session.query(Result.semester).filter_by(student_id=student.id).distinct().all()
    academic_years = db.session.query(Result.academic_year).filter_by(student_id=student.id).distinct().all()
    
    return render_template('view_results.html', 
                         student=student, 
                         results=results,
                         semesters=[s[0] for s in semesters],
                         academic_years=[ay[0] for ay in academic_years])

# API Routes
@app.route('/api/student/<int:student_id>/results')
@login_required
def get_student_results(student_id):
    if current_user.role not in ['admin', 'teacher']:
        return jsonify({'error': 'Access denied'}), 403
    
    results = Result.query.filter_by(student_id=student_id).all()
    result_data = []
    for result in results:
        result_data.append({
            'subject': result.subject.subject_name,
            'marks': result.marks,
            'grade': result.grade,
            'semester': result.semester,
            'academic_year': result.academic_year
        })
    
    return jsonify(result_data)

def init_db():
    with app.app_context():
        # Create tables if they don't exist (do not drop existing data)
        db.create_all()
        print("Database tables created if not existing.")

def create_demo_data():
    with app.app_context():
        # Check if demo data already exists
        if User.query.filter_by(username='admin').first():
            print("Demo data already exists.")
            return

        # Create admin
        admin = User(username='admin', email='admin@school.com', role='admin', is_approved=True)
        admin.set_password('admin123')
        db.session.add(admin)

        # Create teacher (commented out as per user request)
        # teacher = User(username='teacher', email='teacher@school.com', role='teacher', is_approved=True)
        # teacher.set_password('teacher123')
        # db.session.add(teacher)

        # Create subjects
        subjects_data = [
            {'code': 'MATH101', 'name': 'Mathematics', 'credits': 4},
            {'code': 'SCI101', 'name': 'Science', 'credits': 4},
            {'code': 'ENG101', 'name': 'English', 'credits': 3},
            {'code': 'PHY101', 'name': 'Physics', 'credits': 4},
            {'code': 'CHEM101', 'name': 'Chemistry', 'credits': 4},
        ]

        for sub_data in subjects_data:
            subject = Subject(
                subject_code=sub_data['code'],
                subject_name=sub_data['name'],
                credit_hours=sub_data['credits']
            )
            db.session.add(subject)

        db.session.commit()
        print("Demo data created!")

if __name__ == '__main__':
    # Always initialize database on startup
    print("Starting Student Result Management System...")
    init_db()
    create_demo_data()
    print("Demo accounts:")
    print("Admin: admin / admin123")
    print("Open http://127.0.0.1:5000 in your browser")
    app.run(debug=True, host='127.0.0.1', port=5000)

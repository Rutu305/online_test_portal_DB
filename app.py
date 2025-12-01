from flask import Flask, render_template, request, redirect, url_for, session, jsonify
from flask_mysqldb import MySQL
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
from functools import wraps
import os

app = Flask(__name__)
app.secret_key = "my_secret_key"

# Session configuration to persist login
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=7)

# MySQL configurations
app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = 'rutuja@12345'
app.config['MYSQL_DB'] = 'online_test_portal'
app.config['MYSQL_CURSORCLASS'] = 'DictCursor'

mysql = MySQL(app)

# ------------------------------------------
# Initialize DB & Tables (runs on first request)
# ------------------------------------------
def init_db():
    """Initialize database tables if they don't exist"""
    try:
        cur = mysql.connection.cursor()
        
        # Create tables if they don't exist
        cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INT AUTO_INCREMENT PRIMARY KEY,
            username VARCHAR(50) UNIQUE NOT NULL,
            email VARCHAR(100) UNIQUE NOT NULL,
            password VARCHAR(255) NOT NULL,
            role ENUM('admin','student') NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)
        
        cur.execute("""
        CREATE TABLE IF NOT EXISTS tests (
            id INT AUTO_INCREMENT PRIMARY KEY,
            title VARCHAR(200) NOT NULL,
            description TEXT,
            duration INT NOT NULL,
            total_marks INT NOT NULL,
            created_by INT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE CASCADE
        )
        """)
        
        cur.execute("""
        CREATE TABLE IF NOT EXISTS questions (
            id INT AUTO_INCREMENT PRIMARY KEY,
            test_id INT NOT NULL,
            question_text TEXT NOT NULL,
            option_a VARCHAR(500) NOT NULL,
            option_b VARCHAR(500) NOT NULL,
            option_c VARCHAR(500) NOT NULL,
            option_d VARCHAR(500) NOT NULL,
            correct_answer ENUM('A','B','C','D') NOT NULL,
            marks INT NOT NULL,
            FOREIGN KEY (test_id) REFERENCES tests(id) ON DELETE CASCADE
        )
        """)
        
        cur.execute("""
        CREATE TABLE IF NOT EXISTS test_attempts (
            id INT AUTO_INCREMENT PRIMARY KEY,
            test_id INT NOT NULL,
            student_id INT NOT NULL,
            start_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            end_time TIMESTAMP NULL,
            score INT DEFAULT 0,
            total_marks INT NOT NULL,
            status ENUM('in_progress','completed') DEFAULT 'in_progress',
            FOREIGN KEY (test_id) REFERENCES tests(id) ON DELETE CASCADE,
            FOREIGN KEY (student_id) REFERENCES users(id) ON DELETE CASCADE
        )
        """)
        
        cur.execute("""
        CREATE TABLE IF NOT EXISTS student_answers (
            id INT AUTO_INCREMENT PRIMARY KEY,
            attempt_id INT NOT NULL,
            question_id INT NOT NULL,
            selected_answer ENUM('A','B','C','D') NOT NULL,
            is_correct BOOLEAN DEFAULT FALSE,
            FOREIGN KEY (attempt_id) REFERENCES test_attempts(id) ON DELETE CASCADE,
            FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE
        )
        """)
        
        mysql.connection.commit()
        cur.close()
        print("All tables checked/created successfully.")
    except Exception as e:
        print(f"Database initialization error: {e}")

@app.before_request
def before_first_request():
    """Run initialization before first request"""
    if not hasattr(app, 'db_initialized'):
        init_db()
        app.db_initialized = True

# ------------------------------------------
# Authentication Helper Functions
# ------------------------------------------
def is_logged_in():
    return "user_id" in session

def is_admin():
    return session.get("role") == "admin"

def is_student():
    return session.get("role") == "student"

# Login required decorators
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not is_logged_in():
            return redirect(url_for('login'))
        response = f(*args, **kwargs)
        # Prevent caching of authenticated pages
        if hasattr(response, 'headers'):
            response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
            response.headers['Pragma'] = 'no-cache'
            response.headers['Expires'] = '0'
        return response
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not is_logged_in():
            return redirect(url_for('login'))
        if not is_admin():
            return redirect(url_for('student_dashboard'))
        response = f(*args, **kwargs)
        # Prevent caching of authenticated pages
        if hasattr(response, 'headers'):
            response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
            response.headers['Pragma'] = 'no-cache'
            response.headers['Expires'] = '0'
        return response
    return decorated_function

def student_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not is_logged_in():
            return redirect(url_for('login'))
        if not is_student():
            return redirect(url_for('admin_dashboard'))
        response = f(*args, **kwargs)
        # Prevent caching of authenticated pages
        if hasattr(response, 'headers'):
            response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
            response.headers['Pragma'] = 'no-cache'
            response.headers['Expires'] = '0'
        return response
    return decorated_function


# ------------------------------------------
# ROUTES
# ------------------------------------------

@app.route("/")
def index():
    if is_logged_in():
        return redirect(url_for("admin_dashboard" if is_admin() else "student_dashboard"))
    response = redirect(url_for("login"))
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    return response


# ---------------- SIGNUP ---------------------
@app.route("/signup", methods=["GET","POST"])
def signup():
    if request.method == "POST":
        username = request.form["username"]
        email = request.form["email"]
        password = generate_password_hash(request.form["password"])
        role = request.form["role"]

        try:
            cur = mysql.connection.cursor()
            # Use 'name' and 'password_hash' to match existing database schema
            cur.execute(
                "INSERT INTO users (name,email,password_hash,role) VALUES (%s,%s,%s,%s)",
                (username, email, password, role)
            )
            mysql.connection.commit()
            cur.close()
            return redirect(url_for("login"))
        except Exception as e:
            # Print detailed error for debugging
            print(f"Signup Error: {str(e)}")
            
            # Check for specific error types
            error_message = str(e).lower()
            if "duplicate entry" in error_message or "unique" in error_message:
                if "name" in error_message:
                    error = "Username already exists. Please choose a different username."
                elif "email" in error_message:
                    error = "Email already registered. Please use a different email."
                else:
                    error = "This user already exists. Please try different credentials."
            elif "table" in error_message and "doesn't exist" in error_message:
                error = "Database not initialized. Please contact administrator."
            elif "access denied" in error_message or "connection" in error_message:
                error = "Database connection error. Please contact administrator."
            else:
                error = f"Error: {str(e)}"
            
            return render_template("signup.html", error=error)

    return render_template("signup.html")


# ---------------- LOGIN ---------------------
@app.route("/login", methods=["GET","POST"])
def login():
    # If already logged in, redirect to appropriate dashboard
    if is_logged_in():
        return redirect(url_for("admin_dashboard" if is_admin() else "student_dashboard"))
    
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        cur = mysql.connection.cursor()
        # Use 'name' and 'password_hash' to match existing database schema
        cur.execute("SELECT * FROM users WHERE name=%s", (username,))
        user = cur.fetchone()
        cur.close()

        if user and check_password_hash(user['password_hash'], password):
            session.permanent = True  # Make session permanent
            session["user_id"] = user['id']
            session["username"] = user['name']
            session["role"] = user['role']
            return redirect(url_for("admin_dashboard" if user['role']=="admin" else "student_dashboard"))

        return render_template("login.html", error="Invalid credentials")

    response = app.make_response(render_template("login.html"))
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response


# ---------------- LOGOUT ---------------------
@app.route("/logout")
def logout():
    session.clear()
    session.modified = True
    response = app.make_response(redirect(url_for("login")))
    # Prevent caching after logout
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate, max-age=0'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '-1'
    # Clear session cookie
    response.set_cookie('session', '', expires=0)
    return response


# ---------------- ADMIN DASHBOARD ---------------------
@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    cur = mysql.connection.cursor()
    # Only show tests created by the logged-in admin
    cur.execute("SELECT * FROM tests WHERE created_by = %s ORDER BY created_at DESC", (session["user_id"],))
    tests = cur.fetchall()
    cur.close()
    return render_template("admin_dashboard.html", tests=tests)



# STUDENT + TEST ROUTES CAN BE ADDED SAME WAY
# (Tell me if you want full test-taking logic also integrated)



@app.route("/admin/create_test", methods=["GET", "POST"])
@admin_required
def create_test():
    if request.method == "POST":
        title = request.form["title"]
        description = request.form["description"]
        duration = request.form["duration"]
        total_marks = request.form["total_marks"]

        cur = mysql.connection.cursor()

        # Use 'duration_minutes' to match existing database schema
        cur.execute("""
            INSERT INTO tests (title, description, duration_minutes, total_marks, created_by)
            VALUES (%s, %s, %s, %s, %s)
        """, (title, description, duration, total_marks, session["user_id"]))

        mysql.connection.commit()
        test_id = cur.lastrowid

        cur.close()

        return redirect(url_for("add_questions", test_id=test_id))

    return render_template("create_test.html")


@app.route("/admin/add_questions/<int:test_id>", methods=["GET", "POST"])
@admin_required
def add_questions(test_id):
    if request.method == "POST":
        q_text = request.form["question_text"]
        a = request.form["option_a"]
        b = request.form["option_b"]
        c = request.form["option_c"]
        d = request.form["option_d"]
        correct = request.form["correct_answer"]  # 'A', 'B', 'C', or 'D'
        marks = request.form["marks"]

        cur = mysql.connection.cursor()
        
        # Verify the test belongs to the logged-in admin
        cur.execute("SELECT * FROM tests WHERE id = %s AND created_by = %s", (test_id, session["user_id"]))
        test = cur.fetchone()
        
        if not test:
            cur.close()
            return redirect(url_for("admin_dashboard"))
        
        # Insert question (without options - they go in choices table)
        cur.execute("""
            INSERT INTO questions (test_id, question_text, marks, question_type)
            VALUES (%s, %s, %s, 'mcq_single')
        """, (test_id, q_text, marks))
        
        question_id = cur.lastrowid
        
        # Insert choices with correct answer marked
        choices = [
            (question_id, a, 1 if correct == 'A' else 0),
            (question_id, b, 1 if correct == 'B' else 0),
            (question_id, c, 1 if correct == 'C' else 0),
            (question_id, d, 1 if correct == 'D' else 0)
        ]
        
        for choice in choices:
            cur.execute("""
                INSERT INTO choices (question_id, choice_text, is_correct)
                VALUES (%s, %s, %s)
            """, choice)

        mysql.connection.commit()
        cur.close()

        if "add_more" in request.form:
            return redirect(url_for("add_questions", test_id=test_id))
        return redirect(url_for("admin_dashboard"))

    # load the test - verify ownership
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM tests WHERE id = %s AND created_by = %s", (test_id, session["user_id"]))
    test = cur.fetchone()
    
    if not test:
        cur.close()
        return redirect(url_for("admin_dashboard"))

    cur.execute("SELECT * FROM questions WHERE test_id = %s", (test_id,))
    questions = cur.fetchall()

    cur.close()

    return render_template("add_questions.html", test=test, questions=questions)


# =======================================
# STUDENT ROUTES
# =======================================

@app.route("/student/dashboard")
@student_required
def student_dashboard():
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM tests ORDER BY created_at DESC")
    tests = cur.fetchall()

    cur.execute("""
        SELECT test_id, score 
        FROM student_tests 
        WHERE user_id = %s AND status = 'submitted'
    """, (session["user_id"],))
    attempts = cur.fetchall()

    cur.close()

    attempt_dict = {a['test_id']: a for a in attempts}

    return render_template("student_dashboard.html", tests=tests, attempts=attempt_dict)


@app.route("/student/take_test/<int:test_id>")
@student_required
def take_test(test_id):
    cur = mysql.connection.cursor()

    # check if already completed
    cur.execute("""
        SELECT * FROM student_tests 
        WHERE test_id = %s AND user_id = %s AND status = 'submitted'
    """, (test_id, session["user_id"]))
    existing = cur.fetchone()

    if existing:
        cur.close()
        return redirect(url_for("view_result", attempt_id=existing['id']))

    # load test
    cur.execute("SELECT * FROM tests WHERE id = %s", (test_id,))
    test = cur.fetchone()

    # load questions with their choices
    cur.execute("SELECT * FROM questions WHERE test_id = %s", (test_id,))
    questions_raw = cur.fetchall()
    
    # For each question, load its choices
    questions = []
    for q in questions_raw:
        cur.execute("SELECT * FROM choices WHERE question_id = %s ORDER BY id", (q['id'],))
        choices = cur.fetchall()
        
        # Convert choices to option_a, option_b, option_c, option_d format for template compatibility
        question_dict = dict(q)
        if len(choices) >= 4:
            question_dict['option_a'] = choices[0]['choice_text']
            question_dict['option_b'] = choices[1]['choice_text']
            question_dict['option_c'] = choices[2]['choice_text']
            question_dict['option_d'] = choices[3]['choice_text']
            question_dict['choice_ids'] = {  # Store choice IDs for answer submission
                'A': choices[0]['id'],
                'B': choices[1]['id'],
                'C': choices[2]['id'],
                'D': choices[3]['id']
            }
        questions.append(question_dict)

    # create new attempt in student_tests table
    from datetime import datetime
    cur.execute("""
        INSERT INTO student_tests (user_id, test_id, started_at, status)
        VALUES (%s, %s, %s, 'in_progress')
    """, (session["user_id"], test_id, datetime.now()))

    mysql.connection.commit()
    attempt_id = cur.lastrowid

    cur.close()

    return render_template("take_test.html", test=test, questions=questions, attempt_id=attempt_id)


# ============================
# SUBMIT TEST
# ============================
@app.route("/student/submit_test", methods=["POST"])
def submit_test():
    try:
        if not is_logged_in() or not is_student():
            return jsonify({"error": "Unauthorized"}), 401

        data = request.json
        attempt_id = data["attempt_id"]
        answers = data["answers"]  # {question_id: 'A'/'B'/'C'/'D'}
        
        print(f"Submit test - Attempt ID: {attempt_id}")
        print(f"Answers received: {answers}")

        cur = mysql.connection.cursor()

        # load attempt from student_tests table
        cur.execute("SELECT * FROM student_tests WHERE id = %s", (attempt_id,))
        attempt = cur.fetchone()

        if not attempt or attempt['user_id'] != session["user_id"]:
            cur.close()
            return jsonify({"error": "Invalid attempt"}), 400

        score = 0
        total_marks = 0

        for q_id_str, selected_option in answers.items():
            q_id = int(q_id_str)
            
            # Get question marks
            cur.execute("SELECT marks FROM questions WHERE id = %s", (q_id,))
            question = cur.fetchone()
            
            if not question:
                print(f"Warning: Question {q_id} not found")
                continue
            
            total_marks += question['marks']
            
            # Get all choices for this question
            cur.execute("SELECT id, is_correct FROM choices WHERE question_id = %s ORDER BY id", (q_id,))
            choices = cur.fetchall()
            
            print(f"Question {q_id}: {len(choices)} choices found, selected: {selected_option}")
            
            # Map A/B/C/D to choice IDs
            option_map = {'A': 0, 'B': 1, 'C': 2, 'D': 3}
            choice_index = option_map.get(selected_option, 0)
            
            if choice_index < len(choices):
                selected_choice = choices[choice_index]
                choice_id = selected_choice['id']
                is_correct = bool(selected_choice['is_correct'])
                
                if is_correct:
                    score += question['marks']
                
                # Insert into student_answers (using student_test_id)
                cur.execute("""
                    INSERT INTO student_answers (student_test_id, question_id, choice_id)
                    VALUES (%s, %s, %s)
                """, (attempt_id, q_id, choice_id))
                
                print(f"Inserted answer for Q{q_id}: choice_id={choice_id}, correct={is_correct}")

        # update student_tests table
        from datetime import datetime
        percentage = (score / total_marks * 100) if total_marks > 0 else 0
        cur.execute("""
            UPDATE student_tests 
            SET score = %s, submitted_at = %s, status='submitted' 
            WHERE id = %s
        """, (percentage, datetime.now(), attempt_id))
        
        print(f"Final score: {score}/{total_marks} ({percentage:.2f}%)")

        mysql.connection.commit()
        cur.close()

        return jsonify({"success": True, "attempt_id": attempt_id})
        
    except Exception as e:
        print(f"Error in submit_test: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e), "success": False}), 500


# ============================
# VIEW RESULT
# ============================
@app.route("/student/result/<int:attempt_id>")
@student_required
def view_result(attempt_id):
    cur = mysql.connection.cursor()

    # load attempt from student_tests
    cur.execute("""
        SELECT st.*, t.title, t.description
        FROM student_tests st
        JOIN tests t ON st.test_id = t.id
        WHERE st.id = %s AND st.user_id = %s
    """, (attempt_id, session["user_id"]))
    attempt = cur.fetchone()

    if not attempt:
        cur.close()
        return redirect(url_for("student_dashboard"))

    # Load questions, student answers and choices
    cur.execute("""
        SELECT q.id as question_id, q.question_text, q.marks, 
               sa.choice_id as selected_choice_id
        FROM student_answers sa
        JOIN questions q ON sa.question_id = q.id
        WHERE sa.student_test_id = %s
    """, (attempt_id,))
    results = cur.fetchall()
    
    answers = []
    total_marks = 0
    earned_marks = 0
    
    for result in results:
        # Get all choices for this question
        cur.execute("""
            SELECT id, choice_text, is_correct 
            FROM choices 
            WHERE question_id = %s 
            ORDER BY id
        """, (result['question_id'],))
        choices = cur.fetchall()
        
        # Format for template compatibility
        if len(choices) >= 4:
            # Find which option was selected and which is correct
            selected_option = None
            correct_option = None
            is_correct = False
            
            for idx, choice in enumerate(choices):
                option_letter = chr(65 + idx)  # A, B, C, D
                if choice['id'] == result['selected_choice_id']:
                    selected_option = option_letter
                    is_correct = bool(choice['is_correct'])
                if choice['is_correct']:
                    correct_option = option_letter
            
            total_marks += result['marks']
            if is_correct:
                earned_marks += result['marks']
            
            answer_dict = {
                'question_text': result['question_text'],
                'option_a': choices[0]['choice_text'],
                'option_b': choices[1]['choice_text'],
                'option_c': choices[2]['choice_text'],
                'option_d': choices[3]['choice_text'],
                'selected_answer': selected_option,
                'correct_answer': correct_option,
                'is_correct': is_correct,
                'marks': result['marks']
            }
            answers.append(answer_dict)
    
    # Update attempt with actual marks for display
    attempt['score'] = earned_marks
    attempt['total_marks'] = total_marks

    cur.close()

    return render_template("result.html", attempt=attempt, answers=answers)


# Add the missing view_attempts route
@app.route("/admin/view_attempts/<int:test_id>")
@admin_required
def view_attempts(test_id):
    cur = mysql.connection.cursor()
    
    # Get test information - verify ownership
    cur.execute("SELECT * FROM tests WHERE id = %s AND created_by = %s", (test_id, session["user_id"]))
    test = cur.fetchone()
    
    if not test:
        cur.close()
        return redirect(url_for("admin_dashboard"))
    
    # Get all attempts for this test with student information
    cur.execute("""
        SELECT u.name as username, st.score, st.started_at, st.submitted_at, st.status
        FROM student_tests st
        JOIN users u ON st.user_id = u.id
        WHERE st.test_id = %s
        ORDER BY st.started_at DESC
    """, (test_id,))
    attempts = cur.fetchall()
    
    cur.close()
    
    return render_template("view_attempts.html", test=test, attempts=attempts)


# ============================
# RUN FLASK
# ============================
if __name__ == "__main__":
    app.run(debug=True)

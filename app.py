from flask import Flask, render_template, request, redirect, url_for, session, flash
import csv
import os
import datetime
app = Flask(__name__)
app.secret_key = 'your_secret_key'
CSV_FILE = 'interns.csv'


def read_users():
    """Read users from the CSV_FILE (interns.csv)."""
    users = []
    if os.path.isfile(CSV_FILE):
        with open(CSV_FILE, newline='') as f:
            reader = csv.DictReader(f)
            users = list(reader)
    else:
        print(f"{CSV_FILE} not found.")
    return users


# ------------------------
# Helper Functions
# ------------------------

def get_all_users():
    users = []
    if os.path.isfile(CSV_FILE):
        with open(CSV_FILE, newline='') as file:
            reader = csv.DictReader(file)
            for row in reader:
                users.append(row)
    return users


def save_user(name, email, password, role, track='', skills=''):
    """Save a new user to the CSV file."""
    file_exists = os.path.isfile(CSV_FILE)
    with open(CSV_FILE, 'a', newline='') as file:
        writer = csv.writer(file)
        if not file_exists:
            writer.writerow(['Name', 'Email', 'Password', 'Role', 'Track', 'Skills'])
        writer.writerow([name, email, password, role, track, skills])


def find_user_by_email(email):
    """Find a user by email in the CSV file (case-insensitive)."""
    if not os.path.exists(CSV_FILE):
        return None
    email_norm = (email or '').strip().lower()
    with open(CSV_FILE, 'r', newline='') as file:
        reader = csv.DictReader(file)
        for user in reader:
            # Normalize keys and values to avoid KeyError and casing issues
            user_keys = {k.lower(): (v or '').strip() for k, v in user.items()}
            user_email = user_keys.get('email', '').lower()
            if user_email == email_norm:
                return {
                    'Name': user_keys.get('name'),
                    'Email': user_keys.get('email'),
                    'Role': user_keys.get('role'),
                    'Password': user_keys.get('password')
                }
    return None


# ------------------------
# Routes
# ------------------------
@app.route('/')
def index():
    return render_template('index.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        role = request.form.get('role', '').strip()
        track = request.form.get('track', '')  # optional
        skills = request.form.get('skills', '')  # optional

        if not name or not email or not password or not role:
            flash('Please fill all required fields.', 'warning')
            return redirect(url_for('register'))

        existing_user = find_user_by_email(email)
        if existing_user:
            flash('Email already registered. Please log in.', 'warning')
            return redirect(url_for('login'))

        save_user(name, email, password, role, track, skills)
        flash('Registration successful! You can now log in.', 'success')
        return redirect(url_for('login'))

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = (request.form.get('email') or '').strip().lower()
        password = request.form.get('password', '')

        if not email or not password:
            flash('Please enter both email and password.', 'warning')
            return redirect(url_for('login'))

        user = find_user_by_email(email)
        if user and user.get('Password') == password:
            role = (user.get('Role') or '').lower()
            session['user'] = user.get('Name')
            session['role'] = user.get('Role')

            flash(f"Welcome back, {user.get('Name')}!", 'success')

            if role == 'supervisor':
                return redirect(url_for('supervisor_dashboard'))
            else:
                return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password.', 'danger')

    return render_template('login.html')


# ------------------------
# Intern Dashboard
# ------------------------
@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        flash('Please log in first.', 'warning')
        return redirect(url_for('login'))
    if session['role'].lower() != 'intern':
        return redirect(url_for('supervisor_dashboard'))

    # Get the intern’s email
    intern_email = None
    all_users = get_all_users()
    for u in all_users:
        if u.get('Name') == session['user']:
            intern_email = u.get('Email')
            break

    # Load assigned tasks
    assigned_tasks = get_assigned_tasks(intern_email) if intern_email else []

    # Load supervisor feedback
    intern_feedback = []
    if os.path.exists('assessments.csv') and intern_email:
        with open('assessments.csv', newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row.get('InternEmail', '').strip().lower() == intern_email.strip().lower():
                    intern_feedback.append({
                        'rating': row.get('Rating', ''),
                        'comment': row.get('Comment', ''),
                        'date': row.get('DateAssessed', '')
                    })

    return render_template(
        'dashboard.html',
        user=session['user'],
        assigned_tasks=assigned_tasks,
        feedback=intern_feedback
    )


def get_assigned_tasks(email):
    """Return a list of tasks assigned to a specific intern."""
    tasks = []
    if os.path.exists('assigned_tasks.csv'):
        with open('assigned_tasks.csv', newline='') as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row.get('InternEmail', '').strip().lower() == email.strip().lower():
                    tasks.append({
                        'title': row.get('TaskTitle', 'Untitled'),
                        'desc': row.get('TaskDesc', 'No description')
                    })
    return tasks



# ------------------------
# Supervisor Dashboard
# ------------------------
@app.route('/supervisor')
def supervisor_dashboard():
    if 'user' not in session:
        flash('Please log in first.', 'warning')
        return redirect(url_for('login'))
    if (session.get('role') or '').lower() != 'supervisor':
        return redirect(url_for('dashboard'))

    interns = [u for u in get_all_users() if (u.get('Role') or '').strip().lower() == 'intern']
    # load submissions summary if you keep a submissions file; otherwise pass empty
    submissions = []
    if os.path.exists('assigned_tasks.csv'):
        # read assigned tasks so supervisor can see them (simple format)
        with open('assigned_tasks.csv', newline='') as f:
            r = csv.DictReader(f, fieldnames=['InternEmail', 'TaskTitle', 'TaskDesc'])
            submissions = [row for row in r]
    return render_template('supervisor.html', user=session['user'], interns=interns, submissions=submissions)


# ------------------------
# Assign Task (popup posts here)
# ------------------------
@app.route('/assign_task', methods=['POST'])
def assign_task():
    # only supervisors allowed
    if 'user' not in session or (session.get('role') or '').lower() != 'supervisor':
        flash('Access denied.', 'danger')
        return redirect(url_for('login'))

    intern_email = (request.form.get('internEmail') or '').strip().lower()
    task_title = request.form.get('task_title', '').strip()
    task_desc = request.form.get('task_desc', '').strip()

    if not intern_email or not task_title:
        flash('Missing intern email or task title.', 'warning')
        return redirect(url_for('supervisor_dashboard'))

    file_exists = os.path.isfile('assigned_tasks.csv')
    with open('assigned_tasks.csv', 'a', newline='') as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(['InternEmail', 'TaskTitle', 'TaskDesc', 'AssignedAt'])
        writer.writerow([intern_email, task_title, task_desc, datetime.datetime.utcnow().isoformat()])

    flash(f"Task '{task_title}' assigned to {intern_email} successfully!", 'success')
    return redirect(url_for('supervisor_dashboard'))


# ------------------------
# View Individual Intern
# ------------------------
@app.route('/view_intern/<email>')
def view_intern(email):
    interns = read_users()  # Load from interns.csv
    email_norm = (email or '').strip().lower()
    intern = next((i for i in interns if (i.get('Email') or '').strip().lower() == email_norm), None)

    if not intern:
        return "Intern not found", 404

    # --- Load submitted tasks from submitted_tasks.csv ---
    tasks = []
    if os.path.exists('submitted_tasks.csv'):
        with open('submitted_tasks.csv', newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f, fieldnames=['Email', 'TaskTitle', 'FilePath', 'Comment', 'SubmittedAt'])
            next(reader, None)  # Skip header row if exists
            for row in reader:
                if (row.get('Email') or '').strip().lower() == email_norm:
                    tasks.append({
                        'title': row.get('TaskTitle', 'Untitled'),
                        'file': row.get('FilePath', ''),
                        'comment': row.get('Comment', ''),
                        'time': row.get('SubmittedAt', '')
                    })

    return render_template('view_intern.html', intern=intern, tasks=tasks)

@app.route('/assess_intern/<email>', methods=['POST'])
def assess_intern(email):
    rating = request.form.get('rating')
    comment = request.form.get('comment')

    # Normalize the intern's email to lowercase (to ensure matching)
    intern_email = (email or '').strip().lower()

    file_exists = os.path.isfile('assessments.csv')
    with open('assessments.csv', 'a', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(['InternEmail', 'Rating', 'Comment', 'DateAssessed'])
        writer.writerow([intern_email, rating, comment, datetime.datetime.utcnow().isoformat()])

    flash('Assessment submitted successfully!', 'success')
    return redirect(url_for('supervisor_dashboard'))



#SUBMIT TASK
SUBMITTED_FILE = "submitted_tasks.csv"

@app.route('/submit_task', methods=['GET', 'POST'])
def submit_task():
    if 'user' not in session:
        flash("Please log in to continue.", "warning")
        return redirect(url_for('login'))

    # Get intern email by name
    intern_email = None
    all_users = get_all_users()
    for u in all_users:
        if u.get('Name') == session['user']:
            intern_email = u.get('Email')
            break

    if not intern_email:
        flash("Could not find your intern record.", "danger")
        return redirect(url_for('dashboard'))

    task_title = request.args.get('task_title', 'Untitled Task')

    if request.method == 'POST':
        file = request.files.get('file')
        comment = request.form.get('comment', '').strip()
        file_path = None

        # Save uploaded file if available
        if file and file.filename:
            upload_dir = os.path.join('static', 'uploads')
            os.makedirs(upload_dir, exist_ok=True)
            filename = f"{intern_email}_{task_title}_{file.filename}"
            file.save(os.path.join(upload_dir, filename))
            file_path = f"uploads/{filename}"

        # Write submission to CSV
        with open(SUBMITTED_FILE, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow([
                intern_email,
                task_title,
                file_path or 'No file',
                comment or 'No comment',
                datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            ])

        flash("✅ Task submitted successfully!", "success")
        return redirect(url_for('dashboard'))

    return render_template('submit_task.html', task_title=task_title)


# ------------------------
# Logout
# ------------------------
@app.route('/logout')
def logout():
    session.pop('user', None)
    session.pop('role', None)
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))


if __name__ == '__main__':
    app.run(debug=True)

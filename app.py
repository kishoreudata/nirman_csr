import os
import csv
import io
import webbrowser
import threading
from datetime import date, datetime
from functools import wraps

import mysql.connector
from mysql.connector import Error
from dotenv import load_dotenv
load_dotenv()
from flask import Flask, render_template, request, redirect, url_for, flash, session, send_file, abort
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "change-this-secret-key-before-deployment")

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", "3306")),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", ""),
    "database": os.getenv("DB_NAME", "nirmaan_csr"),
}

def get_db():
    return mysql.connector.connect(**DB_CONFIG)


def query(sql, params=(), one=False, commit=False):
    conn = get_db()
    cur = conn.cursor(dictionary=True)

    try:
        try:
            cur.execute(sql, params)
        except Exception as exc:
            print("\n========== SQL QUERY FAILED ==========")
            print("ERROR:", exc)
            print("SQL QUERY:")
            print(sql)
            print("PARAMETERS:", params)
            print("======================================\n")
            raise

        if commit:
            conn.commit()
            return cur.lastrowid

        return cur.fetchone() if one else cur.fetchall()

    finally:
        cur.close()
        conn.close()


def execute(sql, params=()):
    return query(sql, params, commit=True)

def notify_users(user_ids, message, notification_type="info", project_id=None):
    """Create in-app notifications for a group of users."""
    for user_id in sorted({int(uid) for uid in user_ids if uid}):
        execute(
            """INSERT INTO notifications(user_id, project_id, message, notification_type)
               VALUES(%s, %s, %s, %s)""",
            (user_id, project_id, message, notification_type)
        )


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def roles_required(*roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("login"))
            if session.get("role") not in roles:
                abort(403)
            return fn(*args, **kwargs)
        return wrapper
    return decorator

def init_db():
    statements = [
    """CREATE TABLE IF NOT EXISTS roles (
        role_id INT AUTO_INCREMENT PRIMARY KEY,
        role_name VARCHAR(50) NOT NULL UNIQUE,
        description VARCHAR(255)
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS users (
        user_id INT AUTO_INCREMENT PRIMARY KEY,
        employee_id VARCHAR(50),
        full_name VARCHAR(150) NOT NULL,
        email VARCHAR(150) NOT NULL UNIQUE,
        password_hash VARCHAR(255) NOT NULL,
        role_id INT NOT NULL,
        department VARCHAR(100),
        is_active BOOLEAN DEFAULT TRUE,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (role_id) REFERENCES roles(role_id)
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS donors (
        donor_id INT AUTO_INCREMENT PRIMARY KEY,
        organization_name VARCHAR(200) NOT NULL,
        contact_person VARCHAR(150),
        email VARCHAR(150),
        phone VARCHAR(30),
        address TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS projects (
        project_id INT AUTO_INCREMENT PRIMARY KEY,
        project_code VARCHAR(50) NOT NULL UNIQUE,
        project_name VARCHAR(200) NOT NULL,
        donor_id INT,
        description TEXT,
        category VARCHAR(100),
        location VARCHAR(200),
        start_date DATE,
        end_date DATE,
        approved_budget DECIMAL(15,2) DEFAULT 0,
        project_status VARCHAR(30) DEFAULT 'Planning',
        created_by INT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (donor_id) REFERENCES donors(donor_id) ON DELETE SET NULL,
        FOREIGN KEY (created_by) REFERENCES users(user_id)
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS project_members (
        assignment_id INT AUTO_INCREMENT PRIMARY KEY,
        project_id INT NOT NULL,
        user_id INT NOT NULL,
        assigned_role VARCHAR(50) DEFAULT 'Team Member',
        assigned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE KEY uq_project_user (project_id, user_id),
        FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE,
        FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS activities (
        activity_id INT AUTO_INCREMENT PRIMARY KEY,
        project_id INT NOT NULL,
        activity_name VARCHAR(200) NOT NULL,
        description TEXT,
        assigned_to INT,
        start_date DATE,
        due_date DATE,
        priority VARCHAR(20) DEFAULT 'Medium',
        status VARCHAR(30) DEFAULT 'Not Started',
        weight DECIMAL(6,2) DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE,
        FOREIGN KEY (assigned_to) REFERENCES users(user_id) ON DELETE SET NULL
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS activity_assignments (
        assignment_id INT AUTO_INCREMENT PRIMARY KEY,
        activity_id INT NOT NULL,
        user_id INT NOT NULL,
        assigned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE KEY uq_activity_user (activity_id, user_id),
        FOREIGN KEY (activity_id) REFERENCES activities(activity_id) ON DELETE CASCADE,
        FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS milestones (
        milestone_id INT AUTO_INCREMENT PRIMARY KEY,
        activity_id INT NOT NULL,
        milestone_name VARCHAR(200) NOT NULL,
        description TEXT,
        due_date DATE,
        completed_date DATE,
        status VARCHAR(30) DEFAULT 'Not Started',
        completion_percentage DECIMAL(5,2) DEFAULT 0,
        FOREIGN KEY (activity_id) REFERENCES activities(activity_id) ON DELETE CASCADE
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS progress_updates (
        update_id INT AUTO_INCREMENT PRIMARY KEY,
        activity_id INT NOT NULL,
        milestone_id INT NULL,
        updated_by INT NOT NULL,
        progress_percentage DECIMAL(5,2) NOT NULL DEFAULT 0,
        work_completed TEXT,
        challenges TEXT,
        next_steps TEXT,
        remarks TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (activity_id) REFERENCES activities(activity_id) ON DELETE CASCADE,
        FOREIGN KEY (milestone_id) REFERENCES milestones(milestone_id) ON DELETE SET NULL,
        FOREIGN KEY (updated_by) REFERENCES users(user_id)
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS expenses (
        expense_id INT AUTO_INCREMENT PRIMARY KEY,
        project_id INT NOT NULL,
        expense_category VARCHAR(100) NOT NULL,
        amount DECIMAL(15,2) NOT NULL,
        expense_date DATE NOT NULL,
        description TEXT,
        receipt_url VARCHAR(500),
        entered_by INT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE,
        FOREIGN KEY (entered_by) REFERENCES users(user_id)
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS notifications (
        notification_id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INT NOT NULL,
        project_id INT,
        message TEXT NOT NULL,
        notification_type VARCHAR(50) DEFAULT 'info',
        is_read BOOLEAN DEFAULT FALSE,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
        FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS audit_logs (
        log_id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INT NOT NULL,
        action VARCHAR(100) NOT NULL,
        entity_type VARCHAR(50),
        entity_id INT,
        old_value JSON,
        new_value JSON,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(user_id)
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS report_history (
        report_id INT AUTO_INCREMENT PRIMARY KEY,
        project_id INT,
        generated_by INT NOT NULL,
        report_type VARCHAR(30),
        file_url VARCHAR(500),
        generated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE SET NULL,
        FOREIGN KEY (generated_by) REFERENCES users(user_id)
    ) ENGINE=InnoDB"""
    ]
    conn = get_db()
    cur = conn.cursor()
    try:
        for statement in statements:
            cur.execute(statement)
        # Preserve existing single-assignee activities in the new multi-assignee table.
        cur.execute("""INSERT IGNORE INTO activity_assignments(activity_id, user_id)
                       SELECT activity_id, assigned_to FROM activities
                       WHERE assigned_to IS NOT NULL""")
        for role, desc in [
            ("Admin", "Full application administration"),
            ("Partnerships", "Donor relationship and project monitoring"),
            ("Operations", "Activities, milestones and progress updates"),
        ]:
            cur.execute("INSERT IGNORE INTO roles(role_name, description) VALUES(%s,%s)", (role, desc))
        conn.commit()
        cur.execute("SELECT COUNT(*) FROM users")
        if cur.fetchone()[0] == 0:
            cur.execute("SELECT role_id FROM roles WHERE role_name='Admin'")
            admin_role = cur.fetchone()[0]
            cur.execute(
                "INSERT INTO users(employee_id,full_name,email,password_hash,role_id,department) VALUES(%s,%s,%s,%s,%s,%s)",
                ("ADM001", "System Administrator", "admin@nirmaan.local",
                 generate_password_hash("Admin@123"), admin_role, "Administration")
            )
            conn.commit()
    finally:
        cur.close()
        conn.close()

@app.context_processor
def inject_globals():
    unread = 0
    if "user_id" in session:
        try:
            row = query("SELECT COUNT(*) AS n FROM notifications WHERE user_id=%s AND is_read=0",
                        (session["user_id"],), one=True)
            unread = row["n"] if row else 0
        except Exception:
            pass
    return {"unread_notifications": unread, "today": date.today()}

@app.route("/")
def index():
    return redirect(url_for("dashboard") if "user_id" in session else url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = query("""SELECT u.*, r.role_name FROM users u
                        JOIN roles r ON u.role_id=r.role_id
                        WHERE u.email=%s AND u.is_active=1""", (email,), one=True)
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session.update(user_id=user["user_id"], name=user["full_name"],
                           role=user["role_name"], email=user["email"])
            flash("Welcome back, " + user["full_name"].split()[0] + "!", "success")
            return redirect(url_for("dashboard"))
        flash("Invalid email or password.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required

def dashboard():
    stats = query("""
        SELECT
            COUNT(*) AS total,
            COALESCE(SUM(project_status = 'Active'), 0) AS active,
            COALESCE(SUM(project_status = 'Completed'), 0) AS completed,
            COALESCE(SUM(
                project_status NOT IN ('Completed', 'Cancelled')
                AND end_date < CURDATE()
            ), 0) AS overdue
        FROM projects
    """, one=True)

    finance = query("""
        SELECT COALESCE(SUM(approved_budget), 0) AS budget
        FROM projects
    """, one=True)

    spend = query("""
        SELECT COALESCE(SUM(amount), 0) AS spent
        FROM expenses
    """, one=True)

    
    recent = query("""
        SELECT
            p.*,
            d.organization_name AS donor,
            0 AS project_progress
        FROM projects p
        LEFT JOIN donors d
            ON p.donor_id = d.donor_id
        ORDER BY p.created_at DESC
        LIMIT 6
    """)

    upcoming = query("""
        SELECT
            m.milestone_name,
            m.due_date,
            m.status,
            a.activity_name,
            p.project_name
        FROM milestones m
        JOIN activities a ON m.activity_id = a.activity_id
        JOIN projects p ON a.project_id = p.project_id
        WHERE m.status <> 'Completed'
        ORDER BY m.due_date
        LIMIT 6
    """)

    return render_template(
        "dashboard.html",
        stats=stats or {},
        finance=finance or {},
        spend=spend or {},
        projects=recent,
        upcoming=upcoming
    )
@app.route("/donors", methods=["GET", "POST"])
@login_required
@roles_required("Admin", "Partnerships")
def donors():
    if request.method == "POST":
        execute("""INSERT INTO donors(organization_name,contact_person,email,phone,address)
                   VALUES(%s,%s,%s,%s,%s)""",
                (request.form["organization_name"], request.form.get("contact_person"),
                 request.form.get("email"), request.form.get("phone"), request.form.get("address")))
        flash("Donor added successfully.", "success")
        return redirect(url_for("donors"))
    items = query("SELECT * FROM donors ORDER BY organization_name")
    return render_template("donors.html", donors=items)

@app.route("/projects", methods=["GET", "POST"])
@login_required
def projects():
    if request.method == "POST":
        if session.get("role") != "Admin":
            abort(403)
        code = request.form["project_code"].strip()
        execute("""INSERT INTO projects(project_code,project_name,donor_id,description,category,location,
                   start_date,end_date,approved_budget,project_status,created_by)
                   VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (code, request.form["project_name"], request.form.get("donor_id") or None,
                 request.form.get("description"), request.form.get("category"),
                 request.form.get("location"), request.form.get("start_date") or None,
                 request.form.get("end_date") or None, request.form.get("approved_budget") or 0,
                 request.form.get("project_status", "Planning"), session["user_id"]))
        flash("CSR project created.", "success")
        return redirect(url_for("projects"))

    items = query("""SELECT p.*, d.organization_name AS donor, 0 AS project_progress
                     FROM projects p LEFT JOIN donors d ON p.donor_id=d.donor_id
                     ORDER BY p.created_at DESC""")
    donor_items = query("SELECT donor_id,organization_name FROM donors ORDER BY organization_name")
    return render_template("projects.html", projects=items, donors=donor_items)


@app.route("/projects/<int:project_id>/edit", methods=["GET", "POST"])
@login_required
@roles_required("Admin")
def edit_project(project_id):
    project = query("SELECT * FROM projects WHERE project_id=%s", (project_id,), one=True)
    if not project:
        abort(404)
    if request.method == "POST":
        new_status = request.form.get("project_status", "Planning")
        old_status = project["project_status"]
        execute("""UPDATE projects SET project_name=%s, donor_id=%s, description=%s,
                   category=%s, location=%s, start_date=%s, end_date=%s,
                   approved_budget=%s, project_status=%s WHERE project_id=%s""",
                (request.form["project_name"].strip(), request.form.get("donor_id") or None,
                 request.form.get("description"), request.form.get("category"),
                 request.form.get("location"), request.form.get("start_date") or None,
                 request.form.get("end_date") or None, request.form.get("approved_budget") or 0,
                 new_status, project_id))
        if new_status != old_status:
            recipients = query("""SELECT user_id FROM project_members WHERE project_id=%s
                                  UNION SELECT created_by AS user_id FROM projects WHERE project_id=%s""",
                               (project_id, project_id))
            notify_users([r["user_id"] for r in recipients],
                         f"Project '{project['project_name']}' status changed from {old_status} to {new_status}.",
                         "status", project_id)
        flash("Project details updated successfully.", "success")
        return redirect(url_for("project_detail", project_id=project_id))
    donors = query("SELECT donor_id, organization_name FROM donors ORDER BY organization_name")
    return render_template("edit_project.html", project=project, donors=donors)

@app.route("/projects/<int:project_id>")
@login_required
def project_detail(project_id):
    project = query("""SELECT p.*,d.organization_name donor FROM projects p
                       LEFT JOIN donors d ON p.donor_id=d.donor_id WHERE p.project_id=%s""",
                    (project_id,), one=True)
    if not project:
        abort(404)
    activities = query("""SELECT a.*,u.full_name assignee,
        (SELECT GROUP_CONCAT(u2.full_name ORDER BY u2.full_name SEPARATOR ', ')
         FROM activity_assignments aa JOIN users u2 ON aa.user_id=u2.user_id
         WHERE aa.activity_id=a.activity_id) assigned_names,
        COALESCE((SELECT pu.progress_percentage FROM progress_updates pu
        WHERE pu.activity_id=a.activity_id ORDER BY pu.created_at DESC LIMIT 1),0) progress
        FROM activities a LEFT JOIN users u ON a.assigned_to=u.user_id
        WHERE a.project_id=%s ORDER BY a.due_date""", (project_id,))
    finance = query("SELECT COALESCE(SUM(amount),0) spent FROM expenses WHERE project_id=%s",
                    (project_id,), one=True)
    members = query("""SELECT u.full_name,u.email,pm.assigned_role FROM project_members pm
                       JOIN users u ON pm.user_id=u.user_id WHERE pm.project_id=%s""", (project_id,))
    team_users = query("""SELECT u.user_id,u.full_name,r.role_name FROM users u
                          JOIN roles r ON u.role_id=r.role_id
                          WHERE u.is_active=1 AND r.role_name IN ('Operations','Partnerships')
                          ORDER BY u.full_name""")
    return render_template("project_detail.html", project=project, activities=activities,
                           finance=finance, members=members, users=team_users)

@app.route("/projects/<int:project_id>/assign", methods=["POST"])
@login_required
@roles_required("Admin")
def assign_project(project_id):
    user_id = request.form.get("user_id")
    role = query("SELECT role_name FROM roles JOIN users USING(role_id) WHERE user_id=%s", (user_id,), one=True)
    if not role or role["role_name"] not in ("Operations", "Partnerships"):
        flash("Choose a valid team member.", "danger")
    else:
        execute("""INSERT INTO project_members(project_id,user_id,assigned_role)
                   VALUES(%s,%s,%s) ON DUPLICATE KEY UPDATE assigned_role=VALUES(assigned_role)""",
                (project_id, user_id, role["role_name"]))
        flash("Project team member assigned.", "success")
    return redirect(url_for("project_detail", project_id=project_id))

@app.route("/activities", methods=["GET", "POST"])
@login_required
def activities():
    if request.method == "POST":
        project_id = int(request.form["project_id"])
        assigned_users = sorted({int(uid) for uid in request.form.getlist("assigned_users") if uid})
        lead_user = int(request.form["lead_user"]) if request.form.get("lead_user") else (assigned_users[0] if assigned_users else None)
        if lead_user and lead_user not in assigned_users:
            assigned_users.append(lead_user)
            assigned_users.sort()
        activity_id = execute("""INSERT INTO activities(project_id,activity_name,description,assigned_to,start_date,
                   due_date,priority,status,weight) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (project_id, request.form["activity_name"], request.form.get("description"),
                 lead_user, request.form.get("start_date") or None,
                 request.form.get("due_date") or None, request.form.get("priority", "Medium"),
                 request.form.get("status", "Not Started"), request.form.get("weight") or 1))
        for user_id in assigned_users:
            execute("INSERT IGNORE INTO activity_assignments(activity_id,user_id) VALUES(%s,%s)",
                    (activity_id, user_id))
        project = query("SELECT project_name FROM projects WHERE project_id=%s", (project_id,), one=True)
        notify_users(assigned_users,
                     f"You have been assigned to activity '{request.form['activity_name']}' in project '{project['project_name']}'.",
                     "assignment", project_id)
        flash("Activity created and team members assigned.", "success")
        return redirect(url_for("activities"))

    items = query("""SELECT a.*,p.project_name,u.full_name assignee,
        (SELECT GROUP_CONCAT(u2.full_name ORDER BY u2.full_name SEPARATOR ', ')
         FROM activity_assignments aa JOIN users u2 ON aa.user_id=u2.user_id
         WHERE aa.activity_id=a.activity_id) assigned_names,
        COALESCE((SELECT pu.progress_percentage FROM progress_updates pu WHERE pu.activity_id=a.activity_id
        ORDER BY pu.created_at DESC LIMIT 1),0) progress
        FROM activities a JOIN projects p ON a.project_id=p.project_id
        LEFT JOIN users u ON a.assigned_to=u.user_id ORDER BY a.due_date""")
    project_items = query("SELECT project_id,project_name FROM projects WHERE project_status <> 'Cancelled' ORDER BY project_name")
    ops_users = query("""SELECT u.user_id,u.full_name FROM users u JOIN roles r ON u.role_id=r.role_id
                         WHERE u.is_active=1 AND r.role_name IN ('Operations','Partnerships','Admin')
                         ORDER BY u.full_name""")
    return render_template("activities.html", activities=items, projects=project_items, users=ops_users)

@app.route("/activities/<int:activity_id>/milestone", methods=["POST"])
@login_required
def add_milestone(activity_id):
    execute("""INSERT INTO milestones(activity_id,milestone_name,description,due_date,status)
               VALUES(%s,%s,%s,%s,%s)""",
            (activity_id, request.form["milestone_name"], request.form.get("description"),
             request.form.get("due_date") or None, request.form.get("status", "Not Started")))
    activity_info = query("""SELECT a.activity_name, a.project_id, p.project_name
                              FROM activities a JOIN projects p ON a.project_id=p.project_id
                              WHERE a.activity_id=%s""", (activity_id,), one=True)
    assigned_rows = query("""SELECT user_id FROM activity_assignments WHERE activity_id=%s
                             UNION SELECT assigned_to AS user_id FROM activities
                             WHERE activity_id=%s AND assigned_to IS NOT NULL""", (activity_id, activity_id))
    notify_users([r["user_id"] for r in assigned_rows],
                 f"A new milestone was added to activity '{activity_info['activity_name']}' in project '{activity_info['project_name']}'.",
                 "milestone", activity_info["project_id"])
    flash("Milestone added and assigned team members notified.", "success")
    return redirect(url_for("activities"))

@app.route("/progress", methods=["GET", "POST"])
@login_required
def progress():
    if request.method == "POST":
        activity_id = request.form["activity_id"]
        milestone_id = request.form.get("milestone_id") or None
        percentage = max(0, min(100, float(request.form.get("progress_percentage", 0))))
        execute("""INSERT INTO progress_updates(activity_id,milestone_id,updated_by,progress_percentage,
                   work_completed,challenges,next_steps,remarks)
                   VALUES(%s,%s,%s,%s,%s,%s,%s,%s)""",
                (activity_id, milestone_id, session["user_id"], percentage,
                 request.form.get("work_completed"), request.form.get("challenges"),
                 request.form.get("next_steps"), request.form.get("remarks")))
        status = "Completed" if percentage >= 100 else ("In Progress" if percentage > 0 else "Not Started")
        execute("UPDATE activities SET status=%s WHERE activity_id=%s", (status, activity_id))
        activity_info = query("""SELECT a.activity_name, a.project_id, p.project_name
                                  FROM activities a JOIN projects p ON a.project_id=p.project_id
                                  WHERE a.activity_id=%s""", (activity_id,), one=True)
        assigned_rows = query("""SELECT user_id FROM activity_assignments WHERE activity_id=%s
                                 UNION SELECT assigned_to AS user_id FROM activities
                                 WHERE activity_id=%s AND assigned_to IS NOT NULL""", (activity_id, activity_id))
        notify_users([r["user_id"] for r in assigned_rows if r["user_id"] != session["user_id"]],
                     f"Progress updated for '{activity_info['activity_name']}' ({percentage:.0f}%) in project '{activity_info['project_name']}'.",
                     "progress", activity_info["project_id"])
        if milestone_id:
            execute("""UPDATE milestones SET completion_percentage=%s,status=%s,
                       completed_date=IF(%s>=100,CURDATE(),NULL) WHERE milestone_id=%s""",
                    (percentage, status, percentage, milestone_id))
        flash("Progress update saved to history.", "success")
        return redirect(url_for("progress"))
    activity_items = query("""SELECT a.activity_id,a.activity_name,p.project_name FROM activities a
                              JOIN projects p ON a.project_id=p.project_id ORDER BY p.project_name,a.activity_name""")
    milestones = query("""SELECT m.milestone_id,m.milestone_name,m.activity_id FROM milestones m
                          ORDER BY m.milestone_name""")
    history = query("""SELECT pu.*,a.activity_name,p.project_name,u.full_name updated_by_name
                       FROM progress_updates pu JOIN activities a ON pu.activity_id=a.activity_id
                       JOIN projects p ON a.project_id=p.project_id JOIN users u ON pu.updated_by=u.user_id
                       ORDER BY pu.created_at DESC LIMIT 30""")
    return render_template("progress.html", activities=activity_items, milestones=milestones, history=history)

@app.route("/finance", methods=["GET", "POST"])
@login_required
@roles_required("Admin", "Partnerships", "Operations")
def finance():
    if request.method == "POST":
        execute("""INSERT INTO expenses(project_id,expense_category,amount,expense_date,description,entered_by)
                   VALUES(%s,%s,%s,%s,%s,%s)""",
                (request.form["project_id"], request.form["expense_category"],
                 request.form["amount"], request.form["expense_date"],
                 request.form.get("description"), session["user_id"]))
        flash("Expense recorded.", "success")
        return redirect(url_for("finance"))
    projects_list = query("SELECT project_id,project_name,approved_budget FROM projects ORDER BY project_name")
    expenses_list = query("""SELECT e.*,p.project_name,u.full_name entered_by_name
                             FROM expenses e JOIN projects p ON e.project_id=p.project_id
                             JOIN users u ON e.entered_by=u.user_id ORDER BY e.expense_date DESC""")
    summaries = query("""SELECT p.project_id,p.project_name,p.approved_budget,
                         COALESCE(SUM(e.amount),0) spent
                         FROM projects p LEFT JOIN expenses e ON p.project_id=e.project_id
                         GROUP BY p.project_id,p.project_name,p.approved_budget ORDER BY p.project_name""")
    return render_template("finance.html", projects=projects_list, expenses=expenses_list, summaries=summaries)

@app.route("/reports")
@login_required
@roles_required("Admin", "Partnerships")
def reports():
    items = query("""SELECT p.project_id,p.project_code,p.project_name,p.project_status,p.approved_budget,
                     d.organization_name donor,COALESCE(SUM(e.amount),0) spent
                     FROM projects p LEFT JOIN donors d ON p.donor_id=d.donor_id
                     LEFT JOIN expenses e ON p.project_id=e.project_id
                     GROUP BY p.project_id,p.project_code,p.project_name,p.project_status,p.approved_budget,d.organization_name
                     ORDER BY p.project_name""")
    return render_template("reports.html", projects=items)

@app.route("/reports/export/<kind>")
@login_required
@roles_required("Admin", "Partnerships")
def export_report(kind):
    rows = query("""SELECT p.project_code,p.project_name,COALESCE(d.organization_name,'') donor,
                    p.category,p.location,p.project_status,p.start_date,p.end_date,p.approved_budget,
                    COALESCE(SUM(e.amount),0) expenditure
                    FROM projects p LEFT JOIN donors d ON p.donor_id=d.donor_id
                    LEFT JOIN expenses e ON p.project_id=e.project_id
                    GROUP BY p.project_id,p.project_code,p.project_name,d.organization_name,p.category,p.location,
                    p.project_status,p.start_date,p.end_date,p.approved_budget ORDER BY p.project_name""")
    if kind == "csv":
        output = io.StringIO()
        writer = csv.writer(output)
        headers = ["Project Code","Project Name","Donor","Category","Location","Status","Start Date","End Date","Approved Budget","Expenditure"]
        writer.writerow(headers)
        for r in rows:
            writer.writerow([r.get(k) for k in ["project_code","project_name","donor","category","location","project_status","start_date","end_date","approved_budget","expenditure"]])
        mem = io.BytesIO(output.getvalue().encode("utf-8-sig"))
        return send_file(mem, mimetype="text/csv", as_attachment=True, download_name="nirmaan_project_report.csv")
    if kind == "xlsx":
        try:
            from openpyxl import Workbook
        except ImportError:
            flash("Install openpyxl to export Excel reports.", "warning")
            return redirect(url_for("reports"))
        wb = Workbook()
        ws = wb.active
        ws.title = "CSR Projects"
        ws.append(["Project Code","Project Name","Donor","Category","Location","Status","Start Date","End Date","Approved Budget","Expenditure"])
        for r in rows:
            ws.append([r.get(k) for k in ["project_code","project_name","donor","category","location","project_status","start_date","end_date","approved_budget","expenditure"]])
        for cell in ws[1]:
            cell.font = __import__("openpyxl").styles.Font(bold=True, color="FFFFFF")
            cell.fill = __import__("openpyxl").styles.PatternFill("solid", fgColor="183B35")
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = min(max(max(len(str(c.value or "")) for c in col)+2, 14), 32)
        mem = io.BytesIO()
        wb.save(mem)
        mem.seek(0)
        execute("INSERT INTO report_history(project_id,generated_by,report_type) VALUES(NULL,%s,'Excel')", (session["user_id"],))
        return send_file(mem, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                         as_attachment=True, download_name="nirmaan_project_report.xlsx")
    if kind == "pdf":
        try:
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import A4, landscape
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
            from reportlab.lib.styles import getSampleStyleSheet
        except ImportError:
            flash("Install reportlab to export PDF reports.", "warning")
            return redirect(url_for("reports"))
        mem = io.BytesIO()
        doc = SimpleDocTemplate(mem, pagesize=landscape(A4), rightMargin=24,leftMargin=24,topMargin=24,bottomMargin=24)
        styles = getSampleStyleSheet()
        data = [["Code","Project","Donor","Status","Budget","Expenditure"]]
        for r in rows:
            data.append([r["project_code"],r["project_name"],r["donor"],r["project_status"],
                         f'{float(r["approved_budget"] or 0):,.2f}',f'{float(r["expenditure"] or 0):,.2f}'])
        table = Table(data, repeatRows=1, colWidths=[65,180,150,75,90,90])
        table.setStyle(TableStyle([
            ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#183B35")),
            ("TEXTCOLOR",(0,0),(-1,0),colors.white),
            ("GRID",(0,0),(-1,-1),0.35,colors.HexColor("#DCE5E1")),
            ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#F3F7F5")]),
            ("PADDING",(0,0),(-1,-1),7),("VALIGN",(0,0),(-1,-1),"MIDDLE")
        ]))
        doc.build([Paragraph("Nirmaan CSR Project Report", styles["Title"]), Spacer(1,14), table])
        mem.seek(0)
        execute("INSERT INTO report_history(project_id,generated_by,report_type) VALUES(NULL,%s,'PDF')", (session["user_id"],))
        return send_file(mem, mimetype="application/pdf", as_attachment=True, download_name="nirmaan_project_report.pdf")
    abort(404)

@app.route("/notifications")
@login_required
def notifications():
    items = query("SELECT * FROM notifications WHERE user_id=%s ORDER BY created_at DESC LIMIT 50",
                  (session["user_id"],))
    execute("UPDATE notifications SET is_read=1 WHERE user_id=%s", (session["user_id"],))
    return render_template("notifications.html", notifications=items)

@app.errorhandler(403)
def forbidden(_):
    return render_template("error.html", code=403, message="You do not have permission to access this page."), 403

@app.errorhandler(404)
def not_found(_):
    return render_template("error.html", code=404, message="The page or record could not be found."), 404

if __name__ == "__main__":
    try:
        init_db()
        print("Database tables are ready.")

    except Error as exc:
        print("Database connection failed:", exc)
        print("Check MySQL is running and your .env/database settings are correct.")
        raise

    # Automatically open the application in the browser
    def open_browser():
        webbrowser.open_new("http://127.0.0.1:5000")

    threading.Timer(1.5, open_browser).start()

    # Start Flask application
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", "5000")),
        debug=os.getenv("FLASK_DEBUG", "1") == "1",
        use_reloader=False
    )

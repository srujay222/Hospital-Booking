from flask import Flask, render_template, request, redirect, url_for, session
import sqlite3

app = Flask(__name__)
app.secret_key = "yoursecretkey123"  # change if you want

# ========== DATABASE HELPERS ==========

def get_db():
    conn = sqlite3.connect("hospital.db")
    conn.row_factory = sqlite3.Row
    return conn

def reset_appointments_table():
    """Drop old table so wrong columns are removed."""
    conn = get_db()
    conn.execute("DROP TABLE IF EXISTS appointments;")
    conn.commit()
    conn.close()

def setup_db():
    """Create correct appointments table."""
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patientname TEXT NOT NULL,
            patientphone TEXT NOT NULL,
            patientemail TEXT,
            doctor TEXT NOT NULL,
            appointmentdate TEXT NOT NULL,
            appointmenttime TEXT NOT NULL,
            symptoms TEXT,
            status TEXT DEFAULT 'Scheduled',
            createdat TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    conn.commit()
    conn.close()

# ========== HOME / BOOKING ==========

@app.route("/")
def home():
    return render_template("home.html")

@app.route("/book", methods=["POST"])
def book_appointment():
    # Read fields exactly as in home.html
    patientname = request.form.get("patientname", "").strip()
    patientphone = request.form.get("patientphone", "").strip()
    patientemail = request.form.get("patientemail", "").strip()
    doctor = request.form.get("doctor", "").strip()
    appointmentdate = request.form.get("appointmentdate", "").strip()
    appointmenttime = request.form.get("appointmenttime", "").strip()
    symptoms = request.form.get("symptoms", "").strip()

    # DEBUG: see what actually comes from form
    print(
        "DEBUG FIELDS:",
        repr(patientname),
        repr(patientphone),
        repr(doctor),
        repr(appointmentdate),
        repr(appointmenttime),
    )

    # Validation
    if (
        not patientname
        or not patientphone
        or not doctor
        or not appointmentdate
        or not appointmenttime
    ):
        return render_template("home.html", error="Please fill all required fields")

    try:
        conn = get_db()
        conn.execute(
            """
            INSERT INTO appointments (
                patientname, patientphone, patientemail,
                doctor, appointmentdate, appointmenttime, symptoms
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                patientname,
                patientphone,
                patientemail,
                doctor,
                appointmentdate,
                appointmenttime,
                symptoms,
            ),
        )
        conn.commit()
        conn.close()
        return render_template("home.html", success="Appointment booked successfully!")
    except Exception as e:
        return render_template("home.html", error=f"Error: {str(e)}")

# ========== ADMIN AUTH ==========

@app.route("/admin-login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        password = request.form.get("password", "")
        if password == "admin123":  # simple demo password
            session["admin_logged_in"] = True
            return redirect(url_for("admin_dashboard"))
        else:
            return render_template("admin_login.html", error="Invalid password")
    return render_template("admin_login.html")

@app.route("/admin/logout")
def admin_logout():
    session.clear()
    return redirect(url_for("home"))

# ========== ADMIN DASHBOARD ==========

@app.route("/admin")
def admin_dashboard():
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    conn = get_db()
    appointments = conn.execute(
        """
        SELECT * FROM appointments
        ORDER BY appointmentdate DESC, appointmenttime DESC
        """
    ).fetchall()
    conn.close()

    total_appointments = len(appointments)
    scheduled = sum(1 for a in appointments if a["status"] == "Scheduled")
    completed = sum(1 for a in appointments if a["status"] == "Completed")
    cancelled = sum(1 for a in appointments if a["status"] == "Cancelled")

    stats = {
        "total": total_appointments,
        "scheduled": scheduled,
        "completed": completed,
        "cancelled": cancelled,
    }

    return render_template("admin.html", appointments=appointments, stats=stats)

@app.route("/admin/update/<int:appointment_id>", methods=["POST"])
def update_appointment(appointment_id):
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    status = request.form.get("status", "Scheduled")

    conn = get_db()
    conn.execute(
        "UPDATE appointments SET status = ? WHERE id = ?",
        (status, appointment_id),
    )
    conn.commit()
    conn.close()

    return redirect(url_for("admin_dashboard"))

@app.route("/admin/delete/<int:appointment_id>", methods=["POST"])
def delete_appointment(appointment_id):
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    conn = get_db()
    conn.execute("DELETE FROM appointments WHERE id = ?", (appointment_id,))
    conn.commit()
    conn.close()

    return redirect(url_for("admin_dashboard"))

@app.route("/admin/search", methods=["GET"])
def search_appointments():
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    searchquery = request.args.get("q", "").strip()
    conn = get_db()

    if searchquery:
        like_query = f"%{searchquery}%"
        appointments = conn.execute(
            """
            SELECT * FROM appointments
            WHERE patientname LIKE ?
               OR patientphone LIKE ?
               OR doctor LIKE ?
            ORDER BY appointmentdate DESC, appointmenttime DESC
            """,
            (like_query, like_query, like_query),
        ).fetchall()
    else:
        appointments = conn.execute(
            """
            SELECT * FROM appointments
            ORDER BY appointmentdate DESC, appointmenttime DESC
            """
        ).fetchall()

    conn.close()

    total_appointments = len(appointments)
    scheduled = sum(1 for a in appointments if a["status"] == "Scheduled")
    completed = sum(1 for a in appointments if a["status"] == "Completed")
    cancelled = sum(1 for a in appointments if a["status"] == "Cancelled")

    stats = {
        "total": total_appointments,
        "scheduled": scheduled,
        "completed": completed,
        "cancelled": cancelled,
    }

    return render_template(
        "admin.html",
        appointments=appointments,
        stats=stats,
        searchquery=searchquery,
    )

# ========== RUN APP ==========

if __name__ == "__main__":
    reset_appointments_table()
    setup_db()
    app.run(debug=True, port=5001)

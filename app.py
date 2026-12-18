from flask import Flask, render_template, request, redirect, url_for
import random
import mysql.connector
import os
from mysql.connector import Error

app = Flask(__name__)

# =========================================================
# DATABASE SETTINGS
# =========================================================
DB_HOST = "localhost"
DB_USER = "root"
DB_PASSWORD = "SmartQueue@123"
DB_NAME = "smartqueue"

# =========================================================
# HOSPITALS AND BANKS
# =========================================================
HOSPITAL_TABLES = {
    "City Care Hospital": "city_care_patients",
    "Bangalore General Hospital": "bangalore_general_patients",
    "Apollo Hospital": "apollo_patients",
    "Manipal Hospital": "manipal_patients",
    "Fortis Hospital": "fortis_patients",
}

BANK_TABLES = {
    "State Bank of India": "sbi_customers",
    "HDFC Bank": "hdfc_customers",
    "ICICI Bank": "icici_customers",
    "Axis Bank": "axis_customers",
    "Canara Bank": "canara_customers",
}

# =========================================================
# GOVERNMENT OPTIONS
# Keep these names identical to the values in government.html.
# The database is synchronized with this list at startup.
# =========================================================
GOVERNMENT_OFFICES = [
    "Bangalore One Centre",
    "BBMP Office",
    "Bangalore Revenue Office",
    "RTO Bangalore",
    "Taluk Office",
]

GOVERNMENT_SERVICES = {
    "Aadhaar Services": 10,
    "PAN Card Services": 12,
    "Voter ID Services": 10,
    "Revenue and Land Records": 15,
    "Birth and Death Certificates": 10,
    "Caste and Income Certificates": 12,
    "Ration Card Services": 10,
    "Pension Services": 12,
    "Driving Licence and RTO": 15,
    "Vehicle Registration": 12,
    "Vehicle Ownership Transfer": 12,
    "Municipal Services": 12,
    "Public Grievance Services": 15,
}

GOVERNMENT_DEPARTMENTS = {
    "Aadhaar Services": ["Identity Services"],
    "PAN Card Services": ["PAN Services"],
    "Voter ID Services": ["Identity Services"],
    "Revenue and Land Records": ["Revenue Department", "Taluk Revenue Department"],
    "Birth and Death Certificates": ["Civil Registration", "Health and Civil Registration"],
    "Caste and Income Certificates": ["Certificate Services"],
    "Ration Card Services": ["Social Welfare Department"],
    "Pension Services": ["Social Welfare Department"],
    "Driving Licence and RTO": ["Transport Department"],
    "Vehicle Registration": ["Vehicle Registration Department"],
    "Vehicle Ownership Transfer": ["Vehicle Transfer Department"],
    "Municipal Services": ["Municipal Administration"],
    "Public Grievance Services": ["Public Grievance Cell"],
}

GOVERNMENT_OFFICERS = {
    "Aadhaar Enrolment": ["Officer A1", "Officer A2"],
    "Aadhaar Updates": ["Officer A3"],
    "PAN Application": ["Officer P1"],
    "PAN Correction": ["Officer P2"],
    "Voter Registration": ["Officer V1"],
    "Voter ID Correction": ["Officer V2"],
    "Land Records": ["Revenue Officer 1"],
    "Revenue Department": ["Revenue Officer 2"],
    "Birth Certificate": ["Municipal Officer 1"],
    "Death Certificate": ["Municipal Officer 2"],
    "Caste Certificate": ["Certificate Officer 1"],
    "Income Certificate": ["Certificate Officer 2"],
    "New Ration Card": ["Ration Officer 1"],
    "Ration Card Updates": ["Ration Officer 2"],
    "Pension Application": ["Pension Officer 1"],
    "Pension Enquiry": ["Pension Officer 2"],
    "Driving Licence": ["RTO Officer 1"],
    "Vehicle Registration": ["RTO Officer 2"],
    "Property Tax": ["Municipal Officer 3"],
    "Trade Licence": ["Municipal Officer 4"],
    "Complaint Registration": ["Grievance Officer 1"],
    "Grievance Enquiry": ["Grievance Officer 2"],
}

HOSPITAL_SERVICE_TIMES = {
    "General Medicine": 8, "Cardiology": 10, "Orthopedics": 12,
    "Pediatrics": 8, "Dermatology": 7, "ENT": 7, "Laboratory": 5,
    "Pharmacy": 4, "Billing": 4,
}

BANK_SERVICE_TIMES = {
    "Customer Service": 8, "Cash Counter": 5,
    "Deposits and Withdrawals": 6, "Loan Services": 15,
    "ATM and Card Services": 7, "Account Opening": 12,
    "Cheque Services": 6,
}
# =========================================================
# PHARMACY SETTINGS
# =========================================================

PHARMACIES = [
    "City Pharmacy",
    "Health Plus Pharmacy",
    "Apollo Pharmacy",
    "MedPlus Pharmacy",
    "Jan Aushadhi Pharmacy"
]

PHARMACY_SERVICE_TIMES = {
    "Medicine Purchase": 5,
    "Prescription Refill": 7,
    "Order Collection": 3
}


# =========================================================
# DATABASE CONNECTION AND HELPERS
# =========================================================
def get_db():
    return mysql.connector.connect(
        host=DB_HOST,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
    )


def add_column_if_missing(cursor, table_name, column_name, column_definition):
    # Table and column names passed here are constants from this file.
    try:
        cursor.execute(
            f"ALTER TABLE `{table_name}` "
            f"ADD COLUMN `{column_name}` {column_definition}"
        )
    except Error as exc:
        if exc.errno != 1060:  # Duplicate column
            raise


def create_queue_table(cursor, table_name, fields):
    cursor.execute(f"""
        CREATE TABLE IF NOT EXISTS `{table_name}` (
            id INT AUTO_INCREMENT PRIMARY KEY,
            {fields},
            registration_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)


def initialize_database():
    # Create the database first, if needed.
    setup_db = mysql.connector.connect(
        host=DB_HOST, user=DB_USER, password=DB_PASSWORD
    )
    setup_cursor = setup_db.cursor()
    try:
        setup_cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{DB_NAME}`")
    finally:
        setup_cursor.close()
        setup_db.close()

    db = get_db()
    cursor = db.cursor(buffered=True)
    try:
        # -------------------- HOSPITAL --------------------
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS hospitals (
                id INT AUTO_INCREMENT PRIMARY KEY,
                hospital_name VARCHAR(100) NOT NULL,
                location VARCHAR(150),
                contact VARCHAR(20)
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS all_patients (
                id INT AUTO_INCREMENT PRIMARY KEY,
                hospital_name VARCHAR(100) NOT NULL,
                patient_name VARCHAR(100) NOT NULL,
                token VARCHAR(20) NOT NULL,
                department VARCHAR(100) NOT NULL,
                doctor_name VARCHAR(100) NOT NULL,
                queue_level VARCHAR(20),
                waiting_time INT,
                people_ahead INT,
                queue_duration INT,
                service_minutes INT,
                status VARCHAR(20) DEFAULT 'Waiting',
                registration_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        hospital_fields = """
            token VARCHAR(20) NOT NULL,
            patient_name VARCHAR(100) NOT NULL,
            department VARCHAR(100) NOT NULL,
            doctor_name VARCHAR(100) NOT NULL,
            queue_level VARCHAR(20),
            waiting_time INT,
            people_ahead INT,
            queue_duration INT,
            service_minutes INT,
            status VARCHAR(20) DEFAULT 'Waiting'
        """
        for table in HOSPITAL_TABLES.values():
            create_queue_table(cursor, table, hospital_fields)

        for table in ["all_patients", *HOSPITAL_TABLES.values()]:
            for column, definition in [
                ("people_ahead", "INT"),
                ("queue_duration", "INT"),
                ("service_minutes", "INT"),
                ("status", "VARCHAR(20) DEFAULT 'Waiting'"),
            ]:
                add_column_if_missing(cursor, table, column, definition)

        cursor.execute("SELECT COUNT(*) FROM hospitals")
        if cursor.fetchone()[0] == 0:
            cursor.executemany("""
                INSERT INTO hospitals (hospital_name, location, contact)
                VALUES (%s, %s, %s)
            """, [
                ("City Care Hospital", "Bangalore", "9876543210"),
                ("Bangalore General Hospital", "Bangalore", "9876543211"),
                ("Apollo Hospital", "Bangalore", "9876543212"),
                ("Manipal Hospital", "Bangalore", "9876543213"),
                ("Fortis Hospital", "Bangalore", "9876543214"),
            ])

        # -------------------- BANK --------------------
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS all_bank_customers (
                id INT AUTO_INCREMENT PRIMARY KEY,
                bank_name VARCHAR(100) NOT NULL,
                customer_name VARCHAR(100) NOT NULL,
                token VARCHAR(20) NOT NULL,
                service VARCHAR(100) NOT NULL,
                officer_name VARCHAR(100) NOT NULL,
                queue_level VARCHAR(20),
                waiting_time INT,
                people_ahead INT,
                queue_duration INT,
                service_minutes INT,
                status VARCHAR(20) DEFAULT 'Waiting',
                registration_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        bank_fields = """
            token VARCHAR(20) NOT NULL,
            customer_name VARCHAR(100) NOT NULL,
            service VARCHAR(100) NOT NULL,
            officer_name VARCHAR(100) NOT NULL,
            queue_level VARCHAR(20),
            waiting_time INT,
            people_ahead INT,
            queue_duration INT,
            service_minutes INT,
            status VARCHAR(20) DEFAULT 'Waiting'
        """
        for table in BANK_TABLES.values():
            create_queue_table(cursor, table, bank_fields)

        for table in ["all_bank_customers", *BANK_TABLES.values()]:
            for column, definition in [
                ("people_ahead", "INT"),
                ("queue_duration", "INT"),
                ("service_minutes", "INT"),
                ("status", "VARCHAR(20) DEFAULT 'Waiting'"),
            ]:
                add_column_if_missing(cursor, table, column, definition)

        # -------------------- GOVERNMENT --------------------
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS government_offices (
                id INT AUTO_INCREMENT PRIMARY KEY,
                office_name VARCHAR(150) NOT NULL UNIQUE,
                location VARCHAR(150),
                office_type VARCHAR(100)
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS government_services (
                id INT AUTO_INCREMENT PRIMARY KEY,
                service_name VARCHAR(150) NOT NULL,
                department VARCHAR(150) NOT NULL,
                default_service_minutes INT NOT NULL DEFAULT 10,
                UNIQUE KEY uq_service_department (service_name, department)
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS government_officers (
                id INT AUTO_INCREMENT PRIMARY KEY,
                officer_name VARCHAR(100) NOT NULL,
                department VARCHAR(150) NOT NULL,
                available_days VARCHAR(100) DEFAULT 'Monday-Saturday',
                available_timings VARCHAR(100) DEFAULT '9:00 AM - 5:00 PM'
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS government_counters (
                id INT AUTO_INCREMENT PRIMARY KEY,
                office_name VARCHAR(150) NOT NULL,
                department VARCHAR(150) NOT NULL,
                counter_name VARCHAR(100) NOT NULL,
                officer_name VARCHAR(100) NOT NULL
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS all_government_tokens (
                id INT AUTO_INCREMENT PRIMARY KEY,
                citizen_name VARCHAR(100) NOT NULL,
                token VARCHAR(20) NOT NULL UNIQUE,
                office_name VARCHAR(150) NOT NULL,
                service VARCHAR(150) NOT NULL,
                department VARCHAR(150) NOT NULL,
                counter_name VARCHAR(100) NOT NULL,
                officer_name VARCHAR(100) NOT NULL,
                queue_level VARCHAR(20),
                waiting_time INT,
                people_ahead INT,
                queue_duration INT,
                service_minutes INT,
                status VARCHAR(20) DEFAULT 'Waiting',
                registration_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        for column, definition in [
            ("people_ahead", "INT"),
            ("queue_duration", "INT"),
            ("service_minutes", "INT"),
            ("status", "VARCHAR(20) DEFAULT 'Waiting'"),
        ]:
            add_column_if_missing(
                cursor, "all_government_tokens", column, definition
            )

        # Upsert offices every startup. This repairs old database values and
        # ensures the names match the HTML dropdown values above.
        office_types = {
            "Bangalore One Centre": "Citizen Services",
            "BBMP Office": "Municipal Services",
            "Bangalore Revenue Office": "Revenue",
            "RTO Bangalore": "Transport",
            "Taluk Office": "Revenue",
        }
        for office, office_type in office_types.items():
            cursor.execute("""
                INSERT INTO government_offices (office_name, location, office_type)
                VALUES (%s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    location = VALUES(location),
                    office_type = VALUES(office_type)
            """, (office, "Bangalore", office_type))

        # Insert/update the supported services and departments.
        service_rows = []
        for service, minutes in GOVERNMENT_SERVICES.items():
            for department in GOVERNMENT_DEPARTMENTS.get(service, ["General"]):
                service_rows.append((service, department, minutes))
        cursor.executemany("""
            INSERT INTO government_services
                (service_name, department, default_service_minutes)
            VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE
                default_service_minutes = VALUES(default_service_minutes)
        """, service_rows)

        # Ensure each office has a counter for every department/officer.
        # Use SELECT-before-INSERT to avoid duplicating existing demo counters.
        for office in GOVERNMENT_OFFICES:
            for departments in GOVERNMENT_DEPARTMENTS.values():
                for department in departments:
                    officers = GOVERNMENT_OFFICERS.get(
                        department, ["Service Officer"]
                    )
                    for index, officer in enumerate(officers, start=1):
                        cursor.execute("""
                            SELECT id FROM government_officers
                            WHERE officer_name=%s AND department=%s
                            LIMIT 1
                        """, (officer, department))
                        if cursor.fetchone() is None:
                            cursor.execute("""
                                INSERT INTO government_officers
                                    (officer_name, department, available_days, available_timings)
                                VALUES (%s, %s, %s, %s)
                            """, (officer, department, "Monday-Saturday",
                                  "9:00 AM - 5:00 PM"))

                        cursor.execute("""
                            SELECT id FROM government_counters
                            WHERE office_name=%s AND department=%s
                              AND counter_name=%s AND officer_name=%s
                            LIMIT 1
                        """, (office, department, f"Counter {index}", officer))
                        if cursor.fetchone() is None:
                            cursor.execute("""
                                INSERT INTO government_counters
                                    (office_name, department, counter_name, officer_name)
                                VALUES (%s, %s, %s, %s)
                            """, (office, department, f"Counter {index}", officer))
                                 # -------------------- PHARMACY --------------------
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS pharmacy_tokens (
                id INT AUTO_INCREMENT PRIMARY KEY,
                token VARCHAR(30) NOT NULL UNIQUE,
                customer_name VARCHAR(100) NOT NULL,
                pharmacy_name VARCHAR(150) NOT NULL,
                service_type VARCHAR(100) NOT NULL,
                prescription_number VARCHAR(100),
                items_count INT NOT NULL,
                counter_number VARCHAR(30),
                queue_level VARCHAR(20),
                waiting_time INT,
                people_ahead INT,
                queue_duration INT,
                service_minutes INT,
                status VARCHAR(20) DEFAULT 'Waiting',
                order_status VARCHAR(30) DEFAULT 'Preparing',
                registration_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)   

        db.commit()
        print("=" * 45)
        print("SmartQueue database initialized successfully.")
        print("Hospital tables are ready.")
        print("Bank tables are ready.")
        print("Government tables are ready.")
        print("=" * 45)
    except Exception:
        db.rollback()
        raise
    finally:
        cursor.close()
        db.close()


# =========================================================
# QUEUE PREDICTION HELPERS
# =========================================================
def calculate_queue(people_ahead, average_service_time):
    waiting_time = people_ahead * average_service_time
    if people_ahead <= 10:
        level, css_class = "Low", "queue-low"
        duration = max(15, average_service_time * 5)
    elif people_ahead <= 20:
        level, css_class = "Medium", "queue-medium"
        duration = (people_ahead - 10) * average_service_time
    else:
        level, css_class = "High", "queue-high"
        duration = (people_ahead - 10) * average_service_time
    return people_ahead, average_service_time, waiting_time, level, css_class, duration


def get_hospital_prediction(table_name, department):
    db = get_db()
    cursor = db.cursor(buffered=True)
    try:
        cursor.execute(
            f"SELECT COUNT(*) FROM `{table_name}` WHERE status='Waiting'"
        )
        ahead = cursor.fetchone()[0]
        cursor.execute(f"""
            SELECT AVG(service_minutes) FROM `{table_name}`
            WHERE department=%s AND service_minutes IS NOT NULL AND service_minutes>0
        """, (department,))
        average = cursor.fetchone()[0]
        average = HOSPITAL_SERVICE_TIMES.get(department, 7) if average is None else max(1, round(float(average)))
        return calculate_queue(ahead, average)
    finally:
        cursor.close()
        db.close()


def get_bank_prediction(table_name, service):
    db = get_db()
    cursor = db.cursor(buffered=True)
    try:
        cursor.execute(
            f"SELECT COUNT(*) FROM `{table_name}` WHERE status='Waiting'"
        )
        ahead = cursor.fetchone()[0]
        cursor.execute(f"""
            SELECT AVG(service_minutes) FROM `{table_name}`
            WHERE service=%s AND service_minutes IS NOT NULL AND service_minutes>0
        """, (service,))
        average = cursor.fetchone()[0]
        average = BANK_SERVICE_TIMES.get(service, 6) if average is None else max(1, round(float(average)))
        return calculate_queue(ahead, average)
    finally:
        cursor.close()
        db.close()


def get_government_prediction(office_name, service, counter_name):
    db = get_db()
    cursor = db.cursor(buffered=True)
    try:
        cursor.execute("""
            SELECT COUNT(*) FROM all_government_tokens
            WHERE status='Waiting' AND office_name=%s AND service=%s
              AND counter_name=%s
        """, (office_name, service, counter_name))
        ahead = cursor.fetchone()[0]
        cursor.execute("""
            SELECT AVG(service_minutes) FROM all_government_tokens
            WHERE office_name=%s AND service=%s AND counter_name=%s
              AND service_minutes IS NOT NULL AND service_minutes>0
        """, (office_name, service, counter_name))
        average = cursor.fetchone()[0]
        average = GOVERNMENT_SERVICES.get(service, 10) if average is None else max(1, round(float(average)))
        return calculate_queue(ahead, average)
    finally:
        cursor.close()
        db.close()


def make_unique_token(prefix, table_name):
    db = get_db()
    cursor = db.cursor(buffered=True)
    try:
        for _ in range(1000):
            token = prefix + str(random.randint(1, 999999))
            cursor.execute(f"SELECT id FROM `{table_name}` WHERE token=%s", (token,))
            if cursor.fetchone() is None:
                return token
        raise RuntimeError("Could not generate a unique token. Please try again.")
    finally:
        cursor.close()
        db.close()


# =========================================================
# HOME AND HOSPITAL ROUTES
# =========================================================
@app.route("/")
def home():
    return render_template("index.html")


@app.route("/hospital")
def hospital():
    return render_template("hospital.html")


@app.route("/generate_hospital_token", methods=["POST"])
def generate_hospital_token():
    patient_name = request.form.get("patient_name", "").strip()
    hospital_name = request.form.get("hospital_name", "").strip()
    department = request.form.get("department", "").strip()
    doctor_name = request.form.get("doctor_name", "").strip()
    if not all([patient_name, hospital_name, department, doctor_name]):
        return "Please complete all hospital registration fields.", 400
    table = HOSPITAL_TABLES.get(hospital_name)
    if not table:
        return "Invalid hospital selected.", 400
    token = make_unique_token("H", table)
    ahead, avg, wait, level, css_class, duration = get_hospital_prediction(table, department)
    return render_template(
        "hospital_queue.html", token=token, patient_name=patient_name,
        hospital_name=hospital_name, department=department, doctor_name=doctor_name,
        queue_level=level, queue_class=css_class, people_ahead=ahead,
        waiting_time=wait, queue_duration=duration, average_service_time=avg
    )


@app.route("/register_hospital_token", methods=["POST"])
def register_hospital_token():
    token = request.form.get("token", "").strip()
    patient_name = request.form.get("patient_name", "").strip()
    hospital_name = request.form.get("hospital_name", "").strip()
    department = request.form.get("department", "").strip()
    doctor_name = request.form.get("doctor_name", "").strip()
    level = request.form.get("queue_level", "Low")
    try:
        wait = int(request.form.get("waiting_time") or 0)
        ahead = int(request.form.get("people_ahead") or 0)
        duration = int(request.form.get("queue_duration") or 0)
    except ValueError:
        return "Invalid queue information.", 400
    table = HOSPITAL_TABLES.get(hospital_name)
    if not table:
        return "Invalid hospital selected.", 400
    if not all([token, patient_name, department, doctor_name]):
        return "Missing hospital registration information.", 400
    minutes = HOSPITAL_SERVICE_TIMES.get(department, 7)
    db = get_db()
    cursor = db.cursor()
    try:
        cursor.execute(f"""
            INSERT INTO `{table}`
            (token, patient_name, department, doctor_name, queue_level,
             waiting_time, people_ahead, queue_duration, service_minutes, status)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,'Waiting')
        """, (token, patient_name, department, doctor_name, level, wait, ahead, duration, minutes))
        cursor.execute("""
            INSERT INTO all_patients
            (hospital_name, patient_name, token, department, doctor_name,
             queue_level, waiting_time, people_ahead, queue_duration, service_minutes, status)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'Waiting')
        """, (hospital_name, patient_name, token, department, doctor_name, level, wait, ahead, duration, minutes))
        db.commit()
    except Error as exc:
        db.rollback()
        return f"Database error: {exc}", 500
    finally:
        cursor.close()
        db.close()
    return render_template(
        "hospital_reg.html", token=token, patient_name=patient_name,
        hospital_name=hospital_name, department=department, doctor_name=doctor_name,
        queue_level=level, waiting_time=wait
    )


# =========================================================
# BANK ROUTES
# =========================================================
@app.route("/bank")
def bank():
    return render_template("bank.html")


@app.route("/generate_bank_token", methods=["POST"])
def generate_bank_token():
    customer_name = request.form.get("customer_name", "").strip()
    bank_name = request.form.get("bank_name", "").strip()
    service = request.form.get("service", "").strip()
    officer_name = request.form.get("officer_name", "").strip()
    if not all([customer_name, bank_name, service, officer_name]):
        return "Please complete all bank registration fields.", 400
    table = BANK_TABLES.get(bank_name)
    if not table:
        return "Invalid bank selected.", 400
    token = make_unique_token("B", table)
    ahead, avg, wait, level, css_class, duration = get_bank_prediction(table, service)
    return render_template(
        "bank_queue.html", token=token, customer_name=customer_name,
        bank_name=bank_name, service=service, officer_name=officer_name,
        queue_level=level, queue_class=css_class, people_ahead=ahead,
        waiting_time=wait, queue_duration=duration, average_service_time=avg
    )


@app.route("/register_bank_token", methods=["POST"])
def register_bank_token():
    token = request.form.get("token", "").strip()
    customer_name = request.form.get("customer_name", "").strip()
    bank_name = request.form.get("bank_name", "").strip()
    service = request.form.get("service", "").strip()
    officer_name = request.form.get("officer_name", "").strip()
    level = request.form.get("queue_level", "Low")
    try:
        wait = int(request.form.get("waiting_time") or 0)
        ahead = int(request.form.get("people_ahead") or 0)
        duration = int(request.form.get("queue_duration") or 0)
    except ValueError:
        return "Invalid queue information.", 400
    table = BANK_TABLES.get(bank_name)
    if not table:
        return "Invalid bank selected.", 400
    if not all([token, customer_name, service, officer_name]):
        return "Missing bank registration information.", 400
    minutes = BANK_SERVICE_TIMES.get(service, 6)
    db = get_db()
    cursor = db.cursor()
    try:
        cursor.execute(f"""
            INSERT INTO `{table}`
            (token, customer_name, service, officer_name, queue_level,
             waiting_time, people_ahead, queue_duration, service_minutes, status)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,'Waiting')
        """, (token, customer_name, service, officer_name, level, wait, ahead, duration, minutes))
        cursor.execute("""
            INSERT INTO all_bank_customers
            (bank_name, customer_name, token, service, officer_name, queue_level,
             waiting_time, people_ahead, queue_duration, service_minutes, status)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'Waiting')
        """, (bank_name, customer_name, token, service, officer_name, level, wait, ahead, duration, minutes))
        db.commit()
    except Error as exc:
        db.rollback()
        return f"Database error: {exc}", 500
    finally:
        cursor.close()
        db.close()
    return render_template(
        "bank_reg.html", token=token, customer_name=customer_name,
        bank_name=bank_name, service=service, officer_name=officer_name,
        queue_level=level, waiting_time=wait
    )


# =========================================================
# GOVERNMENT ROUTES
# =========================================================
@app.route("/government")
def government():
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT office_name, location, office_type
            FROM government_offices ORDER BY office_name
        """)
        offices = cursor.fetchall()
        cursor.execute("""
            SELECT service_name, department, default_service_minutes
            FROM government_services ORDER BY service_name, department
        """)
        services = cursor.fetchall()
        cursor.execute("""
            SELECT office_name, department, counter_name, officer_name
            FROM government_counters ORDER BY office_name, department, counter_name
        """)
        counters = cursor.fetchall()
    finally:
        cursor.close()
        db.close()
    return render_template(
        "government.html", offices=offices, services=services,
        departments=GOVERNMENT_DEPARTMENTS, counters=counters
    )


@app.route("/generate_government_token", methods=["POST"])
def generate_government_token():
    # Read all form fields first. Do not validate variables before assigning them.
    citizen_name = request.form.get("citizen_name", "").strip()
    office_name = request.form.get("office_name", "").strip()
    service = request.form.get("service", "").strip()
    department = request.form.get("department", "").strip()
    counter_name = request.form.get("counter_name", "").strip()
    officer_name = request.form.get("officer_name", "").strip()

    if not all([citizen_name, office_name, service, department, counter_name, officer_name]):
        return "Please complete all government service fields.", 400

    # Validate against the exact options supported by this application.
    if office_name not in GOVERNMENT_OFFICES:
        return f"Invalid government office selected: {office_name!r}. Please choose an office from the dropdown.", 400
    if service not in GOVERNMENT_SERVICES:
        return "Invalid government service selected.", 400
    if department not in GOVERNMENT_DEPARTMENTS.get(service, []):
        return "Invalid department for the selected service.", 400

    # Confirm that the counter/officer combination exists for the selected office.
    db = get_db()
    cursor = db.cursor(buffered=True)
    try:
        cursor.execute("""
            SELECT id FROM government_counters
            WHERE office_name=%s AND department=%s
              AND counter_name=%s AND officer_name=%s
            LIMIT 1
        """, (office_name, department, counter_name, officer_name))
        if cursor.fetchone() is None:
            # HTML dropdown labels may differ from the old demo labels in MySQL.
            # Keep the selected counter/officer linked to the valid office and department.
            cursor.execute("""
                SELECT id FROM government_officers
                WHERE officer_name=%s AND department=%s
                LIMIT 1
            """, (officer_name, department))
            if cursor.fetchone() is None:
                cursor.execute("""
                    INSERT INTO government_officers
                        (officer_name, department, available_days, available_timings)
                    VALUES (%s, %s, %s, %s)
                """, (officer_name, department, "Monday-Saturday",
                      "9:00 AM - 5:00 PM"))

            cursor.execute("""
                INSERT INTO government_counters
                    (office_name, department, counter_name, officer_name)
                VALUES (%s, %s, %s, %s)
            """, (office_name, department, counter_name, officer_name))

        token = None
        for _ in range(1000):
            candidate = "G" + str(random.randint(100, 999999))
            cursor.execute(
                "SELECT id FROM all_government_tokens WHERE token=%s",
                (candidate,)
            )
            if cursor.fetchone() is None:
                token = candidate
                break
        if token is None:
            db.rollback()
            return "Could not generate a token. Please try again.", 500

        # Save any newly created counter/officer records before leaving this route.
        db.commit()
    except Error as exc:
        db.rollback()
        return f"Database error while generating government token: {exc}", 500
    finally:
        cursor.close()
        db.close()

    ahead, avg, wait, level, css_class, duration = get_government_prediction(
        office_name, service, counter_name
    )
    return render_template(
        "government_queue.html", token=token, citizen_name=citizen_name,
        office_name=office_name, service=service, department=department,
        counter_name=counter_name, officer_name=officer_name,
        queue_level=level, queue_class=css_class, people_ahead=ahead,
        waiting_time=wait, queue_duration=duration, average_service_time=avg
    )


@app.route("/register_government_token", methods=["POST"])
def register_government_token():
    token = request.form.get("token", "").strip()
    citizen_name = request.form.get("citizen_name", "").strip()
    office_name = request.form.get("office_name", "").strip()
    service = request.form.get("service", "").strip()
    department = request.form.get("department", "").strip()
    counter_name = request.form.get("counter_name", "").strip()
    officer_name = request.form.get("officer_name", "").strip()
    level = request.form.get("queue_level", "Low")
    try:
        wait = int(request.form.get("waiting_time") or 0)
        ahead = int(request.form.get("people_ahead") or 0)
        duration = int(request.form.get("queue_duration") or 0)
    except ValueError:
        return "Invalid queue information.", 400

    if not all([token, citizen_name, office_name, service, department, counter_name, officer_name]):
        return "Missing government registration information.", 400
    if office_name not in GOVERNMENT_OFFICES:
        return f"Invalid government office selected: {office_name!r}.", 400
    if service not in GOVERNMENT_SERVICES:
        return "Invalid government service selected.", 400
    if department not in GOVERNMENT_DEPARTMENTS.get(service, []):
        return "Invalid department for the selected service.", 400

    # Ensure the posted counter/officer pair is valid, too.
    db = get_db()
    cursor = db.cursor()
    try:
        cursor.execute("""
            SELECT id FROM government_counters
            WHERE office_name=%s AND department=%s
              AND counter_name=%s AND officer_name=%s
            LIMIT 1
        """, (office_name, department, counter_name, officer_name))
        if cursor.fetchone() is None:
            return "Invalid counter or officer selected.", 400

        cursor.execute("SELECT id FROM all_government_tokens WHERE token=%s LIMIT 1", (token,))
        if cursor.fetchone() is not None:
            return "This token has already been registered. Please generate a new token.", 409

        minutes = GOVERNMENT_SERVICES.get(service, 10)
        cursor.execute("""
            INSERT INTO all_government_tokens
            (citizen_name, token, office_name, service, department,
             counter_name, officer_name, queue_level, waiting_time,
             people_ahead, queue_duration, service_minutes, status)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'Waiting')
        """, (citizen_name, token, office_name, service, department,
              counter_name, officer_name, level, wait, ahead, duration, minutes))
        db.commit()
    except Error as exc:
        db.rollback()
        return f"Database error: {exc}", 500
    finally:
        cursor.close()
        db.close()

    return render_template(
        "government_reg.html", token=token, citizen_name=citizen_name,
        office_name=office_name, service=service, department=department,
        counter_name=counter_name, officer_name=officer_name,
        queue_level=level, waiting_time=wait, people_ahead=ahead
    )
# ================= RESTAURANT MODULE =================

from datetime import datetime, timedelta

RESTAURANTS = [
    "Adyar Ananda Bhavan (A2B)",
    "Empire Restaurant",
    "Vidyarthi Bhavan",
    "Truffles",
    "Meghana Foods",
    "Nagarjuna",
    "MTR"
]


def ensure_restaurant_table():
    """Create restaurant token/table inventory and seed demo tables once."""
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS restaurant_tokens (
                id INT AUTO_INCREMENT PRIMARY KEY,
                token VARCHAR(20) NOT NULL UNIQUE,
                restaurant VARCHAR(120) NOT NULL,
                customer_name VARCHAR(120) NOT NULL,
                guests INT NOT NULL,
                food_name VARCHAR(200) NOT NULL,
                arrival_time TIME NOT NULL,
                table_number VARCHAR(20) NULL,
                status VARCHAR(20) NOT NULL DEFAULT 'Waiting',
                rush_level VARCHAR(20) NOT NULL,
                wait_minutes INT NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS restaurant_tables (
                id INT AUTO_INCREMENT PRIMARY KEY,
                restaurant VARCHAR(120) NOT NULL,
                table_number INT NOT NULL,
                capacity INT NOT NULL,
                status VARCHAR(20) NOT NULL DEFAULT 'Available',
                UNIQUE KEY unique_restaurant_table (restaurant, table_number)
            ) ENGINE=InnoDB
        """)
        # Demo inventory: table capacities 2, 4, 4 and 6 for each restaurant.
        # Replace with the restaurant's real inventory when known.
        for restaurant_name in RESTAURANTS:
            cursor.executemany("""
                INSERT IGNORE INTO restaurant_tables
                    (restaurant, table_number, capacity, status)
                VALUES (%s, %s, %s, 'Available')
            """, [(restaurant_name, 1, 2), (restaurant_name, 2, 4),
                  (restaurant_name, 3, 4), (restaurant_name, 4, 6)])
        conn.commit()
    finally:
        cursor.close()
        conn.close()


def get_available_restaurant_tables(restaurant_name, guests):
    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT table_number, capacity
            FROM restaurant_tables
            WHERE restaurant = %s
              AND capacity >= %s
              AND status = 'Available'
            ORDER BY capacity ASC, table_number ASC
        """, (restaurant_name, guests))

        return cursor.fetchall()

    finally:
        cursor.close()
        conn.close()


def reserve_selected_restaurant_table(
    cursor, restaurant_name, guests, selected_table
):
    cursor.execute("""
        SELECT id, table_number
        FROM restaurant_tables
        WHERE restaurant = %s
          AND table_number = %s
          AND capacity >= %s
          AND status = 'Available'
        LIMIT 1
        FOR UPDATE
    """, (restaurant_name, selected_table, guests))

    table = cursor.fetchone()

    if not table:
        return None

    cursor.execute("""
        UPDATE restaurant_tables
        SET status = 'Occupied'
        WHERE id = %s AND status = 'Available'
    """, (table[0],))

    if cursor.rowcount != 1:
        return None

    return str(table[1])


def get_restaurant_prediction(restaurant, guests, arrival_time):
    """Estimate queue and show a non-reserving preview of table availability."""
    ensure_restaurant_table()
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT COUNT(*) AS people_waiting
            FROM restaurant_tokens
            WHERE restaurant = %s AND status = 'Waiting'
              AND HOUR(arrival_time) = HOUR(%s)
        """, (restaurant, arrival_time))
        row = cursor.fetchone()
        people_ahead = row["people_waiting"] if row else 0
        cursor.execute("""
            SELECT table_number FROM restaurant_tables
            WHERE restaurant = %s AND capacity >= %s AND status = 'Available'
            ORDER BY capacity ASC, table_number ASC LIMIT 1
        """, (restaurant, guests))
        table = cursor.fetchone()
    finally:
        cursor.close()
        conn.close()

    rush = "Low" if people_ahead <= 4 else "Medium" if people_ahead <= 10 else "Heavy"
    wait_minutes = people_ahead * 5
    table_minutes = wait_minutes + 30
    arrival_dt = datetime.strptime(arrival_time, "%H:%M")
    free_dt = arrival_dt + timedelta(minutes=table_minutes)
    table_number = str(table["table_number"]) if table else None
    seat_status = "Suitable table currently available" if table else "Pending assignment - no suitable table available"
    return {
        "restaurant": restaurant, "people_ahead": people_ahead, "rush": rush,
        "wait_minutes": wait_minutes, "free_time": free_dt.strftime("%I:%M %p"),
        "seat_status": seat_status, "table_number": table_number
    }


@app.route("/restaurant")
def restaurant():
    ensure_restaurant_table()

    return render_template(
        "restaurant.html",
        restaurants=RESTAURANTS,
        prediction=None,
        registered=None,
        form_data=None,
        message=None,
        error=None
    )

@app.route("/check_restaurant_queue", methods=["POST"])
def check_restaurant_queue():
    restaurant_name = request.form.get("restaurant", "").strip()
    customer_name = request.form.get("customer_name", "").strip()
    food_name = request.form.get("food_name", "").strip()
    arrival_time = request.form.get("arrival_time", "").strip()

    try:
        guests = int(request.form.get("guests", "0"))
    except ValueError:
        guests = 0

    form_data = {
        "restaurant": restaurant_name,
        "customer_name": customer_name,
        "food_name": food_name,
        "arrival_time": arrival_time,
        "guests": guests
    }

    if (
        restaurant_name not in RESTAURANTS
        or not customer_name
        or not food_name
        or not 1 <= guests <= 8
    ):
        return render_template(
            "restaurant.html",
            restaurants=RESTAURANTS,
            form_data=form_data,
            prediction=None,
            registered=None,
            message=None,
            error="Please enter valid customer and restaurant details."
        )

    try:
        datetime.strptime(arrival_time, "%H:%M")
    except ValueError:
        return render_template(
            "restaurant.html",
            restaurants=RESTAURANTS,
            form_data=form_data,
            prediction=None,
            registered=None,
            message=None,
            error="Please select a valid arrival time."
        )

    prediction = get_restaurant_prediction(
        restaurant_name, guests, arrival_time
    )
    available_tables = get_available_restaurant_tables(
    restaurant_name, guests
)

    return render_template(
        "restaurant.html",
        restaurants=RESTAURANTS,
        form_data=form_data,
        prediction=prediction,
        registered=None,
        message=None,
        available_tables=available_tables,
        error=None
    )


@app.route("/register_restaurant_token", methods=["POST"])
def register_restaurant_token():
    restaurant_name = request.form.get("restaurant", "").strip()
    customer_name = request.form.get("customer_name", "").strip()
    food_name = request.form.get("food_name", "").strip()
    arrival_time = request.form.get("arrival_time", "").strip()
    try:
        guests = int(request.form.get("guests", "0"))
        datetime.strptime(arrival_time, "%H:%M")
    except (ValueError, TypeError):
        guests, arrival_time = 0, ""

    form_data = {"restaurant": restaurant_name, "customer_name": customer_name,
                 "food_name": food_name, "arrival_time": arrival_time, "guests": guests}
    if (restaurant_name not in RESTAURANTS or not customer_name or not food_name
            or not 1 <= guests <= 8 or not arrival_time):
        return render_template("restaurant.html", restaurants=RESTAURANTS,
            form_data=form_data, prediction=None, registered=None, message=None,
            error="Invalid registration details. Please check your entries.")

    ensure_restaurant_table()
    prediction = get_restaurant_prediction(restaurant_name, guests, arrival_time)
    conn = get_db()
    cursor = conn.cursor()
  
    try:
        conn.start_transaction()

        selected_table = request.form.get("table_number", "").strip()
        table_number = None

        # Reserve the selected table
        if selected_table:
            table_number = reserve_selected_restaurant_table(
                cursor,
                restaurant_name,
                guests,
                selected_table
            )

            if table_number is None:
                conn.rollback()
                return "This table is no longer available. Please select another table.", 409

        # Generate a unique token
        token = None

        for _ in range(10):
            candidate = (
                "R-" + datetime.now().strftime("%H%M%S")
                + str(random.randint(10, 99))
            )

            cursor.execute(
                "SELECT id FROM restaurant_tokens WHERE token = %s",
                (candidate,)
            )

            if cursor.fetchone() is None:
                token = candidate
                break

        if token is None:
            raise RuntimeError("Could not generate a unique restaurant token.")

        # Insert restaurant token
        cursor.execute("""
            INSERT INTO restaurant_tokens
                (token, restaurant, customer_name, guests, food_name,
                 arrival_time, table_number, status, rush_level, wait_minutes)
            VALUES (%s, %s, %s, %s, %s, %s, %s, 'Waiting', %s, %s)
        """, (
            token, restaurant_name, customer_name, guests, food_name,
            arrival_time, table_number,
            prediction["rush"], prediction["wait_minutes"]
        ))

        conn.commit()

        registered = {
            "token": token,
            "restaurant": restaurant_name,
            "customer_name": customer_name,
            "food_name": food_name,
            "guests": guests,
            "table_number": table_number,
            "arrival_time": arrival_time,
            "rush": prediction["rush"],
            "wait_minutes": prediction["wait_minutes"],
            "free_time": prediction["free_time"]
        }

        message = (
            f"Token registered successfully. Table {table_number} assigned."
            if table_number else
            "Token registered successfully. No suitable table is available; assignment is pending."
        )

        return render_template(
            "restaurant.html",
            restaurants=RESTAURANTS,
            form_data=form_data,
            prediction=None,
            registered=registered,
            message=message,
            error=None
        )

    except Exception:
        conn.rollback()
        app.logger.exception("Restaurant token registration failed")

        return render_template(
            "restaurant.html",
            restaurants=RESTAURANTS,
            form_data=form_data,
            prediction=prediction,
            registered=None,
            message=None,
            error="Could not register your token. Check the terminal for the database error and try again."
        ), 500

    finally:
        cursor.close()
        conn.close()



@app.route("/release_restaurant_table/<int:token_id>", methods=["POST"])
def release_restaurant_table(token_id):
    """Staff action: mark a restaurant token served and free its assigned table."""
    ensure_restaurant_table()
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        conn.start_transaction()
        cursor.execute("SELECT restaurant, table_number FROM restaurant_tokens WHERE id=%s FOR UPDATE", (token_id,))
        token_row = cursor.fetchone()
        if not token_row:
            conn.rollback()
            return "Restaurant token not found.", 404
        cursor.execute("UPDATE restaurant_tokens SET status='Served' WHERE id=%s", (token_id,))
        if token_row["table_number"] is not None:
            cursor.execute("""UPDATE restaurant_tables SET status='Available'
                WHERE restaurant=%s AND table_number=%s""",
                (token_row["restaurant"], int(token_row["table_number"])))
        conn.commit()
    except Exception:
        conn.rollback()
        app.logger.exception("Could not release restaurant table")
        return "Could not release restaurant table.", 500
    finally:
        cursor.close()
        conn.close()
    return redirect(url_for("admin"))

# =========================================================
# ADMIN DASHBOARD
# =========================================================
@app.route("/admin")
def admin():
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        def count_query(query):
            cursor.execute(query)
            return cursor.fetchone()["total"]

        total_patients = count_query("SELECT COUNT(*) AS total FROM all_patients")
        waiting_patients = count_query("SELECT COUNT(*) AS total FROM all_patients WHERE status='Waiting'")
        served_patients = count_query("SELECT COUNT(*) AS total FROM all_patients WHERE status='Served'")
        total_customers = count_query("SELECT COUNT(*) AS total FROM all_bank_customers")
        waiting_customers = count_query("SELECT COUNT(*) AS total FROM all_bank_customers WHERE status='Waiting'")
        served_customers = count_query("SELECT COUNT(*) AS total FROM all_bank_customers WHERE status='Served'")
        total_citizens = count_query("SELECT COUNT(*) AS total FROM all_government_tokens")
        waiting_citizens = count_query("SELECT COUNT(*) AS total FROM all_government_tokens WHERE status='Waiting'")
        served_citizens = count_query("SELECT COUNT(*) AS total FROM all_government_tokens WHERE status='Served'")

        cursor.execute("""
            SELECT queue_level, COUNT(*) AS total FROM all_patients
            WHERE status='Waiting' GROUP BY queue_level
        """)
        hospital_queue_counts = cursor.fetchall()
        cursor.execute("""
            SELECT queue_level, COUNT(*) AS total FROM all_bank_customers
            WHERE status='Waiting' GROUP BY queue_level
        """)
        bank_queue_counts = cursor.fetchall()
        cursor.execute("""
            SELECT queue_level, COUNT(*) AS total FROM all_government_tokens
            WHERE status='Waiting' GROUP BY queue_level
        """)
        government_queue_counts = cursor.fetchall()
        cursor.execute("SELECT * FROM all_patients ORDER BY registration_date DESC LIMIT 100")
        patients = cursor.fetchall()
        cursor.execute("SELECT * FROM all_bank_customers ORDER BY registration_date DESC LIMIT 100")
        customers = cursor.fetchall()
        cursor.execute("SELECT * FROM all_government_tokens ORDER BY registration_date DESC LIMIT 100")
        government_tokens = cursor.fetchall()
    finally:
        cursor.close()
        db.close()

    return render_template(
        "admin.html", total_patients=total_patients,
        waiting_patients=waiting_patients, served_patients=served_patients,
        total_customers=total_customers, waiting_customers=waiting_customers,
        served_customers=served_customers, total_citizens=total_citizens,
        waiting_citizens=waiting_citizens, served_citizens=served_citizens,
        hospital_queue_counts=hospital_queue_counts,
        bank_queue_counts=bank_queue_counts,
        government_queue_counts=government_queue_counts,
        patients=patients, customers=customers,
        government_tokens=government_tokens
    )


# =========================================================
# MARK RECORDS AS SERVED
# =========================================================
@app.route("/serve_hospital/<int:patient_id>", methods=["POST"])
def serve_hospital(patient_id):
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT hospital_name, token FROM all_patients WHERE id=%s", (patient_id,))
        record = cursor.fetchone()
        if record is None:
            return "Patient record not found.", 404
        table = HOSPITAL_TABLES.get(record["hospital_name"])
        cursor.execute("UPDATE all_patients SET status='Served' WHERE id=%s", (patient_id,))
        if table:
            cursor.execute(f"UPDATE `{table}` SET status='Served' WHERE token=%s", (record["token"],))
        db.commit()
    except Error:
        db.rollback()
        raise
    finally:
        cursor.close()
        db.close()
    return redirect(url_for("admin"))


@app.route("/serve_bank/<int:customer_id>", methods=["POST"])
def serve_bank(customer_id):
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT bank_name, token FROM all_bank_customers WHERE id=%s", (customer_id,))
        record = cursor.fetchone()
        if record is None:
            return "Customer record not found.", 404
        table = BANK_TABLES.get(record["bank_name"])
        cursor.execute("UPDATE all_bank_customers SET status='Served' WHERE id=%s", (customer_id,))
        if table:
            cursor.execute(f"UPDATE `{table}` SET status='Served' WHERE token=%s", (record["token"],))
        db.commit()
    except Error:
        db.rollback()
        raise
    finally:
        cursor.close()
        db.close()
    return redirect(url_for("admin"))


@app.route("/serve_government/<int:token_id>", methods=["POST"])
def serve_government(token_id):
    db = get_db()
    cursor = db.cursor()
    try:
        cursor.execute(
            "UPDATE all_government_tokens SET status='Served' WHERE id=%s",
            (token_id,)
        )
        if cursor.rowcount == 0:
            return "Government token not found.", 404
        db.commit()
    except Error:
        db.rollback()
        raise
    finally:
        cursor.close()
        db.close()
    return redirect(url_for("admin"))

# =========================================================
# START APPLICATION
# =========================================================

    return render_template("pharmacy.html")
# ================= PHARMACY ROUTES =================

@app.route("/pharmacy")
def pharmacy():
    db = get_db()
    cursor = db.cursor()

    try:
        cursor.execute("""
            SELECT pharmacy_name
            FROM pharmacy_stores
            ORDER BY pharmacy_name
        """)
        pharmacies = [row[0] for row in cursor.fetchall()]

    finally:
        cursor.close()
        db.close()

    return render_template(
        "pharmacy.html",
        pharmacies=pharmacies
    )


@app.route("/register_pharmacy_token", methods=["POST"])
def register_pharmacy_token():

    customer_name = request.form.get("customer_name", "").strip()
    pharmacy_name = request.form.get("pharmacy_name", "").strip()
    service_type = request.form.get("service_type", "").strip()
    prescription_number = request.form.get("prescription_number", "").strip()

    try:
        items_count = int(request.form.get("items_count", "0"))
    except ValueError:
        return "Invalid number of items.", 400

    if not customer_name:
        return "Enter customer name.", 400

    if service_type not in PHARMACY_SERVICE_TIMES:
        return "Invalid pharmacy service.", 400

    if not 1 <= items_count <= 100:
        return "Invalid number of items.", 400

    db = get_db()
    cursor = db.cursor()

    try:
        cursor.execute("""
            SELECT id FROM pharmacy_stores
            WHERE pharmacy_name = %s
            LIMIT 1
        """, (pharmacy_name,))

        if cursor.fetchone() is None:
            return "Please select a registered pharmacy.", 400

        cursor.execute("""
            SELECT COUNT(*) FROM pharmacy_tokens
            WHERE pharmacy_name = %s AND status = 'Waiting'
        """, (pharmacy_name,))

        people_ahead = cursor.fetchone()[0]
        service_minutes = PHARMACY_SERVICE_TIMES[service_type]

        _, _, wait, level, _, duration = calculate_queue(
            people_ahead, service_minutes
        )

        token = None

        for _ in range(100):
            candidate = "P-" + str(random.randint(1, 999999))

            cursor.execute("""
                SELECT id FROM pharmacy_tokens WHERE token = %s
            """, (candidate,))

            if cursor.fetchone() is None:
                token = candidate
                break

        if token is None:
            raise RuntimeError("Could not generate a token.")

        counter_number = "Counter 1"

        cursor.execute("""
            INSERT INTO pharmacy_tokens
            (token, customer_name, pharmacy_name, service_type,
             prescription_number, items_count, counter_number,
             queue_level, waiting_time, people_ahead,
             queue_duration, service_minutes, status, order_status)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'Waiting','Preparing')
        """, (
            token, customer_name, pharmacy_name, service_type,
            prescription_number, items_count, counter_number,
            level, wait, people_ahead, duration, service_minutes
        ))

        db.commit()

    except Exception:
        db.rollback()
        app.logger.exception("Pharmacy registration failed")
        return "Pharmacy registration failed. Check the terminal.", 500

    finally:
        cursor.close()
        db.close()

    return render_template(
        "pharmacy_reg.html",
        token=token,
        customer_name=customer_name,
        pharmacy_name=pharmacy_name,
        service_type=service_type,
        items_count=items_count,
        queue_level=level,
        waiting_time=wait,
        counter_number=counter_number,
        order_status="Preparing"
    )
if __name__ == "__main__":
    initialize_database()
    app.run(debug=True)
    

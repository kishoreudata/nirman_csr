"""Create a Nirmaan CSR Connect user from the command line."""
import getpass
from dotenv import load_dotenv
import mysql.connector
from werkzeug.security import generate_password_hash

load_dotenv()
conn = mysql.connector.connect(
    host=__import__('os').getenv('DB_HOST', 'localhost'),
    port=int(__import__('os').getenv('DB_PORT', '3306')),
    user=__import__('os').getenv('DB_USER', 'root'),
    password=__import__('os').getenv('DB_PASSWORD', ''),
    database=__import__('os').getenv('DB_NAME', 'nirmaan_csr'),
)
try:
    cur = conn.cursor()
    name = input('Full name: ').strip()
    email = input('Email: ').strip().lower()
    employee_id = input('Employee ID (optional): ').strip() or None
    department = input('Department (optional): ').strip() or None
    print('Roles: Admin, Partnerships, Operations')
    role = input('Role: ').strip().title()
    if role not in {'Admin', 'Partnerships', 'Operations'}:
        raise SystemExit('Invalid role.')
    password = getpass.getpass('Temporary password: ')
    if len(password) < 10:
        raise SystemExit('Use a password of at least 10 characters.')
    cur.execute('SELECT role_id FROM roles WHERE role_name=%s', (role,))
    row = cur.fetchone()
    if not row:
        raise SystemExit('Role not found. Run app.py once first to initialize the database.')
    cur.execute('''INSERT INTO users(employee_id,full_name,email,password_hash,role_id,department)
                   VALUES(%s,%s,%s,%s,%s,%s)''',
                (employee_id, name, email, generate_password_hash(password), row[0], department))
    conn.commit()
    print(f'Created {role} user: {email}')
finally:
    conn.close()

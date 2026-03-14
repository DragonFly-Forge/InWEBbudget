import os
from datetime import datetime,date, timedelta
from flask import Flask, render_template, request, redirect, url_for, flash
from dotenv import load_dotenv
import io
import csv
from flask import Response
import calendar

# Importing your custom logic and DB connection
from db_handshake import get_db_connection
from finance_logic import calculate_age, get_budget_summary, get_investment_suggestions
from psycopg2.extras import RealDictCursor
from werkzeug.security import generate_password_hash, check_password_hash

# Initialize App
load_dotenv()
app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "arka_iem_innovacion_2026")

# --- 1. NAVIGATION & AUTHENTICATION ---

@app.route('/')
def index():
    """Redirects the root URL to the login page."""
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        birth_date = request.form.get('birth_date')

        hashed_pw = generate_password_hash(password)
        conn = get_db_connection()
        cur = conn.cursor()
        try:
            cur.execute("""
                INSERT INTO users (username, email, password_hash, birth_date) 
                VALUES (%s, %s, %s, %s)
            """, (username, email, hashed_pw, birth_date))
            conn.commit()
            flash("Identity Initialized. Please Sign In.")
            return redirect(url_for('login'))
        except Exception as e:
            conn.rollback()
            flash("Username or Email already exists in the ecosystem.")
        finally:
            cur.close(); conn.close()
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        conn = get_db_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        cur.execute("SELECT * FROM users WHERE username = %s", (username,))
        user = cur.fetchone()
        cur.close(); conn.close()

        if user and check_password_hash(user['password_hash'], password):
            return redirect(url_for('dashboard', user_id=user['user_id']))
        else:
            flash("Invalid Identity Credentials.")
            
    return render_template('login.html')

# --- 2. THE SAAS DASHBOARD ---



@app.route('/dashboard/<int:user_id>')
def dashboard(user_id):
    search_query = request.args.get('q', '')
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    
    last_date = request.args.get('last_date')
    today_str = last_date if last_date else datetime.today().strftime('%Y-%m-%d')

    # 1. FETCH USER SETTINGS (Optimization: Handle missing users/goals)
    cur.execute("SELECT savings_goal, username FROM users WHERE user_id = %s", (user_id,))
    user_data = cur.fetchone()
    
    # Logic Fix: Default to 15000 if the user hasn't set a goal yet
    goal = float(user_data['savings_goal']) if user_data and user_data['savings_goal'] else 15000.0

    # 2. CALCULATE FINANCIAL SUMMARY
    cur.execute("""
        SELECT SUM(CASE WHEN type='income' THEN amount ELSE 0 END) as inc, 
               SUM(CASE WHEN type='expense' THEN amount ELSE 0 END) as exp 
        FROM transactions WHERE user_id = %s
    """, (user_id,))
    totals = cur.fetchone()
    
    # Safety: Ensure we pass 0 instead of None to the logic engine
    summary = get_budget_summary(totals['inc'] or 0, totals['exp'] or 0)

    summary['income'] = totals['inc'] or 0
    summary['expenses'] = totals['exp'] or 0

    # 3. FETCH HISTORY WITH CASE-INSENSITIVE SEARCH
    cur.execute("""
        SELECT * FROM transactions 
        WHERE user_id = %s AND category ILIKE %s 
        ORDER BY transaction_date DESC
    """, (user_id, f'%{search_query}%'))
    history = cur.fetchall()
    
    # Activity Score is simply the count of logs
    streak_val = len(history)

    # 4. FETCH ANALYTICS (Optimized for Chart.js)
    # Doughnut Data
    cur.execute("""
        SELECT category, SUM(amount) as total 
        FROM transactions WHERE user_id = %s AND type='expense' 
        GROUP BY category
    """, (user_id,))
    cat_data = cur.fetchall()

    # Trend Line Data
    cur.execute("""
        SELECT transaction_date, SUM(amount) as total 
        FROM transactions WHERE user_id = %s AND type='expense' 
        GROUP BY transaction_date ORDER BY transaction_date ASC
    """, (user_id,))
    trend_data = cur.fetchall()

    cur.execute("""
    SELECT EXTRACT(MONTH FROM transaction_date) as month,
           SUM(CASE WHEN type='income' THEN amount ELSE 0 END) as total_inc,
           SUM(CASE WHEN type='expense' THEN amount ELSE 0 END) as total_exp
    FROM transactions 
    WHERE user_id = %s
    GROUP BY month ORDER BY month ASC
""", (user_id,))
    bar_data = cur.fetchall()

    # 5. CALENDAR LOGIC (The Clean Fix)
    today = datetime.today()
    m_name = today.strftime('%B').upper() 
    year = today.year
    today_day = today.day

    # Logic Fix: Use calendar.monthrange to avoid "timedelta hacks"
    # monthrange returns (day_of_week_of_first_day, num_days_in_month)
    first_weekday, num_days = calendar.monthrange(year, today.month)

    # Building the 7-column grid
    # first_weekday: 0 is Monday, 6 is Sunday (standard for your table)
    flat_calendar = [None] * first_weekday + list(range(1, num_days + 1))
    weeks = [flat_calendar[i:i+7] for i in range(0, len(flat_calendar), 7)]

    # Fetch "Active Days" (orange dots on calendar)
    cur.execute("""
        SELECT DISTINCT EXTRACT(DAY FROM transaction_date) as d 
        FROM transactions 
        WHERE user_id=%s AND type='expense' 
        AND EXTRACT(MONTH FROM transaction_date)=%s
    """, (user_id, today.month))
    active_days = {int(r['d']) for r in cur.fetchall()}

    

    cur.execute("SELECT birth_date, savings_goal FROM users WHERE user_id = %s", (user_id,))
    user_info = cur.fetchone()

# Calculate Age & Persona
    persona = "GUEST"
    if user_info and user_info['birth_date']:
        birth_date = user_info['birth_date']
        today = date.today()
        age = today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))
        persona = get_user_persona(birth_date) # Using the function you added
    else:
        age = 20 # Fallback for demo
        persona = "STUDENT_GROWTH"

    cur.close()
    conn.close()

    # 6. RETURN DATA TO UI
    return render_template('dashboard.html', 
                           user_id=user_id,
                           summary=summary,
                           history=history,
                           streak=streak_val,
                           cat_data=cat_data,
                           trend_data=trend_data,
                           weeks=weeks,
                           active_days=active_days,
                           today_day=today_day,
                           m_name=m_name,
                           year=year,
                           goal=goal,
                           persona=persona,
                           age=age,today_str=today_str)

# --- 3. DATA ACTIONS ---

@app.route('/add_transaction/<int:user_id>', methods=['POST'])
def add_transaction(user_id):
    amount = request.form.get('amount')
    category = request.form.get('category')
    t_type = request.form.get('type')
    t_date = request.form.get('transaction_date') or datetime.now().strftime('%Y-%m-%d')
    date_used = request.form.get('transaction_date')

    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO transactions (user_id, amount, category, type, transaction_date) 
        VALUES (%s, %s, %s, %s, %s)
    """, (user_id, amount, category, t_type, t_date))
    conn.commit()
    cur.close(); conn.close()
    return redirect(url_for('dashboard', user_id=user_id,last_date=date_used))

# --- 4. INVESTMENT HUB ---

@app.route('/investments/<int:user_id>')
def investments(user_id):
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    
    # We MUST fetch the birth_date here too!
    cur.execute("SELECT birth_date FROM users WHERE user_id = %s", (user_id,))
    user_info = cur.fetchone()
    
    # Logic to define age and persona for this specific page
    if user_info and user_info['birth_date']:
        birth_date = user_info['birth_date']
        today = date.today()
        age = today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))
        persona = get_user_persona(birth_date) # Your helper function
    else:
        age = 18 # Fallback
        persona = "STUDENT_GROWTH"

    cur.close()
    conn.close()

    # Make sure persona and age are passed to the template!
    return render_template('investments.html', user_id=user_id, age=age, persona=persona)
 
#CSV Download

@app.route('/export_csv/<int:user_id>')
def export_csv(user_id):
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute("SELECT transaction_date, category, type, amount FROM transactions WHERE user_id = %s ORDER BY transaction_date DESC", (user_id,))
    rows = cur.fetchall()
    cur.close(); conn.close()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['Date', 'Category', 'Type', 'Amount'])
    for r in rows:
        writer.writerow([r['transaction_date'], r['category'], r['type'], r['amount']])
    
    response = Response(output.getvalue(), mimetype="text/csv")
    response.headers["Content-Disposition"] = f"attachment; filename=ledger_export.csv"
    return response

@app.route('/delete_transaction/<int:user_id>/<int:t_id>', methods=['POST'])
def delete_transaction(user_id, t_id):
    conn = get_db_connection(); cur = conn.cursor()
    cur.execute("DELETE FROM transactions WHERE transaction_id = %s AND user_id = %s", (t_id, user_id))
    conn.commit(); cur.close(); conn.close()
    return redirect(url_for('dashboard', user_id=user_id))

#goal trac

@app.route('/update_goal/<int:user_id>', methods=['POST'])
def update_goal(user_id):
    new_goal = request.form.get('savings_goal')
    
    # Simple validation
    if not new_goal or float(new_goal) <= 0:
        flash("Invalid target amount!", "error")
        return redirect(url_for('dashboard', user_id=user_id))

    conn = get_db_connection()
    cur = conn.cursor()
    
    # Update the users table
    cur.execute("UPDATE users SET savings_goal = %s WHERE user_id = %s", (new_goal, user_id))
    
    conn.commit()
    cur.close()
    conn.close()
    
    flash(f"Monthly goal updated to ₹{new_goal} 🎯")
    return redirect(url_for('dashboard', user_id=user_id))

def get_user_persona(birth_date):
    age = (datetime.now().date() - birth_date).days // 365
    if age < 25:
        return "STUDENT_GROWTH"
    elif age < 50:
        return "BALANCED_PROFESSIONAL"
    else:
        return "STABILITY_SENIOR"

if __name__ == '__main__':
    app.run(debug=True, port=5000)
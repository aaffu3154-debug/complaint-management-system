import sqlite3
from flask import Flask, render_template, request, redirect, url_for, session, g

app = Flask(__name__)
app.secret_key = 'your_secret_key'  # Session ke liye secret key
DATABASE = 'complaints.db'

# --- Database Helper Functions ---
def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row  # Isse data dictionary jaisa milta hai
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

def init_db():
    with app.app_context():
        db = get_db()
        with app.open_resource('schema.sql', mode='r') as f:
            db.cursor().executescript(f.read())
        db.commit()

# --- Routes ---

@app.route('/')
def index():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    db = get_db()
    user_id = session['user_id']
    complaints = db.execute(
        'SELECT * FROM complaints WHERE user_id = ? ORDER BY created_at DESC', (user_id,)
    ).fetchall()
    return render_template('index.html', complaints=complaints)

@app.route('/register', methods=('GET', 'POST'))
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        db = get_db()
        try:
            db.execute(
                'INSERT INTO users (username, password) VALUES (?, ?)',
                (username, password)
            )
            db.commit()
        except db.IntegrityError:
            error = "Username already taken."
            return render_template('register.html', error=error)
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=('GET', 'POST'))
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        db = get_db()
        user = db.execute(
            'SELECT * FROM users WHERE username = ? AND password = ?', (username, password)
        ).fetchone()

        if user:
            session.clear()
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['is_admin'] = user['is_admin']
            if user['is_admin']:
                return redirect(url_for('admin'))
            return redirect(url_for('index'))
        else:
            error = "Invalid credentials. Please try again."
            return render_template('login.html', error=error)
    return render_template('login.html')

@app.route('/lodge_complaint', methods=('POST',))
def lodge_complaint():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    title = request.form['title']
    description = request.form['description']
    user_id = session['user_id']

    db = get_db()
    db.execute(
        'INSERT INTO complaints (user_id, title, description) VALUES (?, ?, ?)',
        (user_id, title, description)
    )
    db.commit()
    return redirect(url_for('index'))

@app.route('/admin')
def admin():
    if not session.get('is_admin'):
        return redirect(url_for('login'))

    search_user = request.args.get('user')
    search_date = request.args.get('date')

    query = """
        SELECT c.id, c.title, c.description, c.created_at, c.status, u.username
        FROM complaints c JOIN users u ON c.user_id = u.id
    """
    params = []
    
    if search_user:
        query += " WHERE u.username LIKE ?"
        params.append(f'%{search_user}%')
    if search_date:
        query += " AND date(c.created_at) = ?" if search_user else " WHERE date(c.created_at) = ?"
        params.append(search_date)

    query += " ORDER BY c.created_at DESC"

    db = get_db()
    complaints = db.execute(query, tuple(params)).fetchall()

    return render_template('admin.html', complaints=complaints)


@app.route('/resolve/<int:complaint_id>', methods=('POST',))
def resolve(complaint_id):
    if not session.get('is_admin'):
        return redirect(url_for('login'))
    
    db = get_db()
    db.execute('UPDATE complaints SET status = "Resolved" WHERE id = ?', (complaint_id,))
    db.commit()
    return redirect(url_for('admin'))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# Command to initialize the database
@app.cli.command('init-db')
def init_db_command():
    """Clear existing data and create new tables."""
    init_db()
    print('Initialized the database.')

if __name__ == '__main__':
    app.run(debug=True)
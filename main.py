import os
import sqlite3
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = 'super_secret_key'
app.config['UPLOAD_FOLDER'] = 'static/avatars'

# Создание таблиц при первом запуске
if not os.path.exists('database.db'):
    with sqlite3.connect('database.db') as db:
        db.execute('''CREATE TABLE users (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        username TEXT UNIQUE,
                        password TEXT,
                        avatar TEXT
                    )''')
        db.execute('''CREATE TABLE messages (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        username TEXT,
                        text TEXT,
                        time TEXT
                    )''')
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)


def log_event(text):
    with open("log.txt", "a", encoding="utf-8") as f:
        f.write(f"[{datetime.now().strftime('%d.%m.%Y %H:%M:%S')}] {text}\n")


def is_admin():
    # Админ — это аккаунт MrFormit
    return 'username' in session and session['username'] == 'MrFormit'


@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        with sqlite3.connect('database.db') as db:
            cur = db.cursor()
            cur.execute("SELECT * FROM users WHERE username=? AND password=?", (username, password))
            user = cur.fetchone()

        if user:
            session['username'] = username
            return redirect(url_for('chat'))
        else:
            log_event(f"Неверный пароль для пользователя: {username}")
            return render_template('login.html', error="Неверный пароль!")

    return render_template('login.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        avatar = request.files.get('avatar')

        filename = None
        if avatar:
            filename = secure_filename(username + "_" + avatar.filename)
            avatar.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

        try:
            with sqlite3.connect('database.db') as db:
                db.execute("INSERT INTO users (username, password, avatar) VALUES (?, ?, ?)",
                           (username, password, filename))
                db.commit()
            return redirect(url_for('login'))
        except:
            return render_template('register.html', error="Имя уже занято!")

    return render_template('register.html')


@app.route('/chat', methods=['GET', 'POST'])
def chat():
    if 'username' not in session:
        return redirect(url_for('login'))

    if request.method == 'POST':
        msg = request.form['message']
        if msg.strip():
            with sqlite3.connect('database.db') as db:
                db.execute("INSERT INTO messages (username, text, time) VALUES (?, ?, ?)",
                           (session['username'], msg, datetime.now().strftime('%H:%M')))
                db.commit()
        return redirect(url_for('chat'))

    # Получаем сообщения + аватары пользователей
    with sqlite3.connect('database.db') as db:
        cur = db.cursor()
        cur.execute("""
            SELECT m.username, m.text, m.time, u.avatar
            FROM messages m
            LEFT JOIN users u ON m.username = u.username
        """)
        messages = cur.fetchall()

    messages = [{'username': m[0], 'text': m[1], 'time': m[2], 'avatar': m[3]} for m in messages]
    return render_template('chat.html', messages=messages, username=session['username'])


@app.route('/users')
def users():
    if 'username' not in session:
        return redirect(url_for('login'))

    with sqlite3.connect('database.db') as db:
        cur = db.cursor()
        cur.execute("SELECT username, avatar FROM users")
        users_list = cur.fetchall()
    return render_template('users.html', users=users_list)


@app.route('/delete_user/<username>', methods=['POST'])
def delete_user(username):
    if not is_admin():
        flash("У вас нет прав для удаления пользователей!")
        return redirect(url_for('users'))

    if username == 'MrFormit':
        flash("Нельзя удалить администратора!")
        return redirect(url_for('users'))

    with sqlite3.connect('database.db') as db:
        cur = db.cursor()
        # Удаляем аватар
        cur.execute("SELECT avatar FROM users WHERE username=?", (username,))
        avatar = cur.fetchone()
        if avatar and avatar[0]:
            avatar_path = os.path.join(app.config['UPLOAD_FOLDER'], avatar[0])
            if os.path.exists(avatar_path):
                os.remove(avatar_path)

        # Удаляем сообщения пользователя
        cur.execute("DELETE FROM messages WHERE username=?", (username,))
        # Удаляем самого пользователя
        cur.execute("DELETE FROM users WHERE username=?", (username,))
        db.commit()

    flash(f"Пользователь {username} и его сообщения удалены!")
    return redirect(url_for('users'))


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


if __name__ == '__main__':
    app.run(debug=True)

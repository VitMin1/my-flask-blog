from flask import Flask, render_template, request, redirect, url_for
import sqlite3
from datetime import datetime

app = Flask(__name__)

def init_db():
    conn = sqlite3.connect('blog.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            date_posted TEXT NOT NULL
        )
    ''')
    conn.commit()
    conn.close()

init_db()

# ГЛАВНАЯ СТРАНИЦА: Вывод всех постов
@app.route("/")
def home():
    conn = sqlite3.connect('blog.db')
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM posts ORDER BY id DESC')
    all_posts = cursor.fetchall()
    conn.close()
    return render_template("index.html", posts=all_posts)

# СОЗДАНИЕ СТАТЬИ
@app.route("/create", methods=["GET", "POST"])
def create():
    if request.method == "POST":
        title = request.form.get("title")
        content = request.form.get("content")
        current_time = datetime.now().strftime("%d.%m.%Y %H:%M")
        
        conn = sqlite3.connect('blog.db')
        cursor = conn.cursor()
        cursor.execute('INSERT INTO posts (title, content, date_posted) VALUES (?, ?, ?)', 
                       (title, content, current_time))
        conn.commit()
        conn.close()
        return redirect(url_for('home'))
        
    return render_template("create.html")

# УДАЛЕНИЕ СТАТЬИ ПО ID
@app.route("/delete/<int:id>", methods=["POST"])
def delete_post(id):
    conn = sqlite3.connect('blog.db')
    cursor = conn.cursor()
    # Удаляем запись, где id равен переданному номеру в ссылке
    cursor.execute('DELETE FROM posts WHERE id = ?', (id,))
    conn.commit()
    conn.close()
    return redirect(url_for('home'))

# РЕДАКТИРОВАНИЕ СТАТЬИ ПО ID
@app.route("/edit/<int:id>", methods=["GET", "POST"])
def edit_post(id):
    conn = sqlite3.connect('blog.db')
    cursor = conn.cursor()
    
    # Если пользователь отправил измененные данные:
    if request.method == "POST":
        title = request.form.get("title")
        content = request.form.get("content")
        
        # Обновляем запись в базе данных
        cursor.execute('UPDATE posts SET title = ?, content = ? WHERE id = ?', (title, content, id))
        conn.commit()
        conn.close()
        return redirect(url_for('home'))
    
    # Если пользователь просто открыл страницу редактирования (GET):
    cursor.execute('SELECT * FROM posts WHERE id = ?', (id,))
    post = cursor.fetchone()
    conn.close()
    
    # Передаем данные конкретного поста в форму редактирования
    return render_template("edit.html", post=post)

if __name__ == "__main__":
    app.run(debug=True)

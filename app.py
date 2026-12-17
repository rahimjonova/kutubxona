"""
Fakultet kutubxonasi axborot tizimi
-----------------------------------
"Waterfall modelining real loyihalardagi qo'llanilishi" mavzusidagi guruhli
loyiha uchun Waterfall bosqichlari (Talablar -> Loyihalash -> Kodlash ->
Testlash -> Joriy etish -> Qo'llab-quvvatlash) asosida ishlab chiqilgan.

Ishga tushirish:
    pip install -r requirements.txt
    python app.py --init      # bazani yaratish va namunaviy ma'lumotlar
    python app.py             # http://127.0.0.1:5000
"""
import os
import sqlite3
import sys
from datetime import date, timedelta
from functools import wraps

from flask import (Flask, abort, flash, g, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# --- Biznes qoidalar (SRS dagi BR-1..BR-4) ---
LOAN_DAYS_DEFAULT = 14      # BR-1: kitob 14 kunga beriladi
MAX_ACTIVE_LOANS = 3        # BR-2: bitta talabada bir vaqtda ko'pi bilan 3 ta kitob
FINE_PER_DAY = 1000         # BR-3: har bir kechiktirilgan kun uchun jarima (so'm)


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY", "kutubxona-dev-kaliti"),
        DATABASE=os.path.join(BASE_DIR, "kutubxona.db"),
    )
    if test_config:
        app.config.update(test_config)

    # ------------------------------------------------------------------ DB
    def get_db():
        if "db" not in g:
            g.db = sqlite3.connect(app.config["DATABASE"])
            g.db.row_factory = sqlite3.Row
            g.db.execute("PRAGMA foreign_keys = ON")
        return g.db

    app.get_db = get_db

    @app.teardown_appcontext
    def close_db(exc):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    def today():
        # Testlarda sanani boshqarish imkoniyati
        return app.config.get("TODAY") or date.today()

    app.today = today

    # ---------------------------------------------------------- Avtorizatsiya
    def login_required(role=None):
        def deco(view):
            @wraps(view)
            def wrapped(*a, **kw):
                if "user_id" not in session:
                    return redirect(url_for("login", next=request.path))
                if role and session.get("role") != role:
                    abort(403)
                return view(*a, **kw)
            return wrapped
        return deco

    @app.context_processor
    def inject():
        return {"current_user": session.get("full_name"),
                "current_role": session.get("role"),
                "today": today()}

    @app.template_filter("som")
    def som(v):
        return f"{v:,}".replace(",", " ") + " so'm"

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            u = get_db().execute("SELECT * FROM users WHERE username = ?",
                                 (request.form.get("username", "").strip(),)).fetchone()
            if u and check_password_hash(u["password_hash"], request.form.get("password", "")):
                session.clear()
                session.update(user_id=u["id"], role=u["role"],
                               full_name=u["full_name"], student_id=u["student_id"])
                return redirect(request.args.get("next") or url_for("index"))
            flash("Login yoki parol noto'g'ri", "error")
        return render_template("login.html")

    @app.route("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    # ------------------------------------------------------------ Bosh sahifa
    @app.route("/")
    @login_required()
    def index():
        if session["role"] == "student":
            return redirect(url_for("my_loans"))
        db = get_db()
        t = today().isoformat()
        stats = {
            "books": db.execute("SELECT COALESCE(SUM(total_copies),0) FROM books").fetchone()[0],
            "titles": db.execute("SELECT COUNT(*) FROM books").fetchone()[0],
            "students": db.execute("SELECT COUNT(*) FROM students").fetchone()[0],
            "active": db.execute("SELECT COUNT(*) FROM loans WHERE returned_on IS NULL").fetchone()[0],
            "overdue": db.execute("SELECT COUNT(*) FROM loans WHERE returned_on IS NULL AND due_on < ?", (t,)).fetchone()[0],
        }
        recent = db.execute(
            """SELECT l.*, b.title, s.full_name FROM loans l
               JOIN books b ON b.id = l.book_id JOIN students s ON s.id = l.student_id
               ORDER BY l.id DESC LIMIT 6""").fetchall()
        return render_template("index.html", stats=stats, recent=recent)

    # ---------------------------------------------------------------- Kitoblar
    @app.route("/books")
    @login_required()
    def books():
        q = request.args.get("q", "").strip()
        sql = "SELECT * FROM books"
        args = ()
        if q:
            sql += " WHERE title LIKE ? OR author LIKE ? OR category LIKE ? OR isbn LIKE ?"
            args = (f"%{q}%",) * 4
        rows = get_db().execute(sql + " ORDER BY title", args).fetchall()
        return render_template("books.html", books=rows, q=q)

    def _book_form(book=None):
        f = request.form
        errors = []
        title, author = f.get("title", "").strip(), f.get("author", "").strip()
        if not title:
            errors.append("Kitob nomi kiritilishi shart")
        if not author:
            errors.append("Muallif kiritilishi shart")
        try:
            total = int(f.get("total_copies", "0"))
            if total < 0:
                raise ValueError
        except ValueError:
            errors.append("Nusxalar soni manfiy bo'lmagan butun son bo'lishi kerak")
            total = 0
        year = f.get("year", "").strip()
        year = int(year) if year.isdigit() else None
        data = dict(title=title, author=author, year=year,
                    category=f.get("category", "").strip() or "Umumiy",
                    isbn=f.get("isbn", "").strip(), total_copies=total)
        if book is not None:
            on_loan = book["total_copies"] - book["available"]
            if total < on_loan:
                errors.append(f"Nusxalar soni {on_loan} tadan kam bo'lishi mumkin emas (shuncha nusxa talabalarda)")
        return data, errors

    @app.route("/books/new", methods=["GET", "POST"])
    @login_required("admin")
    def book_new():
        if request.method == "POST":
            data, errors = _book_form()
            if not errors:
                db = get_db()
                db.execute("""INSERT INTO books (title, author, year, category, isbn, total_copies, available)
                              VALUES (:title, :author, :year, :category, :isbn, :total_copies, :total_copies)""", data)
                db.commit()
                flash(f"“{data['title']}” kitobi qo'shildi", "ok")
                return redirect(url_for("books"))
            for e in errors:
                flash(e, "error")
        return render_template("book_form.html", book=request.form if request.method == "POST" else None)

    @app.route("/books/<int:book_id>/edit", methods=["GET", "POST"])
    @login_required("admin")
    def book_edit(book_id):
        db = get_db()
        book = db.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone() or abort(404)
        if request.method == "POST":
            data, errors = _book_form(book)
            if not errors:
                on_loan = book["total_copies"] - book["available"]
                data.update(id=book_id, available=data["total_copies"] - on_loan)
                db.execute("""UPDATE books SET title=:title, author=:author, year=:year, category=:category,
                              isbn=:isbn, total_copies=:total_copies, available=:available WHERE id=:id""", data)
                db.commit()
                flash("Kitob ma'lumotlari yangilandi", "ok")
                return redirect(url_for("books"))
            for e in errors:
                flash(e, "error")
        return render_template("book_form.html", book=book, edit=True)

    @app.route("/books/<int:book_id>/delete", methods=["POST"])
    @login_required("admin")
    def book_delete(book_id):
        db = get_db()
        if db.execute("SELECT COUNT(*) FROM loans WHERE book_id = ?", (book_id,)).fetchone()[0]:
            flash("Bu kitob bo'yicha berish tarixi mavjud – o'chirib bo'lmaydi", "error")
        else:
            db.execute("DELETE FROM books WHERE id = ?", (book_id,))
            db.commit()
            flash("Kitob o'chirildi", "ok")
        return redirect(url_for("books"))

    # --------------------------------------------------------------- Talabalar
    @app.route("/students")
    @login_required("admin")
    def students():
        q = request.args.get("q", "").strip()
        sql = """SELECT s.*, (SELECT COUNT(*) FROM loans l WHERE l.student_id = s.id AND l.returned_on IS NULL) AS active
                 FROM students s"""
        args = ()
        if q:
            sql += " WHERE s.full_name LIKE ? OR s.group_name LIKE ? OR s.card_number LIKE ?"
            args = (f"%{q}%",) * 3
        rows = get_db().execute(sql + " ORDER BY s.full_name", args).fetchall()
        return render_template("students.html", students=rows, q=q)

    @app.route("/students/new", methods=["GET", "POST"])
    @login_required("admin")
    def student_new():
        if request.method == "POST":
            f = request.form
            name, grp, card = (f.get(k, "").strip() for k in ("full_name", "group_name", "card_number"))
            if not (name and grp and card):
                flash("F.I.Sh., guruh va kartochka raqami majburiy", "error")
            else:
                db = get_db()
                try:
                    db.execute("INSERT INTO students (full_name, group_name, card_number, phone, created_at) VALUES (?,?,?,?,?)",
                               (name, grp, card, f.get("phone", "").strip(), today().isoformat()))
                    db.commit()
                    flash(f"{name} ro'yxatga olindi", "ok")
                    return redirect(url_for("students"))
                except sqlite3.IntegrityError:
                    flash("Bunday kartochka raqami allaqachon mavjud", "error")
        return render_template("student_form.html", s=request.form)

    @app.route("/students/<int:sid>")
    @login_required("admin")
    def student_detail(sid):
        db = get_db()
        s = db.execute("SELECT * FROM students WHERE id = ?", (sid,)).fetchone() or abort(404)
        loans = db.execute("""SELECT l.*, b.title, b.author FROM loans l JOIN books b ON b.id = l.book_id
                              WHERE l.student_id = ? ORDER BY l.id DESC""", (sid,)).fetchall()
        return render_template("student_detail.html", s=s, loans=[_loan_view(l) for l in loans])

    # ------------------------------------------------------ Berish / qaytarish
    def _loan_view(l):
        d = dict(l)
        due = date.fromisoformat(l["due_on"])
        end = date.fromisoformat(l["returned_on"]) if l["returned_on"] else today()
        d["days_late"] = max(0, (end - due).days)
        d["fine"] = d["days_late"] * FINE_PER_DAY
        d["overdue"] = l["returned_on"] is None and d["days_late"] > 0
        return d

    app.loan_view = _loan_view

    def issue_book(db, book_id, student_id, days=LOAN_DAYS_DEFAULT):
        """Kitob berish – barcha biznes qoidalarni tekshiradi. (ok, xabar) qaytaradi."""
        book = db.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
        st = db.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
        if not book or not st:
            return False, "Kitob yoki talaba topilmadi"
        if book["available"] <= 0:
            return False, f"“{book['title']}” kitobining bo'sh nusxasi qolmagan"
        active = db.execute("SELECT COUNT(*) FROM loans WHERE student_id = ? AND returned_on IS NULL",
                            (student_id,)).fetchone()[0]
        if active >= MAX_ACTIVE_LOANS:
            return False, f"{st['full_name']}da allaqachon {MAX_ACTIVE_LOANS} ta kitob bor (limit)"
        overdue = db.execute("SELECT COUNT(*) FROM loans WHERE student_id = ? AND returned_on IS NULL AND due_on < ?",
                             (student_id, today().isoformat())).fetchone()[0]
        if overdue:
            return False, f"{st['full_name']}da muddati o'tgan kitob bor – avval uni qaytarish kerak"
        if not 1 <= days <= 60:
            return False, "Muddat 1 dan 60 kungacha bo'lishi kerak"
        issued = today()
        db.execute("INSERT INTO loans (book_id, student_id, issued_on, due_on) VALUES (?,?,?,?)",
                   (book_id, student_id, issued.isoformat(), (issued + timedelta(days=days)).isoformat()))
        db.execute("UPDATE books SET available = available - 1 WHERE id = ?", (book_id,))
        db.commit()
        return True, f"“{book['title']}” {st['full_name']}ga {days} kunga berildi"

    def return_book(db, loan_id):
        loan = db.execute("SELECT * FROM loans WHERE id = ?", (loan_id,)).fetchone()
        if not loan or loan["returned_on"]:
            return False, "Bu yozuv topilmadi yoki kitob allaqachon qaytarilgan", 0
        fine = _loan_view(loan)["fine"]
        db.execute("UPDATE loans SET returned_on = ? WHERE id = ?", (today().isoformat(), loan_id))
        db.execute("UPDATE books SET available = available + 1 WHERE id = ?", (loan["book_id"],))
        db.commit()
        return True, "Kitob qabul qilindi", fine

    app.issue_book, app.return_book = issue_book, return_book

    @app.route("/loans")
    @login_required("admin")
    def loans():
        only = request.args.get("f", "active")
        sql = """SELECT l.*, b.title, s.full_name, s.group_name FROM loans l
                 JOIN books b ON b.id = l.book_id JOIN students s ON s.id = l.student_id"""
        if only == "active":
            sql += " WHERE l.returned_on IS NULL"
        elif only == "overdue":
            sql += " WHERE l.returned_on IS NULL AND l.due_on < :t"
        rows = get_db().execute(sql + " ORDER BY l.due_on", {"t": today().isoformat()}).fetchall()
        return render_template("loans.html", loans=[_loan_view(r) for r in rows], f=only)

    @app.route("/loans/new", methods=["GET", "POST"])
    @login_required("admin")
    def loan_new():
        db = get_db()
        if request.method == "POST":
            try:
                ok, msg = issue_book(db, int(request.form["book_id"]), int(request.form["student_id"]),
                                     int(request.form.get("days") or LOAN_DAYS_DEFAULT))
            except (KeyError, ValueError):
                ok, msg = False, "Kitob va talabani tanlang"
            flash(msg, "ok" if ok else "error")
            if ok:
                return redirect(url_for("loans"))
        bks = db.execute("SELECT * FROM books WHERE available > 0 ORDER BY title").fetchall()
        sts = db.execute("SELECT * FROM students ORDER BY full_name").fetchall()
        return render_template("loan_form.html", books=bks, students=sts, days=LOAN_DAYS_DEFAULT,
                               pre_book=request.args.get("book", type=int))

    @app.route("/loans/<int:loan_id>/return", methods=["POST"])
    @login_required("admin")
    def loan_return(loan_id):
        ok, msg, fine = return_book(get_db(), loan_id)
        if ok and fine:
            msg += f". Kechikish uchun jarima: {som(fine)}"
        flash(msg, "ok" if ok else "error")
        return redirect(request.referrer or url_for("loans"))

    # ---------------------------------------------------------------- Hisobot
    @app.route("/reports")
    @login_required("admin")
    def reports():
        db = get_db()
        top_books = db.execute("""SELECT b.title, b.author, COUNT(l.id) AS n FROM books b
                                  JOIN loans l ON l.book_id = b.id GROUP BY b.id ORDER BY n DESC, b.title LIMIT 5""").fetchall()
        top_students = db.execute("""SELECT s.full_name, s.group_name, COUNT(l.id) AS n FROM students s
                                     JOIN loans l ON l.student_id = s.id GROUP BY s.id ORDER BY n DESC, s.full_name LIMIT 5""").fetchall()
        by_cat = db.execute("""SELECT b.category, COUNT(l.id) AS n FROM loans l JOIN books b ON b.id = l.book_id
                               GROUP BY b.category ORDER BY n DESC""").fetchall()
        all_loans = [_loan_view(r) for r in db.execute("SELECT * FROM loans").fetchall()]
        fines = sum(l["fine"] for l in all_loans)
        total = len(all_loans)
        returned = [l for l in all_loans if l["returned_on"]]
        on_time = sum(1 for l in returned if l["days_late"] == 0)
        mx = max([r["n"] for r in by_cat] or [1])
        return render_template("reports.html", top_books=top_books, top_students=top_students, by_cat=by_cat, mx=mx,
                               fines=fines, total=total, returned=len(returned),
                               on_time_pct=round(100 * on_time / len(returned)) if returned else 0)

    # ------------------------------------------------------- Talaba kabineti
    @app.route("/my")
    @login_required("student")
    def my_loans():
        db = get_db()
        rows = db.execute("""SELECT l.*, b.title, b.author FROM loans l JOIN books b ON b.id = l.book_id
                             WHERE l.student_id = ? ORDER BY l.returned_on IS NOT NULL, l.due_on""",
                          (session["student_id"],)).fetchall()
        return render_template("my.html", loans=[_loan_view(r) for r in rows],
                               limit=MAX_ACTIVE_LOANS, fine_per_day=FINE_PER_DAY)

    @app.errorhandler(403)
    def forbidden(e):
        return render_template("error.html", code=403, msg="Bu sahifaga kirish huquqingiz yo'q"), 403

    @app.errorhandler(404)
    def notfound(e):
        return render_template("error.html", code=404, msg="Sahifa topilmadi"), 404

    return app


# ------------------------------------------------------------------ Bazani yaratish
def init_db(app, seed=True):
    with app.app_context():
        db = app.get_db()
        with open(os.path.join(BASE_DIR, "schema.sql"), encoding="utf-8") as f:
            db.executescript(f.read())
        if seed:
            seed_db(db, app.today())
        db.commit()


def seed_db(db, t):
    books = [
        ("O'tkan kunlar", "Abdulla Qodiriy", 1926, "Badiiy adabiyot", "978-9943-01-001-1", 5),
        ("Kecha va kunduz", "Cho'lpon", 1936, "Badiiy adabiyot", "978-9943-01-002-8", 3),
        ("Ufq", "Said Ahmad", 1974, "Badiiy adabiyot", "978-9943-01-003-5", 2),
        ("Sariq devni minib", "Xudoyberdi To'xtaboyev", 1968, "Badiiy adabiyot", "978-9943-01-004-2", 4),
        ("Software Engineering", "Ian Sommerville", 2016, "Dasturiy injiniring", "978-0133943030", 3),
        ("Software Engineering: A Practitioner's Approach", "R. Pressman, B. Maxim", 2019, "Dasturiy injiniring", "978-1259872976", 2),
        ("UML Distilled", "Martin Fowler", 2003, "Dasturiy injiniring", "978-0321193681", 2),
        ("Ma'lumotlar bazasini boshqarish tizimlari", "O'quv qo'llanma", 2021, "Axborot tizimlari", "978-9943-02-010-1", 6),
        ("Python dasturlash asoslari", "O'quv qo'llanma", 2022, "Dasturlash", "978-9943-02-011-8", 5),
        ("Algoritmlar va ma'lumotlar tuzilmalari", "O'quv qo'llanma", 2020, "Dasturlash", "978-9943-02-012-5", 4),
        ("Clean Code", "Robert C. Martin", 2008, "Dasturlash", "978-0132350884", 2),
        ("Kompyuter tarmoqlari", "O'quv qo'llanma", 2019, "Axborot tizimlari", "978-9943-02-013-2", 3),
    ]
    db.executemany("INSERT INTO books (title, author, year, category, isbn, total_copies, available) VALUES (?,?,?,?,?,?,?)",
                   [b + (b[-1],) for b in books])
    students = [
        ("Aliyev Jasur", "AT-21", "KT-1001", "+998 90 123 45 67"),
        ("Karimova Madina", "AT-21", "KT-1002", "+998 91 234 56 78"),
        ("Rahimov Sardor", "AT-22", "KT-1003", "+998 93 345 67 89"),
        ("Tursunova Dilnoza", "AT-22", "KT-1004", "+998 94 456 78 90"),
        ("Yusupov Bekzod", "DI-21", "KT-1005", "+998 97 567 89 01"),
        ("Saidova Nilufar", "DI-21", "KT-1006", "+998 99 678 90 12"),
        ("Ergashev Otabek", "DI-22", "KT-1007", "+998 90 789 01 23"),
        ("Normatova Shahnoza", "AT-23", "KT-1008", "+998 91 890 12 34"),
    ]
    db.executemany("INSERT INTO students (full_name, group_name, card_number, phone, created_at) VALUES (?,?,?,?,?)",
                   [s + ((t - timedelta(days=90)).isoformat(),) for s in students])
    # (kitob, talaba, necha kun oldin berilgan, necha kun oldin qaytarilgan yoki None)
    hist = [(1, 1, 60, 50), (5, 1, 40, 30), (1, 2, 45, 33), (9, 2, 35, 20), (8, 3, 50, 38), (5, 3, 30, 18),
            (2, 4, 28, 16), (1, 5, 25, 14), (9, 6, 22, 10), (10, 7, 20, 3), (5, 8, 18, 6), (8, 2, 15, 2),
            # faol berishlar
            (1, 1, 5, None), (9, 1, 3, None), (5, 2, 10, None), (3, 3, 20, None), (8, 4, 18, None),
            (7, 5, 2, None), (11, 6, 7, None), (10, 8, 1, None)]
    for b, s, ago, ret in hist:
        issued = t - timedelta(days=ago)
        db.execute("INSERT INTO loans (book_id, student_id, issued_on, due_on, returned_on) VALUES (?,?,?,?,?)",
                   (b, s, issued.isoformat(), (issued + timedelta(days=LOAN_DAYS_DEFAULT)).isoformat(),
                    (t - timedelta(days=ret)).isoformat() if ret is not None else None))
        if ret is None:
            db.execute("UPDATE books SET available = available - 1 WHERE id = ?", (b,))
    db.execute("INSERT INTO users (username, password_hash, full_name, role) VALUES (?,?,?,?)",
               ("admin", generate_password_hash("admin123"), "Kutubxonachi", "admin"))
    db.execute("INSERT INTO users (username, password_hash, full_name, role, student_id) VALUES (?,?,?,?,?)",
               ("jasur", generate_password_hash("talaba123"), "Aliyev Jasur", "student", 1))


app = create_app()

if __name__ == "__main__":
    if "--init" in sys.argv or not os.path.exists(app.config["DATABASE"]):
        init_db(app)
        print("Ma'lumotlar bazasi yaratildi. Login: admin / admin123, talaba: jasur / talaba123")
    if "--init" not in sys.argv or "--run" in sys.argv:
        app.run(debug=False, host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 5000)))

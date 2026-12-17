"""Kutubxona axborot tizimi uchun avtomatik testlar (Waterfall: 4-bosqich – Testlash).

Ishga tushirish:  python -m pytest -v
Har bir test SRS hujjatidagi talab (FR/BR) raqamiga bog'langan.
"""
import os
import sys
import tempfile
from datetime import date, timedelta

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import create_app, init_db  # noqa: E402

TODAY = date(2026, 12, 1)


@pytest.fixture
def app():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    a = create_app({"TESTING": True, "DATABASE": path, "TODAY": TODAY, "SECRET_KEY": "test"})
    init_db(a)
    yield a
    os.unlink(path)


@pytest.fixture
def admin(app):
    c = app.test_client()
    c.post("/login", data={"username": "admin", "password": "admin123"})
    return c


def q(app, sql, *args):
    with app.app_context():
        return app.get_db().execute(sql, args).fetchone()


# ---------------- FR-1: Avtorizatsiya ----------------
def test_tc01_login_success(app):
    r = app.test_client().post("/login", data={"username": "admin", "password": "admin123"}, follow_redirects=True)
    assert "Bosh sahifa" in r.get_data(as_text=True)


def test_tc02_login_wrong_password(app):
    r = app.test_client().post("/login", data={"username": "admin", "password": "xato"}, follow_redirects=True)
    assert "noto&#39;g&#39;ri" in r.get_data(as_text=True) or "noto'g'ri" in r.get_data(as_text=True)


def test_tc03_protected_page_redirects_to_login(app):
    r = app.test_client().get("/books")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_tc04_student_cannot_open_admin_pages(app):
    c = app.test_client()
    c.post("/login", data={"username": "jasur", "password": "talaba123"})
    assert c.get("/students").status_code == 403
    assert c.get("/my").status_code == 200


# ---------------- FR-2: Kitoblar fondi ----------------
def test_tc05_add_book(app, admin):
    admin.post("/books/new", data={"title": "Test kitob", "author": "Muallif", "total_copies": "4", "year": "2024"})
    b = q(app, "SELECT * FROM books WHERE title='Test kitob'")
    assert b["total_copies"] == 4 and b["available"] == 4


def test_tc06_add_book_validation(app, admin):
    n0 = q(app, "SELECT COUNT(*) FROM books")[0]
    admin.post("/books/new", data={"title": "", "author": "", "total_copies": "-1"})
    assert q(app, "SELECT COUNT(*) FROM books")[0] == n0


def test_tc07_search_books(app, admin):
    html = admin.get("/books?q=Qodiriy").get_data(as_text=True)
    assert "O&#39;tkan kunlar" in html or "O'tkan kunlar" in html
    assert "Clean Code" not in html


def test_tc08_edit_book_keeps_loaned_copies(app, admin):
    # 1-kitob: 5 nusxa, 2 tasi talabada (seed)
    b = q(app, "SELECT * FROM books WHERE id=1")
    on_loan = b["total_copies"] - b["available"]
    admin.post("/books/1/edit", data={"title": b["title"], "author": b["author"], "total_copies": "7"})
    b2 = q(app, "SELECT * FROM books WHERE id=1")
    assert b2["total_copies"] == 7 and b2["available"] == 7 - on_loan


def test_tc09_cannot_delete_book_with_history(app, admin):
    admin.post("/books/1/delete")
    assert q(app, "SELECT COUNT(*) FROM books WHERE id=1")[0] == 1


# ---------------- FR-3: Talabalar ----------------
def test_tc10_add_student_and_unique_card(app, admin):
    admin.post("/students/new", data={"full_name": "Yangi Talaba", "group_name": "AT-24", "card_number": "KT-2000"})
    admin.post("/students/new", data={"full_name": "Boshqa", "group_name": "AT-24", "card_number": "KT-2000"})
    assert q(app, "SELECT COUNT(*) FROM students WHERE card_number='KT-2000'")[0] == 1


# ---------------- FR-4: Kitob berish (BR-1, BR-2, BR-3) ----------------
def test_tc11_issue_book_decrements_available(app):
    with app.app_context():
        db = app.get_db()
        before = db.execute("SELECT available FROM books WHERE id=12").fetchone()[0]
        ok, _ = app.issue_book(db, 12, 7)
        after = db.execute("SELECT available FROM books WHERE id=12").fetchone()[0]
        loan = db.execute("SELECT * FROM loans ORDER BY id DESC LIMIT 1").fetchone()
    assert ok and after == before - 1
    assert loan["due_on"] == (TODAY + timedelta(days=14)).isoformat()


def test_tc12_no_free_copy(app):
    with app.app_context():
        db = app.get_db()
        db.execute("UPDATE books SET available=0 WHERE id=12")
        ok, msg = app.issue_book(db, 12, 7)
    assert not ok and "qolmagan" in msg


def test_tc13_limit_three_books(app):
    with app.app_context():
        db = app.get_db()
        # 1-talabada 2 ta kitob bor -> 3-si beriladi, 4-si rad etiladi
        assert app.issue_book(db, 12, 1)[0]
        ok, msg = app.issue_book(db, 6, 1)
    assert not ok and "limit" in msg


def test_tc14_student_with_overdue_book_blocked(app):
    with app.app_context():
        ok, msg = app.issue_book(app.get_db(), 12, 3)   # 3-talabada muddati o'tgan kitob bor
    assert not ok and "muddati o'tgan" in msg


# ---------------- FR-5: Qaytarish va jarima (BR-4) ----------------
def test_tc15_return_on_time_no_fine(app):
    with app.app_context():
        db = app.get_db()
        lid = db.execute("SELECT id FROM loans WHERE student_id=1 AND returned_on IS NULL").fetchone()[0]
        ok, _, fine = app.return_book(db, lid)
    assert ok and fine == 0


def test_tc16_return_late_fine(app):
    with app.app_context():
        db = app.get_db()
        lid = db.execute("SELECT id FROM loans WHERE student_id=3 AND returned_on IS NULL").fetchone()[0]
        ok, _, fine = app.return_book(db, lid)
    assert ok and fine == 6 * 1000   # 20 kun oldin olingan, muddat 14 kun -> 6 kun kechikkan


def test_tc17_double_return_rejected(app):
    with app.app_context():
        db = app.get_db()
        lid = db.execute("SELECT id FROM loans WHERE returned_on IS NOT NULL").fetchone()[0]
        ok, _, _ = app.return_book(db, lid)
    assert not ok


# ---------------- FR-6: Muddati o'tganlar va hisobot ----------------
def test_tc18_overdue_list(app, admin):
    html = admin.get("/loans?f=overdue").get_data(as_text=True)
    assert "Rahimov Sardor" in html and "Tursunova Dilnoza" in html
    assert "Aliyev Jasur" not in html


def test_tc19_reports_page(app, admin):
    html = admin.get("/reports").get_data(as_text=True)
    assert "Eng ko&#39;p o&#39;qilgan" in html or "Eng ko'p o'qilgan" in html
    assert "Software Engineering" in html


def test_tc20_student_sees_only_own_loans(app):
    c = app.test_client()
    c.post("/login", data={"username": "jasur", "password": "talaba123"})
    html = c.get("/my").get_data(as_text=True)
    assert "Python dasturlash asoslari" in html
    assert "Ufq" not in html  # boshqa talabaning kitobi

# Fakultet kutubxonasi axborot tizimi

**Loyiha holati:** v1.0 – asosiy funksiyalar tayyor

🌐 Jonli tizim: https://rahimjonova.pythonanywhere.com  ·  📄 [CHANGELOG](CHANGELOG.md)

"Waterfall modelining real loyihalardagi qo'llanilishi" mavzusidagi guruhli loyihaning amaliy mahsuloti.
Tizim Waterfall modelining 6 bosqichi asosida ishlab chiqilgan: Talablar (SRS) → Loyihalash (SDD) →
Kodlash → Testlash → Joriy etish → Qo'llab-quvvatlash.

## Imkoniyatlar
- Login/parol bilan kirish, 2 ta rol: **kutubxonachi (admin)** va **talaba**
- Kitoblar fondi: qo'shish, tahrirlash, o'chirish, qidirish (nomi, muallifi, turkumi, ISBN)
- Talabalarni ro'yxatga olish, kitobxon tarixi
- Kitob berish / qaytarish, muddati o'tganlar ro'yxati, jarimani avtomatik hisoblash
- Hisobotlar: eng ko'p o'qilgan kitoblar, eng faol kitobxonlar, turkumlar bo'yicha talab
- Talaba kabineti: o'z kitoblari, qaytarish muddati, jarima

## Biznes qoidalar
| Kod | Qoida |
|---|---|
| BR-1 | Kitob standart 14 kunga beriladi (1–60 kun oralig'ida) |
| BR-2 | Bitta talabada bir vaqtda ko'pi bilan 3 ta kitob |
| BR-3 | Muddati o'tgan kitobi bor talabaga yangi kitob berilmaydi |
| BR-4 | Kechiktirilgan har bir kun uchun 1 000 so'm jarima |

## Ishga tushirish
```bash
python -m venv venv
venv\Scripts\activate          # Windows   (Linux/Mac: source venv/bin/activate)
pip install -r requirements.txt
python app.py --init --run     # bazani namunaviy ma'lumotlar bilan yaratib, serverni ishga tushiradi
```
Brauzerda oching: http://127.0.0.1:5000

| Rol | Login | Parol |
|---|---|---|
| Kutubxonachi | admin | admin123 |
| Talaba | jasur | talaba123 |

Keyingi safar faqat `python app.py` (baza saqlanib qoladi). Bazani boshidan yaratish: `python app.py --init`.

## Testlar
```bash
python -m pytest -v
ruff check .
```
20 ta avtomatik test (TC-01 … TC-20) SRS dagi funksional talablar va biznes qoidalarni tekshiradi.

## Internetga joylashtirish (PythonAnywhere)
Tizim https://rahimjonova.pythonanywhere.com manzilida ishlaydi. Yangi versiyani serverga chiqarish:
```bash
cd ~/kutubxona && git pull origin main
```
so'ng PythonAnywhere → **Web** → **Reload**.

## Jamoaviy ishlash tartibi (Git Flow)
| Tarmoq | Vazifasi |
|---|---|
| `main` | Ishlab chiqarishdagi (saytdagi) kod, faqat reliz va hotfix orqali o'zgaradi |
| `develop` | Integratsiya tarmog'i, barcha feature'lar shu yerga PR orqali qo'shiladi |
| `feature/KUT-N-qisqa-nom` | Yangi funksiya, `develop` dan chiqadi va unga qaytadi |
| `release/X.Y.Z` | Reliz tayyorlash: versiya va CHANGELOG |
| `hotfix/X.Y.Z` | Saytdagi shoshilinch tuzatish, `main` dan chiqib `main` va `develop` ga qaytadi |

Commit xabarlari [Conventional Commits](https://www.conventionalcommits.org/) formatida: `feat:`, `fix:`, `test:`, `docs:`, `chore:`.
Kod ko'rigi: [docs/code-review-checklist.md](docs/code-review-checklist.md).

## Loyiha tuzilmasi
```
app.py              – ilova (marshrutlar, biznes mantiq, bazani yaratish)
schema.sql          – ma'lumotlar bazasi sxemasi (4 jadval)
templates/          – HTML sahifalar (Jinja2)
static/style.css    – interfeys uslublari
tests/test_app.py   – avtomatik testlar
CHANGELOG.md        – versiyalar tarixi
docs/               – jamoa hujjatlari (kod ko'rigi nazorat ro'yxati)
.github/            – PR shabloni va CI (GitHub Actions)
```

## Texnologiyalar
Python 3.10+, Flask 3, SQLite 3, Jinja2, HTML5/CSS3, pytest, Git.

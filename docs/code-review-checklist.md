# Kod ko'rigi nazorat ro'yxati

PR ni "Approve" qilishdan oldin ko'rib chiquvchi quyidagi 10 savolga javob beradi.

1. **Vazifa bajarilganmi?** Kod issue'da yozilgan talabni to'liq bajaradimi?
2. **Testlar bormi?** Yangi funksiya uchun test yozilganmi, chegaraviy holatlar (0, bo'sh ro'yxat, 100%) qamralganmi?
3. **CI yashilmi?** `ruff check .` va `pytest` GitHub Actions'da muvaffaqiyatli o'tganmi?
4. **Nomlar tushunarlimi?** O'zgaruvchi va funksiya nomlari vazifasini aniq ifodalaydimi (`calc` emas, `on_time_percent`)?
5. **Takrorlanish yo'qmi?** Bir xil kod bir necha joyda nusxalanmaganmi?
6. **Murakkablik o'rinlimi?** Sodda yechim bor bo'lsa, keraksiz murakkablik qo'shilmaganmi?
7. **Xavfsizlik:** SQL so'rovlarida satr birlashtirish yo'qmi (faqat `?` parametrlar)? Parollar va maxfiy kalitlar kodda yo'qmi? Foydalanuvchi kiritgan manzilga to'g'ridan-to'g'ri yo'naltirish yo'qmi?
8. **Biznes qoidalar buzilmaganmi?** BR-1…BR-4 (14 kun, 3 ta kitob limiti, qarzdorga kitob berilmasligi, jarima) avvalgidek ishlaydimi?
9. **Interfeys:** Yangi sahifa yoki tugma o'zbek tilida, mavjud uslubga mos va telefon ekranida ham qulaymi?
10. **Hujjatlar:** README yoki CHANGELOG yangilanishi kerakmi? PR shabloni to'liq to'ldirilganmi, `Closes #N` yozilganmi?

**Izoh turlari:** `[majburiy]` – birlashtirishdan oldin tuzatilishi shart; `[taklif]` – yaxshilash g'oyasi; `[savol]` – tushunish uchun.

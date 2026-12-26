# Telegram bot va Mini App

Bu hujjat Telegram botni va bot ichidagi mini ilovani (Mini App) ishga tushirish, sozlash va ishlatishni tushuntiradi.

## Qanday ishlaydi

```
 Web panel / Mini App ──► Django API ──► Telegram Bot API   (guruhga yangi topshiriq, shaxsiy bildirishnomalar)
                             ▲
   Telegram ──► bot/ (aiogram, long polling) ──► /api/v1/bot/*   (guruh, a'zolar, rasmlar; X-Bot-Secret bilan)
```

- **Backend** (`backend/apps/bot/`) xabarlarni o'zi yuboradi: topshiriq yaratilganda guruhga post, ijrochiga va boshqa ishtirokchilarga shaxsiy xabar. Har bir bildirishnoma ilova ichida ham saqlanadi (`/api/v1/notifications/`).
- **Bot servisi** (`bot/`) Telegramdan kelgan yangilanishlarni qabul qiladi: bot guruhga qo'shilishi, guruh a'zolari, guruhdagi rasm va hujjatlar, shaxsiy chatdagi buyruqlar.
- **Mini App** — React ilovaning `/tg` sahifasi. Telegram ichida ochiladi va `initData` orqali avtomatik kiradi (parol yoki SMS kerak emas).

## 1. @BotFather sozlamalari

1. `/newbot` — bot yarating, **token**ni oling (`TELEGRAM_BOT_TOKEN`).
2. `/newapp` — botga Mini App qo'shing:
   - **Web App URL**: `https://<domen>/tg` (masalan, `https://hokimiyat.uz/tg`);
   - **short name**: masalan `app` (`TELEGRAM_MINIAPP_SHORT_NAME`).
   Short name guruhdagi tugmalar uchun kerak: Telegram guruhlarda `web_app` tugmalarini taqiqlaydi, shuning uchun bot `https://t.me/<bot>/<app>?startapp=task_<id>` havolasini yuboradi va u to'g'ridan-to'g'ri topshiriqni ochadi.
3. Guruhdagi barcha rasmlarni ko'rishi uchun botni **guruh administratori** qiling (yoki `/setprivacy` → `Disable`). Administrator bo'lmasa ham bot o'z xabariga **javob (reply)** qilingan rasmlarni ko'radi.

> Mini App faqat **HTTPS** manzilda ishlaydi. Lokal sinov uchun `cloudflared tunnel --url http://localhost:8080` yoki `ngrok http 8080` dan foydalaning va hosil bo'lgan https manzilni BotFather va `.env` ga yozing.

## 2. `.env` sozlamalari

| O'zgaruvchi | Tavsif |
|---|---|
| `TELEGRAM_BOT_TOKEN` | BotFather bergan token (backend va bot uchun) |
| `TELEGRAM_BOT_SECRET` | Bot ↔ backend maxfiy kaliti. Uzun tasodifiy qator: `openssl rand -hex 32` |
| `TELEGRAM_BOT_USERNAME` | Bot username, `@` siz (guruhdagi havolalar uchun) |
| `TELEGRAM_MINIAPP_SHORT_NAME` | BotFather `/newapp` dagi qisqa nom |
| `TELEGRAM_WEBAPP_URL` | Mini App manzili, masalan `https://hokimiyat.uz/tg` |
| `TELEGRAM_NOTIFICATIONS_ENABLED` | `false` — Telegramga hech narsa yuborilmaydi, faqat ilova ichidagi bildirishnomalar |
| `DJANGO_ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `CORS_ALLOWED_ORIGINS` | Domeningizni qo'shing (masalan `hokimiyat.uz`, `https://hokimiyat.uz`) |

## 3. Ishga tushirish

```bash
cp .env.example .env        # va yuqoridagi qiymatlarni to'ldiring
docker compose up -d --build
docker compose logs -f bot  # "Bot ishga tushdi: @..." chiqishi kerak
```

`bot` servisi token sozlanmagan bo'lsa ogohlantirish yozadi va kutib turadi (qayta-qayta o'chib yonmaydi).

Docker'siz (ishlab chiqish uchun):

```bash
cd bot
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
export TELEGRAM_BOT_TOKEN=... TELEGRAM_BOT_SECRET=... BACKEND_URL=http://127.0.0.1:8000/api/v1 \
       TELEGRAM_WEBAPP_URL=https://<tunnel>/tg TELEGRAM_MINIAPP_SHORT_NAME=app
python -m app.main
```

Testlar: `cd bot && python -m unittest discover -s tests -t .` va `cd backend && python manage.py test`.

## 4. Guruhni ulash

1. Botni Telegram guruhga qo'shing (va administrator qiling).
2. Bot guruhga salom yozadi, guruh **«Tasdiq kutilmoqda»** holatida tizimga tushadi.
3. Web panel → **Telegram guruhlar**: guruhga yo'nalish (va kerak bo'lsa mahalla) tanlang, holatini **«Faol»** qiling.
4. Shundan keyin shu guruh tanlangan har bir yangi topshiriq guruhga yuboriladi.

O'rinbosar guruhni o'zi ham ulay oladi: **Mening kabinetim → Telegram guruhlari → Guruhni biriktirish**, u yerga `/id` ko'rsatgan raqamni yozadi. Shu bo'limda tasdiqlangan ishlar yuboriladigan arxiv guruhi ham tanlanadi.

Guruh ID sini bilish uchun guruhda `/id` yozing. Bot guruhdan chiqarilsa, guruh avtomatik «O'chirilgan» bo'ladi.

Barcha mahalla raislari bitta guruhda ishlasa, guruhga **AI-monitoring** ni yoqing: [`GURUH_MONITORING.md`](GURUH_MONITORING.md).

**Guruh a'zolari** botga avtomatik qayd etiladi: guruhga qo'shilganda, chiqqanda (bot administrator bo'lsa) va guruhda yozganda. Telegram hisobi xodim profiliga bog'langan a'zolar Mini App'da guruh topshiriqlarini ko'radi va ularga rasm/hujjat yuklay oladi (qabul qilish, hisobot topshirish va muddat so'rash faqat ijrochiga).

## 5. Xodimni botga ulash

1. Xodim botda `/start` bosadi.
2. «📱 Telefon raqamni yuborish» tugmasi orqali **o'z** raqamini yuboradi.
3. Raqam xodimlar ro'yxatida bo'lsa — hisob darhol bog'lanadi va hali kirmagan xodim avtomatik faollashadi. Bloklangan xodim kira olmaydi. Raqam ro'yxatda bo'lmasa — administratorga ro'yxatdan o'tish so'rovi ketadi (web → Xodimlar → Telegram so'rovlari).

Bog'langan xodimga menyu chiqadi: **📋 Topshiriqlarim**, **🔔 Bildirishnomalar**, **👤 Profil**, **❓ Yordam**, topshiriq yaratish ruxsati borlarga **➕ Topshiriq yaratish**, hamda pastki chap burchakda **«Ilova»** tugmasi (Mini App).

## 6. Topshiriq oqimi

1. **Topshiriq yaratiladi**: webda yoki botda (**➕ Topshiriq yaratish** tugmasi yoki `/new`). Bot yo'nalish, ijrochi, guruh, nom, matn, hisobot turi va muddatni ketma-ket so'raydi. Ruxsat yangi berilgan bo'lsa, tugma `/start` dan keyin chiqadi. Telegram guruh ixtiyoriy.
2. Bot guruhga xabar yuboradi: raqam, nom, tavsif, ijrochi, yo'nalish, mahalla, muddat, talab va **«📱 Topshiriqni ochish»** tugmasi. Talab **jonli foto** bo'lsa tugma **«📸 Jonli foto yuborish»** bo'ladi.
3. Ijrochiga shaxsiy xabar keladi (ilovani ochadigan tugma bilan).
4. Tugma bosilganda Mini App ochiladi, foydalanuvchi `initData` bilan avtomatik kiradi va to'g'ridan-to'g'ri o'sha topshiriq sahifasiga o'tadi.
5. Ijrochi topshiriqni **qabul qiladi**.
6. Fayllar:
   - **Jonli foto** — faqat Mini App kamerasi orqali (galereyadan emas). Suratga vaqt, joylashuv va topshiriq raqami yoziladi; asl nusxa ham saqlanadi.
   - **Boshqa talablar** — Mini App'dan fayl tanlash/kamera yoki guruhda bot xabariga **reply** qilib rasm/hujjat yuborish. Izohga raqam yozish ham ishlaydi: `T-00012`. Bot «✅ T-00012 topshiriqqa biriktirildi» deb javob beradi.
   - Guruhga reply'siz tashlangan hujjatlar «Tasniflanmagan hujjatlar» bo'limiga tushadi (guruhga yo'nalish biriktirilgan bo'lsa).
7. Ijrochi **hisobot topshiradi** → o'rinbosarga xabar ketadi → imzolar → «Bajarildi». Bajarilganda yoki bekor qilinganda bot guruhdagi asl xabarga javob yozadi.
   **AI tekshiruvi** tanlangan topshiriqda imzo o'rniga: mas'ul rasm yoki hujjatni guruhga tashlaydi, bot uni topshiriqqa bog'laydi (bir nechta topshiriq bo'lsa, qaysi biri ekanini so'raydi) va **«📤 Hisobotni yuborish»** tugmasini chiqaradi. Natija guruhga javob bo'lib yoziladi. Batafsil: [`AI_TEKSHIRUV.md`](AI_TEKSHIRUV.md).
8. Kerak bo'lsa ijrochi Mini App'dan **muddat uzaytirishni so'raydi**; qaror haqida xabar keladi.

Bildirishnoma beriladigan hodisalar: yangi topshiriq, qabul qilindi, hisobot topshirildi, imzo kutilmoqda, bajarildi, qaytarildi, bekor qilindi, muddat o'zgardi, muddat so'rovi va unga javob, guruhdan yangi fayl.

## 7. Mini App sahifalari

| Sahifa | Imkoniyatlar |
|---|---|
| Topshiriqlar | «Mening» / «Guruh» topshiriqlari, Faol / Yakunlangan / Hammasi, qidiruv, muddati o'tganlar belgisi |
| Topshiriq | Tafsilotlar, qabul qilish, fayl yuklash, jonli kamera, hisobot topshirish, muddat so'rash, fayllar, tarix |
| Xabarlar | Bildirishnomalar, o'qilmaganlar soni, «Hammasi o'qildi» |
| Profil | Xodim ma'lumotlari va statistikasi |

Mini App Telegram mavzusiga (yorug'/qorong'i) moslashadi, Telegram'ning «Orqaga» tugmasi va vibratsiyasidan foydalanadi.

## 8. API (bot uchun, `X-Bot-Secret` sarlavhasi bilan)

| Metod | Yo'l | Vazifa |
|---|---|---|
| POST | `/api/v1/bot/groups/sync/` | Bot guruhga qo'shildi/chiqarildi (`joined`/`left`) |
| POST | `/api/v1/bot/groups/members/` | Guruh a'zosini qayd etish |
| POST | `/api/v1/bot/groups/upload/` | Guruhdagi rasm/hujjatni topshiriqqa biriktirish |
| POST | `/api/v1/bot/groups/route/` | AI-monitoring: xabarni kim va qaysi usulda qabul qilish |
| POST | `/api/v1/bot/groups/intake/` | AI-monitoring: guruhdagi faylni navbatga olish |
| POST | `/api/v1/bot/groups/confirm/` | AI-monitoring: raisning tugma orqali javobi |
| POST | `/api/v1/bot/groups/rating/` | `/reyting` buyrug'i uchun reyting |
| GET | `/api/v1/bot/users/<telegram_id>/` | Xodim, faol topshiriqlar, o'qilmagan xabarlar |
| GET | `/api/v1/bot/users/<telegram_id>/task-options/` | Topshiriq yaratish uchun yo'nalish, ijrochi va guruhlar |
| POST | `/api/v1/bot/tasks/` | Xodim nomidan topshiriq yaratish |
| POST | `/api/v1/auth/telegram/link/` | Telefon raqami orqali hisobni bog'lash |
| POST | `/api/v1/registration-requests/` | Ro'yxatdan o'tish so'rovi |
| POST | `/api/v1/inbox/receive/` | Tasniflanmagan hujjat |

Mini App uchun (JWT): `POST /api/v1/auth/telegram/` (initData → token), `GET /api/v1/tasks/?scope=own|group`, `GET/POST /api/v1/notifications/…`. To'liq ro'yxat: `/api/docs/`.

## 9. Muammolar

- **Guruhga xabar kelmayapti** — guruh holati «Faol»mi, topshiriqda shu guruh tanlanganmi, `TELEGRAM_BOT_TOKEN` backend'da ham bormi? `docker compose logs backend | grep -i telegram`.
- **Tugma bosilganda «Hisob bog'lanmagan»** — xodim botda `/start` bosib raqamini yuborishi kerak.
- **Tugma Mini App o'rniga botni ochadi** — `TELEGRAM_MINIAPP_SHORT_NAME` sozlanmagan; bot shaxsiy chatda ilova tugmasini beradi.
- **Kamera ochilmaydi** — Telegram'ga kamera ruxsatini bering; Mini App HTTPS orqali ochilishi kerak.
- **Guruhdagi rasmlarni bot ko'rmayapti** — botni administrator qiling yoki rasmni bot xabariga reply qilib yuboring.
- **Shaxsiy xabar kelmayapti** — xodim botni bir marta `/start` qilgan bo'lishi kerak (Telegram aks holda botga yozishni taqiqlaydi).

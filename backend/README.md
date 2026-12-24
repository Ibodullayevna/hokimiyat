# Hokimiyat — Backend (Django REST Framework)

Qorako'l tuman hokimligi topshiriqlarni boshqarish markazi uchun server qismi.
Frontenddagi (`src/`) barcha mock store'lar (topshiriqlar, imzolar, muddat so'rovlari,
tasniflanmagan hujjatlar, xodimlar, vakolatlar, audit, sozlamalar) shu API orqali ishlaydi.

**Stek:** Django 5.2 LTS · Django REST Framework · SimpleJWT · drf-spectacular (Swagger/ReDoc) ·
django-cors-headers · django-filter · PostgreSQL (yoki lokal SQLite)

AI navbati uchun alohida jarayon kerak: `python manage.py run_worker` (batafsil: [`docs/AI_TEKSHIRUV.md`](../docs/AI_TEKSHIRUV.md)).

## Ishga tushirish

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # kerakli qiymatlarni o'zgartiring (yoki o'zgaruvchilarni export qiling)
python manage.py migrate
python manage.py seed_demo      # ixtiyoriy: demo ma'lumotlar
python manage.py runserver
```

> `.env` fayli avtomatik o'qilmaydi — o'zgaruvchilarni shell orqali export qiling yoki
> docker `--env-file .env` dan foydalaning. `DATABASE_URL` berilmasa SQLite ishlatiladi.

`seed_demo` har bir demo xodimga `+99890000000X` telefon raqamini beradi va ro'yxatini chiqaradi.
DEBUG rejimida SMS kod server logiga yoziladi, shuning uchun Swagger'da `otp/request` → logdagi kod →
`otp/verify` orqali kirish mumkin. Faqat lokal muhit uchun.

Docker: butun tizim (PostgreSQL + API + frontend) ildizdagi `docker-compose.yml` orqali ishga tushadi,
qarang: [README](../README.md#docker-bilan-ishga-tushirish). Konteyner ishga tushganda `migrate`,
`SEED_DEMO=true` bo'lsa `seed_demo`, `ADMIN_PHONE` bo'lsa `ensure_admin` bajariladi. Statik fayllar WhiteNoise orqali beriladi.

Birinchi administratorni qo'lda yaratish:

```bash
python manage.py ensure_admin --phone +998901234567 --full-name "Tizim administratori"
```

## Hujjatlar

| Manzil | Tavsif |
| --- | --- |
| `/api/docs/` | Swagger UI |
| `/api/redoc/` | ReDoc |
| `/api/schema/` | OpenAPI 3 sxema (YAML) |
| `/admin/` | Django admin |

Swagger'da avval `auth/otp/verify/` orqali token oling, so'ng **Authorize** tugmasini bosib `access` tokenni kiriting.

## Avtorizatsiya (JWT)

Ikki xil kirish usuli bor, ikkalasi ham oxirida bir xil JWT (`access` + `refresh`) qaytaradi.

### 1. Veb (brauzer): telefon raqam + SMS kod (Eskiz)

```http
POST /api/v1/auth/otp/request/   {"phone": "+998901234567"}
→ {"detail": "...", "phone": "+998 90 *** ** 67", "expires_in": 120, "resend_in": 60}

POST /api/v1/auth/otp/verify/    {"phone": "+998901234567", "code": "123456"}
→ {"access": "...", "refresh": "...", "user": {..., "permissions": [...]}}
```

- Kod raqam tizimdagi xodimga tegishli bo'lsa yuboriladi. Admin qo'shgan, lekin hali kirmagan xodim
  (`active=false, blocked=false`) kodni tasdiqlaganda **avtomatik faollashadi**. Admin bloklagan xodimga
  (`blocked=true`) kod yuborilmaydi. Javob har doim bir xil —
  qaysi raqamlar ro'yxatda borligini bilib bo'lmaydi.
- Kod 6 xonali, 120 soniya amal qiladi, bazada faqat HMAC xeshi saqlanadi, bir marta ishlatiladi.
- 5 ta noto'g'ri urinishdan keyin kod bekor bo'ladi; qayta so'rash 60 soniyadan keyin, soatiga 5 tagacha.
- Raqam istalgan formatda qabul qilinadi (`90 123 45 67`, `998901234567`) va `+998XXXXXXXXX` ga keltiriladi.
  Xodimlarning telefon raqami takrorlanmas.
- `SMS_BACKEND=console` (DEBUG'da standart) — kod SMS o'rniga server logiga yoziladi.
  `SMS_BACKEND=eskiz` — `ESKIZ_EMAIL`, `ESKIZ_PASSWORD`, `ESKIZ_FROM` kerak. Eskiz faqat tasdiqlangan
  shablon matnlarini yuboradi, shuning uchun `OTP_MESSAGE_TEMPLATE` Eskiz kabinetidagi shablon bilan bir xil bo'lsin.

### 2. Telegram bot ichidagi Mini App (WebApp): initData

```http
POST /api/v1/auth/telegram/      {"init_data": "<Telegram.WebApp.initData>"}
→ {"access": "...", "refresh": "...", "user": {...}}
```

- `initData` imzosi `TELEGRAM_BOT_TOKEN` bilan tekshiriladi (HMAC-SHA256, `WebAppData` kaliti) va
  `auth_date` `TELEGRAM_INIT_DATA_MAX_AGE` soniyadan eski bo'lmasligi kerak.
- Telegram ID ga bog'langan xodim profili ochiladi. Bog'lanmagan bo'lsa — `403`, `code: "telegram_not_linked"`.
- Bog'lash: bot foydalanuvchidan `request_contact` tugmasi bilan raqam oladi va **faqat**
  `contact.user_id == message.from.id` bo'lsa (o'z raqami) quyidagini chaqiradi:

```http
POST /api/v1/auth/telegram/link/   X-Bot-Secret: <TELEGRAM_BOT_SECRET>
{"telegram_id": "123456789", "phone": "+998901234567"}
```

  Shu raqamli xodim topilsa, uning profiliga Telegram ID yoziladi, hali kirmagan bo'lsa faollashadi va keyingi Mini App kirishlari ishlaydi.

### Boshqa auth endpointlari

| Endpoint | Tavsif |
| --- | --- |
| `POST /api/v1/auth/refresh/` | Access tokenni yangilash (refresh rotatsiya qilinadi) |
| `POST /api/v1/auth/verify/` | Tokenni tekshirish |
| `POST /api/v1/auth/logout/` | Refresh tokenni bekor qilish (blacklist) |
| `GET/PATCH /api/v1/auth/me/` | Joriy foydalanuvchi, ruxsatlar, vakolatlar |
| `POST /api/v1/auth/login/` | Login + parol — **standart o'chirilgan**, faqat `AUTH_PASSWORD_LOGIN_ENABLED=true` bo'lsa |
| `POST /api/v1/auth/change-password/` | Parolni o'zgartirish (parol bilan kirish yoqilgan bo'lsa) |

Har bir so'rovda: `Authorization: Bearer <access>`.

## Asosiy endpointlar (`/api/v1/`)

| Resurs | Endpointlar |
| --- | --- |
| Topshiriqlar | `GET/POST tasks/`, `GET tasks/{id}/`, `POST tasks/{id}/accept/`, `submit/`, `sign/`, `return/`, `cancel/`, `change-deadline/`, `POST tasks/bulk-sign/` |
| Hujjatlar | `GET/POST tasks/{id}/documents/` (multipart), `POST tasks/{id}/documents/{doc}/view/` |
| Izohlar | `GET/POST tasks/{id}/comments/` |
| Muddat so'rovlari | `GET/POST extension-requests/`, `POST extension-requests/{id}/opinion/`, `decide/`, `GET tasks/{id}/extension-requests/` |
| Tasniflanmagan hujjatlar | `GET inbox/`, `POST inbox/{id}/attach/`, `POST inbox/receive/` (Telegram bot) |
| Xodimlar | `users/` CRUD (o'chirish = faolsizlantirish), `POST users/{id}/set-password/`, `POST users/import/` |
| Vakolatlar | `GET/POST delegations/`, `POST delegations/{id}/revoke/` |
| Telegram ro'yxatdan o'tish | `GET/POST registration-requests/`, `POST registration-requests/{id}/approve/`, `reject/` |
| Tashkiliy tuzilma | `directions/`, `mahallas/`, `groups/` CRUD |
| Audit | `GET audit/` (filtrlar: `category`, `actor`, `task`, `occurred_from`, `occurred_to`) |
| Boshqalar | `GET dashboard/`, `GET/PUT/PATCH settings/`, `GET health/`, `GET system/info/` (versiya, yuklangan vaqt) |
| Rollar | `roles/` CRUD, `GET permissions/` (ruxsatlar ro'yxati); xodimda `role`, `extra_permissions`, `denied_permissions` |

Fayllar: hujjat serializer'laridagi `url`/`original_url` imzolangan havola (`files/<token>/`, 1 soat amal qiladi),
shuning uchun `<img>`/`<iframe>` JWT sarlavhasiz ochishi mumkin. `?download=1` faylni yuklab olish sifatida beradi.

`GET tasks/?full=true` ro'yxatni to'liq ma'lumot (hujjatlar, imzolar, tarix) bilan qaytaradi — frontend shundan foydalanadi.

Topshiriqlar filtri: `status` (bir nechta), `direction`, `executor`, `mahalla`, `group`, `requirement`,
`overdue`, `awaiting_me`, `due_from/due_to`, `created_from/created_to`, `search`, `ordering`.

## Ish jarayoni

```
NEW ──accept (ijrochi)──▶ IN_PROGRESS ──submit──▶ DEPUTY_REVIEW ──sign (zam)──▶ FINAL_REVIEW ──sign (yakuniy)──▶ COMPLETED
                               ▲                        │                           │
                               └──── RETURNED ◀──return─┴───────────return──────────┘
istalgan ochiq holat ──cancel──▶ CANCELLED
```

- Ruxsatlar ro'yxati `apps/core/permissions.py` da (kodlari frontenddagi `permissions.ts` bilan bir xil), rollar esa bazada (`AccessRole`).
- Xodim ruxsatlari = rol + `extra_permissions` − `denied_permissions`. Yangi qoida yozganda rolni emas, `has_permission(user, Perm.X)` ni tekshiring.
- Ko'rinish: `VIEW_ALL_TASKS` — hammasi, `VIEW_DIRECTION_TASKS` — o'z yo'nalishi, aks holda faqat o'ziga berilgan va o'zi yaratgan topshiriqlar.
- Imzo qo'yilgandan keyin yangi hujjat yuklansa, yangi imzo bosqichi boshlanadi (qayta imzolash).
- Bosqich muddati o'tib ketgan bo'lsa, holat o'zgarganda kechikish (`delays`) yoziladi.
- Vakolat berilganda o'rinbosar xodim egasining nomidan ishlaydi; imzoda `on_behalf_of` saqlanadi.
- Har bir amal `timeline` va audit jurnaliga yoziladi.
- Fayllar: pdf, docx, xlsx, jpg, jpeg, png, heic; hajm chegarasi sozlamalardan (≤100 MB); SHA-256 checksum.

## Telegram bot integratsiyasi

Bot so'rovlari JWT o'rniga `X-Bot-Secret: <TELEGRAM_BOT_SECRET>` sarlavhasi bilan yuboriladi:

- `POST /api/v1/auth/telegram/link/` — `telegram_id`, `phone` (Telegram hisobini xodimga bog'lash)
- `POST /api/v1/registration-requests/` — `telegram_id`, `full_name`, `phone`
- `POST /api/v1/inbox/receive/` — multipart: `file`, `sender_name`, `sender_telegram_id`, `group_telegram_id` yoki `direction`

## CORS

`CORS_ALLOWED_ORIGINS` (vergul bilan) — standart: `http://localhost:5173`, `http://127.0.0.1:5173`,
`http://localhost:4173`. CORS faqat `/api/` va `/media/` uchun yoqilgan.

## Testlar

```bash
python manage.py test
ruff check . && ruff format --check .
python manage.py spectacular --validate --fail-on-warn --file /dev/null
```

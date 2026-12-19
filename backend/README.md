# Hokimiyat — Backend (Django REST Framework)

Qorako'l tuman hokimligi topshiriqlarni boshqarish markazi uchun server qismi.
Frontenddagi (`src/`) barcha mock store'lar (topshiriqlar, imzolar, muddat so'rovlari,
tasniflanmagan hujjatlar, xodimlar, vakolatlar, audit, sozlamalar) shu API orqali ishlaydi.

**Stek:** Django 5.2 LTS · Django REST Framework · SimpleJWT · drf-spectacular (Swagger/ReDoc) ·
django-cors-headers · django-filter · PostgreSQL (yoki lokal SQLite)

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

`seed_demo` foydalanuvchilari: `admin`, `hokim`, `final`, `deputy1..6`, `executor1..6`,
parol — `Hokimiyat2026!` (`--password` bilan o'zgartirish mumkin). Faqat lokal muhit uchun.

Docker:

```bash
docker build -t hokimiyat-api backend
docker run --env-file backend/.env -p 8000:8000 hokimiyat-api
```

## Hujjatlar

| Manzil | Tavsif |
| --- | --- |
| `/api/docs/` | Swagger UI |
| `/api/redoc/` | ReDoc |
| `/api/schema/` | OpenAPI 3 sxema (YAML) |
| `/admin/` | Django admin |

Swagger'da **Authorize** tugmasini bosib `access` tokenni kiriting.

## Avtorizatsiya (JWT)

```http
POST /api/v1/auth/login/        {"username": "...", "password": "..."}
→ {"access": "...", "refresh": "...", "user": {..., "permissions": [...], "acting_for": [...]}}

Authorization: Bearer <access>
```

| Endpoint | Tavsif |
| --- | --- |
| `POST /api/v1/auth/login/` | Login, access + refresh token va profil |
| `POST /api/v1/auth/refresh/` | Access tokenni yangilash (refresh rotatsiya qilinadi) |
| `POST /api/v1/auth/verify/` | Tokenni tekshirish |
| `POST /api/v1/auth/logout/` | Refresh tokenni bekor qilish (blacklist) |
| `GET/PATCH /api/v1/auth/me/` | Joriy foydalanuvchi, ruxsatlar, vakolatlar |
| `POST /api/v1/auth/change-password/` | Parolni o'zgartirish |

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
| Boshqalar | `GET dashboard/`, `GET/PUT/PATCH settings/`, `GET roles/`, `GET health/` |

Topshiriqlar filtri: `status` (bir nechta), `direction`, `executor`, `mahalla`, `group`, `requirement`,
`overdue`, `awaiting_me`, `due_from/due_to`, `created_from/created_to`, `search`, `ordering`.

## Ish jarayoni

```
NEW ──accept (ijrochi)──▶ IN_PROGRESS ──submit──▶ DEPUTY_REVIEW ──sign (zam)──▶ FINAL_REVIEW ──sign (yakuniy)──▶ COMPLETED
                               ▲                        │                           │
                               └──── RETURNED ◀──return─┴───────────return──────────┘
istalgan ochiq holat ──cancel──▶ CANCELLED
```

- Rollar va ruxsatlar `apps/core/permissions.py` da — frontenddagi `permissions.ts` bilan bir xil.
- Ko'rinish: O'rinbosar — faqat o'z yo'nalishi, Ijrochi — faqat o'ziga biriktirilgan, Admin — topshiriqlarni ko'rmaydi.
- Imzo qo'yilgandan keyin yangi hujjat yuklansa, yangi imzo bosqichi boshlanadi (qayta imzolash).
- Bosqich muddati o'tib ketgan bo'lsa, holat o'zgarganda kechikish (`delays`) yoziladi.
- Vakolat berilganda o'rinbosar xodim egasining nomidan ishlaydi; imzoda `on_behalf_of` saqlanadi.
- Har bir amal `timeline` va audit jurnaliga yoziladi.
- Fayllar: pdf, docx, xlsx, jpg, jpeg, png, heic; hajm chegarasi sozlamalardan (≤100 MB); SHA-256 checksum.

## Telegram bot integratsiyasi

Bot so'rovlari JWT o'rniga `X-Bot-Secret: <TELEGRAM_BOT_SECRET>` sarlavhasi bilan yuboriladi:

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

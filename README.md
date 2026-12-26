# Hokimlik Monitoring Platformasi

![React](https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-6-3178C6?style=flat-square&logo=typescript&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-8-646CFF?style=flat-square&logo=vite&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-4-06B6D4?style=flat-square&logo=tailwindcss&logoColor=white)
![Status](https://img.shields.io/badge/Status-Frontend_Demo-176B5F?style=flat-square)

Hokimlik topshiriqlari ijrosini monitoring qilish, elektron hujjatlar almashinuvini boshqarish, ijro intizomini nazorat qilish va bosqichma-bosqich tasdiqlash jarayonlarini raqamlashtirish uchun ishlab chiqilgan veb-platformaning frontend qismi.

Platforma rahbariyat, hokim o‘rinbosarlari, mas’ul ijrochilar va administratorlar uchun yagona ish muhitini taqdim etadi.

> [!IMPORTANT]
> Ushbu repository loyihaning frontend qismini o‘z ichiga oladi. Frontend Django REST API backendga ([`backend/`](backend/README.md)) to‘liq ulangan, butun tizim Docker orqali ishga tushadi. Telegram bot ([`bot/`](bot/)) va Mini App (`/tg`) haqida: [`docs/TELEGRAM_BOT.md`](docs/TELEGRAM_BOT.md). AI tekshiruvi, o‘rinbosar kabinetlari va arxiv: [`docs/AI_TEKSHIRUV.md`](docs/AI_TEKSHIRUV.md). Telegram guruh monitoringi, foiz, reyting va PDF hisobot: [`docs/GURUH_MONITORING.md`](docs/GURUH_MONITORING.md).

---

## Mundarija

- [Loyiha haqida](#loyiha-haqida)
- [Asosiy imkoniyatlar](#asosiy-imkoniyatlar)
- [Foydalanuvchi rollari](#foydalanuvchi-rollari)
- [Topshiriq hayot sikli](#topshiriq-hayot-sikli)
- [Texnologiyalar](#texnologiyalar)
- [Loyiha arxitekturasi](#loyiha-arxitekturasi)
- [O‘rnatish](#ornatish)
- [Ishga tushirish](#ishga-tushirish)
- [Docker bilan ishga tushirish](#docker-bilan-ishga-tushirish)
- [Mavjud sahifalar](#mavjud-sahifalar)
- [Hujjatlar bilan ishlash](#hujjatlar-bilan-ishlash)
- [Kamera va watermark](#kamera-va-watermark)
- [Monitoring va hisobotlar](#monitoring-va-hisobotlar)
- [Interfeys dizayni](#interfeys-dizayni)
- [Responsive va PWA](#responsive-va-pwa)
- [Backend integratsiyasi](#backend-integratsiyasi)
- [Xavfsizlik](#xavfsizlik)
- [Optimizatsiya](#optimizatsiya)
- [Mavjud buyruqlar](#mavjud-buyruqlar)
- [Deployment](#deployment)
- [Loyiha holati](#loyiha-holati)
- [Keyingi rivojlantirish](#keyingi-rivojlantirish)
- [Muallif](#muallif)

---

## Loyiha haqida

Hokimlik Monitoring Platformasi tashkilot ichidagi topshiriqlarni markazlashtirilgan holda boshqarish va ularning bajarilishini kuzatish uchun mo‘ljallangan.

Tizim har bir topshiriqning joriy holati, mas’ul shaxsi, ijro muddati, biriktirilgan hujjatlari va tasdiqlash bosqichlarini ko‘rsatadi.

### Loyihaning asosiy maqsadlari

- Topshiriqlar ijrosini yagona platformada nazorat qilish.
- Rahbariyat uchun tezkor monitoring imkoniyatini yaratish.
- Ijro intizomini yaxshilash.
- Har bir bosqichdagi mas’uliyatni aniq belgilash.
- Hujjatlar almashinuvini raqamlashtirish.
- Kechikish sabablarini aniqlash.
- Mahallalar faoliyatini tahlil qilish.
- Hisobotlarni shakllantirish jarayonini soddalashtirish.
- Foydalanuvchilar faoliyatini jurnal orqali kuzatish.

---

## Asosiy imkoniyatlar

### Monitoring

- Interaktiv bosh sahifa.
- Topshiriqlarning umumiy statistikasi.
- Bajarilgan va ijrodagi topshiriqlar.
- Muddati o‘tgan topshiriqlar.
- Imzo kutayotgan topshiriqlar.
- Hujjatlar bilan bog‘liq muammolar.
- Yo‘nalishlar kesimidagi ko‘rsatkichlar.
- Mahallalar monitoringi.
- Haftalik statistik grafiklar.

### Topshiriqlarni boshqarish

- Yangi topshiriq yaratish.
- Mas’ul ijrochini belgilash.
- Yo‘nalish va mahallani tanlash.
- Ijro muddatini belgilash.
- Hisobot turini tanlash.
- Topshiriqni qabul qilish.
- Hujjat va hisobot biriktirish.
- Topshiriqni tasdiqlashga yuborish.
- Muddatni o‘zgartirish.
- Topshiriqni sabab bilan bekor qilish.
- Izoh va ko‘rsatmalar qoldirish.
- Harakatlar tarixini ko‘rish.

### Tasdiqlash jarayoni

- Ikki bosqichli imzolash.
- Birinchi imzo navbati.
- Yakuniy imzo navbati.
- Hujjatlarni ko‘rib chiqish.
- Topshiriqni sabab bilan qaytarish.
- Ommaviy imzolash interfeysi.
- Qayta imzolash jarayoni.
- Imzolar tarixini ko‘rish.
- Vaqtinchalik vakolatlarni boshqarish interfeysi.

### Elektron hujjatlar

- Fayllarni yuklash.
- Hujjatlarni brauzer ichida ko‘rish.
- Hujjatlarni yuklab olish.
- Fayl versiyalarini boshqarish.
- SHA-256 raqamli izini hisoblash.
- Hujjat yuborgan foydalanuvchini ko‘rsatish.
- Yuklangan sana va vaqtni ko‘rsatish.
- Hujjat yuborilgan kanalni ko‘rsatish.
- Kamera orqali suratga olish.
- Suratga avtomatik suv belgisi qo‘shish.

### Administrator imkoniyatlari

- Administrator bosh sahifasi.
- Foydalanuvchilarni boshqarish.
- Xodimlarni qo‘shish va tahrirlash.
- Foydalanuvchi faolligini boshqarish.
- Rollar va ruxsatlarni dinamik boshqarish, xodimga shaxsiy ruxsat berish.
- Yo‘nalishlarni qo‘shish va boshqarish.
- Topshiriq yaratish.
- Tizim versiyasi va serverga yuklangan vaqtni ko‘rish.
- Excel orqali xodimlarni ommaviy import qilish.
- Telegram ro‘yxatdan o‘tish arizalarini ko‘rib chiqish.
- Telegram guruhlarini boshqarish.
- Mahallalarni boshqarish.
- Mas’ul xodimlarni biriktirish.
- Tizim sozlamalari.
- Ish kunlari va bayramlar sozlamalari.
- Harakatlar jurnalini ko‘rish.

### Hisobotlar

- Excel formatida eksport.
- PDF formatida eksport.
- Filtrlangan ma’lumotlar bilan ishlash.
- Statistik grafiklar.
- Mahallalar reytingi.
- Ijro intizomi monitoringi.
- Muddat uzaytirish so‘rovlari.
- Saralanmagan materiallarni boshqarish.

---

## Foydalanuvchi rollari

Platformada sakkizta asosiy foydalanuvchi roli mavjud.

| Rol               | Tizimdagi identifikator | Vazifasi                                    |
| ----------------- | ----------------------- | ------------------------------------------- |
| Hokim             | `MAYOR`                 | Umumiy monitoring va nazorat                |
| Yakuniy imzochi   | `FINAL_SIGNER`          | Yakuniy tasdiqlash va boshqaruv             |
| Hokim o‘rinbosari | `DEPUTY`                | Yo‘nalish bo‘yicha nazorat va birinchi imzo |
| Ijrochi           | `EXECUTOR`              | Topshiriqlarni bajarish va hisobot yuborish |
| Administrator     | `ADMIN`                 | Foydalanuvchilar va tizimni boshqarish      |
| Yo‘nalish rahbari | `SECTOR_HEAD`           | O‘z yo‘nalishi kabinetini boshqarish        |
| Mahalla raisi     | `MAHALLA_HEAD`          | O‘z mahallasi topshiriqlarini bajarish      |
| Tekshiruvchi      | `REVIEWER`              | Shubhali hisobotlar bo‘yicha qaror          |

Bular standart rollar: ularning nomi va ruxsatlarini o‘zgartirish yoki yangi rol qo‘shish mumkin («Rollar va ruxsatlar» sahifasi).

### Dinamik ruxsatlar

- Xodimning ruxsatlari = rol ruxsatlari + shaxsan berilganlari − shaxsan olib qo‘yilganlari. Masalan, xodim Ijrochi bo‘lib qoladi, lekin unga topshiriq yaratish va barcha topshiriqlarni ko‘rish ham yoqiladi («Foydalanuvchilar» → xodimni tahrirlash → «Shaxsiy ruxsatlar»).
- O‘zgarish web, API va Telegram botda darhol kuchga kiradi.
- Hech kim o‘z roli va ruxsatlarini o‘zgartira olmaydi. Administrator rolidan xodimlar va rollarni boshqarish ruxsatini olib tashlab bo‘lmaydi.
- Imzo va boshqaruv ruxsatlarini faqat «Rollar va ruxsatlarni boshqarish» ruxsati bor xodim bera oladi.
- «Barcha topshiriqlarni ko‘rish» ruxsati yo‘q xodim faqat o‘z yo‘nalishida topshiriq yaratadi.

### Rollar bo‘yicha standart vakolatlar

| Imkoniyat                       | Hokim | Yakuniy imzochi | O‘rinbosar | Ijrochi | Admin |
| ------------------------------- | :---: | :-------------: | :--------: | :-----: | :---: |
| Umumiy monitoring               |  ✅   |       ✅        |     🔹     |   🔹    |  ✅   |
| Topshiriq yaratish              |  ✅   |       ✅        |     🔹     |    —    |  ✅   |
| Topshiriqlarni ko‘rish          |  ✅   |       ✅        |     🔹     |   🔹    |  ✅   |
| Hisobot yuborish                |   —   |       ✅        |     ✅     |   🔹    |   —   |
| Hujjat yuklash                  |   —   |       ✅        |     ✅     |   🔹    |   —   |
| Birinchi imzo                   |   —   |        —        |     ✅     |    —    |   —   |
| Yakuniy imzo                    |   —   |       ✅        |     —      |    —    |   —   |
| Topshiriqni qaytarish           |   —   |       ✅        |     ✅     |    —    |   —   |
| Muddatni o‘zgartirish           |  ✅   |       ✅        |     —      |    —    |  ✅   |
| Muddat uzaytirishni so‘rash     |   —   |        —        |     ✅     |   ✅    |   —   |
| Topshiriqni bekor qilish        |  ✅   |       ✅        |     —      |    —    |  ✅   |
| Izoh qoldirish                  |  ✅   |       ✅        |     ✅     |   🔹    |  ✅   |
| Foydalanuvchilarni boshqarish   |   —   |        —        |     —      |    —    |  ✅   |
| Telegram guruhlarini boshqarish |   —   |        —        |     —      |    —    |  ✅   |
| Harakatlar jurnali              |  ✅   |       ✅        |     🔹     |    —    |  ✅   |
| Tizim sozlamalari               |   —   |        —        |     —      |    —    |  ✅   |

**Belgilar**

- ✅ — Ruxsat mavjud.
- 🔹 — Faqat tegishli yo‘nalish yoki o‘ziga biriktirilgan ma’lumotlar doirasida.
- — — Ruxsat mavjud emas.

Frontendda sahifalar va tugmalar foydalanuvchining ruxsatlariga qarab ko‘rsatiladi, backend esa har bir amalda ruxsatni qayta tekshiradi.

---

## Topshiriq hayot sikli

Topshiriq yaratilgan vaqtdan yakuniy tasdiqlashgacha bir nechta bosqichdan o‘tadi.

```mermaid
flowchart TD
    A[Yangi topshiriq] --> B[Ijrochi qabul qiladi]
    B --> C[Ijroda]
    C --> D[Hisobot yuboriladi]
    D --> E[O'rinbosar ko'rib chiqadi]

    E -->|Tasdiqlash| F[Yakuniy imzochi]
    E -->|Qaytarish| G[Qayta ishlash]

    F -->|Tasdiqlash| H[Bajarildi]
    F -->|Qaytarish| G

    G --> C
    H --> I[Ijro dalolatnomasi]
```

### Topshiriq holatlari

| Identifikator   | Holat               | Tavsif                                |
| --------------- | ------------------- | ------------------------------------- |
| `NEW`           | Yangi               | Topshiriq yaratilgan                  |
| `IN_PROGRESS`   | Ijroda              | Ijrochi topshiriqni qabul qilgan      |
| `DEPUTY_REVIEW` | O‘rinbosar imzosida | Birinchi tasdiqlash kutilmoqda        |
| `FINAL_REVIEW`  | Yakuniy imzoda      | Yakuniy tasdiqlash kutilmoqda         |
| `COMPLETED`     | Bajarildi           | Ikki bosqichli tasdiqlash yakunlangan |
| `RETURNED`      | Qaytarildi          | Tuzatish uchun ijrochiga qaytarilgan  |
| `CANCELLED`     | Bekor qilindi       | Topshiriq sabab bilan bekor qilingan  |

AI tekshiruvi tanlangan topshiriqlarda imzo o‘rniga quyidagi holatlar ishlatiladi:
`SUBMITTED` (hisobot yuborildi), `AI_PROCESSING` (AI tekshirmoqda), `MANUAL_REVIEW` (qo‘lda tekshiruvda), `REJECTED` (rad etildi), tasdiqlangach `COMPLETED`.

### Asosiy biznes qoidalari

- Hisobot talab qilingan topshiriq hisobotsiz yakunlanmaydi.
- Topshiriq ikkala imzodan keyin bajarilgan hisoblanadi.
- Qaytarish sababi ko‘rsatilishi kerak.
- Bekor qilish sababi saqlanadi.
- Yangi hujjat versiyasi qayta tasdiqlashni talab qiladi.
- Hokim tomonidan berilgan topshiriqlar alohida belgilanadi.
- Har bir bosqichning mas’ul shaxsi alohida hisobga olinadi.
- Muddat uzaytirilganda avvalgi muddat saqlanadi.

### Bosqich muddatlari

Texnik topshiriqda belgilangan standart muddatlar.

| Bosqich       | Muddat             | Mas’ul            |
| ------------- | ------------------ | ----------------- |
| Qabul qilish  | 24 soat            | Ijrochi           |
| Bajarish      | Belgilangan muddat | Ijrochi           |
| Birinchi imzo | 1 ish kuni         | Hokim o‘rinbosari |
| Yakuniy imzo  | 1 ish kuni         | Yakuniy imzochi   |

Muddatlarni ish kunlari va bayramlar kalendari bilan to‘liq sinxronlashtirish yakuniy integratsiya doirasiga kiradi.

---

## Texnologiyalar

### Asosiy texnologiyalar

| Texnologiya     | Vazifasi                                                    |
| --------------- | ----------------------------------------------------------- |
| React 19        | Komponentlarga asoslangan interfeys                         |
| TypeScript 6    | Statik tiplar va kod ishonchliligi                          |
| Vite 8          | Development server va production build                      |
| Tailwind CSS 4  | Interfeys stillari                                          |
| React Router 7  | Sahifalar va navigatsiya                                    |
| Zustand         | Global holatni boshqarish                                   |
| TanStack Query  | Server ma’lumotlari bilan ishlash uchun tayyorlangan vosita |
| Axios           | HTTP so‘rovlar                                              |
| React Hook Form | Formalarni boshqarish                                       |
| Zod             | Ma’lumotlarni validatsiya qilish                            |

### Interfeys va vizualizatsiya

| Kutubxona                | Vazifasi                         |
| ------------------------ | -------------------------------- |
| Lucide React             | Interfeys ikonkalari             |
| Recharts                 | Statistik diagrammalar           |
| Radix UI                 | Interaktiv interfeys elementlari |
| TanStack Table           | Jadvallar bilan ishlash          |
| Class Variance Authority | Komponent variantlari            |
| clsx                     | Dinamik CSS klasslari            |
| Tailwind Merge           | CSS klasslarini birlashtirish    |
| date-fns                 | Sana va vaqt bilan ishlash       |

### Hujjatlar bilan ishlash

| Kutubxona       | Vazifasi                             |
| --------------- | ------------------------------------ |
| ExcelJS         | Excel fayllarini yaratish            |
| PDFMake         | PDF hisobotlarni yaratish            |
| DOCX            | Word hujjatlarini shakllantirish     |
| DOCX Preview    | Word hujjatlarini brauzerda ko‘rish  |
| Read Excel File | Excel fayllarini o‘qish              |
| HEIC2Any        | HEIC rasmlarini konvertatsiya qilish |

### Brauzer API'lari

- MediaDevices API
- Canvas API
- Geolocation API
- Web Crypto API
- File API
- Blob API
- Local Storage
- Session Storage

---

## Loyiha arxitekturasi

Loyiha funksional modullarga ajratilgan arxitektura asosida tashkil etilgan.

Har bir modul o‘ziga tegishli sahifalar, komponentlar, holat boshqaruvi va yordamchi funksiyalarni saqlaydi.

Umumiy foydalaniladigan elementlar `shared` katalogida joylashgan.

```text
hokimlik-monitoring/
│
├── public/
│   ├── icon-192.png
│   ├── icon-512.png
│   └── manifest.webmanifest
│
├── src/
│   │
│   ├── app/
│   │   ├── layouts/
│   │   └── router/
│   │
│   ├── features/
│   │   ├── administration/
│   │   ├── analytics/
│   │   ├── approvals/
│   │   ├── audit/
│   │   ├── auth/
│   │   ├── dashboard/
│   │   ├── delegations/
│   │   ├── documents/
│   │   ├── extensions/
│   │   ├── groups/
│   │   ├── mahallas/
│   │   ├── settings/
│   │   ├── tasks/
│   │   ├── unclassified/
│   │   └── users/
│   │
│   ├── mocks/
│   │   └── data.ts
│   │
│   ├── shared/
│   │   ├── components/
│   │   │   ├── data-display/
│   │   │   ├── feedback/
│   │   │   ├── files/
│   │   │   ├── filters/
│   │   │   ├── forms/
│   │   │   ├── layout/
│   │   │   ├── navigation/
│   │   │   └── overlays/
│   │   │
│   │   ├── constants/
│   │   ├── lib/
│   │   ├── styles/
│   │   └── types/
│   │
│   ├── App.tsx
│   ├── main.tsx
│   └── index.css
│
├── index.html
├── package.json
├── package-lock.json
├── vite.config.ts
├── tsconfig.json
├── eslint.config.js
├── .gitignore
└── README.md
```

### Kataloglar vazifasi

| Katalog      | Vazifasi                              |
| ------------ | ------------------------------------- |
| `app`        | Ilovaning asosiy tuzilishi va routing |
| `features`   | Funksional modullar                   |
| `shared`     | Umumiy komponentlar va funksiyalar    |
| `mocks`      | Demo ma’lumotlar                      |
| `public`     | Statik fayllar                        |
| `components` | Qayta foydalaniladigan komponentlar   |
| `constants`  | Rollar, vakolatlar va konstantalar    |
| `lib`        | Yordamchi funksiyalar                 |
| `types`      | TypeScript interfeyslari              |
| `styles`     | Umumiy stillar                        |

### Qayta foydalaniladigan komponentlar

| Komponent              | Vazifasi                                  |
| ---------------------- | ----------------------------------------- |
| `PageHeader`           | Sahifa sarlavhasi                         |
| `OfficeDialog`         | Modal oynalar                             |
| `OfficeSelect`         | Tanlov maydonlari                         |
| `OfficeInput`          | Ma’lumot kiritish                         |
| `OfficeTextarea`       | Ko‘p qatorli matn                         |
| `OfficeSwitch`         | Holat almashtirish                        |
| `OfficeTooltip`        | Interaktiv yordamchi matn                 |
| `OfficeBadge`          | Holat belgilari                           |
| `StatusBadge`          | Topshiriq holatlari                       |
| `MetricCard`           | Statistik ko‘rsatkichlar                  |
| `ProgressBar`          | Bajarilish darajasi                       |
| `WorkflowProgress`     | Jarayon bosqichlari                       |
| `RadialProgress`       | Aylanma progress                          |
| `SearchInput`          | Qidiruv                                   |
| `DateRangeFilter`      | Sana oralig‘i filtri                      |
| `Pagination`           | Sahifalash                                |
| `EmptyState`           | Ma’lumot mavjud bo‘lmagan holat           |
| `FileUploader`         | Fayl yuklash                              |
| `DocumentViewer`       | Hujjatlarni ko‘rish                       |
| `ReviewDocumentViewer` | Tasdiqlash jarayonida hujjatlarni ko‘rish |
| `LiveCamera`           | Kamera orqali suratga olish               |
| `ExportButtons`        | Hisobotlarni eksport qilish               |
| `UserAvatar`           | Foydalanuvchi avatari                     |

---

## O‘rnatish

### Talablar

- Node.js 22.12 yoki mos keluvchi yangiroq versiya
- npm
- Git
- Zamonaviy brauzer

### 1. Repository'ni yuklab olish

```bash
git clone https://github.com/asilbek2706/hokimiyat.git
```

### 2. Loyiha katalogiga o‘tish

```bash
cd hokimiyat
```

### 3. Kutubxonalarni o‘rnatish

```bash
npm ci
```

`npm ci` buyrug‘i `package-lock.json` faylida belgilangan versiyalar asosida kutubxonalarni o‘rnatadi.

---

## Ishga tushirish

### Development server

```bash
npm run dev
```

Brauzer orqali ochish:

```text
http://localhost:5173
```

### Production build

```bash
npm run build
```

Build natijasi quyidagi katalogda yaratiladi.

```text
dist/
```

### Production build'ni lokal ko‘rish

```bash
npm run preview
```

### Kod sifatini tekshirish

```bash
npm run lint
```

---

## Docker bilan ishga tushirish

Butun tizim (PostgreSQL, Django API va frontend/nginx) bitta buyruq bilan ishga tushadi.

```bash
cp .env.example .env     # DJANGO_SECRET_KEY, ADMIN_PHONE va boshqa qiymatlarni to'ldiring
docker compose up -d --build
```

Yangilashda kommit raqami ham «Tizim ma'lumotlari» sahifasida ko'rinishi uchun:

```bash
GIT_COMMIT=$(git rev-parse --short HEAD) docker compose up -d --build
```

Versiya raqami `backend/VERSION` va `package.json` da.

Brauzerda: `http://localhost:8080` (port `HTTP_PORT` orqali o'zgartiriladi).

| Servis | Vazifasi |
| --- | --- |
| `db` | PostgreSQL 17, ma'lumotlar `postgres-data` volume'da saqlanadi |
| `backend` | Django + gunicorn; ishga tushganda `migrate` bajariladi, `ADMIN_PHONE` bo'lsa administrator yaratiladi, `SEED_DEMO=true` bo'lsa demo ma'lumotlar yuklanadi |
| `frontend` | React build + nginx; `/api`, `/admin`, `/static` so'rovlarini backendga yo'naltiradi; `/tg` — Telegram Mini App |
| `worker` | AI navbati, Telegramga qayta yuborish va davriy hisobotlar |
| `bot` | Telegram bot (aiogram): guruhlar, a'zolar, guruhdagi rasmlarni topshiriqqa biriktirish |

- Kirish: telefon raqam + SMS kod. `SMS_BACKEND=console` bo'lsa kod `docker compose logs backend` da ko'rinadi; haqiqiy SMS uchun `SMS_BACKEND=eskiz` va `ESKIZ_*` qiymatlarini kiriting.
- Telegram bot va Mini App sozlamalari: [`docs/TELEGRAM_BOT.md`](docs/TELEGRAM_BOT.md).
- HTTPS ortida ishlatilganda `SECURE_SSL_REDIRECT=true`, `SECURE_COOKIES=true` qiling va domenni `DJANGO_ALLOWED_HOSTS` / `CSRF_TRUSTED_ORIGINS` ga qo'shing.
  Tashqi proxy (masalan, serverdagi nginx) `proxy_set_header Host $host;` va `proxy_set_header X-Forwarded-Proto $scheme;` yuborishi shart, aks holda fayl havolalari `http://` bo'lib qoladi va `SECURE_SSL_REDIRECT=true` cheksiz redirect beradi.
- To'xtatish: `docker compose down` (ma'lumotlarni ham o'chirish uchun `-v`).

### Lokal ishlab chiqish (Docker'siz)

Backendni [`backend/README.md`](backend/README.md) bo'yicha `:8000` portda ishga tushiring, keyin `npm run dev`.
Vite `/api`, `/admin`, `/static` so'rovlarini `VITE_PROXY_TARGET` (standart `http://127.0.0.1:8000`) ga proxy qiladi.
Boshqa manzildagi API uchun build vaqtida `VITE_API_URL` beriladi.

---

## Mavjud sahifalar

| URL              | Sahifa                 | Vazifasi                             |
| ---------------- | ---------------------- | ------------------------------------ |
| `/login`         | Kirish                 | Autentifikatsiya                     |
| `/`              | Bosh sahifa            | Rolga mos monitoring                 |
| `/tasks`         | Topshiriqlar           | Topshiriqlar reyestri                |
| `/tasks/new`     | Yangi topshiriq        | Topshiriq yaratish                   |
| `/tasks/:taskId` | Topshiriq tafsilotlari | Hujjatlar, izohlar va tarix          |
| `/approvals`     | Imzo navbati           | Topshiriqlarni tasdiqlash            |
| `/documents`     | Elektron hujjatlar     | Hujjatlarni boshqarish               |
| `/extensions`    | Muddat so‘rovlari      | Muddatlarni uzaytirish               |
| `/unclassified`  | Saralanmagan           | Biriktirilmagan materiallar          |
| `/analytics`     | Tahlil va hisobotlar   | Statistik monitoring                 |
| `/mahallas`      | Mahallalar             | Mahallalar monitoringi va boshqaruvi |
| `/users`         | Foydalanuvchilar       | Xodimlar va vakolatlar               |
| `/groups`        | Telegram guruhlari     | Guruhlarni boshqarish                |
| `/tg`            | Telegram Mini App      | Bot ichidagi mobil ilova             |
| `/cabinet`       | Mening kabinetim       | Xodim, mahalla, tashkilot, guruhlar  |
| `/batches`       | Umumiy topshiriqlar    | Ko‘p mahallaga berilgan topshiriqlar |
| `/ai-review`     | AI natijalari          | AI xulosasi va qo‘lda tekshirish     |
| `/archive`       | Arxiv                  | Tasdiqlangan ishlar va fayllari      |
| `/reports`       | Tahliliy hisobotlar    | Kunlik, haftalik, oylik, PDF va Excel |
| `/organizations` | Tashkilotlar           | Tashkilotlar va rahbarlari           |
| `/ai-settings`   | AI sozlamalari         | Provayder, ruxsat, xarajat, navbat   |
| `/audit`         | Harakatlar jurnali     | Amallar tarixi                       |
| `/settings`      | Sozlamalar             | Tizim parametrlari                   |
| `/roles`         | Rollar va ruxsatlar    | Rollar va ularning ruxsatlari        |
| `/directions`    | Yo‘nalishlar           | Yo‘nalishlar va ularning rahbarlari  |
| `/system`        | Tizim ma’lumotlari     | Versiya, yuklangan vaqt, server      |

Sahifalarga kirish `ProtectedRoute` va `PermissionGuard` komponentlari orqali boshqariladi.

---

## Hujjatlar bilan ishlash

### Qo‘llab-quvvatlanadigan formatlar

| Format | Yuklash |  Brauzerda ko‘rish   |
| ------ | :-----: | :------------------: |
| PDF    |   ✅    |          ✅          |
| DOCX   |   ✅    |          ✅          |
| XLSX   |   ✅    |          ✅          |
| JPG    |   ✅    |          ✅          |
| JPEG   |   ✅    |          ✅          |
| PNG    |   ✅    |          ✅          |
| HEIC   |   ✅    | Konvertatsiya orqali |

### Hujjat metama’lumotlari

Har bir hujjat uchun quyidagi ma’lumotlar ko‘rsatiladi.

- Hujjat nomi.
- Fayl formati.
- Fayl hajmi.
- Versiya raqami.
- Yuklagan foydalanuvchi.
- Yuklangan sana va vaqt.
- Yuborilgan kanal.
- SHA-256 raqamli izi.
- Tekshiruv holati.
- Hujjatni ko‘rib chiqqan foydalanuvchilar.

### Hujjat versiyalari

Bir xil nomdagi hujjat qayta yuklanganda yangi versiya yaratiladi.

```text
Hisobot.xlsx
├── 1-versiya
├── 2-versiya
└── 3-versiya
```

Avvalgi versiyalar hujjatlar tarixida saqlanadi.

### Fayl hajmi

| Kanal         | Standart maksimal hajm |
| ------------- | ---------------------: |
| Veb-platforma |                 100 MB |
| Telegram bot  |                  20 MB |

Fayllarning serverda doimiy saqlanishi va antivirus tekshiruvi backend integratsiyasi orqali amalga oshiriladi.

---

## Kamera va watermark

Platforma qurilma kamerasi orqali bevosita suratga olish imkoniyatini taqdim etadi.

### Imkoniyatlar

- Kamerani brauzer ichida ochish.
- Old va orqa kamerani almashtirish.
- Suratga olish.
- Suratni qayta olish.
- Suratni yuborishdan oldin ko‘rish.
- Foydalanuvchi ruxsati bilan joylashuvni aniqlash.
- Suv belgisi qo‘shish.
- Asl va suv belgili nusxalarni tayyorlash.

### Suv belgisi tarkibi

- Platforma nomi.
- Topshiriq raqami.
- Suratga olingan sana.
- Suratga olingan vaqt.
- Toshkent vaqt mintaqasi.
- Ruxsat berilgan bo‘lsa, geografik koordinatalar.

### Jonli surat talabi

`LIVE_PHOTO` turidagi topshiriqlarda frontend interfeysi faqat kamera orqali olingan suratlarni qabul qiladi.

Suratning haqiqiyligini serverda tekshirish va boshqa topshiriqlardagi o‘xshash rasmlarni aniqlash backend integratsiyasini talab qiladi.

> [!IMPORTANT]
> Kamera va geolokatsiya imkoniyatlari HTTPS yoki localhost muhitida ishlaydi. Foydalanuvchi brauzer orqali tegishli ruxsatlarni berishi kerak.

---

## Monitoring va hisobotlar

### Statistik ko‘rsatkichlar

- Jami topshiriqlar.
- Bajarilgan topshiriqlar.
- Ijrodagi topshiriqlar.
- Imzo jarayonidagi topshiriqlar.
- Kechikkan topshiriqlar.
- Hujjat muammolari.
- Bajarilish darajasi.
- Yo‘nalishlar bo‘yicha ko‘rsatkichlar.
- Mahallalar reytingi.

### Filtrlash imkoniyatlari

- Qidiruv matni.
- Topshiriq raqami.
- Sana oralig‘i.
- Yo‘nalish.
- Mahalla.
- Topshiriq holati.
- Mas’ul ijrochi.
- Harakat turi.

Filtrlar tegishli modulning vazifasiga qarab farqlanadi.

### Eksport formatlari

| Format          | Kutubxona |
| --------------- | --------- |
| Excel (`.xlsx`) | ExcelJS   |
| PDF (`.pdf`)    | PDFMake   |

Eksport funksiyalari umumiy komponent va yordamchi funksiyalar orqali tashkil etilgan.

```text
src/shared/components/files/export-buttons.tsx
src/shared/lib/office-export.ts
```

---

## Interfeys dizayni

Interfeys uzoq vaqt ishlashga mos, vizual jihatdan sokin va ma’lumotlarni tez o‘qishga qulay uslubda ishlab chiqilgan.

### Ranglar palitrasi

| Rang               | HEX       | Ishlatilishi                  |
| ------------------ | --------- | ----------------------------- |
| To‘q yashil        | `#173E3B` | Sidebar va asosiy navigatsiya |
| Zumrad yashil      | `#176B5F` | Asosiy tugmalar               |
| Tillorang          | `#D4B574` | Aktiv elementlar va urg‘ular  |
| Iliq oq            | `#FCFBF7` | Kartochkalar va modal oynalar |
| Och kulrang-yashil | `#EEF1ED` | Asosiy fon                    |
| Yumshoq yashil     | `#E5EFE7` | Muvaffaqiyatli holatlar       |
| Yumshoq qizil      | `#F9E8E5` | Xatolik va ogohlantirishlar   |

### UX/UI xususiyatlari

- Yig‘iladigan sidebar.
- Rolga mos navigatsiya.
- Interaktiv tooltip'lar.
- Maxsus select komponentlari.
- Yumaloq modal oynalar.
- Silliq animatsiyalar.
- Responsive jadvallar.
- Holatga mos rangli belgilar.
- Interaktiv diagrammalar.
- Yuklanish indikatorlari.
- Ma’lumot mavjud bo‘lmagan holatlar.
- Klaviatura orqali boshqarish elementlari.

---

## Responsive va PWA

Platforma kompyuter, planshet va telefon ekranlariga moslashtirish uchun ishlab chiqilgan.

### Ekran o‘lchamlari

| Qurilma | Ekran kengligi        |
| ------- | --------------------- |
| Desktop | 1280px va undan katta |
| Tablet  | 768px – 1279px        |
| Mobile  | 360px – 767px         |

### PWA konfiguratsiyasi

- Web App Manifest.
- 192×192 ilova ikonkasi.
- 512×512 ilova ikonkasi.
- Standalone rejimi.
- Mobil brauzer uchun theme color.
- Apple Touch Icon.
- Kamera bilan ishlash.
- Mobil viewport sozlamalari.

```text
public/
├── manifest.webmanifest
├── icon-192.png
└── icon-512.png
```

PWA o‘rnatilishi haqiqiy qurilmalarda yakuniy tekshiruvdan o‘tkazilishi kerak.

Push-xabarnomalar, offline qoralamalar va fon sinxronizatsiyasi keyingi integratsiya doirasiga kiradi.

---

## Backend integratsiyasi

Frontend va backend alohida ishlab chiqiladi.

Frontendning haqiqiy ma’lumotlar bilan ishlashi uchun REST API orqali integratsiya talab qilinadi.

### Rejalashtirilgan arxitektura

```mermaid
flowchart LR
    A[Web Frontend] --> D[REST API]
    B[Telegram Bot] --> D
    C[Telegram Mini App] --> D

    D --> E[(PostgreSQL)]
    D --> F[Redis]
    D --> G[File Storage]
    D --> H[Background Worker]

    H --> I[PDF Generation]
    H --> J[Antivirus]
    H --> K[Notifications]
```

### Integratsiya uchun kerakli ma’lumotlar

- Backend API manzili.
- Swagger yoki OpenAPI hujjati.
- Autentifikatsiya mexanizmi.
- Access token va refresh token qoidalari, agar ishlatilsa.
- Foydalanuvchi rollari.
- Request va response formatlari.
- Pagination strukturasi.
- Filtrlash parametrlari.
- Xatolik javoblari formati.
- Fayl yuklash mexanizmi.
- CORS konfiguratsiyasi.
- Telegram autentifikatsiyasi.

### Rejalashtirilgan API modullari

Quyidagi endpointlar integratsiya uchun namunaviy tuzilma sifatida keltirilgan. Yakuniy manzillar backend API hujjatiga muvofiq belgilanadi.

| Endpoint               | Vazifasi                |
| ---------------------- | ----------------------- |
| `/api/v1/auth/`        | Autentifikatsiya        |
| `/api/v1/users/`       | Foydalanuvchilar        |
| `/api/v1/tasks/`       | Topshiriqlar            |
| `/api/v1/documents/`   | Hujjatlar               |
| `/api/v1/approvals/`   | Imzolash                |
| `/api/v1/extensions/`  | Muddat so‘rovlari       |
| `/api/v1/mahallas/`    | Mahallalar              |
| `/api/v1/groups/`      | Telegram guruhlari      |
| `/api/v1/analytics/`   | Statistik ma’lumotlar   |
| `/api/v1/audit/`       | Harakatlar jurnali      |
| `/api/v1/settings/`    | Tizim sozlamalari       |
| `/api/v1/delegations/` | Vaqtinchalik vakolatlar |

### Muhit o‘zgaruvchilari

Frontend uchun namunaviy `.env` konfiguratsiyasi.

```env
VITE_API_URL=/api/v1                      # build vaqtida, standart /api/v1
VITE_PROXY_TARGET=http://127.0.0.1:8000   # faqat npm run dev / preview uchun
```

> [!WARNING]
> `VITE_` prefiksi bilan boshlangan o‘zgaruvchilar brauzerga yuborilishi mumkin. Maxfiy kalitlar, bot tokenlari va ma’lumotlar bazasi parollari frontend konfiguratsiyasida saqlanmasligi kerak.

---

## Xavfsizlik

### Frontend darajasidagi imkoniyatlar

- Protected routes.
- Role-based navigation.
- Foydalanuvchi vakolatlariga mos interfeys.
- Fayl formatlarini tekshirish.
- Fayl hajmini tekshirish.
- SHA-256 raqamli izini hisoblash.
- Hujjat versiyalarini boshqarish.
- Tasdiqlash modal oynalari.
- Harakatlar jurnalini ko‘rsatish.
- Hujjatlarni sandbox muhitida ko‘rish imkoniyatlari.

### Backend darajasida amalga oshiriladigan talablar

- Haqiqiy autentifikatsiya va avtorizatsiya.
- Telegram ma’lumotlari imzosini tekshirish.
- Bir martalik tasdiqlash kodlari.
- Server tomonidan rollarni tekshirish.
- HTTPS ulanish.
- Rate limiting.
- Antivirus tekshiruvi.
- Shifrlangan fayl ombori.
- O‘zgartirib bo‘lmaydigan audit jurnali.
- Zaxira nusxalarini yaratish.
- Sessiyalarni boshqarish.
- Foydalanuvchilarni markazlashtirilgan bloklash.

Frontenddagi interfeys cheklovlari serverdagi xavfsizlik tekshiruvlarini almashtirmaydi.

---

## Optimizatsiya

Loyihada boshlang‘ich yuklanish hajmini kamaytirish uchun sahifalar alohida modullarga ajratilgan.

### Qo‘llanilgan usullar

- React Lazy Loading.
- React Suspense.
- Route-based Code Splitting.
- Dynamic Imports.
- Hujjat kutubxonalarini talab bo‘yicha yuklash.
- Qayta foydalaniladigan komponentlar.
- Modullarga ajratilgan holat boshqaruvi.
- Production minification.

### Build natijalari

Oxirgi lokal production build natijalari.

| Ko‘rsatkich            | Optimizatsiyadan oldin | Optimizatsiyadan keyin |
| ---------------------- | ---------------------: | ---------------------: |
| Asosiy JavaScript      |            1 204.18 KB |              407.39 KB |
| Asosiy JavaScript gzip |              346.12 KB |              131.97 KB |
| TypeScript xatolari    |                      0 |                      0 |
| ESLint xatolari        |                      0 |                      0 |

Asosiy JavaScript fayli hajmi taxminan 66% kamaytirildi.

PDF, Excel va HEIC kutubxonalari alohida chunk'larda saqlanadi. Ushbu kutubxonalarning ayrimlari 500 KB dan katta bo‘lgani sababli Vite build vaqtida ogohlantirish chiqarishi mumkin.

---

## Mavjud buyruqlar

| Buyruq                 | Vazifasi                                    |
| ---------------------- | ------------------------------------------- |
| `npm ci`               | Lock fayli asosida kutubxonalarni o‘rnatish |
| `npm install`          | Kutubxonalarni o‘rnatish                    |
| `npm run dev`          | Development serverni ishga tushirish        |
| `npm run build`        | TypeScript tekshiruvi va production build   |
| `npm run lint`         | ESLint tekshiruvi                           |
| `npm run preview`      | Production build'ni lokal ko‘rish           |
| `npm audit`            | Kutubxonalar xavfsizligini tekshirish       |
| `npm audit --omit=dev` | Production dependency'larini tekshirish     |

---

## Deployment

Production build yaratish uchun:

```bash
npm ci
npm run build
```

Build yakunlangach, `dist/` katalogidagi fayllarni statik hosting yoki veb-serverga joylashtirish mumkin.

### Deployment sozlamalari

| Parametr         | Qiymat                  |
| ---------------- | ----------------------- |
| Framework        | Vite                    |
| Install command  | `npm ci`                |
| Build command    | `npm run build`         |
| Output directory | `dist`                  |
| Routing          | Single Page Application |
| Protocol         | HTTPS                   |

### Nginx konfiguratsiyasi namunasi

React Router bilan ishlash uchun sahifa yangilanganda `index.html` fayliga yo‘naltirish kerak.

```nginx
server {
    listen 80;
    server_name localhost;

    root /var/www/hokimlik-monitoring/dist;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location /assets/ {
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
}
```

Ushbu namuna lokal yoki HTTPS reverse proxy ortidagi statik server uchun mo‘ljallangan. Production muhitida HTTPS, xavfsizlik sozlamalari va API integratsiyasi qo‘shimcha konfiguratsiya qilinadi.

---

## Loyiha holati

### Frontendda ishlab chiqilgan

- [x] React va TypeScript konfiguratsiyasi
- [x] Tailwind CSS dizayn tizimi
- [x] Modulga asoslangan papka strukturasi
- [x] Reusable UI komponentlar
- [x] Autentifikatsiya interfeysi
- [x] Demo foydalanuvchi rollari
- [x] Role-based routing
- [x] Administrator kabineti
- [x] Monitoring bosh sahifasi
- [x] Topshiriqlar reyestri
- [x] Topshiriq yaratish modali
- [x] Topshiriq tafsilotlari
- [x] Ikki bosqichli imzolash interfeysi
- [x] Muddat uzaytirish so‘rovlari
- [x] Elektron hujjatlar
- [x] Hujjatlarni brauzerda ko‘rish
- [x] Kamera interfeysi
- [x] Watermark
- [x] Mahallalar monitoringi
- [x] Tahlil va statistik grafiklar
- [x] Excel va PDF eksport komponentlari
- [x] Excel import
- [x] Foydalanuvchilar boshqaruvi
- [x] Telegram guruhlari interfeysi
- [x] Telegram ro‘yxatdan o‘tish arizalari
- [x] Saralanmagan materiallar
- [x] Harakatlar jurnali interfeysi
- [x] Tizim sozlamalari
- [x] PWA manifest va ikonkalar
- [x] Lazy loading
- [x] Production build
- [x] ESLint tekshiruvi

### Yakuniy tekshiruv va integratsiya

- [ ] Haqiqiy backend API integratsiyasi
- [x] Telegram Login (Mini App initData)
- [x] Telegram Mini App integratsiyasi va bot
- [ ] OTP autentifikatsiyasi
- [ ] Server orqali huquqlarni tekshirish
- [ ] Hujjatlarni doimiy saqlash
- [ ] Antivirus integratsiyasi
- [ ] Ish kunlari kalendarini barcha muddatlarga ulash
- [ ] Vaqtinchalik imzochi vakolatlarini imzo jarayoniga ulash
- [ ] PDF dalolatnoma va QR-kod tekshiruvi
- [ ] Kechikish hisoblarini yakuniy tekshirish
- [ ] Barcha ro‘yxatlarda filtrlangan eksportni tekshirish
- [ ] PWA o‘rnatilishini haqiqiy qurilmalarda tekshirish
- [ ] Planshet va telefonlarda yakuniy UX tekshiruvi
- [ ] Push-xabarnomalar
- [ ] Serverdagi o‘zgarmas audit jurnali
- [ ] Production xavfsizlik tekshiruvi
- [ ] Avtomatik testlar va CI integratsiyasi

---

## Keyingi rivojlantirish

Texnik topshiriqda ko‘zda tutilgan keyingi bosqichlar.

### Ikkinchi bosqich

- Avtomatik saralash.
- Hisobot shablonlari konstruktori.
- Ko‘p sahifali hujjatlarni skanerlash.
- Offline qoralamalar.
- Internet tiklanganda avtomatik sinxronizatsiya.
- O‘zbek kirill yozuvini qo‘llab-quvvatlash.
- Kengaytirilgan tahliliy hisobotlar.

### Uchinchi bosqich

- Flutter mobil ilovasi.
- Android va iOS platformalari.
- Mobil push-xabarnomalar.
- Geolokatsiya bilan ishlaydigan mobil kamera.
- Kengaytirilgan offline imkoniyatlar.
- Ixtiyoriy E-IMZO integratsiyasi.

---

## Muallif

**Asilbek Karomatov**

Frontend Developer

- GitHub: [@asilbek2706](https://github.com/asilbek2706)
- Repository: [Hokimlik Monitoring Platformasi](https://github.com/asilbek2706/hokimiyat)

---

<div align="center">

**Hokimlik Monitoring Platformasi**

Topshiriqlar ijrosi, nazorat va elektron hujjatlar boshqaruvi.

</div>

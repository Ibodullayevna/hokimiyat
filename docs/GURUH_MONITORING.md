# Telegram guruh AI-monitoringi, foiz, reyting va PDF hisobot

Barcha mahalla raislari (masalan, 45 ta) bitta Telegram guruhda ishlaydi. Rais rasm yoki bayonnomani shunchaki guruhga tashlaydi, qolganini tizim bajaradi. Modul standart holatda o'chiq: u faqat «AI-monitoring» yoqilgan guruhda ishlaydi, qolgan guruhlar avvalgidek ishlayveradi.

## Qanday ishlaydi

1. **Kim yubordi.** Bot xabardagi `from_user.id` orqali raisni va uning mahallasini topadi. Kod yoki topshiriq raqamini yozish shart emas. Hisobi ulanmagan raisga bot bir martalik ulash tugmasini yuboradi.
2. **Navbat.** Fayl saqlanadi va navbatga tushadi. Bitta albom (`media_group_id`) bitta ish sifatida tekshiriladi. Og'ir ishlarni `worker` servisi bajaradi.
3. **Takror rasm.** Fayl nazorat yig'indisi va ikki xil perceptual hash (dHash, pHash) oxirgi 365 kundagi rasmlar bilan solishtiriladi. Qayta yuborilgan yoki boshqa mahalladan olingan rasm qabul qilinmaydi.
4. **AI tahlili.** AI shu mahallaning faol topshiriqlari ichidan mosini tanlaydi va JSON qaytaradi: `task_id`, `confidence`, `is_valid_evidence`, `estimated_qty`, `reason`. Skrinshot, mem va aloqasiz rasm rad etiladi. Reply qilingan xabar faqat maslahat hisoblanadi.
5. **Ishonch past bo'lsa** yoki AI reply bilan rozi bo'lmasa, bot raisga topshiriqlar tugmalarini ko'rsatadi. AI o'chiq bo'lsa ham shu tugmalar chiqadi, AI natijasi o'ylab topilmaydi.
6. **Bayonnoma** (PDF, DOCX yoki rasm) o'qiladi, bandlari topshiriqlarga moslanadi va `has_protocol` yangilanadi. Ishonchsiz bandni xodim topshiriq sahifasida tasdiqlaydi.
7. **PDF hisobot** topshiriq bajarilganda yoki hujjatli topshiriq bekor qilinganda bir marta tuziladi: muqova, bayonnoma va sanasi yozilgan rasmlar. U topshiriq sahifasidan yuklanadi, bajarilgani guruhga va arxiv guruhiga ham yuboriladi.

## Foiz qoidalari

Foiz har bir (topshiriq, mahalla) juftligi uchun alohida hisoblanadi.

| Holat | Foiz |
|---|---|
| Yangi, hali boshlanmagan | 0 |
| Qabul qilingan, dalil yo'q | 10 |
| Dalil bor, hajm belgilanmagan | 50 |
| Hisobot tekshiruvda | 90 |
| Hajm belgilangan | bajarilgan hajm / maqsad |
| Tekshiruvchi qabul qilgan | 100 |

- Hajm shu tartibda olinadi: xodim tasdiqlagan, bayonnomadagi, AI bahosi. AI bahosi dastlabki, u foizni 90 dan oshirmaydi.
- Qabul qilinmagan topshiriq 99% dan, rad etilgani 50% dan oshmaydi.
- «Bayonnoma talab qilinadi» belgilangan topshiriq bayonnomasiz 90% dan oshmaydi va yopilmaydi.
- Hajm belgilangan bo'lsa, tasdiqlangan hajm maqsadga yetmaguncha AI topshiriqni o'zi tasdiqlamaydi, uni tekshiruvchiga yuboradi.

## Reyting

- Saytda: **Mahallalar reytingi**. Guruhda: `/reyting`.
- Har kuni **Sozlamalar** dagi vaqtda (standart 19:00, Toshkent vaqti) guruhga yuboriladi.
- Mahallalar foiz bo'yicha tartiblanadi. Birinchi bo'lib 100% ga yetgan mahalla va vaqti, boshlamaganlar soni va o'rtacha foiz ko'rsatiladi.
- Maxfiy topshiriqlar guruhdagi reytingga kirmaydi.

## Yoqish

1. Botni guruhga qo'shing va administrator qiling, aks holda u rasmlarni ko'rmaydi ([`TELEGRAM_BOT.md`](TELEGRAM_BOT.md)).
2. Har bir raisni «Mahalla raisi» roli bilan kiriting va mahallasiga rahbar qilib belgilang.
3. **Telegram guruhlar** sahifasida guruhga yo'nalish bering, **Mahalla** ni bo'sh qoldiring, holatini «Faol» qiling va **AI-monitoring** ni yoqing.
4. Raislar botda bir marta telefon raqamini yuboradi.
5. Yangi topshiriqda barcha mahallalarni va shu guruhni tanlang. Kerak bo'lsa hajm, birlik va «Bayonnoma talab qilinadi» ni belgilang.
6. AI ni **AI sozlamalari** sahifasida yoqing ([`AI_TEKSHIRUV.md`](AI_TEKSHIRUV.md)).

## Ichki server (on-premise) va maxfiylik

Rasm va bayonnomalar tashkilot tarmog'idan chiqmasligi uchun:

```env
AI_PROVIDER=onprem
ONPREM_AI_BASE_URL=http://10.0.0.5:8001/v1
ONPREM_AI_MODEL=<rasm ko'radigan model nomi>
ONPREM_AI_KEY=
AI_FALLBACK_MODEL=
OCR_ENGINE=local
```

- Server OpenAI bilan mos API berishi va JSON sxema bo'yicha javobni (`response_format: json_schema`) qo'llashi kerak, masalan vLLM yoki Ollama.
- **AI sozlamalari** sahifasidagi provayder `.env` dagidan ustun turadi: u yerda «Ichki server» tanlanganini tekshiring.
- «Tashqi AI xizmatiga yuborishga ruxsat» ni o'chiq qoldiring. U o'chiq bo'lsa, OpenAI, Gemini va Claude ga hech narsa yuborilmaydi, ichki server esa ishlayveradi.
- `OCR_ENGINE=local`: skaner qilingan bayonnomani Tesseract shu serverda o'qiydi. `auto` da uni AI o'qiydi, AI mumkin bo'lmasa Tesseract.
- Mahallada maxfiy topshiriq bo'lsa, AI chaqirilmaydi: bot tugma orqali so'raydi.
- Guruhga tashlangan fayllar Telegram serverlaridan ham o'tadi. Butunlay ichki bo'lishi shart hujjatni guruhga emas, saytga yuklang.
- Kalitlar faqat `.env` da turadi.

## Navbat va ishonchlilik

- Bir xabar ikki marta kelsa, ikkinchi yozuv yaratilmaydi.
- Xato bo'lsa ish kechiktirib qayta uriniladi, jami 4 marta. Keyin rasm uchun tugma chiqadi, bayonnoma esa xodimga qoladi.
- Pullik AI javobi qo'llanishdan oldin saqlanadi, shuning uchun qayta ishga tushganda yana to'lanmaydi.
- Yuklama ko'paysa: `docker compose up -d --scale worker=3`. Ishlar takrorlanmaydi.
- Jurnal: `docker compose logs -f worker`.

## O'rnatish va migratsiya

```bash
# 1. Zaxira nusxa
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > zaxira.sql
# 2. .env ga yangi qatorlarni .env.example dan ko'chiring
# 3. Yangilash (migratsiyalarni backend o'zi bajaradi)
docker compose up -d --build
docker compose exec backend python manage.py showmigrations monitoring
```

Migratsiyalar faqat yangi jadval va ustun qo'shadi, eski ma'lumot o'zgarmaydi.

## Testlar

```bash
cd backend && pip install -r requirements.txt && python manage.py test --parallel
cd bot && pip install -r requirements.txt && python -m unittest
npm ci && npm run lint && npm run build
```

Testlarda AI va Telegram o'rniga soxta javoblar ishlatiladi. Shuning uchun ishga tushirishdan oldin alohida sinov guruhida tekshiring:

1. Bitta topshiriqni ikki sinov mahallasiga bering.
2. Birinchi raisdan mos rasm yuboring: bot topshiriqni topishi kerak.
3. Shu rasmni ikkinchi raisdan yuboring: takror deb rad etilishi kerak.
4. Skrinshot yuboring: dalil sifatida qabul qilinmasligi kerak.
5. Bayonnoma yuboring va `/reyting` ni tekshiring.
6. Hisobotni tasdiqlang: PDF guruhga kelishi kerak.

AI aniqligi modelga bog'liq. To'liq ishga tushirishdan oldin 50-100 ta haqiqiy rasm va bayonnomada sinang.

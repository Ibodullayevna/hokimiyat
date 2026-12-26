# AI tekshiruvi, kabinetlar va arxiv

## Qisqacha

1. O'rinbosar o'z kabinetiga xodim, mahalla, tashkilot va Telegram guruhini biriktiradi («Mening kabinetim»).
2. Topshiriqni bitta ijrochiga yoki bir nechta mahalla va tashkilotga beradi. Ikkinchi holda har bir mas'ulga alohida topshiriq yaratiladi.
3. Mas'ul rasm va hujjatni Telegram guruhiga tashlaydi yoki webda yuklaydi, so'ng hisobotni yuboradi.
4. Hisobot navbatga tushadi. `worker` servisi avval ichki tekshiruvdan o'tkazadi (takror fayl, fayl soni, turi), keyin AI ga yuboradi.
5. Natija: tasdiqlanadi, rad etiladi yoki tekshiruvchi xodimga yuboriladi. Tasdiqlangan ish arxivga tushadi, bot guruhga javob yozadi.

AI ishlamasa (kalit yo'q, ruxsat yo'q, chegara tugagan, xizmat javob bermadi), hisobot yo'qolmaydi: navbatda kutadi yoki tekshiruvchi xodimga boradi. Bunday holda AI natijasi ko'rsatilmaydi.

## Yoqish

1. Provayder saytida API kalit oling va `.env` ga yozing. Bittasi yetarli (tashqariga yubormaslik uchun ichki server ham ishlatiladi: [`GURUH_MONITORING.md`](GURUH_MONITORING.md)):

   | O'zgaruvchi | Provayder |
   |---|---|
   | `OPENAI_API_KEY` | OpenAI |
   | `GEMINI_API_KEY` | Google Gemini |
   | `ANTHROPIC_API_KEY` | Claude (Anthropic) |

2. `AI_PROVIDER` ni tanlang: `openai`, `gemini` yoki `anthropic`.
3. `docker compose up -d` (o'zgarish `backend` va `worker` ga tegadi).
4. Administrator sifatida **AI sozlamalari** sahifasini oching:
   - «Tashqi AI xizmatiga yuborishga ruxsat» ni tashkilotning ma'lumotlarni qayta ishlash qoidalari ruxsat bergandan keyin yoqing;
   - «AI tekshiruvi yoqilgan» ni yoqing;
   - oylik chegarani dollarda belgilang.

Sahifa yuqorisida «AI ishlashga tayyor» yozuvi chiqishi kerak. Aks holda sababi yoziladi.

Qo'shimcha sozlamalar: `AI_MODEL`, `AI_REVIEW_MODEL` (shubhali holat uchun ikkinchi model), `AI_FALLBACK_MODEL` (asosiy xizmat ishlamasa), `AI_PRICES` (yangi model narxi). Narxi noma'lum model ishlatilmaydi, chunki har bir tekshiruv xarajati hisobga olinadi.

## Qaror qoidalari

| Holat | Natija |
|---|---|
| Barcha talab bajarilgan, fayllar mos, ishonch yetarli | Tasdiqlanadi |
| Fayl yetishmaydi yoki boshqa mavzuda ekani aniq | Rad etiladi, sababi yoziladi |
| Aniq emas, takror yoki boshqa mahalla yuborgan fayl, ishonch past | Tekshiruvchiga yuboriladi |
| Maxfiy topshiriq, o'qib bo'lmaydigan fayl | Tekshiruvchiga yuboriladi |

«AI o'zi tasdiqlashi mumkin» va «AI o'zi rad etishi mumkin» o'chirilsa, AI faqat xulosa beradi, qarorni xodim qabul qiladi. Insonning huquqiga ta'sir qiladigan qarorlarda faqat AI xulosasiga tayanish mumkinligini tashkilot yuristi bilan kelishing.

O'z hisobotini hech kim o'zi tasdiqlay olmaydi. Topshiriqda «Ikki bosqichli imzo» tanlansa, avvalgi tartib ishlaydi.

## Sinab ko'rish

1. Mahalla raisi botda `/start` bosib telefonini yuboradi.
2. Bot guruhga administrator qilib qo'shiladi, guruhda `/id` yoziladi, raqam **Mening kabinetim, Telegram guruhlari** bo'limida kiritiladi.
3. Yangi topshiriqda tasdiqlash usulini «AI tekshiruvi va tekshiruvchi xodim» qilib tanlang va talablarni yozing.
4. Rais guruhga mos rasm tashlaydi va «📤 Hisobotni yuborish» tugmasini bosadi. Natija «AI natijalari va tekshiruv» sahifasida chiqadi.
5. Xuddi shu rasmni boshqa mahalladan yuboring: tizim takrorni aniqlab, tekshiruvchiga yuborishi kerak.
6. Kalitsiz sinash: hisobot tekshiruvchiga borishini va AI natijasi yozilmasligini ko'ring.

Navbatni qo'lda bir marta yurgizish: `python manage.py run_worker --once`. Jurnal: `docker compose logs -f worker`.

## Ma'lumotlar chegarasi

- Kabinet egasi faqat o'z yo'nalishidagi xodim, topshiriq, hisobot, arxiv va statistikani oladi. Cheklov har bir API so'rovida baza so'rovining o'zida qo'llanadi. PostgreSQL Row Level Security ishlatilmagan.
- AI ga topshiriq matni, talablar, hisobot matni va fayllar (videodan bir nechta kadr) yuboriladi. Tizimdagi telefon raqamlari va Telegram identifikatorlari qo'shilmaydi, lekin hisobot yoki hujjatning o'zida shaxsiy ma'lumot bo'lsa, u ham yuboriladi. Bunday topshiriqni «Maxfiy» qilib belgilang.
- API kalit bazada saqlanmaydi va API javobida ko'rinmaydi.

## Hisobotlar

Kunlik, haftalik va oylik hisobotlar **Sozlamalar** dagi ertalabki hisobot vaqtidan keyin avtomatik tayyorlanadi. Raqamlar bazadan olinadi. AI faqat matnni yozadi: matnda bazada yo'q raqam bo'lsa, u tashlab yuboriladi va tizim matni beriladi. PDF va Excel **Tahliliy hisobotlar** sahifasidan yuklanadi.

## Yangilash

Migratsiyalar `backend` ishga tushganda bajariladi, avvalgi topshiriqlar ikki bosqichli imzo tartibida qoladi. Mavjud mahallalar ularda topshirig'i yoki xodimi bor yo'nalishlarga biriktiriladi, bajarilgan topshiriqlar arxivga qo'shiladi. Production bazasida avval zaxira nusxa oling.

# Hujjat qidiruv: o'zbekcha PDF'lar bo'yicha semantik qidiruv

O'zbek tilidagi PDF hujjatlarni yuklab, ular ichidan **ma'no bo'yicha** qidirish uchun Django veb-ilova.

Savolni oddiy tilda yozasiz, masalan *"ish haqi qanday hisoblanadi"*. Tizim javob turgan sahifani topadi, hatto matnda boshqa so'z (masalan, "maosh") ishlatilgan bo'lsa ham. Natijada fayl nomi, sahifa raqami, matn parchasi va o'xshashlik foizi ko'rsatiladi.

- Pullik API kalitlari kerak emas: barcha modellar ochiq manbali va lokal ishlaydi.
- Interfeys o'zbek tilida.
- Lotin va kirill yozuvidagi hujjatlar ham, so'rovlar ham qo'llab-quvvatlanadi.
- Linux'da bitta buyruq bilan ishga tushadi (Docker).

---

## Mundarija

- [Imkoniyatlar](#imkoniyatlar)
- [Ishga tushirish (Docker)](#ishga-tushirish-docker)
- [Docker'siz ishga tushirish](#dockersiz-ishga-tushirish)
- [Sozlamalar](#sozlamalar)
- [Yondashuv: qidiruv qanday ishlaydi](#yondashuv-qidiruv-qanday-ishlaydi)
- [O'xshashlik foizi qanday hisoblanadi](#oxshashlik-foizi-qanday-hisoblanadi)
- [Nega aynan shu texnologiyalar](#nega-aynan-shu-texnologiyalar)
- [Test so'rovlari (skrinshotlar)](#test-sorovlari-skrinshotlar)
- [Testlar va sifatni o'lchash](#testlar-va-sifatni-olchash)
- [Loyiha tuzilmasi](#loyiha-tuzilmasi)
- [Cheklovlar va yaxshilash yo'llari](#cheklovlar-va-yaxshilash-yollari)

---

## Imkoniyatlar

- **PDF yuklash:** bir vaqtda bir nechta fayl (har biri 50 MB gacha). Fayl haqiqatan PDF ekani tekshiriladi.
- **Hujjatlar ro'yxati:** har bir faylning holati jonli yangilanib turadi:
  `navbatda` → `ishlanmoqda (sahifa X/Y)` → `tayyor` yoki `xato`.
- **Hujjatni o'chirish:** fayl, uning bo'laklari va vektorlari birga o'chadi.
- **Qidiruv:** eng mos 10 ta natija, o'xshashlik foizi bo'yicha kamayish tartibida. Har bir natijada:
  - fayl nomi (bosilsa PDF aynan o'sha sahifada ochiladi);
  - sahifa raqami;
  - matn parchasi (so'rovdagi so'zlar ajratib ko'rsatiladi);
  - o'xshashlik foizi;
  - natija qanday topilgani: ma'no bo'yicha, kalit so'z bo'yicha yoki ikkalasi bilan.
- **Faqat tanlangan hujjatlarda qidirish** (filtr).
- **Reranker'ni yoqish/o'chirish** to'g'ridan-to'g'ri qidiruv sahifasida.

---

## Ishga tushirish (Docker)

**Talablar:** Docker va Docker Compose, kamida ~8 GB operativ xotira, ~7 GB bo'sh disk joyi. GPU shart emas.

```bash
git clone <repozitoriy-manzili>
cd hujjat-qidiruv
docker compose up -d --build
```

So'ng brauzerda oching: **http://localhost:8000**

> **Birinchi ishga tushishda** modellar (~4,5 GB) internetdan bir marta yuklab olinadi va `models` volume'ida saqlanadi. Bu internet tezligiga qarab bir necha daqiqa olishi mumkin. Keyingi ishga tushishlarda modellar qayta yuklanmaydi.

Jarayonni kuzatish:

```bash
docker compose logs -f
```

To'xtatish:

```bash
docker compose down        # ma'lumotlar saqlanib qoladi
docker compose down -v     # baza, PDF'lar va modellar ham o'chadi
```

Yuklangan PDF'lar, baza va vektorlar `data` volume'ida, modellar `models` volume'ida turadi. Shuning uchun konteyner qayta yaratilganda ham hech narsa yo'qolmaydi.

### Yengilroq model bilan ishga tushirish

Kompyuter kuchsiz bo'lsa yoki internet sekin bo'lsa, kichikroq modeldan foydalanish mumkin (~1,1 GB). Loyiha papkasida `.env` fayl yarating:

```bash
cp .env.example .env
```

va undagi qatorlarni o'zgartiring:

```env
EMBEDDING_MODEL=intfloat/multilingual-e5-base
USE_RERANKER=0
```

Keyin `docker compose up -d` buyrug'ini qayta ishga tushiring. Model almashtirilganda avval yuklangan hujjatlarni o'chirib, qayta yuklash kerak, chunki vektorlar boshqa model bilan hisoblangan bo'ladi.

---

## Docker'siz ishga tushirish

Python 3.12 (3.10 dan yangisi) kerak.

```bash
cd hujjat-qidiruv
python3 -m venv .venv
source .venv/bin/activate

# torch'ning faqat CPU versiyasi (~200 MB, CUDA'li versiya esa ~3 GB)
pip install --index-url https://download.pytorch.org/whl/cpu torch
pip install -r requirements.txt

python manage.py migrate

# Ixtiyoriy: modellarni oldindan yuklab olish (aks holda birinchi ishga tushishda yuklanadi)
python manage.py download_models

DJANGO_DEBUG=1 python manage.py runserver
```

So'ng brauzerda oching: **http://127.0.0.1:8000**

> NVIDIA GPU bo'lsa va CUDA'li torch o'rnatilgan bo'lsa, modellar avtomatik GPU'da ishlaydi.

---

## Sozlamalar

Barcha sozlamalar muhit o'zgaruvchilari (yoki `.env` fayl) orqali o'zgartiriladi. Hech biri majburiy emas.

| O'zgaruvchi | Standart qiymat | Vazifasi |
|---|---|---|
| `EMBEDDING_MODEL` | `BAAI/bge-m3` | Embedding modeli. Yengil muqobil: `intfloat/multilingual-e5-base` |
| `RERANKER_MODEL` | `BAAI/bge-reranker-v2-m3` | Cross-encoder reranker modeli |
| `USE_RERANKER` | `1` | `0` bo'lsa reranker o'chadi: tezroq, lekin aniqlik pastroq |
| `MAX_UPLOAD_MB` | `50` | Bitta fayl hajmining chegarasi |
| `RERANK_TOP_K` | `30` | Reranker qayta baholaydigan nomzodlar soni |
| `DJANGO_DEBUG` | `0` | Ishlab chiqish rejimi |
| `DJANGO_SECRET_KEY` | — | Internetga ochiq serverda albatta o'zgartiring |
| `DJANGO_ALLOWED_HOSTS` | `*` | Ruxsat berilgan domenlar (vergul bilan) |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | — | Domen orqali (HTTPS) ochilganda kerak bo'ladi |
| `PORT` | `8000` | Tashqariga ochiladigan port (docker compose) |

---

## Yondashuv: qidiruv qanday ishlaydi

Tizimda ikkita asosiy jarayon bor: **indekslash** (fayl yuklanganda bir marta) va **qidiruv** (har bir so'rovda).

### 1. Indekslash: PDF yuklanganda

```
PDF yuklanadi
  → bazaga "navbatda" holatida yoziladi, so'rov darhol tugaydi
  → fon ishchisi faylni oladi ("ishlanmoqda")
  → PyMuPDF bilan sahifama-sahifa matn olinadi va tozalanadi
  → matn ~200 so'zlik bo'laklarga bo'linadi
  → har bir bo'lak normallashtiriladi
  → har bir bo'lak vektorga aylantiriladi (bge-m3)
  → bo'laklar SQLite'ga, vektorlar .npy faylga yoziladi
  → holat "tayyor"
```

**Matnni tozalash.** Qator oxirida tire bilan bo'lingan so'zlar tiklanadi (`hisob-↵lash` → `hisoblash`), xatboshi ichidagi qator uzilishlari olib tashlanadi. Deyarli har sahifada takrorlanadigan sarlavha va pastki yozuvlar hamda sahifa raqamlari o'chiriladi.

**Bo'laklash (chunking).** Har bir bo'lak ~150–250 so'z bo'ladi va qo'shni bo'lak bilan ~40 so'z ustma-ust tushadi. Kesish gap yoki xatboshi chegarasida bo'ladi. Har bir bo'lak **bitta sahifa ichida** qoladi, shuning uchun natijadagi sahifa raqami doim aniq.

**Normallashtirish.** O'zbek tilida bitta so'z turlicha yozilishi mumkin. Shuning uchun indekslash va qidiruvdan oldin:
- apostrofning barcha turlari (`o‘`, `o'`, `oʻ`, `` o` ``, `o’`) bitta belgiga keltiriladi;
- kirill matn lotinga o'giriladi (`маош` → `maosh`, `е` / `ц` qoidalari bilan);
- matn kichik harfga o'tkaziladi, ortiqcha bo'shliqlar olib tashlanadi.

Ekranda esa **asl matn** ko'rsatiladi, shunda foydalanuvchi hujjatdagi joyni oson taniydi.

### 2. Qidiruv: har bir so'rovda

```
so'rov → normallashtirish
  1) Dense (ma'no) qidiruv:  so'rov vektori × barcha vektorlar (kosinus) → 50 nomzod
  2) BM25 (kalit so'z):       → 50 nomzod
  3) RRF bilan birlashtirish  → bitta ro'yxat
  4) Reranker (cross-encoder) → birinchi 30 nomzod qayta baholanadi
  5) Foiz bo'yicha saralash   → eng yaxshi 10 ta natija
```

Bu yondashuv **gibrid qidiruv + qayta saralash (reranking)** deb ataladi.

1. **Dense qidiruv** (`BAAI/bge-m3`) ma'noni topadi: "ish haqi" so'rovi "maosh" so'zi bor sahifani ham topadi.
2. **BM25** aniq so'zlar, atamalar, ismlar va raqamlarni ("12-modda") topadi, bunda embedding modeli ba'zan adashadi. O'zbek tili qo'shimchalar tili bo'lgani uchun so'z o'zagi sifatida birinchi 5 harf olinadi (`maoshni`, `maoshning` → `maosh`), keraksiz so'zlar (stop-so'zlar) tashlab yuboriladi.
3. **RRF (Reciprocal Rank Fusion)** ikkala ro'yxatni ballar shkalasini moslashtirmasdan birlashtiradi:
   `ball = Σ 1 / (k + o'rin)`, bu yerda `k = 60`. Ikkala ro'yxatda ham yuqorida turgan bo'lak eng baland ball oladi.
4. **Reranker** (`BAAI/bge-reranker-v2-m3`) so'rov va bo'lakni birga o'qiydi va ularning mosligini ancha aniq baholaydi. U sekinroq, shuning uchun faqat birinchi 30 nomzodga qo'llanadi.
5. Natijalar foiz bo'yicha saralanadi va eng yaxshi 10 tasi ko'rsatiladi.

---

## O'xshashlik foizi qanday hisoblanadi

| Rejim | Formula |
|---|---|
| Reranker yoqilgan (standart) | `foiz = sigmoid(reranker logiti) × 100` |
| Reranker o'chirilgan | `foiz = kosinus o'xshashlik × 100` |

`sigmoid(x) = 1 / (1 + e^(−x))` reranker beradigan xom ballni (logitni) 0 dan 1 gacha bo'lgan qiymatga aylantiradi. Bu qiymatni "bo'lak so'rovga javob berish ehtimoli" deb tushunish mumkin.

Natijalar **aynan shu foiz bo'yicha** saralanadi. Shuning uchun tartib va foiz doim bir-biriga mos keladi: yuqoridagi natijaning foizi hech qachon pastdagisidan kichik bo'lmaydi.

**Rad etilgan variantlar:**
- *Min-max normallashtirish:* birinchi natija har doim 100% bo'lib qoladi, hatto u so'rovga umuman mos kelmasa ham.
- *Xom kosinus o'xshashlik (asosiy usul sifatida):* qiymatlar odatda 40–75% oralig'iga siqilib qoladi va foydalanuvchini chalg'itadi. Shuning uchun u faqat reranker o'chirilganda ishlatiladi.

---

## Nega aynan shu texnologiyalar

| Nima | Tanlov | Nega |
|---|---|---|
| Veb freymvork | Django 5.2 (LTS) | Tayyor forma, shablon, ORM va test vositalari |
| PDF o'qish | PyMuPDF | Tez ishlaydi, matnni xatboshilarga ajratib beradi |
| Embedding | `BAAI/bge-m3` | Ko'p tilli modellar ichida eng sifatlilaridan, o'zbekchani yaxshi tushunadi, MIT litsenziya |
| Reranker | `BAAI/bge-reranker-v2-m3` | Ko'p tilli cross-encoder, foizni aniqroq beradi |
| Kalit so'z qidiruvi | BM25 (o'zimiz yozgan) | O'zbekcha qo'shimchalarni hisobga oladigan oddiy tokenizatsiya bilan |
| Baza | SQLite | O'rnatish shart emas, 6–7 ta hujjat uchun yetarli |
| Vektorlar | numpy `.npy` | ~3000 × 1024 matritsa (~12 MB). Qidiruv oddiy matritsa ko'paytmasi bo'lib, millisekundlarda ishlaydi; FAISS yoki pgvector bu hajmda ortiqcha murakkablik |
| Fon vazifalari | Django ichidagi bitta thread, navbat bazada | Celery/Redis qo'shimcha servis talab qiladi va ishga tushirishni murakkablashtiradi. Server qayta ishga tushsa, chala qolgan fayllar avtomatik navbatga qaytadi |
| Server | gunicorn (1 jarayon, 4 oqim) | Modellar xotirada faqat bir marta turadi (~4 GB) |
| Ishga tushirish | Docker Compose, CPU torch | Bitta buyruq; image ~1,5 GB, modellar image ichida emas, volume'da |

**Litsenziya haqida eslatma:** PyMuPDF AGPL litsenziyasida tarqatiladi. Ochiq manbali loyiha uchun bu muammo emas. Yopiq tijorat loyihasida uni `pypdf` yoki `pdfplumber` (MIT/BSD) bilan almashtirish mumkin.

---

## Test so'rovlari (skrinshotlar)

Quyidagi so'rovlar yuklangan hujjatlar ustida sinab ko'rildi.

| # | So'rov | Kutilgan natija | Skrinshot |
|---|---|---|---|
| 1 | `ish haqi qanday hisoblanadi` | *(hujjat, sahifa)* | [1](docs/screenshots/1.png) |
| 2 | `yillik ta'til necha kun` | *(hujjat, sahifa)* | [2](docs/screenshots/2.png) |
| 3 | `маош қачон тўланади` (kirill) | *(hujjat, sahifa)* | [3](docs/screenshots/3.png) |
| 4 | *(so'rov)* | *(hujjat, sahifa)* | [4](docs/screenshots/4.png) |
| 5 | *(so'rov)* | *(hujjat, sahifa)* | [5](docs/screenshots/5.png) |

### 1. `ish haqi qanday hisoblanadi`

![1-so'rov](docs/screenshots/1.png)

### 2. `yillik ta'til necha kun`

![2-so'rov](docs/screenshots/2.png)

### 3. `маош қачон тўланади`

![3-so'rov](docs/screenshots/3.png)

### 4. *(so'rov)*

![4-so'rov](docs/screenshots/4.png)

### 5. *(so'rov)*

![5-so'rov](docs/screenshots/5.png)

---

## Testlar va sifatni o'lchash

### Avtomatik testlar

```bash
python manage.py test
```

Docker ichida:

```bash
docker compose exec web python manage.py test
```

Testlar modellarni yuklamaydi (ular soxta model bilan almashtiriladi), shuning uchun tez ishlaydi. Ular quyidagilarni tekshiradi:
- matnni normallashtirish (apostroflar, kirill → lotin, so'z o'zagi);
- bo'laklash (hajm, ustma-ust tushish, sahifa chegarasidan chiqmaslik), PDF matnini tozalash;
- BM25, RRF formulasi va sigmoid foiz;
- to'liq jarayon: yuklash → qayta ishlash → qidiruv, hujjat bo'yicha filtr, o'chirish, matnsiz PDF uchun xato holati, PDF bo'lmagan faylni rad etish, chala qolgan fayllarni qayta navbatga qo'yish.

### Qidiruv sifatini o'lchash

Savollar faylini yarating (namuna: [`eval/savollar.example.json`](eval/savollar.example.json)):

```json
[
  {"query": "ish haqi qanday hisoblanadi", "file": "mehnat", "pages": [12]},
  {"query": "yillik ta'til necha kun", "file": "mehnat", "pages": [30, 31]}
]
```

`file` hujjat nomi yoki uning bir qismi, `pages` esa to'g'ri javob turgan sahifa(lar).

```bash
python manage.py evaluate eval/savollar.json
```

Buyruq **Hit@1, Hit@3, Hit@10** va **MRR** metrikalarini reranker bilan va reranker'siz yonma-yon chiqaradi. Shunda reranker qancha foyda berayotgani raqamda ko'rinadi.

---

## Loyiha tuzilmasi

```
hujjat-qidiruv/
├── config/              # Django sozlamalari va asosiy URL'lar
├── documents/           # Hujjatlar: yuklash, ro'yxat, o'chirish, fon ishchisi
│   ├── pdf_reader.py    #   PDF'dan matn olish va tozalash
│   ├── chunking.py      #   matnni bo'laklarga ajratish
│   └── worker.py        #   fon rejimida qayta ishlash (navbat)
├── search/              # Qidiruv
│   ├── text_utils.py    #   normallashtirish, kirill → lotin, tokenizatsiya
│   ├── embeddings.py    #   embedding modeli
│   ├── bm25.py          #   BM25
│   ├── fusion.py        #   RRF
│   ├── reranker.py      #   cross-encoder reranker
│   ├── engine.py        #   to'liq qidiruv jarayoni
│   ├── highlight.py     #   parcha (snippet) va so'zlarni ajratib ko'rsatish
│   └── management/commands/  # download_models, evaluate
├── templates/, static/  # interfeys (HTML, CSS, JS)
├── eval/                # sifatni o'lchash uchun savollar namunasi
├── docker/entrypoint.sh
├── Dockerfile
└── docker-compose.yml
```

---

## Cheklovlar va yaxshilash yo'llari

- **Skanerlangan PDF'lar qo'llab-quvvatlanmaydi.** OCR qilinmaydi: matni yo'q sahifalar o'tkazib yuboriladi, butun fayldan matn chiqmasa holat `xato: matn topilmadi (skaner qilingan bo'lishi mumkin)` bo'ladi. *Yaxshilash:* Tesseract OCR qo'shish (o'zbek tili modeli bilan).
- **Bo'laklar sahifa chegarasidan chiqmaydi.** Ikki sahifaga o'tib ketgan fikr ikki bo'lakka bo'linib qoladi va ba'zan to'liq topilmasligi mumkin.
- **Masshtab.** Vektorlar brute-force usulida qidiriladi, BM25 indeksi xotirada turadi va hujjat qo'shilganda yoki o'chirilganda qayta quriladi. O'nlab hujjat uchun bu bir zumda ishlaydi, lekin minglab hujjatda sekinlashadi. *Yaxshilash:* pgvector yoki Qdrant, PostgreSQL to'liq matnli qidiruvi.
- **Qayta ishlash tezligi.** CPU'da 100 sahifalik faylni vektorlash bir necha daqiqa oladi. Fayllar navbat bilan, bittadan qayta ishlanadi.
- **Bitta server jarayoni.** Modellar ~4 GB xotira egallagani uchun gunicorn bitta jarayonda ishlaydi. Juda ko'p bir vaqtdagi foydalanuvchi uchun modellarni alohida servisga ajratish kerak bo'ladi.
- **Birinchi ishga tushish** uchun internet kerak (modellarni yuklash uchun, ~4,5 GB).
- **Foydalanuvchilar va login yo'q.** Barcha hujjatlar umumiy; ilova ichki foydalanish yoki namoyish uchun mo'ljallangan.
- **Jadvallar va rasmlar** ichidagi ma'lumot oddiy matn sifatida o'qiladi, tuzilmasi saqlanmaydi.

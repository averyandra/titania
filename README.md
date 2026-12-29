# Titania Cashflow API

REST API manajemen keuangan pribadi (*cashflow*) berbasis **FastAPI**, **SQLAlchemy 2.0 Async (MySQL)**, dan integrasi **Google Gemini AI** untuk audit keuangan otomatis.

> **Catatan Arsitektur:** Dirancang untuk penggunaan personal tunggal (tanpa autentikasi / multi-user).

## Fitur Utama

* **Multi-Wallet & Saldo Bebas Pakai (`/wallets`, `/balance`)**
  * Melacak total saldo fisik per dompet (`balance`), saldo tabungan terkunci (`locked_saving_balance`), dan dana bebas pakai (`available_balance`).
  * Ringkasan kekayaan bersih (`total`, `saving_total`, `locked_total`, `free_to_spend`, `pending_receivables`, `pending_debts`).

* **Multi-Tabungan / Savings Pocket (`/savings`)**
  * Mendukung target tabungan, status kunci (`is_locked`), serta alokasi dana lintas dompet (`SavingAllocation`) dengan arah `deposit` / `withdraw`.

* **Transaksi & Transfer (`/add`, `/transfer`, `/history`, `/transactions`)**
  * Mendukung tipe `Income`, `Expense`, `Refund`, `Transfer In`, dan `Transfer Out`.
  * Transfer antar dompet dengan dukungan **biaya admin opsional** (`admin_fee`) yang otomatis tercatat sebagai `Expense`.

* **Kategori & Sub-Kategori Dinamis (`/categories`)**
  * Dipisah berdasarkan tipe (`Income`, `Expense`, `Refund`) dan mendukung relasi *parent-child* (`parent_id`).

* **Kontak Dinamis (`/contacts`)**
  * Daftar orang untuk melacak relasi titipan barang, hutang, dan piutang secara konsisten.

* **Titip Barang / Talangan & Multi Hutang/Piutang (`/debts`)**
  * Satu sistem terpadu untuk `Debt` (hutang) dan `Receivable` (piutang / titip barang / talangan) lengkap dengan `category_id`, `item_name`, dan `notes`.
  * Pelunasan lintas dompet (`POST /debts/{id}/settle`) dengan perhitungan selisih otomatis (`difference = paid_amount - amount`).
  * Selisih lebih/kurang otomatis dicatat sebagai transaksi `Income` atau `Expense` agar saldo fisik tetap akurat.

* **Statistik & Analitik (`/summary`)**
  * Ringkasan arus kas harian/bulanan (`days` 1–365), rata-rata harian, median, pengeluaran maks/min, breakdown per kategori, serta total hutang/piutang yang masih `Pending`.

* **AI Financial Audit (`/ai/audit`, `/ai/logs`)**
  * Terintegrasi dengan 3 model Google Gemini:
    * **Daily Insight:** `gemini-3.5-flash-lite` (fallback otomatis ke `gemini-3.1-flash-lite`)
    * **Deep Audit:** `gemini-3.8-flash`
  * Setiap hasil audit tersimpan di database (`ai_audit_logs`).

## Struktur Proyek

```text
titania/
├── main.py              # Entry point FastAPI, CORS, lifespan & registrasi router
├── config.py            # Konfigurasi environment (pydantic-settings)
├── database.py          # Async SQLAlchemy engine & session MySQL (asyncmy)
├── models.py            # Definisi tabel ORM SQLAlchemy
├── schemas.py           # Skema request/response Pydantic
├── routers/
│   ├── __init__.py
│   ├── ai.py            # /ai/audit, /ai/logs
│   ├── categories.py    # /categories
│   ├── contacts.py      # /contacts
│   ├── debts.py         # /debts, /debts/{id}/settle
│   ├── savings.py       # /savings, /savings/{id}/allocate
│   ├── summary.py       # /summary
│   ├── transactions.py  # /add, /transfer, /history, /transactions/{id}
│   └── wallets.py       # /wallets, /balance
├── titania-client/
│   └── index.html       # Web client (single-file HTML)
├── requirements.txt
├── set_new_user.sql     # Script bantuan setup user & database MySQL
├── .env.example
├── CHANGELOG.md
└── LICENSE
```

## Instalasi & Menjalankan Secara Lokal

### 1. Clone Repositori & Siapkan Virtual Environment

```bash
git clone https://averyandra/titania.git
cd titania
python -m venv .venv
source .venv/bin/activate   # Linux/macOS
# .venv\Scripts\activate    # Windows

pip install -r requirements.txt
```

### 2. Siapkan Database MySQL

Buat database `titania_db` dan user MySQL. Kamu bisa menyesuaikan dan menjalankan file `set_new_user.sql` yang sudah disediakan:

```bash
mysql -u root -p < set_new_user.sql
```

*(Jangan lupa mengisi password user MySQL pada `set_new_user.sql` sebelum dijalankan di server produksi).*

### 3. Konfigurasi Environment (`.env`)

Salin `.env.example` menjadi `.env`:

```bash
cp .env.example .env
```

Lalu isi variabel berikut:

```env
APP_NAME=Titania
APP_VERSION=0.3.0
DEBUG=false

# Database MySQL
DB_USER=titania
DB_PASS=password_kamu
DB_NAME=titania_db
DB_SRV=127.0.0.1:3306

# Google AI Studio (Opsional, diperlukan untuk /ai/audit)
GEMINI_API_KEY=your_gemini_api_key
AI_MODEL_DAILY=gemini-3.5-flash-lite
AI_MODEL_FALLBACK=gemini-3.1-flash-lite
AI_MODEL_DEEP=gemini-3.8-flash
```

### 4. Jalankan Server

Tabel database akan dibuat otomatis saat aplikasi pertama kali dijalankan (`Base.metadata.create_all`).

```bash
uvicorn main:app --host 0.0.0.0 --port 8080 --reload
```

Buka dokumentasi interaktif di:

* **Swagger UI:** `http://127.0.0.1:8080/docs`
* **ReDoc:** `http://127.0.0.1:8080/redoc`

## Ringkasan Endpoint

| Group | Method | Endpoint | Deskripsi |
| ----- | ------ | -------- | --------- |
| **Health** | `GET` | `/` | Cek status API & versi |
| **Wallets** | `GET`, `POST` | `/wallets` | Daftar / buat wallet baru |
| | `PATCH`, `DELETE` | `/wallets/{wallet_id}` | Ubah / hapus wallet |
| | `GET` | `/balance` | Ringkasan total saldo, tabungan terkunci, dana bebas pakai, hutang & piutang pending |
| **Savings** | `GET`, `POST` | `/savings` | Daftar / buat kantong tabungan |
| | `PATCH`, `DELETE` | `/savings/{saving_id}` | Ubah / hapus kantong tabungan |
| | `POST` | `/savings/{saving_id}/allocate` | Alokasi (`deposit` / `withdraw`) dana dari/ke wallet |
| **Categories** | `GET`, `POST` | `/categories` | Daftar (filter `type`, `parent_id`) / buat kategori |
| | `PATCH`, `DELETE` | `/categories/{category_id}` | Ubah / hapus kategori |
| **Transactions** | `POST` | `/add` | Catat transaksi (`Income`, `Expense`, `Refund`) |
| | `POST` | `/transfer` | Transfer antar wallet (mendukung `admin_fee`) |
| | `GET` | `/history` | Riwayat transaksi (filter `wallet_id`, `category_id`, `type`, `limit`, `offset`) |
| | `PATCH`, `DELETE` | `/transactions/{tx_id}` | Ubah / hapus transaksi & otomatis menyesuaikan saldo wallet |
| **Contacts** | `GET`, `POST` | `/contacts` | Daftar / tambah kontak |
| | `PATCH`, `DELETE` | `/contacts/{contact_id}` | Ubah / hapus kontak |
| **Debts** | `GET`, `POST` | `/debts` | Daftar (filter `type`, `status`, `contact_id`, `category_id`) / catat hutang atau piutang |
| | `PATCH`, `DELETE` | `/debts/{debt_id}` | Ubah detail / hapus catatan (hanya jika `Pending`, otomatis mengembalikan saldo awal) |
| | `POST` | `/debts/{debt_id}/settle` | Lunasi hutang/piutang lintas wallet + hitung selisih otomatis |
| **Summary** | `GET` | `/summary?days=30` | Analitik arus kas, statistik harian, & breakdown kategori |
| **AI Audit** | `POST` | `/ai/audit` | Jalankan audit AI (`mode`: `daily` atau `deep`) |
| | `GET` | `/ai/logs` | Riwayat hasil audit AI |

## Otomatisasi Deep Audit (Opsional)

Untuk menjalankan **Deep Audit** otomatis setiap malam pukul 23:00 menggunakan `cron`:

```bash
curl -s -X POST http://127.0.0.1:8080/ai/audit -H "Content-Type: application/json" -d '{"mode":"deep"}' > /dev/null
```

## Lisensi

Proyek ini dirilis di bawah lisensi [MIT](LICENSE) — © 2026 averyandra.
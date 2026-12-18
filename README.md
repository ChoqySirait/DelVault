# DelVault

DelVault adalah aplikasi web ringan berbasis Python 3, Flask, PyJWT, dan SQLite sebagai Portal Arsip & Dokumen Akademik Mahasiswa. Database `delvault.db` dibuat dan diisi data awal secara otomatis saat aplikasi pertama kali dijalankan.

## Struktur Proyek

```text
DelVault/
├── app.py
├── requirements.txt
├── README.md
└── templates/
    └── index.html
```

## Prasyarat

- Python 3.8 atau lebih baru

## Cara Instalasi & Menjalankan

### Linux / macOS

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python app.py
```

### Windows (PowerShell / CMD)

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

> Catatan untuk Windows CMD: gunakan `venv\Scripts\activate.bat` untuk mengaktifkan virtual environment.

## Mengakses Aplikasi

Setelah server berjalan, buka browser dan akses:

```text
http://127.0.0.1:5000
```

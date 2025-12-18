# Smartphone Recommender (Django) — Final Version (Fast Chat + Clean UI)

A Django web app that recommends smartphones from the included dataset, with:

- ✅ **Fast chatbot**:
  - Preference updates (budget, 5G, RAM, storage, brand…) -> instant parsing + recommendations
  - Questions -> **answers from the dataset first** (super fast), then KB fallback, then optional Ollama (with strict timeout)
- ✅ **3D phone preview** (click any result card to update the 3D label + image)
- ✅ **Fixed UI**: result image container no longer appears larger than the image
- ✅ **Local cached images** to avoid CORS/hotlink issues

---

## Run locally (Windows)

> ⚠️ Important: **Do NOT open the HTML using Live Server / file://**  
> Always run the site from Django: `http://127.0.0.1:8000/`

### 1) Go to the Django app folder
```bash
cd django_app
```

### 2) Create & activate a virtual environment
```bash
python -m venv .venv
.venv\Scripts\activate
```

### 3) Install requirements
```bash
pip install -r ..\requirements.txt
```

### 4) Run migrations + start the server
```bash
python manage.py migrate
python manage.py runserver
```

Open:
- `http://127.0.0.1:8000/`

---

## Chat behavior (important)

### Preference messages (recommendation)
Examples:
- `budget 200 to 400, 5g, ram 6, storage 128`
- `500-600 camera is most important`
- `Samsung only`

### Questions (answers from dataset)
Examples:
- `What is the battery of Samsung Galaxy S23 Ultra?`
- `سعر Samsung Galaxy S23 Ultra؟`
- `Does iPhone 13 support 5G?`
- `المواصفات تبعت Xiaomi Redmi Note 12؟`

---

## Optional: Ollama (LLaMA) — Strict timeout

This is **optional**. The app will work without Ollama.

### Enable
Set environment variables (PowerShell):
```powershell
$env:USE_LLAMA="1"
$env:OLLAMA_URL="http://localhost:11434"
$env:OLLAMA_MODEL="llama3.1"
$env:OLLAMA_TIMEOUT="2"
```

> Note: We use a hard timeout so chat stays fast.

---

## Upload to GitHub

### 1) From the project root:
```bash
git init
git add .
git commit -m "Final: fast dataset Q&A chat + UI image fix + 3D preview"
```

### 2) Create a new repo on GitHub, then:
```bash
git branch -M main
git remote add origin https://github.com/USERNAME/REPO.git
git push -u origin main
```

---

## Folder notes

- Dataset CSV files: `django_app/recommender_app/data/`
- Cached images: `django_app/static/img/phones/`
- Frontend JS:
  - `django_app/static/js/chat.js`
  - `django_app/static/js/results.js`
  - `django_app/static/js/phone3d.js`

# 🧠 Islah

A scalable data ingestion and processing system designed for preparing high-quality datasets for LLMs and AI applications.


![Islah Banner](assets/islah_image.png)

---

## 🚀 Features

* 📄 **PDF & TXT ingestion**
* 🧹 **Text cleaning & normalization**
* ✂️ **Flexible chunking strategies** (Fixed / Recursive)
* 🗄️ **MongoDB storage**
* 🧱 **Clean Architecture structure**
* 🔌 **Highly extensible** (add new readers, cleaners, chunkers easily)

---

## 🏗️ Architecture

This project follows **Clean Architecture**:

```
src/
├── domain/
├── application/
├── infrastructure/
├── main.py
```

---

## ⚡ Getting Started

### 1. Create virtual environment

```bash
uv venv
source .venv/bin/activate
```

---

### 2. Install dependencies

```bash
uv add fastapi uvicorn pymongo pypdf loguru python-dotenv pydantic pydantic-settings langchain-text-splitters
```

---

### 3. Run MongoDB (Docker)

```bash
docker run -d --name mongo_pdf_curation -p 27017:27017 mongodb/mongodb-community-server:latest 

or 

docker compose up -d

```
---

### 4. Run the API

```bash
.venv/bin/python -m uvicorn src.main:app --reload

Or

.venv/bin/python -m uvicorn src.main:app --reload --app-dir src
```

### 5. To start RAY server
```bash
 RAY_MAX_LIMIT_FROM_API_SERVER=50000 .venv/bin/ray start --head   --node-ip-address=0.0.0.0   --port=6379   --dashboard-host=0.0.0.0   --dashboard-port=8265   --num-cpus=12   --num-gpus=1   --disable-usage-stats
 
 and 

 RAY_ADDRESS=127.0.0.1:6379 .venv/bin/python -m test
 
 ```
 

---

### 5. Open API Docs

```
http://127.0.0.1:8000/docs
```

---


## 📄 License

MIT License

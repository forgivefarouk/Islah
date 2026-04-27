# 🧠 Islah Data Pipeline

A scalable data ingestion and processing system built using **Clean Architecture** principles, designed for preparing high-quality datasets for LLMs and AI applications.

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

## 🔄 Pipeline Flow

```
Upload File
   ↓
Reader (PDF / TXT)
   ↓
Cleaner
   ↓
Chunker
   ↓
MongoDB
```

---

## 🛠️ Tech Stack

* Python 3.12
* FastAPI
* MongoDB
* PyPDF
* Loguru
* LangChain (for chunking)
* Docker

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
docker run -d --name mongo_pdf_curation -p 27017:27017 mongodb/mongodb-community-server:latest ```
---

### 4. Run the API

```bash
.venv/bin/python -m uvicorn src.main:app --reload
```

---

### 5. Open API Docs

```
http://127.0.0.1:8000/docs
```

---

## 📂 Example API Usage

### Upload file

```
POST /upload
```

Supports:

* PDF files
* TXT files

---

## 🧠 Project Structure Explained

| Layer              | Responsibility                                 |
| ------------------ | ---------------------------------------------- |
| **Domain**         | Core models (Document, Chunk)                  |
| **Application**    | Business logic (cleaning, chunking, ingestion) |
| **Infrastructure** | External systems (MongoDB, file readers)       |
| **API (main)**     | HTTP interface                                 |

---

## 🔮 Future Improvements

* ⚡ Celery + Redis for async processing
* 🌐 Web crawling ingestion
* 🧠 Embedding pipeline
* 📊 Vector DB (Qdrant)
* 🔍 Search & retrieval APIs
* 📈 Observability (Prometheus, Grafana)

---

## 📌 Notes

* MongoDB database is created automatically after first insert
* Make sure Docker is running before starting the API
* Do not commit `.env` or `.venv`

---

## 📄 License

MIT License

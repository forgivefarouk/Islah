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

.venv/bin/python -m uvicorn src.main:app --app-dir src

.venv/bin/python -m uvicorn src.main:app --app-dir src --workers 1
```

### 5. To start RAY server
```bash
 RAY_MAX_LIMIT_FROM_API_SERVER=50000 .venv/bin/ray start --head   --node-ip-address=0.0.0.0   --port=6379   --dashboard-host=0.0.0.0   --dashboard-port=8265   --num-cpus=18   --num-gpus=1   --disable-usage-stats   --object-store-memory=4000000000

 
ray stop --force
rm -rf /tmp/ray


export RAY_NODE_IP=$(hostname -I | awk '{print $1}')
export RAY_ADDRESS=$RAY_NODE_IP:6379

export OMP_NUM_THREADS=1
export MKL_NUM_THREADS=1
export TOKENIZERS_PARALLELISM=false

echo $RAY_ADDRESS

RAY_MAX_LIMIT_FROM_API_SERVER=50000 .venv/bin/ray start --head \
  --node-ip-address=$RAY_NODE_IP \
  --port=6379 \
  --dashboard-host=0.0.0.0 \
  --dashboard-port=8265 \
  --num-cpus=10 \
  --num-gpus=1 \
  --object-store-memory=2000000000 \
  --disable-usage-stats


export RAY_EXPERIMENTAL_NOSET_CUDA_VISIBLE_DEVICES=1
export RAY_MAX_LIMIT_FROM_API_SERVER=40000
export RAY_MAX_LIMIT_FROM_DATA_SOURCE=40000

.venv/bin/ray start --head \
  --node-ip-address=127.0.0.1 \
  --port=6379 \
  --dashboard-host=127.0.0.1 \
  --dashboard-port=8265 \
  --num-cpus=8 \
  --num-gpus=1 \
  --object-store-memory=4000000000 \
  --disable-usage-stats


 and 


export no_proxy="localhost,127.0.0.1,0.0.0.0,::1,172.16.0.0/12,192.168.0.0/16,10.0.0.0/8"
export NO_PROXY="$no_proxy"
 RAY_ADDRESS=127.0.0.1:6379 .venv/bin/python -m test

 python -m nemo_curator.metrics.start_prometheus_grafana --yes


export http_proxy="http://AbdElAzizS12:t6fonrzpv8iJ@proxylb:5110"
export https_proxy="http://AbdElAzizS12:t6fonrzpv8iJ@proxylb:5110"
export HTTP_PROXY="$http_proxy"
export HTTPS_PROXY="$https_proxy"
 

export RAY_memory_usage_threshold=0.99

ray start --head \
  --port=6379 \
  --dashboard-host=127.0.0.1 \
  --num-cpus=2 \
  --object-store-memory=1000000000

 ```
 

---

### 5. Open API Docs

```
http://127.0.0.1:8000/docs
```

---


## 📄 License

MIT License

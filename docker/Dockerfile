FROM nvcr.io/nvidia/nemo-curator:26.04
WORKDIR /app
COPY ../* .

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
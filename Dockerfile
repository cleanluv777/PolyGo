FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt

COPY run_server.py .
COPY function/ function/
COPY pb_migrations/ pb_migrations/

EXPOSE 8000

CMD ["uvicorn", "function.login.main:app", "--host", "0.0.0.0", "--port", "8000"]

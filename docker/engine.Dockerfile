FROM python:3.12-slim

WORKDIR /app

RUN pip install --no-cache-dir \
    "fastapi>=0.109.0" \
    "uvicorn[standard]>=0.27.0" \
    "astunparse>=1.6.0" \
    "radon>=5.0.0" \
    "bandit>=1.7.0" \
    "pydantic>=2.7.0" \
    "psycopg2-binary>=2.9.9" \
    "tree-sitter>=0.20.0" \
    "tree-sitter-python>=0.20.0" \
    "tree-sitter-javascript>=0.20.0"

COPY engine/ /app/engine/

EXPOSE 8000

CMD ["uvicorn", "engine.main:app", "--host", "0.0.0.0", "--port", "8000"]

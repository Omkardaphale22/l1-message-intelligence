FROM python:3.11-slim

WORKDIR /app

# Install dependencies first for better layer caching.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code only. The real dataset is never baked into the
# image (see .dockerignore) - it must be uploaded at runtime through the
# Streamlit UI, matching the "don't commit the dataset" requirement.
COPY app.py .
COPY src/ src/
COPY sample_data/ sample_data/

EXPOSE 8501

<<<<<<< HEAD
# Render (and most PaaS hosts) inject a $PORT env var and require the app to
# bind to it - it isn't always 8501. Default to 8501 for local `docker run`,
# but respect $PORT when the host sets one.
ENV PORT=8501
HEALTHCHECK CMD curl --fail http://localhost:${PORT}/_stcore/health || exit 1

# Shell form (not exec-form JSON array) so $PORT actually gets expanded.
CMD streamlit run app.py \
    --server.port=${PORT} \
    --server.address=0.0.0.0 \
    --server.headless=true
=======
HEALTHCHECK CMD curl --fail http://localhost:8501/_stcore/health || exit 1

ENTRYPOINT ["streamlit", "run", "app.py", \
            "--server.port=8501", \
            "--server.address=0.0.0.0", \
            "--server.headless=true"]
>>>>>>> 1c4b740e2920f31899e2f3683b50905a62c8a0fa

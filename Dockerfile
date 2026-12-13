# One image, one dashboard per container (compose overrides the command).
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 MLFLOW_DISABLE_AGENT_HINT=1
WORKDIR /app
COPY requirements.txt ./
RUN pip install -r requirements.txt
COPY big_data_mlops/ ./big_data_mlops/
COPY streamlit_app.py ./streamlit_app.py
COPY pages/ ./pages/
COPY .streamlit/ ./.streamlit/
RUN useradd -m streamlit && chown -R streamlit:streamlit /app
USER streamlit
EXPOSE 8501
# Default: unified multipage app (all 7 dashboards). Shell form so cloud
# platforms injecting $PORT (Render/Railway/Fly) work without a rebuild.
CMD sh -c "streamlit run streamlit_app.py --server.address=0.0.0.0 --server.port=${PORT:-8501} --server.headless=true"

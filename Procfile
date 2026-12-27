web: streamlit run app.py --server.address=0.0.0.0 --server.port=$PORT
api: uvicorn backend.main:app --host 0.0.0.0 --port=$PORT
worker: python -m backend.workers.jobs --interval 60

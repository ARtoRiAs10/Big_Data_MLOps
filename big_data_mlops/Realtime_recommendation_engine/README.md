# Real-Time Recommendation Engine (Simulated Kafka + Spark Streaming)

Micro-batch streaming simulation of a collaborative-filtering recommender: events stream
in, incrementally update matrix-factorization latent factors, and recommendation quality
(rank correlation vs true affinity) improves live.

## Setup
```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
```

## Run core pipeline (CLI)
```bash
python3 recommender.py
```

## Run dashboard
```bash
streamlit run streamlit_app.py
```

## Scope note
Uses an in-process Python queue + generator to stand in for Kafka topics, and a plain
incremental-SGD matrix factorization loop to stand in for Spark Structured Streaming
micro-batch jobs — this keeps the demo runnable with no cluster while preserving the core
streaming-ML architecture (event stream → micro-batch → incremental model update →
real-time serving). Swapping in `kafka-python`/`confluent-kafka` for the event source and
`pyspark.sql.streaming` for batch processing is the production upgrade path.

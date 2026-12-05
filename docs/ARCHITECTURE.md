# Local D3 architecture

```mermaid
flowchart LR
  SB[StatsBomb JSON] --> I[Python ingestion]
  FD[Football-Data CSV] --> I
  I --> R[Raw files and manifest]
  R --> B[PySpark batch]
  B --> C[Season Parquet]
  B --> H[(Mongo historical views)]
  B --> P[Calibration JSON]
  P --> G[Python fictional match generator]
  G --> K[Kafka KRaft]
  K --> S[Spark Structured Streaming]
  S --> M[(Mongo simulation views and events)]
  S --> A[Synthetic Parquet archive]
  H --> API[FastAPI]
  M --> API
  API --> D[Grafana Infinity]
```

D2 adapts the lecturer's Lambda architecture to two distinct questions. Batch reads the original season results and event sample. The speed path answers what has happened so far in a fictional fixture. They share calibration, season identifiers and a serving interface. Each dashboard reads only its relevant REST endpoints.

The Spark image embeds PySpark 3.5.7 and the matching spark-sql-kafka-0-10_2.12 artifact. Containers run local[2]. One KRaft broker serves Kafka clients on kafka:9092 and host clients through a separate loopback listener. Each simulation uses one Kafka key. MongoDB stays on the Compose network. The stream checkpoint is on the stream-state volume.

For D3 one driver validates bounded inputs and writes Mongo through PyMongo. Spark groups and transforms data; API queries use precomputed views. A simulation is limited to 1,800 event slots. Recomputing its full summary and rewriting its archive bounds recovery complexity. Larger workloads would need partition-aware writes, incremental state and explicit multi-sink transaction design. Deployment/load testing across machines remains D4 research.

# StreamGuard
## Real-Time Telemetry and ML Anomaly Detection Platform

StreamGuard is an event-driven monitoring platform that processes simulated microservice telemetry using Apache Kafka and detects abnormal system behavior using machine learning.

## Live Demo

https://stream-guard-one.vercel.app/

## Key Features

- Real-time telemetry streaming using Apache Kafka
- Multi-partition event processing
- Isolation Forest anomaly detection
- Service-specific machine learning models
- WebSocket-powered live dashboard
- Interactive telemetry charts
- Event explorer and anomaly alerts
- Dead-letter queue for invalid events
- Duplicate event prevention
- Persistent PostgreSQL storage
- Automated CI testing
- On-demand cloud Kafka streaming workflow

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | React, Vite, Recharts |
| Backend | Python, FastAPI |
| Event Streaming | Apache Kafka |
| Machine Learning | Scikit-learn, Isolation Forest |
| Database | PostgreSQL, Neon |
| Real-time Communication | WebSocket |
| Containerization | Docker, Docker Compose |
| Testing | Pytest |
| Automation | GitHub Actions |
| Deployment | Render, Vercel |

## System Architecture

```mermaid
flowchart TD
    A[Telemetry Simulator] --> B[Apache Kafka]
    B --> C[Kafka Consumer]
    C --> D[Isolation Forest]
    D --> E[PostgreSQL]
    C --> F[Dead Letter Queue]
    E --> G[FastAPI]
    G --> H[REST API and WebSocket]
    H --> I[React Dashboard]
```

## Machine Learning Evaluation

Evaluated using 1,200 held-out synthetic telemetry records.

| Metric | Result |
|---|---:|
| Precision | 76.50% |
| Recall | 81.38% |
| F1 Score | 78.87% |
| ROC-AUC | 97.33% |
| False Positive Rate | 4.64% |

Features used by the model:

- Response latency
- CPU utilization
- Memory utilization
- Requests per second
- Error rate

These metrics represent simulated telemetry evaluation, not performance on production systems.

## Verified Cloud Demonstration

- 160 telemetry events processed and scored
- 31 anomalies detected
- 3 simulated microservices monitored
- 13 automated tests passed
- Successful GitHub Actions CI workflow
- Successful cloud Kafka demonstration

## API Endpoints

| Method | Endpoint |
|---|---|
| GET | /api/health |
| GET | /api/summary |
| GET | /api/events |
| GET | /api/alerts |
| GET | /api/model/evaluation |
| WebSocket | /ws/telemetry |

## Local Development

Requirements:

- Python 3.13
- Node.js and npm
- Docker and Docker Compose
- Git

Copy .env.example to .env and configure local database credentials.

Start Kafka and PostgreSQL:

    docker compose up -d

Inside the backend directory, create a virtual environment and install requirements:

    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt

Train the models and initialize the database:

    .\.venv\Scripts\python.exe -m app.train_model
    .\.venv\Scripts\python.exe -m app.database

Use the producer and consumer modules to generate and process telemetry.

    .\.venv\Scripts\python.exe -m app.producer --help
    .\.venv\Scripts\python.exe -m app.consumer --help

Start the backend:

    .\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8003

Inside the frontend directory:

    npm install
    npm run dev -- --port 5175

Open http://localhost:5175/

## Security and Reliability

- Environment-based credential management
- Restricted database reader and writer roles
- TLS-verified cloud database connections
- Input validation
- Duplicate event prevention
- Dead-letter queue handling

## Cloud Deployment

- Frontend: Vercel
- Backend: Render
- Database: Neon PostgreSQL
- Kafka demonstration: GitHub Actions

The cloud Kafka pipeline runs on demand using temporary infrastructure.
The deployed dashboard displays persisted telemetry and receives live updates.
Free hosting may introduce cold-start delays.

This is a portfolio monitoring platform using simulated telemetry, not a production-grade monitoring service.

## Author

Jagadeesha G H

B.Tech CSE - Data Science
Dayananda Sagar University

GitHub: https://github.com/jagadeeshahallalli

LinkedIn: https://www.linkedin.com/in/jagadeeshahallalli/

## Project Status

Developed, tested and cloud deployed.

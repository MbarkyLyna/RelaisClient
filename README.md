# RelaisClient
AI support agent for Docker Compose questions across web chat, email and Telegram, in one inbox.

## What it does
- Answers from the official Docker documentation, with source links
- Hands over to a human, with a summary, when the documentation does not settle the question, the case is urgent or the customer asks
- Tags each conversation with category, priority and sentiment

## Architecture
Channels -> Chatwoot (inbox, live chat, reports) -> FastAPI webhook -> LangGraph (retrieve, generate, decide) -> pgvector + Mistral via Ollama

## Evaluation
`python -m app.evaluate` runs real Stack Overflow questions, measures retrieval recall@5 against the documentation pages cited in accepted answers, and exports replies for human grading.

## Setup
Use Chatwoot's `docker-compose.production.yaml` with the included override. Set `POSTGRES_PASSWORD`, `BOT_TOKEN`, `USER_TOKEN` and `WEBHOOK_KEY` in `.env`.

## Data
Docker documentation (github.com/docker/docs) and Stack Overflow content (CC BY-SA).

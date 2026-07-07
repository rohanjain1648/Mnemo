# Proof of Alibaba Cloud

Mnemo's reasoning runs entirely on **Qwen**, served by **Alibaba Cloud Model
Studio (DashScope)**. This document is the map the judges asked for: the exact
code file that calls Alibaba Cloud, and how to prove the backend is running on
Alibaba Cloud.

## 1. The code that uses Alibaba Cloud services & APIs

**Primary proof file → [`backend/app/alibaba_cloud.py`](backend/app/alibaba_cloud.py)**

This is the single place the Alibaba Cloud client is constructed. It points the
OpenAI-compatible SDK at the DashScope endpoint:

```python
client = AsyncOpenAI(
    api_key=settings.dashscope_api_key,               # Alibaba Cloud Model Studio key
    base_url="https://dashscope-intl.aliyuncs.com/compatible-mode/v1",  # DashScope
)
```

Every agent-facing LLM call in the app goes through this client:
- **[`backend/app/qwen_llm.py`](backend/app/qwen_llm.py)** — memory extraction
  (`qwen-turbo`), supersession judgment, agent replies and Q&A (`qwen-plus`).

One scoped exception, made deliberately: Cognee's *internal* background
graph-enrichment (`cognify`) fires bursts of LLM calls, so its provider is
configurable via the `LLM_*` vars in `.env` — either Qwen on DashScope (the
default in `.env.example`) or offloaded to Groq's OpenAI-compatible endpoint
to preserve DashScope quota for the live agent loop. Everything the agent
itself reasons with — every extraction, judgment, reply, and answer a user
ever sees — runs on Qwen via Alibaba Cloud, unconditionally.

DashScope's OpenAI-compatible mode is the officially documented way to call Qwen:
<https://www.alibabacloud.com/help/en/model-studio/developer-reference/compatibility-of-openai-with-dashscope>

## 2. Configuration

Set these in `backend/.env` (see `.env.example`):

```
DASHSCOPE_API_KEY=sk-...                 # from Alibaba Cloud Model Studio
DASHSCOPE_BASE_URL=https://dashscope-intl.aliyuncs.com/compatible-mode/v1
DASHSCOPE_REGION=ap-southeast-1
QWEN_MODEL=qwen-plus
QWEN_FAST_MODEL=qwen-turbo
```

- **International key** → `dashscope-intl.aliyuncs.com` (Singapore, `ap-southeast-1`)
- **Mainland China key** → `dashscope.aliyuncs.com` (Beijing, `cn-beijing`)

Get a key: <https://www.alibabacloud.com/help/en/model-studio/get-api-key>

The `/healthz` endpoint echoes the live Alibaba Cloud configuration so you can
confirm it at runtime:

```json
{ "ok": true, "qwen": true,
  "alibaba_cloud": {
    "provider": "Alibaba Cloud Model Studio (DashScope)",
    "region": "ap-southeast-1",
    "base_url": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
    "reasoning_model": "qwen-plus", "fast_model": "qwen-turbo",
    "configured": true } }
```

## 3. Running the backend ON Alibaba Cloud

Deploy the FastAPI backend to an **Alibaba Cloud ECS** instance (or Function
Compute / Serverless App Engine). Quickest path with ECS:

```bash
# On an Alibaba Cloud ECS instance (Ubuntu):
git clone <your-repo-url> mnemo && cd mnemo/backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # add DASHSCOPE_API_KEY
# build the frontend once (Node 18+):
cd ../frontend && npm install && npm run build && cd ../backend
python run.py                 # serves API + UI on :8000
```

Or with Docker (see [`Dockerfile`](Dockerfile)):

```bash
docker build -t mnemo .
docker run -p 8000:8000 --env-file backend/.env mnemo
```

### For the "proof of deployment" recording

Record a short clip that shows, on the Alibaba Cloud console / ECS instance:
1. The ECS instance details page (region + public IP) in the Alibaba Cloud console.
2. A terminal on that instance running `python run.py` (or `docker run`).
3. `curl http://localhost:8000/healthz` returning `"qwen": true` and the
   `alibaba_cloud` block above.
4. The app answering a message in the browser at the instance's public IP.

That demonstrates the backend process is running on Alibaba Cloud **and** that
its inference calls hit Alibaba Cloud Model Studio.

## 4. Optional: Alibaba Cloud OSS for memory snapshots

Cognee stores memory locally by default. To persist across ECS restarts you can
sync the Cognee data directory to **Alibaba Cloud OSS** (Object Storage
Service) with `ossutil` on a cron — a natural place to extend the Alibaba Cloud
footprint, noted here as a follow-up rather than a shipped feature.

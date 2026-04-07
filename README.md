# ArtStudy AI — Telegram Bot

> An intelligent study assistant for **art students** powered by **AWS Bedrock (Claude)**, **LangChain**, and integrated into **Telegram**.  
> The agent *thinks before it answers* — it searches the internet for current tutorials and documentation so responses are always accurate and up-to-date.

---

## Architecture

```
Student (Telegram)
        │
        ▼
┌───────────────────────┐
│  python-telegram-bot  │  Long-polling / async handlers
└──────────┬────────────┘
           │
           ▼
┌───────────────────────┐
│   ArtStudyAgent       │  LangChain AgentExecutor
│   (agent/agent.py)    │  + per-user ChatMessageHistory
└──────────┬────────────┘
           │  tool calls
    ┌──────┴───────────────────────────┐
    │                                  │
    ▼                                  ▼
┌──────────────┐              ┌─────────────────────┐
│  AWS Bedrock │              │  Search Tools        │
│  Claude 3.5  │              │  ─ Tavily / DDG      │
│  Sonnet      │              │  ─ Wikipedia         │
└──────────────┘              │  ─ Art tutorials     │
                              │  ─ ArtSteps search   │
                              │  ─ Art history       │
                              └─────────────────────┘
```

### Deep-Thinking Protocol
The agent follows a 5-step reasoning loop before every reply:

1. **Understand** — Restate the question internally  
2. **Plan** — Decide which tools are needed  
3. **Search** — Execute tools to gather current information  
4. **Synthesise** — Combine results into a coherent answer  
5. **Respond** — Deliver a structured, student-friendly reply  

---

## Features

| Feature | Details |
|---|---|
| 🧠 Deep reasoning | ReAct chain-of-thought with Claude 3.5 Sonnet |
| 🔍 Live search | Tavily (preferred) or DuckDuckGo fallback |
| 📖 Wikipedia | Art history & encyclopedic facts |
| 🖼 ArtSteps help | Platform-specific search for artsteps.com |
| 🎨 Art tutorials | Step-by-step guides searched on demand |
| 💬 Per-user memory | Each Telegram chat has isolated history |
| 🔒 No hardcoded secrets | All credentials via environment variables |
| 🐳 Docker-ready | Single-command deployment |

---

## Prerequisites

| Tool | Min version |
|---|---|
| Python | 3.11 |
| AWS account | IAM user or role with `AmazonBedrockFullAccess` |
| Telegram Bot Token | Create via [@BotFather](https://t.me/BotFather) |
| Tavily API key *(optional)* | [tavily.com](https://tavily.com) — free tier available |

### Enable Bedrock model access
1. Open the [AWS Console → Amazon Bedrock → Model access](https://console.aws.amazon.com/bedrock/home#/modelaccess)
2. Request access to **Claude 3.5 Sonnet** (Anthropic)
3. Wait for approval (usually instant for non-gated models)

---

## Quick Start

### 1 — Clone and install

```bash
git clone <your-repo-url>
cd artSteps
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

### 2 — Configure

```bash
cp .env.example .env
# Open .env in your editor and fill in all values
```

Required values in `.env`:

```env
AWS_REGION=us-east-1
AWS_ACCESS_KEY_ID=AKIA...
AWS_SECRET_ACCESS_KEY=...
BEDROCK_MODEL_ID=anthropic.claude-3-5-sonnet-20241022-v2:0

TELEGRAM_BOT_TOKEN=123456:ABC-DEF...

TAVILY_API_KEY=tvly-...   # optional but recommended
```

### 3 — Run

```bash
python main.py
```

You should see:
```
ArtStudy AI — Telegram Bot
Bedrock model : anthropic.claude-3-5-sonnet-20241022-v2:0
AWS region    : us-east-1
🚀 ArtStudy Bot is running — press Ctrl+C to stop.
```

Open Telegram, find your bot, and send `/start`.

---

## Docker Deployment

```bash
# Build image
docker build -t artstudy-bot .

# Run with env file
docker compose up -d

# View logs
docker compose logs -f
```

---

## Bot Commands

| Command | Description |
|---|---|
| `/start` | Welcome message and feature overview |
| `/help` | Example questions and usage tips |
| `/clear` | Clear your conversation history |
| `/about` | Technology stack information |

---

## Example Conversations

**ArtSteps platform help**
```
You: How do I upload a 3-D object to my ArtSteps exhibition?
Bot: 🤔 Thinking deeply…
     [searches artsteps.com tutorials]
     ## Uploading 3-D Objects to ArtSteps
     1. Open your exhibition editor and click **Add Artwork**
     2. Select the **3-D Object** tab…
```

**Art technique tutorial**
```
You: Teach me wet-on-wet watercolour technique step by step
Bot: [searches for tutorials]
     ## Wet-on-Wet Watercolour — Step-by-Step Guide
     ### What you need
     • Cold-press watercolour paper (300g recommended)…
```

**Art history**
```
You: What is the difference between Impressionism and Post-Impressionism?
Bot: [queries Wikipedia + web search]
     ## Impressionism vs Post-Impressionism
     | Aspect | Impressionism | Post-Impressionism |
     |---|---|---|
     | Period | 1860s–1880s | 1880s–1900s |…
```

---

## Project Structure

```
artSteps/
├── main.py                  # Entry point
├── config.py                # Settings & validation
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── .env.example             # Template — copy to .env
├── .gitignore
│
├── agent/
│   ├── __init__.py
│   ├── agent.py             # ArtStudyAgent — LangChain + Bedrock
│   └── tools.py             # All search & research tools
│
└── bot/
    ├── __init__.py
    ├── bot.py               # Telegram Application setup
    └── handlers.py          # Command & message handlers
```

---

## Configuration Reference

| Variable | Default | Description |
|---|---|---|
| `AWS_REGION` | `us-east-1` | Bedrock region |
| `AWS_ACCESS_KEY_ID` | — | AWS credential |
| `AWS_SECRET_ACCESS_KEY` | — | AWS credential |
| `AWS_SESSION_TOKEN` | — | For assumed roles only |
| `BEDROCK_MODEL_ID` | `claude-3-5-sonnet-…` | Any Bedrock model ID |
| `TELEGRAM_BOT_TOKEN` | — | From @BotFather |
| `TAVILY_API_KEY` | — | Search API (falls back to DuckDuckGo) |
| `MAX_ITERATIONS` | `6` | Max tool-call rounds per question |
| `MODEL_TEMPERATURE` | `0.7` | LLM creativity (0.0–1.0) |
| `MAX_TOKENS` | `4096` | Max output tokens per response |
| `MAX_HISTORY_MESSAGES` | `20` | Conversation window per user |
| `LOG_LEVEL` | `INFO` | `DEBUG` / `INFO` / `WARNING` / `ERROR` |

---

## Security Notes

- Credentials are loaded **only** from environment variables / `.env` file — never hardcoded.
- `.env` is listed in `.gitignore` — never commit it.
- The Docker container runs as a **non-root user**.
- User inputs are passed directly to the LangChain agent; no shell commands are executed.

---

## License

MIT

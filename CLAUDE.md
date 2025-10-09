# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Slack chatbot integrating Ollama LLM models via LangChain pipeline. Built with Slack Bolt for Python, allowing natural language conversations in designated Slack channels.

## Tech Stack

- **Language**: Python 3.11+
- **Package Manager**: uv (ultrafast Python package manager)
- **Framework**: Slack SDK for Python (Socket Mode)
- **LLM Integration**: LangChain + LangGraph + langchain-ollama
- **Ollama API**: http://localhost:11434

## Core Architecture

```
Slack Channel → Slack Event API (Socket Mode)
  → Slack SDK App (Python)
  → LangChain/LangGraph Pipeline
  → Ollama API (localhost:11434)
  → Ollama Models (gemma3, llama2, etc.)
```

### Key Components

1. **config.py**: Pydantic Settings-based configuration with environment variables
2. **chains/ollama_chain.py**: LangChain LCEL pipeline with ChatOllama integration
3. **handlers/message.py**: Message event handler with channel filtering
4. **handlers/commands.py**: Slash command handler for `/model` selection
5. **main.py**: Socket Mode client initialization and event routing

## Project Structure

```
src/
├── main.py              # Application entry point
├── config.py            # Pydantic Settings configuration
├── chains/
│   └── ollama_chain.py  # LangChain pipeline
├── handlers/
│   ├── message.py       # Message event handler
│   └── commands.py      # Slash command handler
└── utils/
    └── ollama.py        # Ollama API utilities
logs/
└── app.log
```

## Development Commands

### Setup
```bash
# Install uv package manager
curl -LsSf https://astral.sh/uv/install.sh | sh

# Install dependencies
uv sync

# Install dev dependencies
uv sync --dev

# Create logs directory
mkdir -p logs

# Configure environment
cp .env.example .env
# Then edit .env with Slack tokens and settings
```

### Running
```bash
# Run the chatbot
uv run ollama-chatbot

# Or run directly
uv run python src/main.py

# Run in background (development)
nohup uv run ollama-chatbot > logs/stdout.log 2>&1 &
```

### Ollama Setup
```bash
# Install Ollama
brew install ollama

# Start Ollama service
ollama serve

# Pull models
ollama pull gemma3:4b
ollama pull llama2
ollama pull mistral

# List installed models
ollama list

# Check Ollama API
curl http://localhost:11434/api/tags
```

### Testing
```bash
# Run tests (when implemented)
uv run pytest

# Run tests with verbose output
uv run pytest -v

# Format code
uv run black src/

# Lint code
uv run ruff check src/
```

## Key Implementation Details

### LangChain Pipeline (LCEL - Recommended)

The chatbot uses LangChain Expression Language (LCEL) for composable chains:

```python
chain = (
    {"question": RunnablePassthrough()}
    | prompt
    | llm
    | StrOutputParser()
)
```

### Environment Variables

Required in `.env`:
- `SLACK_BOT_TOKEN`: Bot user OAuth token (xoxb-*)
- `SLACK_APP_TOKEN`: App-level token for Socket Mode (xapp-*)
- `SLACK_CHANNEL_ID`: Primary channel ID (C0XXXXXXXXX)
- `OLLAMA_MODEL`: Default model (e.g., gemma3:4b)
- `OLLAMA_HOST`: Ollama API endpoint (http://localhost:11434)

Optional:
- `SLACK_CHANNELS`: Comma-separated additional channel IDs
- `LOG_LEVEL`: Logging level (INFO, DEBUG, etc.)
- `LOG_FILE`: Log file path (default: logs/app.log)

### Slack Bot Permissions

Required OAuth scopes:
- `channels:history` - Read channel messages
- `channels:read` - View channel info
- `chat:write` - Send messages
- `commands` - Use slash commands
- `app_mentions:read` - Read mentions (optional)

### Event Handling

The bot uses Socket Mode (WebSocket connection) rather than HTTP webhooks:
- Eliminates need for public URL/ngrok
- Real-time bidirectional communication
- Automatic reconnection handling

### Message Flow

1. Message received in monitored channel
2. Bot ignores own messages (prevents loops)
3. Channel ID validation
4. Sends "thinking" message
5. Invokes LangChain pipeline with user text
6. Updates "thinking" message with response
7. Error handling for Ollama connection issues

### Model Switching

`/model` slash command allows runtime model switching:
1. Fetches installed models from Ollama API
2. Presents Block Kit UI with static select menu
3. User selection updates OllamaChain instance
4. Confirmation message shows new model

## Deployment (macOS)

### launchd Service

Service runs automatically on system startup using launchd:

```bash
# Load service
launchctl load ~/Library/LaunchAgents/com.user.ollama-slack-chatbot.plist

# Start/stop service
launchctl start com.user.ollama-slack-chatbot
launchctl stop com.user.ollama-slack-chatbot

# Check status
launchctl list | grep ollama-slack-chatbot
```

See PRD.md section 7.3 for complete plist configuration.

## Error Handling

Key error scenarios:
- **Ollama connection failure**: Check if `ollama serve` is running
- **Model not found**: Install model with `ollama pull <model-name>`
- **Slack token errors**: Verify tokens in `.env` and bot permissions
- **Timeout errors**: Increase timeout in ChatOllama configuration

All errors are logged to `logs/app.log` with appropriate user-facing messages in Slack.

## Development Notes

- **Socket Mode**: Requires `SLACK_APP_TOKEN` (xapp-*), not just bot token
- **Channel IDs**: Use Slack workspace URLs or API to find channel IDs (format: C0XXXXXXXXX)
- **Model persistence**: Currently in-memory; restarts reset to default model from `.env`
- **Message threading**: Not implemented in base version; all responses are top-level
- **Conversation memory**: Basic version uses stateless chains; see PRD section 4.3 for ConversationChain implementation

## Future Enhancements (from PRD Phase 9)

- Conversation memory (ConversationBufferMemory)
- Streaming responses for long outputs
- Thread-based conversation support
- RAG integration for document retrieval
- LangGraph workflows for complex interactions
- Per-user model preferences

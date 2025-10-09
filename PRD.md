# Ollama Slack Chatbot - 기술 요구사항 명세서 (PRD)

## 1. 프로젝트 개요

Slack Bolt for Python을 활용하여 Ollama LLM 모델과 통합된 대화형 챗봇 애플리케이션을 개발합니다. LangChain 파이프라인을 통해 프롬프트 관리, 메모리, 체인 구성을 효율적으로 처리하며, 사용자는 지정된 Slack 채널에서 자연어로 질문하고 응답을 받을 수 있습니다.

## 2. 기술 스택

### 2.1 개발 환경
- **언어**: Python 3.11+
- **패키지 매니저**: uv (초고속 Python 패키지 및 프로젝트 관리자)
- **프레임워크**: Slack SDK for Python
- **LLM 오케스트레이션**: LangChain + LangGraph

### 2.2 주요 의존성
```toml
[project]
dependencies = [
    "slack-sdk>=3.27.0",
    "python-dotenv>=1.0.0",
    "pydantic>=2.0.0",
    "pydantic-settings>=2.0.0",
    # LangChain ecosystem
    "langchain>=0.1.0",
    "langchain-community>=0.0.20",
    "langchain-ollama>=0.1.0",
    "langgraph>=0.0.20",
]
```

### 2.3 LLM 엔진
- **Ollama**: 로컬 LLM 실행 환경
- **LangChain Ollama Integration**: `langchain_ollama.ChatOllama`
- **API 엔드포인트**: `http://localhost:11434` (기본)

## 3. 시스템 아키텍처

```
[Slack Workspace]
       ↓
[ollama-chatbot 채널]
       ↓
[Slack Event API / Socket Mode]
       ↓
[Slack SDK App (Python)]
       ↓
[LangChain/LangGraph Pipeline]
       ├─ PromptTemplate
       ├─ ChatOllama (langchain-ollama)
       ├─ ConversationBufferMemory (선택)
       └─ OutputParser
       ↓
[Ollama API (localhost:11434)]
       ↓
[Ollama Models (gemma3, llama2, etc.)]
```

## 4. 기능 요구사항

### 4.1 채널 메시지 처리
**요구사항**: `ollama-chatbot` 채널에서 전송된 모든 메시지를 수신하고 LangChain 파이프라인을 통해 응답 생성

**기술 사양**:
- Slack Events API의 `message` 이벤트 구독
- 채널 ID 검증 로직 구현
- 봇 자신의 메시지는 무시 (무한 루프 방지)
- LangChain ConversationChain 또는 LLMChain 활용

**LangChain 파이프라인 구성**:
```python
from langchain_community.llms import Ollama
from langchain.chains import LLMChain
from langchain.prompts import PromptTemplate

# Ollama LLM 초기화
llm = Ollama(
    model="llama2",
    base_url="http://localhost:11434"
)

# 프롬프트 템플릿
template = """당신은 도움이 되는 AI 어시스턴트입니다.
사용자 질문에 친절하고 정확하게 답변해주세요.

질문: {question}

답변:"""

prompt = PromptTemplate(
    template=template,
    input_variables=["question"]
)

# LLM 체인 생성
chain = LLMChain(llm=llm, prompt=prompt)
```

**API 플로우**:
1. `@app.message()` 데코레이터로 이벤트 리스너 등록
2. 채널 ID 확인: `message['channel'] == OLLAMA_CHANNEL_ID`
3. 메시지 텍스트 추출 및 전처리
4. LangChain 파이프라인 실행: `chain.invoke({"question": text})`
5. 응답을 Slack 메시지로 전송: `say(response)`

### 4.2 모델 선택 커스텀 명령어

**요구사항**: `/model` 슬래시 커맨드로 사용 가능한 Ollama 모델 목록 표시 및 선택

**기술 사양**:
- Slack Slash Command 등록: `/model`
- Ollama 모델 목록 조회: `httpx.get("http://localhost:11434/api/tags")`
- Interactive Components (Static Select Menu)
- 선택된 모델을 메모리 또는 파일 기반 저장소에 저장
- LangChain Ollama 인스턴스 동적 재생성

**구현 예시**:
```python
@app.command("/model")
def handle_model_command(ack, command, client):
    ack()
    
    # Ollama에서 설치된 모델 목록 가져오기
    models = get_ollama_models()
    
    # Block Kit으로 선택 UI 구성
    blocks = [
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": "사용할 Ollama 모델을 선택하세요:"
            },
            "accessory": {
                "type": "static_select",
                "action_id": "model_select",
                "options": [
                    {
                        "text": {"type": "plain_text", "text": model["name"]},
                        "value": model["name"]
                    }
                    for model in models
                ]
            }
        }
    ]
    
    client.chat_postMessage(
        channel=command["channel_id"],
        blocks=blocks
    )

@app.action("model_select")
def handle_model_selection(ack, body, action):
    ack()
    selected_model = action["selected_option"]["value"]
    
    # 전역 LLM 인스턴스 업데이트
    update_llm_model(selected_model)
    
    # 확인 메시지
    client.chat_postMessage(
        channel=body["channel"]["id"],
        text=f"✅ 모델이 `{selected_model}`(으)로 변경되었습니다."
    )
```

### 4.3 LangChain 대화 파이프라인

**파이프라인 옵션**:

#### 옵션 1: 기본 LLMChain (메모리 없음)
```python
from langchain_ollama import ChatOllama
from langchain.chains import LLMChain
from langchain.prompts import ChatPromptTemplate

llm = ChatOllama(
    model="gemma3:12b",
    base_url="http://localhost:11434"
)

prompt = ChatPromptTemplate.from_messages([
    ("system", "당신은 도움이 되는 AI 어시스턴트입니다."),
    ("human", "{question}")
])

chain = prompt | llm
response = chain.invoke({"question": user_message})
```

#### 옵션 2: ConversationChain (대화 메모리 포함)
```python
from langchain.chains import ConversationChain
from langchain.memory import ConversationBufferMemory

memory = ConversationBufferMemory()
conversation = ConversationChain(
    llm=llm,
    memory=memory,
    verbose=True
)

response = conversation.predict(input=user_message)
```

#### 옵션 3: LCEL (LangChain Expression Language) - 권장
```python
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough

chain = (
    {"question": RunnablePassthrough()}
    | prompt
    | llm
    | StrOutputParser()
)

response = chain.invoke(user_message)
```

#### 옵션 4: LangGraph (고급 상태 관리)
```python
from langgraph.graph import StateGraph, END
from typing import TypedDict

class AgentState(TypedDict):
    messages: list
    current_model: str

def process_message(state: AgentState):
    # LLM 호출 로직
    return state

graph = StateGraph(AgentState)
graph.add_node("process", process_message)
graph.add_edge("process", END)
app = graph.compile()
```

## 5. 프로젝트 구조 및 환경 설정

### 5.1 uv 프로젝트 초기화
```bash
# uv 설치 (Mac)
curl -LsSf https://astral.sh/uv/install.sh | sh

# 프로젝트 생성
uv init ollama-slack-chatbot
cd ollama-slack-chatbot

# 의존성 추가
uv add slack-sdk python-dotenv pydantic pydantic-settings
uv add langchain langchain-community langchain-ollama langgraph
uv add --dev pytest pytest-asyncio black ruff
```

### 5.2 프로젝트 디렉토리 구조
```
ollama-slack-chatbot/
├── .env
├── .gitignore
├── pyproject.toml
├── README.md
├── src/
│   ├── __init__.py
│   ├── main.py             # 애플리케이션 엔트리포인트
│   ├── config.py           # Pydantic Settings 기반 설정
│   ├── chains/
│   │   ├── __init__.py
│   │   └── ollama_chain.py # LangChain 파이프라인
│   ├── handlers/
│   │   ├── __init__.py
│   │   ├── message.py      # 메시지 이벤트 핸들러
│   │   └── commands.py     # 슬래시 커맨드 핸들러
│   └── utils/
│       ├── __init__.py
│       └── ollama.py       # Ollama API 유틸리티
└── logs/
    └── app.log
```

### 5.3 환경 설정 (.env)
```properties
# Slack Configuration
SLACK_BOT_TOKEN=xoxb-your-bot-token
SLACK_APP_TOKEN=xapp-your-app-token

# Ollama Configuration
OLLAMA_MODEL=gemma3:12b
OLLAMA_HOST=http://localhost:11434

# Channel Configuration
# Specific channel ID for ollama-chatbot
SLACK_CHANNEL_ID=C0XXXXXXXXX

# Optional: Monitor multiple channels (comma-separated IDs)
# Leave empty to monitor only SLACK_CHANNEL_ID
SLACK_CHANNELS=

# Logging Configuration
LOG_LEVEL=INFO
LOG_FILE=logs/app.log
```

### 5.4 pyproject.toml
```toml
[project]
name = "ollama-slack-chatbot"
version = "1.0.0"
description = "Ollama Slack Chatbot - AI-powered chatbot using Ollama LLM via LangChain"
authors = [
    {name = "Your Name", email = "your.email@example.com"}
]
requires-python = ">=3.11"
readme = "README.md"
license = {text = "MIT"}

dependencies = [
    "slack-sdk>=3.27.0",
    "python-dotenv>=1.0.0",
    "pydantic>=2.0.0",
    "pydantic-settings>=2.0.0",
    # LangChain ecosystem
    "langchain>=0.1.0",
    "langchain-community>=0.0.20",
    "langchain-ollama>=0.1.0",
    "langgraph>=0.0.20",
]

[project.optional-dependencies]
dev = [
    "pytest>=7.0.0",
    "pytest-asyncio>=0.21.0",
    "black>=23.0.0",
    "ruff>=0.1.0",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src"]

[tool.black]
line-length = 100
target-version = ["py311"]

[tool.ruff]
line-length = 100
target-version = "py311"

[project.scripts]
ollama-chatbot = "src.main:main"
```

## 6. 보안 요구사항

### 6.1 인증 및 권한
- Slack 요청 서명 검증 (자동 처리: slack-sdk)
- Bot Token 권한 범위:
  - `channels:history` - 채널 메시지 읽기
  - `channels:read` - 채널 정보 조회
  - `chat:write` - 메시지 전송
  - `commands` - 슬래시 커맨드 사용
  - `app_mentions:read` - 앱 멘션 읽기 (선택)

### 6.2 환경 변수 관리
- `.env` 파일을 `.gitignore`에 추가
- `pydantic-settings`로 타입 안전한 환경 변수 로드
- 민감 정보 하드코딩 금지
- 프로덕션 환경에서는 시스템 환경 변수 사용

**config.py (Pydantic Settings 기반)**:
```python
from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path


class Settings(BaseSettings):
    """Application settings using Pydantic"""
    
    # Slack Configuration
    slack_bot_token: str
    slack_app_token: str
    slack_channel_id: str
    slack_channels: str = ""
    
    # Ollama Configuration
    ollama_model: str = "gemma3:12b"
    ollama_host: str = "http://localhost:11434"
    
    # Logging Configuration
    log_level: str = "INFO"
    log_file: str = "logs/app.log"
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )
    
    def get_monitored_channels(self) -> list[str]:
        """Get list of channels to monitor"""
        channels = [self.slack_channel_id]
        if self.slack_channels:
            channels.extend([c.strip() for c in self.slack_channels.split(",")])
        return list(set(channels))  # Remove duplicates


# Singleton instance
settings = Settings()
```

## 7. 배포 환경

### 7.1 호스팅 플랫폼
- **서버**: Mac Mini (로컬 환경)
- **OS**: macOS
- **Python**: 3.11+ (uv 자동 관리)
- **네트워크**: Slack API 접근 가능한 인터넷 연결 필요

### 7.2 배포 준비
```bash
# 1. Ollama 설치 및 실행
brew install ollama
ollama serve

# 2. 모델 다운로드
ollama pull gemma3:12b
ollama pull llama2      # 추가 모델 (선택)
ollama pull mistral     # 추가 모델 (선택)

# 3. uv 프로젝트 설정
uv sync

# 4. 환경 변수 설정
cp .env.example .env
# .env 파일 편집

# 5. 로그 디렉토리 생성
mkdir -p logs

# 6. 앱 실행 (엔트리포인트 사용)
uv run ollama-chatbot

# 또는 직접 실행
uv run python src/main.py
```

### 7.3 프로세스 관리

#### macOS launchd 서비스
**~/Library/LaunchAgents/com.user.ollama-slack-chatbot.plist**:
```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.user.ollama-slack-chatbot</string>
    <key>ProgramArguments</key>
    <array>
        <string>/Users/username/.local/bin/uv</string>
        <string>run</string>
        <string>ollama-chatbot</string>
    </array>
    <key>WorkingDirectory</key>
    <string>/Users/username/ollama-slack-chatbot</string>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>/Users/username/ollama-slack-chatbot/logs/stdout.log</string>
    <key>StandardErrorPath</key>
    <string>/Users/username/ollama-slack-chatbot/logs/stderr.log</string>
    <key>EnvironmentVariables</key>
    <dict>
        <key>PATH</key>
        <string>/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:/Users/username/.local/bin</string>
    </dict>
</dict>
</plist>
```

**서비스 관리 명령어**:
```bash
# 서비스 로드
launchctl load ~/Library/LaunchAgents/com.user.ollama-slack-chatbot.plist

# 서비스 시작
launchctl start com.user.ollama-slack-chatbot

# 서비스 중지
launchctl stop com.user.ollama-slack-chatbot

# 서비스 언로드
launchctl unload ~/Library/LaunchAgents/com.user.ollama-slack-chatbot.plist

# 서비스 상태 확인
launchctl list | grep ollama-slack-chatbot
```

#### 간단한 실행 (개발용)
```bash
# 백그라운드 실행
nohup uv run ollama-chatbot > logs/stdout.log 2>&1 &

# 실행 확인
ps aux | grep ollama-chatbot

# 종료
pkill -f ollama-chatbot
```

## 8. 성능 요구사항

### 8.1 응답 시간
- Slack 이벤트 수신 후 3초 이내 ACK 응답 (`ack()` 호출)
- LangChain 파이프라인 실행은 비동기 처리
- Ollama 응답 타임아웃: 60초
- 긴 응답 시 "생각 중..." 메시지 표시 고려

### 8.2 동시성
- Socket Mode 사용으로 웹소켓 기반 실시간 연결
- 비동기 처리 (`async`/`await`) 권장
- 동시 다중 요청 처리 가능

### 8.3 LangChain 최적화
- 프롬프트 캐싱 활용
- 필요시 스트리밍 응답 구현
- 메모리 사용량 모니터링 (ConversationBufferMemory)

## 9. 에러 처리

### 9.1 예외 상황
- Ollama 서비스 미실행 또는 연결 실패
- 선택된 모델 미설치
- LangChain 파이프라인 실행 오류
- Slack API Rate Limit
- 네트워크 타임아웃

### 9.2 에러 처리 구현
```python
import logging
from slack_bolt import App
from langchain_community.llms import Ollama

logger = logging.getLogger(__name__)

@app.message()
def handle_message(message, say):
    try:
        # LangChain 실행
        response = chain.invoke({"question": message["text"]})
        say(response["text"])
        
    except ConnectionError:
        logger.error("Ollama 서버 연결 실패")
        say("❌ Ollama 서버에 연결할 수 없습니다. 서버 상태를 확인해주세요.")
        
    except TimeoutError:
        logger.error("Ollama 응답 타임아웃")
        say("⏱️ 응답 시간이 초과되었습니다. 다시 시도해주세요.")
        
    except Exception as e:
        logger.exception(f"메시지 처리 중 오류: {e}")
        say(f"❌ 오류가 발생했습니다: {str(e)}")
```

### 9.3 로깅 설정
```python
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/app.log'),
        logging.StreamHandler()
    ]
)
```

## 10. 개발 단계

### Phase 1: 환경 설정 및 기본 구조
- [ ] uv 설치: `curl -LsSf https://astral.sh/uv/install.sh | sh`
- [ ] 프로젝트 초기화: `uv init ollama-slack-chatbot`
- [ ] 의존성 설치: slack-sdk, pydantic-settings, langchain, langchain-ollama
- [ ] `.env.example` 및 `.env` 파일 생성
- [ ] `.gitignore` 파일 생성
- [ ] 디렉토리 구조 생성: `src/`, `logs/`

### Phase 2: 설정 및 유틸리티
- [ ] `config.py`: Pydantic Settings 기반 설정 클래스 구현
- [ ] `utils/ollama.py`: Ollama API 유틸리티 함수 (선택 사항)
- [ ] 로깅 설정

### Phase 3: LangChain 파이프라인 구축
- [ ] `chains/ollama_chain.py`: ChatOllama 초기화
- [ ] LCEL 기반 체인 구성
- [ ] 프롬프트 템플릿 설계
- [ ] 로컬 테스트 (Ollama 연동 확인)

### Phase 4: Slack 통합
- [ ] Slack App 생성 및 권한 설정
- [ ] Socket Mode 활성화
- [ ] 토큰 발급 (Bot Token, App Token)
- [ ] `ollama-chatbot` 채널 생성

### Phase 5: 핸들러 구현
- [ ] `handlers/message.py`: 메시지 이벤트 핸들러
- [ ] 채널 필터링 로직
- [ ] LangChain 파이프라인 호출
- [ ] 에러 처리

### Phase 6: 모델 선택 기능
- [ ] `/model` 슬래시 커맨드 등록 (Slack App 설정)
- [ ] `handlers/commands.py`: 커맨드 핸들러 구현
- [ ] Ollama 모델 목록 조회
- [ ] Block Kit UI 구성
- [ ] Interactive Action 처리
- [ ] 동적 모델 변경

### Phase 7: 메인 애플리케이션
- [ ] `main.py`: Socket Mode 클라이언트 초기화
- [ ] 이벤트 라우팅 구현
- [ ] 엔트리포인트 설정 (pyproject.toml)
- [ ] 통합 테스트

### Phase 8: 배포 및 운영
- [ ] Mac Mini 환경 확인
- [ ] Ollama 서비스 실행 확인
- [ ] launchd 서비스 파일 작성
- [ ] 서비스 등록 및 자동 시작 설정
- [ ] 로그 모니터링 설정
- [ ] 에러 알림 설정 (선택 사항)

### Phase 9: 선택적 개선 사항
- [ ] 대화 메모리 기능 (ConversationBufferMemory)
- [ ] 스트리밍 응답 구현
- [ ] 스레드 기반 대화 지원
- [ ] RAG (검색 증강 생성) 통합
- [ ] LangGraph 기반 복잡한 워크플로우
- [ ] 다국어 지원
- [ ] 사용자별 설정 관리

## 11. 핵심 코드 예시

### 11.1 메인 애플리케이션 (main.py)
```python
import logging
from pathlib import Path
from slack_sdk import WebClient
from slack_sdk.socket_mode import SocketModeClient
from slack_sdk.socket_mode.request import SocketModeRequest
from slack_sdk.socket_mode.response import SocketModeResponse

from config import settings
from chains.ollama_chain import OllamaChain
from handlers.message import MessageHandler
from handlers.commands import CommandHandler

# 로깅 설정
log_file = Path(settings.log_file)
log_file.parent.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper()),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class OllamaSlackBot:
    def __init__(self):
        self.web_client = WebClient(token=settings.slack_bot_token)
        self.socket_client = SocketModeClient(
            app_token=settings.slack_app_token,
            web_client=self.web_client
        )
        
        # LangChain 파이프라인 초기화
        self.ollama_chain = OllamaChain()
        
        # 핸들러 초기화
        self.message_handler = MessageHandler(self.web_client, self.ollama_chain)
        self.command_handler = CommandHandler(self.web_client, self.ollama_chain)
        
        # 이벤트 리스너 등록
        self._register_listeners()
    
    def _register_listeners(self):
        """Socket Mode 이벤트 리스너 등록"""
        self.socket_client.socket_mode_request_listeners.append(self._handle_socket_event)
    
    def _handle_socket_event(self, client: SocketModeClient, req: SocketModeRequest):
        """Socket Mode 이벤트 처리"""
        # ACK 응답
        response = SocketModeResponse(envelope_id=req.envelope_id)
        client.send_socket_mode_response(response)
        
        # 이벤트 타입별 처리
        if req.type == "events_api":
            event = req.payload.get("event", {})
            event_type = event.get("type")
            
            if event_type == "message":
                self.message_handler.handle(event)
                
        elif req.type == "slash_commands":
            command = req.payload
            if command.get("command") == "/model":
                self.command_handler.handle_model_command(command)
        
        elif req.type == "interactive":
            payload = req.payload
            if payload.get("type") == "block_actions":
                for action in payload.get("actions", []):
                    if action.get("action_id") == "model_select":
                        self.command_handler.handle_model_selection(payload, action)
    
    def start(self):
        """봇 시작"""
        logger.info("🚀 Ollama Slack Chatbot is starting...")
        logger.info(f"📡 Monitoring channels: {settings.get_monitored_channels()}")
        logger.info(f"🤖 Using model: {settings.ollama_model}")
        self.socket_client.connect()
        logger.info("✅ Bot is running!")


def main():
    """애플리케이션 엔트리포인트"""
    try:
        bot = OllamaSlackBot()
        bot.start()
    except KeyboardInterrupt:
        logger.info("👋 Shutting down gracefully...")
    except Exception as e:
        logger.exception(f"❌ Fatal error: {e}")
        raise


if __name__ == "__main__":
    main()
```

### 11.2 LangChain 파이프라인 (chains/ollama_chain.py)
```python
from langchain_ollama import ChatOllama
from langchain.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough
import logging

from config import settings

logger = logging.getLogger(__name__)


class OllamaChain:
    """LangChain 기반 Ollama 대화 체인"""
    
    def __init__(self):
        self.model_name = settings.ollama_model
        self.base_url = settings.ollama_host
        self.llm = self._create_llm()
        self.chain = self._create_chain()
        logger.info(f"Initialized OllamaChain with model: {self.model_name}")
    
    def _create_llm(self) -> ChatOllama:
        """ChatOllama LLM 인스턴스 생성"""
        return ChatOllama(
            model=self.model_name,
            base_url=self.base_url,
            temperature=0.7,
        )
    
    def _create_chain(self):
        """LCEL 기반 체인 생성"""
        prompt = ChatPromptTemplate.from_messages([
            ("system", "당신은 친절하고 도움이 되는 AI 어시스턴트입니다. "
                      "사용자의 질문에 정확하고 명확하게 답변해주세요."),
            ("human", "{question}")
        ])
        
        # LCEL 체인
        chain = (
            {"question": RunnablePassthrough()}
            | prompt
            | self.llm
            | StrOutputParser()
        )
        
        return chain
    
    def invoke(self, question: str) -> str:
        """질문에 대한 응답 생성"""
        try:
            logger.info(f"Processing question: {question[:50]}...")
            response = self.chain.invoke(question)
            logger.info(f"Generated response: {response[:50]}...")
            return response
        except Exception as e:
            logger.error(f"Chain invocation failed: {e}")
            raise
    
    def update_model(self, model_name: str):
        """사용 모델 변경"""
        logger.info(f"Updating model from {self.model_name} to {model_name}")
        self.model_name = model_name
        self.llm = self._create_llm()
        self.chain = self._create_chain()
        logger.info("Model updated successfully")
    
    def get_current_model(self) -> str:
        """현재 사용 중인 모델 반환"""
        return self.model_name
```

### 11.3 메시지 핸들러 (handlers/message.py)
```python
import logging
from slack_sdk import WebClient

from config import settings

logger = logging.getLogger(__name__)


class MessageHandler:
    """Slack 메시지 이벤트 핸들러"""
    
    def __init__(self, web_client: WebClient, ollama_chain):
        self.client = web_client
        self.ollama_chain = ollama_chain
        self.monitored_channels = settings.get_monitored_channels()
    
    def handle(self, event: dict):
        """메시지 이벤트 처리"""
        # 봇 자신의 메시지 무시
        if event.get("bot_id") or event.get("subtype") == "bot_message":
            return
        
        channel = event.get("channel")
        
        # 지정된 채널만 처리
        if channel not in self.monitored_channels:
            return
        
        text = event.get("text", "").strip()
        if not text:
            return
        
        try:
            logger.info(f"Received message in channel {channel}: {text[:50]}")
            
            # "생각 중..." 메시지 전송 (선택 사항)
            thinking_msg = self.client.chat_postMessage(
                channel=channel,
                text="🤔 생각 중..."
            )
            
            # LangChain 파이프라인 실행
            response = self.ollama_chain.invoke(text)
            
            # "생각 중..." 메시지 업데이트
            self.client.chat_update(
                channel=channel,
                ts=thinking_msg["ts"],
                text=response
            )
            
            logger.info("Response sent successfully")
            
        except ConnectionError:
            logger.error("Ollama server connection failed")
            self.client.chat_postMessage(
                channel=channel,
                text="❌ Ollama 서버에 연결할 수 없습니다. 서버 상태를 확인해주세요."
            )
        
        except Exception as e:
            logger.exception(f"Error processing message: {e}")
            self.client.chat_postMessage(
                channel=channel,
                text=f"❌ 오류가 발생했습니다: {str(e)}"
            )
```

### 11.4 커맨드 핸들러 (handlers/commands.py)
```python
import logging
import httpx
from slack_sdk import WebClient

from config import settings

logger = logging.getLogger(__name__)


class CommandHandler:
    """Slack 슬래시 커맨드 핸들러"""
    
    def __init__(self, web_client: WebClient, ollama_chain):
        self.client = web_client
        self.ollama_chain = ollama_chain
    
    def _get_ollama_models(self) -> list[dict]:
        """Ollama에서 설치된 모델 목록 가져오기"""
        try:
            response = httpx.get(
                f"{settings.ollama_host}/api/tags",
                timeout=10
            )
            response.raise_for_status()
            data = response.json()
            return data.get("models", [])
        except Exception as e:
            logger.error(f"Failed to fetch models: {e}")
            return []
    
    def handle_model_command(self, command: dict):
        """/model 커맨드 처리"""
        channel_id = command.get("channel_id")
        
        models = self._get_ollama_models()
        
        if not models:
            self.client.chat_postMessage(
                channel=channel_id,
                text="❌ 설치된 모델을 찾을 수 없습니다. Ollama 서버를 확인해주세요."
            )
            return
        
        current_model = self.ollama_chain.get_current_model()
        
        options = [
            {
                "text": {
                    "type": "plain_text",
                    "text": f"{'✓ ' if model['name'] == current_model else ''}{model['name']}"
                },
                "value": model["name"]
            }
            for model in models
        ]
        
        blocks = [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*사용할 Ollama 모델을 선택하세요*\n현재 모델: `{current_model}`"
                },
                "accessory": {
                    "type": "static_select",
                    "action_id": "model_select",
                    "placeholder": {
                        "type": "plain_text",
                        "text": "모델 선택"
                    },
                    "options": options
                }
            }
        ]
        
        self.client.chat_postMessage(
            channel=channel_id,
            blocks=blocks,
            text="모델 선택"
        )
    
    def handle_model_selection(self, payload: dict, action: dict):
        """모델 선택 처리"""
        channel_id = payload["channel"]["id"]
        selected_model = action["selected_option"]["value"]
        
        try:
            # 모델 변경
            self.ollama_chain.update_model(selected_model)
            
            self.client.chat_postMessage(
                channel=channel_id,
                text=f"✅ 모델이 *{selected_model}*(으)로 변경되었습니다."
            )
            
            logger.info(f"Model changed to: {selected_model}")
            
        except Exception as e:
            logger.error(f"Model update failed: {e}")
            self.client.chat_postMessage(
                channel=channel_id,
                text=f"❌ 모델 변경 중 오류가 발생했습니다: {str(e)}"
            )
```

### 11.5 Ollama 유틸리티 (utils/ollama.py) - 선택 사항
```python
"""Ollama API 유틸리티 함수"""
import httpx
import logging
from typing import Optional

from config import settings

logger = logging.getLogger(__name__)


async def check_ollama_health() -> bool:
    """Ollama 서버 헬스 체크"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{settings.ollama_host}/api/tags", timeout=5)
            return response.status_code == 200
    except Exception as e:
        logger.error(f"Ollama health check failed: {e}")
        return False


def get_model_info(model_name: str) -> Optional[dict]:
    """특정 모델 정보 조회"""
    try:
        response = httpx.post(
            f"{settings.ollama_host}/api/show",
            json={"name": model_name},
            timeout=10
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        logger.error(f"Failed to get model info for {model_name}: {e}")
        return None


def list_models() -> list[dict]:
    """설치된 모든 모델 목록 조회"""
    try:
        response = httpx.get(
            f"{settings.ollama_host}/api/tags",
            timeout=10
        )
        response.raise_for_status()
        return response.json().get("models", [])
    except Exception as e:
        logger.error(f"Failed to list models: {e}")
        return []


def format_model_size(size_bytes: int) -> str:
    """모델 크기를 읽기 쉬운 형식으로 변환"""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024.0:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.1f} TB"
```

## 12. API 참조

### 12.1 Ollama API
- **Base URL**: `http://localhost:11434`
- **모델 목록 조회**: `GET /api/tags`
- **텍스트 생성**: `POST /api/generate`
- **모델 정보**: `POST /api/show`

### 12.2 LangChain 문서
- **Ollama Integration**: https://python.langchain.com/docs/integrations/llms/ollama
- **Chains**: https://python.langchain.com/docs/modules/chains
- **Prompts**: https://python.langchain.com/docs/modules/model_io/prompts

### 12.3 Slack API
- **Bolt for Python**: https://slack.dev/bolt-python/
- **Events API**: https://api.slack.com/apis/connections/events-api
- **Block Kit**: https://api.slack.com/block-kit
- **Slash Commands**: https://api.slack.com/interactivity/slash-commands

## 13. 테스트 체크리스트

- [ ] Ollama 서비스 정상 작동 확인: `ollama list`
- [ ] 필요한 모델 설치: `ollama pull gemma3:12b`
- [ ] Python 3.11+ 설치 확인
- [ ] uv 설치 및 프로젝트 초기화
- [ ] `.env` 파일 설정 (Slack 토큰 입력)
- [ ] Slack 앱 권한 설정 완료
- [ ] `ollama-chatbot` 채널 생성 및 봇 초대
- [ ] 로그 디렉토리 생성: `mkdir -p logs`
- [ ] 의존성 설치: `uv sync`
- [ ] 앱 실행: `uv run ollama-chatbot`
- [ ] 메시지 전송 시 응답 정상 수신
- [ ] `/model` 커맨드로 모델 목록 조회 가능
- [ ] 모델 변경 후 새로운 모델로 응답 생성 확인
- [ ] 에러 상황에서 적절한 메시지 표시
- [ ] 로그 파일 정상 생성 확인: `logs/app.log`

## 14. 추가 파일

### 14.1 .gitignore
```gitignore
# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
build/
develop-eggs/
dist/
downloads/
eggs/
.eggs/
lib/
lib64/
parts/
sdist/
var/
wheels/
*.egg-info/
.installed.cfg
*.egg

# Virtual Environment
.env
.venv
env/
venv/
ENV/
env.bak/
venv.bak/

# Logs
logs/
*.log

# IDE
.vscode/
.idea/
*.swp
*.swo
*~

# OS
.DS_Store
Thumbs.db

# uv
.python-version
uv.lock
```

### 14.2 README.md
```markdown
# Ollama Slack Chatbot

AI-powered Slack chatbot using Ollama LLM and LangChain pipeline.

## Features

- 💬 Chat with Ollama models in Slack
- 🔄 Switch between different models using `/model` command
- 🚀 Fast and efficient with LangChain pipeline
- 🔒 Secure configuration with environment variables

## Prerequisites

- Python 3.11+
- [uv](https://github.com/astral-sh/uv) package manager
- [Ollama](https://ollama.ai/) installed and running
- Slack workspace with bot permissions

## Installation

1. Install uv:
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

2. Install Ollama and pull models:
```bash
brew install ollama
ollama serve
ollama pull gemma3:12b
```

3. Clone and setup project:
```bash
git clone <repository-url>
cd ollama-slack-chatbot
uv sync
mkdir -p logs
```

4. Configure environment:
```bash
cp .env.example .env
# Edit .env with your Slack tokens
```

5. Run the bot:
```bash
uv run ollama-chatbot
```

## Configuration

See `.env` file for configuration options.

## Usage

1. Invite the bot to the `ollama-chatbot` channel
2. Send messages to chat with the AI
3. Use `/model` command to switch between models

## License

MIT
```

### 14.3 .env.example
```properties
# Slack Configuration
SLACK_BOT_TOKEN=xoxb-your-bot-token-here
SLACK_APP_TOKEN=xapp-your-app-token-here

# Ollama Configuration
OLLAMA_MODEL=gemma3:12b
OLLAMA_HOST=http://localhost:11434

# Channel Configuration
SLACK_CHANNEL_ID=C0XXXXXXXXX

# Optional: Monitor multiple channels (comma-separated IDs)
SLACK_CHANNELS=

# Logging Configuration
LOG_LEVEL=INFO
LOG_FILE=logs/app.log
```

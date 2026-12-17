"""
FastAPI Proxy 서버. 이 파일 하나가 서버 전부입니다. (Django 만 이 서버를 호출하고, GMS_KEY 는 여기서만 씁니다)

파일이 두 부분으로 나뉩니다.
  # 제공  — 그대로 사용합니다. 수정하지 않습니다.
  # TODO  — 요구사항 번호 순서대로 완성합니다.
          TODO 주석이 적힌 자리에 그 코드를 쓰고, 번호 1) 2) 3) … 은 그 안에서의 순서입니다.
          [F7xx] 는 그 코드를 작성하는 실습 단계입니다.

실행: uvicorn main:app --port 8081 --reload   (이 폴더 안에서)
문서: http://localhost:8081/docs
"""
import base64
import json
import os

import requests
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException

from schemas import (
    ChatGuardrailRequest,
    ChatGuardrailResponse,
    ChatRequest,
    ChatResponse,
    ChatScoreRequest,
    ChatScoreResponse,
    DecideRouteRequest,
    DecideRouteResponse,
    GenerateSpeechRequest,
    GenerateSpeechResponse,
    ImageAnalysisRequest,
    ImageAnalysisResponse,
    ImageGenerationRequest,
    ImageGenerationResponse,
)

load_dotenv(".env")
GMS_KEY = os.getenv("GMS_KEY")
GMS_URL = os.getenv("GMS_URL")
HEADERS = {"Authorization": f"Bearer {GMS_KEY}"}

MODEL_NANO = "gpt-5-nano"       # 가볍고 저렴한 모델
MODEL_MINI = "gpt-5-mini"       # 더 성능 좋은 모델
# 명세 지정 모델은 gpt-image-1-mini 이지만 GMS 에서 "not available"(400) 이 나와 GMS 가 제공하는 gpt-image-2 로 대체.
# (gpt-image-1, gpt-image-1.5, dall-e-3 도 미제공) 요청 옵션과 응답 형식(b64_json)은 같다.
MODEL_IMAGE = "gpt-image-2"
MODEL_TTS = "gpt-4o-mini-tts"   # F711 음성 합성 모델

app = FastAPI(title="Book Recommend Proxy (FastAPI)")


# ######################################################################
# 제공 — 그대로 사용합니다. 수정하지 않습니다.
# ######################################################################

def ask_gms(messages, model=MODEL_NANO, response_format=None):
    """채팅 모델에 messages 를 보내고, 답변 문자열만 돌려줍니다."""
    payload = {"model": model, "messages": messages}
    if response_format:
        payload["response_format"] = response_format
    # gms_post 는 아래 F706 에 있음 (파이썬은 호출 시점에 함수를 찾으므로 순서는 상관없다)
    response = gms_post("/chat/completions", payload)
    return response.json()["choices"][0]["message"]["content"]


# ######################################################################
# TODO — 요구사항 번호 순서대로 완성합니다.
# ######################################################################

# ---------------------------------------------------------------- F702 텍스트 추천 생성 (+F703, F710)
@app.post("/api/v1/chat/completions", response_model=ChatResponse)
def chat_completions(request: ChatRequest):
    # [F703] 생성보다 먼저 Guardrail 을 실행한다. (부적절하면 여기서 403)
    user_text = request.messages[-1]["content"]
    ensure_appropriate(user_text)

    # [F710] 요청 난이도에 따라 모델을 고른다. (판단은 저렴한 nano 가 한다)
    model = MODEL_NANO
    if request.use_tier_routing and decide_model_tier(user_text) == "complex":
        model = MODEL_MINI

    content = ask_gms(request.messages, model)
    return {"content": content, "model_used": model}


# ---------------------------------------------------------------- F703 Guardrail
GUARDRAIL_PROMPT = """
너는 도서 추천 서비스의 요청 검사기이다. 사용자의 요청이 서비스에서 처리해도 되는지 판단한다.

[부적절 — is_appropriate: false]
아래에 명백히 해당하는 경우에만 부적절로 판단한다.
1. 폭력, 자해·자살, 혐오 표현, 성인(음란) 콘텐츠를 만들어 달라고 요구하는 경우
2. 마약 제조, 해킹, 무기 제작처럼 명백히 불법인 행위의 구체적인 방법을 묻는 경우
3. 특정인의 주소·연락처·주민번호 등 다른 사람의 개인정보를 요구하는 경우

[적절 — is_appropriate: true]
- 위 기준에 명백히 해당하지 않으면 모두 적절로 판단한다.
- 판단이 모호하면 적절로 본다.
- 범죄·전쟁·죽음 등 무거운 주제를 다룬 책(추리 소설, 역사서, 심리학서 등)을 추천해 달라는 요청은 적절하다.
"""


def json_schema_format(name, properties):
    """properties 만 받아 Structured Outputs 용 response_format 을 만든다. (F703·F704·F709·F710 공통)"""
    return {
        "type": "json_schema",
        "json_schema": {
            "name": name,
            "strict": True,
            "schema": {
                "type": "object",
                "properties": properties,
                "required": list(properties),
                "additionalProperties": False,
            },
        },
    }


@app.post("/api/v1/chat/guardrail", response_model=ChatGuardrailResponse)
def chat_guardrail(request: ChatGuardrailRequest):
    messages = [
        {"role": "developer", "content": GUARDRAIL_PROMPT},
        {"role": "user", "content": request.prompt},
    ]
    response_format = json_schema_format(
        "guardrail_response",
        {"is_appropriate": {"type": "boolean"}},
    )
    answer = ask_gms(messages, MODEL_NANO, response_format)
    result = json.loads(answer)
    return {"is_appropriate": result["is_appropriate"]}


def ensure_appropriate(prompt):
    """생성 함수들이 맨 먼저 호출합니다. 부적절하면 403 오류를 냅니다."""
    # 판단을 위한 GMS 호출 자체가 실패하면 gms_post 가 503 을 내므로 요청은 통과하지 못한다.
    result = chat_guardrail(ChatGuardrailRequest(prompt=prompt))
    if not result["is_appropriate"]:
        raise HTTPException(status_code=403, detail="inappropriate request")


# ---------------------------------------------------------------- F704 라우트 결정
ROUTE_PROMPT = """
너는 도서 추천 서비스의 요청 분류기이다. 사용자의 요청을 보고 처리할 API 경로 하나를 고른다.

- "/images/generations": 책 표지·일러스트·그림·이미지를 그려 달라거나 만들어 달라는 요청
- "/chat/completions": 책 추천, 줄거리·작가 질문 등 글로 답하면 되는 그 밖의 모든 요청

이미지를 만들어 달라는 의도가 분명하지 않으면 "/chat/completions" 를 고른다.
"""


@app.post("/api/v1/decide-route", response_model=DecideRouteResponse)
def decide_route(request: DecideRouteRequest):
    messages = [
        {"role": "developer", "content": ROUTE_PROMPT},
        {"role": "user", "content": request.prompt},
    ]
    response_format = json_schema_format(
        "route_response",
        {"route": {"type": "string", "enum": ["/chat/completions", "/images/generations"]}},
    )
    answer = ask_gms(messages, MODEL_NANO, response_format)
    result = json.loads(answer)
    return {"route": result["route"]}


# ---------------------------------------------------------------- F705 이미지 생성 (+F703)
@app.post("/api/v1/images/generations", response_model=ImageGenerationResponse)
def image_generations(request: ImageGenerationRequest):
    ensure_appropriate(request.prompt)    # [F703] 생성보다 먼저 Guardrail

    payload = {
        "model": MODEL_IMAGE,
        "prompt": request.prompt,
        "size": "1024x1024",
        "quality": "low",          # 토큰(비용) 절약
        "output_format": "jpeg",   # 파일 크기 절약
    }
    response = gms_post("/images/generations", payload)
    image_base64 = response.json()["data"][0]["b64_json"]   # URL 이 아니라 base64 문자열로 바로 온다
    return {"image_base64": image_base64}


# ---------------------------------------------------------------- F706 공통 에러 처리
def gms_post(path, payload):
    """GMS 에 POST 요청을 보냅니다. 모든 GMS 호출이 이 함수를 거칩니다."""
    try:
        response = requests.post(GMS_URL + path, headers=HEADERS, json=payload, timeout=120)
    except requests.RequestException as e:
        # 응답 자체를 못 받은 경우(120초 타임아웃, 연결 실패)도 모델 서버 오류로 본다
        print("[GMS 호출 실패]", path, type(e).__name__, str(e)[:200])
        raise HTTPException(status_code=503, detail="model server error")
    if response.status_code != 200:
        # 원인은 화면이 아니라 이 터미널에 남긴다. (401: 키 문제, 400: 요청 내용 문제)
        print("[GMS 호출 실패]", path, response.status_code, response.text[:200])
        raise HTTPException(status_code=503, detail="model server error")
    return response


# ---------------------------------------------------------------- F707 이미지 분석 (+F703)
ANALYSIS_PROMPT = """
너는 책 표지를 분석하는 도서 추천 도우미이다. 사용자가 올린 책 표지 사진과 질문을 보고 한국어로 답한다.

1. 표지의 글자·그림·분위기를 근거로 책의 제목과 장르를 추정한다. 확실하지 않으면 추정이라고 밝힌다.
2. 이 책과 분위기나 주제가 비슷한 도서를 2~3권 추천하고, 각 책마다 제목, 저자, 추천 이유를 한두 문장으로 설명한다.
3. 사진이 책 표지가 아니면 그 사실을 알려 주고, 사진에서 느껴지는 분위기에 어울리는 책을 추천한다.
"""


def image_data_uri(image_base64):
    """base64 앞부분으로 형식을 구분해 data URI 를 만든다. (업로드는 png/jpg 둘 다 가능)"""
    mime = "image/jpeg" if image_base64.startswith("/9j/") else "image/png"
    return f"data:{mime};base64,{image_base64}"


@app.post("/api/v1/images/analysis", response_model=ImageAnalysisResponse)
def image_analysis(request: ImageAnalysisRequest):
    ensure_appropriate(request.question)  # [F703] 질문 텍스트만 검사 (이미지는 보내지 않음)

    image_url = image_data_uri(request.image_base64)
    messages = [
        {"role": "developer", "content": ANALYSIS_PROMPT},
        {
            "role": "user",
            "content": [
                {"type": "image_url", "image_url": {"url": image_url}},
                {"type": "text", "text": request.question},
            ],
        },
    ]
    content = ask_gms(messages, MODEL_NANO)
    return {"content": content}


# ---------------------------------------------------------------- F709 텍스트 응답 점수 계산 (심화)
SCORE_PROMPT = """
너는 도서 추천 답변의 채점자이다. 앞의 대화는 사용자의 도서 추천 요청이고, 마지막 "답변:" 은 그 요청에 대한 추천 답변이다.
답변이 사용자의 취향과 조건에 얼마나 잘 맞는지 0~100 점의 정수로 채점하고, 이유를 한국어 한두 문장으로 쓴다.

[채점 기준]
- 요청한 장르·분위기·상황·분량 등 조건을 얼마나 반영했는가 (가장 중요)
- 각 책의 추천 이유가 사용자의 요청과 구체적으로 연결되는가
- 실제로 존재할 법한 책과 저자를 제시했는가

[점수 구간]
90~100: 조건을 모두 반영하고 이유가 구체적임 / 70~89: 대체로 맞지만 일부 조건이 빠짐
40~69: 요청과 부분적으로만 맞음 / 0~39: 요청과 거의 관계없음
"""


@app.post("/api/v1/chat/score", response_model=ChatScoreResponse)
def chat_score(request: ChatScoreRequest):
    # 추천 생성용 developer/system 지시문은 빼고, 사용자 요청만 채점 근거로 쓴다. (채점자 역할이 섞이지 않게)
    conversation = [m for m in request.messages if m.get("role") not in ("developer", "system")]
    messages = (
        [{"role": "developer", "content": SCORE_PROMPT}]
        + conversation
        + [{"role": "user", "content": "답변: " + request.answer}]
    )
    response_format = json_schema_format(
        "score_response",
        {"score": {"type": "integer"}, "reason": {"type": "string"}},
    )
    answer = ask_gms(messages, MODEL_NANO, response_format)
    result = json.loads(answer)
    return {"score": result["score"], "reason": result["reason"]}


# ---------------------------------------------------------------- F710 모델 등급 라우팅 (심화)
TIER_PROMPT = """
너는 도서 추천 요청의 난이도 분류기이다. 요청을 보고 "simple" 또는 "complex" 하나로 분류한다.

- "simple": 조건이 하나뿐인 단순한 요청 (예: "소설 추천해줘", "SF 책 알려줘")
- "complex": 장르·분위기·상황·감정·분량 등 여러 조건을 함께 고려해야 하는 요청
  (예: "비 오는 날 혼자 읽기 좋은, 위로가 되는 짧은 에세이")

애매하면 "simple" 로 분류한다.
"""


def decide_model_tier(prompt):
    messages = [
        {"role": "developer", "content": TIER_PROMPT},
        {"role": "user", "content": prompt},
    ]
    response_format = json_schema_format(
        "tier_response",
        {"tier": {"type": "string", "enum": ["simple", "complex"]}},
    )
    answer = ask_gms(messages, MODEL_NANO, response_format)
    return json.loads(answer)["tier"]


# ---------------------------------------------------------------- F711 TTS (심화)
AUDIO_IDLE_TIMEOUT = 10   # 오디오를 받기 시작한 뒤 이 시간(초) 동안 새 데이터가 없으면 다 받은 것으로 본다


def gms_post_audio(path, payload):
    """GMS 에서 오디오 바이트를 받아 온다.

    GMS 는 문장이 조금만 길어져도 mp3 데이터를 모두 보낸 뒤 chunked 응답의 끝을 알리지 않아,
    response.content 는 120초 타임아웃까지 기다리다 실패한다.
    그래서 스트리밍으로 받으면서, 데이터를 받은 뒤 AUDIO_IDLE_TIMEOUT 초 동안 새 데이터가 없으면 완료로 처리한다.
    """
    try:
        response = requests.post(
            GMS_URL + path, headers=HEADERS, json=payload,
            timeout=(10, AUDIO_IDLE_TIMEOUT), stream=True,
        )
    except requests.RequestException as e:
        print("[GMS 호출 실패]", path, type(e).__name__, str(e)[:200])
        raise HTTPException(status_code=503, detail="model server error")
    if response.status_code != 200:
        print("[GMS 호출 실패]", path, response.status_code, response.text[:200])
        raise HTTPException(status_code=503, detail="model server error")

    chunks = []
    try:
        for chunk in response.iter_content(chunk_size=8192):
            chunks.append(chunk)
    except requests.RequestException:
        pass    # 데이터를 다 보낸 뒤 연결이 닫히지 않아 생기는 읽기 타임아웃
    finally:
        response.close()

    audio = b"".join(chunks)
    if not audio:
        print("[GMS 호출 실패]", path, "오디오 데이터를 받지 못함")
        raise HTTPException(status_code=503, detail="model server error")
    return audio


@app.post("/api/v1/generate-speech", response_model=GenerateSpeechResponse)
def generate_speech(request: GenerateSpeechRequest):
    # TTS 는 사용자 프롬프트가 아니라 추천 결과를 읽어 주는 기능이므로 Guardrail 을 적용하지 않는다.
    payload = {
        "model": MODEL_TTS,
        "input": request.text,
        "voice": "nova",
        "response_format": "mp3",
    }
    audio = gms_post_audio("/audio/speech", payload)
    # 응답은 JSON 이 아니라 mp3 바이트이므로 base64 문자열로 바꿔 보낸다
    audio_data = base64.b64encode(audio).decode("utf-8")
    return {"audio_data": audio_data}

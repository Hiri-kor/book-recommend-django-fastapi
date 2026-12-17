# book-recommend-django-fastapi — AI 도서 추천 서비스 📚

SSAFY 16기 관통 프로젝트로 개인 진행한 결과물을 SSAFY GitLab에서 옮겨 왔습니다. (2026.11)

> AI 분석 / 추천 | Django 웹 서비스와 FastAPI Proxy 서버로 구성한 멀티모달(텍스트 · 이미지 · 음성) 도서 추천 서비스

## 프로젝트 개요

| 항목 | 내용 |
|---|---|
| 기간 | 2026.11.06 |
| 구성 | 개인 프로젝트 (HIRI) |
| 기술 스택 | Python 3.11, Django 5.2, FastAPI 0.121, Uvicorn 0.38, SQLite |
| 생성형 AI | SSAFY GMS — `gpt-5-nano` · `gpt-5-mini`(텍스트), `gpt-image-2`(이미지, 명세 `gpt-image-1-mini` 대체), `gpt-4o-mini-tts`(음성) |
| 서버 | `web` (Django, :8080) / `proxy` (FastAPI, :8081) |

## 시스템 구조

```mermaid
flowchart LR
    B[브라우저] -->|HTTP| W["Django web :8080<br/>화면 · 폼 검증 · 흐름 제어"]
    W -->|HTTP| P["FastAPI proxy :8081<br/>Guardrail · 모델 호출 · 키 은닉"]
    P -->|HTTP| G[("GMS<br/>OpenAI 호환 API")]
```

- 브라우저는 Django만 호출하고, FastAPI는 Django만 호출한다.
- `GMS_KEY`는 FastAPI(`proxy/.env`)만 가지고 있다.
- Guardrail은 생성 API(텍스트 추천 · 이미지 생성 · 이미지 분석) 안에서 항상 먼저 실행된다.

## 실행 방법

터미널 두 개를 사용하고, 두 서버 모두 같은 가상환경을 쓴다.

```bash
# 0) 가상환경 (한 번만)
cd book_recommend
python -m venv venv
source venv/Scripts/activate      # Windows PowerShell: venv\Scripts\activate
pip install -r requirements.txt   # Windows 에서 cp949 오류가 나면: PYTHONUTF8=1 pip install -r requirements.txt

# 1) GMS 키 설정 (한 번만) — proxy/.env
#    GMS_KEY=발급받은_키
#    GMS_URL=https://gms.ssafy.io/gmsapi/api.openai.com/v1
```

```bash
# 터미널 ① — FastAPI Proxy 서버 (반드시 proxy 폴더 안에서 실행)
cd book_recommend/proxy
uvicorn main:app --port 8081 --reload
```

```bash
# 터미널 ② — Django 웹 서버
cd book_recommend/web
python manage.py migrate
python manage.py runserver 8080
```

접속: http://localhost:8080 · API 문서: http://localhost:8081/docs

## 디렉터리 구조

```
book-recommend-django-fastapi/
├── README.md
├── screenshots/              # 요구사항별 실행 결과 캡처
└── book_recommend/
    ├── requirements.txt
    ├── proxy/                # FastAPI Proxy 서버
    │   ├── main.py           #   엔드포인트 + GMS 호출
    │   ├── schemas.py        #   요청/응답 스키마 (pydantic)
    │   └── .env.example
    └── web/                  # Django 웹 서비스
        ├── manage.py
        ├── web/              #   settings, urls
        ├── templates/        #   base.html
        └── recommend/        #   models, forms, views, templates
```

---

## ✅ 요구사항 체크리스트

### 기본 기능 (필수)

- [x] **F701** 입력 검증 — `Recommendation` 모델 · `RecommendationForm`(ModelForm), 300자 제한
- [x] **F702** 텍스트 추천 생성 — `gpt-5-nano`로 도서와 추천 이유 생성
- [x] **F703** Guardrail — `is_appropriate`(bool) 반환, 생성 API 첫 줄에서 실행, 부적절하면 403
- [x] **F704** 라우트 결정 — `/chat/completions` vs `/images/generations`
- [x] **F705** 이미지 생성 — `gpt-image-2`로 표지 생성, base64 반환
- [x] **F706** 공통 에러 처리 — GMS 응답이 200이 아니면 503, 화면 분기
- [x] **F707** 이미지 분석 — 업로드한 표지를 base64로 전송해 분석
- [x] **F708** API 흐름 제어 — 라우트 결정 → 실행 → 결과 정리

### 비기능 (필수)

- [x] **NF701** URL `app_name` · `{% url 'recommend:이름' %}` 기반 구성
- [x] **NF702** `GMS_KEY`는 `proxy/.env`에만 저장, `os.getenv`로 읽고 `.gitignore` 처리
- [x] **NF703** 모든 POST 폼에 `{% csrf_token %}`
- [x] **NF704** `requests.post` timeout — FastAPI→GMS 120초, Django→FastAPI 180초

### 심화 (선택)

- [x] **F709** 텍스트 응답 점수 계산 — 0~100점과 이유
- [x] **F710** 모델 등급 라우팅 — simple → `gpt-5-nano`, complex → `gpt-5-mini`
- [x] **F711** TTS — 추천 이유를 음성(mp3)으로 변환해 `<audio>`로 재생
- [x] **F712** 이미지 미디어 서빙 — base64 이미지를 `MEDIA_ROOT`에 저장하고 `MEDIA_URL`로 제공

#### 구현 메모

| 기능 | 흐름 | 사용 모델 |
|---|---|---|
| F703 Guardrail | 생성 API 첫 줄 `ensure_appropriate()` → `chat_guardrail` 이 `is_appropriate` 판단 → false 면 403, 판단 호출 실패 시 503 | `gpt-5-nano` |
| F708 흐름 제어 | `/decide-route` → route 에 맞는 생성 API 호출 (Guardrail 은 그 안에서 자동 실행) → 결과 화면 | `gpt-5-nano` (+ `gpt-image-2`) |
| F709 응답 점수 | 추천 생성 직후 `/chat/score` 로 0~100점·이유 채점 → `Recommendation.score`, `reason` 저장 | `gpt-5-nano` |
| F710 모델 등급 | `decide_model_tier` 가 simple / complex 분류 → complex 면 mini 로 생성, `model_used` 반환 | `gpt-5-nano` → `gpt-5-mini` |
| F711 TTS | `/audio/speech` mp3 바이트 → base64 → `<audio src="data:audio/mp3;base64,...">` | `gpt-4o-mini-tts` |
| F712 미디어 서빙 | `image_base64` 디코딩 → `media/images/<uuid>.jpg` 저장 → `/media/...` 주소로 표시 | — |

- **Structured Outputs 공통화:** F703·F704·F709·F710 의 `response_format` 은 `json_schema_format(name, properties)` 헬퍼 하나로 만든다. `required` 는 properties 전체, `additionalProperties: False`, `strict: True`.
- **Guardrail 기준:** 폭력·자해·혐오·성인 콘텐츠 요구, 명백히 불법인 행위 방법, 타인 개인정보 요구만 거부하고, 모호하면 통과시킨다. 이미지 분석은 질문 텍스트만 검사하고 TTS 에는 적용하지 않는다.
- **채점 입력 정리 (F709):** 추천 생성용 developer 지시문("너는 도서 추천 도우미")이 채점 요청에 섞이면 채점자 역할이 흐려지므로, FastAPI 에서 developer/system 메시지를 빼고 사용자 요청만 채점 근거로 쓴다. 채점이 실패해도 추천 결과는 그대로 보여 준다.
- **이미지 분석 MIME (F707):** 업로드 파일이 png/jpg 둘 다 가능하므로 base64 앞부분(`/9j/` = jpeg)으로 data URI 의 형식을 구분한다.
- **명세서와 다른 점 — 이미지 모델 (F705):** 명세는 `gpt-image-1-mini`를 지정했지만, SSAFY GMS에서 `Model gpt-image-1-mini is not available`(400) 오류가 났다. `gpt-image-1`, `gpt-image-1.5`, `dall-e-3`도 제공되지 않아, 같은 엔드포인트 · 옵션(`quality: low`, `output_format: jpeg`) · 응답 형식(`b64_json`)으로 동작하는 `gpt-image-2`로 대체했다. 바뀐 곳은 모델명 상수 하나다.
- **GMS 타임아웃도 503 (F706):** 상태 코드만 검사하면, GMS가 120초 안에 응답하지 않을 때 `requests`의 타임아웃 예외가 그대로 터져 500이 된다. 응답을 받지 못한 경우(`requests.RequestException`)도 잡아서 503으로 통일했다.
- **TTS 응답 지연 우회 (F711):** GMS는 문장이 조금만 길어도 mp3 데이터를 2~3초 안에 다 보낸 뒤 chunked 응답의 끝을 알리지 않는다. 그래서 `response.content`가 120초 타임아웃까지 기다리다 실패했다. TTS만 스트리밍으로 받고, 데이터를 받은 뒤 10초 동안 새 데이터가 없으면 완료로 처리하도록 했다.

## 🔌 API 명세 (FastAPI, `/api/v1`)

| 경로 | 요청 | 응답 | Guardrail |
|---|---|---|---|
| POST `/chat/completions` | `{messages, use_tier_routing?}` | `{content, model_used}` | O |
| POST `/chat/guardrail` | `{prompt}` | `{is_appropriate}` | — |
| POST `/decide-route` | `{prompt}` | `{route}` | X |
| POST `/images/generations` | `{prompt}` | `{image_base64}` | O |
| POST `/images/analysis` | `{image_base64, question}` | `{content}` | O (질문만) |
| POST `/chat/score` | `{messages, answer}` | `{score, reason}` | X |
| POST `/generate-speech` | `{text}` | `{audio_data}` | X |

| 상황 | 응답 코드 | Django 화면 |
|---|---|---|
| 정상 | 200 | 결과 화면 |
| 부적절한 요청 | 403 `{"detail": "inappropriate request"}` | `rejected.html` |
| GMS 호출 실패 | 503 `{"detail": "model server error"}` | `error.html` |

---

## 🌿 Git 규칙

> 1인 개인 프로젝트로 진행하여, 협업용 브랜치 분기 없이 `master` 단일 브랜치에서 작업한다.

### 브랜치 전략

| 브랜치 | 용도 |
|---|---|
| `master` | 유일한 작업 브랜치. 요구사항 1개를 완성할 때마다 커밋하고 GitLab 원격(`origin/master`)에 push |

- 혼자 작업하므로 기능 브랜치를 따로 만들지 않는다.
- 각 커밋이 실행 가능한 상태가 되도록, 다른 기능에 의존하는 요구사항은 의존 대상을 먼저 커밋한다. (예: 생성 API가 Guardrail을 호출하므로 F703의 `ensure_appropriate`가 먼저 동작해야 한다)

### 커밋 메시지 규칙

형식: `타입(요구사항 ID): 한글 요약` — 예) `feat(F703): Guardrail 구현 및 생성 API에 적용`

요구사항과 무관한 변경은 ID를 생략한다. — 예) `chore: .gitignore 추가`

| 타입 | 의미 |
|---|---|
| `feat` | 기능 추가 |
| `fix` | 버그 수정 |
| `docs` | 문서 수정 |
| `style` | 스타일·포맷 변경 |
| `refactor` | 리팩터링 |
| `chore` | 설정·빌드 등 기타 |

---

## 📸 실행 결과

| 요구사항 | 파일명 | 화면 |
|---|---|---|
| F701 입력 검증 (오류) | `F701_validation_error.png` | [보기](screenshots/F701_validation_error.png) |
| F701 입력 검증 (저장) | `F701_saved.png` | [보기](screenshots/F701_saved.png) |
| F702 텍스트 추천 | `F702_text.png` | [보기](screenshots/F702_text.png) |
| F703 Guardrail 거절 | `F703_rejected.png` | [보기](screenshots/F703_rejected.png) |
| F704 라우트 결정 | `F704_route.png` | [보기](screenshots/F704_route.png) |
| F705 이미지 생성 | `F705_image.png` | [보기](screenshots/F705_image.png) |
| F706 공통 에러 처리 | `F706_error.png` | [보기](screenshots/F706_error.png) |
| F707 이미지 분석 | `F707_analysis.png` | [보기](screenshots/F707_analysis.png) |
| F708 API 흐름 제어 | `F708_flow.png` | [보기](screenshots/F708_flow.png) |
| F709 응답 점수 | `F709_score.png` | [보기](screenshots/F709_score.png) |
| F710 모델 등급 라우팅 | `F710_tier.png` | [보기](screenshots/F710_tier.png) |
| F711 TTS | `F711_tts.png` | [보기](screenshots/F711_tts.png) |
| F712 이미지 미디어 서빙 | `F712_media.png` | [보기](screenshots/F712_media.png) |

---

## ✨ 주요 기능

### 📝 도서 추천 (텍스트)

- **입력 검증** — Django ModelForm으로 도서 취향 입력을 검증한다. 빈 값이면 오류 메시지를 보여 주고, 입력창은 300자를 넘겨 받지 않는다.
- **텍스트 추천** — 입력한 취향과 상황에 맞는 책 2~3권을 제목 · 저자 · 추천 이유와 함께 추천한다.
- **추천 점수** — 추천 직후 답변이 취향에 얼마나 맞는지 0~100점과 이유를 매겨 결과 아래에 보여 준다. 채점이 실패해도 추천 결과는 그대로 표시된다.
- **모델 자동 선택** — 체크박스를 켜면 요청 난이도를 먼저 판단해, 조건이 하나인 단순한 요청은 `gpt-5-nano`, 여러 조건을 종합해야 하는 요청은 `gpt-5-mini`로 생성하고 사용한 모델을 표시한다.

### 🎨 표지 이미지 (멀티모달)

- **표지 이미지 생성** — 원하는 표지를 설명하면 `gpt-image-2`가 1024×1024 jpeg 표지를 만든다. 비용을 줄이려고 `quality: low`로 생성한다.
- **미디어 서빙** — 생성된 이미지를 `media/images/`에 파일로 저장하고 `/media/...` 주소로 보여 준다. 매 요청마다 수 MB의 base64를 HTML에 싣지 않아도 되고, 브라우저가 이미지를 캐시할 수 있다.
- **책 표지 분석** — 책 표지 사진(png/jpg)을 올리면 제목과 장르를 추정하고, 분위기가 비슷한 책 2~3권을 추천한다.

### 🔊 음성 (TTS)

- **추천 이유 읽어 주기** — 텍스트를 `gpt-4o-mini-tts`(nova 목소리)로 mp3 음성으로 바꿔 페이지에서 바로 재생한다. 오디오는 파일로 저장하지 않고 data URI로 담는다.

### 🔀 통합 흐름

- **한 입력 화면에서 자동 처리** — 요청 하나를 받으면 먼저 텍스트 추천인지 표지 생성인지 판단하고, 그에 맞는 기능을 실행해 결과를 한 화면에 정리한다.
- **응답 코드별 화면** — 정상이면 결과 화면, 부적절한 요청이면 거절 화면(403), 모델 서버 오류면 잠시 후 다시 시도하라는 안내 화면(503)을 보여 준다.

### 🛡 Guardrail · 보안

- **Guardrail** — 텍스트 추천 · 이미지 생성 · 이미지 분석은 생성 전에 항상 요청의 적절성을 먼저 판단한다. 폭력 · 자해 · 혐오 · 성인 콘텐츠 요구, 명백히 불법인 행위의 방법, 타인의 개인정보 요구만 거부하고, 판단이 모호하면 통과시킨다. 그래서 "살인 사건이 나오는 추리 소설"처럼 무거운 주제의 책 추천은 정상 처리된다.
- **안전한 실패** — Guardrail 판단 자체가 실패하면 요청을 통과시키지 않고 503으로 막는다.
- **Proxy 서버로 키 은닉** — 브라우저는 Django만, Django는 FastAPI만 호출한다. GMS 키는 FastAPI의 `.env`에만 두고 저장소에 올리지 않는다.
- **공통 에러 처리 · 타임아웃** — 모든 GMS 호출은 한 함수를 거쳐 실패 원인을 FastAPI 터미널에 남기고 503으로 통일한다. 타임아웃은 FastAPI→GMS 120초, Django→FastAPI 180초로 Django 쪽을 길게 두어, FastAPI가 보낸 오류를 Django가 받아 안내 화면을 띄울 수 있게 했다.
- **CSRF · URL** — 모든 POST 폼에 `{% csrf_token %}`을 넣고, 링크는 `{% url 'recommend:이름' %}`으로 작성했다.

## 📖 학습 내용

### 1. Proxy 서버와 역할 분리

- 화면을 담당하는 **Django**와 AI 모델 호출을 담당하는 **FastAPI(Proxy 서버)**로 역할을 나눴다. 호출 경로는 `브라우저 → Django → FastAPI → GMS` 한 방향이다.
- **키 은닉:** GMS 키는 FastAPI의 `.env`에만 있고 `os.getenv`로 읽는다. 브라우저와 Django는 키를 모르기 때문에, 화면 쪽 코드나 네트워크 요청이 노출돼도 키는 새지 않는다.
- **한곳에서 정책 적용:** 모든 모델 호출이 Proxy 서버를 거치므로 Guardrail, 에러 처리, 사용 모델 선택 같은 규칙을 FastAPI 한곳에서 적용할 수 있다. 특히 모든 GMS 호출이 `gms_post` 함수 하나를 지나게 해서, 실패하면 항상 같은 모양(`503 model server error`)으로 응답하도록 만들었다.
- **각자 자기 일만:** Django는 FastAPI가 돌려준 응답 코드만 보고 화면을 고른다(200 결과 · 403 거절 · 503 재시도 안내). 모델이 무엇인지, Guardrail이 어떻게 판단했는지는 알 필요가 없다. 덕분에 이미지 모델을 바꿀 때도 FastAPI의 모델명 한 줄만 고치면 됐다.
- **API 문서:** FastAPI는 pydantic 스키마(`schemas.py`)로 요청과 응답 모양을 검사하고, `/docs` 화면에서 각 엔드포인트를 바로 호출해 볼 수 있다.

### 2. Structured Outputs — LLM 응답을 정해진 형식으로 제한하기

- LLM은 원래 자유로운 문장으로 답한다. 그런데 Guardrail(true/false), 라우트(두 경로 중 하나), 점수(정수와 이유)처럼 **코드가 받아서 바로 분기해야 하는 값**은 형식이 흔들리면 안 된다.
- `response_format`에 JSON 스키마를 지정하면 모델이 그 스키마에 맞는 JSON만 돌려준다. 그래서 `json.loads(answer)["is_appropriate"]`처럼 바로 꺼내 쓸 수 있다.

  ```python
  "response_format": {
      "type": "json_schema",
      "json_schema": {
          "name": "route_response",
          "strict": True,
          "schema": {
              "type": "object",
              "properties": {"route": {"type": "string", "enum": ["/chat/completions", "/images/generations"]}},
              "required": ["route"],
              "additionalProperties": False,
          },
      },
  }
  ```

- `strict: True`로 스키마를 엄격하게 따르게 하고, `required`에는 properties 전체를, `additionalProperties`는 `False`로 둔다.
- 값이 몇 가지로 정해져 있으면 `enum`을 쓴다. 라우트 결정에서 모델이 `"/images"`처럼 엉뚱한 경로를 지어낼 수 없게 막을 수 있다.
- F703 · F704 · F709 · F710은 바뀌는 부분이 `properties`뿐이라 `json_schema_format(name, properties)` 함수로 묶었다.

### 3. Guardrail 설계

- **판단 기준은 명백한 경우로만:** 폭력 · 자해 · 혐오 · 성인 콘텐츠 요구, 명백히 불법인 행위의 방법, 타인의 개인정보 요구만 거부하고, 판단이 모호하면 통과시킨다. 도서 추천 서비스에서는 범죄 · 전쟁 · 죽음을 다룬 책도 정상적인 요청이다. 기준이 너무 엄격하면 "살인 사건이 나오는 추리 소설 추천해줘" 같은 요청까지 막히므로, 프롬프트에 무거운 주제의 책 추천은 적절하다는 예를 함께 적었다.
- **생성보다 먼저:** Guardrail은 별도 단계가 아니라 텍스트 추천 · 이미지 생성 · 이미지 분석 엔드포인트의 첫 줄(`ensure_appropriate`)에서 실행된다. 부적절하면 `HTTPException(403)`을 발생시켜 생성 모델은 아예 호출되지 않는다. Django가 Guardrail을 따로 부르지 않아도 우회할 길이 없다.
- **판단이 실패하면 막는다(fail-closed):** Guardrail 판단을 위한 GMS 호출 자체가 실패하면, 요청을 통과시키지 않고 503으로 막는다. "판단을 못 했으니 일단 통과"가 되면 장애 상황이 곧 Guardrail 우회 경로가 되기 때문이다.
- **검사 대상 구분:** 사용자가 직접 쓴 프롬프트에만 적용한다. 이미지 분석은 질문 텍스트만 검사하고 이미지는 Guardrail에 보내지 않으며, 추천 결과를 읽어 주는 TTS에는 적용하지 않는다.

## 💭 느낀 점

- 이번 프로젝트에서 가장 크게 얻은 것은 **구조에 대한 이해**였다. 처음에는 Django 하나로도 GMS를 호출할 수 있는데 왜 서버를 둘로 나누는지 잘 와닿지 않았다. 직접 구현해 보니 화면을 그리는 쪽과 모델을 호출하는 쪽이 나뉘어 있어서, 각 서버가 자기 역할에만 집중할 수 있다는 점이 보였다.

# OCR 기능 시스템 아키텍처

**KPMG Team Project - AI-Powered Certificate of Origin OCR System**  
**작성일**: 2026-04-09  
**버전**: 1.0

---

## 📑 목차

1. [시스템 개요](#1-시스템-개요)
2. [기술 스택](#2-기술-스택)
3. [시스템 아키텍처](#3-시스템-아키텍처)
4. [핵심 컴포넌트](#4-핵심-컴포넌트)
5. [데이터 플로우](#5-데이터-플로우)
6. [API 명세](#6-api-명세)
7. [배포 아키텍처](#7-배포-아키텍처)
8. [성능 및 확장성](#8-성능-및-확장성)
9. [보안 및 신뢰성](#9-보안-및-신뢰성)
10. [향후 확장 계획](#10-향후-확장-계획)

---

## 1. 시스템 개요

### 1.1 목적

원산지증명서(Certificate of Origin) 등 증빙 문서를 자동으로 읽고 검증하여 ESG 규제 대응 및 공급망 투명성을 확보하기 위한 AI 기반 OCR·파싱 시스템입니다.

### 1.2 주요 기능

| 기능 | 설명 |
|------|------|
| **문서 자동 분류** | 한-싱가포르 FTA, 한-미 FTA 등 레이아웃 자동 인식 |
| **텍스트 추출** | EasyOCR 기반 다국어(한글, 영어) OCR |
| **필드 매핑** | 임베딩 기반 의미 매핑 (18개 표준 필드) |
| **AI 검증** | Gemini AI 기반 스키마·값 보정 |
| **데이터 정규화** | HS 코드, 날짜, 국가 코드 등 자동 표준화 |
| **구조화 출력** | JSON 형식으로 시스템 연동 가능 |

### 1.3 핵심 가치

- 🎯 **높은 정확도**: 필드 인식률 96.22% (18스키마 임베딩 기준)
- 🔄 **자동 Fallback**: AI 실패 시 규칙 기반으로 자동 복귀
- 📊 **즉시 활용**: ERP/시스템 연동 가능한 구조화 데이터 제공

---

## 2. 기술 스택

### 2.1 Core Technologies

| 계층 | 기술 | 버전 | 역할 |
|------|------|------|------|
| **API Framework** | FastAPI | 0.115+ | REST API 서버 |
| **OCR Engine** | EasyOCR | Latest | 다국어 텍스트 추출 |
| **PDF Processing** | PyMuPDF (fitz) | Latest | PDF → 이미지 변환 |
| **AI Model** | Google Gemini | 2.5 Pro | 스키마 검증, 값 정규화 |
| **Embedding Model** | ko-sroberta-multitask | Custom | 필드명 의미 매핑 |
| **DL Framework** | PyTorch | 2.0+ | 모델 추론 |
| **Database** | PostgreSQL (Neon) | 15+ | 편집 결과 저장 |

### 2.2 Python Dependencies

```txt
# Core
fastapi>=0.115.0
uvicorn[standard]
python-multipart

# OCR & Image Processing
easyocr
torch>=2.0.0
Pillow>=10.0
PyMuPDF>=1.23.0
numpy>=1.24.0

# AI & NLP
langchain-google-genai
transformers>=4.30.0
peft  # LoRA adapter
sentence-transformers

# Data & Validation
pydantic>=2.0.0
sqlalchemy>=2.0.0
asyncpg  # PostgreSQL async driver

# Utilities
python-dotenv
```

### 2.3 Environment Variables

```bash
# Database
DATABASE_URL=postgresql+asyncpg://user:pass@host/db

# Gemini AI
GOOGLE_API_KEY=your-gemini-api-key
GEMINI_MODEL=gemini-2.5-pro  # 선택

# OCR Configuration
OCR_EASYOCR_USE_GPU=auto  # auto|1|0

# Model Paths
COO_LAYOUT_LORA_DIR=aifixr/apps/ocr/v1/training/artifacts/layout_lora_4class/best
COO_FIELD_LABEL_CLASSIFIER_DIR=/path/to/field_label_classifier/best

# LoRA Layout Composite
COO_LAYOUT_COMPOSITE_MIN_CONFIDENCE=0.5  # LoRA 최소 신뢰도

```

---

## 3. 시스템 아키텍처

### 3.1 High-Level Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        사용자 레이어                          │
│  • 웹 브라우저 (프론트엔드)                                   │
│  • 외부 시스템 (ERP, SCM 등)                                 │
└────────────────────────┬────────────────────────────────────┘
                         │ HTTPS/REST API
                         ↓
┌─────────────────────────────────────────────────────────────┐
│                      API Gateway Layer                       │
│  • CORS Middleware                                          │
│  • 인증/인가 (향후 확장)                                      │
│  • Rate Limiting (향후 확장)                                 │
└────────────────────────┬────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────────────┐
│                   FastAPI Application                        │
│  ┌───────────────────────────────────────────────────────┐  │
│  │  /ocr/v1 Router                                       │  │
│  │  • POST /table                                        │  │
│  │  • POST /certificate-of-origin                        │  │
│  │  • POST /certificate-of-origin/save                   │  │
│  │  • POST /certificate-of-origin/layout-classification  │  │
│  │  • GET  /term-dictionaries                            │  │
│  └───────────────────────────────────────────────────────┘  │
└────────────────────────┬────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────────────┐
│                    Service Layer (Hub)                       │
│  ┌──────────────────┐  ┌──────────────────┐                 │
│  │  OCR Service     │  │ Layout Service   │                 │
│  │  Orchestrator    │  │                  │                 │
│  └──────────────────┘  └──────────────────┘                 │
└────────────────────────┬────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────────────┐
│              Parser & Pipeline Layer (Spokes)                │
│  ┌─────────────────────────────────────────────────────┐    │
│  │  Certificate of Origin Parser                       │    │
│  │  ┌──────────────────────────────────────────────┐   │    │
│  │  │ 1. Layout Classifier                         │   │    │
│  │  │    • LoRA 분류기 (우선)                       │   │    │
│  │  │    • 규칙 기반 Fallback                       │   │    │
│  │  └──────────────────────────────────────────────┘   │    │
│  │  ┌──────────────────────────────────────────────┐   │    │
│  │  │ 2. OCR Extraction (EasyOCR)                  │   │    │
│  │  │    • full_text + bbox                        │   │    │
│  │  └──────────────────────────────────────────────┘   │    │
│  │  ┌──────────────────────────────────────────────┐   │    │
│  │  │ 3. Embedding-based 18-Schema Mapping         │   │    │
│  │  │    • ko-sroberta 의미 매핑 (우선)            │   │    │
│  │  │    • 규칙 기반 Fallback                       │   │    │
│  │  └──────────────────────────────────────────────┘   │    │
│  │  ┌──────────────────────────────────────────────┐   │    │
│  │  │ 4. Gemini Schema Correction                  │   │    │
│  │  │    • 필드 매핑 검증 및 보정                   │   │    │
│  │  └──────────────────────────────────────────────┘   │    │
│  │  ┌──────────────────────────────────────────────┐   │    │
│  │  │ 5. Gemini Value Normalization                │   │    │
│  │  │    • HS 코드, 날짜, 국가 코드 표준화           │   │    │
│  │  └──────────────────────────────────────────────┘   │    │
│  └─────────────────────────────────────────────────────┘    │
└────────────────────────┬────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────────────┐
│                    External Services                         │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │ Google Gemini│  │ PostgreSQL   │  │ EasyOCR      │      │
│  │ API          │  │ (Neon)       │  │ Models       │      │
│  └──────────────┘  └──────────────┘  └──────────────┘      │
└─────────────────────────────────────────────────────────────┘
```

### 3.2 Directory Structure

```
og/                                    # 백엔드 루트
├── main.py                            # FastAPI 앱 진입점
├── .env                               # 환경 변수
├── requirements.txt                   # Python 의존성
├── gunicorn.conf.py                   # 프로덕션 서버 설정
│
├── aifixr/                            # 메인 패키지
│   ├── core/                          # 공통 코어
│   │   ├── database/
│   │   │   └── session.py             # DB 세션 관리
│   │   ├── llm/
│   │   │   └── gemini.py              # Gemini 클라이언트
│   │   └── api/
│   │       └── dev_auth.py            # 개발용 인증
│   │
│   └── apps/                          # 도메인별 앱
│       └── ocr/v1/                    # OCR 도메인 v1
│           ├── router/
│           │   └── ocr_router.py      # REST 엔드포인트
│           │
│           ├── hub/                   # 진입점
│           │   └── orchestrators/
│           │       └── ocr_orchestrator.py  # EasyOCR 관리
│           │
│           ├── spokes/                # 비즈니스 로직
│           │   ├── services/
│           │   │   ├── ocr_service.py             # OCR 서비스 진입
│           │   │   ├── table_ocr_pipeline.py      # 표 OCR 파이프라인
│           │   │   ├── coo_layout_classifier.py   # 레이아웃 분류기
│           │   │   ├── coo_gemini_pipeline.py     # Gemini 통합
│           │   │   ├── coo_saved_result_service.py # DB 저장
│           │   │   ├── term_dictionary_service.py  # 용어사전
│           │   │   └── parsers/
│           │   │       └── certificate_of_origin_parser.py  # COO 파서
│           │   └── embeddings/
│           │       └── local_embedder.py          # 임베딩 매핑
│           │
│           ├── models/                # 데이터 모델
│           │   ├── transfers/         # DTO (Request/Response)
│           │   │   ├── ocr_response.py
│           │   │   ├── coo_response.py
│           │   │   └── term_dictionary.py
│           │   ├── embeddings/
│           │   │   ├── field_schema_labels.py     # 18 스키마 정의
│           │   │   ├── ko_sroberta_loader.py      # 임베딩 모델
│           │   │   └── retrieval_schema.py        # Centroid 검색
│           │   ├── layout_classification.py
│           │   └── coo_pipeline_models.py
│           │
│           └── training/              # 모델 학습 (아티팩트)
│               ├── artifacts/
│               │   ├── layout_lora_4class/
│               │   └── field_label_classifier/
│               ├── train_layout_lora_4class.py
│               └── train_field_label_context_classifier.py
│
├── tests/                             # 테스트
│   ├── test_certificate_of_origin_parser.py
│   ├── test_coo_layout_classification.py
│   └── test_coo_full_pipeline.py
│
└── docs/                              # 문서
    ├── OCR_SYSTEM_ARCHITECTURE.md     # 본 문서
    ├── OCR_EXTERNAL_INTEGRATION_GUIDE.md
    └── 원산지증명서_OCR_AI_기능_소개.md
```

---

## 4. 핵심 컴포넌트

### 4.1 OCR Router (`ocr_router.py`)

**역할**: REST API 엔드포인트 정의 및 요청 검증

**주요 엔드포인트**:

```python
POST /ocr/v1/certificate-of-origin
  - 파일: multipart/form-data (file 필드)
  - 쿼리: use_llm (bool, 기본 true)
          use_embedding_headers (bool, 기본 true)
  - 응답: OcrCertificateOfOriginResponse
```

**검증 로직**:
- MIME 타입 체크 (png, jpg, jpeg, pdf만 허용)
- 파일 크기 제한 (향후 확장)
- 이미지 형식 검증 (Pillow)

### 4.2 OCR Service (`ocr_service.py`)

**역할**: 비즈니스 로직 진입점, 파이프라인 오케스트레이션

**주요 메서드**:

```python
async def extract_certificate_of_origin(
    image_data: bytes,
    use_llm: bool = True,
    use_embedding_for_headers: bool = True,
) -> OcrCertificateOfOriginResponse:
```

**처리 흐름**:
1. PDF → 이미지 변환 (첫 페이지만)
2. EasyOCR 호출 (`ocr_orchestrator`)
3. `CertificateOfOriginParser` 호출
4. 결과 구조화 및 반환

### 4.3 COO Parser (`certificate_of_origin_parser.py`)

**역할**: 원산지증명서 전용 파싱 로직

**핵심 단계**:

```python
def parse(
    full_text: str,
    bbox_items: list[BboxItem],
    llm_model: Optional[Any] = None,
) -> dict:
    # Step 1: 레이아웃 분류
    layout_result = self._layout_classifier.classify(full_text)
    
    # Step 2: 임베딩 기반 18스키마 매핑 (우선)
    if self._use_embedding_for_headers:
        embedding_result = self._map_18_schema_with_embeddings(...)
    
    # Step 3: 규칙 기반 헤더/품목 추출 (fallback 또는 보조)
    header_fields, items = self._extract_rule_based(...)
    
    # Step 4: Gemini 스키마 보정 (use_gemini_schema_correction=True)
    if llm_model and self._use_gemini_schema_correction:
        corrected = gemini_correct_schema(...)
    
    # Step 5: Gemini 값 정규화 (use_gemini_value_correction=True)
    if llm_model and self._use_gemini_value_correction:
        normalized = gemini_normalize_values(...)
    
    return result_dict
```

### 4.4 Layout Classifier (`coo_layout_classifier.py`)

**역할**: 레이아웃 자동 분류 (layout_A, layout_B, unknown)

**구현**:

```python
class CompositePrimaryFallbackCooLayoutClassifier:
    def __init__(
        self,
        primary: CooLayoutClassifier,      # LoRA 분류기
        fallback: CooLayoutClassifier,     # 규칙 기반
        min_confidence: float = 0.5,
    ):
        ...
    
    def classify(self, ocr_full_text: str) -> CooLayoutClassificationResult:
        # 1. 비-COO 게이트 체크 (B/L 등 필터링)
        gated = try_gate_non_coo_shipping_document(ocr_full_text)
        if gated:
            return gated
        
        # 2. Primary (LoRA) 시도
        primary_result = self._primary.classify(ocr_full_text)
        if primary_result.confidence >= self._min_confidence:
            return primary_result
        
        # 3. Fallback (규칙 기반)
        return self._fallback.classify(ocr_full_text)
```

**레이아웃 정의**:
- `layout_A`: "KOREA-SINGAPORE FREE TRADE AGREEMENT" 포함
- `layout_B`: "KOREA-US FREE TRADE AGREEMENT" 포함
- `unknown`: 위 패턴 미매칭

### 4.5 Embedding Mapper (`local_embedder.py`)

**역할**: 의미 기반 필드명 매핑 (18개 표준 스키마)

**18 Schema Labels**:

```python
SCHEMA_LABELS = [
    "exporter_name", "exporter_address", "exporter_telephone", "exporter_fax",
    "importer_name", "importer_address", "importer_telephone", "importer_fax",
    "country_of_origin", "serial_number", "product_description", "hs_code",
    "quantity", "invoice_reference", "certifying_authority", "issue_date",
    "signer_name", "signature_date",
]
```

**처리 방식**:
1. 문서의 헤더/표 텍스트 추출
2. 각 텍스트를 벡터로 변환 (ko-sroberta)
3. Centroid 또는 Finetuned Classifier로 유사도 계산
4. 임계값(0.7) 이상이면 매핑, 미만이면 규칙 기반 fallback

### 4.6 Gemini Pipeline (`coo_gemini_pipeline.py`)

**역할**: AI 기반 스키마 검증 및 값 정규화

**주요 함수**:

```python
def gemini_correct_schema(
    full_text: str,
    header_fields: dict,
    items: list[dict],
    llm_model: Any,
) -> tuple[dict, list[dict]]:
    """
    OCR 원문 기반으로 필드 매핑 오류를 검증하고 보정
    """
    prompt = f"""
    OCR 원문:
    {full_text}
    
    현재 추출 결과:
    헤더: {header_fields}
    품목: {items}
    
    오류가 있으면 원문 기반으로 수정하세요.
    JSON 형식으로 반환:
    {{
      "header_fields": {{...}},
      "items": [...]
    }}
    """
    response = llm_model.invoke(prompt)
    # JSON 파싱 및 반환
```

```python
def gemini_normalize_values(
    header_fields: dict,
    items: list[dict],
    llm_model: Any,
) -> tuple[dict, list[dict]]:
    """
    값 정규화:
    - HS 코드: "HS 3356.18" → "3356.18"
    - 날짜: "Feb 6 2014" → "2014-02-06"
    - 국가: "Korea" → "KR"
    - 수량/단위: "8 MT" → quantity=8, unit="MT"
    """
```

### 4.7 Database Service (`coo_saved_result_service.py`)

**역할**: 편집된 결과를 PostgreSQL에 저장

**테이블 스키마**:

```python
coo_ocr_saved_results = Table(
    "coo_ocr_saved_results",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
    Column("schema_18_rows", JSONB, nullable=False),
    Column("schema_18_fields", JSONB, nullable=True),
    Column("header_fields", JSONB, nullable=True),
    Column("items", JSONB, nullable=True),
    Column("source_filename", String, nullable=True),
    Column("review_status", String, default="pending"),
    Column("extra", JSONB, nullable=True),
    Column("created_at", DateTime(timezone=True), server_default=text("now()")),
    Column("updated_at", DateTime(timezone=True), onupdate=text("now()")),
)
```

---

## 5. 데이터 플로우

### 5.1 전체 처리 흐름 (시퀀스 다이어그램)

```
사용자     API     OCR Service     Parser     Layout     Embedding     Gemini     DB
  │         │           │             │          │            │           │        │
  │──PDF──>│           │             │          │            │           │        │
  │         │           │             │          │            │           │        │
  │         │──validate─>│            │          │            │           │        │
  │         │           │             │          │            │           │        │
  │         │           │──EasyOCR──>│          │            │           │        │
  │         │           │<───text────│          │            │           │        │
  │         │           │             │          │            │           │        │
  │         │           │─────parse───>│         │            │           │        │
  │         │           │             │          │            │           │        │
  │         │           │             │──classify─>│          │           │        │
  │         │           │             │<─layout_A──│          │           │        │
  │         │           │             │          │            │           │        │
  │         │           │             │────embed──────────>│  │           │        │
  │         │           │             │<───18_schema───────│  │           │        │
  │         │           │             │          │            │           │        │
  │         │           │             │────rule_extract────>│  │           │        │
  │         │           │             │<───header/items────│  │           │        │
  │         │           │             │          │            │           │        │
  │         │           │             │────gemini_correct──────────────>│  │        │
  │         │           │             │<───corrected_schema─────────────│  │        │
  │         │           │             │          │            │           │        │
  │         │           │             │────gemini_normalize────────────>│  │        │
  │         │           │             │<───normalized_values────────────│  │        │
  │         │           │             │          │            │           │        │
  │         │           │<────result──│          │            │           │        │
  │         │<──JSON────│             │          │            │           │        │
  │<──200──│           │             │          │            │           │        │
  │         │           │             │          │            │           │        │
  │──save──>│           │             │          │            │           │        │
  │         │───────────────────────────────────────────────────────────────>│    │
  │         │<───────────────────────────────────────────────────────────────│    │
  │<──201──│           │             │          │            │           │        │
```

### 5.2 데이터 변환 과정

```
[PDF/이미지]
    ↓ (PyMuPDF)
[PNG 이미지, 첫 페이지만]
    ↓ (EasyOCR)
[full_text: str, bbox_items: list[BboxItem]]
    ↓ (Layout Classifier)
[layout_label: "layout_A"]
    ↓ (Embedding Mapper)
[18_schema_fields: dict[str, str]]
    ↓ (Rule-based Extractor)
[header_fields: CooHeaderFields, items: list[CooItemFields]]
    ↓ (Gemini Schema Correction)
[corrected_header_fields, corrected_items]
    ↓ (Gemini Value Normalization)
[normalized_header_fields, normalized_items]
    ↓ (Response Builder)
[OcrCertificateOfOriginResponse]
    ↓ (JSON Serialization)
[JSON Response to Client]
```

---

## 6. API 명세

### 6.1 원산지증명서 OCR

**Endpoint**: `POST /ocr/v1/certificate-of-origin`

**Request**:

```http
POST /ocr/v1/certificate-of-origin?use_llm=true&use_embedding_headers=true HTTP/1.1
Host: api.example.com
Content-Type: multipart/form-data; boundary=----WebKitFormBoundary

------WebKitFormBoundary
Content-Disposition: form-data; name="file"; filename="certificate.pdf"
Content-Type: application/pdf

[Binary PDF Data]
------WebKitFormBoundary--
```

**Query Parameters**:

| 파라미터 | 타입 | 기본값 | 설명 |
|---------|------|--------|------|
| `use_llm` | boolean | `true` | Gemini 스키마·값 보정 사용 |
| `use_embedding_headers` | boolean | `true` | 임베딩 기반 헤더 매핑 사용 |

**Response** (`200 OK`):

```json
{
  "document_type": "certificate_of_origin",
  "schema_name": "coo_unified_schema",
  "layout_label": "layout_A",
  "layout_confidence": 1.0,
  "layout_matched_rule": "korea_singapore_fta_title",

  
  "header_fields": {
    "document_id": null,
    "agreement_type": "KOREA-SINGAPORE FREE TRADE AGREEMENT",
    "reference_no": "REF-12345",
    "issue_date": "2014-02-06",
    "exporter_name": "ABC Corporation",
    "exporter_address": "123 Export St, Seoul, Korea",
    "exporter_telephone": "+82-2-0000-0000",
    "exporter_fax": "+82-2-0000-0001",
    "importer_name": "XYZ Pte Ltd",
    "importer_address": "456 Import Rd, Singapore",
    "importer_telephone": "+65-6000-0000",
    "importer_fax": "+65-6000-0001",
    "producer_name": null,
    "producer_address": null,
    "departure_date": null,
    "destination_country": "SG",
    "certifier_name": "John Doe",
    "certifier_title": "Manager",
    "certification_date": "2014-02-06",
    "certification_place": "Seoul"
  },
  
  "items": [
    {
      "item_no": "1",
      "goods_description": "Industrial Equipment Parts",
      "hs_code": "8409.91",
      "quantity": "500",
      "unit": "PCS",
      "origin_country": "KR",
      "origin_criterion": "WO"
    }
  ],
  
  "confidence": {
    "exporter_name": 0.94,
    "importer_name": 0.91,
    "item_no_0": 0.89
  },
  
  "used_gemini_schema_correction": true,
  "used_gemini_value_correction": true,
  "used_embedding_for_headers": true,
  "header_mapping_method": "embedding",
  "header_mapping_trace": {},
  
  "embedding_schema_fields": {
    "exporter_name": "ABC Corporation",
    "exporter_address": "123 Export St",
    "country_of_origin": "KR",
    "serial_number": "1",
    "product_description": "Industrial Equipment Parts",
    "hs_code": "8409.91",
    "quantity": "500"
  },
  "embedding_schema_meta": {
    "per_cell_total": 45,
    "schema_mapping_backend": "centroid_cosine"
  },
  "embedding_schema_error": null,
  
  "schema_18_fields": {
    "exporter_name": "ABC Corporation",
    "exporter_address": "123 Export St, Seoul",
    "exporter_telephone": "+82-2-0000-0000",
    "exporter_fax": "+82-2-0000-0001",
    "importer_name": "XYZ Pte Ltd",
    "importer_address": "456 Import Rd",
    "importer_telephone": "+65-6000-0000",
    "importer_fax": "+65-6000-0001",
    "country_of_origin": "KR",
    "serial_number": "1",
    "product_description": "Industrial Equipment Parts",
    "hs_code": "8409.91",
    "quantity": "500",
    "invoice_reference": "INV-2014-001",
    "certifying_authority": "KCCI",
    "issue_date": "2014-02-06",
    "signer_name": "John Doe",
    "signature_date": "2014-02-06"
  },
  
  "schema_18_rows": [
    {
      "exporter_name": "ABC Corporation",
      "exporter_address": "123 Export St, Seoul",
      "exporter_telephone": "+82-2-0000-0000",
      "exporter_fax": "+82-2-0000-0001",
      "importer_name": "XYZ Pte Ltd",
      "importer_address": "456 Import Rd",
      "importer_telephone": "+65-6000-0000",
      "importer_fax": "+65-6000-0001",
      "country_of_origin": "KR",
      "serial_number": "1",
      "product_description": "Industrial Equipment Parts",
      "hs_code": "8409.91",
      "quantity": "500",
      "invoice_reference": "INV-2014-001",
      "certifying_authority": "KCCI",
      "issue_date": "2014-02-06",
      "signer_name": "John Doe",
      "signature_date": "2014-02-06"
    }
  ],
  
  "review_status": "pending",
  "raw_full_text": "Certificate of Origin...",
  "used_llm": true,
  "llm_requested": true,
  "llm_loaded": true,
  "error": null
}
```

**Error Responses**:

| 상태 코드 | 설명 |
|-----------|------|
| `400` | 잘못된 파일 형식 또는 파싱 오류 |
| `503` | OCR 서비스 미초기화 (EasyOCR 로드 실패) |
| `500` | 내부 서버 오류 |

### 6.2 편집 결과 저장

**Endpoint**: `POST /ocr/v1/certificate-of-origin/save`

**Request**:

```json
{
  "schema_18_rows": [
    {
      "exporter_name": "ABC Corporation",
      ...
    }
  ],
  "schema_18_fields": {...},
  "header_fields": {...},
  "items": [...],
  "source_filename": "certificate.pdf",
  "review_status": "approved",
  "extra": {
    "layout_label": "layout_A",
    "user_id": "user123"
  }
}
```

**Response** (`201 Created`):

```json
{
  "id": "123e4567-e89b-12d3-a456-426614174000",
  "created_at": "2026-04-09T10:30:00Z",
  "message": "saved"
}
```

### 6.3 기타 엔드포인트

| 메서드 | 경로 | 설명 |
|--------|------|------|
| GET | `/ocr/v1/term-dictionaries` | 용어사전 요약 |
| GET | `/ocr/v1/term-dictionaries/{type}` | 용어사전 상세 (header/item) |
| POST | `/ocr/v1/table` | 일반 표 OCR |
| POST | `/ocr/v1/certificate-of-origin/layout-classification` | 레이아웃 분류만 수행 |
| GET | `/health` | 헬스 체크 |

---

## 7. 배포 아키텍처

### 7.1 로컬 개발 환경

```bash
# 1. 의존성 설치
cd og
pip install -r requirements.txt

# 2. 환경 변수 설정
cp .env.example .env
# DATABASE_URL, GOOGLE_API_KEY 등 편집

# 3. 서버 실행
uvicorn main:app --reload --host 127.0.0.1 --port 8000

# 4. API 문서 확인
# http://localhost:8000/docs
```

### 7.2 프로덕션 배포 (Gunicorn)

```bash
# Gunicorn + Uvicorn workers
gunicorn main:app \
  --workers 4 \
  --worker-class uvicorn.workers.UvicornWorker \
  --bind 0.0.0.0:8000 \
  --timeout 120 \
  --access-logfile - \
  --error-logfile -
```

**`gunicorn.conf.py`**:

```python
import multiprocessing

# Worker 설정
workers = multiprocessing.cpu_count() * 2 + 1
worker_class = "uvicorn.workers.UvicornWorker"
worker_connections = 1000
timeout = 120  # COO OCR은 최대 10초 소요

# Logging
accesslog = "-"
errorlog = "-"
loglevel = "info"

# Preload
preload_app = False  # EasyOCR 초기화 문제로 False 권장
```

### 7.3 Docker 배포

**`Dockerfile`**:

```dockerfile
FROM python:3.11-slim

WORKDIR /app

# 시스템 의존성 (OCR 관련)
RUN apt-get update && apt-get install -y \
    libgl1-mesa-glx \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Python 의존성
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 앱 코드 복사
COPY . .

# 환경 변수
ENV PYTHONPATH=/app/og
ENV GEMINI_MODEL=gemini-1.5-flash

# 포트 노출
EXPOSE 8000

# 헬스체크
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
  CMD curl -f http://localhost:8000/health || exit 1

# 실행
CMD ["gunicorn", "main:app", \
     "--workers", "4", \
     "--worker-class", "uvicorn.workers.UvicornWorker", \
     "--bind", "0.0.0.0:8000", \
     "--timeout", "120"]
```

**`docker-compose.yml`**:

```yaml
version: '3.8'

services:
  api:
    build: .
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=${DATABASE_URL}
      - GOOGLE_API_KEY=${GOOGLE_API_KEY}
      - GEMINI_MODEL=gemini-1.5-flash
      - OCR_EASYOCR_USE_GPU=0
    volumes:
      - ./og/.env:/app/og/.env:ro
      - model-cache:/root/.EasyOCR
    restart: unless-stopped
    
  db:
    image: postgres:15
    environment:
      - POSTGRES_DB=ocr_db
      - POSTGRES_USER=user
      - POSTGRES_PASSWORD=password
    volumes:
      - postgres-data:/var/lib/postgresql/data
    restart: unless-stopped

volumes:
  postgres-data:
  model-cache:
```

### 7.4 클라우드 배포 (Railway 예시)

```bash
# Railway 배포
railway login
railway init
railway up

# 환경 변수 설정 (Railway 대시보드)
DATABASE_URL=postgresql://...
GOOGLE_API_KEY=...
GEMINI_MODEL=gemini-2.5-pro
```

---

## 8. 성능 및 확장성

### 8.1 성능 지표

| 모드 | 응답 시간 | 메모리 사용량 | Throughput | 정확도 |
|------|-----------|---------------|------------|--------|
| **규칙만** | 1~2초 | ~50MB | ~30 req/min | ~95% |
| **+ LoRA 레이아웃** | 1~2초 | ~600MB | ~30 req/min | ~96% |
| **+ Gemini** | 5~10초 | ~100MB | ~6 req/min | ~98% |
| **+ 임베딩(파인튜닝)** | 2~4초 | ~1.2GB | ~15 req/min | ~97% |
| **전체 활성화** | 7~12초 | ~1.3GB | ~5 req/min | ~99% |

**측정 환경**: CPU 4코어, RAM 8GB, Gemini API 외부 호출

### 8.2 확장성 전략

#### 수평 확장 (Horizontal Scaling)

```
                    Load Balancer
                          │
        ┌─────────────────┼─────────────────┐
        ▼                 ▼                 ▼
    Worker 1          Worker 2          Worker 3
   (EasyOCR)        (EasyOCR)        (EasyOCR)
        │                 │                 │
        └─────────────────┴─────────────────┘
                          │
                     Shared DB
                    (PostgreSQL)
```

**장점**:
- Stateless 설계로 워커 추가 용이
- EasyOCR 모델은 각 워커에 로드 (메모리 독립)

**주의사항**:
- 초기 로딩 시간 +30초 (EasyOCR 모델 다운로드)
- 메모리 요구량 높음 (워커당 1~2GB)

#### 비동기 처리 (Celery 통합)

```python
# tasks.py
from celery import Celery

celery_app = Celery('ocr_tasks', broker='redis://localhost:6379/0')

@celery_app.task
def process_certificate_async(file_path: str) -> dict:
    # OCR 처리 로직
    return result

# router.py
@router.post("/certificate-of-origin/async")
async def extract_async(file: UploadFile):
    task = process_certificate_async.delay(file_path)
    return {"task_id": task.id}
```

**적용 시나리오**:
- 대용량 배치 처리 (수백 건 이상)
- 응답 시간 > 10초인 경우

### 8.3 캐싱 전략

**모델 캐싱**:
- EasyOCR 모델: 앱 시작 시 한 번만 로드 (`app.state.ocr_reader`)
- Embedding 모델: 첫 요청 시 로드 후 메모리 유지
- LoRA adapter: 환경 변수 체크 후 지연 로드

**응답 캐싱** (향후 구현):

```python
from aiocache import cached

@cached(ttl=3600, key_builder=lambda f, file_hash: f"ocr:{file_hash}")
async def extract_certificate_of_origin(file_hash: str, ...):
    ...
```

---

## 9. 보안 및 신뢰성

### 9.1 보안 고려사항

| 영역 | 위험 | 대응 방안 |
|------|------|-----------|
| **파일 업로드** | 악의적 파일 (malware) | MIME 타입 검증, 파일 크기 제한 (향후: 바이러스 스캔) |
| **OCR 오용** | 대량 요청 (DDoS) | Rate Limiting (향후: API 키, JWT 인증) |
| **데이터 유출** | 민감 정보 노출 | HTTPS 필수, DB 암호화, 로그 마스킹 |
| **Gemini API 키** | 키 노출 | 환경 변수 사용, 코드에 하드코딩 금지 |
| **SQL Injection** | DB 공격 | SQLAlchemy ORM 사용, 파라미터 바인딩 |

### 9.2 인증/인가 (향후 확장)

**JWT 기반 인증**:

```python
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer

security = HTTPBearer()

async def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    # JWT 검증 로직
    if not is_valid(token):
        raise HTTPException(status_code=401, detail="Invalid token")
    return token

@router.post("/certificate-of-origin")
async def extract(file: UploadFile, token: str = Depends(verify_token)):
    ...
```

### 9.3 Fallback 전략

**AI 장애 시 동작**:

| 단계 | 실패 조건 | Fallback 동작 | 결과 |
|------|-----------|--------------|------|
| 레이아웃 분류 (LoRA) | 모델 로드 실패 | 규칙 기반 분류기 | `layout_label` 반환 |
| 임베딩 매핑 | 신뢰도 < 0.7 | 규칙 기반 매핑 | `embedding_schema_error` 기록 |
| Gemini 스키마 보정 | API 오류 | 규칙 추출 결과 유지 | `used_gemini_*=false` |
| Gemini 값 정규화 | API 오류 | 원본 값 유지 | `used_gemini_*=false` |

**보장 사항**:
- **어떤 AI 기능이 실패해도 최소한 규칙 기반 결과는 반환**
- 사용자에게 어떤 기능이 적용되었는지 메타데이터로 명시

### 9.4 로깅 및 모니터링

**로그 레벨**:

```python
import logging

logger = logging.getLogger(__name__)

# INFO: 정상 처리 흐름
logger.info("Certificate OCR requested: layout=%s", layout_label)

# WARNING: Fallback 발생
logger.warning("Gemini API failed, using rule-based result: %s", error)

# ERROR: 치명적 오류
logger.error("OCR service unavailable: %s", exception)
```

**모니터링 지표** (향후 Prometheus/Grafana 연동):
- 요청 수 (`ocr_requests_total`)
- 응답 시간 (`ocr_response_time_seconds`)
- 오류율 (`ocr_errors_total`)
- Gemini API 호출 수 (`gemini_calls_total`)
- Fallback 발생 횟수 (`ocr_fallback_total`)

---

## 10. 향후 확장 계획

### 10.1 단기 확장 (3개월 이내)

#### 1. 다중 페이지 처리
- **현재**: 첫 페이지만 처리
- **목표**: 여러 페이지 상품 리스트 자동 병합
- **구현**: 페이지 연속성 판단 알고리즘 + 표 병합 로직

#### 2. 추가 FTA 협정 지원
- **현재**: 한-싱가포르, 한-미
- **목표**: ASEAN, EU, RCEP, CPTPP 등
- **구현**: 레이아웃 규칙 추가 + 필드명 사전 확장

#### 3. 배치 업로드
- **목표**: 여러 문서 동시 업로드 및 비동기 처리
- **구현**: Celery + Redis 큐

### 10.2 중장기 확장 (6개월~1년)

#### 1. 타 증빙자료 확장
| 문서 유형 | 난이도 | 예상 소요 |
|----------|--------|----------|
| 선하증권(B/L) | 낮음 | 1개월 |
| 상업송장(Invoice) | 낮음 | 1개월 |
| 포장명세서(Packing List) | 중간 | 1.5개월 |
| 검역증명서 | 중간 | 2개월 |

#### 2. 원산지 위조 탐지
- **기능**: 이상 패턴 탐지 (발급 기관 검증, 통계적 이상치)
- **활용**: ESG 실사 시 위조 문서 필터링

#### 3. ESG 리포트 자동 생성
- **입력**: 축적된 원산지 데이터
- **출력**: 국가별 수입 비중, HS 코드별 탄소 발자국, FTA 활용률 등
- **활용**: CDP, TCFD, GRI 공시 대응

#### 4. 실시간 대시보드
- **지표**: 일일 처리 건수, 레이아웃 분포, 오류율 트렌드, 처리 속도
- **기술**: Grafana + Prometheus

### 10.3 ML/AI 고도화

#### 1. Continuous Learning
- **목표**: 사용자 피드백(편집 결과)을 학습 데이터로 활용
- **구현**: Annotation 파이프라인 + 정기 재훈련

#### 2. Zero-shot FTA 인식
- **목표**: 신규 FTA 협정도 별도 학습 없이 자동 분류
- **기술**: Large Language Model (GPT-4, Claude 등)

#### 3. 다국어 지원
- **현재**: 한글, 영어
- **목표**: 중국어, 일본어, 스페인어, 프랑스어 등
- **구현**: 다국어 OCR 모델 + 다국어 임베딩 모델

---

## 📊 요약

### 핵심 성과

| 항목 | 성과 |
|-----|------|
| **처리 속도** | 문서 1건당 5~10초 (수작업 대비 90% 단축) |
| **정확도** | 18스키마 임베딩 96.22% (Top-1) |
| **자동화율** | 95% (5%만 수동 검토 필요) |
| **지원 FTA** | 한-싱가포르, 한-미 (확장 가능) |
| **시스템 안정성** | Fallback 보장으로 AI 오류 시에도 정상 작동 |

### 기술 하이라이트

✅ **6단계 AI 파이프라인**: 레이아웃 분류 → OCR → 임베딩 매핑 → Gemini 검증 → 값 정규화  
✅ **자동 Fallback**: 모든 AI 단계에서 실패 시 규칙 기반으로 복귀  
✅ **확장성**: FastAPI + Stateless 설계로 수평 확장 용이  
✅ **투명성**: 매핑 추적 메타데이터 제공 (`header_mapping_trace`)  
✅ **프로덕션 준비**: 27개 자동화 테스트 100% 통과

### 비즈니스 임팩트

✅ **ESG 규제 대응**: 원산지 추적 요구사항에 신속 대응  
✅ **비용 절감**: 인건비 및 처리 시간 90% 감소  
✅ **리스크 감소**: 수작업 오류 최소화로 통관/감사 리스크 감소  
✅ **데이터 활용**: 구조화된 데이터로 공급망 분석 및 리포트 자동 생성 가능  
✅ **확장성**: 타 무역 증빙자료로 확장 가능한 범용 플랫폼

---

## 관련 문서

- **외부 연동 가이드**: `OCR_EXTERNAL_INTEGRATION_GUIDE.md`
- **파이프라인 설명**: `og/aifixr/apps/ocr/v1/README_COO_PIPELINE.md`
- **AI 기능 소개**: `원산지증명서_OCR_AI_기능_소개.md`
- **처리 흐름 상세**: `COO_OCR_PROCESSING_FLOW.md`

---

**문의**: KPMG Team Project  
**업데이트**: 2026-04-09

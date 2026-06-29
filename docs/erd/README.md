# ERD Documentation

이 폴더는 kj 시스템의 데이터베이스 스키마 문서화 자료입니다.

## 📁 폴더 구조

```
erd/
├── domains/              # 도메인별 분리된 DBML (Gemini 분석용)
│   ├── supply_chain.dbml
│   ├── data_mgmt.dbml
│   ├── pcf.dbml
│   ├── iam.dbml
│   ├── invitation.dbml
│   ├── notification.dbml
│   └── data_contract.dbml
│
├── SYSTEM_OVERVIEW.md    # 시스템 전체 구조 설명 (이 문서 먼저 읽기!)
│
├── 생성 스크립트/
│   ├── dump_erd_ddl.py                  # 전체 SQL DDL
│   ├── dump_dbdiagram_dbml.py           # 전체 DBML
│   ├── dump_dbdiagram_summary_dbml.py   # PK+FK만 DBML
│   ├── dump_overview_erd_ddl.py         # 핵심 테이블 SQL
│   ├── dump_overview_erd_dbml.py        # 핵심 테이블 DBML
│   ├── dump_overview_mermaid.py         # 핵심 테이블 Mermaid
│   └── dump_by_domain_dbml.py           # 도메인별 분리 DBML
│
└── 생성 파일/
    ├── erd_schema.sql           # 전체 스키마 SQL (ERD Cloud용)
    ├── erd_dbdiagram.dbml       # 전체 스키마 DBML (dbdiagram용)
    ├── erd_overview.sql         # 핵심 테이블 SQL
    ├── erd_overview.dbml        # 핵심 테이블 DBML
    └── erd_overview.mmd         # 핵심 테이블 Mermaid
```

---

## 🚀 빠른 시작

### 1. 시스템 이해하기
먼저 **`SYSTEM_OVERVIEW.md`** 읽기 → 전체 구조 파악

### 2. 시각화 보기
- **Mermaid** (GitHub/Markdown): `erd_overview.mmd` 내용을 복사해서 ```mermaid 블록에 붙여넣기
- **dbdiagram.io**: `erd_overview.dbml` 내용을 에디터에 붙여넣기
- **ERD Cloud**: `erd_overview.sql` 내용을 SQL 임포트에 붙여넣기

### 3. 도메인별 상세 분석
`domains/` 폴더의 각 `.dbml` 파일을 Gemini에 업로드해서 요약 요청

---

## 📊 스키마 통계

| 구분 | 테이블 수 | 파일 크기 |
|------|----------|----------|
| **전체** | 63개 + 3개 (gateway/alembic) | 1287줄 (SQL) |
| **핵심만** | 19개 | 379줄 (SQL) |

### 도메인별 분포

| 도메인 | 테이블 | 비중 |
|--------|--------|------|
| data_mgmt | 27 | 43% |
| supply_chain | 15 | 24% |
| pcf | 6 | 10% |
| iam | 6 | 10% |
| notification | 5 | 8% |
| invitation | 3 | 5% |
| data_contract | 1 | 2% |

---

## 🔧 스크립트 사용법

### 전체 스키마 생성 (ERD Cloud용)
```powershell
cd kj/erd
python dump_erd_ddl.py > erd_schema.sql
```

### 전체 스키마 생성 (dbdiagram용)
```powershell
python dump_dbdiagram_dbml.py > erd_dbdiagram.dbml
```

### 개요 생성 (핵심 19개 테이블)
```powershell
python dump_overview_mermaid.py > erd_overview.mmd
python dump_overview_erd_dbml.py > erd_overview.dbml
python dump_overview_erd_ddl.py > erd_overview.sql
```

### 도메인별 분리 (Gemini 분석용)
```powershell
python dump_by_domain_dbml.py
# → domains/*.dbml 생성
```

---

## 🤖 Gemini 분석 가이드

### 1단계: 전체 개요 이해
**업로드**: `SYSTEM_OVERVIEW.md`

**프롬프트**:
```
이 시스템의 전체 구조를 읽고 다음을 요약해주세요:
1. 시스템의 핵심 목적
2. 7개 도메인의 역할과 상호 의존 관계
3. 주요 비즈니스 흐름 3가지
```

### 2단계: 도메인별 상세 분석
**업로드**: `domains/supply_chain.dbml` (또는 다른 도메인)

**프롬프트**:
```
이 ERD는 [supply_chain] 도메인입니다.

1. 이 도메인의 핵심 책임과 역할을 3-5줄로 요약해주세요.
2. 주요 테이블 간 관계와 데이터 흐름을 설명해주세요.
3. Cross-domain references 섹션을 보고 다른 도메인과의 의존 관계를 정리해주세요.
4. 테이블 구조에서 발견한 패턴이나 개선 제안이 있다면 알려주세요.
```

### 3단계: 도메인 간 통합 분석
**업로드**: 여러 도메인 파일 동시 업로드

**프롬프트**:
```
supply_chain, data_mgmt, pcf 도메인의 ERD를 보고:
1. 이 3개 도메인이 어떻게 협력하여 PCF 산정을 완성하는지 설명해주세요.
2. 데이터 흐름을 단계별로 정리해주세요.
3. 순환 참조나 병목이 될 만한 부분이 있는지 검토해주세요.
```

---

## 📝 주요 개념

### 스코프 체계
모든 데이터는 다음 축으로 구분됩니다:
- **프로젝트**: `project_id` (최상위 격리)
- **제품**: `product_id`, `product_variant_id`
- **공급망**: `supplier_id`, `supply_chain_node_id`, `tier`
- **시간**: `reporting_year`, `reporting_month`
- **주체**: `owner_type` ('opr' | 'sup')

### 공급망 트리
```
Tier 0 (원청)
  └─ Tier 1 (1차 협력사)
      └─ Tier 2 (2차 협력사)
          └─ Tier 3 (3차 협력사)
              └─ ...
```

각 노드는 `opr_supply_chain_nodes` 테이블의 한 행이며,
`supply_chain_node_id` (부모 FK)로 트리 구조 형성.

---

## 🔄 스키마 업데이트 시

1. ORM 모델 수정 (`aifixr/apps/*/v1/models/bases/`)
2. Alembic 마이그레이션 생성
3. ERD 재생성:
   ```powershell
   cd kj/erd
   python dump_by_domain_dbml.py          # 도메인별
   python dump_dbdiagram_dbml.py > erd_dbdiagram.dbml  # 전체
   python dump_overview_mermaid.py > erd_overview.mmd  # 개요
   ```

---

## 📌 참고 링크

- **dbdiagram.io**: https://dbdiagram.io/
- **ERD Cloud**: https://www.erdcloud.com/
- **Mermaid ERD**: https://mermaid.js.org/syntax/entityRelationshipDiagram.html

# data_mgmt — 수동 시드 데이터

Alembic 마이그레이션과 별도로, 로컬·개발 DB에 **원청 법인 마스터** 등을 넣을 때 쓰는 SQL·스크립트입니다.

## 포함 파일

| 파일 | 설명 |
|------|------|
| `seed_opr_company_org_dev.sql` | `opr_company_orgs` 개발용 법인 1건 (psql 등으로 실행) |
| `run_seed_opr_company_org_dev.py` | 위와 동일 데이터를 Python(psycopg)으로 INSERT 또는 UPDATE |
| `seed_opr_workplaces_product_a_dev.sql` | 카탈로그 `prodA`(`opr_products.code = prodA`)에 연결된 원청 사업장 5건 |
| `run_seed_opr_workplaces_product_a_dev.py` | 위 사업장 시드를 Python으로 INSERT 또는 UPDATE |
| `seed_opr_equipments_product_a_dev.sql` | prodA 사업장 5곳에 묶인 원청 설비 5건 (보고 2026-01 고정, psql) |
| `run_seed_opr_equipments_product_a_dev.py` | 위와 동일 설비; 실행 시점 연·월로 upsert |

`opr_contacts`(원청 담당자)는 개발 시 **생략해도 되며**, 본 폴더에는 전용 시드가 없다.

## 실행 방법 (Python)

저장소 루트의 **`kj`** 디렉터리에서 실행합니다.

```bash
cd kj
python aifixr/apps/data_mgmt/data/run_seed_opr_company_org_dev.py
python aifixr/apps/data_mgmt/data/run_seed_opr_workplaces_product_a_dev.py
python aifixr/apps/data_mgmt/data/run_seed_opr_equipments_product_a_dev.py
```

- **`kj/.env`**에 `DATABASE_URL`이 있어야 합니다. (`postgresql+asyncpg://` 형식이면 스크립트가 `postgresql://`로 치환합니다.)
- 의존성: `python-dotenv`, `psycopg` (`pip install python-dotenv "psycopg[binary]"`)

## 실행 방법 (SQL)

```bash
cd kj
psql "$DATABASE_URL" -f aifixr/apps/data_mgmt/data/seed_opr_company_org_dev.sql
psql "$DATABASE_URL" -f aifixr/apps/data_mgmt/data/seed_opr_workplaces_product_a_dev.sql
psql "$DATABASE_URL" -f aifixr/apps/data_mgmt/data/seed_opr_equipments_product_a_dev.sql
```

(Windows PowerShell 등에서는 `DATABASE_URL` 환경 변수 설정 방식에 맞게 조정하세요.)

## 권장 실행 순서

원청 로그인·프로필(`opr_profiles`)이 **`opr_company_org_id`**로 법인을 참조하므로, 법인 마스터를 먼저 두는 것이 안전합니다.

1. **법인 마스터** (본 폴더)  
   `run_seed_opr_company_org_dev.py` 또는 `seed_opr_company_org_dev.sql`
2. **prodA + 원청 사업장 5곳** (본 폴더, `opr_workplaces.product_id`·`business_reg_no` 마이그레이션 적용 후)  
   `run_seed_opr_workplaces_product_a_dev.py` 또는 `seed_opr_workplaces_product_a_dev.sql`  
   — `opr_products`에 `code = prodA`가 없으면 `name/code prodA`로 생성한 뒤, 법인(124-81-50000)과 묶어 사업장(종사업장별 `business_reg_no` 포함)을 넣는다. (`seed_project_supply_chain` 등으로 prodA가 이미 있으면 그 행에 연결된다.)
3. **원청 설비(선택)** — `opr_equipments` 관련 마이그레이션 적용 후.  
   `run_seed_opr_equipments_product_a_dev.py` 또는 `seed_opr_equipments_product_a_dev.sql`  
   (SQL은 **2026년 1월** 보고 기준으로만 삽입; Python은 실행 달의 연·월로 upsert)
4. **원청 개발 계정** (IAM)  
   `python aifixr/apps/iam/data/run_seed_opr_dev_logins.py`  
   또는 `psql ... -f aifixr/apps/iam/data/seed_opr_dev_logins.sql`

IAM 시드는 사업자번호 **`124-81-50000`**(숫자만 정규화 시 `1248150000`)으로 같은 법인 행을 찾아 `opr_profiles`에 연결합니다.  
data_mgmt 시드를 먼저 실행하면 주소·대표자 등 전체 컬럼이 채워지고, IAM만 먼저 실행하면 `opr_company_orgs`에 회사명·사업자번호만 있는 최소 행이 생길 수 있습니다.

## 동작 요약 (`run_seed_opr_company_org_dev.py`)

- 동일 사업자등록번호(숫자만 비교) 행이 **없으면** INSERT  
- **있으면** 시드에 정의된 필드로 UPDATE (개발 DB 내용 갱신용)

## 동작 요약 (`run_seed_opr_workplaces_product_a_dev.py`)

- **원청 법인 마스터**만 `124-81-50000`(숫자열 `1248150000`)으로 `opr_company_orgs`에서 조회한다. **모든 사업장**이 이 **한 법인**에 `opr_company_org_id`로 묶인다.
- 사업장별 `business_reg_no`는 본점과 달라도 되며, **표시·식별용**일 뿐이며 법인 FK를 바꾸지 않는다.
- `(opr_company_org_id, product_id, workplace_no)` 가 같으면 **UPDATE**(재실행 시에도 `opr_company_org_id`를 다시 써서 원청 고정), 아니면 **INSERT**

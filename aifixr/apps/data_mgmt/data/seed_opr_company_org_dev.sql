-- =============================================================================
-- 원청 법인 마스터(opr_company_orgs) 개발용 시드 — Alembic 아님, 수동 실행용
-- =============================================================================
--
-- 대상 DB: KJ PostgreSQL (테이블 opr_company_orgs 존재 후 실행)
--
-- 내용: 개발용 원청사 법인 1건 (사업자번호 숫자열이 같으면 이미 있으면 INSERT 생략)
--
-- 권장 순서:
--   1) 본 파일 (또는 run_seed_opr_company_org_dev.py)
--   2) aifixr/apps/iam/data/seed_opr_dev_logins.sql — 같은 사업자번호로 opr_profiles FK 연결
--
-- 실행 예 (kj 디렉터리에서):
--   psql "$DATABASE_URL" -f aifixr/apps/data_mgmt/data/seed_opr_company_org_dev.sql
-- =============================================================================

BEGIN;

INSERT INTO opr_company_orgs (
  company_name,
  business_reg_no,
  country,
  address,
  duns_number,
  tax_id,
  website_url,
  rep_name,
  rep_email,
  rep_contact
)
SELECT
  '원청사',
  '124-81-50000',
  '대한민국',
  '경기도 용인시 기흥구 공세로 150-20',
  '68-742-0000',
  'KR1248150000',
  'https://www.samsungsdi.co.kr',
  '김원청',
  'sdi.contact@samsung.com',
  '031-210-7114'
WHERE NOT EXISTS (
  SELECT 1
  FROM opr_company_orgs o
  WHERE regexp_replace(coalesce(o.business_reg_no, ''), '[^0-9]', '', 'g') = '1248150000'
);

COMMIT;

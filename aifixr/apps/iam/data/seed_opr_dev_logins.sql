-- =============================================================================
-- 원청(Opr) 개발용 로그인 시드 — Alembic 아님, 수동 실행용
-- =============================================================================
--
-- 대상 DB: KJ PostgreSQL (users, opr_profiles, opr_company_orgs, opr_employee_id_counters — Alembic l6m7n8o9p0q1 후 실행)
--
-- 사번(employee_id): OPR-{ESG|PUR}-{일련}. SQL 시드는 고정값 삽입 후 아래에서
--   opr_employee_id_counters 를 프로필 기준 최댓값으로 맞춘다(자동 채번과 동기화).
--   자동 채번만 쓰려면 run_seed_opr_dev_logins.py 권장.
--
-- 평문 비밀번호 (개발 전용):
--   aifixr0930@gmail.com → 1  (구매 purchase, 프로필: 박구매 / OPR-PUR-01)
--   opr@gmail.com → 1  (ESG esg, 프로필: 김지속 / OPR-ESG-01)
--
-- password_hash: passlib bcrypt (signup_service._hash_password 와 동일 계열)
--   생성일 기준 해시 — 재생성하려면:
--     python -c "from passlib.hash import bcrypt; print(bcrypt.hash('1'))"
--
-- 주의:
--   - 동일 login_id 가 이미 있으면 users INSERT 가 실패합니다. 필요 시 먼저 삭제하거나 수정하세요.
--   - opr_profiles 는 user_id UNIQUE 이므로, users 만 있고 profile 없으면 아래 profile INSERT 만 실행해도 됩니다.
--   - 법인은 opr_company_orgs 에 한 번만 두고, opr_profiles 는 opr_company_org_id 로 참조합니다.
--   - 법인 전체 필드는 aifixr/apps/data_mgmt/data/seed_opr_company_org_dev.sql 을 먼저 실행하는 것을 권장합니다.
--
-- 실행 예 (psql):
--   psql "$DATABASE_URL" -f aifixr/apps/iam/data/seed_opr_dev_logins.sql
-- =============================================================================

BEGIN;

-- ---------------------------------------------------------------------------
-- 공통 법인 (사업자번호 숫자만 일치 시 기존 행 재사용)
-- ---------------------------------------------------------------------------
INSERT INTO opr_company_orgs (company_name, business_reg_no)
SELECT '원청사', '124-81-50000'
WHERE NOT EXISTS (
  SELECT 1
  FROM opr_company_orgs o
  WHERE regexp_replace(coalesce(o.business_reg_no, ''), '[^0-9]', '', 'g') = '1248150000'
);

-- ---------------------------------------------------------------------------
-- 구매팀 — aifixr0930@gmail.com / 비밀번호: 1
-- ---------------------------------------------------------------------------
INSERT INTO users (login_id, password_hash, user_type, is_active)
VALUES (
  'aifixr0930@gmail.com',
  '$2b$12$.OYYhQQZhYqOnsZloIhtue/N16deWFT5SmNKFcehwdjkCq7IEiwgC',
  'opr',
  TRUE
);

INSERT INTO opr_profiles (
  user_id,
  opr_company_org_id,
  employee_id,
  department,
  department_name,
  position,
  name,
  email,
  contact
)
SELECT
  u.id,
  o.id,
  'OPR-PUR-01',
  'purchase',
  '구매팀',
  '매니저',
  '박구매',
  'aifixr0930@gmail.com',
  '010-1111-2222'
FROM users u
CROSS JOIN LATERAL (
  SELECT id
  FROM opr_company_orgs
  WHERE regexp_replace(coalesce(business_reg_no, ''), '[^0-9]', '', 'g') = '1248150000'
  ORDER BY id
  LIMIT 1
) o
WHERE u.login_id = 'aifixr0930@gmail.com';

-- ---------------------------------------------------------------------------
-- ESG팀 — opr@gmail.com / 비밀번호: 1
-- ---------------------------------------------------------------------------
INSERT INTO users (login_id, password_hash, user_type, is_active)
VALUES (
  'opr@gmail.com',
  '$2b$12$.OYYhQQZhYqOnsZloIhtue/N16deWFT5SmNKFcehwdjkCq7IEiwgC',
  'opr',
  TRUE
);

INSERT INTO opr_profiles (
  user_id,
  opr_company_org_id,
  employee_id,
  department,
  department_name,
  position,
  name,
  email,
  contact
)
SELECT
  u.id,
  o.id,
  'OPR-ESG-01',
  'esg',
  'ESG팀',
  '팀장',
  '김지속',
  'opr@gmail.com',
  '010-1234-5678'
FROM users u
CROSS JOIN LATERAL (
  SELECT id
  FROM opr_company_orgs
  WHERE regexp_replace(coalesce(business_reg_no, ''), '[^0-9]', '', 'g') = '1248150000'
  ORDER BY id
  LIMIT 1
) o
WHERE u.login_id = 'opr@gmail.com';

-- 자동 채번 카운터 동기화 (마이그레이션 l6m7n8o9p0q1 이 적용된 DB에서만 존재)
INSERT INTO opr_employee_id_counters (scope_key, last_serial)
VALUES
(
  'PUR',
  COALESCE(
    (SELECT MAX((regexp_match(employee_id, '^OPR-PUR-([0-9]+)$'))[1]::int)
     FROM opr_profiles),
    0
  )
),
(
  'ESG',
  COALESCE(
    (SELECT MAX((regexp_match(employee_id, '^OPR-ESG-([0-9]+)$'))[1]::int)
     FROM opr_profiles),
    0
  )
)
ON CONFLICT (scope_key) DO UPDATE SET
  last_serial = GREATEST(
    opr_employee_id_counters.last_serial,
    EXCLUDED.last_serial
  ),
  updated_at = now();

COMMIT;

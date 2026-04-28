-- =============================================================================
-- 원청 사업장(opr_workplaces) 개발용 시드 — 카탈로그 prodA 전용 5개 사업장
-- =============================================================================
--
-- 전제:
--   - opr_company_orgs 에 법인 124-81-50000(숫자열 1248150000) 행 존재 — 먼저 seed_opr_company_org_dev.sql 권장
--   - Alembic 반영으로 opr_workplaces.product_id, business_reg_no 컬럼 존재
--
-- 연결: 모든 사업장의 opr_company_org_id 는 위 원청 법인 마스터 한 건뿐이다.
--       각 행의 business_reg_no(124-85-xxxxx 등)는 종사업장 번호 표시용이며 법인 FK와 무관하다.
--
-- 동작:
--   - opr_products 에 code = 'prodA' 가 없으면 INSERT (공급망 시드와 동일)
--   - (법인 id, 제품 id, 종사업장번호) 기준으로 없을 때만 사업장 INSERT (재실행 안전)
--
-- 실행 예:
--   psql "$DATABASE_URL" -f aifixr/apps/data_mgmt/data/seed_opr_workplaces_product_a_dev.sql
-- =============================================================================

BEGIN;

INSERT INTO opr_products (name, code)
SELECT 'prodA', 'prodA'
WHERE NOT EXISTS (SELECT 1 FROM opr_products WHERE code = 'prodA');

-- 구미 0004
INSERT INTO opr_workplaces (
  opr_company_org_id, product_id, business_reg_no, workplace_no, workplace_name,
  country, address, rep_name, rep_email, rep_contact
)
SELECT o.id, p.id, '124-85-44444', '0004', '원청사 구미공장',
  '대한민국', '경상북도 구미시 1공단로 244',
  '강소재', 'gumi.factory@samsung.com', '054-460-1114'
FROM (SELECT id FROM opr_company_orgs WHERE regexp_replace(coalesce(business_reg_no, ''), '[^0-9]', '', 'g') = '1248150000' ORDER BY id LIMIT 1) o
CROSS JOIN (SELECT id FROM opr_products WHERE code = 'prodA' ORDER BY id LIMIT 1) p
WHERE NOT EXISTS (
  SELECT 1 FROM opr_workplaces w
  WHERE w.opr_company_org_id = o.id AND w.product_id = p.id AND w.workplace_no = '0004'
);

-- 청주 0003
INSERT INTO opr_workplaces (
  opr_company_org_id, product_id, business_reg_no, workplace_no, workplace_name,
  country, address, rep_name, rep_email, rep_contact
)
SELECT o.id, p.id, '124-85-33333', '0003', '원청사 청주공장',
  '대한민국', '충청북도 청주시 흥덕구 산단로 150',
  '최믹싱', 'cheongju.factory@samsung.com', '043-261-7114'
FROM (SELECT id FROM opr_company_orgs WHERE regexp_replace(coalesce(business_reg_no, ''), '[^0-9]', '', 'g') = '1248150000' ORDER BY id LIMIT 1) o
CROSS JOIN (SELECT id FROM opr_products WHERE code = 'prodA' ORDER BY id LIMIT 1) p
WHERE NOT EXISTS (
  SELECT 1 FROM opr_workplaces w
  WHERE w.opr_company_org_id = o.id AND w.product_id = p.id AND w.workplace_no = '0003'
);

-- 울산 0001
INSERT INTO opr_workplaces (
  opr_company_org_id, product_id, business_reg_no, workplace_no, workplace_name,
  country, address, rep_name, rep_email, rep_contact
)
SELECT o.id, p.id, '124-85-11111', '0001', '원청사 울산공장',
  '대한민국', '울산광역시 울주군 삼남면 반구대로 163',
  '임극판', 'ulsan.factory@samsung.com', '052-209-7000'
FROM (SELECT id FROM opr_company_orgs WHERE regexp_replace(coalesce(business_reg_no, ''), '[^0-9]', '', 'g') = '1248150000' ORDER BY id LIMIT 1) o
CROSS JOIN (SELECT id FROM opr_products WHERE code = 'prodA' ORDER BY id LIMIT 1) p
WHERE NOT EXISTS (
  SELECT 1 FROM opr_workplaces w
  WHERE w.opr_company_org_id = o.id AND w.product_id = p.id AND w.workplace_no = '0001'
);

-- 천안 0002
INSERT INTO opr_workplaces (
  opr_company_org_id, product_id, business_reg_no, workplace_no, workplace_name,
  country, address, rep_name, rep_email, rep_contact
)
SELECT o.id, p.id, '124-85-22222', '0002', '원청사 천안공장',
  '대한민국', '충청남도 천안시 서북구 번영로 467',
  '박조립', 'cheonan.factory@samsung.com', '041-560-3114'
FROM (SELECT id FROM opr_company_orgs WHERE regexp_replace(coalesce(business_reg_no, ''), '[^0-9]', '', 'g') = '1248150000' ORDER BY id LIMIT 1) o
CROSS JOIN (SELECT id FROM opr_products WHERE code = 'prodA' ORDER BY id LIMIT 1) p
WHERE NOT EXISTS (
  SELECT 1 FROM opr_workplaces w
  WHERE w.opr_company_org_id = o.id AND w.product_id = p.id AND w.workplace_no = '0002'
);

-- 수원 본사 0005
INSERT INTO opr_workplaces (
  opr_company_org_id, product_id, business_reg_no, workplace_no, workplace_name,
  country, address, rep_name, rep_email, rep_contact
)
SELECT o.id, p.id, '124-81-50000', '0005', '원청사 수원본사',
  '대한민국', '경기도 용인시 기흥구 공세로 150-20',
  '정검사', 'suwon.center@samsung.com', '031-210-7114'
FROM (SELECT id FROM opr_company_orgs WHERE regexp_replace(coalesce(business_reg_no, ''), '[^0-9]', '', 'g') = '1248150000' ORDER BY id LIMIT 1) o
CROSS JOIN (SELECT id FROM opr_products WHERE code = 'prodA' ORDER BY id LIMIT 1) p
WHERE NOT EXISTS (
  SELECT 1 FROM opr_workplaces w
  WHERE w.opr_company_org_id = o.id AND w.product_id = p.id AND w.workplace_no = '0005'
);

COMMIT;

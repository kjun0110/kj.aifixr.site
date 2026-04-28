-- =============================================================================
-- 원청 설비(opr_equipments) 개발용 시드 — prodA 사업장 5곳에 연결된 설비 5건
-- =============================================================================
--
-- 전제:
--   - opr_equipments: opr_workplace_id, equipment_* 컬럼 (보고 연·월 컬럼 없음)
--   - seed_opr_workplaces_product_a_dev.sql (또는 동등 Python 시드) 로 사업장·prodA 존재
--
-- 동작:
--   - (opr_workplace_id, equipment_no) 가 없을 때만 INSERT
--
-- 실행 예:
--   psql "$DATABASE_URL" -f aifixr/apps/data_mgmt/data/seed_opr_equipments_product_a_dev.sql
-- =============================================================================

BEGIN;

-- 원청사 구미공장 — OPR-GM-PP-001
INSERT INTO opr_equipments (
  opr_workplace_id,
  equipment_type, process_name, equipment_no, equipment_name
)
SELECT s.wp_id,
  '원료 처리 설비', '소성가공', 'OPR-GM-PP-001', '파우더 피딩 시스템'
FROM (
  SELECT w.id AS wp_id
  FROM opr_workplaces w
  INNER JOIN (
    SELECT id FROM opr_company_orgs
    WHERE regexp_replace(coalesce(business_reg_no, ''), '[^0-9]', '', 'g') = '1248150000'
    ORDER BY id LIMIT 1
  ) o ON o.id = w.opr_company_org_id
  INNER JOIN (
    SELECT id FROM opr_products WHERE code = 'prodA' ORDER BY id LIMIT 1
  ) p ON p.id = w.product_id
  WHERE btrim(w.workplace_name) = btrim('원청사 구미공장')
  ORDER BY w.id
  LIMIT 1
) s
WHERE NOT EXISTS (
  SELECT 1 FROM opr_equipments e
  WHERE e.opr_workplace_id = s.wp_id
    AND e.equipment_no = 'OPR-GM-PP-001'
);

-- 원청사 청주공장 — OPR-CJ-MX-002
INSERT INTO opr_equipments (
  opr_workplace_id,
  equipment_type, process_name, equipment_no, equipment_name
)
SELECT s.wp_id,
  '슬러리 제조 설비', '믹싱(Mixing)', 'OPR-CJ-MX-002', '고점도 행성식 믹서 02호기'
FROM (
  SELECT w.id AS wp_id
  FROM opr_workplaces w
  INNER JOIN (
    SELECT id FROM opr_company_orgs
    WHERE regexp_replace(coalesce(business_reg_no, ''), '[^0-9]', '', 'g') = '1248150000'
    ORDER BY id LIMIT 1
  ) o ON o.id = w.opr_company_org_id
  INNER JOIN (
    SELECT id FROM opr_products WHERE code = 'prodA' ORDER BY id LIMIT 1
  ) p ON p.id = w.product_id
  WHERE btrim(w.workplace_name) = btrim('원청사 청주공장')
  ORDER BY w.id
  LIMIT 1
) s
WHERE NOT EXISTS (
  SELECT 1 FROM opr_equipments e
  WHERE e.opr_workplace_id = s.wp_id
    AND e.equipment_no = 'OPR-CJ-MX-002'
);

-- 원청사 울산공장 — OPR-UL-EL-001
INSERT INTO opr_equipments (
  opr_workplace_id,
  equipment_type, process_name, equipment_no, equipment_name
)
SELECT s.wp_id,
  '전극 도포 설비', '극판(Electrode)', 'OPR-UL-EL-001', '고속 롤투롤 코팅기 01호기'
FROM (
  SELECT w.id AS wp_id
  FROM opr_workplaces w
  INNER JOIN (
    SELECT id FROM opr_company_orgs
    WHERE regexp_replace(coalesce(business_reg_no, ''), '[^0-9]', '', 'g') = '1248150000'
    ORDER BY id LIMIT 1
  ) o ON o.id = w.opr_company_org_id
  INNER JOIN (
    SELECT id FROM opr_products WHERE code = 'prodA' ORDER BY id LIMIT 1
  ) p ON p.id = w.product_id
  WHERE btrim(w.workplace_name) = btrim('원청사 울산공장')
  ORDER BY w.id
  LIMIT 1
) s
WHERE NOT EXISTS (
  SELECT 1 FROM opr_equipments e
  WHERE e.opr_workplace_id = s.wp_id
    AND e.equipment_no = 'OPR-UL-EL-001'
);

-- 원청사 천안공장 — OPR-CH-AS-005
INSERT INTO opr_equipments (
  opr_workplace_id,
  equipment_type, process_name, equipment_no, equipment_name
)
SELECT s.wp_id,
  '셀 조립 설비', '조립(Assembly)', 'OPR-CH-AS-005', '원통형 자동 와인딩 머신 05호기'
FROM (
  SELECT w.id AS wp_id
  FROM opr_workplaces w
  INNER JOIN (
    SELECT id FROM opr_company_orgs
    WHERE regexp_replace(coalesce(business_reg_no, ''), '[^0-9]', '', 'g') = '1248150000'
    ORDER BY id LIMIT 1
  ) o ON o.id = w.opr_company_org_id
  INNER JOIN (
    SELECT id FROM opr_products WHERE code = 'prodA' ORDER BY id LIMIT 1
  ) p ON p.id = w.product_id
  WHERE btrim(w.workplace_name) = btrim('원청사 천안공장')
  ORDER BY w.id
  LIMIT 1
) s
WHERE NOT EXISTS (
  SELECT 1 FROM opr_equipments e
  WHERE e.opr_workplace_id = s.wp_id
    AND e.equipment_no = 'OPR-CH-AS-005'
);

-- 원청사 수원본사 — OPR-SW-QA-010
INSERT INTO opr_equipments (
  opr_workplace_id,
  equipment_type, process_name, equipment_no, equipment_name
)
SELECT s.wp_id,
  '성능 테스트 설비', '최종검사', 'OPR-SW-QA-010', '배터리 셀 에이징 챔버'
FROM (
  SELECT w.id AS wp_id
  FROM opr_workplaces w
  INNER JOIN (
    SELECT id FROM opr_company_orgs
    WHERE regexp_replace(coalesce(business_reg_no, ''), '[^0-9]', '', 'g') = '1248150000'
    ORDER BY id LIMIT 1
  ) o ON o.id = w.opr_company_org_id
  INNER JOIN (
    SELECT id FROM opr_products WHERE code = 'prodA' ORDER BY id LIMIT 1
  ) p ON p.id = w.product_id
  WHERE btrim(w.workplace_name) = btrim('원청사 수원본사')
  ORDER BY w.id
  LIMIT 1
) s
WHERE NOT EXISTS (
  SELECT 1 FROM opr_equipments e
  WHERE e.opr_workplace_id = s.wp_id
    AND e.equipment_no = 'OPR-SW-QA-010'
);

COMMIT;

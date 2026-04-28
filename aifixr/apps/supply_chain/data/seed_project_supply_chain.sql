-- =============================================================================
-- 프로젝트/공급망 마스터 더미 데이터
-- =============================================================================
-- 사전 조건: alembic head (opr_organizations, opr_customers.organization_id, opr_suppliers.organization_id 반영)
-- 실행: psql "$DATABASE_URL" -f aifixr/apps/supply_chain/data/seed_project_supply_chain.sql
-- Windows 등: cd kj 후  python aifixr/apps/supply_chain/data/run_seed_project_supply_chain.py
--
-- 고객사 3 / 지사 6 / 프로젝트 6 / 카탈로그 제품 10종(opr_products.code 유일) / opr_project_products 로 프로젝트별 포함
-- 프로젝트당 제품 2개(매트릭스) / 슬롯마다 세부제품 2개·BOM 1:1 — var 번호(vnum) 전역 연속, BOM 코드 접미 `_bom{N}` 의 N은 vnum 과 동일
-- 동일 카탈로그 제품이라도 프로젝트별 세부제품 집합이 다름 → opr_project_product_variant_scope 로 (project_id, variant_id) 매핑
-- 세부제품 code 유니크: (product_id, code) 부분 유니크 (마이그레이션 t6u7v8w9x0y1)
-- 협력사(SRM 후보): 카탈로그 제품당 prodA만 3건·그 외 2건 (제품마다 별도 법인·opr_suppliers 행, 공유 없음 → 총 21건, opr_suppliers.id 는 SERIAL 1~21, 해당 법인 opr_organizations.id 는 4~24)
-- 협력사 법인/SRM 표시: code sup1..sup21, name 협력사1..협력사21 (제품코드는 넣지 않음, 제품 연결은 opr_suppliers.product_id FK)
-- 기간: 약 6년 (2025-01-01 ~ 2030-12-31)
-- 공급망 노드(opr_supply_chain_nodes): 시드에서 넣지 않음. 원청 UI 「1차 협력사 추가」·초대·승인·직하위 등록으로만 생성.
-- 원청–1차 계약(opr_supply_contracts): prodA SRM 협력사1~3 × 프로젝트1 × prodA 첫 세부제품 변형(납품 품목·계약기간 데모). 세 계약 행 모두 contract 2025-01-01 ~ 2029-12-31 동일.
--
-- 실행 시: 아래 TRUNCATE로 이 스크립트가 다루는 공급망 마스터 행을 비운 뒤, 시드 값으로 다시 채웁니다.
-- 주의: CASCADE 로 FK를 거는 다른 테이블(예: sup_profiles, 초대/노드 등)도 함께 비워질 수 있습니다. 운영 DB는 백업 후 검토하세요.
-- opr_workplaces 는 opr_products FK 때문에 CASCADE 로 같이 비워집니다. 이후 원청 사업장을 다시 넣으려면
--   python aifixr/apps/data_mgmt/data/run_seed_opr_workplaces_product_a_dev.py
-- run_seed_project_supply_chain.py 는 이어서 원청 사업장·설비 시드(run_seed_opr_workplaces_product_a_dev,
-- run_seed_opr_equipments_product_a_dev)를 자동 호출합니다.
-- 고정 id: 고객 법인 1~3, 협력사 법인 4~24(제품별 전용), 지사 1~6, 프로젝트 1~6
-- =============================================================================

BEGIN;

-- 공급망 시드 범위 전부 제거 후 재삽입 (고정 id 충돌 방지)
TRUNCATE TABLE
  opr_supply_chain_nodes,
  opr_supply_contracts,
  opr_suppliers,
  opr_boms,
  opr_project_product_variant_scope,
  opr_product_variants,
  opr_project_products,
  opr_products,
  opr_projects,
  opr_cust_branches,
  opr_customers,
  opr_organizations
RESTART IDENTITY CASCADE;

-- ---------------------------------------------------------------------------
-- 1) 법인 마스터 → 고객사 (opr_organizations → opr_customers.organization_id)
-- ---------------------------------------------------------------------------
INSERT INTO opr_organizations (id, code, name, created_at, updated_at) VALUES
  (1, 'cust1', '고객사1', NOW(), NOW()),
  (2, 'cust2', '고객사2', NOW(), NOW()),
  (3, 'cust3', '고객사3', NOW(), NOW())
ON CONFLICT (id) DO UPDATE SET
  code = EXCLUDED.code,
  name = EXCLUDED.name,
  updated_at = NOW();

INSERT INTO opr_customers (id, organization_id, name, code, created_at, updated_at) VALUES
  (1, 1, '고객사1', 'cust1', NOW(), NOW()),
  (2, 2, '고객사2', 'cust2', NOW(), NOW()),
  (3, 3, '고객사3', 'cust3', NOW(), NOW())
ON CONFLICT (id) DO UPDATE SET
  organization_id = EXCLUDED.organization_id,
  name = EXCLUDED.name,
  code = EXCLUDED.code,
  updated_at = NOW();

-- 기존 데이터가 있는 DB에서 SERIAL 시퀀스가 뒤처진 경우를 방지
SELECT setval(
  pg_get_serial_sequence('opr_organizations', 'id'),
  (SELECT COALESCE(MAX(id), 1) FROM opr_organizations)
);

-- 협력사 법인은 아래 "카탈로그 제품별 SRM" 단계에서 제품마다 신규 생성 (공유 없음).

-- ---------------------------------------------------------------------------
-- 2) 세부 지사 (opr_cust_branches)
-- ---------------------------------------------------------------------------
INSERT INTO opr_cust_branches (id, customer_id, name, code, created_at, updated_at) VALUES
  (1, 1, '지사1-1', 'cust1_branch1', NOW(), NOW()),
  (2, 1, '지사1-2', 'cust1_branch2', NOW(), NOW()),
  (3, 2, '지사2-1', 'cust2_branch1', NOW(), NOW()),
  (4, 2, '지사2-2', 'cust2_branch2', NOW(), NOW()),
  (5, 3, '지사3-1', 'cust3_branch1', NOW(), NOW()),
  (6, 3, '지사3-2', 'cust3_branch2', NOW(), NOW())
ON CONFLICT (id) DO UPDATE SET
  customer_id = EXCLUDED.customer_id,
  name = EXCLUDED.name,
  code = EXCLUDED.code,
  updated_at = NOW();

-- ---------------------------------------------------------------------------
-- 3) 프로젝트 (지사당 1건, cust_branch_id)
-- ---------------------------------------------------------------------------
INSERT INTO opr_projects (id, cust_branch_id, name, code, start_date, end_date, created_at, updated_at) VALUES
  (1, 1, '프로젝트1', 'project1', DATE '2025-01-01', DATE '2030-12-31', NOW(), NOW()),
  (2, 2, '프로젝트2', 'project2', DATE '2025-01-01', DATE '2030-12-31', NOW(), NOW()),
  (3, 3, '프로젝트3', 'project3', DATE '2025-01-01', DATE '2030-12-31', NOW(), NOW()),
  (4, 4, '프로젝트4', 'project4', DATE '2025-01-01', DATE '2030-12-31', NOW(), NOW()),
  (5, 5, '프로젝트5', 'project5', DATE '2025-01-01', DATE '2030-12-31', NOW(), NOW()),
  (6, 6, '프로젝트6', 'project6', DATE '2025-01-01', DATE '2030-12-31', NOW(), NOW())
ON CONFLICT (id) DO UPDATE SET
  cust_branch_id = EXCLUDED.cust_branch_id,
  name = EXCLUDED.name,
  code = EXCLUDED.code,
  start_date = EXCLUDED.start_date,
  end_date = EXCLUDED.end_date,
  updated_at = NOW();

-- ---------------------------------------------------------------------------
-- 4) 카탈로그 제품 → 프로젝트 매핑 → 세부제품 / BOM → 협력사(SRM, 카탈로그당 1회)
-- ---------------------------------------------------------------------------
INSERT INTO opr_products (name, code, created_at, updated_at)
SELECT v, v, NOW(), NOW()
FROM unnest(ARRAY[
  'prodA','prodB','prodC','prodD','prodE','prodF','prodG','prodH','prodI','prodJ'
]) AS t(v);

DO $$
DECLARE
  proj int;
  v_pcode text;
  pidx int;
  catalog_pid int;
  vi int;
  vid int;
  vnum bigint;
  bomc text;
  variant_code text;
  si int;
  sup_n int;
  codes_by_project text[][] := ARRAY[
    ARRAY['prodA', 'prodB'],
    ARRAY['prodA', 'prodC'],
    ARRAY['prodB', 'prodD'],
    ARRAY['prodE', 'prodF'],
    ARRAY['prodG', 'prodH'],
    ARRAY['prodI', 'prodJ']
  ];
BEGIN
  CREATE TEMP TABLE IF NOT EXISTS _seed_variant_varseq (
    pcode text PRIMARY KEY,
    value bigint NOT NULL
  ) ON COMMIT DROP;

  FOR proj IN 1..6 LOOP
    FOR pidx IN 1..2 LOOP
      v_pcode := codes_by_project[proj][pidx];
      SELECT id INTO catalog_pid FROM opr_products WHERE code = v_pcode;
      INSERT INTO opr_project_products (project_id, product_id, created_at, updated_at)
      VALUES (proj, catalog_pid, NOW(), NOW());

      FOR vi IN 1..2 LOOP
        INSERT INTO _seed_variant_varseq (pcode, value)
        VALUES (v_pcode, 1)
        ON CONFLICT (pcode) DO UPDATE
        SET value = _seed_variant_varseq.value + 1
        RETURNING value INTO vnum;

        variant_code := v_pcode || '_var' || vnum;
        INSERT INTO opr_product_variants (product_id, name, code, created_at, updated_at)
        VALUES (catalog_pid, variant_code, variant_code, NOW(), NOW())
        RETURNING id INTO vid;

        INSERT INTO opr_project_product_variant_scope (
          project_id, product_variant_id, created_at, updated_at
        ) VALUES (proj, vid, NOW(), NOW());

        bomc := variant_code || '_bom' || vnum;
        INSERT INTO opr_boms (product_variant_id, code, created_at, updated_at)
        VALUES (vid, bomc, NOW(), NOW());
      END LOOP;
    END LOOP;
  END LOOP;
END $$;

-- 카탈로그 제품별 SRM 후보 (프로젝트와 무관, product_id = 카탈로그 PK)
-- prodA만 3건, 나머지 제품은 각 2건. 제품마다 고유 법인·opr_suppliers 행(공유 없음). code/name 은 전역 연번 supN·협력사N.
DO $$
DECLARE
  r RECORD;
  sup_n int;
  si int;
  next_org_id int := 4;
  global_n int := 0;
BEGIN
  FOR r IN SELECT id, code FROM opr_products ORDER BY code
  LOOP
    sup_n := CASE WHEN r.code = 'prodA' THEN 3 ELSE 2 END;
    FOR si IN 1..sup_n LOOP
      global_n := global_n + 1;
      INSERT INTO opr_organizations (id, code, name, created_at, updated_at)
      VALUES (
        next_org_id,
        'sup' || global_n::text,
        '협력사' || global_n::text,
        NOW(),
        NOW()
      );
      INSERT INTO opr_suppliers (organization_id, product_id, name, code, created_at, updated_at)
      VALUES (
        next_org_id,
        r.id,
        '협력사' || global_n::text,
        'sup' || global_n::text,
        NOW(),
        NOW()
      );
      next_org_id := next_org_id + 1;
    END LOOP;
  END LOOP;
END $$;

-- ---------------------------------------------------------------------------
-- prodA SRM 협력사1~3 → 프로젝트1·prodA 첫 변형에 대한 원청 납품 계약
-- (카탈로그 순서상 prodA가 첫 제품 → opr_suppliers id 1,2,3 = 협력사1,2,3)
-- ---------------------------------------------------------------------------
INSERT INTO opr_supply_contracts (
  project_id,
  product_variant_id,
  tier1_supplier_id,
  supplied_item_name,
  supplied_item_code,
  contract_start,
  contract_end,
  monthly_planned_qty,
  unit,
  created_at,
  updated_at
)
SELECT
  1 AS project_id,
  (
    SELECT pv.id
    FROM opr_product_variants pv
    INNER JOIN opr_products p ON p.id = pv.product_id
    INNER JOIN opr_project_product_variant_scope sc
      ON sc.product_variant_id = pv.id AND sc.project_id = 1
    WHERE p.code = 'prodA'
    ORDER BY pv.id
    LIMIT 1
  ) AS product_variant_id,
  s.id AS tier1_supplier_id,
  x.item_name,
  NULL::varchar(128) AS supplied_item_code,
  DATE '2025-01-01' AS contract_start,
  DATE '2029-12-31' AS contract_end,
  1000::numeric(24, 6) AS monthly_planned_qty,
  'kg' AS unit,
  NOW(),
  NOW()
FROM (
  VALUES
    (1, 'NCA 양극활물질'),
    (2, '동박'),
    (3, '음극제')
) AS x(ord, item_name)
JOIN LATERAL (
  SELECT id
  FROM opr_suppliers
  WHERE product_id = (SELECT id FROM opr_products WHERE code = 'prodA' LIMIT 1)
  ORDER BY id
  LIMIT 1 OFFSET (x.ord - 1)
) s ON true;

-- ---------------------------------------------------------------------------
-- 시퀀스 정렬 (고정 id 사용 후 권장)
-- ---------------------------------------------------------------------------
SELECT setval(pg_get_serial_sequence('opr_organizations', 'id'), (SELECT COALESCE(MAX(id), 1) FROM opr_organizations));
SELECT setval(pg_get_serial_sequence('opr_customers', 'id'), (SELECT COALESCE(MAX(id), 1) FROM opr_customers));
SELECT setval(pg_get_serial_sequence('opr_cust_branches', 'id'), (SELECT COALESCE(MAX(id), 1) FROM opr_cust_branches));
SELECT setval(pg_get_serial_sequence('opr_projects', 'id'), (SELECT COALESCE(MAX(id), 1) FROM opr_projects));
SELECT setval(pg_get_serial_sequence('opr_products', 'id'), (SELECT COALESCE(MAX(id), 1) FROM opr_products));
SELECT setval(pg_get_serial_sequence('opr_project_products', 'id'), (SELECT COALESCE(MAX(id), 1) FROM opr_project_products));
SELECT setval(pg_get_serial_sequence('opr_project_product_variant_scope', 'id'), (SELECT COALESCE(MAX(id), 1) FROM opr_project_product_variant_scope));
SELECT setval(pg_get_serial_sequence('opr_product_variants', 'id'), (SELECT COALESCE(MAX(id), 1) FROM opr_product_variants));
SELECT setval(pg_get_serial_sequence('opr_boms', 'id'), (SELECT COALESCE(MAX(id), 1) FROM opr_boms));
SELECT setval(pg_get_serial_sequence('opr_suppliers', 'id'), (SELECT COALESCE(MAX(id), 1) FROM opr_suppliers));
SELECT setval(pg_get_serial_sequence('opr_supply_contracts', 'id'), (SELECT COALESCE(MAX(id), 1) FROM opr_supply_contracts));
SELECT setval(pg_get_serial_sequence('opr_supply_chain_nodes', 'id'), (SELECT COALESCE(MAX(id), 1) FROM opr_supply_chain_nodes));

COMMIT;

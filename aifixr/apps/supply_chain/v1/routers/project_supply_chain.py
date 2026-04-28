"""
프로젝트/공급망 관리 API (원청·구매팀, 1번 화면).
프론트 → 게이트웨이 → 본 라우터 → 오케스트레이터 → 서비스.
인증(원청만)은 추후 게이트웨이/Auth 연동 시 적용.

제품·세부제품·노드 조회는 경로에 project_id를 포함해 동일 세부제품이 여러 프로젝트에 있을 때 구분합니다.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.supply_chain.v1.hub.orchestrators import (
    ProjectSupplyChainOrchestrator,
    SupplyContractOrchestrator,
)
from aifixr.apps.supply_chain.v1.models.transfers.project_supply_chain import (
    AddTier1SupplierRequest,
    AddTier1SupplierResponse,
    BomBrief,
    BranchBrief,
    CustomerBrief,
    ProductBrief,
    ProductVariantBrief,
    ProjectBrief,
    SupplierBrief,
    SupplyChainNodeItem,
)
from aifixr.apps.supply_chain.v1.models.transfers.supply_contract import OprSupplyContractItem
from aifixr.core.database import get_db

router = APIRouter(prefix="/project-supply-chain", tags=["supply-chain-project"])


@router.get(
    "/customers",
    response_model=list[CustomerBrief],
    summary="고객사 목록",
    description="프로젝트/공급망 상단 필터용. 고객사(opr_customers) + 중첩 법인(opr_organizations).",
)
async def list_customers(db: AsyncSession = Depends(get_db)) -> list[CustomerBrief]:
    return await ProjectSupplyChainOrchestrator(db).list_customers()


@router.get(
    "/customers/{customer_id}/branches",
    response_model=list[BranchBrief],
    summary="고객사별 지사 목록",
    description="지사 선택 후 조회 시 지사 PK(opr_cust_branches.id)로 프로젝트 조회.",
)
async def list_branches(
    customer_id: int,
    db: AsyncSession = Depends(get_db),
) -> list[BranchBrief]:
    return await ProjectSupplyChainOrchestrator(db).list_branches(customer_id)


@router.get(
    "/branches/{branch_id}/project",
    response_model=ProjectBrief,
    summary="지사에 연결된 프로젝트",
    description="지사당 프로젝트 1건(opr_projects.cust_branch_id UNIQUE).",
)
async def get_project_for_branch(
    branch_id: int,
    db: AsyncSession = Depends(get_db),
) -> ProjectBrief:
    return await ProjectSupplyChainOrchestrator(db).get_project_for_branch(branch_id)


@router.get(
    "/projects/{project_id}/products",
    response_model=list[ProductBrief],
    summary="프로젝트 내 제품 목록",
)
async def list_products(
    project_id: int,
    db: AsyncSession = Depends(get_db),
) -> list[ProductBrief]:
    return await ProjectSupplyChainOrchestrator(db).list_products(project_id)


@router.get(
    "/projects/{project_id}/products/{product_id}/product-variants",
    response_model=list[ProductVariantBrief],
    summary="제품별 제품 변형 목록",
    description="제품 변형 1개당 BOM 1개. 선택 후 BOM은 별도 API로 조회.",
)
async def list_product_variants(
    project_id: int,
    product_id: int,
    db: AsyncSession = Depends(get_db),
) -> list[ProductVariantBrief]:
    return await ProjectSupplyChainOrchestrator(db).list_product_variants(
        project_id, product_id
    )


@router.get(
    "/projects/{project_id}/product-variants/{product_variant_id}/bom",
    response_model=BomBrief,
    summary="제품 변형에 연결된 BOM",
    description="제품 변형 1:1 BOM(opr_boms).",
)
async def get_bom_for_product_variant(
    project_id: int,
    product_variant_id: int,
    db: AsyncSession = Depends(get_db),
) -> BomBrief:
    return await ProjectSupplyChainOrchestrator(db).get_bom_for_product_variant(
        project_id, product_variant_id
    )


@router.get(
    "/projects/{project_id}/products/{product_id}/suppliers",
    response_model=list[SupplierBrief],
    summary="제품에 속한 1차 협력사 후보(SRM)",
    description=(
        "+1차 협력사 추가 모달에서만 이 목록에서 선택. "
        "제품과 무관한 협력사·타 프로젝트에서 직하위로만 붙은 협력사는 노출하지 않음. "
        "product_variant_id를 주면 해당 BOM에 이미 1차 루트 노드가 있는 협력사는 빼고, "
        "원천(SRM) 후보 중 아직 이 트리에 추가되지 않은 협력사만 반환."
    ),
)
async def list_suppliers_for_product(
    project_id: int,
    product_id: int,
    product_variant_id: int | None = Query(
        None,
        ge=1,
        description="세부제품(BOM) ID. 지정 시 이 변형에 1차 노드가 없는 SRM 협력사만",
    ),
    db: AsyncSession = Depends(get_db),
) -> list[SupplierBrief]:
    return await ProjectSupplyChainOrchestrator(db).list_suppliers_for_product(
        project_id, product_id, product_variant_id
    )


@router.get(
    "/projects/{project_id}/supply-contracts",
    response_model=list[OprSupplyContractItem],
    summary="원청–1차 공급 계약 목록",
    description=(
        "opr_supply_contracts 조회. product_variant_id를 주면 해당 세부제품으로 필터, "
        "생략 시 프로젝트 전체 계약."
    ),
)
async def list_opr_supply_contracts(
    project_id: int,
    product_variant_id: int | None = Query(
        None,
        ge=1,
        description="세부제품(opr_product_variants.id)으로 필터",
    ),
    db: AsyncSession = Depends(get_db),
) -> list[OprSupplyContractItem]:
    return await SupplyContractOrchestrator(db).list_opr_supply_contracts(
        project_id=project_id,
        product_variant_id=product_variant_id,
    )


@router.get(
    "/projects/{project_id}/product-variants/{product_variant_id}/nodes",
    response_model=list[SupplyChainNodeItem],
    summary="제품 변형(BOM 단위) 공급망 노드 목록",
    description="다이어그램용. 원청이 추가한 1차 후보는 tier=NULL·status=added이며, 승인 시점에 실제 tier가 확정됩니다.",
)
async def list_supply_chain_nodes(
    project_id: int,
    product_variant_id: int,
    db: AsyncSession = Depends(get_db),
) -> list[SupplyChainNodeItem]:
    return await ProjectSupplyChainOrchestrator(db).list_supply_chain_nodes(
        project_id, product_variant_id
    )


@router.get(
    "/projects/{project_id}/supply-chain-nodes",
    response_model=list[SupplyChainNodeItem],
    summary="여러 제품 변형(BOM) 공급망 노드 한 번에 조회",
    description=(
        "세부제품 전체 보기 다이어그램용. 여러 BOM의 노드를 한 번에 가져와 부모 협력사 기준으로 중복을 제거한다. "
        "쿼리: product_variant_ids 반복 또는 단일 값."
    ),
)
async def list_supply_chain_nodes_for_variants(
    project_id: int,
    product_variant_ids: list[int] = Query(
        ...,
        description="opr_product_variants.id 목록 (예: ?product_variant_ids=1&product_variant_ids=2)",
    ),
    db: AsyncSession = Depends(get_db),
) -> list[SupplyChainNodeItem]:
    return await ProjectSupplyChainOrchestrator(db).list_supply_chain_nodes_for_variants(
        project_id, product_variant_ids
    )


@router.post(
    "/projects/{project_id}/product-variants/{product_variant_id}/tier1-suppliers",
    response_model=AddTier1SupplierResponse,
    status_code=201,
    summary="1차 협력사 노드 추가",
    description="상태 added. 초대/회원가입/승인 전이므로 데이터 수집 대상 아님(approved만 PCF 등 포함).",
)
async def add_tier1_supplier(
    project_id: int,
    product_variant_id: int,
    body: AddTier1SupplierRequest,
    db: AsyncSession = Depends(get_db),
) -> AddTier1SupplierResponse:
    return await ProjectSupplyChainOrchestrator(db).add_tier1_supplier(
        project_id, product_variant_id, body
    )


@router.get(
    "/tier1-suppliers-all",
    summary="모든 1차 협력사 목록 (초대 모달 최적화)",
    description="원청 직속 1차 협력사 전체를 한 번에 조회. 초대 모달 로딩 성능 개선용.",
)
async def list_all_tier1_suppliers(db: AsyncSession = Depends(get_db)) -> list[dict]:
    """
    초대 모달에서 등록된 1차 협력사 목록을 빠르게 조회하기 위한 최적화 API.
    기존: 고객사 → 지사 → 프로젝트 → 제품 → 변형 → 노드 (N번 API 호출)
    개선: 단일 쿼리로 모든 1차 노드 조회
    """
    from sqlalchemy import select, text
    from aifixr.apps.supply_chain.v1.models.bases import (
        Customer,
        Branch,
        Project,
        Product,
        ProductVariant,
        SupplyChainNode,
        Supplier,
        Organization,
    )
    
    # 원시 SQL로 조인하여 한 번에 조회
    query = text("""
        SELECT 
            scn.id as node_id,
            scn.supplier_id,
            s.name as supplier_name,
            s.code as supplier_code,
            o.id as organization_id,
            o.name as organization_name,
            scn.project_id,
            p.name as project_name,
            prod.id as product_id,
            prod.name as product_name,
            prod.code as product_code,
            scn.product_variant_id as variant_id,
            pv.code as variant_code,
            b.id as branch_id,
            b.name as branch_name,
            c.id as customer_id,
            c.name as customer_name,
            scn.tier,
            scn.status,
            scn.node_code
        FROM opr_supply_chain_nodes scn
        LEFT JOIN opr_suppliers s ON scn.supplier_id = s.id
        LEFT JOIN opr_organizations o ON s.organization_id = o.id
        LEFT JOIN opr_projects p ON scn.project_id = p.id
        LEFT JOIN opr_product_variants pv ON scn.product_variant_id = pv.id
        LEFT JOIN opr_products prod ON pv.product_id = prod.id
        LEFT JOIN opr_cust_branches b ON p.cust_branch_id = b.id
        LEFT JOIN opr_customers c ON b.customer_id = c.id
        WHERE scn.supply_chain_node_id IS NULL
        ORDER BY scn.id
    """)
    
    result = await db.execute(query)
    rows = result.fetchall()
    
    output = []
    for row in rows:
        output.append({
            "node_id": row[0],
            "supplier_id": row[1],
            "supplier_name": row[2] or "",
            "supplier_code": row[3],
            "organization_id": row[4],
            "organization_name": row[5] or "",
            "project_id": row[6],
            "project_name": row[7] or "",
            "product_id": row[8],
            "product_name": row[9] or "",
            "product_code": row[10] or "",
            "variant_id": row[11],
            "variant_code": row[12] or "",
            "branch_id": row[13],
            "branch_name": row[14] or "",
            "customer_id": row[15],
            "customer_name": row[16] or "",
            "tier": row[17],
            "status": row[18],
            "node_code": row[19],
        })
    
    return output

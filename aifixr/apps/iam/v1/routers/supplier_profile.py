"""
협력사 포털 — 본인 회사/담당자 프로필 조회·수정.

법인 전역(회사명·사업자번호·주소·대표·DUNS 등) 단일 원천: opr_organizations + opr_organization_profiles.
sup_profiles / sup_signup_requests 는 담당자·프로젝트 스코프 및 denormalized 캐시로 동기화.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.iam.v1.hub.repositories import SupProfileRepository
from aifixr.apps.iam.v1.models.bases import (
    IamSupplierProfile,
    IamSupplierSignupRequest,
    IamUser,
)
from aifixr.apps.iam.v1.models.transfers.supplier_org_workplace import (
    SupplierOrgWorkplaceCreate,
    SupplierOrgWorkplaceOut,
    SupplierOrgWorkplacePatch,
)
from aifixr.apps.iam.v1.models.transfers.supplier_profile_me import (
    EXTRA_KEYS,
    SupplierContactRowOut,
    SupplierProfileMeOut,
    SupplierProfileMePatch,
)
from aifixr.apps.supply_chain.v1.models.bases import (
    Organization,
    Supplier,
    SupOrganizationWorkplace,
)
from aifixr.apps.supply_chain.v1.spokes.services.organization_profile_service import (
    apply_global_patch,
    get_profile_for_organization,
    get_supplier_organization_id,
    global_fields_for_api,
    sync_denormalized_sup_profiles_for_user,
)
from aifixr.core.database import get_db

router = APIRouter(prefix="/supplier", tags=["iam-supplier-profile"])

GLOBAL_PATCH_KEYS = frozenset(
    {"company_name", "business_reg_no", "rep_name", "address", *EXTRA_KEYS},
)


async def _build_supplier_profile_me(
    db: AsyncSession,
    x_actor_user_id: int,
) -> SupplierProfileMeOut:
    user_r = await db.execute(select(IamUser).where(IamUser.id == x_actor_user_id))
    user = user_r.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다.")

    repo = SupProfileRepository(db)
    profiles = await repo.list_by_user_id(x_actor_user_id)
    if not profiles:
        return SupplierProfileMeOut(has_profile=False)

    primary = max(profiles, key=lambda p: p.id)
    req: IamSupplierSignupRequest | None = None
    if primary.sup_signup_request_id is not None:
        req = await db.get(IamSupplierSignupRequest, primary.sup_signup_request_id)

    supplier = await db.get(Supplier, primary.supplier_id)
    org: Organization | None = None
    prof = None
    if supplier is not None:
        org = await db.get(Organization, supplier.organization_id)
        prof = await get_profile_for_organization(db, supplier.organization_id)

    gf = global_fields_for_api(
        org=org,
        prof=prof,
        primary=primary,
        req=req,
        legacy_profile_extra=primary.profile_extra,
    )

    signup_by_id: dict[int, IamSupplierSignupRequest] = {}
    signup_ids = {p.sup_signup_request_id for p in profiles if p.sup_signup_request_id is not None}
    if signup_ids:
        sr = await db.execute(
            select(IamSupplierSignupRequest).where(IamSupplierSignupRequest.id.in_(signup_ids))
        )
        for rq in sr.scalars().unique().all():
            signup_by_id[int(rq.id)] = rq

    def _dept_pos_for_profile(p: IamSupplierProfile) -> tuple[str, str]:
        req_p = signup_by_id.get(p.sup_signup_request_id) if p.sup_signup_request_id else None
        d = (p.department_name or (req_p.department_name if req_p else None) or "").strip()
        pos = (p.position or (req_p.position if req_p else None) or "").strip()
        return d, pos

    contacts: list[SupplierContactRowOut] = []
    seen: set[tuple[str, str]] = set()
    for p in sorted(profiles, key=lambda x: x.id):
        em_raw = (p.email or "").strip()
        nm_raw = (p.name or "").strip()
        key = (em_raw.lower(), nm_raw.lower())
        if key in seen:
            continue
        seen.add(key)
        d_row, pos_row = _dept_pos_for_profile(p)
        contacts.append(
            SupplierContactRowOut(
                department=d_row,
                position=pos_row,
                name=nm_raw,
                email=em_raw,
                phone=(p.contact or "").strip(),
                project_id=p.project_id,
            )
        )

    if not contacts and (primary.name or primary.email or primary.contact):
        d0, pos0 = _dept_pos_for_profile(primary)
        contacts.append(
            SupplierContactRowOut(
                department=d0,
                position=pos0,
                name=(primary.name or "").strip(),
                email=(primary.email or "").strip(),
                phone=(primary.contact or "").strip(),
                project_id=primary.project_id,
            )
        )

    dep_primary = (primary.department_name or (req.department_name if req else None) or None)
    pos_primary = (primary.position or (req.position if req else None) or None)

    return SupplierProfileMeOut(
        has_profile=True,
        company_name=gf["company_name"],
        business_reg_no=gf["business_reg_no"],
        rep_name=gf["rep_name"] or None,
        address=gf["address"] or None,
        department_name=dep_primary,
        position=pos_primary,
        contact_name=primary.name or "",
        email=primary.email,
        contact=primary.contact,
        contacts=contacts,
        country_location=gf["country_location"],
        duns_number=gf["duns_number"],
        tax_id=gf["tax_id"],
        website_url=gf["website_url"],
        rep_email=gf["rep_email"],
        rep_phone=gf["rep_phone"],
        supplier_type=gf["supplier_type"],
        rmi_certified=gf["rmi_certified"],
        feoc_status=gf["feoc_status"],
    )


@router.get(
    "/me/profile",
    response_model=SupplierProfileMeOut,
    summary="협력사 본인 프로필(회사·담당자)",
    description="법인 원천(opr_organizations·opr_organization_profiles) 우선, 레거시는 sup_profiles.profile_extra 폴백.",
)
async def get_my_supplier_profile(
    x_actor_user_id: int = Header(..., alias="X-Actor-User-Id"),
    db: AsyncSession = Depends(get_db),
) -> SupplierProfileMeOut:
    return await _build_supplier_profile_me(db, x_actor_user_id)


@router.patch(
    "/me/profile",
    response_model=SupplierProfileMeOut,
    summary="협력사 본인 프로필 수정",
    description="전역 회사 필드는 opr_organization_profiles(및 조직명)에 저장, 담당자 필드는 sup_profiles.",
)
async def patch_my_supplier_profile(
    body: SupplierProfileMePatch,
    x_actor_user_id: int = Header(..., alias="X-Actor-User-Id"),
    db: AsyncSession = Depends(get_db),
) -> SupplierProfileMeOut:
    repo = SupProfileRepository(db)
    profiles = await repo.list_by_user_id(x_actor_user_id)
    if not profiles:
        raise HTTPException(status_code=404, detail="승인된 회사 프로필이 없어 수정할 수 없습니다.")

    patch = body.model_dump(exclude_unset=True)
    if not patch:
        return await _build_supplier_profile_me(db, x_actor_user_id)

    primary = max(profiles, key=lambda p: p.id)
    req: IamSupplierSignupRequest | None = None
    if primary.sup_signup_request_id is not None:
        req = await db.get(IamSupplierSignupRequest, primary.sup_signup_request_id)

    global_sub = {k: patch[k] for k in patch if k in GLOBAL_PATCH_KEYS}
    if global_sub:
        oid = await get_supplier_organization_id(db, primary.supplier_id)
        if oid is None:
            raise HTTPException(
                status_code=400,
                detail="연결된 협력사·법인 정보를 찾을 수 없습니다. 관리자에게 문의해 주세요.",
            )
        try:
            org, prof = await apply_global_patch(db, organization_id=oid, patch=global_sub)
        except ValueError:
            raise HTTPException(status_code=404, detail="법인 정보를 찾을 수 없습니다.") from None

        brn = (prof.business_reg_no or "").strip()
        await sync_denormalized_sup_profiles_for_user(
            db,
            profiles,
            company_name=org.name,
            business_reg_no=brn,
        )

        if req is not None:
            if "company_name" in global_sub:
                req.company_name = org.name
            if "business_reg_no" in global_sub:
                req.business_reg_no = prof.business_reg_no
            if "rep_name" in global_sub:
                req.rep_name = prof.rep_name
            if "address" in global_sub:
                req.address = prof.address_detail
            if "country_location" in global_sub:
                req.country_location = prof.country_location

    for p in profiles:
        if "department_name" in patch:
            p.department_name = patch["department_name"]
        if "position" in patch:
            p.position = patch["position"]
        if "contact_name" in patch and patch["contact_name"] is not None:
            p.name = str(patch["contact_name"]).strip() or p.name
        if "email" in patch:
            p.email = patch["email"]
        if "contact" in patch:
            p.contact = patch["contact"]

    await db.commit()
    return await _build_supplier_profile_me(db, x_actor_user_id)


async def _require_supplier_organization_id(
    db: AsyncSession,
    x_actor_user_id: int,
) -> int:
    repo = SupProfileRepository(db)
    profiles = await repo.list_by_user_id(x_actor_user_id)
    if not profiles:
        raise HTTPException(status_code=404, detail="승인된 회사 프로필이 없습니다.")
    primary = max(profiles, key=lambda p: p.id)
    oid = await get_supplier_organization_id(db, primary.supplier_id)
    if oid is None:
        raise HTTPException(
            status_code=400,
            detail="연결된 협력사·법인 정보를 찾을 수 없습니다. 관리자에게 문의해 주세요.",
        )
    return oid


def _normalize_optional_str(v: str | None) -> str | None:
    if v is None:
        return None
    s = v.strip()
    return s or None


@router.get(
    "/me/workplaces",
    response_model=list[SupplierOrgWorkplaceOut],
    summary="법인 전역 사업장 목록",
    description="회사 프로필·데이터 입력에서 선택하는 사업장 마스터(sup_organization_workplaces).",
)
async def list_my_organization_workplaces(
    x_actor_user_id: int = Header(..., alias="X-Actor-User-Id"),
    db: AsyncSession = Depends(get_db),
) -> list[SupplierOrgWorkplaceOut]:
    oid = await _require_supplier_organization_id(db, x_actor_user_id)
    r = await db.execute(
        select(SupOrganizationWorkplace)
        .where(SupOrganizationWorkplace.organization_id == oid)
        .order_by(SupOrganizationWorkplace.id.asc())
    )
    rows = r.scalars().all()
    return [SupplierOrgWorkplaceOut.model_validate(x) for x in rows]


@router.post(
    "/me/workplaces",
    response_model=SupplierOrgWorkplaceOut,
    summary="법인 전역 사업장 등록",
)
async def create_my_organization_workplace(
    body: SupplierOrgWorkplaceCreate,
    x_actor_user_id: int = Header(..., alias="X-Actor-User-Id"),
    db: AsyncSession = Depends(get_db),
) -> SupplierOrgWorkplaceOut:
    oid = await _require_supplier_organization_id(db, x_actor_user_id)
    row = SupOrganizationWorkplace(
        organization_id=oid,
        workplace_name=body.workplace_name.strip(),
        business_reg_no=_normalize_optional_str(body.business_reg_no),
        branch_workplace_no=_normalize_optional_str(body.branch_workplace_no),
        country=_normalize_optional_str(body.country),
        address=_normalize_optional_str(body.address),
        rep_name=_normalize_optional_str(body.rep_name),
        rep_email=_normalize_optional_str(body.rep_email),
        rep_contact=_normalize_optional_str(body.rep_contact),
        rmi_smelter=_normalize_optional_str(body.rmi_smelter),
        feoc_status=_normalize_optional_str(body.feoc_status),
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return SupplierOrgWorkplaceOut.model_validate(row)


@router.patch(
    "/me/workplaces/{workplace_id}",
    response_model=SupplierOrgWorkplaceOut,
    summary="법인 전역 사업장 수정",
)
async def patch_my_organization_workplace(
    workplace_id: int,
    body: SupplierOrgWorkplacePatch,
    x_actor_user_id: int = Header(..., alias="X-Actor-User-Id"),
    db: AsyncSession = Depends(get_db),
) -> SupplierOrgWorkplaceOut:
    oid = await _require_supplier_organization_id(db, x_actor_user_id)
    row = await db.get(SupOrganizationWorkplace, workplace_id)
    if row is None or row.organization_id != oid:
        raise HTTPException(status_code=404, detail="사업장을 찾을 수 없습니다.")

    patch = body.model_dump(exclude_unset=True)
    if not patch:
        return SupplierOrgWorkplaceOut.model_validate(row)

    if "workplace_name" in patch:
        wn = (patch["workplace_name"] or "").strip()
        if not wn:
            raise HTTPException(status_code=400, detail="사업장 명은 비울 수 없습니다.")
        row.workplace_name = wn
    str_fields = (
        "business_reg_no",
        "branch_workplace_no",
        "country",
        "address",
        "rep_name",
        "rep_email",
        "rep_contact",
        "rmi_smelter",
        "feoc_status",
    )
    for k in str_fields:
        if k in patch:
            setattr(row, k, _normalize_optional_str(patch[k]))

    await db.commit()
    await db.refresh(row)
    return SupplierOrgWorkplaceOut.model_validate(row)


@router.delete(
    "/me/workplaces/{workplace_id}",
    status_code=204,
    response_class=Response,
    summary="법인 전역 사업장 삭제",
)
async def delete_my_organization_workplace(
    workplace_id: int,
    x_actor_user_id: int = Header(..., alias="X-Actor-User-Id"),
    db: AsyncSession = Depends(get_db),
) -> Response:
    oid = await _require_supplier_organization_id(db, x_actor_user_id)
    row = await db.get(SupOrganizationWorkplace, workplace_id)
    if row is None or row.organization_id != oid:
        raise HTTPException(status_code=404, detail="사업장을 찾을 수 없습니다.")
    await db.delete(row)
    await db.commit()
    return Response(status_code=204)

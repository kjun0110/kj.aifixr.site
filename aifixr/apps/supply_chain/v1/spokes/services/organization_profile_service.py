"""
opr_organizations + opr_organization_profiles — 법인 전역 메타 단일 원천.
IAM 협력사 포털·가입 승인에서 읽기/쓰기.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.iam.v1.models.bases import IamSupplierSignupRequest, IamSupplierProfile
from aifixr.apps.supply_chain.v1.models.bases import Organization, OrganizationProfile, Supplier

_ORG_EXTRA_KEYS = (
    "country_location",
    "duns_number",
    "tax_id",
    "website_url",
    "rep_email",
    "rep_phone",
    "supplier_type",
    "rmi_certified",
    "feoc_status",
)


async def get_supplier_organization_id(db: AsyncSession, supplier_id: int) -> int | None:
    s = await db.get(Supplier, supplier_id)
    return int(s.organization_id) if s is not None else None


async def get_profile_for_organization(
    db: AsyncSession,
    organization_id: int,
) -> OrganizationProfile | None:
    return await db.get(OrganizationProfile, organization_id)


async def get_or_create_profile_for_organization(
    db: AsyncSession,
    organization_id: int,
) -> OrganizationProfile:
    row = await get_profile_for_organization(db, organization_id)
    if row is None:
        row = OrganizationProfile(organization_id=organization_id)
        db.add(row)
        await db.flush()
    return row


async def sync_organization_legal_from_signup(
    db: AsyncSession,
    *,
    organization_id: int,
    supplier: Supplier | None,
    req: IamSupplierSignupRequest,
) -> None:
    """승인 직후: 가입 신청 내용을 법인 마스터·1:1 프로필·표시용 협력사명에 반영."""
    org = await db.get(Organization, organization_id)
    if org is not None:
        cn = (req.company_name or "").strip()
        if cn:
            org.name = cn[:255]
    if supplier is not None:
        cn = (req.company_name or "").strip()
        if cn:
            supplier.name = cn[:255]

    prof = await get_or_create_profile_for_organization(db, organization_id)
    if req.business_reg_no is not None:
        prof.business_reg_no = (req.business_reg_no or "").strip() or None
    if req.address is not None:
        prof.address_detail = (req.address or "").strip() or None
    if req.country_location is not None:
        prof.country_location = (req.country_location or "").strip() or None
    if req.rep_name is not None:
        prof.rep_name = (req.rep_name or "").strip() or None


def _str_or_empty(v: Any) -> str:
    if v is None:
        return ""
    return str(v).strip()


def global_fields_for_api(
    *,
    org: Organization | None,
    prof: OrganizationProfile | None,
    primary: IamSupplierProfile,
    req: IamSupplierSignupRequest | None,
    legacy_profile_extra: dict[str, Any] | None,
) -> dict[str, str]:
    """
    API 응답용 평탄화. 우선순위: opr_organization_profiles > sup_signup_requests > sup_profiles > profile_extra(레거시).
    """
    le = legacy_profile_extra if isinstance(legacy_profile_extra, dict) else {}
    legacy_flat = {k: _str_or_empty(le.get(k)) for k in _ORG_EXTRA_KEYS}

    out: dict[str, str] = {
        "company_name": (org.name if org else "") or _str_or_empty(primary.company_name),
        "business_reg_no": _str_or_empty(prof.business_reg_no if prof else None)
        or _str_or_empty(primary.business_reg_no),
        "rep_name": _str_or_empty(prof.rep_name if prof else None)
        or _str_or_empty(req.rep_name if req else None),
        "address": _str_or_empty(prof.address_detail if prof else None)
        or _str_or_empty(req.address if req else None),
    }
    for k in _ORG_EXTRA_KEYS:
        pv = getattr(prof, k, None) if prof else None
        v = _str_or_empty(pv)
        if not v and k == "country_location":
            v = _str_or_empty(req.country_location if req else None)
        if not v:
            v = legacy_flat[k]
        out[k] = v
    return out


async def apply_global_patch(
    db: AsyncSession,
    *,
    organization_id: int,
    patch: dict[str, Any],
) -> tuple[Organization, OrganizationProfile]:
    """법인 전역 필드만 갱신 (PATCH body.model_dump exclude_unset 후 전달)."""
    org = await db.get(Organization, organization_id)
    if org is None:
        raise ValueError("organization not found")
    prof = await get_or_create_profile_for_organization(db, organization_id)

    if "company_name" in patch and patch["company_name"] is not None:
        cn = str(patch["company_name"]).strip()
        if cn:
            org.name = cn[:255]
    if "business_reg_no" in patch and patch["business_reg_no"] is not None:
        prof.business_reg_no = str(patch["business_reg_no"]).strip() or None
    if "rep_name" in patch:
        prof.rep_name = (str(patch["rep_name"]).strip() if patch["rep_name"] is not None else None)
    if "address" in patch:
        prof.address_detail = (str(patch["address"]).strip() if patch["address"] is not None else None)

    for k in _ORG_EXTRA_KEYS:
        if k in patch:
            val = patch[k]
            setattr(prof, k, str(val).strip() if val is not None else None)

    await db.execute(
        update(Supplier)
        .where(Supplier.organization_id == organization_id)
        .values(name=org.name),
    )
    return org, prof


async def sync_denormalized_sup_profiles_for_user(
    db: AsyncSession,
    profiles: list[IamSupplierProfile],
    *,
    company_name: str,
    business_reg_no: str,
) -> None:
    """sup_profiles 캐시 컬럼을 법인 원천과 맞춤 (조회·타 모듈 호환)."""
    cn = (company_name or "")[:255]
    brn = (business_reg_no or "")[:64]
    for p in profiles:
        p.company_name = cn or p.company_name
        p.business_reg_no = brn

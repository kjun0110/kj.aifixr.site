"""
전체 스키마를 TableGroup으로 도메인별 구분한 단일 DBML 생성.
dbdiagram.io에 붙여넣기용 — 63개 테이블 전부 + 도메인별 시각적 그룹화.

사용:
  cd kj/erd
  python dump_full_grouped_dbml.py > erd_full_grouped.dbml

출력: 단일 DBML 파일 (모든 테이블 + TableGroup)
"""
from __future__ import annotations

import sys
import warnings
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from sqlalchemy import Integer, String, Text, DateTime, Boolean, JSON, Numeric  # noqa: E402
from sqlalchemy.dialects.postgresql import UUID, JSONB  # noqa: E402
from sqlalchemy.exc import SAWarning  # noqa: E402

from aifixr.core.database.alembic_models import import_all_models  # noqa: E402
from aifixr.core.database.base import Base  # noqa: E402


# ========== Helper Functions ==========
def column_type_dbml(col) -> str:
    """SQLAlchemy 타입 -> DBML 타입 변환"""
    t = col.type
    # Text 먼저 체크 (String의 서브클래스)
    if isinstance(t, Text):
        return "text"
    if isinstance(t, String):
        if t.length:
            return f"varchar({t.length})"
        return "varchar"
    if isinstance(t, Integer):
        return "int"
    if isinstance(t, Boolean):
        return "boolean"
    if isinstance(t, DateTime):
        return "timestamp"
    if isinstance(t, (JSON, JSONB)):
        return "jsonb"
    if isinstance(t, UUID):
        return "uuid"
    if isinstance(t, Numeric):
        if t.precision and t.scale:
            return f"decimal({t.precision},{t.scale})"
        return "decimal"
    return str(t).lower()


def column_settings(col) -> list[str]:
    """컬럼 설정 (pk, not null, default 등)"""
    settings = []
    if col.primary_key:
        settings.append("pk")
    if col.autoincrement:
        settings.append("increment")
    if not col.nullable and not col.primary_key:
        settings.append("not null")
    if col.default is not None or col.server_default is not None:
        settings.append("default: `...`")
    return settings


def format_table_block(table, inline_fk: bool = True) -> list[str]:
    """테이블 정의 블록 생성"""
    lines = [f"Table {table.name} {{"]
    
    for col in table.columns:
        ctype = column_type_dbml(col)
        settings = column_settings(col)
        
        # inline FK 처리
        if inline_fk:
            for fk in col.foreign_keys:
                ref_col = fk.column
                if ref_col is not None and ref_col.table is not None:
                    settings.append(f"ref: > {ref_col.table.name}.{ref_col.name}")
        
        if settings:
            setting_str = " [" + ", ".join(settings) + "]"
        else:
            setting_str = ""
        
        lines.append(f"  {col.name} {ctype}{setting_str}")
    
    lines.append("}")
    return lines


def extra_tables_dbml() -> list[str]:
    """Alembic 전용 테이블 (ORM 외부)"""
    return [
        "Table opr_refresh_sessions {",
        "  id uuid [pk]",
        "  user_id uuid [not null]",
        "  refresh_token text [not null]",
        "  expires_at timestamp [not null]",
        "  created_at timestamp [not null]",
        "  updated_at timestamp [not null]",
        "}",
        "",
        "Table sup_refresh_sessions {",
        "  id uuid [pk]",
        "  user_id uuid [not null]",
        "  refresh_token text [not null]",
        "  expires_at timestamp [not null]",
        "  created_at timestamp [not null]",
        "  updated_at timestamp [not null]",
        "}",
        "",
        "Table alembic_version {",
        "  version_num varchar(32) [pk, not null]",
        "}",
    ]

# 테이블명 → 도메인 매핑 (dump_by_domain_dbml.py와 동일)
DOMAIN_MAP = {
    "users": "iam",
    "iam_user_oauth_accounts": "iam",
    "opr_employee_id_counters": "iam",
    "opr_profiles": "iam",
    "sup_profiles": "iam",
    "sup_signup_requests": "iam",
    "opr_boms": "supply_chain",
    "opr_cust_branches": "supply_chain",
    "opr_customers": "supply_chain",
    "opr_organizations": "supply_chain",
    "opr_organization_profiles": "supply_chain",
    "opr_products": "supply_chain",
    "opr_product_variants": "supply_chain",
    "opr_projects": "supply_chain",
    "opr_project_products": "supply_chain",
    "opr_project_product_variant_scope": "supply_chain",
    "opr_suppliers": "supply_chain",
    "opr_supply_chain_nodes": "supply_chain",
    "opr_supply_contracts": "supply_chain",
    "sup_organization_workplaces": "supply_chain",
    "sup_supply_contracts": "supply_chain",
    "dm_data_requests": "data_mgmt",
    "dm_data_request_targets": "data_mgmt",
    "dm_data_request_responses": "data_mgmt",
    "opr_company_orgs": "data_mgmt",
    "opr_workplaces": "data_mgmt",
    "opr_workplace_contacts": "data_mgmt",
    "opr_equipments": "data_mgmt",
    "opr_contacts": "data_mgmt",
    "opr_material_infos": "data_mgmt",
    "opr_input_minerals": "data_mgmt",
    "opr_energy_infos": "data_mgmt",
    "opr_production_infos": "data_mgmt",
    "opr_transport_infos": "data_mgmt",
    "opr_process_activities": "data_mgmt",
    "opr_monthly_data_states": "data_mgmt",
    "sup_company_orgs": "data_mgmt",
    "sup_workplaces": "data_mgmt",
    "sup_contacts": "data_mgmt",
    "sup_delivered_products": "data_mgmt",
    "sup_material_infos": "data_mgmt",
    "sup_energy_infos": "data_mgmt",
    "sup_transport_infos": "data_mgmt",
    "sup_data_submissions": "data_mgmt",
    "sup_monthly_data_states": "data_mgmt",
    "sup_submission_status_logs": "data_mgmt",
    "ref_rmi_smelters": "data_mgmt",
    "ref_epr_co2e_factors": "data_mgmt",
    "pcf_calculation_runs": "pcf",
    "pcf_product_results": "pcf",
    "pcf_scope_emissions": "pcf",
    "pcf_logistics_segment_results": "pcf",
    "pcf_result_contributions": "pcf",
    "pcf_upstream_shares": "pcf",
    "inv_invitations": "invitation",
    "inv_invitation_events": "invitation",
    "inv_invitation_attachments": "invitation",
    "dc_contract_revisions": "data_contract",
    "nt_user_notifications": "notification",
    "nt_delivery_settings": "notification",
    "nt_delivery_logs": "notification",
    "nt_reminder_runs": "notification",
    "sup_modification_requests": "notification",
    "opr_refresh_sessions": "meta",
    "sup_refresh_sessions": "meta",
    "alembic_version": "meta",
}


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass

    import_all_models()

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=SAWarning)

        lines = [
            "// kj Full Schema with Domain Groups",
            "// All 63 ORM tables + 3 Alembic-only tables",
            "// Generated by: python dump_full_grouped_dbml.py",
            "//",
            "// TableGroups at the bottom organize tables by domain prefix.",
            "",
        ]

        # 도메인별로 테이블 그룹핑
        domain_tables: dict[str, list[str]] = {}
        for domain in [
            "supply_chain",
            "data_mgmt",
            "pcf",
            "iam",
            "invitation",
            "notification",
            "data_contract",
            "meta",
        ]:
            domain_tables[domain] = []

        # 1. 모든 테이블 정의 (도메인 순서대로)
        for domain in domain_tables.keys():
            domain_tbls = [t for t in Base.metadata.sorted_tables if DOMAIN_MAP.get(t.name) == domain]
            if not domain_tbls:
                continue

            lines.append(f"// ========== {domain.upper()} Domain ==========")
            lines.append("")

            for table in domain_tbls:
                lines.extend(format_table_block(table, inline_fk=True))
                lines.append("")
                domain_tables[domain].append(table.name)

        # 2. Alembic 전용 테이블 (meta)
        lines.append("// ========== META (Alembic/Gateway) ==========")
        lines.append("")
        extra_lines = extra_tables_dbml()
        lines.extend(extra_lines)
        lines.append("")
        domain_tables["meta"].extend(["opr_refresh_sessions", "sup_refresh_sessions", "alembic_version"])

        # 3. TableGroup 정의
        lines.append("// ========================================")
        lines.append("// TableGroup Definitions")
        lines.append("// ========================================")
        lines.append("")

        for domain, tnames in domain_tables.items():
            if not tnames:
                continue
            lines.append(f"TableGroup {domain} {{")
            for tn in sorted(tnames):
                lines.append(f"  {tn}")
            lines.append("}")
            lines.append("")

    sys.stdout.write("\n".join(lines).rstrip() + "\n")


if __name__ == "__main__":
    main()

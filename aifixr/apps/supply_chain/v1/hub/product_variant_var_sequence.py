"""세부제품 code `{product_code}_var{N}` — N은 카탈로그 제품(opr_products.code / 동일 product_id) 기준으로 전역 연속.

예: 프로젝트1 prodA 슬롯 var1,2 다음 프로젝트2 prodA 슬롯은 var3,4 (동일 카탈로그 행 공유).

DB: `(product_id, code)` 부분 유니크 (`uq_opr_product_variants_product_id_code`, 마이그레이션 `t6u7v8w9x0y1`).
"""

from __future__ import annotations

import re

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def next_var_suffix_for_product_code(db: AsyncSession, product_code: str) -> int:
    """동일 `opr_products.code` 를 가진 모든 세부제품의 `_var숫자` 접미 최댓값 + 1. 없으면 1."""
    pat = "^" + re.escape(product_code) + r"_var([0-9]+)$"
    q = text(
        """
        SELECT COALESCE(
            MAX((regexp_match(v.code, :pat))[1]::bigint),
            0
        ) + 1
        FROM opr_product_variants v
        INNER JOIN opr_products p ON p.id = v.product_id
        WHERE p.code = :pcode
          AND v.code IS NOT NULL
        """
    )
    res = await db.execute(q, {"pcode": product_code, "pat": pat})
    return int(res.scalar_one())


async def next_var_suffix_for_product(db: AsyncSession, product_id: int) -> int:
    """`product_id` 로 제품 code 조회 후 `next_var_suffix_for_product_code` 호출."""
    q = text("SELECT code FROM opr_products WHERE id = :pid")
    row = (await db.execute(q, {"pid": product_id})).scalar_one_or_none()
    if row is None:
        raise ValueError(f"opr_products.id={product_id} 없음")
    return await next_var_suffix_for_product_code(db, row)


def format_variant_code(product_code: str, suffix: int) -> str:
    return f"{product_code}_var{suffix}"

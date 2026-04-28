"""
공급망·데이터_mgmt 공통 차수 (같은 DB 기준).

- **0 (OPR)**: 원청. `opr_supply_chain_nodes`에는 넣지 않음(노드는 협력사만).
- **1, 2, 3…**: 협력사 차수 — `opr_supply_chain_nodes.tier`, data_mgmt `tier`, pcf `pcf_product_results.tier` 와 동일 값.
"""
from enum import IntEnum


class PartnerTier(IntEnum):
    OPR = 0
    TIER_1 = 1
    TIER_2 = 2
    TIER_3 = 3

# supply_chain v1 enums (상수)

bases·data_mgmt **동일 DB** 기준으로 쓰는 고정 값. **`PartnerTier`는 공급망 노드·데이터_mgmt `tier` 모두에 참조.**

| 열거 | 파일 | 용도 |
|------|------|------|
| **SupplyChainNodeStatus** | `supply_chain_node_status.py` | `opr_supply_chain_nodes.status`: added / invited / signed_up / approved |
| **PartnerTier** | `partner_tier.py` | `0`=원청(data만). `1,2,3…`=`supply_chain_nodes.tier` 및 협력사 data `tier` (4차↑는 `int`) |

진입: `from aifixr.apps.supply_chain.v1.models.enums import SupplyChainNodeStatus, PartnerTier, ...`

고객사·제품 코드 등 **자유 문자열**은 enum에 넣지 않음.

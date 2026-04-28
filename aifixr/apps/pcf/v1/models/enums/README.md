# PCF enums

| Enum | 컬럼 | 의미 |
|------|------|------|
| **PcfShareStatus** | `pcf_upstream_shares.status` | 하위→상위 공개: 미공유 / 공유 / 철회 |
| **PcfRunStatus** | `pcf_product_results.run_status` | 결과: 초안·차단(필수 하위 미공유)·준비·확정·대체됨 |
| **PcfContributionSource** | `pcf_result_contributions.source_type` | `own`(자사 직접) / `upstream_share`(하위가 넘긴 PCF 반영) |
| **PcfCalcRunKind** | `pcf_calculation_runs.run_kind` | `node_rollup`(한 노드 롤업) / `batch`(다건 일괄) |
| **PcfCalcRunStatus** | `pcf_calculation_runs.status` | 배치 엔진: pending / success / failed |

DB에는 `.value` 문자열(또는 정수 tier는 별도) 저장.

**타 앱**: `DataOwnerType`(data_mgmt), `PartnerTier`(supply_chain) — `pcf_product_results` 와 맞출 것.

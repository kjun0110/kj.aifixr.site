# data_mgmt v1 enums (상수)

bases 테이블의 **고정 문자열·기본값**과 동일한 값을 코드에서 쓸 때 사용.

| 열거 | 파일 | 용도 |
|------|------|------|
| **DataOwnerType** | `data_owner_type.py` | `owner_type`: opr(원청) / sup(협력사) |
| **OprTeam** | `opr_team.py` | 원청 `team`: purchase(구매) / esg |
| **SupSubmissionStatus** | `sup_submission_status.py` | 제출 상태 draft / submitted / revision_requested / approved |
| **SupSubmissionActorType** | `sup_submission_status.py` | 로그 `actor_type`: sup / upper_tier |
| **ReportingMonth** | `reporting_month.py` | `reporting_month` 컬럼과 동일 **1~12** (IntEnum). DB는 int 유지, 검증·API용 |
| **InputEnergyResourceCategory** | `input_energy_type.py` | 대분류: water(수자원) / energy(에너지) |
| **InputEnergyType** | `input_energy_type.py` | `opr_process_activities.input_energy_type`, `sup_energy_infos.energy_type`, **`opr_equipments.energy_type`** 동일 체계. **`standard_unit_for_input_energy()`** → kg / MJ / kWh |
| **TransportType** | `transport_type.py` | 원청 공정활동 등: 육상·항공·해상 (`land` / `air` / `sea`) |
| **TransportMeans** | `transport_means.py` | 원청과 쌍 검증용 운송수단; **`transport_means_for_type(tt)`** 로 하위 목록. 단위 **`TRANSPORT_STANDARD_UNIT`** = ton.km |
| **SupTransportMode** | `sup_transport_mode.py` | 협력사 **`sup_transport_infos.transport_mode`** 단일 선택: `land`·`sea`·`air`·`rail` (육운·해운·항공·철도). **`SUP_TRANSPORT_MODE_LABEL_KO`** |

**투입 에너지**: `INPUT_ENERGY_STANDARD_UNIT`, 한글 라벨 `INPUT_ENERGY_TYPE_LABEL_KO`.

**수송(원청)**: 타입 선택 후 수단만 해당 타입 하위에서 선택 (`is_transport_pair_valid`). **협력사 운송 탭**은 `SupTransportMode` 4종 단일 필드.

**`tier`(0=원청, 1=1차…)**: 정의는 **한 곳** — `aifixr.apps.supply_chain.v1.models.enums.PartnerTier` (data_mgmt `DataScopeMixin`도 동일 참조).

패키지 진입: `from aifixr.apps.data_mgmt.v1.models.enums import DataOwnerType, ...`

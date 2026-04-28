"""
원청 공정활동 저장 전 검증(레드 플래그).
이상치(노란)는 outlier_stub에서 별도. 레드가 있으면 저장 API가 DB에 쓰지 않음.
"""
from __future__ import annotations

from aifixr.apps.data_mgmt.v1.models.enums import InputEnergyType, TransportMeans, TransportType
from aifixr.apps.data_mgmt.v1.models.enums import is_transport_pair_valid, transport_means_for_type
from aifixr.apps.data_mgmt.v1.models.transfers.opr_data_mgmt import OprProcessActivityItem, ValidationFlag


class OprDataMgmtValidationService:
    def validate_process_activity_rows(
        self,
        rows: list[OprProcessActivityItem],
    ) -> list[ValidationFlag]:
        red: list[ValidationFlag] = []
        for idx, row in enumerate(rows):
            red.extend(self._validate_one(idx, row))
        return red

    def _validate_one(self, idx: int, row: OprProcessActivityItem) -> list[ValidationFlag]:
        out: list[ValidationFlag] = []
        tt = row.transport_type
        tm = row.transport_means
        if (tt or tm) and not (tt and tm):
            out.append(
                ValidationFlag(
                    code="transport_incomplete",
                    message="운송 유형·수단은 둘 다 입력하거나 둘 다 비워야 합니다.",
                    row_index=idx,
                )
            )
        elif tt and tm:
            try:
                ttype = TransportType(tt)
            except ValueError:
                out.append(
                    ValidationFlag(
                        code="transport_type_invalid",
                        message=f"알 수 없는 운송 유형: {tt}",
                        row_index=idx,
                    )
                )
            else:
                try:
                    means = TransportMeans(tm)
                except ValueError:
                    out.append(
                        ValidationFlag(
                            code="transport_means_invalid",
                            message=f"알 수 없는 운송 수단: {tm}",
                            row_index=idx,
                        )
                    )
                else:
                    if not is_transport_pair_valid(ttype, means):
                        allowed = ", ".join(
                            m.value for m in transport_means_for_type(ttype)
                        )
                        out.append(
                            ValidationFlag(
                                code="transport_pair_invalid",
                                message=f"운송 유형 {tt}에 허용되는 수단: {allowed}",
                                row_index=idx,
                            )
                        )
        ie = row.input_energy_type
        if ie:
            try:
                InputEnergyType(ie)
            except ValueError:
                out.append(
                    ValidationFlag(
                        code="input_energy_invalid",
                        message=f"알 수 없는 에너지 유형: {ie}",
                        row_index=idx,
                    )
                )
        return out

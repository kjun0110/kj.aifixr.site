"""제품 PCF 결과 분해용 배출 범주 (pcf_scope_emissions.scope)."""

from enum import StrEnum


class PcfEmissionScope(StrEnum):
    MATERIAL = "material"
    MINERAL = "mineral"
    ENERGY = "energy"
    WASTE = "waste"
    TRANSPORT = "transport"

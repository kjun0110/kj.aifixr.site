"""
운송수단. TransportType 별로 허용 목록이 갈림. 단위는 전 항목 ton.km.
"""
from __future__ import annotations

import enum
from typing import Final

from aifixr.apps.data_mgmt.v1.models.enums.transport_type import TransportType


class TransportMeans(enum.StrEnum):
    # 육상
    BCT = "bct"
    TRAIN = "train"  # 기차
    CONTAINER = "container"  # 컨테이너
    TANK_LORRY = "tank_lorry"  # 탱크로리
    TRUCK = "truck"  # 트럭
    # 항공
    AIR = "air"  # 항공
    # 해상
    COASTAL_BULK = "coastal_bulk"  # 내항선(벌크)
    OCEAN_BULK = "ocean_bulk"  # 외항선(벌크)
    OCEAN_CONTAINER = "ocean_container"  # 외항선(컨테이너)
    OCEAN_TANKER = "ocean_tanker"  # 외항선(탱커)


TRANSPORT_MEANS_LABEL_KO: Final[dict[str, str]] = {
    TransportMeans.BCT: "BCT",
    TransportMeans.TRAIN: "기차",
    TransportMeans.CONTAINER: "컨테이너",
    TransportMeans.TANK_LORRY: "탱크로리",
    TransportMeans.TRUCK: "트럭",
    TransportMeans.AIR: "항공",
    TransportMeans.COASTAL_BULK: "내항선(벌크)",
    TransportMeans.OCEAN_BULK: "외항선(벌크)",
    TransportMeans.OCEAN_CONTAINER: "외항선(컨테이너)",
    TransportMeans.OCEAN_TANKER: "외항선(탱커)",
}

_TRANSPORT_MEANS_BY_TYPE: Final[dict[TransportType, tuple[TransportMeans, ...]]] = {
    TransportType.LAND: (
        TransportMeans.BCT,
        TransportMeans.TRAIN,
        TransportMeans.CONTAINER,
        TransportMeans.TANK_LORRY,
        TransportMeans.TRUCK,
    ),
    TransportType.AIR: (TransportMeans.AIR,),
    TransportType.SEA: (
        TransportMeans.COASTAL_BULK,
        TransportMeans.OCEAN_BULK,
        TransportMeans.OCEAN_CONTAINER,
        TransportMeans.OCEAN_TANKER,
    ),
}

_MEANS_TO_TYPE: Final[dict[str, TransportType]] = {
    m.value: tt for tt, means in _TRANSPORT_MEANS_BY_TYPE.items() for m in means
}


def transport_means_for_type(transport_type: TransportType | str) -> tuple[TransportMeans, ...]:
    tt = transport_type if isinstance(transport_type, TransportType) else TransportType(transport_type)
    return _TRANSPORT_MEANS_BY_TYPE[tt]


def transport_type_for_means(means: TransportMeans | str) -> TransportType:
    key = means.value if isinstance(means, TransportMeans) else means
    return _MEANS_TO_TYPE[key]


def is_transport_pair_valid(transport_type: str | None, transport_means: str | None) -> bool:
    if not transport_type or not transport_means:
        return True
    try:
        return transport_type_for_means(transport_means).value == TransportType(transport_type).value
    except (KeyError, ValueError):
        return False

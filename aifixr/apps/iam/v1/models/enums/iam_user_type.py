"""users.user_type (공통 로그인 테이블)."""
from enum import StrEnum


class IamUserType(StrEnum):
    OPR = "opr"
    SUP = "sup"

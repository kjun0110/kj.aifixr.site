"""DataScopeMixin.owner_type — DB 값과 동일."""
from enum import StrEnum


class DataOwnerType(StrEnum):
    OPR = "opr"
    SUP = "sup"

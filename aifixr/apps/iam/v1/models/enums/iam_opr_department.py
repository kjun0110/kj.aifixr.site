"""원청 사용자 부서 — opr_profiles.department."""
from enum import StrEnum


class IamOprDepartment(StrEnum):
    ESG = "esg"
    PURCHASE = "purchase"

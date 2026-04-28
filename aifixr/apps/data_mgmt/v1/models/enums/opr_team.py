"""원청 구매/ESG 팀 구분 — 예: opr_contacts.team 등 연락·권한 스코프."""
from enum import StrEnum


class OprTeam(StrEnum):
    PURCHASE = "purchase"
    ESG = "esg"

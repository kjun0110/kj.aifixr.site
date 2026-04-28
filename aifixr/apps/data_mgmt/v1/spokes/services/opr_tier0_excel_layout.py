"""
Tier0 엑셀 다운로드(`build_tier0_export_xlsx_bytes`)와 업로드 파싱이 동일한
시트 제목·헤더 행을 쓰도록 한 곳에 정의합니다.
"""

from __future__ import annotations

# tab_id -> 한글 시트 제목(export 시 그대로 사용, openpyxl 제목 규칙만 적용)
TIER0_EXPORT_TAB_TITLES_KO: dict[int, str] = {
    8: "기업기본정보",
    1: "사업장정보",
    2: "담당자정보",
    3: "설비정보",
    4: "사업장담당자",
    5: "자재정보",
    6: "에너지정보",
    7: "생산정보",
    9: "운송정보",
}

# 업로드 미리보기·factory 저장에만 반영. 탭 1~3(사업장·담당자·설비) 시트는 워크북에 있어도 무시.
# 9=운송 — 미리보기·협력사 업로드 반영용(Tier0 저장 API는 별도 처리).
TIER0_EDITABLE_TAB_IDS: frozenset[int] = frozenset({4, 5, 6, 7, 9})

HEADERS_WORKPLACE_CONTACT: tuple[str, ...] = (
    "사업장명",
    "부서명",
    "직급",
    "직책",
    "이름",
    "이메일",
    "연락처",
)

HEADERS_MATERIAL: tuple[str, ...] = (
    "세부제품명",
    "공정명",
    "투입 자재명",
    "투입량",
    "투입량 단위",
    "자재 배출계수",
    "자재 배출계수 단위",
    "투입 광물 종류",
    "투입 광물량",
    "투입 광물량 단위",
    "광물 원산지",
    "광물 배출계수",
    "광물 배출계수 단위",
)

# 협력사 자재정보 시트 헤더(UI 스키마 기준)
SUP_HEADERS_MATERIAL: tuple[str, ...] = (
    "제품명",
    "투입 자재명",
    "투입량",
    "투입량 단위",
    "자재 배출계수",
    "자재 배출계수 단위",
    "투입 광물 종류",
    "투입 광물량",
    "투입 광물량 단위",
    "광물 원산지",
    "광물 배출계수",
    "광물 배출계수 단위",
)

HEADERS_ENERGY: tuple[str, ...] = (
    "세부제품명",
    "공정명",
    "에너지 유형",
    "에너지 사용량",
    "에너지 단위",
    "에너지 배출계수",
    "에너지 배출계수 단위",
)

# 협력사 에너지정보 시트 헤더(UI 스키마 기준)
SUP_HEADERS_ENERGY: tuple[str, ...] = (
    "제품명",
    "에너지 유형",
    "에너지 사용량",
    "에너지 단위",
    "에너지 배출계수",
    "에너지 배출계수 단위",
)

HEADERS_PRODUCTION: tuple[str, ...] = (
    "세부제품명",
    "사업장명",
    "생산량",
    "생산량 단위",
    "제품단위 실측 중량 (kg per unit)",
    "불량품량",
    "폐기물량",
    "폐기물량 단위",
    "폐기물 배출계수",
    "폐기물 배출계수 단위",
)

# 이전 엑셀(실측 중량 열 없음) 업로드 호환
HEADERS_PRODUCTION_LEGACY: tuple[str, ...] = (
    "세부제품명",
    "사업장명",
    "생산량",
    "생산량 단위",
    "불량품량",
    "폐기물량",
    "폐기물량 단위",
    "폐기물 배출계수",
    "폐기물 배출계수 단위",
)

# 더 이전 엑셀(불량품량 열도 없음) 업로드 호환
HEADERS_PRODUCTION_LEGACY_NO_DEFECTIVE: tuple[str, ...] = (
    "세부제품명",
    "사업장명",
    "생산량",
    "생산량 단위",
    "폐기물량",
    "폐기물량 단위",
    "폐기물 배출계수",
    "폐기물 배출계수 단위",
)

# 협력사 생산(납품) 제품정보 시트 헤더(UI 스키마 기준)
SUP_HEADERS_PRODUCTION: tuple[str, ...] = (
    "제품명",
    "납품일",
    "납품 수량(생산량)",
    "납품 단위 (unit)",
    "단위 실측 중량 (kg per unit)",
    "불량품 수량",
    "폐기물량",
    "폐기물량 단위",
    "폐기물 배출계수",
    "폐기물 배출계수 단위",
)

# 이전 협력사 엑셀(납품월 헤더) 업로드 호환
SUP_HEADERS_PRODUCTION_LEGACY: tuple[str, ...] = (
    "제품명",
    "납품월",
    "납품 수량(생산량)",
    "납품 단위 (unit)",
    "단위 실측 중량 (kg per unit)",
    "불량품 수량",
    "폐기물량",
    "폐기물량 단위",
    "폐기물 배출계수",
    "폐기물 배출계수 단위",
)

HEADERS_TRANSPORT: tuple[str, ...] = (
    "세부제품명",
    "출발지 국가",
    "출발지 상세 주소",
    "도착지 국가",
    "도착지 상세주소",
    "운송수단",
    "사용연료",
    "사용연료량",
    "사용연료량단위",
    "운송 물량",
    "물량 단위",
    "운송 배출계수",
    "운송 배출계수 단위",
)

# 협력사 운송정보 시트 헤더(UI 스키마 기준)
SUP_HEADERS_TRANSPORT: tuple[str, ...] = (
    "제품명",
    "출발지 국가",
    "출발지 상세 주소",
    "도착지 국가",
    "도착지 상세주소",
    "운송수단",
    "사용 연료",
    "사용 연료량",
    "사용 연료량 단위",
    "운송 물량",
    "물량 단위",
    "운송 배출계수",
    "운송 배출계수 단위",
)

HEADERS_TRANSPORT_LEGACY: tuple[str, ...] = (
    "세부제품명",
    "출발지 국가",
    "출발지 상세 주소",
    "도착지 국가",
    "도착지 상세주소",
    "운송수단",
    "운송 물량",
    "물량 단위",
    "운송 배출계수",
    "운송 배출계수 단위",
)


def tier0_safe_excel_sheet_title(title: str, max_len: int = 31) -> str:
    """`OprDataMgmtService._safe_excel_sheet_title` 와 동일."""
    for ch in r"[]*/\:?":
        title = title.replace(ch, "_")
    return title[:max_len]


def tier0_safe_title_by_tab_id(tab_id: int) -> str:
    ko = TIER0_EXPORT_TAB_TITLES_KO[tab_id]
    return tier0_safe_excel_sheet_title(ko)


def tab_id_for_sheet_title(sheet_title: str) -> int | None:
    """워크북 시트 제목(실제 저장된 문자열)으로 tab_id 역매핑."""
    st = (sheet_title or "").strip()
    for tid, ko in TIER0_EXPORT_TAB_TITLES_KO.items():
        if tier0_safe_excel_sheet_title(ko) == st:
            return tid
    return None

# -*- coding: utf-8 -*-
"""sup112.xlsx - 협력사112 시나리오 데이터 입력"""
from pathlib import Path

import openpyxl

excel_path = Path(__file__).resolve().parent / "data" / "sup112.xlsx"
wb = openpyxl.load_workbook(excel_path)

# 1. 기업기본정보
ws = wb["기업기본정보"]
ws["B2"] = "협력사 112"
ws["B3"] = "404-81-44444"
ws["B4"] = "대한민국"
ws["B5"] = "전라남도 광양시 제철로 200"
ws["B6"] = "69-400-2222"
ws["B7"] = "KR4048144444"
ws["B8"] = "https://gy-cobalt.co.kr"
ws["B9"] = "고발트"
ws["B10"] = "bt.ko@gy-cobalt.co.kr"
ws["B11"] = "061-790-3300"
ws["B13"] = "협력사 112"

# 2. 사업장정보
wpl = wb["사업장정보"]
wpl["A2"] = "협력사 112 광양 코발트 제련소"
wpl["B2"] = "404-81-44444"
wpl["C2"] = "0001"
wpl["D2"] = "대한민국"
wpl["E2"] = "전라남도 광양시 제철로 200"
wpl["F2"] = "고발트"
wpl["G2"] = "gy_smelter@gy-cobalt.co.kr"
wpl["H2"] = "061-790-3350"

# 3. 담당자정보
mgr = wb["담당자정보"]
mgr["B2"] = "품질보증팀"
mgr["C2"] = "과장 / 매니저"
mgr["D2"] = "엄격한"
mgr["E2"] = "quality.um@gy-cobalt.co.kr"
mgr["F2"] = "010-4444-3333"

# 4. 생산정보 (납품일 12일 -> 조회연월 2026-03 기준 2026-03-12)
prod = wb["생산정보"]
prod["A2"] = "코발트"
prod["B2"] = "2026-03-12"
prod["C2"] = 210
prod["D2"] = "kg"
prod["E2"] = 1
prod["F2"] = 5
prod["G2"] = 5.2
prod["H2"] = "kg"
prod["I2"] = 1.42
prod["J2"] = "kgCO2eq/kg"

# 5. 자재정보
mat = wb["자재정보"]
mat["A2"] = "코발트"
mat["B2"] = "코발트 정광 (Cobalt Concentrate)"
mat["C2"] = 250
mat["D2"] = "kg"
mat["E2"] = 11.5
mat["F2"] = "kgCO2eq/kg"
mat["G2"] = "코발트"
mat["H2"] = 250
mat["I2"] = "kg"
mat["J2"] = "콩고민주공화국 (DRC)"
mat["K2"] = 11.5
mat["L2"] = "kgCO2eq/kg"

# 6. 에너지정보
en = wb["에너지정보"]
en["A2"] = "코발트"
en["B2"] = "산업용 전력(을)"
en["C2"] = 8500
en["D2"] = "kWh"
en["E2"] = 0.4594
en["F2"] = "kgCO2eq/kWh"

# 7. 운송정보 (5톤 트럭·광양~포항, 경유)
tr = wb["운송정보"]
tr["A2"] = "코발트"
tr["B2"] = "대한민국"
tr["C2"] = "전라남도 광양시 제철로 200"
tr["D2"] = "대한민국"
tr["E2"] = "경상북도 포항시 남구 철강로 150 (협력사 11 포항 공장)"
tr["F2"] = "5톤 트럭"
tr["G2"] = "경유"
tr["H2"] = 48
tr["I2"] = "L"
tr["J2"] = 210
tr["K2"] = "kg"
tr["L2"] = 0.00018
tr["M2"] = "kgCO2eq/kg·km"

wb.save(excel_path)
print("[OK] saved:", excel_path)

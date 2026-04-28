# -*- coding: utf-8 -*-
"""sup111.xlsx - 협력사111 시나리오 데이터 입력"""
from pathlib import Path

import openpyxl

excel_path = Path(__file__).resolve().parent / "data" / "sup111.xlsx"
wb = openpyxl.load_workbook(excel_path)

# 1. 기업기본정보
ws = wb["기업기본정보"]
ws["B2"] = "협력사 111"
ws["B3"] = "606-81-33333"
ws["B4"] = "대한민국"
ws["B5"] = "울산광역시 남구 장생포로 50"
ws["B6"] = "69-300-1111"
ws["B7"] = "KR6068133333"
ws["B8"] = "https://ulsan-nickel.co.kr"
ws["B9"] = "정제련"
ws["B10"] = "jr.jung@ulsan-nickel.co.kr"
ws["B11"] = "052-250-1000"
ws["B13"] = "협력사 111"

# 2. 사업장정보
wpl = wb["사업장정보"]
wpl["A2"] = "협력사 111 울산 제1제련소"
wpl["B2"] = "606-81-33333"
wpl["C2"] = "0001"
wpl["D2"] = "대한민국"
wpl["E2"] = "울산광역시 남구 장생포로 50"
wpl["F2"] = "정제련"
wpl["G2"] = "ulsan_smelter@ulsan-nickel.co.kr"
wpl["H2"] = "052-250-2000"

# 3. 담당자정보
mgr = wb["담당자정보"]
mgr["B2"] = "환경안전팀"
mgr["C2"] = "과장 / 매니저"
mgr["D2"] = "박금속"
mgr["E2"] = "metal.park@ulsan-nickel.co.kr"
mgr["F2"] = "010-5555-4444"

# 4. 생산정보 (납품일 '10'일 -> 조회연월 2026-03 기준 2026-03-10)
prod = wb["생산정보"]
prod["A2"] = "니켈"
prod["B2"] = "2026-03-10"
prod["C2"] = 2200
prod["D2"] = "kg"
prod["E2"] = 1
prod["F2"] = 100
prod["G2"] = 18.4
prod["H2"] = "kg"
prod["I2"] = 1.25
prod["J2"] = "kgCO2eq/kg"

# 5. 자재정보
mat = wb["자재정보"]
mat["A2"] = "니켈"
mat["B2"] = "니켈 정광 (Nickel Concentrate)"
mat["C2"] = 2500
mat["D2"] = "kg"
mat["E2"] = 6.5
mat["F2"] = "kgCO2eq/kg"
mat["G2"] = "니켈"
mat["H2"] = 2500
mat["I2"] = "kg"
mat["J2"] = "인도네시아"
mat["K2"] = 6.5
mat["L2"] = "kgCO2eq/kg"

# 6. 에너지정보
en = wb["에너지정보"]
en["A2"] = "니켈"
en["B2"] = "산업용 전력(을)"
en["C2"] = 22000
en["D2"] = "kWh"
en["E2"] = 0.4594
en["F2"] = "kgCO2eq/kWh"

# 7. 운송정보 (25톤 트럭·울산~포항, 경유)
tr = wb["운송정보"]
tr["A2"] = "니켈"
tr["B2"] = "대한민국"
tr["C2"] = "울산광역시 남구 장생포로 50"
tr["D2"] = "대한민국"
tr["E2"] = "경상북도 포항시 남구 철강로 150 (협력사 11 포항 공장)"
tr["F2"] = "25톤 트럭"
tr["G2"] = "경유"
tr["H2"] = 125
tr["I2"] = "L"
tr["J2"] = 2200
tr["K2"] = "kg"
tr["L2"] = 0.00012
tr["M2"] = "kgCO2eq/kg·km"

wb.save(excel_path)
print("[OK] saved:", excel_path)

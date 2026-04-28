# -*- coding: utf-8 -*-
"""sup2.xlsx - 협력사2 시나리오 데이터 입력 (실제 시트/열 구조 반영)"""
from pathlib import Path

import openpyxl

excel_path = Path(__file__).resolve().parent / "data" / "sup2.xlsx"
wb = openpyxl.load_workbook(excel_path)

# 1. 기업기본정보
ws = wb["기업기본정보"]
ws["B2"] = "협력사 2"
ws["B3"] = "310-85-33333"
ws["B4"] = "대한민국"
ws["B5"] = "전라북도 정읍시 덕천면 망재로 129"
ws["B6"] = "69-000-1234"
ws["B7"] = "KR3108533333"
ws["B8"] = "https://supplier2.co.kr"
ws["B9"] = "김동박"
ws["B10"] = "contact@supplier2.co.kr"
ws["B11"] = "063-530-4114"
ws["B13"] = "협력사 2"

# 2. 사업장정보 (1행 헤더 A~H)
wpl = wb["사업장정보"]
wpl["A2"] = "협력사 2 정읍 제5공장"
wpl["B2"] = "310-85-33333"
wpl["C2"] = "0005"
wpl["D2"] = "대한민국"
wpl["E2"] = "전라북도 정읍시 덕천면 망재로 129"
wpl["F2"] = "김동박"
wpl["G2"] = "factory5@supplier2.co.kr"
wpl["H2"] = "063-530-4114"

# 3. 담당자정보
mgr = wb["담당자정보"]
mgr["B2"] = "탄소중립팀"
mgr["C2"] = "과장 / 매니저"
mgr["D2"] = "이구리"
mgr["E2"] = "copper.lee@supplier2.co.kr"
mgr["F2"] = "010-9999-8888"

# 4. 생산정보 (제품명: 원청 지정 동박 + 자체 관리명 병기)
prod = wb["생산정보"]
prod["A2"] = "동박"
prod["B2"] = "2026-04-01"
prod["C2"] = 1250
prod["D2"] = "kg"
prod["E2"] = 1
prod["F2"] = 50
prod["G2"] = 15.0
prod["H2"] = "kg"
prod["I2"] = 1.15
prod["J2"] = "kgCO2eq/kg"

# 5. 자재정보
mat = wb["자재정보"]
mat["A2"] = "동박(Copper Foil)"
mat["B2"] = "전기동 (Cathode)"
mat["C2"] = 1220
mat["D2"] = "kg"
mat["E2"] = 4.5
mat["F2"] = "kgCO2eq/kg"
mat["G2"] = "구리(Copper)"
mat["H2"] = 1220
mat["I2"] = "kg"
mat["J2"] = "칠레"
mat["K2"] = 4.5
mat["L2"] = "kgCO2eq/kg"

# 6. 에너지정보
en = wb["에너지정보"]
en["A2"] = "동박(Copper Foil)"
en["B2"] = "산업용 전력(을)"
en["C2"] = 8500
en["D2"] = "kWh"
en["E2"] = 0.4594
en["F2"] = "kgCO2eq/kWh"

# 7. 운송정보 (10톤 트럭·정읍~울산 편도 가정: 경유 소비)
tr = wb["운송정보"]
tr["A2"] = "동박(Copper Foil)"
tr["B2"] = "대한민국"
tr["C2"] = "전라북도 정읍시 (협력사 2)"
tr["D2"] = "대한민국"
tr["E2"] = "울산광역시 울주군 (원청사 울산공장)"
tr["F2"] = "10톤 트럭"
tr["G2"] = "경유"
tr["H2"] = 95
tr["I2"] = "L"
tr["J2"] = 1200
tr["K2"] = "kg"
tr["L2"] = 0.00015
tr["M2"] = "kgCO2eq/kg·km"

wb.save(excel_path)
print("[OK] saved:", excel_path)

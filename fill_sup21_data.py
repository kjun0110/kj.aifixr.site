# -*- coding: utf-8 -*-
"""sup21.xlsx - 협력사1 시나리오 데이터 입력"""
from pathlib import Path

import openpyxl

excel_path = Path(__file__).resolve().parent / "data" / "sup21.xlsx"
wb = openpyxl.load_workbook(excel_path)

# 1. 기업기본정보
ws = wb["기업기본정보"]
ws["B2"] = "협력사 1"
ws["B3"] = "111-81-12345"
ws["B4"] = "대한민국"
ws["B5"] = "충청북도 청주시 흥덕구 산단로 XXX"
ws["B6"] = "69-500-1111"
ws["B7"] = "KR1118112345"
ws["B8"] = "https://supplier1-cathode.co.kr"
ws["B9"] = "주양극"
ws["B10"] = "ceo@supplier1.co.kr"
ws["B11"] = "043-210-1234"
ws["B13"] = "협력사 1"

# 2. 사업장정보
wpl = wb["사업장정보"]
wpl["A2"] = "청주 제1공장"
wpl["B2"] = "111-81-12345"
wpl["C2"] = "0001"
wpl["D2"] = "대한민국"
wpl["E2"] = "충청북도 청주시 흥덕구 산단로 XXX"
wpl["F2"] = "주양극"
wpl["G2"] = "cj_factory@supplier1.co.kr"
wpl["H2"] = "043-210-1234"

# 3. 담당자정보
mgr = wb["담당자정보"]
mgr["B2"] = "ESG전략팀"
mgr["C2"] = "팀장"
mgr["D2"] = "김환경"
mgr["E2"] = "eco.kim@supplier1.co.kr"
mgr["F2"] = "010-1234-5678"

# 4. 생산정보
prod = wb["생산정보"]
prod["A2"] = "전기동"
prod["B2"] = "2026-03-20"
prod["C2"] = 1220
prod["D2"] = "kg"
prod["E2"] = 1
prod["F2"] = 20
prod["G2"] = 8.2
prod["H2"] = "kg"
prod["I2"] = 1.05
prod["J2"] = "kgCO2eq/kg"

# 5. 자재정보
mat = wb["자재정보"]
mat["A2"] = "전기동"
mat["B2"] = "구리 정광 (Copper Concentrate)"
mat["C2"] = 4150
mat["D2"] = "kg"
mat["E2"] = 2.1
mat["F2"] = "kgCO2eq/kg"
mat["G2"] = "구리(Copper)"
mat["H2"] = 4150
mat["I2"] = "kg"
mat["J2"] = "칠레"
mat["K2"] = 2.1
mat["L2"] = "kgCO2eq/kg"

# 6. 에너지정보
en = wb["에너지정보"]
en["A2"] = "전기동"
en["B2"] = "산업용 전력(을)"
en["C2"] = 11500
en["D2"] = "kWh"
en["E2"] = 0.4594
en["F2"] = "kgCO2eq/kWh"

# 7. 운송정보 (10톤 트럭·청주~정읍, 경유)
tr = wb["운송정보"]
tr["A2"] = "전기동"
tr["B2"] = "대한민국"
tr["C2"] = "충청북도 청주시"
tr["D2"] = "대한민국"
tr["E2"] = "전라북도 정읍시"
tr["F2"] = "10톤 트럭"
tr["G2"] = "경유"
tr["H2"] = 95
tr["I2"] = "L"
tr["J2"] = 1220
tr["K2"] = "kg"
tr["L2"] = 0.00015
tr["M2"] = "kgCO2eq/kg·km"

wb.save(excel_path)
print("[OK] saved:", excel_path)

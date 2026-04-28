"""
BIZNO 사업자등록번호 조회 API 클라이언트

BIZNO API: https://bizno.net/openapi.asp
"""
from __future__ import annotations

import os
from typing import Optional
import xml.etree.ElementTree as ET

import httpx


class BiznoClient:
    """
    BIZNO 사업자등록번호 조회 API 클라이언트
    
    사업자번호로 회사 정보를 조회합니다.
    """
    
    BASE_URL = "https://bizno.net/api/fapi"
    
    def __init__(self, api_key: str | None = None):
        """
        Args:
            api_key: BIZNO API 키 (없으면 환경변수에서 읽음)
        """
        self.api_key = api_key or os.getenv("BIZNO_API_KEY")
        if not self.api_key:
            raise ValueError("BIZNO_API_KEY가 설정되지 않았습니다. 환경변수를 확인하세요.")
    
    def _clean_business_number(self, business_number: str) -> str:
        """
        사업자번호에서 하이픈 제거
        
        Args:
            business_number: 사업자번호 (예: "123-45-67890" 또는 "1234567890")
        
        Returns:
            하이픈이 제거된 사업자번호 (예: "1234567890")
        """
        return business_number.replace("-", "").strip()
    
    async def get_business_info(self, business_number: str, use_mock: bool = False) -> Optional[dict]:
        """
        사업자번호로 회사 정보 조회
        
        Args:
            business_number: 사업자번호 (하이픈 있어도 됨)
            use_mock: Mock 데이터 사용 여부
        
        Returns:
            성공 시:
            {
                "business_number": "1234567890",
                "company_name": "주식회사 테스트",
                "representative": "홍길동",
                "address": "서울특별시 강남구...",
                "status": "계속사업자",
                "tax_type": "일반",
                "valid": True
            }
            
            실패 시: None
        
        Raises:
            httpx.HTTPError: 네트워크 오류 시
        """
        # 0. Mock 데이터 (테스트용)
        if use_mock:
            return {
                "business_number": business_number,
                "company_name": "주식회사 테스트",
                "representative": "홍길동",
                "address": "서울특별시 강남구 테헤란로 123",
                "status": "계속사업자",
                "tax_type": "일반",
                "valid": True,
            }
        
        # 1. 사업자번호 정제 (하이픈 제거)
        clean_number = self._clean_business_number(business_number)
        
        # 2. URL 구성 (GET 요청)
        url = f"{self.BASE_URL}?key={self.api_key}&gb=1&q={clean_number}"
        
        # 3. GET 요청
        async with httpx.AsyncClient() as client:
            try:
                print(f"[BIZNO API] 요청 URL: {url}")
                
                response = await client.get(
                    url,
                    headers={
                        "Accept": "application/json",
                    },
                    timeout=10.0,
                )
                
                print(f"[BIZNO API] 응답 상태: {response.status_code}")
                print(f"[BIZNO API] 응답 내용: {response.text[:500]}")
                
                # 4. 응답 상태 확인
                if response.status_code != 200:
                    return None
                
                # 5. XML 파싱
                root = ET.fromstring(response.text)
                
                # 6. resultCode 확인
                result_code = root.find(".//resultCode")
                if result_code is None or result_code.text != "0":
                    return None
                
                # 7. item 데이터 추출
                item = root.find(".//item")
                if item is None:
                    return None
                
                # 8. 응답 포맷팅
                return {
                    "business_number": item.findtext("bno", "").replace("-", ""),
                    "company_name": item.findtext("company", ""),
                    "representative": item.findtext("ceo", ""),
                    "address": item.findtext("address", ""),
                    "status": item.findtext("bstt", ""),
                    "tax_type": item.findtext("taxtype", ""),
                    "valid": item.findtext("bstt") == "계속사업자",
                }
                
            except httpx.HTTPError:
                # 네트워크 오류 등
                return None

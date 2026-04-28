"""사업자 정보 조회 API"""
from fastapi import APIRouter, HTTPException

from aifixr.shared.business_info import BiznoClient

router = APIRouter()


@router.get("/business/verify/{business_number}")
async def verify_business_number(business_number: str, mock: bool = False):
    """
    사업자번호로 회사 정보 조회 (BIZNO API 사용)
    
    Args:
        business_number: 사업자번호 (하이픈 있어도 됨)
            예: "123-45-67890" 또는 "1234567890"
        mock: Mock 데이터 사용 여부 (테스트용)
    
    Returns:
        200: 회사 정보
        {
            "success": true,
            "business_number": "1234567890",
            "company_name": "주식회사 테스트",
            "representative": "홍길동",
            "address": "서울특별시 강남구...",
            "status": "계속사업자",
            "tax_type": "일반",
            "valid": true
        }
        
        404: 사업자 정보를 찾을 수 없음
        500: API 오류
    
    Example:
        GET /api/iam/business/verify/123-45-67890
        GET /api/iam/business/verify/1234567890
        GET /api/iam/business/verify/1234567890?mock=true
    """
    try:
        # BIZNO API 클라이언트 생성
        client = BiznoClient()
        
        # 사업자 정보 조회
        result = await client.get_business_info(business_number, use_mock=mock)
        
        if result is None:
            raise HTTPException(
                status_code=404,
                detail="사업자 정보를 찾을 수 없습니다. 사업자번호를 확인해주세요.",
            )
        
        return {
            "success": True,
            **result,
        }
    
    except ValueError as e:
        # API 키 설정 오류
        raise HTTPException(
            status_code=500,
            detail=f"API 설정 오류: {str(e)}",
        )
    
    except Exception as e:
        # 기타 오류
        raise HTTPException(
            status_code=500,
            detail=f"조회 실패: {str(e)}",
        )

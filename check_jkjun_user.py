import asyncio
from aifixr.core.database.session import AsyncSessionLocal
from sqlalchemy import text

async def check():
    async with AsyncSessionLocal() as db:
        print('=== jkjun0110@naver.com 사용자 확인 ===\n')
        
        # 사용자 조회
        result = await db.execute(text("""
            SELECT id, login_id, user_type, is_active
            FROM users
            WHERE login_id = 'jkjun0110@naver.com'
        """))
        
        user_row = result.fetchone()
        if not user_row:
            print('사용자를 찾을 수 없습니다.')
            return
        
        print(f'User ID: {user_row.id}')
        print(f'Login ID: {user_row.login_id}')
        print(f'User Type: {user_row.user_type}')
        print(f'Is Active: {user_row.is_active}')
        
        # 프로필 조회
        print('\n=== 프로필 ===')
        result2 = await db.execute(text(f"""
            SELECT id, company_name, email, project_id, supplier_id
            FROM sup_profiles
            WHERE user_id = {user_row.id}
            ORDER BY id
        """))
        
        profiles = result2.fetchall()
        print(f'프로필 개수: {len(profiles)}\n')
        
        for row in profiles:
            print(f'Profile {row.id}:')
            print(f'  Company: {row.company_name}')
            print(f'  Email: {row.email}')
            print(f'  Project ID: {row.project_id}')
            print(f'  Supplier ID: {row.supplier_id}')
            
            # 공급망 노드 확인
            result3 = await db.execute(text(f"""
                SELECT id, tier, invitation_id, product_variant_id
                FROM opr_supply_chain_nodes
                WHERE supplier_id = {row.supplier_id}
                AND project_id = {row.project_id}
            """))
            
            node_row = result3.fetchone()
            if node_row:
                print(f'  Node ID: {node_row.id}')
                print(f'  Tier: {node_row.tier}')
                print(f'  Invitation ID: {node_row.invitation_id}')
                print(f'  Product Variant ID: {node_row.product_variant_id}')
                
                # 초대 정보
                if node_row.invitation_id:
                    result4 = await db.execute(text(f"""
                        SELECT id, product_id, product_variant_id, inviter_user_id
                        FROM inv_invitations
                        WHERE id = {node_row.invitation_id}
                    """))
                    
                    inv_row = result4.fetchone()
                    if inv_row:
                        print(f'  Invitation Product ID: {inv_row.product_id}')
                        print(f'  Invitation Product Variant ID: {inv_row.product_variant_id}')
                        print(f'  Inviter User ID: {inv_row.inviter_user_id}')
            print()

asyncio.run(check())

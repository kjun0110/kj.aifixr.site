import asyncio
from sqlalchemy import text
from aifixr.core.database import AsyncSessionLocal

async def check():
    async with AsyncSessionLocal() as db:
        # 협력사12 찾기
        r = await db.execute(text("""
            SELECT id, name
            FROM opr_suppliers
            WHERE name LIKE '%협력사12%' OR name LIKE '%협력사2%'
            ORDER BY id
        """))
        print("\n=== 협력사 목록 ===")
        for row in r:
            print(f"supplier_id={row.id}, name={row.name}")
        
        # supplier_id=23의 모든 노드
        r2 = await db.execute(text("""
            SELECT 
                n.id, 
                n.supplier_id, 
                n.supply_chain_node_id as parent_id,
                n.tier,
                n.product_variant_id,
                s.name as supplier_name
            FROM opr_supply_chain_nodes n
            LEFT JOIN opr_suppliers s ON n.supplier_id = s.id
            WHERE n.supplier_id = 23
            ORDER BY n.id
        """))
        print("\n=== supplier_id=23의 노드들 ===")
        for row in r2:
            print(f"node_id={row.id}, supplier={row.supplier_id}({row.supplier_name}), parent={row.parent_id}, tier={row.tier}, pv={row.product_variant_id}")

asyncio.run(check())

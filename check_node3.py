import asyncio
from sqlalchemy import text
from aifixr.core.database import AsyncSessionLocal

async def check():
    async with AsyncSessionLocal() as db:
        # 노드 3 정보
        r = await db.execute(text("""
            SELECT 
                n.id, 
                n.project_id, 
                n.product_variant_id, 
                n.supplier_id, 
                n.supply_chain_node_id as parent_id,
                n.tier,
                n.status,
                s.name as supplier_name
            FROM opr_supply_chain_nodes n
            LEFT JOIN opr_suppliers s ON n.supplier_id = s.id
            WHERE n.id = 3
        """))
        print("\n=== 노드 3 정보 ===")
        for row in r:
            print(f"node_id={row.id}, supplier={row.supplier_id}({row.supplier_name}), parent={row.parent_id}, tier={row.tier}")
        
        # 노드 3의 하위 노드들
        r2 = await db.execute(text("""
            SELECT 
                n.id, 
                n.supplier_id, 
                n.supply_chain_node_id as parent_id,
                n.tier,
                s.name as supplier_name
            FROM opr_supply_chain_nodes n
            LEFT JOIN opr_suppliers s ON n.supplier_id = s.id
            WHERE n.supply_chain_node_id = 3
            ORDER BY n.id
        """))
        print("\n=== 노드 3의 하위 노드들 ===")
        for row in r2:
            print(f"node_id={row.id}, supplier={row.supplier_id}({row.supplier_name}), parent={row.parent_id}, tier={row.tier}")

asyncio.run(check())

import asyncio
from sqlalchemy import text
from aifixr.core.database import AsyncSessionLocal

async def check():
    async with AsyncSessionLocal() as db:
        # 협력사23의 모든 노드
        r = await db.execute(text("""
            SELECT 
                n.id, 
                n.project_id, 
                n.product_variant_id, 
                n.supplier_id, 
                n.supply_chain_node_id as parent_id,
                n.tier,
                n.status,
                s.name as supplier_name,
                pv.name as variant_name
            FROM opr_supply_chain_nodes n
            LEFT JOIN opr_suppliers s ON n.supplier_id = s.id
            LEFT JOIN opr_product_variants pv ON n.product_variant_id = pv.id
            WHERE n.supplier_id = 23
            ORDER BY n.id
        """))
        print("\n=== 협력사23(협력사2)의 모든 노드 ===")
        for row in r:
            print(f"node_id={row.id}, project={row.project_id}, variant={row.product_variant_id}({row.variant_name}), parent={row.parent_id}, tier={row.tier}, status={row.status}")

asyncio.run(check())

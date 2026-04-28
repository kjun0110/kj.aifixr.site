import asyncio
from aifixr.core.database import AsyncSessionLocal
from aifixr.apps.pcf.v1.hub.orchestrators.pcf_orchestrator import PcfOrchestrator

async def check():
    async with AsyncSessionLocal() as db:
        orch = PcfOrchestrator(db)
        out = await orch.readiness_supplier(
            project_id=1,
            product_id=1,
            product_variant_id=1,
            supplier_id=1,
            reporting_year=2026,
            reporting_month=3,
            supply_chain_node_id=2,
        )
        if out:
            print(f"child_total={out.child_total}, child_shared_count={out.child_shared_count}")
            print(f"children count={len(out.children)}")
            for ch in out.children:
                print(f"  - {ch.supplier_name}: shared={ch.is_shared}")
        else:
            print("None")

asyncio.run(check())

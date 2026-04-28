"""opr_supply_chain_nodes.status — DB 값과 동일."""
from enum import StrEnum


class SupplyChainNodeStatus(StrEnum):
    ADDED = "added"
    INVITED = "invited"
    SIGNED_UP = "signed_up"
    APPROVED = "approved"

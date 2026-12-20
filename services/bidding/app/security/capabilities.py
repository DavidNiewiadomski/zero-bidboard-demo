from __future__ import annotations

from app.security.types import MembershipSnapshot


def resolve_capabilities(m: MembershipSnapshot) -> list[str]:
    caps: set[str] = {"opportunity:read"}
    if "owner_admin" in m.roles or "precon_manager" in m.roles:
        caps.update(
            {
                "pricing:view",
                "margin:view",
                "pricing:edit",
                "settings:manage",
                "opportunity:assign",
                "opportunity:bulk",
            }
        )
    elif m.pricing_access == "assigned":
        caps.add("pricing:view")
    elif m.pricing_access == "all":
        caps.add("pricing:view")
        if m.margin_permission:
            caps.add("margin:view")
    if m.submit_permission:
        caps.add("submit:execute")
    return sorted(caps)
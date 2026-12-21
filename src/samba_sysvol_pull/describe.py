"""The lines the role command prints and a pass logs."""

from __future__ import annotations

from .holder import Holder
from .plan import Plan
from .reference import Reference


# The PDC emulator holder, what it runs, and whether it is this controller.
def holder_line(holder: Holder) -> str:
    system = holder.operating_system or "no operatingSystem"
    mine = ", this controller" if holder.is_self else ""
    return f"PDC emulator holder: {holder.host} ({holder.kind}, {system}{mine})"


# The idmap reference, where it comes from, or why there is none.
def reference_line(reference: Reference | None, unknown: str | None) -> str:
    if reference is None:
        return f"idmap reference: none ({unknown})"
    origin = ("samba-idmap-sync's reference option" if reference.source == "setting"
              else "the PDC emulator holder")
    mine = ", this controller" if reference.holds else ""
    return f"idmap reference: {reference.host} ({origin}{mine})"


# The method of the pass, its source, and why.
def plan_line(chosen: Plan) -> str:
    if chosen.method == "none":
        return f"method: none, {chosen.why}"
    return f"method: {chosen.method} from {chosen.host}, {chosen.why}"


# The sshd port of an rsync pass and where it comes from.
def port_line(port: int, origin: str) -> str:
    return f"ssh port: {port} ({origin})"

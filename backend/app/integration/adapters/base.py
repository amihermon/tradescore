"""Adapter pattern for getting normalized shipment-entry data OUT of this
platform and into whatever the brokerage already files through (CargoWise,
Descartes, an in-house system). One interface, multiple implementations.

Design constraint carried over from the build spec: every adapter here is an
*export* — it hands off broker-approved data to a human-operated filing
platform. None of them transmit anything to CBP's ABI/ACE system directly,
and none of them run without a prior human approval already recorded on the
ShipmentEntry/LineItem rows (see app/api/shipments.py for where that gate
lives — approval is checked before an adapter is ever invoked).

`EntryFilingAdapter` below is the clearly-marked extension point for a
future certified-filer integration. It is intentionally unimplemented in
this phase; see the top-level README "Non-goals" section for why (CBP ABI/
ACE certification, bonding, and licensing infrastructure are a separate
undertaking from this software).
"""
import abc
import uuid
from dataclasses import dataclass

from app.models.shipment import ShipmentEntry


@dataclass
class ExportResult:
    destination_platform: str
    payload: dict           # exactly what was sent/produced — goes into the audit log verbatim
    file_bytes: bytes | None = None   # set for file-based adapters (CSV/XLSX)
    file_name: str | None = None
    delivered: bool = True
    detail: str | None = None


class ExportAdapter(abc.ABC):
    """Implement one of these per target broker platform / integration
    style. Adapters must only operate on line items whose `approved` flag is
    already True — enforce that at the call site, not inside the adapter,
    so the check is visible in one place (app/api/integration.py)."""

    platform_name: str

    @abc.abstractmethod
    def export(self, shipment: ShipmentEntry) -> ExportResult:
        """Produce the platform-specific representation of an approved
        shipment entry. Must not mutate the shipment; export is a read of
        already-approved data, and `review_status` transitions to
        EXPORTED_TO_FILING_PLATFORM only after this returns successfully."""
        raise NotImplementedError


class EntryFilingAdapter(abc.ABC):
    """Extension point for a certified ABI/ACE filer integration. NOT
    implemented in this phase — see README 'Non-goals'. A concrete
    implementation would either (a) delegate to a partner platform that is
    already CBP-certified and bonded, or (b) be built after this company
    pursues its own filer certification, its own CBP testing, and its own
    continuous bond. Do not wire a concrete subclass of this into any
    workflow that lacks a recorded human approval — that constraint is
    architectural, not just a policy note.
    """

    @abc.abstractmethod
    def file_entry(self, shipment: ShipmentEntry) -> None:
        raise NotImplementedError(
            "Direct ABI/ACE filing is out of scope for this build phase. "
            "See README.md 'Non-goals for this build phase'."
        )

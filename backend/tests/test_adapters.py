"""Integration-layer adapter tests. Constructs in-memory model instances
(no DB session needed) to verify: only approved line items export, field
mappings produce the expected column shape, and the EntryFilingAdapter
extension point stays unimplemented by design."""
import uuid

import pytest

from app.integration.adapters import FieldMapping, FlatFileExportAdapter, get_adapter
from app.integration.adapters.base import EntryFilingAdapter
from app.models.shipment import LineItem, ShipmentEntry


def _shipment_with_lines():
    shipment = ShipmentEntry(
        id=uuid.uuid4(), tenant_id=uuid.uuid4(),
        importer_of_record="Acme Importers LLC", seller="Foreign Seller Co",
        buyer="Acme Importers LLC", incoterms="FOB", total_value=10000, currency="USD",
    )
    approved = LineItem(
        id=uuid.uuid4(), tenant_id=shipment.tenant_id, shipment_id=shipment.id,
        line_number=1, description="Steel wire nails", quantity=500, unit_of_measure="KG",
        unit_price=2.5, country_of_origin="CN", approved=True, final_hts_code="7317.00.5503",
    )
    unapproved = LineItem(
        id=uuid.uuid4(), tenant_id=shipment.tenant_id, shipment_id=shipment.id,
        line_number=2, description="Cotton T-shirts", quantity=200, unit_of_measure="EA",
        unit_price=3.0, country_of_origin="VN", approved=False,
    )
    shipment.line_items = [approved, unapproved]
    return shipment


def test_flatfile_adapter_exports_only_approved_lines():
    shipment = _shipment_with_lines()
    adapter = FlatFileExportAdapter("cargowise", FieldMapping.cargowise_default(), file_format="csv")
    result = adapter.export(shipment)

    assert result.delivered
    assert len(result.payload["rows"]) == 1
    row = result.payload["rows"][0]
    assert row["CustomsLine.TariffCode"] == "7317.00.5503"
    assert row["Consignee.OrganizationCode"] == "Acme Importers LLC"
    assert b"7317.00.5503" in result.file_bytes


def test_flatfile_adapter_no_approved_lines_is_not_delivered():
    shipment = _shipment_with_lines()
    for li in shipment.line_items:
        li.approved = False
    adapter = FlatFileExportAdapter("descartes", FieldMapping.descartes_default(), file_format="csv")
    result = adapter.export(shipment)

    assert not result.delivered
    assert result.payload["rows"] == []


def test_get_adapter_registry():
    assert get_adapter("cargowise").platform_name == "cargowise"
    assert get_adapter("descartes").platform_name == "descartes"
    with pytest.raises(ValueError):
        get_adapter("not_a_real_platform")
    with pytest.raises(ValueError):
        get_adapter("webhook")  # missing required webhook_url


def test_entry_filing_adapter_is_unimplemented_by_design():
    class FakeFiler(EntryFilingAdapter):
        def file_entry(self, shipment):
            return super().file_entry(shipment)

    with pytest.raises(NotImplementedError):
        FakeFiler().file_entry(_shipment_with_lines())

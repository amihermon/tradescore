"""Configurable field-mapping so the same adapter can target different
brokerage's own column layouts and different platform versions (CargoWise
and Descartes flat-file formats vary by version and by customer
configuration in practice — this is not a fixed, one-shape-fits-all export).

A mapping is: normalized field name -> output column header. Brokerages
edit this via the admin API (or a config file placed under
backend/config/field_mappings/<tenant>.json) instead of code changes.
"""
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# CargoWise One "Universal Shipment" flat-file import researched shape.
# CargoWise's actual import templates are XML/EDI-based in most integrations,
# but CW also accepts a flattened CSV for simple customs-entry data via its
# Data Hub connector; column names below follow that convention
# (UniversalShipment header/line fields). Brokerages using a different
# CargoWise module or a customized import profile should override via the
# mapping dict, not by editing this file.
# ---------------------------------------------------------------------------
CARGOWISE_DEFAULT_MAPPING = {
    "importer_of_record": "Consignee.OrganizationCode",
    "seller": "Shipper.OrganizationCode",
    "buyer": "Consignee.OrganizationCode",
    "incoterms": "Incoterm.Code",
    "total_value": "GoodsValue.Value",
    "currency": "GoodsValue.Currency",
    "line_number": "CustomsLine.LineNo",
    "hts_code": "CustomsLine.TariffCode",
    "description": "CustomsLine.GoodsDescription",
    "quantity": "CustomsLine.Qty",
    "unit_of_measure": "CustomsLine.QtyUnit",
    "unit_price": "CustomsLine.UnitPrice",
    "country_of_origin": "CustomsLine.CountryOfOrigin",
}

CARGOWISE_HEADER_ORDER = [
    "Consignee.OrganizationCode", "Shipper.OrganizationCode", "Incoterm.Code",
    "GoodsValue.Value", "GoodsValue.Currency", "CustomsLine.LineNo",
    "CustomsLine.TariffCode", "CustomsLine.GoodsDescription", "CustomsLine.Qty",
    "CustomsLine.QtyUnit", "CustomsLine.UnitPrice", "CustomsLine.CountryOfOrigin",
]

# ---------------------------------------------------------------------------
# Descartes CustomsInfo / GLN flat-file import researched shape. Descartes'
# on-boarding docs for its customs entry import (used by e.g. Descartes
# Customs Info / eAutomate integrations) commonly specify a pipe- or
# comma-delimited layout keyed by these field names; again, brokerage-side
# customization is common, so this is the default, override-able mapping.
# ---------------------------------------------------------------------------
DESCARTES_DEFAULT_MAPPING = {
    "importer_of_record": "IOR_NAME",
    "seller": "SELLER_NAME",
    "buyer": "BUYER_NAME",
    "incoterms": "INCOTERM",
    "total_value": "ENTERED_VALUE",
    "currency": "CURRENCY_CODE",
    "line_number": "LINE_NO",
    "hts_code": "HTS_NUMBER",
    "description": "COMMODITY_DESC",
    "quantity": "QTY",
    "unit_of_measure": "UOM",
    "unit_price": "UNIT_PRICE",
    "country_of_origin": "COUNTRY_ORIGIN",
}

DESCARTES_HEADER_ORDER = [
    "IOR_NAME", "SELLER_NAME", "BUYER_NAME", "INCOTERM", "ENTERED_VALUE",
    "CURRENCY_CODE", "LINE_NO", "HTS_NUMBER", "COMMODITY_DESC", "QTY", "UOM",
    "UNIT_PRICE", "COUNTRY_ORIGIN",
]


@dataclass
class FieldMapping:
    field_to_column: dict
    header_order: list[str]

    @classmethod
    def cargowise_default(cls) -> "FieldMapping":
        return cls(dict(CARGOWISE_DEFAULT_MAPPING), list(CARGOWISE_HEADER_ORDER))

    @classmethod
    def descartes_default(cls) -> "FieldMapping":
        return cls(dict(DESCARTES_DEFAULT_MAPPING), list(DESCARTES_HEADER_ORDER))

    @classmethod
    def from_tenant_config(cls, config: dict) -> "FieldMapping":
        """Load a brokerage-specific override, e.g. from
        backend/config/field_mappings/<tenant>.json:
        {"field_to_column": {...}, "header_order": [...]}."""
        return cls(config["field_to_column"], config["header_order"])

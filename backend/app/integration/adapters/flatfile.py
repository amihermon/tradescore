"""CSV/XLSX export adapter shared by CargoWise and Descartes flavors — both
are flat, one-row-per-line-item exports with a configurable column mapping,
so a single implementation parameterized by FieldMapping covers both. Only
approved line items are ever written out."""
import io

import openpyxl

from app.integration.adapters.base import ExportAdapter, ExportResult
from app.integration.adapters.field_mapping import FieldMapping
from app.models.shipment import ShipmentEntry


class FlatFileExportAdapter(ExportAdapter):
    def __init__(self, platform_name: str, mapping: FieldMapping, file_format: str = "xlsx"):
        self.platform_name = platform_name
        self.mapping = mapping
        assert file_format in ("csv", "xlsx")
        self.file_format = file_format

    def _rows(self, shipment: ShipmentEntry) -> list[dict]:
        header_fields = {
            "importer_of_record": shipment.importer_of_record,
            "seller": shipment.seller,
            "buyer": shipment.buyer,
            "incoterms": shipment.incoterms,
            "total_value": float(shipment.total_value) if shipment.total_value is not None else None,
            "currency": shipment.currency,
        }
        rows = []
        for li in shipment.line_items:
            if not li.approved:
                continue  # export only broker-approved lines, never AI suggestions as-is
            row = dict(header_fields)
            row.update({
                "line_number": li.line_number,
                "hts_code": li.final_hts_code,
                "description": li.description,
                "quantity": float(li.quantity) if li.quantity is not None else None,
                "unit_of_measure": li.unit_of_measure,
                "unit_price": float(li.unit_price) if li.unit_price is not None else None,
                "country_of_origin": li.country_of_origin,
            })
            rows.append(row)
        return rows

    def export(self, shipment: ShipmentEntry) -> ExportResult:
        rows = self._rows(shipment)
        mapped_rows = [
            {self.mapping.field_to_column[f]: v for f, v in row.items() if f in self.mapping.field_to_column}
            for row in rows
        ]

        if not rows:
            return ExportResult(
                destination_platform=self.platform_name,
                payload={"rows": []},
                delivered=False,
                detail="No approved line items on this shipment; nothing exported.",
            )

        if self.file_format == "csv":
            buf = io.StringIO()
            buf.write(",".join(self.mapping.header_order) + "\r\n")
            for row in mapped_rows:
                buf.write(",".join(_csv_escape(row.get(col, "")) for col in self.mapping.header_order) + "\r\n")
            file_bytes = buf.getvalue().encode("utf-8")
            file_name = f"{self.platform_name}_export.csv"
        else:
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.append(self.mapping.header_order)
            for row in mapped_rows:
                ws.append([row.get(col, "") for col in self.mapping.header_order])
            out = io.BytesIO()
            wb.save(out)
            file_bytes = out.getvalue()
            file_name = f"{self.platform_name}_export.xlsx"

        return ExportResult(
            destination_platform=self.platform_name,
            payload={"rows": mapped_rows},
            file_bytes=file_bytes,
            file_name=file_name,
        )


def _csv_escape(value) -> str:
    s = "" if value is None else str(value)
    if any(c in s for c in (",", '"', "\n", "\r")):
        s = '"' + s.replace('"', '""') + '"'
    return s

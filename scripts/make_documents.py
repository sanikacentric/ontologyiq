"""Writes the synthetic documents for the fictional Tarnwick Pumps. Every name is invented."""
from pathlib import Path

import openpyxl
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

OUT = Path(__file__).parent.parent / "data/documents"

PDF = {
    "supply_risk_policy": ("Supply risk policy", "2026-06-01", [
        "This policy says how Tarnwick Pumps decides whether a disruption puts a customer at risk.",
        "A material stops when the site where its supplier makes it has an active disruption. A disruption that has ended no longer counts.",
        "A product is not exposed if stock of the stopped material lasts longer than the expected outage.",
        "A product is also not exposed if a backup supplier is approved for that material in that product. A backup counts only if the same disruption has not stopped the backup as well. A proposed backup does not count.",
        "A customer is at risk when it buys a product that is exposed, including exposure through parts inside kits and motor units.",
        "A certificate required by a customer applies to every current supplier of any material inside the products that customer buys. Backups are outside this rule until they ship.",
        "A material is single-sourced when it has one current supplier and no approved backup."]),
    "solvane_supply_agreement": ("Supply agreement: Solvane Chemicals", "2025-03-10", [
        "Solvane Chemicals supplies resin RX-9 and resin RX-2 to Tarnwick Pumps.",
        "Solvane Chemicals makes RX-9 at Lorvik Plant.",
        "Solvane Chemicals makes RX-2 at Lorvik Plant.",
        "Either party may end this agreement with 180 days of written notice. Deliveries are made in sealed 25 kg drums."]),
    "veltra_supply_agreement": ("Supply agreement: Veltra Magnetics", "2025-07-22", [
        "Veltra Magnetics supplies magnet alloy MA-1 to Tarnwick Pumps.",
        "Veltra Magnetics makes MA-1 at Ostrel Mill.",
        "Prices are reviewed every January against the published rare earth index."]),
    "backup_qualification_record": ("Backup supplier qualification record", "2026-09-14", [
        "Brightpoint Polymers is approved as a backup source of RX-9 for TP-200.",
        "Aldera Materials is approved as a backup source of RX-9 for TP-300.",
        "Approval covers only the product named. Each approval followed a 500 hour seal test.",
        "No other backup approvals are open or complete at the date of this record."]),
    "pennard_site_audit": ("Site audit: Pennard Works", "2026-10-05", [
        "The audit of Pennard Works was led by Ines Corvane over two days.",
        "Brightpoint Polymers makes RX-9 at Pennard Works.",
        "Two minor findings were raised on label storage. Both were closed on site."]),
    "norland_regulation_bulletin": ("Norland regulation bulletin 14", "2026-12-01", [
        "From 1 January 2027, Norland restricts persistent fluorinated substances in equipment delivered to its territory.",
        "The restriction applies to the finished equipment and to any part inside it.",
        "Sudmark has announced no similar measure."]),
}

XLSX = {
    "bill_of_materials": ("BOM", ["Parent", "Contains", "Quantity"], [
        ["TP-100", "Seal Kit SK-7", 1], ["TP-100", "Motor Unit MU-2", 1], ["TP-100", "Casting CI-6", 2],
        ["TP-200", "Seal Kit SK-4", 1], ["TP-200", "Motor Unit MU-2", 1], ["TP-200", "Control Board CB-1", 1],
        ["TP-300", "Seal Kit SK-4", 2], ["TP-300", "Motor Unit MU-5", 1], ["TP-300", "Control Board CB-1", 1],
        ["TP-400", "Seal Kit SK-7", 2], ["TP-400", "Motor Unit MU-5", 1], ["TP-400", "Casting CI-6", 3],
        ["Seal Kit SK-4", "RX-9", 1], ["Seal Kit SK-7", "RX-2", 1], ["Motor Unit MU-2", "CW-3", 4],
        ["Motor Unit MU-5", "CW-3", 6], ["Motor Unit MU-5", "MA-1", 8], ["Control Board CB-1", "MC-8", 1]]),
    "order_book": ("Orders", ["Customer", "Product", "Units", "Due"], [
        ["Ellisport Water", "TP-100", 40, "2027-03-01"], ["Lakemoor Utilities", "TP-100", 25, "2027-02-15"],
        ["Lakemoor Utilities", "TP-200", 12, "2027-03-20"], ["Castell Paper", "TP-200", 18, "2027-02-28"],
        ["Grayfield Chemical", "TP-300", 30, "2027-02-20"], ["Norhaven Shipping", "TP-400", 22, "2027-03-10"]]),
    "stock_report_january": ("Stock", ["Material", "Weeks of stock", "Counted on"], [
        ["RX-9", 1, "2027-01-11"], ["RX-2", 14, "2027-01-11"], ["MA-1", 2, "2027-01-11"],
        ["CW-3", 6, "2027-01-11"], ["MC-8", 5, "2027-01-11"], ["Casting CI-6", 8, "2027-01-11"]]),
    "certificate_register": ("Certificates", ["Supplier", "Certificate", "Valid until"], [
        ["Solvane Chemicals", "QS-70", "2027-09-30"], ["Veltra Magnetics", "QS-70", "2028-02-28"],
        ["Veltra Magnetics", "MarineSafe", "2027-12-31"], ["Oremark Metals", "QS-70", "2026-11-30"],
        ["Oremark Metals", "MarineSafe", "2027-06-30"], ["Kestmoor Electronics", "QS-70", "2027-05-31"],
        ["Dunlow Castings", "QS-70", "2027-08-31"]]),
}

TXT = {
    "lorvik_fire_notice": ("2027-01-06", [
        "Subject: Lorvik Fire", "The Lorvik Fire on 4 January affects Lorvik Plant. All production lines there are down.",
        "Status of the Lorvik Fire: active. The Lorvik Fire outage is expected to last 10 weeks."]),
    "ostrel_strike_notice": ("2027-01-12", [
        "Subject: Ostrel Strike", "The Ostrel Strike affects Ostrel Mill. Furnaces are cold and nothing is shipping.",
        "Status of the Ostrel Strike: active. The Ostrel Strike outage is expected to last 3 weeks."]),
    "quayle_flood_update": ("2026-11-20", [
        "Subject: Quayle Flood, final update", "The Quayle Flood affects Quayle Fab, as reported in October.",
        "Status of the Quayle Flood: ended. The Quayle Flood outage lasted 4 weeks and full output has resumed."]),
    "aldera_site_visit_note": ("2026-11-03", [
        "Site visit note, Aldera Materials",
        "We asked where the resin is really made. Aldera Materials makes RX-9 at Lorvik Plant, under a tolling deal with the plant owner. Its own building only repacks drums.",
        "Lunch was good. The next visit is planned for May."]),
    "resin_meeting_memo": ("2027-01-13", [
        "Resin meeting, short notes",
        "Brightpoint Polymers is proposed as a backup source of RX-9 for TP-300. Testing has not started and nothing is approved.",
        "Action: engineering to book the seal rig."]),
    "materials_handbook": ("2025-01-15", [
        "Materials handbook, extract",
        "RX-9 is a fluoropolymer. It is used where seals meet strong acids.",
        "RX-2 is an elastomer. It suits clean and salt water.",
        "Fluoropolymers belong to the family of persistent fluorinated substances.",
        "MA-1 and CW-3 are metals. Casting CI-6 is a metal. MC-8 is an electronic part."]),
    "supplier_directory": ("2026-08-19", [
        "Supplier directory, current sources",
        "Oremark Metals supplies CW-3. Oremark Metals makes CW-3 at Ostrel Mill, next to the magnet line.",
        "Oremark Metals also supplies Casting CI-6. Oremark Metals makes Casting CI-6 at Tarrow Yard.",
        "Dunlow Castings supplies Casting CI-6. Dunlow Castings makes Casting CI-6 at Hexby Foundry.",
        "Kestmoor Electronics supplies MC-8. Kestmoor Electronics makes MC-8 at Quayle Fab."]),
    "customer_profiles": ("2026-05-30", [
        "Customer profiles",
        "Grayfield Chemical is in Norland. Grayfield Chemical requires QS-70 from all suppliers.",
        "Castell Paper is in Norland. It asks for no certificate.",
        "Norhaven Shipping is in Norland. Norhaven Shipping requires MarineSafe from all suppliers.",
        "Lakemoor Utilities is in Sudmark. Lakemoor Utilities requires QS-70 from all suppliers.",
        "Ellisport Water is in Sudmark. It asks for no certificate."]),
    "payment_terms": ("2026-04-02", [
        "Payment terms", "Norhaven Shipping pays in 45 days. Grayfield Chemical pays in 30 days.",
        "Ellisport Water and Lakemoor Utilities pay in 60 days. Castell Paper pays on delivery."]),
    "autumn_newsletter": ("2026-09-30", [
        "Tarnwick autumn newsletter", "Stock of MA-1 covers 9 weeks, the best level in three years, says the warehouse team.",
        "The TP-400 won a design prize at the harbor fair.", "The canteen reopens on Monday."]),
    "warranty_terms": ("2026-02-11", [
        "Warranty terms", "All pumps carry a 24 month warranty from delivery. Seals are wear parts and are covered for 6 months.",
        "Claims need the serial number and a photo of the seal seat."]),
    "trade_fair_report": ("2026-10-22", [
        "Trade fair report", "Visitors asked about lead times for the TP-200 and TP-300. Several asked whether resin supply is safe.",
        "Norhaven Shipping visited twice and liked the TP-400 cutaway model."]),
    "training_calendar": ("2027-01-04", [
        "Training calendar", "Seal fitting, 18 February. Motor unit rewinding, 4 March. Safe handling of resin drums, 11 March."]),
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    style = getSampleStyleSheet()
    for name, (title, date, paras) in PDF.items():
        flow = [Paragraph(title, style["Title"]), Paragraph(f"Date: {date}", style["Normal"]), Spacer(1, 12)]
        for p in paras:
            flow += [Paragraph(p, style["Normal"]), Spacer(1, 9)]
        SimpleDocTemplate(str(OUT / f"{name}.pdf"), pagesize=A4, title=title, author="Tarnwick Pumps (fictional)",
                          invariant=1).build(flow)
    for name, (sheet, head, rows) in XLSX.items():
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = sheet
        for r in [head, *rows]:
            ws.append(r)
        wb.save(OUT / f"{name}.xlsx")
    for name, (date, paras) in TXT.items():
        (OUT / f"{name}.txt").write_text(f"Date: {date}\n\n" + "\n\n".join(paras) + "\n", encoding="utf-8")
    print(len(PDF) + len(XLSX) + len(TXT), "documents in", OUT)


if __name__ == "__main__":
    main()

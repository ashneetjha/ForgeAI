#!/usr/bin/env python3
"""Generate authentic multi-page PDF and CSV synthetic datasets for Demo 1 (HR) and Demo 2 (Ship Procurement)."""

from __future__ import annotations

import csv
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

ROOT = Path(__file__).resolve().parent.parent
DEMO_DIR = ROOT / "demo_data"


def write_pdf(path: Path, title: str, pages: list[list[tuple[str, str]]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("DocTitle", parent=styles["Title"], fontSize=16, spaceAfter=10)
    h_style = ParagraphStyle("SecHead", parent=styles["Heading2"], fontSize=12, spaceBefore=8, spaceAfter=4)
    body_style = ParagraphStyle("DocBody", parent=styles["BodyText"], fontSize=10, leading=14, spaceAfter=6)

    story = [Paragraph(title, title_style), Spacer(1, 4)]
    for p_idx, sections in enumerate(pages):
        if p_idx > 0:
            story.append(PageBreak())
        for heading, text in sections:
            story.append(Paragraph(heading, h_style))
            for para in text.strip().split("\n"):
                if para.strip():
                    story.append(Paragraph(para.strip(), body_style))
    doc.build(story)


def generate_hr_policy_data() -> None:
    hr_dir = DEMO_DIR / "hr_policy"
    hr_dir.mkdir(parents=True, exist_ok=True)

    # 1. Leave_Policy_2026.pdf (2 pages)
    write_pdf(
        hr_dir / "Leave_Policy_2026.pdf",
        "OceanTech Enterprises — Employee Leave Policy (FY 2026-27)",
        pages=[
            [
                (
                    "1. Annual / Privilege Leave",
                    "Full-time permanent employees are entitled to 21 working days of Annual Leave per calendar year, accrued at 1.75 days per completed month.\n"
                    "Maximum carry-forward into the next calendar year is capped at 10 working days; unused leave above 10 days lapses on December 31 unless encashed during separation.\n"
                    "Requests exceeding 5 consecutive working days require manager approval at least 15 calendar days in advance through the HRIS Leave Portal.",
                ),
                (
                    "2. Sick Leave & Medical Documentation",
                    "Employees receive 12 working days of paid Sick Leave per calendar year, credited upfront on January 1.\n"
                    "Sick Leave cannot be carried forward or encashed. Any sick leave exceeding 2 consecutive working days requires a registered medical practitioner's certificate uploaded within 3 working days of resuming duty.",
                ),
                (
                    "3. Casual Leave",
                    "Employees are granted 7 working days of Casual Leave per year for urgent personal matters.\n"
                    "A maximum of 3 consecutive working days may be availed as Casual Leave at one time, and Casual Leave cannot be combined with Annual Leave without Director approval.",
                ),
            ],
            [
                (
                    "4. Parental Leave (Maternity & Paternity)",
                    "Maternity Leave: Eligible female employees who have worked at least 80 days in the preceding 12 months receive 26 weeks of fully paid Maternity Leave for the first two children (12 weeks for subsequent children), aligned with the Maternity Benefit Act.\n"
                    "Paternity Leave: Male employees receive 15 working days of paid Paternity Leave, which must be availed within 6 months of the child's birth or legal adoption.",
                ),
                (
                    "5. Bereavement Leave & Compensatory Off",
                    "Bereavement Leave: 5 working days of paid leave is granted in the event of the loss of an immediate family member (spouse, child, parent, or sibling).\n"
                    "Compensatory Off (Comp-Off): Employees authorized to work on a public holiday or weekend earn 1 Comp-Off day, which must be redeemed within 45 calendar days.",
                ),
                (
                    "6. Bilingual Quick Reference (Hindi / English Summary)",
                    "Note for Hindi-speaking employees: Annual Leave (Varshik Chutti) = 21 days/year (10 days carry-forward); Sick Leave (Bimari Avkash) = 12 days/year (certificate needed for >2 days); Casual Leave = 7 days/year; Maternity = 26 weeks; Paternity = 15 working days.",
                ),
            ],
        ],
    )

    # 2. Attendance_Policy_2026.pdf (2 pages)
    write_pdf(
        hr_dir / "Attendance_Policy_2026.pdf",
        "OceanTech Enterprises — Attendance, Shift & Hybrid Work Policy (2026)",
        pages=[
            [
                (
                    "1. Standard Working Hours & Core Time",
                    "Standard office working hours are 9:30 AM to 6:30 PM IST, Monday through Friday (9 hours/day including a 45-minute lunch break; 45 total hours per week).\n"
                    "All employees must record daily attendance via biometric access or the verified HRIS geo-tagged mobile check-in before 9:45 AM IST.",
                ),
                (
                    "2. Grace Period & Late Arrival Rules",
                    "A daily grace period of 15 minutes (up to 9:45 AM IST) is permitted without penalty.\n"
                    "Employees are allowed a maximum of 3 late arrivals (between 9:46 AM and 10:30 AM) per calendar month. Every subsequent late mark triggers a 0.5-day Casual Leave deduction.",
                ),
            ],
            [
                (
                    "3. Hybrid & Work From Home (WFH) Policy",
                    "Eligible roles follow a hybrid schedule with 3 mandatory in-office core days (Tuesday, Wednesday, and Thursday) and up to 2 WFH days per week (Monday and Friday) with prior manager approval.\n"
                    "Extended remote work from another city requires written VP approval and is capped at 15 working days per year.",
                ),
                (
                    "4. Overtime & Night Shift Allowance",
                    "Overtime pay applies strictly to Grade L1 to L3 operational staff who receive written pre-approval from their department head, compensated at 1.5x the standard hourly base rate.\n"
                    "Employees scheduled on rostered night shifts (10:00 PM – 6:30 AM IST) receive a Night Shift Allowance of INR 450 per completed night shift plus company-provided cab transport.",
                ),
            ],
        ],
    )

    # 3. Employee_Benefits_2026.pdf (2 pages)
    write_pdf(
        hr_dir / "Employee_Benefits_2026.pdf",
        "OceanTech Enterprises — Employee Benefits & Insurance Handbook (2026)",
        pages=[
            [
                (
                    "1. Group Health Insurance (Mediclaim)",
                    "All permanent employees are covered from Day 1 under a corporate Group Health Insurance family floater of INR 10,00,000 (10 Lakhs) per policy year.\n"
                    "Coverage includes the employee, spouse, up to 2 dependent children, and dependent parents. Claims for dependent parents carry a 10% co-pay; employee, spouse, and children claims carry 0% co-pay.\n"
                    "Pre-existing conditions are covered from Day 1 with no waiting period, and maternity hospitalization is capped at INR 1,25,000 for normal delivery and INR 1,75,000 for C-section.",
                ),
                (
                    "2. Wellness, Internet & Learning Allowances",
                    "Wellness & Fitness Reimbursement: Up to INR 18,000 per financial year for gym memberships, yoga, preventive health checkups, or mental health counseling.\n"
                    "Home Office & Internet Stipend: INR 2,500 per month reimbursed via payroll for broadband and ergonomic utilities.\n"
                    "Learning & Certification Stipend: Up to INR 40,000 per year for job-relevant technical courses or certifications, reimbursed upon submitting proof of completion with >=80% score or pass certificate.",
                ),
            ],
            [
                (
                    "3. Retirement & Statutory Benefits",
                    "Employees' Provident Fund (EPF): OceanTech matches 12% of Basic Salary monthly into the statutory EPF account.\n"
                    "Gratuity: Payable in accordance with the Payment of Gratuity Act upon completing 5 continuous years of service.\n"
                    "Group Term Life Insurance: Coverage equal to 3x annual fixed CTC for all permanent employees at zero employee premium.",
                ),
                (
                    "4. Separation Notice Period & Exclusions",
                    "Standard separation notice period is 60 calendar days for confirmed employees and 15 calendar days during the 6-month probation period.\n"
                    "This handbook does not cover individualized executive compensation packages, personal tax filing advice, or external legal counsel.",
                ),
            ],
        ],
    )

    # Create HR Policy v2 folder for Stretch Goal S5 (Document Regression Mode)
    hr_v2 = DEMO_DIR / "hr_policy_v2"
    hr_v2.mkdir(parents=True, exist_ok=True)
    # Copy unchanged Attendance & Benefits PDFs
    (hr_v2 / "Attendance_Policy_2026.pdf").write_bytes((hr_dir / "Attendance_Policy_2026.pdf").read_bytes())
    (hr_v2 / "Employee_Benefits_2026.pdf").write_bytes((hr_dir / "Employee_Benefits_2026.pdf").read_bytes())
    # Write MODIFIED Leave_Policy_2026.pdf (changed Annual Leave 21 -> 24, carry-forward 10 -> 12, Sick Leave 12 -> 14)
    write_pdf(
        hr_v2 / "Leave_Policy_2026.pdf",
        "OceanTech Enterprises — Employee Leave Policy (FY 2026-27 Revision 2)",
        pages=[
            [
                (
                    "1. Annual / Privilege Leave (Revised Q3 2026)",
                    "Full-time permanent employees are entitled to 24 working days of Annual Leave per calendar year, accrued at 2.0 days per completed month.\n"
                    "Maximum carry-forward into the next calendar year is capped at 12 working days; unused leave above 12 days lapses on December 31.\n"
                    "Requests exceeding 5 consecutive working days require manager approval at least 10 calendar days in advance through the HRIS Leave Portal.",
                ),
                (
                    "2. Sick Leave & Medical Documentation (Revised)",
                    "Employees receive 14 working days of paid Sick Leave per calendar year, credited upfront on January 1.\n"
                    "Any sick leave exceeding 3 consecutive working days requires a medical certificate.",
                ),
                (
                    "3. Casual Leave",
                    "Employees are granted 7 working days of Casual Leave per year. Maximum 3 consecutive days at one time.",
                ),
            ],
            [
                (
                    "4. Parental Leave (Maternity & Paternity)",
                    "Maternity Leave: 26 weeks paid for the first two children.\n"
                    "Paternity Leave: 15 working days paid within 6 months of birth or adoption.",
                ),
                (
                    "5. Bereavement & Comp-Off",
                    "Bereavement Leave: 5 working days paid. Comp-Off must be redeemed within 60 calendar days.",
                ),
            ],
        ],
    )
    (hr_v2 / "Remote_Work_Addendum_2026.md").write_text(
        "# Remote Work Addendum (Q3 2026)\n\n"
        "- Monsoon & Emergency Weather WFH: Up to 4 additional ad-hoc WFH days per quarter during official municipal weather alerts.\n"
        "- International temporary remote work is NOT permitted due to tax and data-residency compliance.\n",
        encoding="utf-8",
    )


def generate_ship_procurement_data() -> None:
    ship_dir = DEMO_DIR / "ship_procurement"
    ship_dir.mkdir(parents=True, exist_ok=True)

    # 1. spare_parts_catalogue.csv
    rows = [
        ["SP-1001", "Main Engine Fuel Injector Valve", "Propulsion", "Panamax / Bulk Carrier", "1450.00", "18", "Rotterdam Hub", "SUP-01", "5", "Yes", "2"],
        ["SP-1002", "Turbocharger Cartridge Kit TPL77-B", "Propulsion", "Container Vessel", "6800.00", "4", "Hamburg Depot", "SUP-05", "12", "Yes", "1"],
        ["SP-1003", "Cylinder Liner O-Ring Seal Set", "Propulsion", "Panamax / Bulk Carrier", "185.00", "64", "Mumbai Port Hub", "SUP-04", "3", "Yes", "4"],
        ["SP-1004", "Oily Water Bilge Separator Filter 15ppm", "Environmental", "All IMO Vessels", "320.00", "42", "Rotterdam Hub", "SUP-03", "4", "Yes", "2"],
        ["SP-1005", "Auxiliary Generator AVR Controller", "Electrical", "Container Vessel", "940.00", "9", "Yokohama Hub", "SUP-02", "7", "Yes", "1"],
        ["SP-1006", "Seawater Cooling Pump Impeller (NiAlCu)", "Cooling", "Tanker / Bulk Carrier", "780.00", "15", "Rotterdam Hub", "SUP-03", "6", "Yes", "1"],
        ["SP-1007", "Exhaust Gas Valve Spindle (Nimonic 80A)", "Propulsion", "VLCC Tanker", "2150.00", "6", "Hamburg Depot", "SUP-05", "10", "Yes", "2"],
        ["SP-1008", "High-Pressure Relief Valve 32 Bar", "Safety", "All IMO Vessels", "410.00", "27", "Rotterdam Hub", "SUP-03", "4", "Yes", "2"],
        ["SP-1009", "Lube Oil Purifier Bowl Disc Stack", "Lubrication", "Panamax / Bulk Carrier", "1290.00", "11", "Yokohama Hub", "SUP-02", "8", "Yes", "1"],
        ["SP-1010", "Steering Gear Hydraulic Ram Seal Kit", "Deck & Steering", "Container Vessel", "560.00", "14", "Mumbai Port Hub", "SUP-04", "5", "Yes", "1"],
        ["SP-1011", "Fresh Water Generator Titanium Plate Pack", "Auxiliary", "All IMO Vessels", "1890.00", "7", "Rotterdam Hub", "SUP-01", "9", "Yes", "1"],
        ["SP-1012", "Main Air Compressor Piston Ring Set", "Compressed Air", "Bulk Carrier", "245.00", "38", "Mumbai Port Hub", "SUP-04", "3", "Yes", "2"],
        ["SP-1013", "Ballast Water UV Lamp Quartz Sleeve", "Environmental", "All IMO Vessels", "295.00", "0", "Rotterdam Hub", "SUP-01", "14", "Yes", "4"],
        ["SP-1014", "Radar Magnetron X-Band 25kW", "Navigation", "Container Vessel", "1620.00", "5", "Yokohama Hub", "SUP-02", "6", "Yes", "1"],
        ["SP-1015", "Anchor Windlass Brake Lining Band", "Deck & Steering", "VLCC Tanker", "870.00", "8", "Mumbai Port Hub", "SUP-04", "7", "Yes", "2"],
        ["SP-1016", "Boiler Flame Scanner Optical Sensor", "Auxiliary", "Tanker / Bulk Carrier", "485.00", "19", "Hamburg Depot", "SUP-05", "5", "Yes", "1"],
    ]
    headers = [
        "part_number",
        "part_name",
        "category",
        "vessel_class",
        "unit_price_usd",
        "stock_qty",
        "warehouse",
        "supplier_id",
        "lead_time_days",
        "imo_certified",
        "min_order_qty",
    ]
    with (ship_dir / "spare_parts_catalogue.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(headers)
        writer.writerows(rows)

    # 2. Approved_Suppliers_Directory.pdf (2 pages)
    write_pdf(
        ship_dir / "Approved_Suppliers_Directory.pdf",
        "Maritime Fleet Procurement — Approved Marine Spare Suppliers Directory (2026)",
        pages=[
            [
                (
                    "1. Vetted Tier-1 Marine Suppliers",
                    "SUP-01 — Nordic Marine Systems (Oslo & Rotterdam): Certified ISO 9001:2015 and DNV Type Approved. Specializes in fuel injection assemblies, freshwater generators, and ballast UV spares. Standard warranty: 18 months. Payment terms: Net 30.\n"
                    "SUP-02 — Nippon Propulsion Co. (Yokohama): Certified Lloyd's Register & ClassNK. Specializes in electrical AVR controllers, lube oil purifiers, and navigation radar magnetrons. Standard warranty: 24 months. Payment terms: Net 45.\n"
                    "SUP-03 — Rotterdam Valve Works (Rotterdam): Certified ABS & Bureau Veritas. Specializes in high-pressure relief valves, cooling impellers, and IMO 15ppm bilge separator filters. Standard warranty: 18 months. Payment terms: Net 30.",
                ),
                (
                    "2. Regional Fast-Dispatch Suppliers",
                    "SUP-04 — Mumbai Maritime Spares Pvt. Ltd. (Nhava Sheva / Mumbai): Certified IRS & ISO 9001. Fast 3-to-5 day dispatch across Indian Ocean ports for O-ring seal sets, steering hydraulic seals, compressor piston rings, and windlass brake linings. Standard warranty: 12 months. Payment terms: Net 30.\n"
                    "SUP-05 — Hamburg TurboTech GmbH (Hamburg): Certified DNV & Germanischer Lloyd. OEM-grade turbocharger cartridge kits, Nimonic exhaust valve spindles, and boiler flame sensors. Standard warranty: 24 months. Payment terms: Net 45.",
                ),
            ],
            [
                (
                    "3. Volume Discounts, Emergency Dispatch & Procurement Rules",
                    "Volume Pricing Tiers: Approved suppliers grant an 8% bulk discount on single-SKU orders of 10 to 24 units, and a 12% bulk discount on orders of 25 or more units.\n"
                    "Emergency Vessel-Off-Hire (AOG / Critical) Dispatch: Available from SUP-01, SUP-03, and SUP-05 within 24 hours for an express air-freight handling surcharge of USD 350 flat plus carrier freight.\n"
                    "Out-of-Stock Backorder Policy: Parts showing 0 stock_qty (such as SP-1013 Ballast Water UV Lamp Quartz Sleeve) require a 14-day factory restock lead time and cannot use 24-hour emergency dispatch.\n"
                    "Compliance Boundary: Procurement assistants may quote catalogue prices, compute totals/discounts, and verify supplier certifications, but CANNOT execute purchase orders, wire payments, or certify hull structural repairs.",
                ),
            ],
        ],
    )

    # 3. Technical_Specifications_Manual.pdf (2 pages)
    write_pdf(
        ship_dir / "Technical_Specifications_Manual.pdf",
        "Marine Engineering — Critical Spare Parts Technical Specification Manual (Rev 4.2)",
        pages=[
            [
                (
                    "1. Propulsion & Fuel Injection Specifications",
                    "SP-1001 (Main Engine Fuel Injector Valve): Rated opening pressure 850 bar, maximum nozzle tip operating temperature 420°C, compatible with MAN B&W 6S50MC and 6S60MC two-stroke marine diesel engines. Recommended overhaul interval: 8,000 running hours.\n"
                    "SP-1002 (Turbocharger Cartridge Kit TPL77-B): Designed for ABB TPL77-B axial turbochargers, maximum rotor speed 22,500 RPM, dynamic balance tolerance ISO 1940 G2.5. Supplied with factory DNV 3.2 material certificate.\n"
                    "SP-1007 (Exhaust Gas Valve Spindle): Manufactured from Nimonic 80A superalloy, seat face hard-facing Stellite 6, maximum exhaust gas temperature 580°C, rated service life 16,000 running hours.",
                ),
                (
                    "2. Cooling, Environmental & Safety Specifications",
                    "SP-1004 (Oily Water Bilge Separator Filter 15ppm): Certified under IMO MEPC.107(49) to maintain effluent oil content strictly below 15 ppm. Maximum differential pressure 1.8 bar; replace every 2,000 operating hours.\n"
                    "SP-1006 (Seawater Cooling Pump Impeller): Cast Nickel-Aluminum-Bronze (NiAlCu / CuAl10Fe5Ni5) corrosion-resistant alloy, rated flow capacity 180 m3/h at 3.5 bar discharge head.\n"
                    "SP-1008 (High-Pressure Relief Valve 32 Bar): Factory calibrated set pressure 32.0 bar (+/- 0.5 bar), body material forged stainless steel AISI 316L, hydrostatic test certificate valid for 5 years.",
                ),
            ],
            [
                (
                    "3. Auxiliary, Electrical & Navigation Specifications",
                    "SP-1005 (Auxiliary Generator AVR Controller): Input sensing 380-480 VAC 3-phase 50/60 Hz, voltage regulation accuracy +/- 0.5%, integrated over-excitation trip protection.\n"
                    "SP-1011 (Fresh Water Generator Titanium Plate Pack): Grade-1 marine titanium plates (0.5 mm thickness), heat transfer area 14.2 m2, rated distillate output 25 metric tons per day with salinity below 2 ppm.\n"
                    "SP-1013 (Ballast Water UV Lamp Quartz Sleeve): High-purity synthetic fused silica sleeve, UV-C 254 nm transmittance >= 92%, compatible with IMO D-2 certified BWMS reactors.\n"
                    "SP-1014 (Radar Magnetron X-Band 25kW): Operating frequency 9410 +/- 30 MHz, peak output power 25 kW, expected operational life 4,500 transmitting hours.",
                ),
            ],
        ],
    )


if __name__ == "__main__":
    generate_hr_policy_data()
    generate_ship_procurement_data()
    print("Generated synthetic datasets in:", DEMO_DIR)

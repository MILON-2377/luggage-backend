# app/seeders/catalog/products.py
import re
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums.record_status import RecordStatus
from app.modules.catalog.models.product import Product
from app.modules.catalog.models.product_category import ProductCategory

BASE_PUBLISHED_AT = datetime(2026, 1, 15, 8, 0, 0, tzinfo=timezone.utc)

CATEGORY_PRODUCT_BLUEPRINTS: list[tuple[str, str, str, Decimal, str, int, bool]] = [
    ("cnc-milling-equipment", "CNC", "5-Axis CNC Machining Center", Decimal("48500.00"), "USD", 1, True),
    ("cnc-milling-equipment", "VMC", "Vertical Milling Center", Decimal("32900.00"), "USD", 1, True),
    ("cnc-milling-equipment", "HMC", "Horizontal Milling Center", Decimal("54000.00"), "USD", 1, False),
    ("cnc-milling-equipment", "GMF", "Gantry Milling Machine", Decimal("76500.00"), "USD", 1, False),
    ("cnc-milling-equipment", "SPT", "High-Speed Spindle Milling Unit", Decimal("14200.00"), "USD", 1, False),
    ("cnc-milling-equipment", "ROT", "CNC Rotary Indexer Table", Decimal("4650.00"), "USD", 1, False),
    ("cnc-milling-equipment", "PRC", "Precision Micro Mill", Decimal("9800.00"), "USD", 1, False),
    ("cnc-milling-equipment", "CLT", "Chip & Coolant Conveyor Mill", Decimal("11400.00"), "USD", 1, False),
    ("cnc-milling-equipment", "ATC", "Automatic Tool Changer Head", Decimal("6300.00"), "USD", 2, False),
    ("cnc-milling-equipment", "DRL", "Industrial CNC Drill & Tap Center", Decimal("27500.00"), "USD", 1, False),

    ("packaging-filling-lines", "FLR", "Rotary Liquid Filling Line", Decimal("38400.00"), "USD", 1, True),
    ("packaging-filling-lines", "CAP", "Automated Screw Capper Unit", Decimal("15800.00"), "USD", 1, False),
    ("packaging-filling-lines", "LBL", "Wrap-Around Labeling System", Decimal("12600.00"), "USD", 1, False),
    ("packaging-filling-lines", "SLR", "Induction Foil Sealer Line", Decimal("8900.00"), "USD", 1, False),
    ("packaging-filling-lines", "PWD", "Auger Powder Dosing Filler", Decimal("21300.00"), "USD", 1, False),
    ("packaging-filling-lines", "CRT", "Automatic Carton Erector", Decimal("29500.00"), "USD", 1, False),
    ("packaging-filling-lines", "WPR", "Stretch Hood & Pallet Wrapper", Decimal("34200.00"), "USD", 1, False),
    ("packaging-filling-lines", "CHK", "Inline Checkweigher System", Decimal("16700.00"), "USD", 1, False),
    ("packaging-filling-lines", "VFS", "Vertical Form Fill Seal Machine", Decimal("41000.00"), "USD", 1, False),
    ("packaging-filling-lines", "CBM", "Stainless Conveying & Buffer Line", Decimal("9400.00"), "USD", 1, False),

    ("power-supplies-inverters", "PSU", "DIN-Rail 24V Industrial Power Supply", Decimal("185.00"), "USD", 5, True),
    ("power-supplies-inverters", "INV", "Vector AC Variable Frequency Drive", Decimal("1240.00"), "USD", 2, True),
    ("power-supplies-inverters", "DCI", "Isolated DC-DC Rail Converter", Decimal("260.00"), "USD", 5, False),
    ("power-supplies-inverters", "UPS", "Industrial Uninterruptible Power Unit", Decimal("1890.00"), "USD", 1, False),
    ("power-supplies-inverters", "RGN", "Regenerative Drive Power Module", Decimal("3150.00"), "USD", 1, False),
    ("power-supplies-inverters", "CHB", "Dynamic Braking Chopper Unit", Decimal("540.00"), "USD", 2, False),
    ("power-supplies-inverters", "SOL", "Three-Phase Solar Grid Inverter", Decimal("2780.00"), "USD", 1, False),
    ("power-supplies-inverters", "RED", "Redundant Power Diode Module", Decimal("145.00"), "USD", 5, False),
    ("power-supplies-inverters", "PBC", "Panel Busbar Power Conditioner", Decimal("980.00"), "USD", 2, False),
    ("power-supplies-inverters", "LSP", "Class-2 Constant Current LED Driver", Decimal("92.00"), "USD", 10, False),

    ("switchgear-circuit-breakers", "MCB", "Modular DIN Circuit Breaker", Decimal("68.00"), "USD", 10, False),
    ("switchgear-circuit-breakers", "MCCB", "Molded Case Circuit Breaker", Decimal("490.00"), "USD", 2, True),
    ("switchgear-circuit-breakers", "ACB", "Air Circuit Breaker Frame", Decimal("4850.00"), "USD", 1, False),
    ("switchgear-circuit-breakers", "CNT", "Heavy-Duty IEC Contactor", Decimal("135.00"), "USD", 5, False),
    ("switchgear-circuit-breakers", "OLR", "Electronic Thermal Overload Relay", Decimal("112.00"), "USD", 5, False),
    ("switchgear-circuit-breakers", "RCD", "Residual Current Protection Breaker", Decimal("158.00"), "USD", 5, False),
    ("switchgear-circuit-breakers", "ATS", "Automatic Transfer Switch Panel", Decimal("2340.00"), "USD", 1, False),
    ("switchgear-circuit-breakers", "SWD", "Enclosed Fusible Disconnect Switch", Decimal("375.00"), "USD", 2, False),
    ("switchgear-circuit-breakers", "SPD", "Surge Protective Device Module", Decimal("210.00"), "USD", 5, False),
    ("switchgear-circuit-breakers", "ENC", "IP65 Steel Control Enclosure", Decimal("620.00"), "USD", 2, False),

    ("flow-pressure-transmitters", "DPT", "Differential Pressure Transmitter", Decimal("780.00"), "USD", 2, True),
    ("flow-pressure-transmitters", "MFM", "Coriolis Mass Flow Meter", Decimal("3650.00"), "USD", 1, True),
    ("flow-pressure-transmitters", "EMF", "Electromagnetic Magflow Sensor", Decimal("1920.00"), "USD", 1, False),
    ("flow-pressure-transmitters", "GPT", "Gauge Pressure Smart Transmitter", Decimal("540.00"), "USD", 2, False),
    ("flow-pressure-transmitters", "APT", "Absolute Vacuum Pressure Sensor", Decimal("690.00"), "USD", 2, False),
    ("flow-pressure-transmitters", "USM", "Clamp-On Ultrasonic Flow Meter", Decimal("2450.00"), "USD", 1, False),
    ("flow-pressure-transmitters", "VTX", "Vortex Steam & Gas Flow Meter", Decimal("1780.00"), "USD", 1, False),
    ("flow-pressure-transmitters", "DPG", "Stainless Diaphragm Pressure Gauge", Decimal("230.00"), "USD", 5, False),
    ("flow-pressure-transmitters", "FLT", "Turbine Liquid Flow Transmitter", Decimal("1150.00"), "USD", 2, False),
    ("flow-pressure-transmitters", "MAN", "3-Valve Pressure Manifold Block", Decimal("310.00"), "USD", 5, False),

    ("temperature-level-sensors", "RTD", "Pt1000 Industrial RTD Probe", Decimal("145.00"), "USD", 5, True),
    ("temperature-level-sensors", "THC", "Type-K High-Temp Thermocouple", Decimal("128.00"), "USD", 5, False),
    ("temperature-level-sensors", "RDL", "80GHz Non-Contact Radar Level Sensor", Decimal("1490.00"), "USD", 1, True),
    ("temperature-level-sensors", "ULS", "Ultrasonic Tank Level Transmitter", Decimal("670.00"), "USD", 2, False),
    ("temperature-level-sensors", "HBL", "Hydrostatic Submersible Level Probe", Decimal("590.00"), "USD", 2, False),
    ("temperature-level-sensors", "IRT", "Non-Contact Infrared Pyrometer", Decimal("840.00"), "USD", 2, False),
    ("temperature-level-sensors", "CBL", "Capacitance Liquid Level Switch", Decimal("295.00"), "USD", 5, False),
    ("temperature-level-sensors", "TMT", "Head-Mount HART Temp Transmitter", Decimal("220.00"), "USD", 5, False),
    ("temperature-level-sensors", "FLS", "Magnetic Float Level Gauge", Decimal("960.00"), "USD", 1, False),
    ("temperature-level-sensors", "THW", "Drilled Barstock Thermowell", Decimal("175.00"), "USD", 5, False),

    ("valves-actuators", "SLV", "Direct-Acting Solenoid Valve", Decimal("118.00"), "USD", 5, True),
    ("valves-actuators", "PNE", "Double-Acting Pneumatic Actuator", Decimal("340.00"), "USD", 2, False),
    ("valves-actuators", "ELV", "Modulating Electric Valve Actuator", Decimal("890.00"), "USD", 1, True),
    ("valves-actuators", "BLV", "3-Piece Stainless Ball Valve", Decimal("245.00"), "USD", 5, False),
    ("valves-actuators", "BTV", "Wafer Lug Butterfly Valve", Decimal("410.00"), "USD", 2, False),
    ("valves-actuators", "PRV", "Precision Air Pressure Regulator", Decimal("165.00"), "USD", 5, False),
    ("valves-actuators", "PPV", "Proportional Flow Control Valve", Decimal("1120.00"), "USD", 1, False),
    ("valves-actuators", "CHK", "Spring-Loaded Wafer Check Valve", Decimal("132.00"), "USD", 5, False),
    ("valves-actuators", "GLV", "Cryogenic Globe Control Valve", Decimal("1680.00"), "USD", 1, False),
    ("valves-actuators", "FRL", "Modular Filter-Regulator-Lubricator", Decimal("275.00"), "USD", 2, False),

    ("industrial-machinery", "HYD", "Hydraulic Press Frame Unit", Decimal("36800.00"), "USD", 1, False),
    ("industrial-machinery", "CMP", "Rotary Screw Air Compressor", Decimal("19400.00"), "USD", 1, False),
    ("industrial-machinery", "CHL", "Industrial Process Water Chiller", Decimal("22600.00"), "USD", 1, False),
    ("industrial-machinery", "EXT", "Twin-Screw Extrusion Drive Unit", Decimal("58900.00"), "USD", 1, False),
    ("industrial-machinery", "MIX", "High-Shear Planetary Mixer", Decimal("26400.00"), "USD", 1, False),
    ("industrial-machinery", "CNT", "Heavy Belt & Roller Conveyor", Decimal("8700.00"), "USD", 1, False),
    ("industrial-machinery", "CUT", "Fiber Laser Cutting Gantry", Decimal("64500.00"), "USD", 1, False),
    ("industrial-machinery", "WLD", "Automated Seam Welding Station", Decimal("31200.00"), "USD", 1, False),
    ("industrial-machinery", "DST", "Industrial Dust Collection Unit", Decimal("13900.00"), "USD", 1, False),
    ("industrial-machinery", "TBL", "Hydraulic Scissor Lift Table", Decimal("5400.00"), "USD", 1, False),

    ("electrical-power-systems", "TRF", "Three-Phase Dry Step-Down Transformer", Decimal("7400.00"), "USD", 1, False),
    ("electrical-power-systems", "BUS", "Insulated Power Busway Trunking", Decimal("4200.00"), "USD", 1, False),
    ("electrical-power-systems", "PFC", "Automatic Power Factor Capacitor Bank", Decimal("5900.00"), "USD", 1, False),
    ("electrical-power-systems", "HMF", "Active Harmonic Filter Cabinet", Decimal("8800.00"), "USD", 1, False),
    ("electrical-power-systems", "PDB", "Main Distribution Switchboard", Decimal("11500.00"), "USD", 1, False),
    ("electrical-power-systems", "ISO", "Medical & Lab Isolation Transformer", Decimal("1950.00"), "USD", 1, False),
    ("electrical-power-systems", "BRK", "Medium-Voltage Vacuum Recloser", Decimal("14600.00"), "USD", 1, False),
    ("electrical-power-systems", "PMM", "Panel Power & Energy Meter", Decimal("460.00"), "USD", 2, False),
    ("electrical-power-systems", "GNB", "Ground Fault Monitoring Relay", Decimal("520.00"), "USD", 2, False),
    ("electrical-power-systems", "CAB", "Armored Power Feeder Cable Reel", Decimal("1640.00"), "USD", 1, False),

    ("sensors-instrumentation", "PRX", "Inductive Proximity Barrel Sensor", Decimal("74.00"), "USD", 10, False),
    ("sensors-instrumentation", "PTE", "Photoelectric Retro-Reflective Sensor", Decimal("96.00"), "USD", 10, False),
    ("sensors-instrumentation", "ENC", "Incremental Hollow Shaft Encoder", Decimal("385.00"), "USD", 2, False),
    ("sensors-instrumentation", "VIB", "IEPE Piezo Vibration Transmitter", Decimal("510.00"), "USD", 2, False),
    ("sensors-instrumentation", "GAS", "Fixed Industrial Gas Detector", Decimal("890.00"), "USD", 1, False),
    ("sensors-instrumentation", "SIG", "4-20mA Loop Signal Isolator", Decimal("155.00"), "USD", 5, False),
    ("sensors-instrumentation", "PLC", "Compact Modular Field I/O Controller", Decimal("1320.00"), "USD", 1, False),
    ("sensors-instrumentation", "DAQ", "Multi-Channel Data Acquisition Unit", Decimal("2180.00"), "USD", 1, False),
    ("sensors-instrumentation", "LSR", "Laser Distance Measurement Sensor", Decimal("760.00"), "USD", 2, False),
    ("sensors-instrumentation", "CTR", "Panel Digital Process Controller", Decimal("340.00"), "USD", 2, False),
]


def _slugify(raw: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", raw.lower()).strip("-")


def _build_products_seed() -> list[dict]:
    items: list[dict] = []
    for idx, (
        cat_slug,
        code_prefix,
        base_name,
        base_price,
        currency,
        moq,
        featured,
    ) in enumerate(CATEGORY_PRODUCT_BLUEPRINTS, start=1):
        series_num = ((idx - 1) % 10) + 1
        code = f"{code_prefix}-{idx:03d}"
        slug = _slugify(f"{code_prefix}-{idx:03d}-{base_name}")
        name = f"{base_name} Series {series_num}"

        if idx <= 92:
            status = RecordStatus.PUBLISHED
            published_at = BASE_PUBLISHED_AT + timedelta(hours=idx * 6)
        elif idx <= 97:
            status = RecordStatus.DRAFT
            published_at = None
        else:
            status = RecordStatus.ARCHIVED
            published_at = BASE_PUBLISHED_AT - timedelta(days=10)

        price_multiplier = Decimal("1.00") + (Decimal(series_num - 1) * Decimal("0.05"))
        starting_price = (base_price * price_multiplier).quantize(Decimal("0.01"))

        items.append(
            {
                "id": uuid.UUID(f"55555555-5555-4555-8555-{idx:012d}"),
                "category_slug": cat_slug,
                "product_code": code,
                "name": name,
                "slug": slug,
                "short_description": f"{name} engineered for continuous industrial operation.",
                "description": (
                    f"{name} ({code}) designed for demanding factory, utility, and process "
                    "environments with dependable duty cycle and straightforward integration."
                ),
                "starting_price": starting_price,
                "currency": currency,
                "minimum_order_quantity": moq,
                "status": status,
                "is_featured": featured and status == RecordStatus.PUBLISHED,
                "display_order": idx,
                "published_at": published_at,
                "created_by": None,
                "updated_by": None,
            }
        )
    return items


PRODUCTS_SEED: list[dict] = _build_products_seed()


async def seed_products(
    session: AsyncSession,
    categories: dict[str, ProductCategory],
) -> dict[str, Product]:
    seeded: dict[str, Product] = {}

    for item in PRODUCTS_SEED:
        category = categories[item["category_slug"]]
        stmt = select(Product).where(Product.id == item["id"])
        existing = (await session.execute(stmt)).scalar_one_or_none()

        fields = {k: v for k, v in item.items() if k != "category_slug"}
        fields["category_id"] = category.id

        if existing is None:
            product = Product(**fields)
            session.add(product)
            seeded[item["product_code"]] = product
        else:
            for key, val in fields.items():
                if key != "id":
                    setattr(existing, key, val)
            existing.deleted_at = None
            seeded[item["product_code"]] = existing

    await session.flush()
    return seeded
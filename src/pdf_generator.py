"""Generate a realistic multi-page scanned (image-only) PDF handbook.

Every page is rendered as a raster image and compiled into a PDF with zero
embedded text layer, simulating a scanned physical document for OCR.
"""

from __future__ import annotations

import os
import random
import textwrap
from pathlib import Path
from typing import List, Dict, Any

from PIL import Image, ImageDraw, ImageFont

from src.config import PDF_PATH, DATA_DIR


PAGE_WIDTH = 1654   # A4 at ~200 DPI
PAGE_HEIGHT = 2339
MARGIN_X = 130
CONTENT_WIDTH = PAGE_WIDTH - 2 * MARGIN_X

HEADER_TEXT = "HELIOS ORBITAL SYSTEMS — SATELLITE TELEMETRY & GROUND OPS MANUAL (REV 3.1)"
FOOTER_TEXT = "CONTROLLED | Document ID: HOS-OPS-2026 | Flight & Ground Engineering"
DUPLICATE_BANNER = (
    "NOTICE: All spacecraft telecommand uploads require an approved Flight Directive "
    "(FD-ID) and dual-operator Two-Person Integrity (TPI) verification."
)

PAGES_CONTENT: List[Dict[str, Any]] = [
    {
        "page": 1,
        "title": "1. Ground Station Network & Pass Scheduling",
        "sections": [
            (
                "1.1 Primary & Backup Ground Stations",
                "Helios Orbital Systems operates three S-band and X-band tracking stations: "
                "gs-alaska-north (Fairbanks), gs-svalbard-polar (Norway), and gs-canberra-south "
                "(Australia). S-band uplink operates at 2045.5 MHz with AES-256-GCM command "
                "encryption; X-band science downlink operates at 8210.0 MHz at 320 Mbps."
            ),
            (
                "1.2 Pass Scheduling & Blackout Windows",
                "Standard commanding passes are scheduled Monday through Saturday between "
                "04:00 UTC and 22:00 UTC. A mandatory Telemetry Blackout applies during solar "
                "conjunction windows, every Sunday between 00:00 UTC and 06:00 UTC for antenna "
                "calibration, and whenever elevation is below 7.5 degrees. Emergency commanding "
                "during a blackout requires dual authorization from the Flight Operations Director "
                "and the Lead Orbital Dynamics Engineer."
            ),
            (
                "1.3 Link Acquisition & Abort Thresholds",
                "Automatic pass abort triggers if carrier-to-noise ratio (C/N0) drops below "
                "42 dB-Hz for 45 consecutive seconds or if antenna pointing error exceeds 0.35 "
                "degrees. Manual pass handoff must be completed within 90 seconds using the "
                "command \"helios-ctl pass handoff --sat HOS-04 --station gs-svalbard-polar\"."
            ),
        ],
        "include_banner": True,
        "extra_duplicate_line": True,
    },
    {
        "page": 2,
        "title": "2. Spacecraft Anomaly Levels & Escalation SLAs",
        "sections": [
            (
                "2.1 Anomaly Classification Matrix",
                "ANOM-1 (Critical): Loss of attitude control, tumbling rate above 2.5 deg/s, or "
                "main bus voltage drop below 24.2 V affecting mission safety. Required "
                "acknowledgement SLA is 10 minutes, with a Flight Control Loop opened within 15 "
                "minutes and mission status bulletins issued every 20 minutes."
            ),
            (
                "2.2 ANOM-2, ANOM-3, and ANOM-4 Standards",
                "ANOM-2 (High): Partial payload reset or single reaction wheel saturation with "
                "safe-mode entry; acknowledgement SLA is 25 minutes with hourly status updates. "
                "ANOM-3 (Medium): Non-critical star tracker blinding or telemetry packet jitter "
                "with automated recovery; target resolution is within 48 hours. ANOM-4 (Low): "
                "Ground UI display lag or archival log delay resolved in the next scheduled sprint."
            ),
            (
                "2.3 Escalation & Safe-Mode Recovery",
                "Unacknowledged ANOM-1 alerts page the Mission Director after 10 minutes. Exiting "
                "spacecraft Safe Mode requires a verified power-positive attitude for at least 2 "
                "consecutive orbits (192 minutes) and written sign-off from the Subsystem Lead."
            ),
        ],
        "include_banner": True,
    },
    {
        "page": 3,
        "title": "3. Telemetry Ingestion, Rate Limits & Error Codes",
        "sections": [
            (
                "3.1 CCSDS Frame Processing & Quotas",
                "Ground receivers ingest CCSDS telemetry frames at 1,500 frames/sec baseline per "
                "satellite, bursting up to 3,000 frames/sec during high-rate science dumps."
            ),
            (
                "3.2 Telemetry Error Codes & Diagnostics",
                "ERR-429-FRAME-DROP originates at the ground ingest concentrator when incoming "
                "frame rates exceed the station buffer allocation. ERR-503-DECODER-FULL "
                "originates from downstream Reed-Solomon decoder workers when ring buffers "
                "saturate. Check the X-Helios-Ingest-Node header to confirm the origin."
            ),
            (
                "3.3 Temporary Buffer Boosts",
                "The on-call Ground Systems Engineer may grant a temporary 6-hour ingest buffer "
                "boost of up to 2x baseline for high-priority science campaigns by running: "
                "\"helios-ctl ingest boost --sat <sat_id> --ttl 6h\". Any boost lasting longer "
                "than 6 hours requires Payload Operations and Ground Capacity approval."
            ),
        ],
        "include_banner": False,
    },
    {
        "page": 4,
        "title": "4. Cryptographic Key Rotation & Command Security",
        "sections": [
            (
                "4.1 Uplink & Downlink Key Lifecycle",
                "Spacecraft master KEK (Key Encryption Keys) rotate every 180 days, while "
                "session TC (Telecommand) keys rotate every 14 days. Compromised ground operator "
                "tokens must be revoked within 5 minutes using: "
                "\"helios-ctl auth revoke --operator <op_id>\"."
            ),
            (
                "4.2 Flight Software & Ground Access Control",
                "All flight-software patch uploads require Hardware Security Module (HSM) "
                "signing, FIDO2 hardware key authentication, and dual-operator Two-Person "
                "Integrity (TPI) verification."
            ),
            (
                "4.3 Security Incident Reporting",
                "Suspected command spoofing, unauthorized RF transmission, or HSM tamper alerts "
                "must be reported to flightsec@helios-orbital.internal within 30 minutes of "
                "detection."
            ),
        ],
        "include_banner": True,
    },
    {
        "page": 5,
        "title": "5. Orbit Determination, Conjunctions & Debris Avoidance",
        "sections": [
            (
                "5.1 Conjunction Screening & Pc Thresholds",
                "Orbital conjunctions are screened every 6 hours against the 18th Space Defense "
                "Squadron catalog. A collision avoidance maneuver (CAM) is mandatory if the "
                "probability of collision (Pc) exceeds 1.0e-4 or miss distance is under 500 meters "
                "within 24 hours of Time of Closest Approach (TCA)."
            ),
            (
                "5.2 Propellant Reserves & Thruster Burns",
                "Hall-effect xenon thrusters require a minimum 12% propellant reserve (4.8 kg "
                "xenon) reserved strictly for end-of-life deorbiting. Routine drag-makeup burns "
                "may not exceed 18 minutes per orbit."
            ),
            (
                "5.3 Post-Maneuver Ephemeris Verification",
                "After any CAM, ground operators must collect at least 3 consecutive ranging "
                "passes and publish updated OEM ephemeris files within 4 hours of burn "
                "completion."
            ),
        ],
        "include_banner": False,
    },
    {
        "page": 6,
        "title": "6. Data Archival, Retention & Payload Calibration",
        "sections": [
            (
                "6.1 Telemetry & Science Data Retention",
                "Raw Level-0 CCSDS frames are retained in hot NVMe storage for 45 days and cold "
                "glacier archives for 7 years. Flight command audit logs are stored in immutable "
                "WORM buckets for 10 years."
            ),
            (
                "6.2 Radiometric & Optical Calibration",
                "Multispectral imaging payloads undergo dark-current and flat-field calibration "
                "every 30 days over the Railroad Valley calibration site. Calibration coefficients "
                "exceeding 3.5% drift trigger an automatic payload recalibration flag."
            ),
            (
                "6.3 Data Export & Embargo Policy",
                "Raw Level-0 imagery may not be exported to external partner buckets until "
                "automated cloud-masking and geolocation verification (RMSE < 8.0 meters) "
                "complete."
            ),
        ],
        "include_banner": False,
    },
    {
        "page": 7,
        "title": "7. Launch & Early Orbit Phase (LEOP) Readiness",
        "sections": [
            (
                "7.1 Separation & Initial Acquisition",
                "Solar array deployment must be confirmed within 18 minutes of launch vehicle "
                "separation. Initial S-band beacon acquisition is expected over "
                "gs-canberra-south at T+34 minutes."
            ),
            (
                "7.2 Commissioning Gate Criteria",
                "Before transitioning from LEOP to nominal operations, the spacecraft must "
                "complete 72 hours of thermal-vacuum soak verification, full reaction wheel "
                "zero-bias checks, and a simulated ANOM-2 safe-mode recovery drill."
            ),
            (
                "7.3 Ground Readiness Sign-Off",
                "All ground software releases supporting a LEOP window are frozen 14 days prior "
                "to the L-0 launch date."
            ),
        ],
        "include_banner": False,
    },
    {
        "page": 8,
        "title": "8. Mission Availability SLAs & Ground Maintenance",
        "sections": [
            (
                "8.1 Uptime & Latency Commitments",
                "Helios Orbital Systems guarantees 99.90% monthly availability for primary X-band "
                "telemetry delivery and 99.99% availability for S-band emergency commanding "
                "channels. End-to-end command uplink latency must remain under 450 ms."
            ),
            (
                "8.2 Scheduled Ground Maintenance",
                "Antenna pedestal lubrication and RF feedhorn inspections occur during the "
                "Sunday 00:00 UTC to 06:00 UTC calibration window with 96 hours advance notice "
                "to payload customers."
            ),
            (
                "8.3 SLA Exclusions",
                "Availability calculations exclude scheduled Sunday calibration windows, severe "
                "local weather (rain fade > 18 dB at X-band), solar proton storms exceeding NOAA "
                "S3 levels, and customer-side ground VPN outages."
            ),
        ],
        "include_banner": False,
    },
]


def _load_fonts():
    """Load clean sans-serif fonts available on macOS with safe fallback."""
    candidates = [
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/Library/Fonts/Arial.ttf",
    ]
    bold_candidates = [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
    ]
    regular_path = next((p for p in candidates if os.path.exists(p)), None)
    bold_path = next((p for p in bold_candidates if os.path.exists(p)), regular_path)

    if regular_path:
        return {
            "header": ImageFont.truetype(regular_path, 22),
            "title": ImageFont.truetype(bold_path, 38),
            "heading": ImageFont.truetype(bold_path, 28),
            "body": ImageFont.truetype(regular_path, 26),
            "banner": ImageFont.truetype(bold_path, 23),
            "footer": ImageFont.truetype(regular_path, 21),
        }
    default = ImageFont.load_default()
    return {k: default for k in ("header", "title", "heading", "body", "banner", "footer")}


def _draw_wrapped_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    x: int,
    y: int,
    font: ImageFont.FreeTypeFont,
    max_chars: int = 86,
    line_spacing: int = 12,
    fill: tuple = (25, 28, 34),
) -> int:
    lines = textwrap.wrap(text, width=max_chars)
    curr_y = y
    for line in lines:
        draw.text((x, curr_y), line, font=font, fill=fill)
        bbox = draw.textbbox((x, curr_y), line, font=font)
        curr_y += (bbox[3] - bbox[1]) + line_spacing
    return curr_y


def _render_page(page_spec: Dict[str, Any], total_pages: int, fonts: Dict[str, Any], rng: random.Random) -> Image.Image:
    # Subtle off-white scanned paper background
    img = Image.new("RGB", (PAGE_WIDTH, PAGE_HEIGHT), color=(251, 250, 246))
    draw = ImageDraw.Draw(img)

    # Header
    draw.text((MARGIN_X, 75), HEADER_TEXT, font=fonts["header"], fill=(90, 96, 108))
    draw.line([(MARGIN_X, 118), (PAGE_WIDTH - MARGIN_X, 118)], fill=(170, 176, 188), width=2)

    y = 175
    # Page Title
    y = _draw_wrapped_text(draw, page_spec["title"], MARGIN_X, y, fonts["title"], max_chars=54, line_spacing=14, fill=(18, 38, 72))
    y += 30

    # Sections
    for heading, body in page_spec["sections"]:
        y = _draw_wrapped_text(draw, heading, MARGIN_X, y, fonts["heading"], max_chars=66, line_spacing=10, fill=(32, 66, 118))
        y += 10
        y = _draw_wrapped_text(draw, body, MARGIN_X, y, fonts["body"], max_chars=82, line_spacing=14, fill=(28, 31, 37))
        y += 34

    # Intentional duplicate line within Page 1 to test intra-document duplicate removal
    if page_spec.get("extra_duplicate_line"):
        dup_note = "Standard commanding passes are scheduled Monday through Saturday between 04:00 UTC and 22:00 UTC."
        y = _draw_wrapped_text(draw, dup_note, MARGIN_X, y, fonts["body"], max_chars=82, line_spacing=14, fill=(55, 60, 70))
        y += 28

    # Optional repeated compliance banner (tests cross-page duplicate removal in Step 2)
    if page_spec.get("include_banner"):
        box_top = y + 10
        box_bottom = box_top + 115
        draw.rectangle([(MARGIN_X, box_top), (PAGE_WIDTH - MARGIN_X, box_bottom)], outline=(140, 100, 40), width=2, fill=(247, 242, 232))
        _draw_wrapped_text(draw, DUPLICATE_BANNER, MARGIN_X + 22, box_top + 22, fonts["banner"], max_chars=78, line_spacing=10, fill=(95, 62, 18))

    # Footer & Page Number
    footer_y = PAGE_HEIGHT - 130
    draw.line([(MARGIN_X, footer_y - 18), (PAGE_WIDTH - MARGIN_X, footer_y - 18)], fill=(170, 176, 188), width=2)
    draw.text((MARGIN_X, footer_y), FOOTER_TEXT, font=fonts["footer"], fill=(95, 102, 114))

    page_num = page_spec["page"]
    page_label = f"Page {page_num} of {total_pages}"
    draw.text((PAGE_WIDTH - MARGIN_X - 140, footer_y), page_label, font=fonts["footer"], fill=(95, 102, 114))

    # Very slight scanner tilt & subtle grain to simulate real scanned pages while keeping OCR crystal clear
    angle = rng.uniform(-0.22, 0.22)
    img = img.rotate(angle, resample=Image.Resampling.BICUBIC, fillcolor=(251, 250, 246))
    return img


def generate_scanned_pdf(output_path: Path = PDF_PATH, force: bool = False) -> Path:
    """Create the multi-page image-only scanned PDF if missing or forced."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.exists() and not force:
        return output_path

    fonts = _load_fonts()
    rng = random.Random(42)
    total_pages = len(PAGES_CONTENT)
    rendered_pages = [_render_page(spec, total_pages, fonts, rng) for spec in PAGES_CONTENT]

    first_page, rest = rendered_pages[0], rendered_pages[1:]
    first_page.save(
        output_path,
        "PDF",
        resolution=200.0,
        save_all=True,
        append_images=rest,
    )
    return output_path


if __name__ == "__main__":
    path = generate_scanned_pdf(force=True)
    print(f"Generated image-only scanned PDF at: {path} ({len(PAGES_CONTENT)} pages)")

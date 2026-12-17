"""Generate the original fixture, from repository root."""

from reportlab.lib.colors import HexColor
from reportlab.pdfgen.canvas import Canvas

pages = [
    (
        "Campus placement circular",
        [
            (
                "The opportunity",
                [
                    "Larkspur Grid Labs is hiring Software Engineering Interns in Pune.",
                    "The internship runs for 12 weeks from 1 June 2027.",
                ],
            ),
            (
                "Pay and location",
                [
                    "The monthly stipend is INR 28,000.",
                    "Interns work on site in Pune from Monday to Friday.",
                ],
            ),
            (
                "Apply online",
                [
                    "The application deadline is 12 January 2027 at 5 PM IST.",
                    "Register through the campus careers portal before the deadline.",
                ],
            ),
        ],
    ),
    (
        "Who can apply?",
        [
            (
                "Academic programme",
                [
                    "Eligible degree: B.Tech.",
                    "Eligible branches: CSE or IT.",
                    "Graduation year: 2028.",
                ],
            ),
            (
                "Academic standing",
                [
                    "Only third-year students are eligible.",
                    "Minimum CGPA: 7.5 out of 10.",
                    "No active backlogs are allowed.",
                ],
            ),
            (
                "Application documents",
                [
                    "Required documents: a resume, academic transcript and college ID.",
                    "Upload all three files as separate PDFs.",
                ],
            ),
        ],
    ),
    (
        "Selection schedule",
        [
            (
                "After registration",
                [
                    "After registration, shortlisted applicants receive a coding test by email.",
                    "The coding test takes place on 16 January 2027.",
                ],
            ),
            (
                "Interview round",
                [
                    "Technical interviews take place on 22 January 2027.",
                    "The interview venue is Seminar Hall A.",
                    "Bring your original college ID to the interview.",
                ],
            ),
            (
                "Final decisions",
                [
                    "The placement cell will publish results on 25 January 2027.",
                    "A full-time offer is not guaranteed.",
                ],
            ),
        ],
    ),
    (
        "Interview day memo",
        [
            (
                "Arrival",
                [
                    "The interview venue is Seminar Hall B.",
                    "Report to the placement desk by 9 AM IST on 22 January 2027.",
                ],
            ),
            (
                "Access",
                [
                    "Candidates must carry their interview invitation.",
                    "Phones must remain switched off during the interview.",
                ],
            ),
            ("Questions", ["Contact the campus placement cell for clarification."]),
        ],
    ),
]
c = Canvas("static/circular.pdf", pagesize=(560, 720), invariant=1)
c.setTitle("Larkspur Grid Labs | Fictional placement circular")


def line(y, t, size=12, bold=False, color="#233331"):
    c.setFillColor(HexColor(color))
    c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
    assert c.stringWidth(t, "Helvetica-Bold" if bold else "Helvetica", size) < 472
    c.drawString(44, y, t)


for i, (title, sections) in enumerate(pages, 1):
    line(
        660,
        "LARKSPUR   /   GRID LABS                                   CAMPUS RECRUITING     2027",
        10,
        True,
        "#006756",
    )
    c.setStrokeColor(HexColor("#bed1cc"))
    c.line(44, 638, 516, 638)
    line(578, title, 29, True)
    for j, (heading, body) in enumerate(sections):
        y = 510 - j * 144
        line(y, heading, 16, True, "#006756")
        for n, t in enumerate(body):
            line(y - 32 - 23 * n, t)
    c.line(44, 88, 516, 88)
    line(
        54,
        f"FICTIONAL DEMONSTRATION DATA                                                         {i}   /   4",
        10,
        True,
    )
    c.showPage()
c.save()

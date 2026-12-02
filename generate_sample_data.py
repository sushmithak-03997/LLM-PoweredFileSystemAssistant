"""
generate_sample_data.py - Create 8 fictional resumes (3 PDF, 2 DOCX, 3 TXT) in ./resumes.

All people, companies and contact details are invented. Run:

    python generate_sample_data.py

The resumes are deliberately varied so the demo queries have interesting answers:
some candidates are strong in Python, some only mention it in passing, and some
do not mention it at all.
"""

from __future__ import annotations

from pathlib import Path

OUT_DIR = Path(__file__).parent / "resumes"

RESUMES = [
    {
        "file": "resume_john_doe.pdf",
        "name": "John Doe",
        "title": "Senior Backend Engineer",
        "email": "john.doe@example.com",
        "phone": "+1 555 0101",
        "location": "Austin, TX",
        "summary": "Backend engineer with 7 years of experience building scalable REST APIs and data "
        "pipelines in Python. Strong focus on testing, observability and clean architecture.",
        "skills": ["Python", "Django", "FastAPI", "PostgreSQL", "Redis", "Docker", "AWS", "pytest"],
        "experience": [
            ("Senior Backend Engineer", "Northwind Payments", "2021 - Present", [
                "Designed and maintained 30+ Python microservices handling 5M requests per day.",
                "Reduced API latency by 40% by introducing Redis caching and async FastAPI endpoints.",
                "Mentored 4 junior engineers and led the migration from Django monolith to services.",
            ]),
            ("Software Engineer", "BrightLabs", "2017 - 2021", [
                "Built internal reporting tools in Python and Django used by 200+ staff.",
                "Wrote ETL jobs that moved 2 TB of data nightly into PostgreSQL.",
            ]),
        ],
        "education": ["B.S. Computer Science, University of Texas at Austin, 2017"],
    },
    {
        "file": "resume_priya_sharma.docx",
        "name": "Priya Sharma",
        "title": "Data Scientist",
        "email": "priya.sharma@example.com",
        "phone": "+91 555 0102",
        "location": "Bengaluru, India",
        "summary": "Data scientist with 5 years of experience in machine learning, forecasting and "
        "experimentation. Fluent in Python, SQL and the PyData stack.",
        "skills": ["Python", "pandas", "scikit-learn", "PyTorch", "SQL", "Tableau", "A/B testing"],
        "experience": [
            ("Data Scientist", "Lumen Retail Analytics", "2022 - Present", [
                "Built demand-forecasting models in Python that cut stock-outs by 18%.",
                "Designed and analysed 25+ A/B tests informing pricing decisions.",
                "Productionised models with scikit-learn pipelines and Airflow.",
            ]),
            ("Junior Data Analyst", "FinServe Co.", "2020 - 2022", [
                "Automated weekly reporting with Python and SQL, saving 10 hours per week.",
            ]),
        ],
        "education": ["M.Sc. Statistics, Indian Institute of Science, 2020"],
    },
    {
        "file": "resume_alex_chen.txt",
        "name": "Alex Chen",
        "title": "Frontend Engineer",
        "email": "alex.chen@example.com",
        "phone": "+1 555 0103",
        "location": "Seattle, WA",
        "summary": "Frontend engineer with 6 years of experience crafting accessible, high-performance "
        "web apps with React and TypeScript.",
        "skills": ["JavaScript", "TypeScript", "React", "Next.js", "CSS", "Jest", "Figma"],
        "experience": [
            ("Frontend Engineer", "Cascade Commerce", "2020 - Present", [
                "Led the rebuild of the checkout flow in React, lifting conversion by 12%.",
                "Introduced a shared component library used by 6 product teams.",
                "Improved Lighthouse performance score from 58 to 94.",
            ]),
            ("Web Developer", "PixelForge Studio", "2018 - 2020", [
                "Delivered 20+ client websites using JavaScript, HTML and SCSS.",
            ]),
        ],
        "education": ["B.A. Interactive Media, University of Washington, 2018"],
    },
    {
        "file": "resume_maria_garcia.pdf",
        "name": "Maria Garcia",
        "title": "DevOps Engineer",
        "email": "maria.garcia@example.com",
        "phone": "+34 555 0104",
        "location": "Madrid, Spain",
        "summary": "DevOps engineer with 8 years of experience in cloud infrastructure, CI/CD and "
        "site reliability. Writes automation in Bash and Python.",
        "skills": ["Kubernetes", "Terraform", "AWS", "GitHub Actions", "Prometheus", "Bash", "Python"],
        "experience": [
            ("Senior DevOps Engineer", "Solaris Cloud", "2019 - Present", [
                "Managed 40+ Kubernetes clusters across three regions with 99.95% uptime.",
                "Wrote Python automation scripts for cost reporting, saving $90k per year.",
                "Built Terraform modules adopted company-wide.",
            ]),
            ("Systems Administrator", "IberNet", "2015 - 2019", [
                "Maintained Linux servers and migrated on-premise workloads to AWS.",
            ]),
        ],
        "education": ["B.Eng. Telecommunications, Universidad Politecnica de Madrid, 2015"],
    },
    {
        "file": "resume_rahul_verma.txt",
        "name": "Rahul Verma",
        "title": "Java Developer",
        "email": "rahul.verma@example.com",
        "phone": "+91 555 0105",
        "location": "Pune, India",
        "summary": "Java developer with 4 years of experience building enterprise services with Spring Boot "
        "and relational databases.",
        "skills": ["Java", "Spring Boot", "Hibernate", "MySQL", "Kafka", "Maven", "JUnit"],
        "experience": [
            ("Java Developer", "Meridian Insurance Tech", "2022 - Present", [
                "Developed claims-processing services in Spring Boot serving 1M policyholders.",
                "Integrated Kafka event streams to decouple billing and notifications.",
                "Wrote small Python scripts for log analysis (beginner level).",
            ]),
            ("Associate Software Engineer", "TechBridge", "2020 - 2022", [
                "Maintained legacy Java 8 modules and improved unit test coverage from 35% to 70%.",
            ]),
        ],
        "education": ["B.Tech Information Technology, Savitribai Phule Pune University, 2020"],
    },
    {
        "file": "resume_sara_ahmed.docx",
        "name": "Sara Ahmed",
        "title": "Product Designer",
        "email": "sara.ahmed@example.com",
        "phone": "+44 555 0106",
        "location": "London, UK",
        "summary": "Product designer with 6 years of experience in user research, interaction design and "
        "design systems for B2B SaaS.",
        "skills": ["Figma", "User research", "Prototyping", "Design systems", "Accessibility", "Usability testing"],
        "experience": [
            ("Senior Product Designer", "Harbor SaaS", "2021 - Present", [
                "Led redesign of the onboarding experience, raising activation by 22%.",
                "Created a design system with 120+ components adopted by 5 squads.",
            ]),
            ("UX Designer", "Studio Nine", "2018 - 2021", [
                "Ran 60+ usability sessions and translated findings into roadmap priorities.",
            ]),
        ],
        "education": ["B.A. Graphic Design, University of the Arts London, 2018"],
    },
    {
        "file": "resume_liam_oconnor.pdf",
        "name": "Liam O'Connor",
        "title": "Data Engineer",
        "email": "liam.oconnor@example.com",
        "phone": "+353 555 0107",
        "location": "Dublin, Ireland",
        "summary": "Data engineer with 6 years of experience designing batch and streaming pipelines. "
        "Python and SQL are my daily tools, with Spark and Airflow for orchestration.",
        "skills": ["Python", "SQL", "Apache Spark", "Airflow", "Snowflake", "dbt", "Kafka"],
        "experience": [
            ("Senior Data Engineer", "Emerald Streaming", "2021 - Present", [
                "Built PySpark and Python pipelines processing 8 TB of events per day.",
                "Migrated the warehouse from Redshift to Snowflake, cutting costs by 30%.",
                "Established data-quality checks with dbt tests and Great Expectations.",
            ]),
            ("Data Engineer", "Celtic Insights", "2018 - 2021", [
                "Developed Airflow DAGs in Python orchestrating 150 daily jobs.",
            ]),
        ],
        "education": ["B.Sc. Computer Science, Trinity College Dublin, 2018"],
    },
    {
        "file": "resume_ananya_iyer.txt",
        "name": "Ananya Iyer",
        "title": "QA Automation Engineer",
        "email": "ananya.iyer@example.com",
        "phone": "+91 555 0108",
        "location": "Chennai, India",
        "summary": "QA automation engineer with 5 years of experience building reliable test suites for web "
        "and API products using Python and Selenium.",
        "skills": ["Python", "Selenium", "pytest", "Postman", "Jenkins", "SQL", "API testing"],
        "experience": [
            ("QA Automation Engineer", "Orbit Fintech", "2021 - Present", [
                "Built a Python and pytest framework covering 900+ UI and API tests.",
                "Reduced regression cycle from 3 days to 4 hours via parallel execution in Jenkins.",
            ]),
            ("QA Engineer", "Zenith Software", "2019 - 2021", [
                "Performed manual and exploratory testing; automated smoke tests with Selenium.",
            ]),
        ],
        "education": ["B.E. Computer Science, Anna University, 2019"],
    },
]


# --------------------------------------------------------------------------- #
# Renderers
# --------------------------------------------------------------------------- #

def render_txt(r: dict, path: Path) -> None:
    lines = [
        r["name"].upper(),
        r["title"],
        f'{r["email"]} | {r["phone"]} | {r["location"]}',
        "",
        "SUMMARY",
        r["summary"],
        "",
        "SKILLS",
        ", ".join(r["skills"]),
        "",
        "EXPERIENCE",
    ]
    for role, company, dates, bullets in r["experience"]:
        lines.append(f"{role} - {company} ({dates})")
        lines.extend(f"  * {b}" for b in bullets)
        lines.append("")
    lines.append("EDUCATION")
    lines.extend(r["education"])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def render_pdf(r: dict, path: Path) -> None:
    from xml.sax.saxutils import escape

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer

    styles = getSampleStyleSheet()
    name_style = ParagraphStyle("Name", parent=styles["Title"], fontSize=22, spaceAfter=2)
    sub_style = ParagraphStyle("Sub", parent=styles["Normal"], alignment=1, textColor=colors.HexColor("#444444"))
    h_style = ParagraphStyle("H", parent=styles["Heading2"], fontSize=12, spaceBefore=10, spaceAfter=4,
                             textColor=colors.HexColor("#1f3a5f"))
    body = styles["Normal"]

    doc = SimpleDocTemplate(str(path), pagesize=letter, leftMargin=0.9 * inch, rightMargin=0.9 * inch,
                            topMargin=0.8 * inch, bottomMargin=0.8 * inch,
                            title=f'{r["name"]} - Resume', author=r["name"])
    story = [
        Paragraph(escape(r["name"]), name_style),
        Paragraph(escape(r["title"]), sub_style),
        Paragraph(escape(f'{r["email"]} | {r["phone"]} | {r["location"]}'), sub_style),
        Paragraph("SUMMARY", h_style),
        Paragraph(escape(r["summary"]), body),
        Paragraph("SKILLS", h_style),
        Paragraph(escape(", ".join(r["skills"])), body),
        Paragraph("EXPERIENCE", h_style),
    ]
    for role, company, dates, bullets in r["experience"]:
        story.append(Paragraph(f"<b>{escape(role)}</b> - {escape(company)} ({escape(dates)})", body))
        story.append(ListFlowable([ListItem(Paragraph(escape(b), body)) for b in bullets],
                                  bulletType="bullet", start="-", leftIndent=14))
        story.append(Spacer(1, 6))
    story.append(Paragraph("EDUCATION", h_style))
    for e in r["education"]:
        story.append(Paragraph(escape(e), body))
    doc.build(story)


def render_docx(r: dict, path: Path) -> None:
    import docx
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt

    d = docx.Document()
    d.core_properties.title = f'{r["name"]} - Resume'
    d.core_properties.author = r["name"]

    title = d.add_heading(r["name"], level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for text in (r["title"], f'{r["email"]} | {r["phone"]} | {r["location"]}'):
        p = d.add_paragraph(text)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER

    d.add_heading("Summary", level=1)
    d.add_paragraph(r["summary"])

    d.add_heading("Skills", level=1)
    table = d.add_table(rows=0, cols=2)
    table.style = "Light Grid Accent 1"
    skills = r["skills"]
    for i in range(0, len(skills), 2):
        row = table.add_row().cells
        row[0].text = skills[i]
        row[1].text = skills[i + 1] if i + 1 < len(skills) else ""

    d.add_heading("Experience", level=1)
    for role, company, dates, bullets in r["experience"]:
        p = d.add_paragraph()
        run = p.add_run(f"{role} - {company} ({dates})")
        run.bold = True
        run.font.size = Pt(11)
        for b in bullets:
            d.add_paragraph(b, style="List Bullet")

    d.add_heading("Education", level=1)
    for e in r["education"]:
        d.add_paragraph(e)
    d.save(str(path))


RENDERERS = {".txt": render_txt, ".pdf": render_pdf, ".docx": render_docx}


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for r in RESUMES:
        path = OUT_DIR / r["file"]
        RENDERERS[path.suffix](r, path)
        print(f"created {path.relative_to(Path(__file__).parent)}")
    print(f"\n{len(RESUMES)} sample resumes written to {OUT_DIR}")


if __name__ == "__main__":
    main()

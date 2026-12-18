"""Curated offline skill and occupation fallback dataset for Resuvo.

All identifiers in this module use the internal local URN namespace
(``urn:resuvo:skill:<slug>`` and ``urn:resuvo:occupation:<slug>``).
Synthetic offline records MUST NOT fabricate official ESCO URIs
(``canonical_uri`` is always ``None`` and ``is_fallback`` is ``True``).
"""

import re
from dataclasses import dataclass
from datetime import UTC, datetime

from app.modules.open_data.interface import NormalizedSkill, OccupationMatch

OFFLINE_DATASET_VERSION = "esco-offline-fixture-2026.1"
OFFLINE_SOURCE_LABEL = "esco_offline_fallback"


@dataclass(frozen=True)
class OfflineSkillRecord:
    uri: str
    preferred_label: str
    skill_type: str
    aliases: tuple[str, ...]


@dataclass(frozen=True)
class OfflineOccupationRecord:
    uri: str
    preferred_label: str
    description: str
    essential_skills: tuple[str, ...]
    optional_skills: tuple[str, ...]


OFFLINE_SKILLS: tuple[OfflineSkillRecord, ...] = (
    # Programming Languages
    OfflineSkillRecord(
        uri="urn:resuvo:skill:python",
        preferred_label="Python",
        skill_type="knowledge",
        aliases=("python", "py", "python3", "python 3"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:javascript",
        preferred_label="JavaScript",
        skill_type="knowledge",
        aliases=("javascript", "js", "ecmascript", "es6"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:typescript",
        preferred_label="TypeScript",
        skill_type="knowledge",
        aliases=("typescript", "ts"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:java",
        preferred_label="Java",
        skill_type="knowledge",
        aliases=("java", "jdk", "java se", "java ee"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:csharp",
        preferred_label="C#",
        skill_type="knowledge",
        aliases=("c#", "csharp", "c sharp", ".net", "dotnet", "asp.net"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:cpp",
        preferred_label="C++",
        skill_type="knowledge",
        aliases=("c++", "cpp"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:go",
        preferred_label="Go",
        skill_type="knowledge",
        aliases=("golang", "go lang"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:rust",
        preferred_label="Rust",
        skill_type="knowledge",
        aliases=("rust", "rustlang"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:sql",
        preferred_label="SQL",
        skill_type="knowledge",
        aliases=("sql", "structured query language", "t-sql", "pl/sql"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:bash",
        preferred_label="Bash",
        skill_type="knowledge",
        aliases=("bash", "shell scripting", "shell", "zsh"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:html",
        preferred_label="HTML",
        skill_type="knowledge",
        aliases=("html", "html5"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:css",
        preferred_label="CSS",
        skill_type="knowledge",
        aliases=("css", "css3", "scss", "sass"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:r",
        preferred_label="R",
        skill_type="knowledge",
        aliases=("r programming", "r language"),
    ),
    # Web & Backend Frameworks
    OfflineSkillRecord(
        uri="urn:resuvo:skill:fastapi",
        preferred_label="FastAPI",
        skill_type="knowledge",
        aliases=("fastapi", "fast api"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:django",
        preferred_label="Django",
        skill_type="knowledge",
        aliases=("django", "django rest framework", "drf"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:flask",
        preferred_label="Flask",
        skill_type="knowledge",
        aliases=("flask",),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:react",
        preferred_label="React",
        skill_type="knowledge",
        aliases=("react", "reactjs", "react.js"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:nextjs",
        preferred_label="Next.js",
        skill_type="knowledge",
        aliases=("next.js", "nextjs"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:nodejs",
        preferred_label="Node.js",
        skill_type="knowledge",
        aliases=("node.js", "nodejs", "node"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:express",
        preferred_label="Express.js",
        skill_type="knowledge",
        aliases=("express", "express.js", "expressjs"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:vuejs",
        preferred_label="Vue.js",
        skill_type="knowledge",
        aliases=("vue", "vue.js", "vuejs"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:angular",
        preferred_label="Angular",
        skill_type="knowledge",
        aliases=("angular", "angularjs"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:tailwind",
        preferred_label="Tailwind CSS",
        skill_type="knowledge",
        aliases=("tailwind", "tailwind css", "tailwindcss"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:spring-boot",
        preferred_label="Spring Boot",
        skill_type="knowledge",
        aliases=("spring boot", "spring", "spring framework"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:graphql",
        preferred_label="GraphQL",
        skill_type="knowledge",
        aliases=("graphql",),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:rest-api",
        preferred_label="REST API",
        skill_type="skill/competence",
        aliases=("rest", "rest api", "restful", "restful api", "restful apis", "web apis"),
    ),
    # Databases & Storage
    OfflineSkillRecord(
        uri="urn:resuvo:skill:postgresql",
        preferred_label="PostgreSQL",
        skill_type="knowledge",
        aliases=("postgresql", "postgres", "psql", "pg"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:mysql",
        preferred_label="MySQL",
        skill_type="knowledge",
        aliases=("mysql",),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:sqlite",
        preferred_label="SQLite",
        skill_type="knowledge",
        aliases=("sqlite", "sqlite3"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:mongodb",
        preferred_label="MongoDB",
        skill_type="knowledge",
        aliases=("mongodb", "mongo"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:redis",
        preferred_label="Redis",
        skill_type="knowledge",
        aliases=("redis",),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:elasticsearch",
        preferred_label="Elasticsearch",
        skill_type="knowledge",
        aliases=("elasticsearch", "elastic search"),
    ),
    # Cloud, DevOps & Infrastructure
    OfflineSkillRecord(
        uri="urn:resuvo:skill:docker",
        preferred_label="Docker",
        skill_type="knowledge",
        aliases=("docker", "docker compose", "containerization", "containers"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:kubernetes",
        preferred_label="Kubernetes",
        skill_type="knowledge",
        aliases=("kubernetes", "k8s"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:aws",
        preferred_label="AWS",
        skill_type="knowledge",
        aliases=("aws", "amazon web services", "ec2", "s3", "lambda"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:gcp",
        preferred_label="Google Cloud Platform",
        skill_type="knowledge",
        aliases=("gcp", "google cloud", "google cloud platform"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:azure",
        preferred_label="Microsoft Azure",
        skill_type="knowledge",
        aliases=("azure", "microsoft azure"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:terraform",
        preferred_label="Terraform",
        skill_type="knowledge",
        aliases=("terraform", "iac", "infrastructure as code"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:cicd",
        preferred_label="CI/CD",
        skill_type="skill/competence",
        aliases=("ci/cd", "cicd", "github actions", "gitlab ci", "jenkins", "continuous integration"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:linux",
        preferred_label="Linux",
        skill_type="knowledge",
        aliases=("linux", "ubuntu", "debian", "unix"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:git",
        preferred_label="Git",
        skill_type="knowledge",
        aliases=("git", "github", "gitlab", "version control"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:nginx",
        preferred_label="Nginx",
        skill_type="knowledge",
        aliases=("nginx",),
    ),
    # Data, AI & Machine Learning
    OfflineSkillRecord(
        uri="urn:resuvo:skill:machine-learning",
        preferred_label="Machine Learning",
        skill_type="knowledge",
        aliases=("machine learning", "ml"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:deep-learning",
        preferred_label="Deep Learning",
        skill_type="knowledge",
        aliases=("deep learning", "dl", "neural networks"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:nlp",
        preferred_label="Natural Language Processing",
        skill_type="knowledge",
        aliases=("nlp", "natural language processing", "text mining", "llms", "large language models"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:data-analysis",
        preferred_label="Data Analysis",
        skill_type="skill/competence",
        aliases=("data analysis", "data analytics", "exploratory data analysis"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:pandas",
        preferred_label="Pandas",
        skill_type="knowledge",
        aliases=("pandas",),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:numpy",
        preferred_label="NumPy",
        skill_type="knowledge",
        aliases=("numpy",),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:scikit-learn",
        preferred_label="Scikit-learn",
        skill_type="knowledge",
        aliases=("scikit-learn", "sklearn", "scikit learn"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:tensorflow",
        preferred_label="TensorFlow",
        skill_type="knowledge",
        aliases=("tensorflow", "tf"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:pytorch",
        preferred_label="PyTorch",
        skill_type="knowledge",
        aliases=("pytorch", "torch"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:apache-spark",
        preferred_label="Apache Spark",
        skill_type="knowledge",
        aliases=("apache spark", "spark", "pyspark"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:data-visualization",
        preferred_label="Data Visualization",
        skill_type="skill/competence",
        aliases=("data visualization", "tableau", "power bi", "matplotlib"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:etl",
        preferred_label="ETL",
        skill_type="skill/competence",
        aliases=("etl", "data pipelines", "data engineering", "airflow"),
    ),
    # Software Engineering, QA & Security
    OfflineSkillRecord(
        uri="urn:resuvo:skill:unit-testing",
        preferred_label="Automated Testing",
        skill_type="skill/competence",
        aliases=("unit testing", "automated testing", "pytest", "jest", "playwright", "integration testing", "tdd"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:system-design",
        preferred_label="System Design",
        skill_type="skill/competence",
        aliases=("system design", "software architecture", "distributed systems"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:microservices",
        preferred_label="Microservices",
        skill_type="knowledge",
        aliases=("microservices", "microservice architecture"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:agile",
        preferred_label="Agile Methodologies",
        skill_type="skill/competence",
        aliases=("agile", "scrum", "kanban", "agile methodologies"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:security",
        preferred_label="Application Security",
        skill_type="skill/competence",
        aliases=("application security", "cybersecurity", "owasp", "oauth", "jwt", "rbac"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:ui-ux",
        preferred_label="UI/UX Design",
        skill_type="skill/competence",
        aliases=("ui/ux", "ux design", "ui design", "figma", "accessibility"),
    ),
    # Transversal / Product / Soft Skills
    OfflineSkillRecord(
        uri="urn:resuvo:skill:communication",
        preferred_label="Communication",
        skill_type="transversal",
        aliases=("communication", "verbal communication", "written communication", "technical writing"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:teamwork",
        preferred_label="Teamwork",
        skill_type="transversal",
        aliases=("teamwork", "collaboration", "cross-functional collaboration"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:problem-solving",
        preferred_label="Problem Solving",
        skill_type="transversal",
        aliases=("problem solving", "problem-solving", "analytical thinking", "debugging"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:leadership",
        preferred_label="Leadership",
        skill_type="transversal",
        aliases=("leadership", "mentoring", "coaching", "technical leadership"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:project-management",
        preferred_label="Project Management",
        skill_type="transversal",
        aliases=("project management", "product management", "roadmap planning"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:time-management",
        preferred_label="Time Management",
        skill_type="transversal",
        aliases=("time management", "prioritization"),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:critical-thinking",
        preferred_label="Critical Thinking",
        skill_type="transversal",
        aliases=("critical thinking",),
    ),
    OfflineSkillRecord(
        uri="urn:resuvo:skill:stakeholder-management",
        preferred_label="Stakeholder Management",
        skill_type="transversal",
        aliases=("stakeholder management", "client communication"),
    ),
)

OFFLINE_OCCUPATIONS: tuple[OfflineOccupationRecord, ...] = (
    OfflineOccupationRecord(
        uri="urn:resuvo:occupation:backend-developer",
        preferred_label="Backend Developer",
        description="Designs and builds server-side APIs, databases, and scalable backend services.",
        essential_skills=("Python", "SQL", "PostgreSQL", "REST API", "Git", "Docker"),
        optional_skills=("FastAPI", "Django", "Redis", "Kubernetes", "AWS", "Automated Testing", "System Design"),
    ),
    OfflineOccupationRecord(
        uri="urn:resuvo:occupation:fullstack-developer",
        preferred_label="Full Stack Developer",
        description="Develops end-to-end web applications across frontend UI, backend APIs, and databases.",
        essential_skills=("JavaScript", "TypeScript", "React", "Python", "SQL", "REST API", "Git"),
        optional_skills=("Next.js", "Node.js", "FastAPI", "PostgreSQL", "Docker", "Tailwind CSS", "CI/CD"),
    ),
    OfflineOccupationRecord(
        uri="urn:resuvo:occupation:frontend-developer",
        preferred_label="Frontend Developer",
        description="Builds accessible, responsive user interfaces and client-side web applications.",
        essential_skills=("JavaScript", "TypeScript", "React", "HTML", "CSS", "Git"),
        optional_skills=("Next.js", "Vue.js", "Tailwind CSS", "UI/UX Design", "Automated Testing", "REST API"),
    ),
    OfflineOccupationRecord(
        uri="urn:resuvo:occupation:data-scientist",
        preferred_label="Data Scientist",
        description="Applies statistical modeling, machine learning, and data analysis to solve business problems.",
        essential_skills=("Python", "SQL", "Machine Learning", "Data Analysis", "Pandas", "Scikit-learn"),
        optional_skills=("NumPy", "PyTorch", "TensorFlow", "Natural Language Processing", "Data Visualization", "Communication"),
    ),
    OfflineOccupationRecord(
        uri="urn:resuvo:occupation:ml-engineer",
        preferred_label="Machine Learning Engineer",
        description="Productionizes machine learning models, NLP pipelines, and inference services.",
        essential_skills=("Python", "Machine Learning", "Deep Learning", "Docker", "Git"),
        optional_skills=("PyTorch", "TensorFlow", "Natural Language Processing", "FastAPI", "Kubernetes", "AWS", "CI/CD"),
    ),
    OfflineOccupationRecord(
        uri="urn:resuvo:occupation:data-engineer",
        preferred_label="Data Engineer",
        description="Builds reliable ETL pipelines, data warehouses, and distributed data infrastructure.",
        essential_skills=("Python", "SQL", "ETL", "PostgreSQL", "Apache Spark", "Git"),
        optional_skills=("AWS", "Google Cloud Platform", "Docker", "Kubernetes", "Linux", "Terraform"),
    ),
    OfflineOccupationRecord(
        uri="urn:resuvo:occupation:data-analyst",
        preferred_label="Data Analyst",
        description="Transforms datasets into actionable dashboards, reports, and business insights.",
        essential_skills=("SQL", "Data Analysis", "Data Visualization", "Communication"),
        optional_skills=("Python", "Pandas", "R", "PostgreSQL", "Problem Solving", "Stakeholder Management"),
    ),
    OfflineOccupationRecord(
        uri="urn:resuvo:occupation:devops-engineer",
        preferred_label="DevOps / Cloud Engineer",
        description="Automates infrastructure, CI/CD pipelines, container orchestration, and cloud reliability.",
        essential_skills=("Docker", "Kubernetes", "Linux", "CI/CD", "Git", "AWS"),
        optional_skills=("Terraform", "Google Cloud Platform", "Microsoft Azure", "Bash", "Python", "Nginx"),
    ),
    OfflineOccupationRecord(
        uri="urn:resuvo:occupation:qa-engineer",
        preferred_label="QA Automation Engineer",
        description="Designs automated test suites, API checks, and continuous quality gates.",
        essential_skills=("Automated Testing", "Git", "CI/CD", "Problem Solving"),
        optional_skills=("Python", "JavaScript", "TypeScript", "SQL", "REST API", "Docker"),
    ),
    OfflineOccupationRecord(
        uri="urn:resuvo:occupation:product-manager",
        preferred_label="Product Manager",
        description="Defines product vision, roadmaps, requirements, and cross-functional delivery.",
        essential_skills=("Project Management", "Communication", "Stakeholder Management", "Agile Methodologies"),
        optional_skills=("Data Analysis", "SQL", "UI/UX Design", "Leadership", "Critical Thinking"),
    ),
    OfflineOccupationRecord(
        uri="urn:resuvo:occupation:security-engineer",
        preferred_label="Application Security Engineer",
        description="Secures web applications, APIs, authentication flows, and cloud deployments.",
        essential_skills=("Application Security", "Linux", "REST API", "Git"),
        optional_skills=("Python", "Docker", "Kubernetes", "AWS", "CI/CD", "Automated Testing"),
    ),
)

_BY_URI: dict[str, OfflineSkillRecord] = {rec.uri: rec for rec in OFFLINE_SKILLS}
_BY_ALIAS: dict[str, OfflineSkillRecord] = {}
for _rec in OFFLINE_SKILLS:
    _BY_ALIAS[_rec.preferred_label.lower()] = _rec
    for _alias in _rec.aliases:
        _BY_ALIAS[_alias.lower()] = _rec


def _to_normalized(rec: OfflineSkillRecord, raw_name: str, confidence: float = 1.0) -> NormalizedSkill:
    return NormalizedSkill(
        internal_id=rec.uri,
        external_id=None,
        canonical_uri=None,
        uri=rec.uri,
        raw_name=raw_name,
        preferred_label=rec.preferred_label,
        aliases=list(rec.aliases),
        language="en",
        skill_type=rec.skill_type,
        source=OFFLINE_SOURCE_LABEL,
        dataset_version=OFFLINE_DATASET_VERSION,
        retrieved_at=datetime.now(UTC),
        confidence=confidence,
        is_fallback=True,
    )


def search_offline_skills(query: str, limit: int = 5) -> list[NormalizedSkill]:
    """Search offline fallback fixture by exact alias, prefix, or token-bounded match."""
    q = query.strip().lower()
    if not q:
        return []

    if q in _BY_ALIAS:
        return [_to_normalized(_BY_ALIAS[q], query, confidence=1.0)]

    matches: list[tuple[float, OfflineSkillRecord]] = []
    for rec in OFFLINE_SKILLS:
        candidates = [rec.preferred_label.lower(), *rec.aliases]
        best_score = 0.0
        for cand in candidates:
            if cand == q:
                best_score = max(best_score, 1.0)
            elif cand.startswith(q) or q.startswith(cand):
                best_score = max(best_score, 0.85)
            elif q in cand or (
                len(cand) >= 3
                and re.search(rf"(?<![a-z0-9]){re.escape(cand)}(?![a-z0-9])", q) is not None
            ):
                best_score = max(best_score, 0.7)
        if best_score > 0.0:
            matches.append((best_score, rec))

    matches.sort(key=lambda item: (-item[0], item[1].preferred_label))
    return [_to_normalized(rec, query, confidence=score) for score, rec in matches[:limit]]


def get_offline_skill_by_uri(uri: str) -> NormalizedSkill | None:
    """Return an offline skill record matching the exact internal URN."""
    rec = _BY_URI.get(uri.strip())
    if rec is None:
        return None
    return _to_normalized(rec, rec.preferred_label, confidence=1.0)


def search_offline_occupations(query: str, limit: int = 5) -> list[OccupationMatch]:
    """Search offline occupations by label, description, or associated skills."""
    q = query.strip().lower()
    if not q:
        return []

    now = datetime.now(UTC)
    results: list[tuple[float, OccupationMatch]] = []
    for occ in OFFLINE_OCCUPATIONS:
        label_l = occ.preferred_label.lower()
        desc_l = occ.description.lower()
        all_skills = [*occ.essential_skills, *occ.optional_skills]
        matched = [s for s in all_skills if q in s.lower() or s.lower() in q]

        score = 0.0
        if q == label_l:
            score = 1.0
        elif q in label_l:
            score = 0.9
        elif matched:
            score = min(0.85, 0.5 + 0.1 * len(matched))
        elif q in desc_l:
            score = 0.6

        if score > 0.0:
            results.append(
                (
                    score,
                    OccupationMatch(
                        internal_id=occ.uri,
                        canonical_uri=None,
                        uri=occ.uri,
                        preferred_label=occ.preferred_label,
                        description=occ.description,
                        matched_skills=matched,
                        match_score=round(score * 100.0, 2),
                        language="en",
                        source=OFFLINE_SOURCE_LABEL,
                        dataset_version=OFFLINE_DATASET_VERSION,
                        retrieved_at=now,
                        is_fallback=True,
                    ),
                )
            )

    results.sort(key=lambda item: (-item[0], item[1].preferred_label))
    return [occ for _, occ in results[:limit]]


def get_all_offline_skills() -> tuple[OfflineSkillRecord, ...]:
    return OFFLINE_SKILLS


def get_all_offline_occupations() -> tuple[OfflineOccupationRecord, ...]:
    return OFFLINE_OCCUPATIONS

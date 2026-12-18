from dataclasses import dataclass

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
        uri="http://data.europa.eu/esco/skill/0001-python",
        preferred_label="Python",
        skill_type="knowledge",
        aliases=("python", "py", "python3", "python 3"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0002-javascript",
        preferred_label="JavaScript",
        skill_type="knowledge",
        aliases=("javascript", "js", "ecmascript", "es6"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0003-typescript",
        preferred_label="TypeScript",
        skill_type="knowledge",
        aliases=("typescript", "ts"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0004-java",
        preferred_label="Java",
        skill_type="knowledge",
        aliases=("java", "jdk", "java se", "java ee"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0005-csharp",
        preferred_label="C#",
        skill_type="knowledge",
        aliases=("c#", "csharp", "c sharp", ".net", "dotnet", "asp.net"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0006-cpp",
        preferred_label="C++",
        skill_type="knowledge",
        aliases=("c++", "cpp"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0007-go",
        preferred_label="Go",
        skill_type="knowledge",
        aliases=("golang", "go lang"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0008-rust",
        preferred_label="Rust",
        skill_type="knowledge",
        aliases=("rust", "rustlang"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0009-sql",
        preferred_label="SQL",
        skill_type="knowledge",
        aliases=("sql", "structured query language", "t-sql", "pl/sql"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0010-bash",
        preferred_label="Bash",
        skill_type="knowledge",
        aliases=("bash", "shell scripting", "shell", "zsh"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0011-html",
        preferred_label="HTML",
        skill_type="knowledge",
        aliases=("html", "html5"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0012-css",
        preferred_label="CSS",
        skill_type="knowledge",
        aliases=("css", "css3", "scss", "sass"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0013-r",
        preferred_label="R",
        skill_type="knowledge",
        aliases=("r programming", "r language"),
    ),
    # Web & Backend Frameworks
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0101-fastapi",
        preferred_label="FastAPI",
        skill_type="knowledge",
        aliases=("fastapi", "fast api"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0102-django",
        preferred_label="Django",
        skill_type="knowledge",
        aliases=("django", "django rest framework", "drf"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0103-flask",
        preferred_label="Flask",
        skill_type="knowledge",
        aliases=("flask",),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0104-react",
        preferred_label="React",
        skill_type="knowledge",
        aliases=("react", "reactjs", "react.js"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0105-nextjs",
        preferred_label="Next.js",
        skill_type="knowledge",
        aliases=("next.js", "nextjs"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0106-nodejs",
        preferred_label="Node.js",
        skill_type="knowledge",
        aliases=("node.js", "nodejs", "node"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0107-express",
        preferred_label="Express.js",
        skill_type="knowledge",
        aliases=("express", "express.js", "expressjs"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0108-vuejs",
        preferred_label="Vue.js",
        skill_type="knowledge",
        aliases=("vue", "vue.js", "vuejs"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0109-angular",
        preferred_label="Angular",
        skill_type="knowledge",
        aliases=("angular", "angularjs"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0110-tailwind",
        preferred_label="Tailwind CSS",
        skill_type="knowledge",
        aliases=("tailwind", "tailwind css", "tailwindcss"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0111-spring-boot",
        preferred_label="Spring Boot",
        skill_type="knowledge",
        aliases=("spring boot", "spring", "spring framework"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0112-graphql",
        preferred_label="GraphQL",
        skill_type="knowledge",
        aliases=("graphql",),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0113-rest-api",
        preferred_label="REST API",
        skill_type="skill/competence",
        aliases=("rest", "rest api", "restful", "restful api", "restful apis", "web apis"),
    ),
    # Databases & Storage
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0201-postgresql",
        preferred_label="PostgreSQL",
        skill_type="knowledge",
        aliases=("postgresql", "postgres", "psql", "pg"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0202-mysql",
        preferred_label="MySQL",
        skill_type="knowledge",
        aliases=("mysql",),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0203-sqlite",
        preferred_label="SQLite",
        skill_type="knowledge",
        aliases=("sqlite", "sqlite3"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0204-mongodb",
        preferred_label="MongoDB",
        skill_type="knowledge",
        aliases=("mongodb", "mongo"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0205-redis",
        preferred_label="Redis",
        skill_type="knowledge",
        aliases=("redis",),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0206-elasticsearch",
        preferred_label="Elasticsearch",
        skill_type="knowledge",
        aliases=("elasticsearch", "elastic search"),
    ),
    # Cloud, DevOps & Infrastructure
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0301-docker",
        preferred_label="Docker",
        skill_type="knowledge",
        aliases=("docker", "docker compose", "containerization", "containers"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0302-kubernetes",
        preferred_label="Kubernetes",
        skill_type="knowledge",
        aliases=("kubernetes", "k8s"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0303-aws",
        preferred_label="AWS",
        skill_type="knowledge",
        aliases=("aws", "amazon web services", "ec2", "s3", "lambda"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0304-gcp",
        preferred_label="Google Cloud Platform",
        skill_type="knowledge",
        aliases=("gcp", "google cloud", "google cloud platform"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0305-azure",
        preferred_label="Microsoft Azure",
        skill_type="knowledge",
        aliases=("azure", "microsoft azure"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0306-terraform",
        preferred_label="Terraform",
        skill_type="knowledge",
        aliases=("terraform", "iac", "infrastructure as code"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0307-cicd",
        preferred_label="CI/CD",
        skill_type="skill/competence",
        aliases=("ci/cd", "cicd", "github actions", "gitlab ci", "jenkins", "continuous integration"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0308-linux",
        preferred_label="Linux",
        skill_type="knowledge",
        aliases=("linux", "ubuntu", "debian", "unix"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0309-git",
        preferred_label="Git",
        skill_type="knowledge",
        aliases=("git", "github", "gitlab", "version control"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0310-nginx",
        preferred_label="Nginx",
        skill_type="knowledge",
        aliases=("nginx",),
    ),
    # Data, AI & Machine Learning
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0401-machine-learning",
        preferred_label="Machine Learning",
        skill_type="knowledge",
        aliases=("machine learning", "ml"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0402-deep-learning",
        preferred_label="Deep Learning",
        skill_type="knowledge",
        aliases=("deep learning", "dl", "neural networks"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0403-nlp",
        preferred_label="Natural Language Processing",
        skill_type="knowledge",
        aliases=("nlp", "natural language processing", "text mining", "llms", "large language models"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0404-data-analysis",
        preferred_label="Data Analysis",
        skill_type="skill/competence",
        aliases=("data analysis", "data analytics", "exploratory data analysis"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0405-pandas",
        preferred_label="Pandas",
        skill_type="knowledge",
        aliases=("pandas",),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0406-numpy",
        preferred_label="NumPy",
        skill_type="knowledge",
        aliases=("numpy",),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0407-scikit-learn",
        preferred_label="Scikit-learn",
        skill_type="knowledge",
        aliases=("scikit-learn", "sklearn", "scikit learn"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0408-tensorflow",
        preferred_label="TensorFlow",
        skill_type="knowledge",
        aliases=("tensorflow", "tf"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0409-pytorch",
        preferred_label="PyTorch",
        skill_type="knowledge",
        aliases=("pytorch", "torch"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0410-apache-spark",
        preferred_label="Apache Spark",
        skill_type="knowledge",
        aliases=("apache spark", "spark", "pyspark"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0411-data-visualization",
        preferred_label="Data Visualization",
        skill_type="skill/competence",
        aliases=("data visualization", "tableau", "power bi", "matplotlib"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0412-etl",
        preferred_label="ETL",
        skill_type="skill/competence",
        aliases=("etl", "data pipelines", "data engineering", "airflow"),
    ),
    # Software Engineering, QA & Security
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0501-unit-testing",
        preferred_label="Automated Testing",
        skill_type="skill/competence",
        aliases=("unit testing", "automated testing", "pytest", "jest", "playwright", "integration testing", "tdd"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0502-system-design",
        preferred_label="System Design",
        skill_type="skill/competence",
        aliases=("system design", "software architecture", "distributed systems"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0503-microservices",
        preferred_label="Microservices",
        skill_type="knowledge",
        aliases=("microservices", "microservice architecture"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0504-agile",
        preferred_label="Agile Methodologies",
        skill_type="skill/competence",
        aliases=("agile", "scrum", "kanban", "agile methodologies"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0505-security",
        preferred_label="Application Security",
        skill_type="skill/competence",
        aliases=("application security", "cybersecurity", "owasp", "oauth", "jwt", "rbac"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0506-ui-ux",
        preferred_label="UI/UX Design",
        skill_type="skill/competence",
        aliases=("ui/ux", "ux design", "ui design", "figma", "accessibility"),
    ),
    # Transversal / Product / Soft Skills
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0601-communication",
        preferred_label="Communication",
        skill_type="transversal",
        aliases=("communication", "verbal communication", "written communication", "technical writing"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0602-teamwork",
        preferred_label="Teamwork",
        skill_type="transversal",
        aliases=("teamwork", "collaboration", "cross-functional collaboration"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0603-problem-solving",
        preferred_label="Problem Solving",
        skill_type="transversal",
        aliases=("problem solving", "problem-solving", "analytical thinking", "debugging"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0604-leadership",
        preferred_label="Leadership",
        skill_type="transversal",
        aliases=("leadership", "mentoring", "coaching", "technical leadership"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0605-project-management",
        preferred_label="Project Management",
        skill_type="transversal",
        aliases=("project management", "product management", "roadmap planning"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0606-time-management",
        preferred_label="Time Management",
        skill_type="transversal",
        aliases=("time management", "prioritization"),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0607-critical-thinking",
        preferred_label="Critical Thinking",
        skill_type="transversal",
        aliases=("critical thinking",),
    ),
    OfflineSkillRecord(
        uri="http://data.europa.eu/esco/skill/0608-stakeholder-management",
        preferred_label="Stakeholder Management",
        skill_type="transversal",
        aliases=("stakeholder management", "client communication"),
    ),
)

OFFLINE_OCCUPATIONS: tuple[OfflineOccupationRecord, ...] = (
    OfflineOccupationRecord(
        uri="http://data.europa.eu/esco/occupation/0001-backend-developer",
        preferred_label="Backend Developer",
        description="Designs and builds server-side APIs, databases, and scalable backend services.",
        essential_skills=("Python", "SQL", "PostgreSQL", "REST API", "Git", "Docker"),
        optional_skills=("FastAPI", "Django", "Redis", "Kubernetes", "AWS", "Automated Testing", "System Design"),
    ),
    OfflineOccupationRecord(
        uri="http://data.europa.eu/esco/occupation/0002-fullstack-developer",
        preferred_label="Full Stack Developer",
        description="Develops end-to-end web applications across frontend UI, backend APIs, and databases.",
        essential_skills=("JavaScript", "TypeScript", "React", "Python", "SQL", "REST API", "Git"),
        optional_skills=("Next.js", "Node.js", "FastAPI", "PostgreSQL", "Docker", "Tailwind CSS", "CI/CD"),
    ),
    OfflineOccupationRecord(
        uri="http://data.europa.eu/esco/occupation/0003-frontend-developer",
        preferred_label="Frontend Developer",
        description="Builds accessible, responsive user interfaces and client-side web applications.",
        essential_skills=("JavaScript", "TypeScript", "React", "HTML", "CSS", "Git"),
        optional_skills=("Next.js", "Vue.js", "Tailwind CSS", "UI/UX Design", "Automated Testing", "REST API"),
    ),
    OfflineOccupationRecord(
        uri="http://data.europa.eu/esco/occupation/0004-data-scientist",
        preferred_label="Data Scientist",
        description="Applies statistical modeling, machine learning, and data analysis to solve business problems.",
        essential_skills=("Python", "SQL", "Machine Learning", "Data Analysis", "Pandas", "Scikit-learn"),
        optional_skills=("NumPy", "PyTorch", "TensorFlow", "Natural Language Processing", "Data Visualization", "Communication"),
    ),
    OfflineOccupationRecord(
        uri="http://data.europa.eu/esco/occupation/0005-ml-engineer",
        preferred_label="Machine Learning Engineer",
        description="Productionizes machine learning models, NLP pipelines, and inference services.",
        essential_skills=("Python", "Machine Learning", "Deep Learning", "Docker", "Git"),
        optional_skills=("PyTorch", "TensorFlow", "Natural Language Processing", "FastAPI", "Kubernetes", "AWS", "CI/CD"),
    ),
    OfflineOccupationRecord(
        uri="http://data.europa.eu/esco/occupation/0006-data-engineer",
        preferred_label="Data Engineer",
        description="Builds reliable ETL pipelines, data warehouses, and distributed data infrastructure.",
        essential_skills=("Python", "SQL", "ETL", "PostgreSQL", "Apache Spark", "Git"),
        optional_skills=("AWS", "Google Cloud Platform", "Docker", "Kubernetes", "Linux", "Terraform"),
    ),
    OfflineOccupationRecord(
        uri="http://data.europa.eu/esco/occupation/0007-data-analyst",
        preferred_label="Data Analyst",
        description="Transforms datasets into actionable dashboards, reports, and business insights.",
        essential_skills=("SQL", "Data Analysis", "Data Visualization", "Communication"),
        optional_skills=("Python", "Pandas", "R", "PostgreSQL", "Problem Solving", "Stakeholder Management"),
    ),
    OfflineOccupationRecord(
        uri="http://data.europa.eu/esco/occupation/0008-devops-engineer",
        preferred_label="DevOps / Cloud Engineer",
        description="Automates infrastructure, CI/CD pipelines, container orchestration, and cloud reliability.",
        essential_skills=("Docker", "Kubernetes", "Linux", "CI/CD", "Git", "AWS"),
        optional_skills=("Terraform", "Google Cloud Platform", "Microsoft Azure", "Bash", "Python", "Nginx"),
    ),
    OfflineOccupationRecord(
        uri="http://data.europa.eu/esco/occupation/0009-qa-engineer",
        preferred_label="QA Automation Engineer",
        description="Designs automated test suites, API checks, and continuous quality gates.",
        essential_skills=("Automated Testing", "Git", "CI/CD", "Problem Solving"),
        optional_skills=("Python", "JavaScript", "TypeScript", "SQL", "REST API", "Docker"),
    ),
    OfflineOccupationRecord(
        uri="http://data.europa.eu/esco/occupation/0010-product-manager",
        preferred_label="Product Manager",
        description="Defines product vision, roadmaps, requirements, and cross-functional delivery.",
        essential_skills=("Project Management", "Communication", "Stakeholder Management", "Agile Methodologies"),
        optional_skills=("Data Analysis", "SQL", "UI/UX Design", "Leadership", "Critical Thinking"),
    ),
    OfflineOccupationRecord(
        uri="http://data.europa.eu/esco/occupation/0011-security-engineer",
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
        raw_name=raw_name,
        uri=rec.uri,
        preferred_label=rec.preferred_label,
        skill_type=rec.skill_type,
        aliases=list(rec.aliases),
        source=OFFLINE_SOURCE_LABEL,
        confidence=confidence,
    )


def search_offline_skills(query: str, limit: int = 5) -> list[NormalizedSkill]:
    """Search offline ESCO fixture by exact alias, prefix, or substring match."""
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
            elif q in cand or (len(cand) >= 3 and cand in q):
                best_score = max(best_score, 0.7)
        if best_score > 0.0:
            matches.append((best_score, rec))

    matches.sort(key=lambda item: (-item[0], item[1].preferred_label))
    return [_to_normalized(rec, query, confidence=score) for score, rec in matches[:limit]]


def get_offline_skill_by_uri(uri: str) -> NormalizedSkill | None:
    """Return an offline skill record matching the exact canonical URI."""
    rec = _BY_URI.get(uri.strip())
    if rec is None:
        return None
    return _to_normalized(rec, rec.preferred_label, confidence=1.0)


def search_offline_occupations(query: str, limit: int = 5) -> list[OccupationMatch]:
    """Search offline occupations by label, description, or associated skills."""
    q = query.strip().lower()
    if not q:
        return []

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
                        uri=occ.uri,
                        preferred_label=occ.preferred_label,
                        description=occ.description,
                        matched_skills=matched,
                        match_score=round(score * 100.0, 2),
                        source=OFFLINE_SOURCE_LABEL,
                    ),
                )
            )

    results.sort(key=lambda item: (-item[0], item[1].preferred_label))
    return [occ for _, occ in results[:limit]]


def get_all_offline_skills() -> tuple[OfflineSkillRecord, ...]:
    return OFFLINE_SKILLS


def get_all_offline_occupations() -> tuple[OfflineOccupationRecord, ...]:
    return OFFLINE_OCCUPATIONS

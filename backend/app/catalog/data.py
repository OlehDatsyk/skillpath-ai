"""Curated catalogue: skill categories, skills and career roles.

This is reference information compiled by the SkillPath maintainers from common patterns in public role
descriptions and official documentation. It is not a job description from any employer, not a certification
standard, and it makes no promise of employment, salary or any other career outcome. Required levels are
planning targets on SkillPath's 0-4 scale (None, Beginner, Intermediate, Advanced, Expert).

References link only to official documentation of the technology itself (no courses, no affiliate links).
"""

from __future__ import annotations

from typing import Any

ROLE_REFERENCE_NOTE = (
    "Curated reference profile compiled by the SkillPath maintainers from common patterns in public role "
    "descriptions. Real requirements vary by employer, country, industry and seniority. This is not a job "
    "description, a certification standard, or a promise of employment or salary."
)

CATEGORIES: list[dict[str, Any]] = [
    {
        "slug": "programming",
        "name": "Programming fundamentals",
        "description": "Languages, version control and core computer-science ideas.",
    },
    {"slug": "web", "name": "Web development", "description": "Building user interfaces for the browser."},
    {"slug": "backend", "name": "Backend & data storage", "description": "Servers, APIs and databases."},
    {
        "slug": "data",
        "name": "Data & analytics",
        "description": "Working with, analysing and presenting data.",
    },
    {"slug": "ml", "name": "Machine learning", "description": "Building and evaluating predictive models."},
    {"slug": "devops", "name": "DevOps & cloud", "description": "Shipping, running and observing software."},
    {
        "slug": "quality",
        "name": "Testing & quality",
        "description": "Making sure software does what it should.",
    },
    {"slug": "security", "name": "Security", "description": "Protecting systems and data."},
    {
        "slug": "professional",
        "name": "Professional skills",
        "description": "Working effectively with other people.",
    },
]


def _ref(title: str, url: str) -> dict[str, str]:
    return {"title": title, "url": url}


SKILLS: list[dict[str, Any]] = [
    # ---- programming
    {
        "slug": "python",
        "name": "Python",
        "category": "programming",
        "hours_per_level": 15,
        "description": "General-purpose programming language used for scripting, web backends, automation and data work.",
        "topics": [
            "Syntax, variables and data types",
            "Control flow and functions",
            "Lists, dictionaries, sets and tuples",
            "Modules, packages and virtual environments",
            "Errors and exceptions",
            "Classes and objects",
            "Reading and writing files",
        ],
        "references": [_ref("The Python Tutorial (python.org)", "https://docs.python.org/3/tutorial/")],
    },
    {
        "slug": "javascript",
        "name": "JavaScript",
        "category": "programming",
        "hours_per_level": 15,
        "description": "The programming language of the web browser, also used on servers with Node.js.",
        "topics": [
            "Values, variables and types",
            "Functions and scope",
            "Arrays and objects",
            "The DOM and events",
            "Promises and async/await",
            "Modules",
            "Error handling",
        ],
        "references": [
            _ref("JavaScript Guide (MDN)", "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide")
        ],
    },
    {
        "slug": "typescript",
        "name": "TypeScript",
        "category": "programming",
        "hours_per_level": 10,
        "description": "JavaScript with static types, which catch many mistakes before the code runs.",
        "topics": [
            "Basic types and type inference",
            "Interfaces and type aliases",
            "Union and literal types",
            "Generics",
            "Narrowing",
            "Configuring tsconfig",
        ],
        "references": [
            _ref("TypeScript Handbook", "https://www.typescriptlang.org/docs/handbook/intro.html")
        ],
    },
    {
        "slug": "git",
        "name": "Git & version control",
        "category": "programming",
        "hours_per_level": 6,
        "description": "Tracking changes to code, collaborating through branches and reviewing history.",
        "topics": [
            "Commits and the staging area",
            "Branches and merging",
            "Remotes, push and pull",
            "Resolving merge conflicts",
            "Rebasing and history",
            "Pull-request workflow",
        ],
        "references": [_ref("Pro Git book (git-scm.com)", "https://git-scm.com/book/en/v2")],
    },
    {
        "slug": "data_structures",
        "name": "Data structures & algorithms",
        "category": "programming",
        "hours_per_level": 15,
        "description": "Choosing the right data structure and reasoning about how fast code runs.",
        "topics": [
            "Big-O notation",
            "Arrays and linked lists",
            "Hash tables",
            "Stacks and queues",
            "Trees and graphs",
            "Sorting and searching",
            "Recursion",
        ],
        "references": [],
    },
    {
        "slug": "linux_cli",
        "name": "Linux & the command line",
        "category": "programming",
        "hours_per_level": 8,
        "description": "Navigating and operating Unix-like systems from a shell.",
        "topics": [
            "Files, directories and permissions",
            "Pipes and redirection",
            "Processes and signals",
            "Environment variables",
            "Shell scripting basics",
            "Package managers",
            "SSH",
        ],
        "references": [_ref("GNU Bash manual", "https://www.gnu.org/software/bash/manual/bash.html")],
    },
    # ---- web
    {
        "slug": "html_css",
        "name": "HTML & CSS",
        "category": "web",
        "hours_per_level": 10,
        "description": "Structuring and styling web pages, including responsive layouts.",
        "topics": [
            "Semantic HTML",
            "Forms",
            "The box model",
            "Flexbox",
            "CSS grid",
            "Responsive design and media queries",
            "CSS specificity",
        ],
        "references": [
            _ref("HTML (MDN)", "https://developer.mozilla.org/en-US/docs/Web/HTML"),
            _ref("CSS (MDN)", "https://developer.mozilla.org/en-US/docs/Web/CSS"),
        ],
    },
    {
        "slug": "react",
        "name": "React",
        "category": "web",
        "hours_per_level": 12,
        "description": "Component-based library for building interactive user interfaces.",
        "topics": [
            "Components and JSX",
            "Props and state",
            "Rendering lists and conditions",
            "Effects and data fetching",
            "Forms",
            "Context and state management",
            "Performance basics",
        ],
        "references": [_ref("Learn React (react.dev)", "https://react.dev/learn")],
    },
    {
        "slug": "accessibility",
        "name": "Web accessibility",
        "category": "web",
        "hours_per_level": 8,
        "description": "Making web products usable by people with disabilities, following WCAG.",
        "topics": [
            "WCAG principles (POUR)",
            "Semantic markup and landmarks",
            "Keyboard navigation and focus",
            "Colour contrast",
            "ARIA basics",
            "Testing with a screen reader",
        ],
        "references": [
            _ref(
                "Introduction to Web Accessibility (W3C WAI)",
                "https://www.w3.org/WAI/fundamentals/accessibility-intro/",
            )
        ],
    },
    {
        "slug": "http_web",
        "name": "HTTP & how the web works",
        "category": "web",
        "hours_per_level": 6,
        "description": "Requests, responses, status codes, caching, cookies and the browser security model.",
        "topics": [
            "Request and response structure",
            "Methods and status codes",
            "Headers and caching",
            "Cookies and sessions",
            "CORS and the same-origin policy",
            "HTTPS and TLS",
        ],
        "references": [_ref("HTTP (MDN)", "https://developer.mozilla.org/en-US/docs/Web/HTTP")],
    },
    # ---- backend
    {
        "slug": "sql",
        "name": "SQL",
        "category": "backend",
        "hours_per_level": 10,
        "description": "Querying and changing data in relational databases.",
        "topics": [
            "SELECT, WHERE and ORDER BY",
            "Aggregation and GROUP BY",
            "JOINs",
            "Subqueries and CTEs",
            "INSERT, UPDATE and DELETE",
            "Indexes",
            "Transactions",
        ],
        "references": [_ref("PostgreSQL tutorial", "https://www.postgresql.org/docs/current/tutorial.html")],
    },
    {
        "slug": "api_design",
        "name": "REST API design",
        "category": "backend",
        "hours_per_level": 8,
        "description": "Designing clear, consistent and safe HTTP APIs.",
        "topics": [
            "Resources and URLs",
            "Choosing methods and status codes",
            "Validation and error responses",
            "Pagination and filtering",
            "Versioning",
            "Authentication for APIs",
            "Documenting with OpenAPI",
        ],
        "references": [_ref("HTTP (MDN)", "https://developer.mozilla.org/en-US/docs/Web/HTTP")],
    },
    {
        "slug": "backend_frameworks",
        "name": "Backend web framework",
        "category": "backend",
        "hours_per_level": 12,
        "description": "Building server applications with a framework such as FastAPI, Django or Express.",
        "topics": [
            "Routing and request handling",
            "Request validation",
            "Database access and ORMs",
            "Authentication and sessions",
            "Background work",
            "Configuration and environments",
            "Testing endpoints",
        ],
        "references": [_ref("FastAPI tutorial", "https://fastapi.tiangolo.com/tutorial/")],
    },
    {
        "slug": "data_modeling",
        "name": "Database design",
        "category": "backend",
        "hours_per_level": 8,
        "description": "Modelling data as tables, keys and relationships that stay correct as an application grows.",
        "topics": [
            "Entities and relationships",
            "Primary and foreign keys",
            "Normalisation",
            "Constraints",
            "Migrations",
            "Choosing indexes",
        ],
        "references": [
            _ref("PostgreSQL: Data Definition", "https://www.postgresql.org/docs/current/ddl.html")
        ],
    },
    # ---- data
    {
        "slug": "data_analysis",
        "name": "Data analysis with pandas",
        "category": "data",
        "hours_per_level": 12,
        "description": "Loading, cleaning, transforming and summarising tabular data in Python.",
        "topics": [
            "DataFrames and Series",
            "Loading CSV and Excel files",
            "Selecting and filtering",
            "Handling missing values",
            "Grouping and aggregation",
            "Merging datasets",
            "Dates and times",
        ],
        "references": [
            _ref("pandas: Getting started", "https://pandas.pydata.org/docs/getting_started/index.html")
        ],
    },
    {
        "slug": "statistics",
        "name": "Statistics",
        "category": "data",
        "hours_per_level": 15,
        "description": "Describing data and drawing careful conclusions from samples.",
        "topics": [
            "Descriptive statistics",
            "Distributions",
            "Sampling",
            "Confidence intervals",
            "Hypothesis testing",
            "Correlation versus causation",
            "A/B tests",
        ],
        "references": [],
    },
    {
        "slug": "data_visualization",
        "name": "Data visualisation",
        "category": "data",
        "hours_per_level": 8,
        "description": "Choosing and building charts that communicate data honestly.",
        "topics": [
            "Choosing a chart type",
            "Axes, scales and baselines",
            "Colour and accessibility",
            "Dashboards",
            "Avoiding misleading charts",
            "Storytelling with data",
        ],
        "references": [_ref("Matplotlib tutorials", "https://matplotlib.org/stable/tutorials/index.html")],
    },
    {
        "slug": "spreadsheets",
        "name": "Spreadsheets",
        "category": "data",
        "hours_per_level": 6,
        "description": "Analysing data with spreadsheet formulas, lookups and pivot tables.",
        "topics": [
            "Formulas and references",
            "Lookup functions",
            "Conditional logic",
            "Pivot tables",
            "Data cleaning",
            "Charts",
        ],
        "references": [],
    },
    # ---- ml
    {
        "slug": "machine_learning",
        "name": "Machine learning",
        "category": "ml",
        "hours_per_level": 20,
        "description": "Training and evaluating models that learn patterns from data.",
        "topics": [
            "Supervised versus unsupervised learning",
            "Train, validation and test splits",
            "Regression",
            "Classification",
            "Overfitting and regularisation",
            "Evaluation metrics",
            "Feature engineering",
        ],
        "references": [_ref("scikit-learn User Guide", "https://scikit-learn.org/stable/user_guide.html")],
    },
    # ---- devops
    {
        "slug": "docker",
        "name": "Docker & containers",
        "category": "devops",
        "hours_per_level": 8,
        "description": "Packaging applications and their dependencies into portable containers.",
        "topics": [
            "Images and containers",
            "Writing a Dockerfile",
            "Layers and caching",
            "Volumes and networking",
            "Docker Compose",
            "Image security basics",
        ],
        "references": [_ref("Docker: Get started", "https://docs.docker.com/get-started/")],
    },
    {
        "slug": "ci_cd",
        "name": "CI/CD",
        "category": "devops",
        "hours_per_level": 8,
        "description": "Automatically building, testing and deploying every change.",
        "topics": [
            "Continuous integration",
            "Pipeline stages",
            "Running tests in CI",
            "Secrets in pipelines",
            "Deployment strategies",
            "Rollbacks",
        ],
        "references": [_ref("GitHub Actions documentation", "https://docs.github.com/en/actions")],
    },
    {
        "slug": "cloud_fundamentals",
        "name": "Cloud fundamentals",
        "category": "devops",
        "hours_per_level": 10,
        "description": "Core cloud concepts that apply across providers: compute, storage, networking, identity and cost.",
        "topics": [
            "IaaS, PaaS and SaaS",
            "Compute options",
            "Object and block storage",
            "Virtual networks",
            "Identity and access management",
            "Cost awareness",
            "Shared responsibility model",
        ],
        "references": [],
    },
    {
        "slug": "kubernetes",
        "name": "Kubernetes",
        "category": "devops",
        "hours_per_level": 15,
        "description": "Running and scaling containers across a cluster.",
        "topics": [
            "Pods and deployments",
            "Services and ingress",
            "ConfigMaps and secrets",
            "Scaling",
            "Health probes",
            "Helm basics",
        ],
        "references": [
            _ref("Kubernetes Basics tutorial", "https://kubernetes.io/docs/tutorials/kubernetes-basics/")
        ],
    },
    {
        "slug": "monitoring",
        "name": "Monitoring & observability",
        "category": "devops",
        "hours_per_level": 8,
        "description": "Knowing what a running system is doing through logs, metrics and traces.",
        "topics": [
            "Logs, metrics and traces",
            "Structured logging",
            "Alerting",
            "Dashboards",
            "SLIs and SLOs",
            "Incident response basics",
        ],
        "references": [_ref("Prometheus overview", "https://prometheus.io/docs/introduction/overview/")],
    },
    {
        "slug": "networking",
        "name": "Networking basics",
        "category": "devops",
        "hours_per_level": 10,
        "description": "How computers find and talk to each other: IP, DNS, ports and protocols.",
        "topics": [
            "The TCP/IP model",
            "IP addresses and subnets",
            "DNS",
            "TCP versus UDP",
            "Ports and firewalls",
            "Load balancers and proxies",
        ],
        "references": [],
    },
    # ---- quality
    {
        "slug": "unit_testing",
        "name": "Unit & integration testing",
        "category": "quality",
        "hours_per_level": 8,
        "description": "Writing automated tests that give fast, trustworthy feedback.",
        "topics": [
            "Why we test",
            "Arrange, act, assert",
            "Fixtures",
            "Mocks and fakes",
            "Integration tests",
            "Test coverage and its limits",
            "Test-driven development",
        ],
        "references": [_ref("pytest: Get started", "https://docs.pytest.org/en/stable/getting-started.html")],
    },
    {
        "slug": "test_automation",
        "name": "End-to-end test automation",
        "category": "quality",
        "hours_per_level": 10,
        "description": "Automating user journeys through a real browser or API.",
        "topics": [
            "The test pyramid",
            "Locators and selectors",
            "Waiting and flaky tests",
            "Page objects",
            "API testing",
            "Running end-to-end tests in CI",
        ],
        "references": [_ref("Playwright: Installation and first test", "https://playwright.dev/docs/intro")],
    },
    # ---- security
    {
        "slug": "web_security",
        "name": "Web application security",
        "category": "security",
        "hours_per_level": 12,
        "description": "Recognising and preventing common web vulnerabilities.",
        "topics": [
            "The OWASP Top 10",
            "Injection",
            "Cross-site scripting (XSS)",
            "Authentication and session management",
            "Access control and IDOR",
            "Secrets management",
            "Security headers",
        ],
        "references": [_ref("OWASP Top Ten", "https://owasp.org/www-project-top-ten/")],
    },
    # ---- professional
    {
        "slug": "communication",
        "name": "Technical communication",
        "category": "professional",
        "hours_per_level": 6,
        "description": "Explaining technical work clearly in writing and in conversation.",
        "topics": [
            "Writing clear documentation",
            "Pull-request descriptions",
            "Explaining trade-offs",
            "Presenting results",
            "Asking good questions",
        ],
        "references": [],
    },
    {
        "slug": "agile_collaboration",
        "name": "Agile teamwork",
        "category": "professional",
        "hours_per_level": 5,
        "description": "Working iteratively in a team: planning, estimating, reviewing and improving.",
        "topics": [
            "Agile values",
            "User stories",
            "Estimation",
            "Stand-ups and retrospectives",
            "Kanban",
            "Code review etiquette",
        ],
        "references": [_ref("Manifesto for Agile Software Development", "https://agilemanifesto.org/")],
    },
]


def _req(core: dict[str, int], optional: dict[str, int]) -> list[dict[str, Any]]:
    rows = [
        {"skill": s, "importance": "core", "required_level": lvl, "weight": 1.0} for s, lvl in core.items()
    ]
    rows += [
        {"skill": s, "importance": "optional", "required_level": lvl, "weight": 0.5}
        for s, lvl in optional.items()
    ]
    return rows


ROLES: list[dict[str, Any]] = [
    {
        "slug": "frontend-developer",
        "title": "Frontend Developer",
        "family": "Software engineering",
        "summary": "Builds the parts of web applications that people see and use in the browser.",
        "description": "Frontend developers turn designs into accessible, responsive and fast user interfaces, connect them to APIs, and keep the browser experience reliable across devices.",
        "responsibilities": [
            "Build user interfaces from designs",
            "Connect interfaces to backend APIs",
            "Make pages accessible and responsive",
            "Write automated tests for UI behaviour",
            "Review teammates' code",
        ],
        "learning_areas": [
            "Semantic HTML and modern CSS layout",
            "JavaScript and TypeScript",
            "A component framework such as React",
            "Accessibility (WCAG)",
            "Browser networking and performance",
        ],
        "example_projects": [
            "A responsive personal portfolio site that passes an accessibility audit",
            "A task board app with drag-and-drop and saved state",
            "A dashboard that fetches data from a public API and handles loading and error states",
        ],
        "requirements": _req(
            {
                "html_css": 3,
                "javascript": 3,
                "typescript": 2,
                "react": 3,
                "accessibility": 2,
                "http_web": 2,
                "git": 2,
            },
            {"unit_testing": 2, "test_automation": 1, "ci_cd": 1, "communication": 2},
        ),
    },
    {
        "slug": "backend-developer",
        "title": "Backend Developer",
        "family": "Software engineering",
        "summary": "Builds the servers, APIs and data stores behind applications.",
        "description": "Backend developers design APIs, model data, implement business logic, and keep services secure, tested and observable.",
        "responsibilities": [
            "Design and build HTTP APIs",
            "Model and query relational data",
            "Implement authentication and access control",
            "Write unit and integration tests",
            "Monitor and troubleshoot services",
        ],
        "learning_areas": [
            "A backend language such as Python",
            "SQL and database design",
            "REST API design",
            "A web framework",
            "Web security basics",
        ],
        "example_projects": [
            "A REST API for a library system with authentication and pagination",
            "A URL shortener with a database, rate limiting and tests",
            "A background job that imports CSV data and reports errors",
        ],
        "requirements": _req(
            {
                "python": 3,
                "sql": 3,
                "api_design": 3,
                "backend_frameworks": 3,
                "data_modeling": 2,
                "http_web": 2,
                "unit_testing": 2,
                "web_security": 2,
                "git": 2,
            },
            {"docker": 2, "ci_cd": 1, "linux_cli": 2, "monitoring": 1, "data_structures": 2},
        ),
    },
    {
        "slug": "full-stack-developer",
        "title": "Full-Stack Developer",
        "family": "Software engineering",
        "summary": "Works across the browser, the server and the database.",
        "description": "Full-stack developers deliver features end to end: interface, API, data model, tests and deployment. Depth usually varies between the frontend and backend sides.",
        "responsibilities": [
            "Deliver features from UI to database",
            "Design APIs consumed by the frontend",
            "Write tests at several levels",
            "Deploy and monitor applications",
            "Balance trade-offs across the stack",
        ],
        "learning_areas": [
            "JavaScript/TypeScript and a UI framework",
            "A backend framework and SQL",
            "API design",
            "Testing",
            "Containers and deployment",
        ],
        "example_projects": [
            "A full-stack notes app with accounts, search and tests",
            "A small e-commerce catalogue with an admin area",
            "A real-time chat prototype with a database-backed history",
        ],
        "requirements": _req(
            {
                "html_css": 2,
                "javascript": 3,
                "typescript": 2,
                "react": 2,
                "backend_frameworks": 2,
                "sql": 2,
                "api_design": 2,
                "http_web": 2,
                "unit_testing": 2,
                "git": 2,
            },
            {"docker": 2, "ci_cd": 1, "web_security": 2, "accessibility": 1, "data_modeling": 2},
        ),
    },
    {
        "slug": "data-analyst",
        "title": "Data Analyst",
        "family": "Data",
        "summary": "Turns data into clear answers and reports for decision-makers.",
        "description": "Data analysts collect, clean and analyse data, build reports and dashboards, and explain what the numbers do and do not show.",
        "responsibilities": [
            "Query and clean data",
            "Analyse trends and test assumptions",
            "Build dashboards and reports",
            "Explain findings to non-specialists",
            "Document data definitions",
        ],
        "learning_areas": [
            "SQL",
            "Spreadsheets",
            "Python with pandas",
            "Statistics",
            "Data visualisation and storytelling",
        ],
        "example_projects": [
            "Analyse a public open-data set and publish a short written report",
            "Build a dashboard of a fictional shop's sales with clear definitions",
            "Clean a messy CSV and document every transformation",
        ],
        "requirements": _req(
            {
                "sql": 3,
                "spreadsheets": 3,
                "data_analysis": 2,
                "statistics": 2,
                "data_visualization": 3,
                "communication": 3,
            },
            {"python": 2, "git": 1, "data_modeling": 1},
        ),
    },
    {
        "slug": "data-scientist",
        "title": "Data Scientist",
        "family": "Data",
        "summary": "Uses statistics and machine learning to answer questions and build predictive models.",
        "description": "Data scientists frame problems, explore data, build and evaluate models, and communicate uncertainty honestly. Many roles emphasise statistics and communication as much as modelling.",
        "responsibilities": [
            "Frame business questions as data problems",
            "Explore and prepare data",
            "Build and evaluate models",
            "Communicate results and uncertainty",
            "Collaborate with engineers to deploy models",
        ],
        "learning_areas": [
            "Python and pandas",
            "Statistics and experiment design",
            "Machine learning with scikit-learn",
            "SQL",
            "Visualisation",
        ],
        "example_projects": [
            "Predict a numeric target on a public data set and explain the model's errors",
            "Design and analyse a simulated A/B test",
            "Build a classification model with a clear evaluation report",
        ],
        "requirements": _req(
            {
                "python": 3,
                "statistics": 3,
                "data_analysis": 3,
                "machine_learning": 2,
                "sql": 2,
                "data_visualization": 2,
            },
            {"git": 2, "communication": 2, "docker": 1, "spreadsheets": 1},
        ),
    },
    {
        "slug": "devops-engineer",
        "title": "DevOps / Cloud Engineer",
        "family": "Infrastructure",
        "summary": "Automates how software is built, deployed and operated.",
        "description": "DevOps and cloud engineers build pipelines and infrastructure, keep systems observable and reliable, and help teams ship safely.",
        "responsibilities": [
            "Build and maintain CI/CD pipelines",
            "Containerise and deploy services",
            "Manage cloud infrastructure",
            "Set up monitoring and alerting",
            "Respond to incidents",
        ],
        "learning_areas": [
            "Linux and shell scripting",
            "Networking",
            "Docker and Kubernetes",
            "CI/CD",
            "Cloud fundamentals and observability",
        ],
        "example_projects": [
            "Containerise a web app and deploy it with a CI pipeline",
            "Set up metrics and an alert for a demo service",
            "Write a shell script that backs up and rotates log files",
        ],
        "requirements": _req(
            {
                "linux_cli": 3,
                "networking": 2,
                "docker": 3,
                "ci_cd": 3,
                "cloud_fundamentals": 2,
                "monitoring": 2,
                "git": 2,
            },
            {"kubernetes": 2, "python": 2, "web_security": 2},
        ),
    },
    {
        "slug": "qa-automation-engineer",
        "title": "QA Automation Engineer",
        "family": "Quality",
        "summary": "Designs and automates tests that keep software reliable.",
        "description": "QA automation engineers plan test strategies, automate checks at the right level, and work with developers to prevent defects.",
        "responsibilities": [
            "Plan test strategies",
            "Automate UI and API tests",
            "Run tests in CI",
            "Report and triage defects",
            "Improve flaky tests",
        ],
        "learning_areas": [
            "Testing fundamentals",
            "A programming language for automation",
            "End-to-end tools such as Playwright",
            "HTTP and APIs",
            "CI pipelines",
        ],
        "example_projects": [
            "Automate a login and checkout journey on a demo site",
            "Write an API test suite for a public sandbox API",
            "Add tests to an open-source project and run them in CI",
        ],
        "requirements": _req(
            {
                "unit_testing": 3,
                "test_automation": 3,
                "python": 2,
                "http_web": 2,
                "git": 2,
                "communication": 2,
                "agile_collaboration": 2,
            },
            {"ci_cd": 2, "sql": 1, "api_design": 2, "accessibility": 1, "javascript": 2},
        ),
    },
    {
        "slug": "application-security-analyst",
        "title": "Application Security Analyst",
        "family": "Security",
        "summary": "Finds and helps fix security weaknesses in applications.",
        "description": "Application security analysts review designs and code, test applications for vulnerabilities, and help developers fix them. Entry routes vary widely and often start in development or IT roles.",
        "responsibilities": [
            "Review applications for common vulnerabilities",
            "Test authentication and access control",
            "Explain risks and fixes to developers",
            "Track and verify remediation",
            "Keep up with new vulnerability classes",
        ],
        "learning_areas": [
            "The OWASP Top 10",
            "HTTP in depth",
            "Networking",
            "Linux",
            "Scripting with Python",
        ],
        "example_projects": [
            "Work through a deliberately vulnerable training app on your own machine and write up each issue",
            "Write a script that checks a site you own for missing security headers",
            "Threat-model a small web app and list mitigations",
        ],
        "requirements": _req(
            {"web_security": 3, "http_web": 3, "networking": 2, "linux_cli": 2, "python": 2},
            {"docker": 1, "cloud_fundamentals": 1, "communication": 2, "monitoring": 1},
        ),
    },
]

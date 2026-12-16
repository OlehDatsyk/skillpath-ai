"""Built-in question bank, written and reviewed by hand. Used when no AI provider is configured, and as the
first choice for checkpoints because these answers are known to be correct.

Each question is tied to exactly one skill. ``correct`` holds zero-based option indices. Short answers are
matched after normalisation (case, surrounding punctuation and repeated spaces are ignored). Practical
questions are never auto-graded: they carry a rubric for self-review (and optional AI feedback).
"""

from __future__ import annotations

from typing import Any


def sc(
    skill: str, prompt: str, options: list[str], correct: int, explanation: str, level: str = "beginner"
) -> dict[str, Any]:
    return {
        "skill": skill,
        "level": level,
        "type": "single_choice",
        "prompt": prompt,
        "options": options,
        "correct": [correct],
        "explanation": explanation,
    }


def mc(
    skill: str,
    prompt: str,
    options: list[str],
    correct: list[int],
    explanation: str,
    level: str = "intermediate",
) -> dict[str, Any]:
    return {
        "skill": skill,
        "level": level,
        "type": "multiple_choice",
        "prompt": prompt,
        "options": options,
        "correct": correct,
        "explanation": explanation,
    }


def sa(
    skill: str, prompt: str, accepted: list[str], explanation: str, level: str = "beginner"
) -> dict[str, Any]:
    return {
        "skill": skill,
        "level": level,
        "type": "short_answer",
        "prompt": prompt,
        "accepted_answers": accepted,
        "explanation": explanation,
    }


def pr(
    skill: str, prompt: str, rubric: list[str], explanation: str, level: str = "intermediate"
) -> dict[str, Any]:
    return {
        "skill": skill,
        "level": level,
        "type": "practical",
        "prompt": prompt,
        "rubric": rubric,
        "explanation": explanation,
    }


QUESTIONS: list[dict[str, Any]] = [
    # ---- python
    sc(
        "python",
        "What does len([1, [2, 3], 4]) return in Python?",
        ["3", "4", "5", "An error"],
        0,
        "The list has three elements: 1, the nested list [2, 3], and 4. len() counts top-level elements only.",
    ),
    sc(
        "python",
        "Which built-in type is immutable?",
        ["list", "dict", "tuple", "set"],
        2,
        "Tuples cannot be changed after creation; lists, dicts and sets can.",
    ),
    sa(
        "python",
        "What keyword defines a function in Python?",
        ["def"],
        "Functions are defined with def, e.g. def greet(name): ...",
    ),
    mc(
        "python",
        "Which of these create a dictionary in Python? Select all that apply.",
        ["{}", "dict()", "[]", "{'a': 1}"],
        [0, 1, 3],
        "{} and dict() create empty dictionaries and {'a': 1} creates one with a key. [] is an empty list. Note that set() — not {} — creates an empty set.",
    ),
    pr(
        "python",
        "Write a function unique_in_order(items) that returns the distinct items of a list in the order they first appear, e.g. [3, 1, 3, 2, 1] -> [3, 1, 2].",
        [
            "Keeps a record of items already seen (for example in a set)",
            "Builds a new list in first-seen order",
            "Does not modify the input list",
            "Handles an empty list",
        ],
        "One approach: loop over items, keep a set called seen, and append an item to the result only when it is not yet in seen. For hashable items, list(dict.fromkeys(items)) also works because dictionaries keep insertion order.",
    ),
    # ---- javascript
    sc(
        "javascript",
        "What does typeof null return in JavaScript?",
        ['"null"', '"object"', '"undefined"', '"number"'],
        1,
        'A long-standing quirk of the language: typeof null is "object". Check for null with value === null.',
    ),
    sc(
        "javascript",
        "Which comparison does NOT convert types before comparing?",
        ["==", "===", "Both convert types", "Neither converts types"],
        1,
        "=== (strict equality) compares without type coercion, which is why it is usually preferred.",
    ),
    mc(
        "javascript",
        "Which of these declare a block-scoped variable? Select all that apply.",
        ["var", "let", "const", "function"],
        [1, 2],
        "let and const are block-scoped. var is function-scoped, and function declarations are hoisted to their enclosing function or module scope.",
    ),
    sa(
        "javascript",
        "Which keyword pauses an async function until a Promise settles?",
        ["await"],
        "Inside an async function, await waits for the Promise and returns its fulfilled value (or throws its rejection).",
    ),
    # ---- typescript
    sc(
        "typescript",
        "What happens to TypeScript type annotations when the code is compiled to JavaScript?",
        [
            "They are kept and checked at runtime",
            "They are removed",
            "They become comments",
            "They are converted to PropTypes",
        ],
        1,
        "Types are erased at compile time. TypeScript checks types before the code runs; it adds no runtime type checks.",
    ),
    sc(
        "typescript",
        "Which type means 'a value that is either a string or a number'?",
        ["string & number", "string | number", "[string, number]", "Array<string, number>"],
        1,
        "The | operator creates a union type. & creates an intersection, and [string, number] is a tuple.",
    ),
    sa(
        "typescript",
        "Which TypeScript type should you prefer over any for values of unknown shape, because it forces you to narrow before use?",
        ["unknown"],
        "unknown is the type-safe counterpart of any: you must narrow it (for example with typeof) before using it.",
    ),
    # ---- git
    sc(
        "git",
        "Which command records staged changes in the repository history?",
        ["git add", "git commit", "git push", "git stash"],
        1,
        "git add stages changes; git commit records the staged snapshot; git push sends commits to a remote.",
    ),
    sc(
        "git",
        "What does git pull do by default?",
        [
            "Uploads local commits",
            "Fetches from the remote and integrates the changes into the current branch",
            "Deletes the remote branch",
            "Creates a new branch",
        ],
        1,
        "git pull is git fetch followed by a merge (or a rebase, if configured) into the current branch.",
    ),
    sa(
        "git",
        "Which git command creates a new branch called feature and switches to it (one command, modern syntax)?",
        ["git switch -c feature", "git checkout -b feature"],
        "git switch -c feature (or the older git checkout -b feature) creates the branch and switches to it.",
    ),
    # ---- data structures
    sc(
        "data_structures",
        "What is the average time complexity of looking up a key in a hash table?",
        ["O(1)", "O(log n)", "O(n)", "O(n log n)"],
        0,
        "Hash tables give constant average-time lookups; the worst case (many collisions) is O(n).",
        "intermediate",
    ),
    sc(
        "data_structures",
        "Which data structure follows last-in, first-out (LIFO) order?",
        ["Queue", "Stack", "Heap", "Linked list"],
        1,
        "A stack returns the most recently added item first. A queue is first-in, first-out.",
    ),
    sc(
        "data_structures",
        "Binary search requires the input to be…",
        ["Sorted", "Unique", "Stored in a linked list", "Of even length"],
        0,
        "Binary search halves the search range by comparing with the middle element, which only works on sorted data.",
    ),
    # ---- linux
    sc(
        "linux_cli",
        "Which command shows the current working directory?",
        ["ls", "pwd", "cd", "whoami"],
        1,
        "pwd prints the working directory. ls lists files, cd changes directory, whoami prints the user name.",
    ),
    sc(
        "linux_cli",
        "What does the | (pipe) operator do in a shell?",
        [
            "Runs two commands in parallel without connecting them",
            "Sends the output of one command to the input of the next",
            "Writes output to a file",
            "Runs the second command only if the first fails",
        ],
        1,
        "A pipe connects stdout of the left command to stdin of the right command. > redirects to a file; || runs on failure.",
    ),
    sa(
        "linux_cli",
        "In the permission string -rwxr-x---, what digit (octal) describes the group's permissions?",
        ["5"],
        "The group part is r-x: read (4) + execute (1) = 5. The full mode is 750.",
        "intermediate",
    ),
    # ---- html/css
    sc(
        "html_css",
        "Which HTML element is the most appropriate for the main navigation links of a site?",
        ["<div>", "<nav>", "<section>", "<menuitem>"],
        1,
        "<nav> marks a navigation landmark that assistive technologies can find directly.",
    ),
    sc(
        "html_css",
        "In the CSS box model, which property adds space INSIDE the border?",
        ["margin", "padding", "outline", "gap"],
        1,
        "Padding is between the content and the border; margin is outside the border.",
    ),
    mc(
        "html_css",
        "Which CSS layout tools are designed for laying out items in rows and/or columns? Select all that apply.",
        ["Flexbox", "CSS grid", "float", "z-index"],
        [0, 1],
        "Flexbox (one dimension) and grid (two dimensions) are the modern layout systems. Floats were a workaround for wrapping text; z-index controls stacking, not layout.",
    ),
    # ---- react
    sc(
        "react",
        "How should you update a piece of React state created with const [count, setCount] = useState(0)?",
        [
            "count = count + 1",
            "setCount(count + 1) or setCount(c => c + 1)",
            "this.count++",
            "useState(count + 1)",
        ],
        1,
        "State is updated through its setter. The functional form setCount(c => c + 1) is safest when the new value depends on the old one.",
    ),
    sc(
        "react",
        "Why does React need a key prop on items rendered from a list?",
        [
            "To style each item",
            "To identify items between renders so it can update them correctly",
            "To make items focusable",
            "It is only needed for server rendering",
        ],
        1,
        "Keys let React match list items across renders. Stable, unique keys (such as ids) avoid bugs when items are reordered.",
    ),
    sa(
        "react",
        "Which React hook runs side effects (such as subscriptions) after rendering?",
        ["useEffect"],
        "useEffect runs after the component renders; its cleanup function runs before the next effect and on unmount.",
    ),
    # ---- accessibility
    sc(
        "accessibility",
        "What does WCAG stand for?",
        [
            "Web Content Accessibility Guidelines",
            "Web Compliance and Accessibility Guide",
            "World Wide Web Accessibility Group",
            "Web Components Accessibility Grammar",
        ],
        0,
        "WCAG are the Web Content Accessibility Guidelines published by the W3C.",
    ),
    sc(
        "accessibility",
        "What is the WCAG 2 AA minimum contrast ratio for normal-size body text?",
        ["2:1", "3:1", "4.5:1", "7:1"],
        2,
        "Level AA requires 4.5:1 for normal text and 3:1 for large text. 7:1 is the AAA level.",
        "intermediate",
    ),
    mc(
        "accessibility",
        "Which practices help keyboard users? Select all that apply.",
        [
            "A visible focus indicator",
            "Using real <button> elements for actions",
            "Removing outlines with outline: none and no replacement",
            "A logical tab order",
        ],
        [0, 1, 3],
        "Visible focus, native interactive elements and a logical order all help. Removing the outline without a replacement hides where focus is.",
    ),
    # ---- http
    sc(
        "http_web",
        "Which HTTP status code means the requested resource was not found?",
        ["200", "301", "404", "500"],
        2,
        "404 Not Found. 200 is OK, 301 is a permanent redirect, 500 is a server error.",
    ),
    sc(
        "http_web",
        "Which HTTP method is defined as safe (it should not change server state)?",
        ["GET", "POST", "DELETE", "PATCH"],
        0,
        "GET (along with HEAD and OPTIONS) is a safe method: it should only read data.",
    ),
    sa(
        "http_web",
        "Which HTTP response header tells the browser to only connect to a site over HTTPS in future (abbreviated HSTS)?",
        ["Strict-Transport-Security"],
        "Strict-Transport-Security (HSTS) tells browsers to use HTTPS for the site for the given max-age.",
        "intermediate",
    ),
    # ---- sql
    sc(
        "sql",
        "Which clause filters groups AFTER aggregation?",
        ["WHERE", "HAVING", "ORDER BY", "LIMIT"],
        1,
        "WHERE filters rows before grouping; HAVING filters groups after GROUP BY and aggregation.",
    ),
    sc(
        "sql",
        "Which JOIN returns all rows from the left table, with NULLs where the right table has no match?",
        ["INNER JOIN", "LEFT JOIN", "CROSS JOIN", "SELF JOIN"],
        1,
        "A LEFT (OUTER) JOIN keeps every left-table row; unmatched right-side columns are NULL.",
    ),
    sa(
        "sql",
        "Which SQL aggregate function counts rows?",
        ["COUNT", "COUNT()", "COUNT(*)"],
        "COUNT(*) counts rows; COUNT(column) counts non-NULL values in that column.",
    ),
    # ---- api design
    sc(
        "api_design",
        "Which status code best fits a successful POST that created a new resource?",
        ["200 OK", "201 Created", "204 No Content", "302 Found"],
        1,
        "201 Created, usually with the new resource in the body and/or a Location header.",
    ),
    sc(
        "api_design",
        "A client sends well-formed JSON whose values fail validation (for example a negative age). Which status code is most commonly used?",
        ["400 or 422", "401", "404", "503"],
        0,
        "400 Bad Request or 422 Unprocessable Content. 401 is for missing or invalid authentication.",
    ),
    mc(
        "api_design",
        "Which methods are idempotent in HTTP (repeating the same request has the same effect as sending it once)? Select all that apply.",
        ["GET", "PUT", "DELETE", "POST"],
        [0, 1, 2],
        "GET, PUT and DELETE are idempotent by definition. POST is not: sending it twice may create two resources.",
    ),
    # ---- backend frameworks
    sc(
        "backend_frameworks",
        "Why should request bodies be validated on the server even if the frontend already validates them?",
        [
            "Server validation is faster",
            "Clients can be bypassed: anyone can send requests directly",
            "Browsers cannot validate forms",
            "It is only needed for GET requests",
        ],
        1,
        "Client-side checks improve usability, but attackers and buggy clients can send any request, so the server must validate.",
    ),
    sc(
        "backend_frameworks",
        "Where should secrets such as database passwords usually come from in a deployed web app?",
        [
            "Hard-coded in the source code",
            "Environment variables or a secrets manager",
            "A public config file in the repository",
            "Query-string parameters",
        ],
        1,
        "Secrets belong in the environment or a secrets manager, never in source control.",
    ),
    sa(
        "backend_frameworks",
        "What does ORM stand for?",
        [
            "Object-relational mapping",
            "Object relational mapping",
            "Object-relational mapper",
            "Object relational mapper",
        ],
        "An ORM (object-relational mapper/mapping) maps database rows to objects in code.",
    ),
    # ---- data modeling
    sc(
        "data_modeling",
        "What does a foreign key enforce?",
        [
            "That a column is unique",
            "That a value refers to an existing row in another table",
            "That a column is never NULL",
            "That rows are sorted",
        ],
        1,
        "A foreign key constraint enforces referential integrity: the referenced row must exist.",
    ),
    sc(
        "data_modeling",
        "A many-to-many relationship between students and courses is usually modelled with…",
        [
            "A single table with repeated columns",
            "A junction (link) table holding pairs of keys",
            "A JSON array in each row",
            "Two tables without keys",
        ],
        1,
        "A junction table such as enrollments(student_id, course_id) represents many-to-many relationships.",
    ),
    sa(
        "data_modeling",
        "Which constraint guarantees that no two rows have the same value in a column (other than a primary key)?",
        ["UNIQUE", "unique constraint", "a unique constraint"],
        "A UNIQUE constraint (or unique index) prevents duplicate values.",
    ),
    # ---- pandas
    sc(
        "data_analysis",
        "Which pandas method gives summary statistics (count, mean, std, quartiles) for numeric columns?",
        ["df.info()", "df.describe()", "df.head()", "df.shape"],
        1,
        "describe() summarises numeric columns; info() lists columns, types and non-null counts.",
    ),
    sc(
        "data_analysis",
        "What does df.dropna() do by default?",
        [
            "Drops columns with any missing value",
            "Drops rows with any missing value",
            "Fills missing values with 0",
            "Drops duplicate rows",
        ],
        1,
        "By default dropna() removes rows containing at least one missing value. Use axis=1 for columns, fillna() to fill.",
    ),
    sa(
        "data_analysis",
        "Which pandas method groups rows by the values of a column, before aggregating?",
        ["groupby", "groupby()", "df.groupby"],
        "df.groupby('column') followed by an aggregation such as .sum() or .agg().",
    ),
    # ---- statistics
    sc(
        "statistics",
        "Which measure of central tendency is least affected by extreme outliers?",
        ["Mean", "Median", "Range", "Standard deviation"],
        1,
        "The median depends on the middle value, so a few extreme values barely move it.",
    ),
    sc(
        "statistics",
        "A strong correlation between two variables shows that…",
        [
            "One causes the other",
            "They tend to move together, which may or may not be causal",
            "They are independent",
            "The sample is large enough",
        ],
        1,
        "Correlation does not by itself establish causation: confounders, chance or reverse causation can explain it.",
    ),
    sc(
        "statistics",
        "In a hypothesis test, what does a p-value of 0.03 mean?",
        [
            "There is a 3% chance the null hypothesis is true",
            "If the null hypothesis were true, data at least this extreme would occur about 3% of the time",
            "The effect is large",
            "The alternative hypothesis is 97% likely",
        ],
        1,
        "A p-value is computed assuming the null hypothesis is true. It is not the probability that a hypothesis is true.",
        "intermediate",
    ),
    # ---- visualisation
    sc(
        "data_visualization",
        "Which chart is usually best for showing a value changing over time?",
        ["Pie chart", "Line chart", "Scatter plot of unrelated variables", "Word cloud"],
        1,
        "Line charts show trends over a continuous time axis.",
    ),
    sc(
        "data_visualization",
        "Why is truncating the y-axis of a bar chart (not starting at zero) often misleading?",
        [
            "Bars encode values by length, so a cut axis exaggerates differences",
            "It makes the chart slower to render",
            "Bar charts cannot have axes",
            "It hides the legend",
        ],
        0,
        "Bar length is read as magnitude; starting above zero makes small differences look large.",
    ),
    sa(
        "data_visualization",
        "Which type of chart shows the distribution of a single numeric variable using bins?",
        ["histogram", "a histogram"],
        "A histogram groups values into bins and shows how many fall into each.",
    ),
    # ---- spreadsheets
    sc(
        "spreadsheets",
        "What does the $ do in the cell reference $A$1?",
        [
            "Formats the cell as currency",
            "Makes the reference absolute so it does not change when copied",
            "Hides the cell",
            "Marks the cell as an input",
        ],
        1,
        "$ fixes the column and/or row so the reference stays the same when the formula is copied.",
    ),
    sc(
        "spreadsheets",
        "Which tool summarises large tables by grouping and aggregating them interactively?",
        ["Conditional formatting", "Pivot table", "Data validation", "Freeze panes"],
        1,
        "Pivot tables group rows and aggregate values without writing formulas.",
    ),
    sa(
        "spreadsheets",
        "Which function returns the average of a range of cells?",
        ["AVERAGE", "AVERAGE()", "=AVERAGE()"],
        "=AVERAGE(A1:A10) returns the arithmetic mean of the numbers in the range.",
    ),
    # ---- machine learning
    sc(
        "machine_learning",
        "A model scores 99% on training data but 60% on new data. This is most likely…",
        ["Underfitting", "Overfitting", "Data leakage in the test set", "A perfect model"],
        1,
        "Large train/test gaps usually indicate overfitting: the model memorised the training data.",
    ),
    sc(
        "machine_learning",
        "Why keep a separate test set that is never used during training or tuning?",
        [
            "To train faster",
            "To get an unbiased estimate of performance on unseen data",
            "Because models need three copies of the data",
            "To increase accuracy",
        ],
        1,
        "Data used to make decisions about the model can no longer give an unbiased estimate of real-world performance.",
    ),
    mc(
        "machine_learning",
        "Which are supervised learning tasks? Select all that apply.",
        [
            "Predicting house prices from labelled examples",
            "Classifying emails as spam or not spam using labelled emails",
            "Grouping customers into clusters without labels",
            "Predicting whether a loan will default from past labelled loans",
        ],
        [0, 1, 3],
        "Supervised learning uses labelled examples (regression and classification). Clustering without labels is unsupervised.",
    ),
    # ---- docker
    sc(
        "docker",
        "What is the difference between a Docker image and a container?",
        [
            "They are the same thing",
            "An image is a read-only template; a container is a running (or stopped) instance of it",
            "A container is a template; an image is a running instance",
            "Images only exist on Docker Hub",
        ],
        1,
        "Images are built from Dockerfiles and are immutable; containers are created from images.",
    ),
    sc(
        "docker",
        "Why copy dependency files and install dependencies BEFORE copying the rest of the source code in a Dockerfile?",
        [
            "It is required by Docker",
            "So the dependency layer is cached and not rebuilt on every code change",
            "It makes the image smaller",
            "So secrets are not copied",
        ],
        1,
        "Layers are cached; if only source files change, the expensive install layer is reused.",
    ),
    sa(
        "docker",
        "Which Dockerfile instruction sets the default command a container runs?",
        ["CMD", "ENTRYPOINT"],
        "CMD (or ENTRYPOINT, often combined with CMD) defines what runs when the container starts.",
    ),
    # ---- ci/cd
    sc(
        "ci_cd",
        "What is the main goal of continuous integration?",
        [
            "Deploying once a month",
            "Merging and automatically building/testing changes frequently to catch problems early",
            "Writing fewer tests",
            "Avoiding version control",
        ],
        1,
        "CI integrates changes often and verifies each one automatically.",
    ),
    sc(
        "ci_cd",
        "Where should a CI pipeline get deployment credentials from?",
        [
            "Printed in the build log",
            "The pipeline's encrypted secrets store",
            "Hard-coded in the workflow file",
            "A comment in the README",
        ],
        1,
        "Use the CI system's secret storage; never commit or print credentials.",
    ),
    sc(
        "ci_cd",
        "What is a blue-green deployment?",
        [
            "Deploying only on Fridays",
            "Running two identical environments and switching traffic from the old to the new one",
            "Deploying without tests",
            "A colour scheme for dashboards",
        ],
        1,
        "Blue-green keeps the old version ready so traffic can be switched back quickly.",
        "intermediate",
    ),
    # ---- cloud
    sc(
        "cloud_fundamentals",
        "In the shared responsibility model, who is typically responsible for securely configuring access to your own storage buckets?",
        ["The cloud provider", "The customer", "Nobody", "The internet service provider"],
        1,
        "Providers secure the underlying infrastructure; customers secure what they configure, such as access policies.",
    ),
    sc(
        "cloud_fundamentals",
        "Which is an example of Platform as a Service (PaaS)?",
        [
            "Renting a bare virtual machine and installing everything yourself",
            "Deploying code to a managed app platform that runs it for you",
            "Using a web email client",
            "Buying physical servers",
        ],
        1,
        "PaaS runs your code on a managed platform. A bare VM is IaaS; web email is SaaS.",
    ),
    sa(
        "cloud_fundamentals",
        "What does IAM stand for in cloud security?",
        ["Identity and Access Management", "Identity and access management"],
        "Identity and Access Management controls who can do what with which resources.",
    ),
    # ---- kubernetes
    sc(
        "kubernetes",
        "What is the smallest deployable unit in Kubernetes?",
        ["Container", "Pod", "Node", "Cluster"],
        1,
        "A Pod wraps one or more containers that share networking and storage.",
    ),
    sc(
        "kubernetes",
        "Which object gives a stable network address to a changing set of Pods?",
        ["Deployment", "Service", "ConfigMap", "Namespace"],
        1,
        "A Service selects Pods by label and gives them a stable virtual IP and DNS name.",
    ),
    sc(
        "kubernetes",
        "What does a failing readiness probe do?",
        [
            "Restarts the container immediately",
            "Stops sending Service traffic to that Pod until it is ready",
            "Deletes the Deployment",
            "Scales the cluster",
        ],
        1,
        "Readiness controls traffic; liveness failures cause restarts.",
        "intermediate",
    ),
    # ---- monitoring
    mc(
        "monitoring",
        "Which are commonly called the three pillars of observability? Select all that apply.",
        ["Logs", "Metrics", "Traces", "Backups"],
        [0, 1, 2],
        "Logs, metrics and traces. Backups matter for recovery, not observability.",
    ),
    sc(
        "monitoring",
        "What is an SLO?",
        [
            "A server licence",
            "A target level for a service-level indicator, such as 99.9% of requests succeeding",
            "A logging format",
            "A type of load balancer",
        ],
        1,
        "A service-level objective sets a target for a measured indicator (SLI).",
    ),
    sc(
        "monitoring",
        "Why are structured (for example JSON) logs useful?",
        [
            "They use less disk",
            "They can be searched and filtered by field reliably",
            "They hide errors",
            "They replace metrics",
        ],
        1,
        "Fields such as request_id or status can be queried precisely.",
    ),
    # ---- networking
    sc(
        "networking",
        "What does DNS do?",
        [
            "Encrypts traffic",
            "Translates names like example.com into IP addresses",
            "Assigns MAC addresses",
            "Blocks malware",
        ],
        1,
        "The Domain Name System resolves names to addresses.",
    ),
    sc(
        "networking",
        "Which protocol guarantees ordered, reliable delivery?",
        ["UDP", "TCP", "ICMP", "ARP"],
        1,
        "TCP provides reliable, ordered streams; UDP does not.",
    ),
    sa(
        "networking",
        "What is the default port for HTTPS?",
        ["443"],
        "HTTPS uses TCP port 443 by default (HTTP uses 80).",
    ),
    # ---- testing
    sc(
        "unit_testing",
        "What are the three steps of the arrange-act-assert pattern for?",
        ["Structuring a test clearly", "Deploying code", "Writing SQL", "Reviewing pull requests"],
        0,
        "Arrange the inputs, act by calling the code, assert on the outcome.",
    ),
    sc(
        "unit_testing",
        "What is a main limitation of code coverage as a quality measure?",
        [
            "It cannot be measured",
            "High coverage shows lines ran, not that the assertions check the right behaviour",
            "It only works for Java",
            "It slows production",
        ],
        1,
        "Coverage says what executed, not whether the tests would catch a bug.",
    ),
    sc(
        "unit_testing",
        "Why replace a call to a paid external API with a fake in unit tests?",
        [
            "To make tests fast, deterministic and free of cost and network dependence",
            "Because external APIs are always wrong",
            "To increase coverage",
            "Fakes are required by pytest",
        ],
        0,
        "Fakes keep unit tests fast and reliable; separate contract or integration tests can cover the real API.",
    ),
    # ---- e2e
    sc(
        "test_automation",
        "In the test pyramid, which tests should usually be the most numerous?",
        ["End-to-end UI tests", "Unit tests", "Manual tests", "Load tests"],
        1,
        "Unit tests are fast and cheap; end-to-end tests are slower and fewer.",
    ),
    sc(
        "test_automation",
        "What is the best fix for a flaky test that uses sleep(5) to wait for a page element?",
        [
            "Increase the sleep to 30 seconds",
            "Wait for the specific condition (such as the element being visible) instead of a fixed time",
            "Retry the whole suite until it passes",
            "Delete all assertions",
        ],
        1,
        "Condition-based waiting is both faster and more reliable than fixed sleeps.",
    ),
    sc(
        "test_automation",
        "Which locator is generally the most robust for end-to-end tests?",
        [
            "An absolute XPath like /html/body/div[3]/div[2]/button",
            "A user-facing role and name, or a dedicated test id",
            "A CSS class generated by a build tool",
            "The element's screen coordinates",
        ],
        1,
        "Role/name or test-id locators survive layout and styling changes.",
    ),
    # ---- web security
    sc(
        "web_security",
        "What is the most reliable defence against SQL injection?",
        [
            "Escaping quotes by hand",
            "Parameterised queries (prepared statements)",
            "Hiding error messages",
            "Using POST instead of GET",
        ],
        1,
        "Parameterised queries keep data separate from SQL code.",
    ),
    sc(
        "web_security",
        "An app shows /invoices/1042 and a user changes it to /invoices/1043 and sees someone else's invoice. This is…",
        [
            "Cross-site scripting",
            "An insecure direct object reference (broken access control)",
            "SQL injection",
            "Clickjacking",
        ],
        1,
        "The server must check that the current user may access each object, not just that the id exists.",
    ),
    sc(
        "web_security",
        "How should user passwords be stored?",
        [
            "In plain text in a protected table",
            "Encrypted with a reversible key",
            "Hashed with a slow password hashing function such as Argon2id or bcrypt",
            "As an MD5 hash",
        ],
        2,
        "Use a slow, salted password hash. MD5 and plain encryption are unsuitable.",
    ),
    # ---- communication
    sc(
        "communication",
        "What makes a pull-request description most useful to a reviewer?",
        [
            "A single word like 'fix'",
            "What changed, why, and how it was tested",
            "The full diff pasted again",
            "A list of every file name",
        ],
        1,
        "Reviewers need the intent, the reasoning and the verification.",
    ),
    sc(
        "communication",
        "When explaining a technical trade-off to a non-technical stakeholder, it helps to…",
        [
            "Use as much jargon as possible",
            "Describe options in terms of impact, cost and risk, with a recommendation",
            "Avoid making any recommendation",
            "Only send the code",
        ],
        1,
        "Framing options by impact helps people decide.",
    ),
    sc(
        "communication",
        "A good question to a colleague when you are stuck includes…",
        [
            "Only 'it doesn't work'",
            "What you are trying to do, what you tried, and what happened",
            "A screenshot without context",
            "Nothing until you are completely blocked for days",
        ],
        1,
        "Context, attempts and actual versus expected results make questions easy to answer.",
    ),
    # ---- agile
    sc(
        "agile_collaboration",
        "A user story is usually written in the form…",
        [
            "As a <user>, I want <goal> so that <benefit>",
            "Fix bug #123",
            "SELECT * FROM stories",
            "Given-When-Then only",
        ],
        0,
        "The classic template focuses on who needs what and why.",
    ),
    sc(
        "agile_collaboration",
        "What is the purpose of a retrospective?",
        [
            "To assign blame",
            "To reflect on how the team worked and agree improvements",
            "To demo features to customers",
            "To estimate the backlog",
        ],
        1,
        "Retrospectives look at the process and choose concrete improvements.",
    ),
    sc(
        "agile_collaboration",
        "In Kanban, why limit work in progress (WIP)?",
        [
            "To keep people idle",
            "To expose bottlenecks and finish work before starting more",
            "Because boards have limited space",
            "To avoid estimates",
        ],
        1,
        "WIP limits improve flow and make blockers visible.",
    ),
]

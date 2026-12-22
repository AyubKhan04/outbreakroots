# The weekly run

`python -m agents.workflow` runs every step in order with
[LangGraph](https://github.com/langchain-ai/langgraph). Add `--offline` to skip the
download and use the PDFs already on the computer, or `--inbox` to take in PDFs
uploaded to [`inbox/`](../inbox/README.md).

| Step | What it does |
|---|---|
| Collector | Downloads new reports |
| Extractor, facts | Reads the outbreak rows, then samples, ages and germs |
| Embedder | Adds new sentences to the search index |
| Labeller | Labels new comments, if a local model is running. Otherwise it is skipped |
| Label settler | Combines the model's labels with the fixed rules |
| Validator | Lists doubtful rows for review |
| Duplicate and pattern finders | List possible repeats and new causes |
| Report writer | Writes the reports and the README summary |
| Reviewer | Checks the numbers in the reports |

The steps are ordinary programs, not chatbots. Only the labeller uses a language
model, and it can only fill in labels.

**If a step fails**, nothing after it runs. On GitHub, the problem is written to an
issue called "Weekly run stopped". Later failures are added to the same issue while
it is open.

**The reviewer** works out every number in the weekly and monthly reports again with
SQL, separately from the code that wrote them. A line with a number that it does not
understand counts as a problem. The tests change each number in two reports, one at
a time, and check that the reviewer notices. It does not check the overview page or
the README summary, which use the same calculations as the reports.

## Adding a new week

IDSP's site refuses GitHub's servers, so GitHub cannot fetch the reports by itself.
Uploading a PDF to [`inbox/`](../inbox/README.md) starts the **Weekly update**
workflow, which runs everything above and saves the result. Two of these must agree
on the week: the outbreak IDs, the dates in the heading, and the week it names.
Of 84 reports tried, 80 were placed correctly and 4 were refused, none wrongly placed.

# The weekly run

`python -m agents.workflow` runs every step in order with
[LangGraph](https://github.com/langchain-ai/langgraph). Add `--offline` to skip the
download and use the PDFs already on the computer.

| Step | What it does |
|---|---|
| Collector | Downloads new reports |
| Extractor, facts | Reads the outbreak rows, then samples, ages and germs |
| Embedder | Adds new sentences to the search index |
| Labeller | Labels new comments, if a local model is running. Otherwise it is skipped |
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

The run is not scheduled yet. IDSP's site refuses GitHub's servers, so the download
step cannot work there.

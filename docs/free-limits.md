# Staying free

GitHub's limits for a public repository on the Free plan, checked on
22 December 2026.

| Item | Limit |
|---|---|
| Standard runners | Free and unlimited for public repositories |
| Larger runners | Always billed, so never used here |
| `ubuntu-latest` machine | 4 CPUs, 16 GB memory, 14 GB disk |
| Longest job | 6 hours |
| Cache | 10 GB per repository |
| Artifact storage | 500 MB |

If the repository becomes private, runs draw on the plan's included monthly
usage instead. With no payment method on the account, GitHub blocks further use
once that runs out rather than charging for it.

The tests fail if a workflow uses any runner other than `ubuntu-latest`, if a
file is over 100 MB, or if Git LFS is turned on.

Sources: [Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions),
[hosted runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners),
[Actions limits](https://docs.github.com/en/actions/reference/limits).

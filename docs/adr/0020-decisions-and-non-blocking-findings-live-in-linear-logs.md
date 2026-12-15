# Decisions and non-blocking findings live in Linear logs

Craft 3 keeps two logs per project, as Linear documents in the project's Linear project: `Decision log` and `Findings log`. Only the `craft` CLI writes them, one bullet per entry, in a fixed format that the CLI also reads. The owner reads them in Linear.

- The **Decision log** holds each answer of the owner, each decision that the agent took itself with its confidence and its stakes, and each decision that the owner overturned. The plan and the build read it before they start.
- The **Findings log** holds each non-blocking finding of a build review and each finding of a codebase review, with its status: open, fixed, or dropped. The sweep reads it, weighs the cost of each finding against its value, and fixes the ones that are worth it.

We rejected files in the project repo, because the plan writes answers before any branch exists, a review would have to commit to the PR that it reviews, and craft 2 must be able to read the repo unchanged (`docs/adr/0019`). We rejected the transcript bucket, because the owner reads the logs, and the owner already reads craft's work in Linear. We rejected Linear tickets per finding, because the team is on the free plan with a cap of 250 open issues.

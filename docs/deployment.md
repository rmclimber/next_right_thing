# Deployment

## Overview

NRT uses trunk-based development with separate AWS accounts for development and production.

```
main
 │
 ▼
GitHub Actions
 │
 ▼
Development Account
 │
 └── automatic

workflow_dispatch
 │
 ▼
Manual Approval
 │
 ▼
Production Account
```

---

## AWS Accounts

Two AWS accounts are maintained.

| Account | Purpose |
|----------|---------|
| Development | Continuous integration and feature development |
| Production | Production deployments |

Resources are never shared between accounts.

---

## GitHub Actions

Deployment is performed using reusable GitHub Actions workflows.

Primary workflows:

```
.github/workflows/deploy.yml
.github/workflows/deploy-stack.yml
```

`deploy.yml` orchestrates deployments.

`deploy-stack.yml` performs a deployment for a single environment.

---

## Authentication

GitHub authenticates to AWS using OpenID Connect (OIDC).

No long-lived AWS credentials are stored in GitHub.

Each environment has:

- IAM Role
- GitHub Environment
- Environment-specific variables

---

## GitHub Environments

### Development

Deployment occurs automatically on every push to `main`.

Environment variables include:

- AWS_ROLE_ARN
- AWS_REGION
- STACK_SUFFIX
- CALLBACK_URL (used when frontend hosting is disabled)
- LOGOUT_URL (used when frontend hosting is disabled)
- CORS_ALLOWED_ORIGIN (used when frontend hosting is disabled)
- ENABLE_FRONTEND_HOSTING
- ENABLE_DATABASE_BACKEND
- ENABLE_BACKGROUND_PROCESSING (defaults false)
- ENABLE_EMBEDDING_REFRESH (defaults false; also requires the background master)

---

### Production

Production deployments are initiated using `workflow_dispatch`.

Deployment requires manual approval through GitHub Environments.

Production has its own independent configuration values.

`ENABLE_DATABASE_BACKEND` is configured outside the repository as a GitHub
Environment variable. Development currently sets it to `true`, which deploys
the complete shared, auth, database, migration, API, and optionally frontend
path. Production may set it to `false` before production readiness, which keeps
shared infrastructure, auth, and the existing frontend-hosting gate active while
skipping database, migration, and database-backed API deployment.

Disabling `ENABLE_DATABASE_BACKEND` does not delete an existing database stack
or change Aurora scaling settings. Database destruction remains an explicit
operator action outside the normal deployment workflow. The database template
keeps deletion protection enabled by default and exposes a parameter for
intentional operator-driven changes.

---

## CloudFormation Stacks

Each environment deploys:

```
shared
frontend
auth
database
ingestion
api
```

using environment-specific stack names:

Development:

```
shared-dev
frontend-dev
auth-dev
database-dev
ingestion-dev
api-dev
```

Production:

```
shared-prod
frontend-prod
auth-prod
database-prod
ingestion-prod
api-prod
```

When `ENABLE_DATABASE_BACKEND` is not `true`, the `database-*` and `api-*` stacks
are not deployed and no new ingestion stack is created. An existing ingestion
stack is first reconciled using the current template with both background and
embedding controls forced false, retaining its existing artifact and database
parameters. Lookup/deployment failures stop the workflow; an absent ingestion
stack is the only no-op. The `shared-*` stack still
deploys, but omits only the Secrets Manager interface VPC endpoint and its
dedicated endpoint security group.

Resource names are similarly parameterized using `StackSuffix`.

The frontend stack provisions static hosting infrastructure only. It creates a
private S3 bucket, a CloudFront distribution, and a CloudFront Origin Access
Control (OAC) that allows CloudFront to read objects from the bucket. The bucket
does not use S3 static website hosting and is not publicly readable.

The frontend distribution currently uses the default CloudFront domain. The
stack outputs `FrontendBucketName`, `CloudFrontDistributionId`,
`CloudFrontDomainName`, and `FrontendUrl` for later deployment and configuration
work.

When `ENABLE_FRONTEND_HOSTING` is `true`, the deployment workflow reads
`FrontendBucketName`, `CloudFrontDistributionId`, and `FrontendUrl` from the
environment's `frontend-*` CloudFormation stack rather than storing those
identifiers in GitHub Environment variables. It uses `FrontendUrl` as the
Cognito callback/logout and API CORS origin, then reads the auth and API stack
outputs needed for the static Next.js build. The workflow derives the public
build configuration from `AWS_REGION`, auth outputs, `ApiEndpoint`, and
`FrontendUrl`; it does not rely on CloudFront or S3 to inject configuration at
runtime. It installs the workspace's pnpm dependencies, runs `pnpm build` to
create the Next.js static export in `apps/web/out`, synchronizes the *contents*
of that directory to the root of the private frontend bucket with `aws s3 sync
--delete`, then invalidates `/*` on the discovered CloudFront distribution. The
workflow reports the discovered `FrontendUrl` after a successful upload and
invalidation.

When `ENABLE_FRONTEND_HOSTING` is not `true`, the frontend stack deployment,
frontend build, upload, and CloudFront invalidation steps are skipped. This
allows production frontend hosting to remain disabled independently of the
backend deployment gate.

The frontend stack is deployed before the auth and API stacks. For hosted
development, its `FrontendUrl` is used as a second API CORS origin and a second
Cognito logout/callback URL alongside the explicit localhost development URLs.
Hosted production uses only its `FrontendUrl` for CORS and Cognito, with
`/dashboard` appended for the callback URL; it excludes localhost. When
frontend hosting is disabled, the existing GitHub Environment `CALLBACK_URL`,
`LOGOUT_URL`, and `CORS_ALLOWED_ORIGIN` values continue to be used for
backend/auth deployment, and the production workflow rejects localhost values.

The API stack uses one Lambda deployment package per API Lambda, uploaded to
the artifact bucket created by the corresponding shared stack. Package keys,
including the `/me`, Goals, Content Sources, and Content Items API packages,
are derived from the Git commit SHA so repeated deployments do not accidentally
reuse stale Lambda code.

The database stack also deploys a dedicated migration Lambda. Its deployment
package includes `nrt_backend`, Alembic configuration, migration revisions, and
PostgreSQL runtime dependencies. The package key is derived from the Git commit
SHA.

The ingestion stack deploys the standard `nrt-<environment>-normalized-content-items`
and `nrt-<environment>-rss-fetch-jobs` queues, a non-VPC Source Dispatch Lambda,
a VPC-attached Content Item Writer Lambda, and a non-VPC RSS Fetch Lambda. All
three artifacts use the backend packaging pattern and are keyed by Git commit
SHA. Source Dispatch uses the RDS Data API for its simple source-read query,
while the Writer continues to use psycopg over the private Aurora connection.
EventBridge invokes the dispatcher every 120 minutes. The public fetcher remains
outside the VPC so public RSS access does not require a NAT Gateway; it has only
permission to send normalized items. Both queues deliberately have no DLQ in
this milestone. The normalized message contract is documented in
`docs/content-item-ingestion.md`.

After the database stack deploys, `deploy-stack.yml` invokes the migration
Lambda synchronously for the current `STACK_SUFFIX`. If Alembic fails, the
Lambda invocation fails and the environment deployment stops. Development and
production therefore run migrations against their own Aurora databases behind
their existing GitHub Environment boundaries.

CloudFormation manages Aurora infrastructure. PostgreSQL application schema is
managed by Alembic migrations under `backend/migrations`.

### Automatic Embedding Refresh

The ingestion stack also defines a dedicated non-VPC embedding-refresh Lambda
(ADR-0009). EventBridge Scheduler invokes it every two hours. It uses the existing
Aurora Data API, database secret, and auxiliary embedding caches, plus regional
Bedrock Titan V2. The SHA-keyed artifact is
`lambda/embedding-refresh/<Git SHA>.zip`; migrations run before ingestion deploys.
No new VPC endpoint, NAT, queue, or schema migration is needed for the worker.

GitHub Environment variable `ENABLE_BACKGROUND_PROCESSING` defaults to `false`
and maps to `EnableBackgroundProcessing`. It gates the Source Dispatch rule,
RSS Fetch mapping, Writer mapping and embedding schedule. Both schedules and both
mappings stay in the stack and receive disabled states. An absent setting or the
string `false` is disabled; no truthiness conversion of a string can enable work.
Both development and production entry points use this same environment plumbing.

`ENABLE_EMBEDDING_REFRESH` now defaults to `false` and maps to
`EnableEmbeddingRefresh`. Its schedule runs only when both controls are explicitly
true; an old embedding value of true cannot override the paused master. Keep both
GitHub Environment variables false during cost containment. Database/API deployment
still works with the background master false, and ingestion is deployed rather
than skipped in that configuration. When the database gate is false, the existing
ingestion reconciliation described above forces both controls false regardless of
environment opt-ins. No deployment step enables background work as a side effect.

Direct/operator stack updates must explicitly pass
`EnableBackgroundProcessing=false EnableEmbeddingRefresh=false` to preserve the
pause. Template defaults protect creation, while deployment tools may retain
existing parameter values on update. The workflow always passes both controls.
The reconciliation path uses existing parameter retention documented by the
[AWS CLI deploy reference](https://docs.aws.amazon.com/cli/latest/reference/cloudformation/deploy.html).

`EMBEDDING_REFRESH_MAX_EMBEDDINGS` defaults to `100` and maps to
`EmbeddingRefreshMaxEmbeddings` (1..1000 per invocation). These are independent of
the API's `RECOMMENDATION_RANKING_MODE`, which still defaults to `baseline`.
`RESERVE_EMBEDDING_REFRESH_CONCURRENCY` defaults to `false` and maps to
`ReserveEmbeddingRefreshConcurrency`: the worker uses shared unreserved capacity
so small-account reservation limits do not prevent creation. Set it to `true`
only with sufficient regional quota headroom to reserve and cap concurrency at
one. Do not use reserved concurrency zero as a workaround; that disables execution.
The existing `ENABLE_DATABASE_BACKEND` gate controls packaging and normal deployment;
existing-stack pause reconciliation remains active when that gate is disabled.

After a separately approved release, verify Source Dispatch `DISABLED`, embedding
Scheduler `DISABLED`, and both SQS mappings `Disabled`. Check browsing, actions and
recommendations, then keep the app closed for 15–20 minutes and verify sustained
recent `ServerlessDatabaseCapacity=0` using
`scripts/Get-NrtIdleDatabaseMetrics.ps1` from normal PowerShell. Missing capacity
datapoints are inconclusive. Do not invoke workers for this idle check or raise the
minimum ACU. Fixed endpoint, secret-storage and database-storage charges remain.
Full commands, validation gaps and pre-PR reconciliation with pending slices are in
[the cost implementation report](features/aws-cost-controls/implementation-report.md).

The worker's scoped role, scheduler role, 14-day log group, bounded asynchronous
retries, and Errors alarm are defined in `infra/ingestion/ingestion.yaml`.
No notification target is configured. Confirm regional model permissions and
summary/error logs during an approved rollout. See
`docs/features/semantic-relevance/operations.md` for budgets, retry behavior,
cost considerations, and local validation. No deployment is implied by adding
these definitions.

### Content Item Contract Rollout

Before merging the generic Content Item backend release, deploy a separate
frontend compatibility PR that accepts both `read_content_item` and
`consume_content_item` with the existing recommendation payload. Confirm that
deployment completes before releasing the backend; the normal workflow updates
the API before uploading frontend assets. Already-open browser tabs must refresh
to load the compatibility client.

The feature release uses the existing migration step before updated API readers
or Writer. RSS Fetch keeps its existing message format and omits type/duration;
Writer defaults these fields to `article`/`null`. Fetch and Writer can therefore
update in either order without workflow restructuring. A later producer that
explicitly sends the new fields requires the extended Writer to be deployed
first. See `docs/content-item-ingestion.md` for the normalized message contract.

---

## Adding a New Stack

To add infrastructure:

1. Create a new CloudFormation template under `infra/`.
2. Add a deployment step to `deploy-stack.yml`.
3. Pass required parameters through GitHub Environment variables.
4. Verify successful deployment in development.
5. Promote to production using manual approval.

---

## Local Development

CloudFormation outputs are used to configure local development.

The primary values copied into `.env.local` are:

- Cognito User Pool ID
- Cognito Client ID
- Cognito Hosted UI Domain
- API URL

Whenever authentication infrastructure changes, regenerate these values before testing locally.

---

## Deployment Philosophy

Infrastructure should evolve only to support product features.

The project intentionally avoids speculative infrastructure.

New AWS services are introduced only when required by application functionality.

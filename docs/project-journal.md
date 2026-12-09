# TicketSphere — Engineering Journal

## Project objective

Build and operate a transactional ticket-booking platform on AWS
using Terraform, EKS, GitHub Actions, GitOps, managed data services,
observability and progressive delivery.

## Environment

- Region: ap-south-1
- Cluster: ticketsphere-mumbai
- Kubernetes: 1.37
- VPC CIDR: 10.50.0.0/16
- Availability zones: ap-south-1a and ap-south-1b
- Worker type: t3.large
- Initial workers: 2

## Phase 1 — Development environment

- Ubuntu EC2 development host
- VS Code Remote SSH
- Ansible bootstrap
- GitHub CLI and AWS CLI
- Feature branches and pull requests

## Phase 2 — Application

- FastAPI
- PostgreSQL
- Redis
- Docker Compose
- Authentication
- Payment simulation
- Nine listings
- Three categories
- 216 seats
- Concurrent booking and idempotency tests

### Incident

API readiness failed because the bookings table was missing.

Diagnosis:
- Liveness and readiness endpoint checks
- PostgreSQL connection verification
- Direct schema inspection

Resolution:
- Applied the database initialization SQL
- Verified readiness and booking functionality

## Phase 3 — Infrastructure foundation

- S3 Terraform remote state
- Native S3 state locking
- Bucket versioning
- Encryption
- ECR immutable repository
- Image lifecycle policy

## Phase 4 — CI

- GitHub Actions
- Gitleaks
- Ruff
- Integration tests
- Concurrency tests
- Trivy
- GitHub OIDC
- ECR publishing

### Incidents

- Ruff B008 dependency injection warnings
- Vulnerable Python packaging dependencies
- Debian OpenSSL and zstd vulnerabilities

### Resolution

- FastAPI Annotated dependencies
- Multi-stage Docker builds
- Runtime packaging tool removal
- Patched Debian packages
- Image vulnerability verification

### Verified initial V1 image digest

sha256:53f98f0760a6fe282987f3604352e61e319dfd4bdca86c130bfedcfbc1ce0a0e

## Phase 5 — Networking and EKS

- Dedicated VPC
- Six subnets
- Internet Gateway
- Single NAT Gateway
- Private workers
- Restricted Kubernetes API
- Managed node group
- EKS managed add-ons
- ECR image pull smoke test

## Phase 5.1 — CI optimization

- Pull request validation
- Main push path filtering
- Application-only image publishing

## Phase 6 — Managed data infrastructure

- RDS PostgreSQL
- ElastiCache Redis
- AWS Secrets Manager
- SQS and DLQ
- EKS Pod Identity
- Database bootstrap Job
- Database connectivity Job

### Incident

Incorrect expected seat inventory in the data smoke test.

Expected by test: 72
Correct inventory: 216

Resolution:
- Calculate seat inventory using listing count multiplied by 24.

## Phase 7 — Platform foundation

Status: In progress

### Planned verification

- AWS Load Balancer Controller
- External Secrets Operator
- Argo CD
- EBS CSI Driver
- Metrics Server
- Persistent volume replacement test
- Cluster capacity baseline

### Record after verification

- Installed chart versions:
- Node CPU utilization:
- Node memory utilization:
- Pod count per node:
- Available pod capacity:
- Issues encountered:
- Resolutions:

## Future critical tests

- C1: Load, flash sale and transactional correctness
- C2: Worker node replacement
- C3: Individual pod termination
- C4: Tenant isolation and ALB target failure
- C5: Dependency failure and database saturation
- C6: RDS point-in-time recovery
- C7: Managed database failover

## Future releases

- V1: Stable application and complete observability
- V2: Second date and enhanced retry handling
- V3: Third date and resilience improvements
- V4: Fault injection and rollback

## Portfolio evidence

Collect sanitized screenshots, dashboards, release history,
incident timelines, measured performance and recovery results.

Prepare final interview guidebook before infrastructure teardown.

## Phase 7 — Platform completion

- AWS Load Balancer Controller installed
- External Secrets Operator installed
- Secrets Manager synchronization configured
- Argo CD installed
- EBS CSI Driver installed
- Metrics Server installed
- Persistent storage replacement tested

### IAM policy incident

Terraform attempted to attach an invalid EBS CSI policy ARN
containing the service-role path.

The correct AmazonEBSCSIDriverPolicyV2 ARN was identified.
The manually attached policy was reconciled with Terraform.

### Cluster capacity baseline

- Workers: 2
- Maximum pods per worker: 35
- Existing pods per worker: 12
- Remaining combined pod capacity: 46

## Phase 8 — Initial GitOps deployment

### Delivery architecture

- Separate application and GitOps repositories
- Private GitHub deploy key
- Helm application chart
- Argo CD automated synchronization
- Argo CD self-healing
- Digest-based promotion
- Staging and production namespaces

### Staging

- Disposable PostgreSQL and Redis
- Application integration tests
- Booking concurrency tests

### Production-like environment

- RDS PostgreSQL
- ElastiCache Redis
- AWS Application Load Balancer
- External Secrets Operator
- Horizontal Pod Autoscaler
- PodDisruptionBudget
- Rolling update deployment

### Record actual evidence

- GitOps staging commit:
- GitOps production commit:
- Staging test results:
- Production pod count:
- ALB healthy target count:
- Application image ID:
- Self-healing observation:
- Deployment issues:
- Recovery steps:

## Phase 8.4 — Independent booking services

### Release

Version: V1.2.0
Previous recovery version: V1.1.0

Previous image digest:
sha256:c640697340db484d06c937fadd4f95b2673727677855016a0764f1df8c17e839

New image digest:

### Architecture changes

- Separate movie, train and bus Deployments
- Independent Kubernetes Services
- ALB path-based routing
- Category-specific Redis cache keys
- Independent HPA configurations
- Independent PodDisruptionBudgets
- Category failure injection setting
- Shared authentication sessions
- Shared asynchronous payment infrastructure

### Staging failure isolation

Movie service disabled:
Movie HTTP status:
Train HTTP status:
Bus HTTP status:
Booking history availability:
Successful unaffected booking:
Recovery time:

### Production capacity

Total application pods:
Total cluster pods:
Node CPU:
Node memory:
Healthy ALB targets:
Database connection budget:

### Lessons learned

- Service decomposition
- Layer 7 routing
- Independent scaling
- Failure isolation
- Database connection budgeting
- GitOps recovery
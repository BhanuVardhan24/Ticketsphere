# TicketSphere

TicketSphere is a ticket-booking application deployed on Amazon EKS in Mumbai (`ap-south-1`). Users sign in, browse movie, train, and bus listings, choose a seat, simulate a payment, and view booking history.

The project demonstrates a complete release path from a GitHub pull request to a digest-pinned container in ECR and a weighted production canary on EKS. The final release, V2, changed the website palette and added a **TicketSphere · Version 2** footer.

## Application architecture

| Component | Responsibility |
|---|---|
| FastAPI web application | Serves the UI, manages accounts and sessions, handles checkout, and displays booking history. |
| Movie, train, and bus services | Serve their respective catalog routes and run as separate Kubernetes workloads. |
| PostgreSQL | Stores accounts, sessions, events, seats, reservations, payments, charges, outbox records, and bookings. Production uses Amazon RDS. |
| Redis | Caches catalog reads. PostgreSQL holds the authoritative booking and payment records. |
| Payment dispatcher | Publishes pending payment work from the PostgreSQL outbox to Amazon SQS. |
| Payment worker | Consumes queued work and records simulated payment outcomes. |
| Application Load Balancer | Routes category-specific requests to their services and web traffic to the stable and canary target groups. |

## CI and GitOps delivery

1. Application changes start on a feature branch and go through a GitHub pull request.
2. GitHub Actions runs Ruff and pytest, builds the Docker image, starts the Compose integration environment, and scans the image with Trivy.
3. The publish workflow pushes the accepted image to `ticketsphere/api` in Amazon ECR. Application path filters limit unnecessary image publications.
4. A separate manual promotion PR updates the image digest in the `Ticketsphere-GitOps` repository.
5. Argo CD reconciles the merged Git configuration to EKS.
6. Argo Rollouts controls production web traffic through the ALB. The operator promotes the candidate through the Rollouts UI at the 20% and 50% pauses.

The application repository owns the code, image build, and Terraform configuration. The GitOps repository owns the Helm manifests, environment values, and dashboard provisioning.

## Production release record

| Release | Scope | ECR digest |
|---|---|---|
| V1 stable baseline | Instrumented web application and existing application workloads | `sha256:7246a83dad4de9ad2c7447d55866f0752beb6f0099e7da6ba91f9fa08b449454` |
| V2 final release | Web palette and Version 2 footer | `sha256:e3e1fcd41198b6ba732e7d5d5ce8a91ba2180b713c68bd03539323cde9de223e` |

The web Rollout was initialized with V1 before the V2 promotion PR. During promotion, the ALB moved web traffic through **20% → 50% → 100%**. After promotion, the stable Service selected V2.

The Helm chart uses `webCanary.digest` for the production web Rollout. The shared `image.digest` continued to select V1 for the original web Deployment, catalog services, dispatcher, and worker. This kept a frontend release scoped to the workload that needed it.

## Observability

- **Prometheus** scrapes the web and catalog pods through a `PodMonitor`. Application metrics include HTTP status counts, request-duration histograms, and PostgreSQL connection-pool measurements.
- **Grafana** provides GitOps-managed application and Kubernetes dashboards. Operators can compare traffic, P95 latency, pool pressure, CPU, memory, and replica availability across environments.
- **Fluent Bit** collects container logs and sends them to CloudWatch using an IAM role for its Kubernetes service account.
- **CloudWatch Logs Insights** supports searches by staging namespace, pod, request marker, and payment ID where the application emits it. The application log group is `/aws/eks/ticketsphere-mumbai/application`, with seven-day retention.

## Local development

From the repository root, configure the environment expected by the Compose file, then run:

```bash
docker compose config --quiet
docker compose build api
docker compose up -d --wait
docker compose ps
```

To inspect an API startup failure:

```bash
docker compose logs --tail=100 api
```

From a Python environment with the application and test dependencies installed:

```bash
ruff check app tests
PYTHONPATH=app python -m pytest -q
```

## Operations journal

The [project journal](docs/journal.md) records release decisions, production troubleshooting, and the evidence to retain before teardown.
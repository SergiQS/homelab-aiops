# homelab-aiops

A homelab that breaks on purpose every day, with full observability and an AI agent that diagnoses failures and fixes the ones it already knows.

Learning project aimed at DevOps / Cloud Engineer roles: infrastructure, Kubernetes, observability, chaos engineering and AI-driven automation.

> **Status:** Phase 3 done (daily chaos injector running). Next: Phase 4, runbooks.

## Architecture

```mermaid
flowchart LR
    subgraph PC["Home PC · Windows"]
        subgraph VM["VM homelab · Ubuntu Server 26.04 (VirtualBox)"]
            K3S["k3s"]
            APP["Test app<br/>FastAPI + Postgres + Redis"]
            MON["Prometheus · Loki · Alloy<br/>Grafana · Alertmanager"]
            CHAOS["Chaos injector"]
            AGENT["AI agent"]
        end
    end
    LAPTOP["Laptop"] -- "SSH over Tailscale" --> VM
    CHAOS -- "breaks" --> APP
    APP -- "metrics and logs" --> MON
    MON -- "alert" --> AGENT
    AGENT -- "looks up" --> RUNBOOKS[("Runbooks")]
    AGENT -- "predefined actions" --> APP
    MON -- "notification" --> CHAT["Telegram"]
```

The diagram shows the target design; the AI agent (phases 5 and 6) does not exist yet.

## Phases

| Phase | Scope | Status |
|---|---|---|
| 0 | VM, networking, key-only SSH, fixed IP, remote access with Tailscale | ✅ |
| 1 | k3s + test app (FastAPI, Postgres, Redis), Traefik ingress | ✅ |
| 2 | Observability: Prometheus, Grafana, Loki, Alloy, Alertmanager → Telegram | ✅ |
| 3 | Chaos injector: one random failure per day, with a ground-truth log | ✅ |
| 4 | Runbooks: manual, documented resolution of every incident | ⏳ |
| 5 | Read-only AI agent: diagnosis and notification | ⏳ |
| 6 | Auto-remediation from a closed list of actions, with human approval for anything new | ⏳ |
| 7 | Outcome metrics: agent accuracy and time to resolution | ⏳ |

## Stack

| Layer | Component | Notes |
|---|---|---|
| Kubernetes | k3s `v1.37.4+k3s1` | Single node; version pinned in `infra/k3s/install.sh` (see INC-015) |
| Ingress | Traefik | Bundled with k3s |
| App | FastAPI API (2 replicas), Postgres 17 (StatefulSet + PVC), Redis 7.4 | Namespace `app` |
| Metrics | kube-prometheus-stack `96.9.1` | Prometheus, Alertmanager, Grafana, kube-state-metrics, node-exporter |
| Logs | Loki `22.6.0` (grafana-community chart, monolithic) + Alloy `1.17.0` | Container logs and Kubernetes events, 7-day retention |
| Alerts | Alertmanager → Telegram bot | Custom rules in `monitoring/alerts/` |
| Chaos | Python injector, daily CronJob | Namespace `chaos`, RBAC scoped to `app`; synthetic traffic from `apps/loadgen.yaml` |

## Design decisions

- **A VM instead of dual boot.** The homelab must run all the time for chaos and monitoring to make sense, and the PC is shared for gaming. The VM can be paused without shutting Windows down, and snapshots make rollbacks trivial.
- **VirtualBox instead of Hyper-V.** With Hyper-V enabled, Windows always runs on top of the hypervisor, which hurts gaming performance and some anti-cheat systems.
- **k3s instead of full Kubernetes.** Same API and concepts at a fraction of the memory (~1 GB idle).
- **Postgres is critical, Redis is not.** If Redis goes down, the API serves from Postgres and keeps answering `200`; the outage shows up as `items_cache_total{result="error"}`. Redis uses short timeouts and no retries so an outage costs milliseconds, not seconds (INC-018).
- **Three probe endpoints.** `/livez` (is the process alive? → liveness), `/ready` (can it serve traffic? only Postgres → readiness), `/health` (status of every dependency → humans and monitoring). An optional dependency must never take a pod out of service.
- **Non-root containers.** The API runs as UID 10001 and Postgres as UID 70, both with `runAsNonRoot: true`.
- **Secrets never in git.** Postgres credentials, the Grafana admin password and the Telegram bot token are Kubernetes Secrets created from the command line.
- **Loki indexes labels only.** Cheap enough for a 9 GB VM. Labels are kept low-cardinality (namespace, pod, container, app).
- **Chaos is bounded and recorded.** Each scenario knows how to break and how to revert (idempotently), reverts on its own after 10 minutes or on SIGTERM, and can only touch named objects in `app` (RBAC with `resourceNames`). Every run writes JSON lines with the scenario and the alerts it should trigger: that ground truth lands in Loki and will be used to grade the agent.
- **Synthetic traffic.** Request-based alerts need requests: a small load generator calls the API through Traefik every 2 seconds, like a real user.
- **AI model through an API, not local.** 16 GB of shared RAM cannot fit a useful model next to the rest of the stack.
- **The agent never runs free-form commands.** Three tiers: (1) a closed list of read-only diagnostic commands it may run freely; (2) remediation actions taken from runbooks, only when the failure matches a known incident; (3) anything else is escalated to a human with what it tried, what it found and what it wants to run — approved commands can then become runbooks.

## Repository layout

```
infra/        # VM, k3s and Windows host configuration
apps/         # test app: Kubernetes manifests and API source
monitoring/   # Helm values for Prometheus/Grafana, Loki and Alloy
chaos/        # failure scripts and scheduler (phase 3)
runbooks/     # one file per known incident (phase 4)
agent/        # Python AI agent (phase 5)
docs/         # incident log and documentation
```

## Incidents

Every real problem found during the project is documented in [`docs/INCIDENTES.md`](docs/INCIDENTES.md) (in Spanish) as symptom → diagnosis → cause → fix → lessons learned. Highlights:

- **INC-015** — The API returned 503 after the VM was migrated to a new PC. Root cause: a regression in Ubuntu 26.04 kernels made AppArmor block signals between processes in the same container, so Postgres could not finish crash recovery. Traced layer by layer from Traefik down to a `dmesg` audit line; mitigated, then fixed by upgrading k3s to a release with the patched containerd profile.
- **INC-020** — The first chaos runs found three bugs in the alerting itself: without traffic, failures were invisible; the Postgres alert could never fire because its metric disappears with the pod; and the error-rate alert was counting Kubernetes probes instead of user requests.
- **INC-018** — A chaos test showed that stopping Redis (a non-critical cache) took the whole API down: client retries made health checks slower than the readiness probe timeout. Fixed with a dedicated readiness endpoint and a fail-fast Redis client. Verifying the fix also exposed a metric that never incremented (`.inc` without parentheses).

## Environment

| Component | Details |
|---|---|
| Host | Windows PC, VirtualBox 7.2 |
| VM | Ubuntu Server 26.04 LTS · 3 vCPU · 9 GB RAM · 80 GB disk |
| Access | Ed25519 SSH keys only, via Tailscale |

## Commit convention

[Conventional Commits](https://www.conventionalcommits.org/): `feat`, `fix`, `docs`, `chore`, with an optional scope, e.g. `fix(api): ...`.
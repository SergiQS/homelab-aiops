"""Chaos injector for the homelab.

Picks a scenario, breaks something in the target namespace, waits, then reverts.
Every step is printed as one JSON line on stdout: Alloy ships it to Loki, where it
becomes the ground truth used to grade the alerts and, later, the AI agent.
"""

import json
import os
import random
import signal
import sys
import time
from datetime import UTC, datetime

from kubernetes import client, config

NAMESPACE = os.environ.get("CHAOS_NAMESPACE", "app")
DURATION = int(os.environ.get("CHAOS_DURATION_SECONDS", "600"))
MAX_START_DELAY = int(os.environ.get("CHAOS_MAX_START_DELAY_SECONDS", "0"))
FORCED_SCENARIO = os.environ.get("CHAOS_SCENARIO", "")  # empty = pick at random

BROKEN_IMAGE = "homelab-api:does-not-exist"


def emit(event: str, **fields) -> None:
    """Print one structured log line (the ground truth)."""
    record = {"ts": datetime.now(UTC).isoformat(), "event": event, **fields}
    print(json.dumps(record), flush=True)


class Scenario:
    name = ""
    target = ""
    expected_alerts: list[str] = []
    self_healing = False  # True: Kubernetes fixes it alone, nothing to revert

    def __init__(self, apps: client.AppsV1Api, core: client.CoreV1Api):
        self.apps = apps
        self.core = core

    def inject(self) -> None:
        raise NotImplementedError

    def revert(self) -> None:
        """Must be idempotent: safe to run even if someone already fixed it."""


class KillApiPod(Scenario):
    name = "kill-api-pod"
    target = "pod/api-*"
    self_healing = True

    def inject(self) -> None:
        pods = self.core.list_namespaced_pod(NAMESPACE, label_selector="app=api").items
        if not pods:
            raise RuntimeError("no api pods to kill")
        victim = random.choice(pods).metadata.name
        self.target = f"pod/{victim}"
        self.core.delete_namespaced_pod(victim, NAMESPACE)


class ScaleToZero(Scenario):
    kind = ""  # "deployment" or "statefulset"
    resource = ""

    def _read(self):
        if self.kind == "deployment":
            return self.apps.read_namespaced_deployment_scale(self.resource, NAMESPACE)
        return self.apps.read_namespaced_stateful_set_scale(self.resource, NAMESPACE)

    def _scale(self, replicas: int) -> None:
        body = {"spec": {"replicas": replicas}}
        if self.kind == "deployment":
            patch = self.apps.patch_namespaced_deployment_scale
        else:
            patch = self.apps.patch_namespaced_stateful_set_scale
        patch(self.resource, NAMESPACE, body)

    def inject(self) -> None:
        self.original_replicas = self._read().spec.replicas or 1
        self._scale(0)

    def revert(self) -> None:
        self._scale(self.original_replicas)


class RedisDown(ScaleToZero):
    name = "redis-down"
    target = "deployment/redis"
    kind, resource = "deployment", "redis"
    expected_alerts = ["ApiCacheDegraded"]


class PostgresDown(ScaleToZero):
    name = "postgres-down"
    target = "statefulset/postgres"
    kind, resource = "statefulset", "postgres"
    expected_alerts = ["PostgresNotReady", "ApiNoReadyPods"]


class BadImage(Scenario):
    name = "bad-image"
    target = "deployment/api"
    expected_alerts = ["PodImagePullFailing"]

    def _set_image(self, image: str) -> None:
        body = {"spec": {"template": {"spec": {"containers": [
            {"name": "api", "image": image}
        ]}}}}
        self.apps.patch_namespaced_deployment("api", NAMESPACE, body)

    def _current_image(self) -> str:
        deployment = self.apps.read_namespaced_deployment("api", NAMESPACE)
        return deployment.spec.template.spec.containers[0].image

    def inject(self) -> None:
        self.original_image = self._current_image()
        self._set_image(BROKEN_IMAGE)

    def revert(self) -> None:
        # Only undo our own change: if someone deployed a new version meanwhile,
        # restoring the old image would roll it back.
        if self._current_image() == BROKEN_IMAGE:
            self._set_image(self.original_image)


SCENARIOS = [KillApiPod, RedisDown, PostgresDown, BadImage]


def _terminate(signum, _frame):
    # Turn SIGTERM (pod deleted, job deadline) into an exception so that the
    # `finally` block still reverts the failure.
    raise SystemExit(f"terminated by signal {signum}")


def main() -> int:
    signal.signal(signal.SIGTERM, _terminate)
    config.load_incluster_config()
    apps, core = client.AppsV1Api(), client.CoreV1Api()

    by_name = {s.name: s for s in SCENARIOS}
    if FORCED_SCENARIO:
        scenario_cls = by_name[FORCED_SCENARIO]
    else:
        scenario_cls = random.choice(SCENARIOS)
    scenario = scenario_cls(apps, core)

    delay = random.randint(0, MAX_START_DELAY)
    emit("chaos_scheduled", scenario=scenario.name, start_delay_s=delay)
    time.sleep(delay)

    scenario.inject()
    emit(
        "chaos_injected",
        scenario=scenario.name,
        namespace=NAMESPACE,
        target=scenario.target,
        duration_s=0 if scenario.self_healing else DURATION,
        expected_alerts=scenario.expected_alerts,
    )
    if scenario.self_healing:
        emit("chaos_reverted", scenario=scenario.name, by="kubernetes")
        return 0

    try:
        time.sleep(DURATION)
    finally:
        scenario.revert()
        emit("chaos_reverted", scenario=scenario.name, by="injector")
    return 0


if __name__ == "__main__":
    sys.exit(main())
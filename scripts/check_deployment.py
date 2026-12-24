"""Check the three Argo CD applications against their live main branches, read-only."""

import json
import os
import subprocess
import sys
from datetime import UTC, datetime

PROJECT_1 = "https://github.com/mohammadomari2005-dev/MLOps-project-1.git"
PROJECT_2 = "https://github.com/Ranee60m/MLOps_Project.git"
APPLICATIONS = {
    "churn-api": (PROJECT_1, "k8s", "default"),
    "mos-assistant": (PROJECT_2, "k8s", "mos"),
    "mos-monitoring": (PROJECT_2, "observability", "mos"),
}


def command(*args):
    return subprocess.run(
        args,
        capture_output=True,
        check=True,
        text=True,
        timeout=30,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
    ).stdout


def main_revision(repo):
    output = command("git", "ls-remote", "--exit-code", repo, "refs/heads/main")
    return output.split()[0]


def check_application(app, repo, path, namespace, revision):
    spec = app.get("spec", {})
    source = spec.get("source", {})
    status = app.get("status", {})
    sync = status.get("sync", {})
    observed = {
        "repository": source.get("repoURL", "").removesuffix(".git"),
        "path": source.get("path"),
        "namespace": spec.get("destination", {}).get("namespace"),
        "branch": source.get("targetRevision"),
        "sync": sync.get("status"),
        "health": status.get("health", {}).get("status"),
        "revision": sync.get("revision"),
    }
    expected = {
        "repository": repo.removesuffix(".git"),
        "path": path,
        "namespace": namespace,
        "branch": "main",
        "sync": "Synced",
        "health": "Healthy",
        "revision": revision,
    }
    return observed, [key for key in expected if observed[key] != expected[key]]


def main():
    print(f"minikube | {datetime.now(UTC).isoformat(timespec='seconds')}")
    revisions = {}
    failed = False
    for name, (repo, path, namespace) in APPLICATIONS.items():
        try:
            raw = command(
                "kubectl",
                "--context",
                "minikube",
                "-n",
                "argocd",
                "get",
                "applications.argoproj.io",
                name,
                "-o",
                "json",
            )
            if repo not in revisions:
                revisions[repo] = main_revision(repo)
            data, errors = check_application(json.loads(raw), repo, path, namespace, revisions[repo])
        except (OSError, subprocess.SubprocessError, ValueError, IndexError) as exc:
            print(f"{name} | UNVERIFIED | {exc}", file=sys.stderr)
            failed = True
            continue

        print(f"{name} | {data['branch']} | {data['sync']} | {data['health']} | {data['revision']}")
        if errors:
            print(f"  Mismatch in {', '.join(errors)}. Expected main at {revisions[repo]}.")
            failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())

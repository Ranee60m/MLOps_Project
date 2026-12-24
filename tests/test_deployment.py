import json
import subprocess

import pytest

from scripts import check_deployment as check


def fake_app(name):
    repo, path, namespace = check.APPLICATIONS[name]
    return {
        "spec": {
            "source": {"repoURL": repo, "targetRevision": "main", "path": path},
            "destination": {"namespace": namespace},
        },
        "status": {
            "sync": {"status": "Synced", "revision": "a" * 40 if repo == check.PROJECT_1 else "b" * 40},
            "health": {"status": "Healthy"},
        },
    }


@pytest.mark.parametrize(
    "field,value",
    [
        ("targetRevision", "feat/mohammad-serving-gitops"),
        ("path", "observability"),
        ("repoURL", check.PROJECT_1),
        ("namespace", "default"),
        ("revision", "f" * 40),
        ("sync", "OutOfSync"),
        ("health", "Progressing"),
        ("health", "Degraded"),
        ("health", None),
    ],
)
def test_wrong_target_or_incomplete_sync_fails(field, value):
    app = fake_app("mos-assistant")
    if field == "namespace":
        app["spec"]["destination"]["namespace"] = value
    elif field == "revision":
        app["status"]["sync"]["revision"] = value
    elif field in ("sync", "health"):
        app["status"][field]["status"] = value
    else:
        app["spec"]["source"][field] = value
    _, issues = check.check_application(app, *check.APPLICATIONS["mos-assistant"], "b" * 40)
    assert issues


def test_all_apps_use_their_own_main(monkeypatch):
    seen = []

    def read(*args):
        if args[0] == "git":
            assert args[1:3] == ("ls-remote", "--exit-code") and args[-1] == "refs/heads/main"
            return ("a" if args[3] == check.PROJECT_1 else "b") * 40 + "\trefs/heads/main\n"
        assert args[:7] == (
            "kubectl",
            "--context",
            "minikube",
            "-n",
            "argocd",
            "get",
            "applications.argoproj.io",
        )
        seen.append(args[7])
        return json.dumps(fake_app(args[7]))

    monkeypatch.setattr(check, "command", read)
    assert check.main() == 0
    assert seen == ["churn-api", "mos-assistant", "mos-monitoring"]


def test_inaccessible_cluster_does_not_pass(monkeypatch, capsys):
    def unavailable(*args):
        raise subprocess.CalledProcessError(1, args)

    monkeypatch.setattr(check, "command", unavailable)
    assert check.main() == 1
    assert capsys.readouterr().err.count("UNVERIFIED") == 3

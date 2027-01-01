"""The default, release gate and both Kubernetes pods must use the Lab 6 CPU model."""

from pathlib import Path

import yaml

from agent.pipeline import Settings

ROOT = Path(__file__).resolve().parents[1]


def test_release_model(monkeypatch):
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)
    expected = Settings.from_env().model
    assert expected == "qwen2.5:3b"

    workflow = yaml.safe_load((ROOT / ".github/workflows/evaluate.yml").read_text(encoding="utf-8"))
    assert workflow["jobs"]["golden-gate"]["env"]["OLLAMA_MODEL"] == expected

    objects = {
        (obj["kind"], obj["metadata"]["name"]): obj
        for path in (ROOT / "k8s").glob("*.yaml")
        for obj in yaml.safe_load_all(path.read_text(encoding="utf-8"))
    }

    def model_ref(deployment, variable):
        template = objects["Deployment", deployment]["spec"]["template"]
        env = template["spec"]["containers"][0]["env"]
        (entry,) = [item for item in env if item["name"] == variable]
        return entry["valueFrom"]["configMapKeyRef"]

    ref = model_ref("ollama", "MODEL_TAG")
    assert ref == model_ref("mos-agent", "OLLAMA_MODEL")
    config = objects["ConfigMap", ref["name"]]
    assert config["immutable"] is True
    assert config["data"][ref["key"]] == expected

    agent = objects["Deployment", "mos-agent"]["spec"]
    assert agent["strategy"]["type"] == "Recreate"
    image = agent["template"]["spec"]["containers"][0]["image"]
    assert image.startswith("ghcr.io/ranee60m/mlops_project:")
    assert len(image.partition("@sha256:")[2]) == 64


def test_explicit_model_override_for_comparisons(monkeypatch):
    monkeypatch.setenv("OLLAMA_MODEL", "candidate:local")
    assert Settings.from_env().model == "candidate:local"

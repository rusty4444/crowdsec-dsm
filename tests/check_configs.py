#!/usr/bin/env python3
"""Sanity checks for the configs in this repo. Run: python3 tests/check_configs.py"""
import pathlib
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
failures = []


def check(cond, msg):
    if not cond:
        failures.append(msg)


def load_all(rel):
    return [d for d in yaml.safe_load_all((ROOT / rel).read_text()) if d is not None]


# Every YAML file must parse.
for path in sorted(ROOT.rglob("*.y*ml")):
    if ".git" in path.parts:
        continue
    try:
        list(yaml.safe_load_all(path.read_text()))
    except yaml.YAMLError as exc:
        failures.append(f"{path.relative_to(ROOT)} does not parse: {exc}")

# Profiles: every profile bans with an escalating duration and stops after a match.
profiles = load_all("crowdsec-engine/config/profiles.yaml")
check(len(profiles) == 2, "profiles.yaml should hold the Ip and Range profiles")
for prof in profiles:
    name = prof.get("name")
    check(prof.get("on_success") == "break", f"{name}: on_success should be break")
    check("GetDecisionsCount" in str(prof.get("duration_expr", "")), f"{name}: duration_expr should escalate")
    check(any(d.get("type") == "ban" for d in prof.get("decisions", [])), f"{name}: should ban")

# Bouncer: the DSM 6 kernel workarounds the README relies on.
bouncer = load_all("crowdsec-firewall-bouncer/crowdsec-firewall-bouncer.yaml")[0]
check(bouncer.get("mode") == "iptables", "bouncer mode should be iptables")
check(bouncer.get("ipset_type") == "hash:ip", "bouncer ipset_type should be hash:ip")
check(bouncer.get("iptables_add_rule_comments") is False, "bouncer rule comments should be off")
check({"INPUT", "DOCKER-USER"} <= set(bouncer.get("iptables_chains", [])), "bouncer should cover INPUT and DOCKER-USER")

dockerfile = (ROOT / "crowdsec-firewall-bouncer/Dockerfile").read_text()
check("iptables-legacy" in dockerfile and "ipset" in dockerfile, "Dockerfile should install ipset and force iptables-legacy")

# Engine: log acquisition must point at the mounted Nginx log directory.
compose = load_all("crowdsec-engine/docker-compose.yml")[0]
volumes = compose["services"]["crowdsec"]["volumes"]
check(any(v.startswith("/var/log/nginx:/var/log/nginx") for v in volumes), "compose should mount /var/log/nginx")
acquis = load_all("crowdsec-engine/acquis.d/nginx.yaml")[0]
check(all(f.startswith("/var/log/nginx/") for f in acquis["filenames"]), "acquisition paths should be under /var/log/nginx")

# Matrix: the template must not send the bearer token over plain http.
matrix = load_all("crowdsec-engine/config/notifications/matrix.yaml")[0]
check(matrix.get("url", "").startswith("https://"), "Matrix notification url should use https")

# README: the escalating-ban profile is only used if it gets copied into place.
readme = (ROOT / "README.md").read_text()
check("/volumeX/docker/crowdsec/config/profiles.yaml" in readme, "README should say where to copy profiles.yaml")

if failures:
    print("\n".join(f"FAIL: {f}" for f in failures))
    sys.exit(1)
print("all config checks passed")

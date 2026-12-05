#!/usr/bin/env python3
"""Build two mihomo rule providers from three upstream blocklists."""

import http.client
import ipaddress
import re
import tempfile
import time
import urllib.request
from collections import defaultdict
from pathlib import Path


SOURCES = {
    "SukkaReject": "https://raw.githubusercontent.com/SukkaLab/ruleset.skk.moe/master/Clash/domainset/reject.txt",
    "BanAD": "https://raw.githubusercontent.com/ACL4SSR/ACL4SSR/master/Clash/BanAD.list",
    "BanProgramAD": "https://raw.githubusercontent.com/ACL4SSR/ACL4SSR/master/Clash/BanProgramAD.list",
}
DOMAIN = re.compile(r"[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9_-]+)*", re.ASCII)


def read_rules(name, source):
    count = 0
    for line_number, raw in enumerate(source.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        try:
            if name == "SukkaReject":
                kind = "DOMAIN-SUFFIX" if line.startswith("+.") else "DOMAIN"
                fields = [kind, line.removeprefix("+.")]
            else:
                fields = [field.strip() for field in line.split(",")]
            kind, value, *options = fields
            if kind in ("DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD"):
                if options or not DOMAIN.fullmatch(value):
                    raise ValueError("unsupported domain or keyword syntax")
                yield kind, value.lower(), False
            elif kind in ("IP-CIDR", "IP-CIDR6"):
                if options not in ([], ["no-resolve"]):
                    raise ValueError("unsupported IP rule option")
                network = ipaddress.ip_network(value)
                if network.version != (6 if kind == "IP-CIDR6" else 4):
                    raise ValueError("wrong IP address family")
                yield kind, network, bool(options)
            else:
                raise ValueError("unsupported rule type")
        except ValueError as exc:
            raise ValueError(f"{name}:{line_number}: {exc}: {line[:160]}") from exc
        count += 1
    if not count:
        raise ValueError(f"{name}: empty rule source")
    if name == "SukkaReject":
        size = re.search(r"^# Size: (\d+)\s*$", source, re.MULTILINE)
        if size and count != int(size[1]):
            raise ValueError(f"{name}: declared {size[1]} rules, read {count}")


def merge(sources: dict[str, str]) -> tuple[str, str]:
    if sources.keys() != SOURCES.keys():
        raise ValueError("expected SukkaReject, BanAD and BanProgramAD")
    domains = {"DOMAIN": set(), "DOMAIN-SUFFIX": set()}
    keywords = set()
    networks = defaultdict(set)
    for name in SOURCES:
        for kind, value, no_resolve in read_rules(name, sources[name]):
            if kind in domains:
                domains[kind].add(value)
            elif kind == "DOMAIN-KEYWORD":
                keywords.add(value)
            else:
                networks[(kind, no_resolve)].add(value)

    keywords = {word for word in keywords
                if not any(other != word and other in word for other in keywords)}
    suffixes = domains["DOMAIN-SUFFIX"]
    domain_lines = []
    for kind, values in domains.items():
        for host in values:
            if any(word in host for word in keywords):
                continue
            labels = host.split(".")
            if any(".".join(labels[i:]) in suffixes for i in range(1, len(labels))):
                continue
            if kind == "DOMAIN-SUFFIX":
                domain_lines.append("+." + host)
            elif host not in suffixes:
                domain_lines.append(host)

    classical = ["DOMAIN-KEYWORD," + word for word in sorted(keywords)]
    for (kind, no_resolve), blocks in sorted(networks.items()):
        for block in ipaddress.collapse_addresses(blocks):
            options = ",no-resolve" if no_resolve else ""
            classical.append(f"{kind},{block}{options}")

    header = [
        "# Sukka Ruleset by Sukka (AGPL-3.0); ACL4SSR BanAD and BanProgramAD (CC BY-SA 4.0).",
        "# Merged, normalized and deduplicated by https://github.com/wuuduf/mihomo-adblock-merged",
        "# Upstream sources:",
    ]
    header.extend(f"# {name}: {url}" for name, url in SOURCES.items())
    upstream_header = []
    for line in sources["SukkaReject"].splitlines():
        if line.startswith(("# Last Updated:", "# Size:", "# $content-hash-")):
            continue
        if line.startswith("#"):
            upstream_header.append(line)
        elif line.strip():
            break
    domain_header = header.copy()
    if upstream_header:
        domain_header.extend(["# Upstream SukkaReject attribution:", *upstream_header])
    return ("\n".join(domain_header + sorted(domain_lines)) + "\n",
            "\n".join(header + classical) + "\n")


def download(name, url):
    for attempt in range(3):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "mihomo-adblock-merged"})
            with urllib.request.urlopen(request, timeout=30) as response:
                data = response.read()
                length = response.headers.get("Content-Length")
                if length is not None and len(data) != int(length):
                    raise OSError(f"{name}: incomplete download")
            source = data.decode("utf-8-sig")
            if name == "SukkaReject" and not source.rstrip().endswith("################## EOF ##################"):
                raise ValueError(f"{name}: missing upstream end marker")
            return source
        except (OSError, http.client.HTTPException) as exc:
            if attempt == 2:
                raise RuntimeError(f"{name}: download failed") from exc
            time.sleep(2 ** attempt)


def write_outputs(directory: Path, domains: str, other: str):
    directory.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=directory) as temporary:
        stage = Path(temporary)
        for name, content in (("domains.txt", domains), ("other.list", other)):
            (stage / name).write_bytes(content.encode("utf-8"))
        for name in ("domains.txt", "other.list"):
            (stage / name).replace(directory / name)


def refresh(directory: Path, fetch=None):
    fetch = download if fetch is None else fetch
    sources = {name: fetch(name, url) for name, url in SOURCES.items()}
    write_outputs(directory, *merge(sources))


if __name__ == "__main__":
    refresh(Path(__file__).resolve().parent / "rules")

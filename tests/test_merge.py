from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import build


SOURCES = {
    "SukkaReject": "exact.example\n+.suffix.example\n",
    "BanAD": "DOMAIN,exact.example\nDOMAIN-SUFFIX,second.example\nDOMAIN-KEYWORD,ad-token\n",
    "BanProgramAD": "DOMAIN-SUFFIX,suffix.example\nIP-CIDR,192.0.2.0/24,no-resolve\n",
}


def entries(text):
    return [line for line in text.splitlines() if line and not line.startswith("#")]


class MergeTests(unittest.TestCase):
    def test_domain_scope_deduplication_and_classical_rules(self):
        domains, other = build.merge(SOURCES)
        self.assertCountEqual(entries(domains), ["exact.example", "+.suffix.example", "+.second.example"])
        self.assertCountEqual(entries(other), ["DOMAIN-KEYWORD,ad-token", "IP-CIDR,192.0.2.0/24,no-resolve"])

    def test_covered_entries_are_removed_without_widening_ip_resolution(self):
        domains, other = build.merge({
            "SukkaReject": "child.block.example\n+.block.example\n+.keepblock.example\n",
            "BanAD": "DOMAIN-SUFFIX,inner.block.example\nDOMAIN-KEYWORD,ad-tag\nDOMAIN-KEYWORD,ad-tags\n",
            "BanProgramAD": "\n".join([
                "DOMAIN,sub.ad-tag.example",
                "IP-CIDR,192.0.2.0/25,no-resolve",
                "IP-CIDR,192.0.2.128/25,no-resolve",
                "IP-CIDR,192.0.2.7/32",
                "IP-CIDR6,2001:db8::/32,no-resolve",
            ]),
        })
        self.assertCountEqual(entries(domains), ["+.block.example", "+.keepblock.example"])
        self.assertCountEqual(entries(other), [
            "DOMAIN-KEYWORD,ad-tag",
            "IP-CIDR,192.0.2.0/24,no-resolve",
            "IP-CIDR,192.0.2.7/32",
            "IP-CIDR6,2001:db8::/32,no-resolve",
        ])

    def test_invalid_sources_are_rejected(self):
        cases = [
            ("BanAD", "DOMAIN,valid.example\nUNKNOWN,unsupported\n"),
            ("BanProgramAD", "# download contained no rules\n"),
            ("SukkaReject", "# Size: 2\nonly-one.example\n"),
        ]
        for name, payload in cases:
            with self.subTest(name=name), self.assertRaises(ValueError):
                build.merge({**SOURCES, name: payload})

    def test_failed_refresh_preserves_last_published_files(self):
        with TemporaryDirectory() as temporary:
            directory = Path(temporary)
            build.refresh(directory, fetch=lambda name, url: SOURCES[name])
            files = [directory / "domains.txt", directory / "other.list"]
            previous = [file.read_bytes() for file in files]

            def unavailable(name, url):
                if name == "BanProgramAD":
                    raise OSError("upstream unavailable")
                return SOURCES[name].replace("example", "changed")

            with self.assertRaises(OSError):
                build.refresh(directory, fetch=unavailable)
            self.assertEqual([file.read_bytes() for file in files], previous)


if __name__ == "__main__":
    unittest.main()

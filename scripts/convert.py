#!/usr/bin/env python3
"""Build gfw-domain outputs from the gfwlist upstream list.

Outputs:
  gfwlist-domains.txt     one domain per line, blocked + whitelisted, sorted
  gfwlist.dnsmasq.conf    dnsmasq rules: address=/domain/IP for blocked domains,
                          server=/domain/# for whitelisted domains
"""
import argparse
import base64
import binascii
import re
import urllib.request

UPSTREAM_URL = "https://raw.githubusercontent.com/gfwlist/gfwlist/master/list.txt"
LABEL_RE = re.compile(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?")
IPV4_RE = re.compile(r"\d+(?:\.\d+){3}")


def fetch(source: str) -> bytes:
    if source.startswith(("http://", "https://")):
        req = urllib.request.Request(source, headers={"User-Agent": "gfw-domain-builder"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.read()
    with open(source, "rb") as f:
        return f.read()


def decode_list(raw: bytes) -> str:
    raw = raw.strip()
    if raw.startswith(b"[AutoProxy"):
        return raw.decode("utf-8-sig")
    compact = re.sub(rb"\s+", b"", raw)
    try:
        return base64.b64decode(compact, validate=True).decode("utf-8-sig")
    except (binascii.Error, ValueError, UnicodeDecodeError):
        return raw.decode("utf-8-sig")


def extract_host(line: str):
    """Return (negated, host), or (None, skip_reason), or None for non-rules."""
    line = line.strip()
    if not line or line[0] in "![#":
        return None
    negated = line.startswith("@@")
    rule = line[2:] if negated else line
    if rule.startswith("/"):
        return None, "regex rule"
    if rule.startswith("||"):
        host = re.split(r"[/^$|]", rule[2:], maxsplit=1)[0]
    elif rule.startswith("|"):
        m = re.match(r"^\|(?:https?://)?([^/^$|]+)", rule)
        if not m:
            return None, "URL without host"
        host = m.group(1)
    else:
        host = re.split(r"[/^$|]", rule, maxsplit=1)[0]

    host = host.lower().rstrip(".")
    if host.startswith("."):
        host = host[1:]
    if host.startswith("*."):
        host = host[2:]
    if "*" in host:
        return None, "wildcard inside a host label"
    if IPV4_RE.fullmatch(host):
        return None, "IP address, not a domain"
    labels = host.split(".")
    if len(host) > 253 or not all(LABEL_RE.fullmatch(l) for l in labels):
        return None, "invalid host name"
    return negated, host


def parse(raw: bytes):
    blocked, allowed, skipped = [], [], []
    for raw_line in decode_list(raw).splitlines():
        parsed = extract_host(raw_line)
        if parsed is None:
            continue
        negated, value = parsed
        if negated is None:
            skipped.append((raw_line.strip(), value))
            continue
        (allowed if negated else blocked).append(value)

    allowed_set = set(allowed)
    blocked = [h for h in dict.fromkeys(blocked) if h not in allowed_set]
    allowed = list(dict.fromkeys(allowed))
    return blocked, allowed, skipped


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("source", nargs="?", default=UPSTREAM_URL,
                    help=f"upstream URL or local file (default: {UPSTREAM_URL})")
    ap.add_argument("--domains", default="gfwlist-domains.txt",
                    help="domain list output path")
    ap.add_argument("--dnsmasq", default="gfwlist.dnsmasq.conf",
                    help="dnsmasq config output path")
    ap.add_argument("--ip", default="127.0.0.1",
                    help="answer IP for blocked domains (default: 127.0.0.1)")
    args = ap.parse_args()

    blocked, allowed, skipped = parse(fetch(args.source))
    if not blocked:
        raise SystemExit("no blocked domains parsed; refusing to write outputs")

    domains = sorted(set(blocked) | set(allowed))
    with open(args.domains, "w", encoding="ascii", newline="\n") as f:
        f.write("\n".join(domains) + "\n")

    total = len(blocked) + len(allowed) + len(skipped)
    lines = [
        "# Generated from gfwlist by convert.py",
        f"# Total rules processed: {total}",
        f"# blocked -> {args.ip}: {len(blocked)}",
        f"# whitelisted -> normal upstream: {len(allowed)}",
        f"# skipped (not expressible in dnsmasq): {len(skipped)}",
        "",
    ]
    lines += [f"address=/{h}/{args.ip}" for h in blocked]
    lines.append("")
    lines.append("# whitelist: more specific than blocked parents, so these resolve normally")
    lines += [f"server=/{h}/#" for h in allowed]
    with open(args.dnsmasq, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")

    print(f"domains: {len(domains)} -> {args.domains}")
    print(f"dnsmasq: {len(blocked)} blocked, {len(allowed)} whitelisted, "
          f"{len(skipped)} skipped -> {args.dnsmasq}")
    for line, reason in skipped:
        print(f"  skipped ({reason}): {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

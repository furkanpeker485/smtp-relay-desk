"""Paste the client's answers (the Fiverr / Upwork requirements page) → the order's fields. Best effort: each answer is
matched to its question by keywords, then values are pulled out (IPv4, domains, volumes, yes/no). You check the form."""
import re

IPV4 = re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b")
DOMAIN = re.compile(r"\b(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}\b", re.I)
NUM = re.compile(r"\d[\d,.]*\s*k?\b", re.I)

# (field, keywords in the question)
QUESTIONS = [
    ("provider", ("who hosts", "vps provider", "where is your server hosted", "hosting provider")),
    ("port25_answer", ("port 25",)),
    ("rdns_answer", ("reverse dns", "ptr")),
    ("use_case", ("what will this server send",)),
    ("list_source", ("recipient addresses come from", "opt-in")),
    ("volumes", ("daily volume",)),
    ("owns_domain", ("who owns the sending domain",)),
    ("history", ("sent bulk mail before",)),
    ("server", ("server access", "server ip", "ssh access")),
    ("zone", ("relay domain", "domain on cloudflare")),
    ("domains", ("which domains will send", "sending domains", "domains will send mail")),
]


def _num(s: str) -> str:
    s = s.lower().replace(",", "").strip()
    mult = 1000 if s.endswith("k") else 1
    s = s.rstrip("k").strip()
    try:
        return str(int(float(s) * mult))
    except ValueError:
        return ""


def _yes_no(a: str) -> str:
    a = a.lower()
    if re.search(r"\b(don'?t know|not sure|check for me|unsure)\b", a):
        return "unknown"
    if re.search(r"\b(no|not|blocked|closed)\b", a):
        return "no"
    if re.search(r"\b(yes|open|allowed|permitted)\b", a):
        return "yes"
    return "unknown"


def split(text: str):
    """[(question, answer)]: a line that matches a known question starts a block; the following lines are its answer."""
    blocks, cur_q, cur_a = [], None, []
    for line in text.splitlines():
        low = line.lower()
        hit = next((f for f, keys in QUESTIONS if any(k in low for k in keys)), None)
        if hit and (line.rstrip().endswith("?") or len(line) > 40 or cur_q is None):
            if cur_q:
                blocks.append((cur_q, "\n".join(cur_a).strip()))
            cur_q, cur_a = line.strip(), []  # Fiverr and Upwork show each answer on its own lines
        elif cur_q is not None:
            cur_a.append(line)
    if cur_q:
        blocks.append((cur_q, "\n".join(cur_a).strip()))
    return blocks


def parse(text: str) -> dict:
    out = {}
    for q, a in split(text):
        low = q.lower()
        field = next((f for f, keys in QUESTIONS if any(k in low for k in keys)), None)
        if not a or not field:
            continue
        if field in ("port25_answer",):
            out[field] = _yes_no(a)
        elif field == "rdns_answer":
            yn = _yes_no(a)
            out[field] = "ticket" if "ticket" in a.lower() else ("panel" if yn == "yes" else "unknown")
        elif field == "owns_domain":
            out[field] = "no" if re.search(r"\b(client|customer|third|not (us|ours|we))\b", a.lower()) else "yes"
        elif field == "volumes":
            nums = [_num(n) for n in NUM.findall(a)]
            nums = [n for n in nums if n]
            for key, n in zip(("volume_w1", "volume_w4", "volume_m3"), nums):
                out[key] = n
        elif field == "server":
            ip = IPV4.search(a)
            if ip:
                out["server_ip"] = ip.group(0)
            u = re.search(r"\b(root|ubuntu|admin|debian)\b|user(?:name)?\s*[:=]?\s*([a-z_][a-z0-9_-]{1,31})", a, re.I)
            if u:
                out["ssh_user"] = (u.group(1) or u.group(2)).lower()
        elif field == "zone":
            d = DOMAIN.search(a)
            if d:
                out["zone"] = d.group(0).lower().removeprefix("smtp.")
        elif field == "domains":
            ds = [d.lower() for d in DOMAIN.findall(a) if not d.lower().startswith("smtp.")]
            if ds:
                out["domains"] = ", ".join(dict.fromkeys(ds))
        else:
            out[field] = a.strip()
    return out

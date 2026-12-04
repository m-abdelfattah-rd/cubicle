"""HTTP health reasons, no credentials. Only verified HTTP 200 content is live.

States:
- ok=True: HTTP 200 reached (content served). For Access-gated hosts this is NOT
  claimed, because the gate redirects before content.
- auth_required=True: reachable, but the host redirects to Cloudflare Access
  (302 -> cloudflareaccess.com). Reachable != content verified, and it is not a
  DNS failure either.
- failure_kind: dns | timeout | connection | http, with reason.
"""
import socket, urllib.error, urllib.request


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def check(name, url, opener=_opener.open):
    out = {"name": name, "url": url, "ok": False, "status": None,
           "auth_required": False, "failure_kind": None, "reason": None}
    try:
        with opener(urllib.request.Request(url, headers={"User-Agent": "layers-ops"}), timeout=20) as r:
            out["status"] = r.status
            out["ok"] = r.status == 200
            if not out["ok"]:
                out.update(failure_kind="http", reason="HTTP %s" % r.status)
    except urllib.error.HTTPError as e:
        loc = e.headers.get("Location", "") if e.headers else ""
        if e.code in (301, 302, 303, 307, 308) and "cloudflareaccess.com" in loc:
            out.update(status=e.code, auth_required=True,
                       reason="reachable; Cloudflare Access login required (content not verified)")
        else:
            out.update(status=e.code, failure_kind="http", reason="HTTP %s" % e.code)
    except urllib.error.URLError as e:
        kind = "dns" if isinstance(e.reason, socket.gaierror) else "timeout" if isinstance(e.reason, (TimeoutError, socket.timeout)) else "connection"
        out.update(failure_kind=kind, reason=type(e.reason).__name__)
    except (TimeoutError, socket.timeout):
        out.update(failure_kind="timeout", reason="timeout")
    except OSError as e:
        out.update(failure_kind="connection", reason=type(e).__name__)
    return out

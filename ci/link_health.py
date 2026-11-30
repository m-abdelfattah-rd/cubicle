"""HTTP health reasons, no credentials. Only HTTP 200 is live."""
import socket, urllib.error, urllib.request

def check(name, url, opener=urllib.request.urlopen):
    out={"name":name,"url":url,"ok":False,"status":None,"failure_kind":None,"reason":None}
    try:
        with opener(urllib.request.Request(url,headers={"User-Agent":"layers-ops"}),timeout=20) as r:
            out["status"]=r.status;out["ok"]=r.status==200
            if not out["ok"]:out.update(failure_kind="http",reason="HTTP %s"%r.status)
    except urllib.error.HTTPError as e:out.update(status=e.code,failure_kind="http",reason="HTTP %s"%e.code)
    except urllib.error.URLError as e:
        kind="dns" if isinstance(e.reason,socket.gaierror) else "timeout" if isinstance(e.reason,(TimeoutError,socket.timeout)) else "connection"
        out.update(failure_kind=kind,reason=type(e.reason).__name__)
    except (TimeoutError,socket.timeout):out.update(failure_kind="timeout",reason="timeout")
    except OSError as e:out.update(failure_kind="connection",reason=type(e).__name__)
    return out

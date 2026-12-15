import json
import os
import secrets
import subprocess
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.responses import HTMLResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

APP_USER = os.environ.get("WNM_USER", "admin")
APP_PASSWORD = os.environ.get("WNM_PASSWORD", "")
HELPER = "/usr/local/sbin/wnm-apply"
security = HTTPBasic()
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
app = FastAPI(title="Web Network Manager", docs_url=None, redoc_url=None)


class ForwardingRequest(BaseModel):
    ipv4: int = Field(ge=0, le=1)
    ipv6: int = Field(ge=0, le=1)


class FirewallRequest(BaseModel):
    action: str
    port: int = Field(ge=1, le=65535)
    protocol: str
    source: str = ""

class NatRequest(BaseModel):
    action: str
    chain: str
    target: str
    protocol: str = "all"
    source: str = ""
    destination: str = ""
    in_interface: str = ""
    out_interface: str = ""
    dport: int | None = Field(default=None, ge=1, le=65535)
    to_address: str = ""
    to_port: int | None = Field(default=None, ge=1, le=65535)


class ForwardRuleRequest(BaseModel):
    action: str
    protocol: str = "all"
    source: str = ""
    destination: str = ""
    in_interface: str = ""
    out_interface: str = ""
    dport: int | None = Field(default=None, ge=1, le=65535)
    managed: bool = False

def authenticate(credentials: HTTPBasicCredentials = Depends(security)):
    user_ok = secrets.compare_digest(credentials.username, APP_USER)
    pass_ok = bool(APP_PASSWORD) and secrets.compare_digest(credentials.password, APP_PASSWORD)
    if not (user_ok and pass_ok):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Username atau password salah", headers={"WWW-Authenticate": "Basic"})
    return credentials.username


def run_readonly(args: list[str], timeout: int = 5) -> dict[str, Any]:
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False)
        return {"ok": p.returncode == 0, "output": p.stdout.strip(), "error": p.stderr.strip()}
    except Exception as exc:
        return {"ok": False, "output": "", "error": str(exc)}


def parse_json_command(args: list[str]):
    result = run_readonly(args)
    if not result["ok"]:
        return {"ok": False, "data": [], "error": result["error"]}
    try:
        return {"ok": True, "data": json.loads(result["output"] or "[]"), "error": ""}
    except json.JSONDecodeError:
        return {"ok": False, "data": [], "error": "Output JSON tidak valid"}


def require_same_origin(request: Request):
    origin = request.headers.get("origin")
    if not origin:
        raise HTTPException(status_code=403, detail="Origin wajib tersedia")
    if origin.rstrip("/") != str(request.base_url).rstrip("/"):
        raise HTTPException(status_code=403, detail="Permintaan lintas-origin ditolak")


def run_helper(payload: dict[str, Any]):
    try:
        p = subprocess.run(["/usr/bin/sudo", "-n", HELPER], input=json.dumps(payload), capture_output=True, text=True, timeout=30, check=False)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    try:
        result = json.loads(p.stdout or "{}")
    except json.JSONDecodeError:
        result = {"ok": False, "error": p.stderr.strip() or "Respons helper tidak valid"}
    if p.returncode or not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("error") or p.stderr.strip() or "Perubahan gagal")
    return result


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request, _: str = Depends(authenticate)):
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/api/status")
def status_api(_: str = Depends(authenticate)):
    addr = parse_json_command(["/usr/sbin/ip", "-j", "addr"])
    routes = parse_json_command(["/usr/sbin/ip", "-j", "route", "show", "table", "all"])
    links = parse_json_command(["/usr/sbin/ip", "-j", "-s", "link"])
    nat = run_readonly(["/usr/bin/sudo", "-n", "/usr/sbin/iptables-save", "-t", "nat"])
    ufw = run_readonly(["/usr/bin/sudo", "-n", "/usr/sbin/ufw", "status", "verbose"])
    forward = run_helper({"operation": "forward_list"})
    forwarding = {}
    for key in ("net.ipv4.ip_forward", "net.ipv6.conf.all.forwarding"):
        path = Path("/proc/sys") / key.replace(".", "/")
        try:
            forwarding[key] = path.read_text().strip()
        except OSError:
            forwarding[key] = "Tidak tersedia"
    vpn = {}
    for service in ("openfortivpn-diskominfo.service", "openfortivpn-rsba.service"):
        result = run_readonly(["/usr/bin/systemctl", "is-active", service])
        vpn[service] = result["output"] or "unknown"
    return {"hostname": os.uname().nodename, "interfaces": addr, "links": links, "routes": routes, "forwarding": forwarding, "nat": nat, "forward": forward, "ufw": ufw, "vpn": vpn}


@app.post("/api/forwarding")
def update_forwarding(data: ForwardingRequest, request: Request, _: str = Depends(authenticate)):
    require_same_origin(request)
    return run_helper({"operation": "forwarding", **data.model_dump()})


@app.post("/api/firewall")
def update_firewall(data: FirewallRequest, request: Request, _: str = Depends(authenticate)):
    require_same_origin(request)
    return run_helper({"operation": "firewall", **data.model_dump()})

@app.post("/api/nat")
def update_nat(data: NatRequest, request: Request, _: str = Depends(authenticate)):
    require_same_origin(request)
    return run_helper({"operation": "nat", **data.model_dump()})


@app.post("/api/forward-rule")
def update_forward_rule(data: ForwardRuleRequest, request: Request, _: str = Depends(authenticate)):
    require_same_origin(request)
    return run_helper({"operation": "forward_rule", **data.model_dump()})

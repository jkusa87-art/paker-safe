"""Experimental, explicit Google Drive encrypted snapshot transport.

No persistent tokens. No broad Drive scope. No automatic upload/deletion.
"""
import base64
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import tempfile
import time
from urllib import error, parse, request
import webbrowser

from vault import VaultError
from vault2 import ChunkVault, vault_type
from transfers import create_snapshot
from operations import checkpoint

SCOPE = "https://www.googleapis.com/auth/drive.file"
AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/drive/v3/files"
UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"
MARKER = {"pakerSafe": "snapshot-v1"}
FIELDS = "id,name,size,md5Checksum,sha256Checksum,appProperties,mimeType,createdTime,trashed"
BLOCK = 4 * 1024 * 1024
MAX_DOWNLOAD = 1 << 40
JSON_LIMIT = 2 * 1024 * 1024


class DriveError(Exception):
    """Public error codes only: never expose token, response body or auth URL."""


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def transport(method, url, headers=None, data=None):
    """Only direct HTTPS Google endpoints; never forward authorization on redirects."""
    u = parse.urlsplit(url)
    if u.scheme != "https" or u.hostname not in {"www.googleapis.com", "oauth2.googleapis.com"} or u.username or u.password or u.port not in (None,443):
        raise DriveError("drive_endpoint")
    req = request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        return request.build_opener(NoRedirect()).open(req, timeout=60)
    except error.HTTPError as e:
        if e.code == 308:
            return e
        e.close()
        raise DriveError("drive_auth" if e.code in (401,403) else "drive_failed") from None
    except (OSError,ValueError):
        raise DriveError("drive_failed") from None


def _json(response):
    with response:
        payload = response.read(JSON_LIMIT+1)
        if len(payload)>JSON_LIMIT:
            raise DriveError("drive_failed")
        try:
            obj=json.loads(payload)
        except (ValueError,TypeError):
            raise DriveError("drive_failed") from None
        if not isinstance(obj,dict):
            raise DriveError("drive_failed")
        return obj


def _url(root, **params):
    return root + "?" + parse.urlencode(params)


def _client_credentials(path):
    try:
        with open(path,"rb") as f:
            raw=f.read(65537)
        if len(raw)>65536:
            raise ValueError()
        cfg=json.loads(raw)["installed"]
        cid,secret=cfg["client_id"],cfg["client_secret"]
        if not isinstance(cid,str) or not cid.endswith(".apps.googleusercontent.com") or not isinstance(secret,str) or not secret:
            raise ValueError()
        return cid,secret
    except (OSError,ValueError,TypeError,KeyError):
        raise DriveError("drive_config") from None


def pkce():
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).rstrip(b"=").decode("ascii")
    return verifier,challenge


def callback_code(path, expected_state):
    parts=parse.urlsplit(path)
    if parts.path!="/" or parts.scheme or parts.netloc:
        return None
    params=parse.parse_qs(parts.query,keep_blank_values=True,max_num_fields=20)
    if len(params.get("state",[]))!=1 or not hmac.compare_digest(params["state"][0].encode("utf-8"),expected_state.encode("utf-8")):
        return None
    if "error" in params:
        return ""
    codes=params.get("code",[])
    return codes[0] if len(codes)==1 and codes[0] else None


def authorize(config, *, send=transport, launch=webbrowser.open):
    """Desktop OAuth code + PKCE, randomized loopback port, one session in memory."""
    client_id,client_secret=_client_credentials(config)
    verifier,challenge=pkce()
    state=secrets.token_urlsafe(32)
    result=[]
    class Callback(BaseHTTPRequestHandler):
        def log_message(self,*_):
            pass
        def do_GET(self):
            try:
                code=callback_code(self.path,state)
            except ValueError:
                code=None
            good=code is not None
            if good:
                result.append(code)
            self.send_response(200 if good else 400)
            self.send_header("Content-Type","text/plain; charset=utf-8")
            self.send_header("Cache-Control","no-store")
            self.send_header("Referrer-Policy","no-referrer")
            self.end_headers()
            self.wfile.write(b"Paker Safe: return to the application." if good else b"Invalid callback.")
    class LoopbackServer(HTTPServer):
        def get_request(self):
            sock,addr=super().get_request()
            sock.settimeout(3)
            return sock,addr
    with LoopbackServer(("127.0.0.1",0),Callback) as server:
        server.timeout=1
        redirect="http://127.0.0.1:"+str(server.server_port)+"/"
        url=_url(AUTH,client_id=client_id,redirect_uri=redirect,response_type="code",
                 scope=SCOPE,state=state,code_challenge=challenge,code_challenge_method="S256",
                 access_type="online",prompt="select_account")
        if not launch(url):
            raise DriveError("drive_auth")
        deadline=time.monotonic()+180
        while not result and time.monotonic()<deadline:
            server.handle_request()
        if not result or not result[0]:
            raise DriveError("drive_auth")
    data=parse.urlencode(dict(client_id=client_id,client_secret=client_secret,code=result[0],
                              code_verifier=verifier,redirect_uri=redirect,grant_type="authorization_code")).encode()
    obj=_json(send("POST",TOKEN,{"Content-Type":"application/x-www-form-urlencoded"},data))
    token=obj.get("access_token")
    if not isinstance(token,str) or not token or not isinstance(obj.get("token_type"),str) or obj["token_type"].lower()!="bearer":
        raise DriveError("drive_auth")
    if "scope" in obj and (not isinstance(obj["scope"],str) or set(obj["scope"].split())!={SCOPE}):
        raise DriveError("drive_auth")
    return DriveClient(token,send=send)


def _file_id(ident):
    if not isinstance(ident,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,256}",ident):
        raise DriveError("drive_failed")
    return ident


def _metadata(obj):
    if not isinstance(obj,dict):
        raise DriveError("drive_not_snapshot")
    props=obj.get("appProperties")
    if obj.get("trashed") or not isinstance(props,dict) or props.get("pakerSafe")!=MARKER["pakerSafe"] or obj.get("mimeType")!="application/octet-stream":
        raise DriveError("drive_not_snapshot")
    _file_id(obj.get("id"))
    name=obj.get("name")
    if not isinstance(name,str) or not re.fullmatch(r"PakerSafe-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{32}\.psafe2?",name):
        raise DriveError("drive_not_snapshot")
    return obj


def _digests(path):
    sha=hashlib.sha256()
    md5=hashlib.md5(usedforsecurity=False)
    size=0
    with open(path,"rb") as f:
        for chunk in iter(lambda:f.read(BLOCK),b""):
            checkpoint("verifying",len(chunk))
            sha.update(chunk); md5.update(chunk); size+=len(chunk)
    return size,sha.hexdigest(),md5.hexdigest()


def verify_transfer(path,meta):
    size,sha,md5=_digests(path)
    try:
        same=int(meta["size"])==size
        expected=meta.get("sha256Checksum") or meta.get("md5Checksum")
        actual=sha if meta.get("sha256Checksum") else md5
        if not same or not isinstance(expected,str) or not hmac.compare_digest(actual,expected.lower()):
            raise DriveError("drive_integrity")
    except (ValueError,TypeError,KeyError):
        raise DriveError("drive_integrity") from None


class DriveClient:
    def __init__(self, token, *, send=transport):
        self._token=token
        self._send=send

    def close(self):
        self._token=None

    def _call(self,method,url,headers=None,data=None):
        if not self._token:
            raise DriveError("drive_auth")
        return self._send(method,url,{"Authorization":"Bearer "+self._token,**(headers or {})},data)

    def list_snapshots(self):
        result=[]; page=None
        for _ in range(100):
            checkpoint("downloading")
            args=dict(q="trashed = false and appProperties has { key='pakerSafe' and value='snapshot-v1' }",
                      fields="nextPageToken,files("+FIELDS+")",pageSize="100",orderBy="createdTime desc")
            if page:
                args["pageToken"]=page
            obj=_json(self._call("GET",_url(API,**args)))
            records=obj.get("files",[])
            if not isinstance(records,list):
                raise DriveError("drive_failed")
            for item in records:
                try:
                    result.append(_metadata(item))
                except DriveError:
                    continue
            page=obj.get("nextPageToken")
            if not page:
                return result
            if not isinstance(page,str):
                raise DriveError("drive_failed")
        raise DriveError("drive_failed")

    def get_snapshot(self,ident):
        obj=_metadata(_json(self._call("GET",_url(API+"/"+_file_id(ident),fields=FIELDS))))
        if obj["id"]!=ident:
            raise DriveError("drive_integrity")
        return obj

    def _upload(self,path):
        size=path.stat().st_size
        if size<=0 or size>MAX_DOWNLOAD:
            raise DriveError("drive_failed")
        meta=json.dumps(dict(name=path.name,mimeType="application/octet-stream",appProperties=MARKER)).encode()
        checkpoint("uploading")
        with self._call("POST",_url(UPLOAD,uploadType="resumable",fields=FIELDS),
                        {"Content-Type":"application/json","X-Upload-Content-Type":"application/octet-stream",
                         "X-Upload-Content-Length":str(size)},meta) as resp:
            location=resp.headers.get("Location")
        if not isinstance(location,str):
            raise DriveError("drive_failed")
        u=parse.urlsplit(location)
        if u.scheme!="https" or u.hostname!="www.googleapis.com" or u.port not in (None,443) or u.username or u.password or u.path!="/upload/drive/v3/files":
            raise DriveError("drive_endpoint")
        cursor=0
        with path.open("rb") as f:
            while cursor<size:
                checkpoint("uploading")
                block=f.read(min(BLOCK,size-cursor))
                if not block:
                    raise DriveError("drive_failed")
                end=cursor+len(block)-1
                resp=self._call("PUT",location,{"Content-Type":"application/octet-stream",
                      "Content-Length":str(len(block)),"Content-Range":f"bytes {cursor}-{end}/{size}"},block)
                if end+1<size:
                    with resp:
                        if resp.status!=308 or resp.headers.get("Range")!=f"bytes=0-{end}":
                            raise DriveError("drive_failed")
                    cursor=end+1
                    checkpoint("uploading",len(block))
                else:
                    if resp.status not in (200,201):
                        resp.close()
                        raise DriveError("drive_failed")
                    actual=_metadata(_json(resp))
                    checkpoint("uploading",len(block))
                    verify_transfer(path,actual)
                    return actual
        raise DriveError("drive_failed")

    def upload_vault(self,vault,password):
        # The only public upload interface: authenticated, staged snapshot.
        with tempfile.TemporaryDirectory(prefix="paker-drive-") as stage:
            path=create_snapshot(vault,stage,password)
            return self._upload(path)

    def restore_snapshot(self,ident,target,password):
        meta=self.get_snapshot(ident)
        try:
            size=int(meta["size"])
        except (KeyError,ValueError,TypeError):
            raise DriveError("drive_integrity") from None
        if not 0<size<=MAX_DOWNLOAD:
            raise DriveError("drive_integrity")
        target=Path(target)
        if target.exists():
            raise FileExistsError(target)
        extension=".psafe2" if meta["name"].endswith(".psafe2") else ".psafe"
        if target.suffix.lower()!=extension:
            raise DriveError("drive_not_snapshot")
        with tempfile.TemporaryDirectory(prefix=".paker-drive-",dir=target.parent) as stage:
            path=Path(stage)/("download"+extension)
            count=0
            with self._call("GET",_url(API+"/"+_file_id(ident),alt="media")) as response, path.open("xb") as f:
                for chunk in iter(lambda:response.read(BLOCK),b""):
                    count+=len(chunk)
                    checkpoint("downloading",len(chunk))
                    if count>size:
                        raise DriveError("drive_integrity")
                    f.write(chunk)
                f.flush();os.fsync(f.fileno())
            if count!=size:
                raise DriveError("drive_integrity")
            verify_transfer(path,meta)
            kind=vault_type(path)
            if (kind is ChunkVault)!=(extension==".psafe2"):
                raise DriveError("drive_not_snapshot")
            vault=kind.open(path,password)
            try:
                if isinstance(vault,ChunkVault):
                    vault.verify()
            finally:
                vault.close()
            checkpoint("publishing")
            os.link(path,target)
            return target

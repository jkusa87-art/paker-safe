import hashlib
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from urllib import parse,request
from drive import DriveClient, DriveError, SCOPE, TOKEN, API, UPLOAD, BLOCK, authorize, callback_code, pkce
from vault import VaultError
from vault2 import ChunkVault

PASSWORD="a long test passphrase"

class Response(io.BytesIO):
    def __init__(self,data=b"",status=200,headers=None):
        super().__init__(data)
        self.status=status
        self.headers=headers or {}

def response(obj):
    return Response(json.dumps(obj).encode())

class FakeDrive:
    def __init__(self):
        self.payload=bytearray()
        self.meta={}
        self.calls=[]
        self.location=UPLOAD+"?uploadType=resumable&upload_id=test"
    def __call__(self,method,url,headers=None,data=None):
        self.calls.append((method,url))
        assert headers["Authorization"]=="Bearer test-token"
        if method=="POST":
            self.meta=json.loads(data)
            self.payload.clear()
            return Response(headers={"Location":self.location})
        if method=="PUT":
            self.payload.extend(data)
            _,_,total=headers["Content-Range"].replace("bytes ","").replace("-","/").split("/")
            if len(self.payload)<int(total):
                return Response(status=308,headers={"Range":f"bytes=0-{len(self.payload)-1}"})
            self.meta.update(id="fake123",size=str(len(self.payload)),sha256Checksum=hashlib.sha256(self.payload).hexdigest())
            return response(self.meta)
        if "alt=media" in url:
            return Response(bytes(self.payload))
        if "/fake123" in url:
            return response(self.meta)
        return response({"files":[self.meta]})

class DriveTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir=Path(self.tmp.name)
        self.fake=FakeDrive()
        self.client=DriveClient("test-token",send=self.fake)
        self.addCleanup(self.client.close)
    def vault(self):
        v=ChunkVault.create(self.dir/"local.psafe2",PASSWORD)
        self.addCleanup(v.close)
        return v
    def test_pkce_and_state(self):
        verifier,challenge=pkce()
        import base64
        self.assertEqual(challenge,base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode())
        self.assertGreaterEqual(len(verifier),43)
        self.assertEqual(callback_code("/?state=ok&code=c","ok"),"c")
        self.assertIsNone(callback_code("/?state=wrong&code=c","ok"))
        self.assertIsNone(callback_code("/?state=ok&code=c&code=d","ok"))
        self.assertIsNone(callback_code("/wrong?state=ok&code=c","ok"))
        self.assertEqual(callback_code("/?state=ok&error=access_denied","ok"),"")
    def test_desktop_oauth_simulated(self):
        config=self.dir/"client.json"
        config.write_text(json.dumps({"installed":{"client_id":"test.apps.googleusercontent.com","client_secret":"fake-secret"}}))
        seen={}
        def launch(url):
            q=parse.parse_qs(parse.urlsplit(url).query)
            seen.update(q)
            callback=q["redirect_uri"][0]+"?"+parse.urlencode({"state":q["state"][0],"code":"test-code"})
            threading.Thread(target=lambda:request.urlopen(callback,timeout=5).close(),daemon=True).start()
            return True
        def send(method,url,headers,data):
            self.assertEqual(url,TOKEN)
            body=parse.parse_qs(data.decode())
            self.assertEqual(body["code"],["test-code"])
            self.assertEqual(body["redirect_uri"],seen["redirect_uri"])
            import base64
            self.assertEqual(seen["code_challenge"][0],base64.urlsafe_b64encode(hashlib.sha256(body["code_verifier"][0].encode()).digest()).rstrip(b"=").decode())
            self.assertNotIn("client_secret",seen)
            return response({"access_token":"fake-token","token_type":"Bearer","scope":SCOPE})
        client=authorize(config,send=send,launch=launch)
        self.assertEqual(seen["scope"],[SCOPE])
        self.assertEqual(seen["access_type"],["online"])
        client.close()
    def test_upload_and_restore_authenticated_multichunk(self):
        v=self.vault()
        p=self.dir/"private.txt"
        p.write_bytes(b"SECRET-MARKER"*400000)
        ident=v.import_file(p)
        meta=self.client.upload_vault(v,PASSWORD)
        self.assertNotIn(b"SECRET-MARKER",self.fake.payload)
        self.assertNotIn(b"private.txt",self.fake.payload)
        self.assertGreater(len(self.fake.payload),BLOCK)
        self.assertEqual(self.client.list_snapshots()[0]["id"],meta["id"])
        target=self.dir/"restored.psafe2"
        self.client.restore_snapshot(meta["id"],target,PASSWORD)
        restored=ChunkVault.open(target,PASSWORD)
        try:
            restored.verify()
            restored.export_file(ident,self.dir/"out")
            self.assertEqual((self.dir/"out").read_bytes(),p.read_bytes())
        finally:
            restored.close()
        with self.assertRaises(FileExistsError):
            self.client.restore_snapshot(meta["id"],target,PASSWORD)
    def test_wrong_password_blocks_upload(self):
        v=self.vault()
        with self.assertRaisesRegex(VaultError,"authentication"):
            self.client.upload_vault(v,"wrong password")
        self.assertEqual(self.fake.calls,[])
    def test_corrupted_download_rejected(self):
        v=self.vault()
        meta=self.client.upload_vault(v,PASSWORD)
        self.fake.payload[-1]^=1
        target=self.dir/"bad.psafe2"
        with self.assertRaisesRegex(DriveError,"drive_integrity"):
            self.client.restore_snapshot(meta["id"],target,PASSWORD)
        self.assertFalse(target.exists())
    def test_valid_checksum_wrong_password_rejected(self):
        v=self.vault()
        meta=self.client.upload_vault(v,PASSWORD)
        target=self.dir/"bad.psafe2"
        with self.assertRaisesRegex(VaultError,"authentication"):
            self.client.restore_snapshot(meta["id"],target,"incorrect passphrase")
        self.assertFalse(target.exists())
    def test_untrusted_upload_redirect_rejected(self):
        v=self.vault()
        self.fake.location="https://attacker.example/upload/drive/v3/files"
        with self.assertRaisesRegex(DriveError,"drive_endpoint"):
            self.client.upload_vault(v,PASSWORD)
        self.assertEqual(len(self.fake.calls),1)
    def test_unmarked_file_rejected(self):
        v=self.vault()
        meta=self.client.upload_vault(v,PASSWORD)
        self.fake.meta["appProperties"]={}
        with self.assertRaisesRegex(DriveError,"drive_not_snapshot"):
            self.client.restore_snapshot(meta["id"],self.dir/"bad.psafe2",PASSWORD)

if __name__=="__main__":
    unittest.main()

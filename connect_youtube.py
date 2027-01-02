"""Run locally with no arguments to authorize. CI defaults to a channel check."""
import json, os, sys, subprocess, time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlencode, urlsplit
from urllib.error import HTTPError, URLError

CHANNEL = "UCFl7kh850ws6CjGeU84ISdw"
ROOT = "https://www.googleapis.com/"
SCOPES = [ROOT+"auth/youtube."+s for s in ("readonly", "upload")]
ANALYTICS_SCOPES = [ROOT+"auth/youtube.readonly", ROOT+"auth/yt-analytics.readonly"]

def call(url, token=None, data=None, mime="application/json", method=None):
    headers = {"Content-Type": mime}
    if token:
        headers["Authorization"] = "Bearer "+token
    with urlopen(Request(url, data=data, headers=headers, method=method), timeout=120) as r:
        return r.headers, json.loads(r.read() or b"{}")

class OAuthRefreshError(RuntimeError):
    """Sanitized OAuth failure; never expose tokens or Google's raw response."""

def refresh_access_token(secret, secret_name="YOUTUBE_OAUTH"):
    try:
        cfg = json.loads(secret)
        if not all(isinstance(cfg.get(k), str) and cfg[k] for k in ("client_id", "client_secret", "refresh_token")):
            raise ValueError()
    except (TypeError, ValueError, AttributeError):
        raise OAuthRefreshError(f"{secret_name}: missing or malformed credential. Reconnect.") from None
    data = urlencode(dict({k: cfg[k] for k in ("client_id", "client_secret", "refresh_token")}, grant_type="refresh_token")).encode()
    for attempt in range(3):
        try:
            _, auth = call("https://oauth2.googleapis.com/token", data=data, mime="application/x-www-form-urlencoded")
            return auth["access_token"]
        except HTTPError as e:
            try: reason = json.loads(e.read()).get("error")
            except Exception: reason = None
            if reason not in ("invalid_grant", "invalid_client", "unauthorized_client", "invalid_request", "invalid_scope", "temporarily_unavailable", "server_error"):
                reason = "unknown"
            if e.code not in (408, 429, 500, 502, 503, 504) or attempt == 2:
                hint = " Reconnect Google OAuth; check consent-screen publishing status." if reason in ("invalid_grant", "invalid_client", "unauthorized_client") else ""
                raise OAuthRefreshError(f"{secret_name}: Google token refresh failed (HTTP {e.code}, {reason}).{hint}") from None
        except (URLError, TimeoutError):
            if attempt == 2:
                raise OAuthRefreshError(f"{secret_name}: Google token endpoint unreachable after retries.") from None
        time.sleep(2**attempt)
    raise OAuthRefreshError(f"{secret_name}: token refresh failed.") 

def verify(token):
    _, result = call(ROOT+"youtube/v3/channels?part=snippet&mine=true", token)
    if [item["id"] for item in result.get("items", [])] != [CHANNEL]:
        raise SystemExit("Channel mismatch. Select One Bolt Later when authorizing.")
    print("Verified channel", CHANNEL)

def tls_hint(err):
    # Inspect the exception locally. URLs may contain OAuth codes.
    message = str(err).lower()
    for phrase in ("self-signed certificate", "self signed certificate",
                   "unable to get local issuer certificate", "certificate has expired",
                   "certificate is not yet valid", "hostname mismatch", "certificate verify failed",
                   "certificate_verify_failed", "wrong version number", "unexpected eof",
                   "connection reset", "timed out"):
        if phrase in message:
            return phrase
    return type(err).__name__

def authorize(flow):
    import ssl, tempfile, requests
    with tempfile.TemporaryDirectory() as folder:
        session = flow.oauth2session
        if sys.platform == "win32" and not any(os.getenv(k) for k in ("REQUESTS_CA_BUNDLE","CURL_CA_BUNDLE")):
            bundle = Path(folder) / "roots.pem"
            roots = ssl.create_default_context().get_ca_certs(binary_form=True)
            bundle.write_bytes(Path(requests.certs.where()).read_bytes() + b"\n" +
                               "".join(ssl.DER_cert_to_PEM_cert(c) for c in roots).encode("ascii"))
            session.verify = str(bundle)
        try:
            print("Checking Google TLS before sign-in...")
            # A 4xx is expected for a credential-free GET on the token endpoint.
            with requests.get("https://oauth2.googleapis.com/token", verify=session.verify,
                              allow_redirects=False, timeout=15):
                pass
            print("TLS check passed. Starting Google sign-in.")
            return flow.run_local_server(host="127.0.0.1", port=0, prompt="consent", open_browser=True,
                                         authorization_prompt_message="Approve both scopes in the browser.")
        except requests.exceptions.ConnectionError as err:
            raise SystemExit("Google OAuth connection failed: "+tls_hint(err)) from None

def setup():
    from google_auth_oauthlib.flow import InstalledAppFlow
    path = sys.argv[1] if len(sys.argv)>1 else ""
    if not path:
        try:
            from tkinter import Tk, filedialog
            root = Tk()
            root.withdraw()
            path = filedialog.askopenfilename(title="Select Google Desktop OAuth JSON", filetypes=[("JSON","*.json")])
            root.destroy()
        except Exception:
            path = input('Paste the path to your Google JSON file and press Enter: ')
    path = path.strip().strip('"')
    if not path:
        raise SystemExit("Cancelled")
    if not Path(path).is_file():
        raise SystemExit("File not found. Drag the JSON onto ConnectYouTube.cmd and try again.")
    config = json.loads(Path(path).read_text(encoding="utf-8"))["installed"]
    if config["token_uri"] != "https://oauth2.googleapis.com/token" or config["auth_uri"] != "https://accounts.google.com/o/oauth2/auth":
        raise SystemExit("Use the original Google desktop client JSON.")
    analytics_only=os.getenv("ONEBOLT_ANALYTICS_ONLY")=="1"
    scopes=ANALYTICS_SCOPES if analytics_only else SCOPES
    secret_name="YOUTUBE_ANALYTICS_OAUTH" if analytics_only else "YOUTUBE_OAUTH"
    flow = InstalledAppFlow.from_client_config({"installed":config}, scopes, autogenerate_code_verifier=True)
    cred = authorize(flow)
    if not cred.refresh_token or not set(scopes).issubset(cred.granted_scopes or cred.scopes):
        raise SystemExit("Missing permission or refresh token.")
    print("Checking YouTube channel...")
    verify(cred.token)
    secret = json.dumps(dict(client_id=cred.client_id, client_secret=cred.client_secret,
                             refresh_token=cred.refresh_token), separators=(",",":"))
    import webbrowser
    webbrowser.open("https://github.com/GPMATH/automated_youtube_video_uploading/settings/secrets/actions")
    input(f"Create or update {secret_name} in GitHub Actions secrets. Press Enter here to copy its value to the clipboard.")
    subprocess.run(["clip.exe"], input=secret.encode("ascii"), check=True)
    input("Paste into the named secret, click Update secret (or Add secret if absent), then press Enter here to clear clipboard.")
    subprocess.run(["clip.exe"], input=b" ", check=True)

def ci(mode):
    if mode not in ("check","private"):
        raise SystemExit("Invalid mode")
    cfg = json.loads(os.environ["YOUTUBE_OAUTH"])
    data = urlencode({**cfg, "grant_type":"refresh_token"}).encode()
    _, auth = call("https://oauth2.googleapis.com/token", data=data, mime="application/x-www-form-urlencoded")
    token = auth["access_token"]
    verify(token)
    if mode == "check":
        return
    speed = os.getenv("EPISODE")=="02"
    video = Path("OneBoltLater02.mp4" if speed else "OneBoltLater01.mp4").read_bytes()
    meta = {"snippet":{"title":"Private test | How a Unit Mix-Up Cost NASA a Mars Orbiter",
                       "categoryId":"28","description":"One Bolt Later workflow test. Illustrative diagrams."},
            "status":{"privacyStatus":"private"}}
    if speed:
        meta["snippet"].update(title="Double the Speed. How Much More Energy?", description="Two 1,000 kg cars, one ideal braking model. Translational kinetic energy = mass times speed squared divided by two. Original illustrations and AI-generated narration. #Physics #Engineering #Shorts")
    headers,_ = call(ROOT+"upload/youtube/v3/videos?uploadType=resumable&part=snippet,status&notifySubscribers=false",
                     token, json.dumps(meta).encode())
    location = headers["Location"]
    if urlsplit(location).scheme != "https" or urlsplit(location).hostname not in ("www.googleapis.com","youtube.googleapis.com"):
        raise SystemExit("Unexpected upload host")
    _, result = call(location, token, video, "video/mp4", "PUT")
    if result["status"]["privacyStatus"]!="private" or result["snippet"]["channelId"]!=CHANNEL:
        raise SystemExit("Check upload in Studio immediately.")
    print("Private upload verified. Video ID:",result["id"])

if __name__=="__main__":
    try:
        if os.getenv("GITHUB_ACTIONS")=="true":
            ci(os.getenv("MODE","check"))
        else:
            setup()
    except HTTPError as e:
        sys.exit(f"Google HTTP {e.code}. Check API enablement, permissions and token expiry. Check Studio before retrying.")
    except URLError as e:
        sys.exit("Google API connection failed: "+tls_hint(e.reason))
    except Exception as e:
        sys.exit(type(e).__name__+": check OAuth configuration and connection. Details hidden to protect credentials.")

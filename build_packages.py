#!/usr/bin/env python3
"""Rebuild the hearth TOS packages deterministically into dist/."""
import gzip, hashlib, io, json, re, tarfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent
KEY = 'hearth'; APP_ID = 'hearth-fe2131art'; VERSION = '0.21.0'
HOST_PORT = 19542; PUBLISHER = 'fe2131-art'
HELP_URL = 'https://github.com/jaysbeekay/Hearth'; OFFICIAL_URL = 'https://github.com/jaysbeekay/Hearth'
CATEGORY = 'Utilities'
PLATFORMS = ("x86_64", "aarch64")
DISCLOSURE = " Privacy policy: this package stores all application data only in its TOS data folder on this NAS. The packager collects no personal data. Retention period: data is retained only until the user deletes it in the application or uninstalls with data deletion; nothing is retained by the packager. User rights: users can access, correct and delete all of their data at any time through the application and the NAS file manager. Deletion channel: delete the data in the application, remove the app data folder in the NAS file manager, or uninstall with data deletion. Third-party sharing: no data is shared with third parties except as stated in the third-party API disclosure below, and the data actually sent at runtime is limited to what that disclosure states. Security measures: keep the NAS and this application updated, protect the NAS account with a strong password, and use the application on a trusted network as described above. Privacy policy URL: https://github.com/fe2131-art/tos-hearth#privacy-policy Licence: packaged unmodified from the official upstream Docker image under the AGPL-3.0 licence; the full licence text and attribution are in the public source repository https://github.com/fe2131-art/tos-hearth (upstream-LICENSE.txt) and all trademarks belong to their owners. Third-party API disclosure: (1) Email reminders via SMTP: only when the household sets SMTP_HOST (and SMTP_USER/SMTP_PASSWORD/SMTP_FROM) in Settings; the server then sends reminder mail through that server. No SMTP server is configured in this package, so nothing is sent until the owner sets one up; the destination host and region are whatever server the owner enters. (2) Push reminders via ntfy: only when the household sets NTFY_TOPIC; the server then posts reminder text to that topic at NTFY_URL (https://ntfy.sh by default, or a self-hosted ntfy instance if the owner sets one). No topic is configured in this package, so nothing is sent until the owner sets one up; a topic on the public ntfy.sh instance is world-readable to anyone who guesses its name, so the owner should pick a long unguessable topic. (3) AI document extraction via Ollama: only when the household sets OLLAMA_BASE_URL; the server then sends document text to that local Ollama server for extraction. Cloud-provider extraction with the household's own key ('bring your own key') is DISABLED in this package because ENCRYPTION_KEY is unset (upstream: blank disables both that feature and offsite backups); no API key is sent anywhere. The optional AI egress proxy (AI_EGRESS_PROXY_URL, e.g. Pipelock) is unset. (4) Offsite database backups to S3-compatible storage (BACKUP_S3_*) or SFTP (BACKUP_SFTP_*): only when the household configures a destination in Settings; DISABLED in this package because ENCRYPTION_KEY is unset (upstream: backups are always encrypted before upload and require the key). Local backups stay inside /app/data. (5) Email document ingest via IMAP: only when the household sets EMAIL_INGEST_HOST; the server then polls that mailbox (default every 10 minutes) and drops attachments into the Documents inbox for human review; nothing is filed automatically. No mailbox is configured in this package. (6) Barcode lookup: only when the household turns BARCODE_LOOKUP_ENABLED on; the server then queries the UPCitemdb online database (free keyless trial endpoint, rate-limited per IP, unless BARCODE_LOOKUP_API_KEY is set) with the scanned barcode; the barcode itself is still saved without the lookup when off. (7) Property map tiles: the household's browser loads raster map tiles from OpenStreetMap's tile server by default (MAP_TILE_URL unset upstream); set MAP_TILE_URL to use another provider (e.g. CARTO, Stadia, MapTiler or a self-hosted tile server, API key in the URL query string if needed). Only tile requests and the map position are sent. (8) Update checks and telemetry: none. The source contains no update-check, telemetry or analytics code (verified by source grep); the app never contacts the vendor for updates or usage reporting. The version shown in the UI is local only. (9) Wealth price feed: only when the household adds Wealth holdings; the server then refreshes prices every 15 minutes — crypto tickers from CoinGecko (api.coingecko.com) and stock tickers from Yahoo Finance (query1/query2.finance.yahoo.com). Only the ticker symbol is sent. No holdings means no calls. (10) Web Push reminders: only when a household member subscribes in the browser; pushes go through Google/Mozilla/Apple push services. VAPID keys are generated on first use; push services see a contact (VAPID_SUBJECT, unset here so APP_URL or the first admin's email). (11) Webhook reminders: only to URLs the household registers in Settings; nothing is sent otherwise. (12) Bring-your-own-key AI extraction: only when the household registers its own key in Settings; document text is then sent to api.openai.com, api.anthropic.com or generativelanguage.googleapis.com. DISABLED in this package because ENCRYPTION_KEY is unset (upstream hides the AI Settings section without it); no API key is sent anywhere. The optional AI egress proxy (AI_EGRESS_PROXY_URL, e.g. Pipelock) is unset. (13) Flight status: only when the household adds a flight and sets an AviationStack key; the flight number is sent to api.aviationstack.com. No key is configured in this package. (14) GitHub sign-in: only when the household sets GITHUB_CLIENT_ID/GITHUB_CLIENT_SECRET; invited email addresses only. Not configured in this package. This package is not affiliated with or endorsed by the Hearth project."
def config_ini(platform):
    cfg = {"id": APP_ID, "icon": f"/images/icons/{APP_ID}.svg",
        "publisher": PUBLISHER, "path": "http://${ip}:%d" % HOST_PORT,
        "exec": True, "open_path": True, "resize": True, "maxmin": True,
        "width": 0, "height": 0, "help": HELP_URL, "version": VERSION,
        "beta": False, "low_version": "TOS7.0", "category": [CATEGORY],
        "depend": ["DockerEngine"], "relation": ["docker", "DockerEngine"],
        "platform": platform, "official": OFFICIAL_URL,
        "application_type": "docker", "system_id": "", "package": "",
        "compose_project": APP_ID, "user": APP_ID,
        "allow_open_in_mobile": False}
    return json.dumps(cfg, indent=2, ensure_ascii=False) + "\n"
def inject(lang):
    block = DISCLOSURE.replace('"', "'")
    out = []
    for line in lang.splitlines():
        m = re.match(r'^(\s*descript\s*=\s*")(.*)("\s*)$', line)
        if m and "Privacy policy:" not in m.group(2):
            line = m.group(1) + m.group(2) + block + m.group(3)
        else:
            m2 = re.match(r"^(\s*descript\s*=\s*)(\S.*)$", line)
            if m2 and "Privacy policy:" not in m2.group(2):
                line = m2.group(1) + m2.group(2) + block
        out.append(line)
    return "\n".join(out) + ("\n" if lang.endswith("\n") else "")
def render_files(platform):
    src = ROOT / "src" / KEY
    lang = (src / f"{KEY}.lang").read_text(encoding="utf-8")
    assert "__PUBLISHER__" in lang
    lang = inject(lang).replace("__PUBLISHER__", PUBLISHER)
    compose = (src / "docker-compose.yml").read_text(encoding="utf-8")
    assert "__APP_ID__" in compose
    compose = compose.replace("__APP_ID__", APP_ID)
    icon = (src / f"{KEY}.svg").read_bytes()
    return {"config.ini": config_ini(platform), f"{APP_ID}.lang": lang,
            f"{APP_ID}.svg": icon, "docker-compose.yml": compose}
def write_tar(tar_path, files):
    with open(tar_path, "wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gz:
            with tarfile.open(fileobj=gz, mode="w") as tar:
                for name in sorted(files):
                    data = files[name]
                    if isinstance(data, str):
                        data = data.encode("utf-8")
                    info = tarfile.TarInfo(name)
                    info.size = len(data); info.mtime = 0
                    info.uid = info.gid = 0
                    info.uname = info.gname = ""; info.mode = 0o644
                    tar.addfile(info, io.BytesIO(data))
def main():
    for platform in PLATFORMS:
        out = ROOT / "dist" / platform
        out.mkdir(parents=True, exist_ok=True)
        tar_path = out / f"{KEY}_{platform}.tar.gz"
        write_tar(tar_path, render_files(platform))
        print(tar_path, hashlib.sha256(tar_path.read_bytes()).hexdigest())
if __name__ == "__main__":
    main()

print(" [+] Loading basics...")

import os
import sys
import json

# --------------------------------------------------
# Console title
# --------------------------------------------------
if os.name == "nt":
    os.system("color")
    os.system("title FarmVille Server")
else:
    sys.stdout.write("\x1b]2;FarmVille Server\x07")

# --------------------------------------------------
# Optional assets (DISABLED by default)
# --------------------------------------------------
# from assets import check_assets
# print(" [+] Loading assets...")
# check_assets()

# --------------------------------------------------
# Optional game settings (safe)
# --------------------------------------------------
print(" [+] Loading game settings...")
from game_settings import load_game_settings
load_game_settings()

# --------------------------------------------------
# Optional items (safe, pyamf-guarded)
# --------------------------------------------------
print(" [+] Loading items...")
from items import load_items
load_items()

# --------------------------------------------------
# Players (IMPORT ONLY — no eager loading)
# --------------------------------------------------
print(" [+] Loading players...")
from player import (
    load_saves,
    load_static_villages,
    all_saves_info,
    all_saves_uids,
    save_info,
    new_village,
    save_session,
)

# --------------------------------------------------
# Flask
# --------------------------------------------------
print(" [+] Loading server...")
from flask import Flask, render_template, send_from_directory, request, Response, redirect, session
from werkzeug.utils import safe_join

# --------------------------------------------------
# Optional pyamf (CONSISTENT + SAFE)
# --------------------------------------------------
try:
    import pyamf
    from pyamf import remoting
    PYAMF_AVAILABLE = True
    print(" [+] pyamf available (AMF enabled)")
except ImportError:
    PYAMF_AVAILABLE = False
    pyamf = None
    remoting = None
    print(" [!] pyamf NOT available — Flash AMF gateway disabled")

# --------------------------------------------------
# Internal imports
# --------------------------------------------------
import commands
from engine import timestamp_now
from version import version_name
from bundle import (
    BASE_DIR,
    ASSETS_DIR,
    EMBEDS_DIR,
    ASSETHASH_DIR,
    PATCHED_ASSETS_DIR,
    TEMPLATES_DIR,
    XML_DIR,
)

# --------------------------------------------------
# Server config
# --------------------------------------------------
BIND_IP = "127.0.0.1"
BIND_PORT = 5500

app = Flask(__name__)

print(" [+] Configuring server routes...")

# ==================================================
# TEMPLATES
# ==================================================

@app.route("/", methods=["GET", "POST"])
def login():
    session.pop("UID", default=None)

    # Lazy load saves ONLY when needed
    load_saves()

    if request.method == "POST":
        session["UID"] = request.form["UID"]
        print("[LOGIN] UID:", request.form["UID"])
        return redirect("/play.html")

    saves_info = all_saves_info()
    return render_template(
        "login.html",
        saves_info=saves_info,
        version=version_name,
    )

@app.route("/play.html", methods=["GET"])
def play():
    if "UID" not in session:
        return redirect("/")

    UID = session["UID"]
    if UID not in all_saves_uids():
        return redirect("/")

    print("[PLAY] UID:", UID)

    return render_template(
        "play.html",
        version=version_name,
        base_url=f"http://{BIND_IP}:{BIND_PORT}",
        server_time=timestamp_now(),
        debug="true",
        user={
            "uid": UID,
            "name": save_info(UID)["name"],
        },
        save_info=save_info(UID),
    )

@app.route("/new.html")
def new():
    session["UID"] = new_village()
    return redirect("play.html")

# ==================================================
# STATIC FILES
# ==================================================

@app.route("/img/<path:path>")
def img(path):
    return send_from_directory(TEMPLATES_DIR + "/img", path)

@app.route("/css/<path:path>")
def css(path):
    return send_from_directory(TEMPLATES_DIR + "/css", path)

@app.route("/crossdomain.xml")
def crossdomain():
    return send_from_directory(TEMPLATES_DIR, "crossdomain.xml")

@app.route("/embeds/Flash/v855097-855094/FV_Preloader.swf")
def patched_preloader():
    return send_from_directory(PATCHED_ASSETS_DIR, "FV_Preloader_mod.swf")

@app.route("/embeds/<path:path>")
def embeds(path):
    return send_from_directory(EMBEDS_DIR, path)

@app.route("/assethash/<path:path>")
def assethash(path):
    return send_from_directory(ASSETHASH_DIR, path, mimetype="application/x-amf")

@app.route("/xml/<path:path>")
def xml(path):
    return send_from_directory(XML_DIR, path, mimetype="text/xml")

@app.route("/assets/<path:path>")
def assets(path):
    return send_from_directory(ASSETS_DIR, path)

# ==================================================
# LOGGING ENDPOINTS
# ==================================================

@app.route("/report_exception.php", methods=["POST"])
def report_exception():
    print("[!] Exception:", request.data.decode("utf-8"))
    return "{}"

@app.route("/record_stats.php", methods=["POST"])
def record_stats():
    stats = json.loads(request.data)
    print("[+] Stats:")
    for i in stats["stats"]:
        print(" * ", i["statfunction"], ": ", i["data"], sep="")
    return "{}"

@app.route("/report_log.php", methods=["POST"])
def report_log():
    print("[+] Log:", request.data.decode("utf-8"))
    return "{}"

@app.route("/cb.php", methods=["POST"])
def cb():
    print("[+] Callback:", request.data.decode("utf-8"))
    return "{}"

# ==================================================
# FLASH AMF GATEWAY (OPTIONAL)
# ==================================================

@app.route("/flashservices/gateway.php", methods=["POST"])
def flashservices_gateway():
    if not PYAMF_AVAILABLE:
        print(" [!] AMF request ignored (pyamf missing)")
        return Response(b"", status=204)

    resp_msg = remoting.decode(request.data)
    resps = []
    reqs = resp_msg.bodies[0][1].body[1]

    for reqq in reqs:
        UID = resp_msg.bodies[0][1].body[0]["uid"]
        response = {
            "errorType": 0,
            "errorData": None,
            "isDST": 0,
            "sequenceNumber": reqq["sequence"],
            "worldTime": timestamp_now(),
            "metadata": {"QuestComponent": {}},
            "data": None,
        }

        if reqq.functionName == "UserService.initUser":
            response["data"] = commands.init_user(UID)
        elif reqq.functionName == "UserService.postInit":
            response["data"] = commands.post_init_user(UID)
        else:
            response["data"] = {}

        resps.append(response)

    save_session(UID)

    ev = remoting.Envelope(pyamf.AMF0)
    ev[resp_msg.bodies[0][0]] = remoting.Response(
        {"serverTime": timestamp_now(), "errorType": 0, "data": resps}
    )

    ret_body = remoting.encode(ev, strict=True).getvalue()
    return Response(ret_body, mimetype="application/x-amf")

# ==================================================
# RUN
# ==================================================

print(" [+] Running server...")

if __name__ == "__main__":
    app.secret_key = os.urandom(24)
    app.root_path = BASE_DIR
    app.template_folder = TEMPLATES_DIR
    app.static_folder = TEMPLATES_DIR
    app.run(host=BIND_IP, port=BIND_PORT, debug=False, threaded=True)


import os
import shutil
import socket
import subprocess
import threading
import time

import bottle
import eel
import webview

import engine.command  # noqa: F401  (registers the exposed functions)
from engine import stt
from engine.config import ADB_ENABLED, BASE_DIR
from engine.db import init_db
from engine.features import playAssistantSound

HOST = '127.0.0.1'
PORT = 8000


def _wait_for_server(host, port, timeout=5.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.2):
                return
        except OSError:
            time.sleep(0.1)


def create_app():
    """Bottle app that refuses requests coming from other websites.

    Without this, any page open in your browser could connect to the local
    websocket and run commands.
    """
    app = bottle.Bottle()
    allowed = {f'http://{HOST}:{PORT}', f'http://localhost:{PORT}'}

    @app.hook('before_request')
    def check_origin():
        origin = bottle.request.get_header('Origin')
        if origin and origin not in allowed:
            bottle.abort(403, 'Forbidden origin')

    return app


def _connect_phone():
    if ADB_ENABLED and shutil.which("adb"):
        # In the background, so startup is not blocked.
        subprocess.Popen([os.path.join(BASE_DIR, 'device.bat')], shell=False)


def start():
    init_db()
    # Load the speech model now, so the first voice command is not slow.
    threading.Thread(target=stt.load_model, daemon=True).start()
    eel.init(os.path.join(BASE_DIR, "www"))

    @eel.expose
    def init():
        eel.hideStart()
        playAssistantSound()

    server_thread = threading.Thread(
        target=lambda: eel.start(
            'index.html', mode=None, host=HOST, port=PORT, app=create_app(), block=True
        ),
        daemon=True,
    )
    server_thread.start()
    _wait_for_server(HOST, PORT)
    _connect_phone()

    webview.create_window(
        'Kaido',
        f'http://{HOST}:{PORT}/index.html',
        width=1100,
        height=750,
        min_size=(800, 600),
        background_color='#000000',
    )
    webview.start()


if __name__ == '__main__':
    start()

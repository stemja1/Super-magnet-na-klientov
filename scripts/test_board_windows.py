from pathlib import Path
import tempfile, os, subprocess, sys, time, urllib.request, socket
for port in (8000,1420):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",port))
with tempfile.TemporaryDirectory() as td:
    folder=Path(td)
    os.environ.update(DATABASE_URL=f"sqlite:///{folder/'test.db'}",JWT_KEY_FILE=str(folder/'key'),
                      EMBEDDINGS_DISABLED="1", ORSR_MOCK="1", LLM_DISABLED="1",GMAIL_CLIENT_ID="", IMAP_HOST="",MAIL_TRANSPORT="gmail")
    commands=[[sys.executable,"-m","uvicorn","app.main:app","--app-dir","backend","--host","127.0.0.1"],
              [sys.executable,"-m","http.server","1420","--bind","127.0.0.1","--directory","frontend/dist"]]
    procs=[]
    try:
        for cmd in commands:
            procs.append(subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL))
        for i in range(120):
            if any(p.poll()!=None for p in procs): raise RuntimeError("Server exited")
            try:
                urllib.request.urlopen("http://127.0.0.1:8000/openapi.json",timeout=1).close()
                break
            except OSError: time.sleep(1)
        else:
            raise TimeoutError("API did not start")
        subprocess.run(["node","scripts/board.cjs"],check=True,timeout=140)
    finally:
        for p in procs:
            subprocess.run(["taskkill","/PID",str(p.pid),"/T","/F"],check=True)
            p.wait()

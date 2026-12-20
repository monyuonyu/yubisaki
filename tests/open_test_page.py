import os, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
edge = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
subprocess.Popen([edge, "--user-data-dir=" + os.path.join(os.environ["LOCALAPPDATA"], "yubisaki-test-edge"), "--no-first-run",
                  "--no-default-browser-check", "--new-window", "--disable-features=CalculateNativeWinOcclusion",
                  "file:///" + os.path.join(HERE, "試験", "page.html").replace("\\", "/")])
print("開きました")

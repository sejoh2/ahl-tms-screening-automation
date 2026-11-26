"""Open an .xlsx in headless LibreOffice, recalculate every formula, save a recalculated copy and a PDF.

Usage (inside the container): recalc.py <input.xlsx> <out_dir>
"""
import os
import subprocess
import sys
import time

import uno
from com.sun.star.beans import PropertyValue


def prop(name, value):
    p = PropertyValue()
    p.Name, p.Value = name, value
    return p


src, out_dir = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
os.makedirs(out_dir, exist_ok=True)
proc = subprocess.Popen(["soffice", "--headless", "--norestore", "--nologo",
                         "--accept=socket,host=127.0.0.1,port=2002;urp;"])
ctx = None
for _ in range(60):
    try:
        local = uno.getComponentContext()
        resolver = local.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", local)
        ctx = resolver.resolve("uno:socket,host=127.0.0.1,port=2002;urp;StarOffice.ComponentContext")
        break
    except Exception:
        time.sleep(1)
desktop = ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
doc = desktop.loadComponentFromURL(uno.systemPathToFileUrl(src), "_blank", 0, (prop("Hidden", True),))
doc.calculateAll()
base = os.path.splitext(os.path.basename(src))[0]
doc.storeToURL(uno.systemPathToFileUrl(os.path.join(out_dir, base + "_recalc.xlsx")), (prop("FilterName", "Calc Office Open XML"),))
doc.storeToURL(uno.systemPathToFileUrl(os.path.join(out_dir, base + ".pdf")), (prop("FilterName", "calc_pdf_Export"),))
doc.close(True)
proc.terminate()
print("recalculated:", base)

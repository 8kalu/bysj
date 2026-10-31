import pathlib, re
p = pathlib.Path(r"C:\Users\zhanghan\Documents\deepseek-harness\default-workspace\erp-ai\.cache\backend-nowf.log")
raw = p.read_bytes()
print("head bytes:", raw[:8])
text = raw.decode("utf-16-le", errors="ignore")
print("decoded head:", repr(text[:120]))
lines = text.splitlines()
print("lines:", len(lines))
hits = [l for l in lines if "Started DromaraApplication" in l]
print("hits:", len(hits))
if hits:
    print("hit repr:", repr(hits[0][:160]))

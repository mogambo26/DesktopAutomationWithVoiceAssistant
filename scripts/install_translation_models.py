"""Optional: download free offline translation models (Argos Translate) for English <-> Hindi / Marathi.

Which pairs exist depends on the Argos package index, so this prints what it found.  With these installed,
screen translation works with no internet at all.
"""
import argostranslate.package as pkg

WANT = {"en", "hi", "mr"}
pkg.update_package_index()
found = [p for p in pkg.get_available_packages() if p.from_code in WANT and p.to_code in WANT and p.from_code != p.to_code]
if not found:
    print("No English/Hindi/Marathi packages are listed right now. Online or Ollama translation still work.")
for p in found:
    print(f"Installing {p.from_code} -> {p.to_code} ...")
    pkg.install_from_path(p.download())
print("Done. Installed pairs:", ", ".join(f"{p.from_code}->{p.to_code}" for p in found) or "none")

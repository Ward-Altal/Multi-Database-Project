"""Copy the final slides and replace the offline link with a hosted HTTPS link."""
import sys
from pathlib import Path
from urllib.parse import urlsplit
import pymupdf as fitz
root=Path(__file__).resolve().parent
url=(sys.argv[1] if len(sys.argv)>1 else input("Paste the public repository HTTPS address and press Enter: ")).strip()
if not url.startswith("https://") or not urlsplit(url).hostname or any(ch.isspace() for ch in url) or not url.isascii() or len(url)>150:
    raise SystemExit("Use an HTTPS repository address without spaces, up to 150 ASCII characters.")
doc=fitz.open(root/"Masar.pdf")
p=doc[-1]
for link in p.get_links(): p.delete_link(link)
p.add_redact_annot(fitz.Rect(306,170,943,251),fill=(19/255,63/255,52/255))
p.apply_redactions()
size=min(20,580/fitz.get_text_length(url,fontname="helv",fontsize=1))
if size<10: raise SystemExit("Use a shorter repository address.")
p.insert_text((321,211),url,fontname="helv",fontsize=size,color=(1,.85,.59))
width=fitz.get_text_length(url,fontname="helv",fontsize=size)
p.draw_line((321,215),(321+width,215),color=(1,.85,.59),width=1)
p.insert_link({"kind":fitz.LINK_URI,"uri":url,"from":fitz.Rect(319,183,326+width,218)})
doc.embfile_del("Masar.bundle")
output=root/"Masar - submission.pdf"
if output.exists(): raise SystemExit("A submission copy already exists. Rename it before making another.")
doc.save(output,garbage=4,deflate=True)
print("Created",output)

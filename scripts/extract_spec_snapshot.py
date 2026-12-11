"""Convert the approved spec (Claude Docs XML view) into plain blocks: paragraphs, lists and tables.
Usage: python extract_spec_snapshot.py spec.xml blocks.json"""
import json, sys, xml.etree.ElementTree as ET
root = ET.fromstring(open(sys.argv[1]).read())
def text(el): return "".join(s for t in el.iter("text") for s in t.itertext()).strip()
blocks=[]; heading=None
for el in root:
    if el.tag=="paragraph":
        t=text(el)
        if el.get("heading"): heading=t; blocks.append({"h":t,"level":el.get("heading")})
        elif t: blocks.append({"p":t,"section":heading})
    elif el.tag=="table":
        rows=[[text(c) for c in r.findall("cell")] for r in el.findall("row")]
        blocks.append({"table":rows,"section":heading})
    elif el.tag=="list":
        blocks.append({"list":[text(li) for li in el.findall("listItem")],"section":heading})
json.dump(blocks,open(sys.argv[2],"w"),ensure_ascii=False,indent=1)
for i,b in enumerate(blocks):
    if "table" in b: print(i,b["section"],"|",b["table"][0])

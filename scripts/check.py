#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Replays veraPDF, Mustang, the Factur-X 1.10 XSD and Schematron, and the PDF/XML link rules.

Environment: JAVA_HOME, VERAPDF (launcher), MUSTANG (CLI jar), FX110 (folder with schema/ and xslt/
from the Factur-X 1.10 package), optional BRFR (BR-FR Flux 2 CII XSLT).
Usage: check.py            compare with manifest.json expectations, exit 1 on any mismatch
       check.py --record   store what the tools returned in manifest.json ("observed")
"""
import json, os, pathlib, re, subprocess, sys
import xml.etree.ElementTree as ET

import pikepdf
from lxml import etree
from saxonche import PySaxonProcessor

ROOT = pathlib.Path(__file__).resolve().parent.parent
FX = pathlib.Path(os.environ["FX110"])
JAVA = os.environ["JAVA_HOME"] + "/bin/java"
KEY = {"EN 16931": ("EN16931", "EN16931"), "BASIC WL": ("BASIC-WL", "BASICWL"), "MINIMUM": ("MINIMUM", "MINIMUM")}
SVRL = "{http://purl.oclc.org/dsdl/svrl}"


def verapdf(path):
    r = subprocess.run([os.environ["VERAPDF"], "-f", "3b", "--format", "xml", str(path)],
                       capture_output=True, text=True)
    report = ET.fromstring(r.stdout).find(".//validationReport")
    failed = [f"{x.get('clause')}-{x.get('testNumber')}" for x in report.iter("rule") if x.get("status") == "failed"]
    return {"compliant": report.get("isCompliant") == "true", "failed": failed}


def mustang(path):
    r = subprocess.run([JAVA, "-jar", os.environ["MUSTANG"], "--action", "validate",
                        "--disable-file-logging", "--source", str(path)], capture_output=True, text=True)
    root = ET.fromstring(r.stdout[r.stdout.index("<?xml"):])
    msgs = []
    for level in ("error", "warning", "exception"):
        for x in root.iter(level):
            text = " ".join((x.text or "").split())
            ids = re.findall(r"\[(BR[A-Z0-9-]*)\]|\b(BR-[A-Z]*-?\d+)\b", text + " " + (x.get("criterion") or ""))
            found = sorted({a or b for a, b in ids})
            msgs.append(f"{level}:{','.join(found) if found else text[:140]}")
    status = lambda path_: getattr(root.find(path_), "get", lambda _: None)("status")
    return {"overall": status("summary"), "pdf": status("pdf/summary"), "xml": status("xml/summary"),
            "exitCode": r.returncode, "messages": sorted(set(msgs))}


class Schematron:
    def __init__(self):
        self.proc = PySaxonProcessor(license=False)
        self.cache = {}

    def run(self, xslt, xml):
        if xslt not in self.cache:
            self.cache[xslt] = self.proc.new_xslt30_processor().compile_stylesheet(stylesheet_file=str(xslt))
        out = self.cache[xslt].transform_to_string(source_file=str(xml))
        found = []
        for a in ET.fromstring(out.split("?>", 1)[-1]).iter(SVRL + "failed-assert"):
            text = " ".join("".join(a.itertext()).split())
            m = re.search(r"\[(BR[A-Z0-9-]*)", text)
            rid = a.get("id") or (m.group(1) if m else text[:80])
            found.append(f"{a.get('flag') or a.get('role') or 'error'}:{rid}")
        return sorted(set(found))


def xsd(profile, xml):
    folder, stem = KEY[profile]
    schema = etree.XMLSchema(etree.parse(str(FX / "schema/ZF_260" / folder / f"Factur-X_{stem}.xsd")))
    ok = schema.validate(etree.parse(str(xml)))
    return "valid" if ok else "; ".join(e.message[:120] for e in schema.error_log)


def hybrid(path):
    """BR-HYBRID rules that the manifest targets, read from the PDF itself."""
    out = []
    with pikepdf.open(path) as pdf:
        meta = bytes(pdf.Root.Metadata.read_bytes()).decode() if "/Metadata" in pdf.Root else ""
        if "<pdfaid:part>3</pdfaid:part>" not in meta:
            out.append("BR-HYBRID-02")
        level = re.search(r"<fx:ConformanceLevel>(.*?)<", meta)
        xname = re.search(r"<fx:DocumentFileName>(.*?)<", meta)
        if not level or "pdfaSchema:namespaceURI" not in meta:
            out.append("BR-HYBRID-03")
        spec = pdf.Root.AF[0]
        name, xml = str(spec.UF), bytes(spec.EF.F.read_bytes()).decode()
        rel = str(spec.AFRelationship)[1:]
        profile = ("MINIMUM" if ":minimum<" in xml else "BASIC WL" if ":basicwl<" in xml else "EN 16931")
        allowed = {"Data"} if profile != "EN 16931" else {"Data", "Source", "Alternative"}
        if rel not in allowed:
            out.append("BR-HYBRID-11")
        if name not in ("factur-x.xml", "xrechnung.xml", "order-x.xml"):
            out.append("BR-HYBRID-13")
        if xname and xname.group(1) != name:
            out.append("BR-HYBRID-14")
        if level and level.group(1) != profile:
            out.append("BR-HYBRID-15")
    return out, rel


def main():
    record = "--record" in sys.argv
    manifest = json.loads((ROOT / "manifest.json").read_text())
    sch, problems = Schematron(), []
    for case in manifest["files"]:
        pdf, xml = ROOT / case["pdf"], ROOT / case["xml"]
        v = verapdf(pdf)
        rules, rel = hybrid(pdf)
        obs = {"verapdf": v, "mustang": mustang(pdf), "xsd": xsd(case["profile"], xml),
               "schematron": sch.run(FX / f"xslt/ZF_260/FACTUR-X_{KEY[case['profile']][0]}.xslt", xml),
               "hybridRules": rules, "afRelationship": rel}
        if os.environ.get("BRFR"):
            obs["brFr"] = sch.run(pathlib.Path(os.environ["BRFR"]), xml)
        if record:
            case["observed"] = obs
            case["triggeredRules"] = sorted({s.split(":", 1)[1] for s in obs["schematron"]} | set(rules))
        elif case.get("observed") != obs:
            problems.append(f"{case['id']}: result differs from manifest")
        # Independent of what was recorded: the announced outcome must hold.
        fired = {s.split(":", 1)[1] for s in obs["schematron"]} | set(rules)
        target = case["targetRule"]
        if target and target not in fired:
            problems.append(f"{case['id']}: {target} not triggered")
        if not target and (fired or not v["compliant"] or {obs["mustang"][k] for k in ("overall", "pdf", "xml")} != {"valid"} or obs["xsd"] != "valid"):
            problems.append(f"{case['id']}: expected clean")
        print(case["id"], "vera=" + ("ok" if v["compliant"] else "KO " + ",".join(v["failed"])),
              "mustang=" + "/".join(str(obs["mustang"][k]) for k in ("overall", "pdf", "xml", "exitCode")), obs["mustang"]["messages"],
              "xsd=" + obs["xsd"], "sch=" + ",".join(obs["schematron"]), "hyb=" + ",".join(rules),
              "brfr=" + ",".join(obs.get("brFr", [])))
    if record:
        manifest["validators"] = {"veraPDF": "1.30.4 (PDF/A-3b)", "Mustang-CLI": "2.27.0",
                                  "schematron": "Factur-X 1.10 (ZF_260) XSD and XSLT",
                                  "BR-FR": "BR-FR-Flux2-CII.xslt, akretion/factur-x, commit a83409fa"}
        (ROOT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    print("\n".join(problems) or "all announced outcomes reproduced")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()

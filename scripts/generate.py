#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Builds 8 valid and 15 deliberately wrong Factur-X files. All companies are fictitious."""
import copy, io, json, pathlib, sys
from datetime import datetime, timezone
from decimal import Decimal as D, ROUND_HALF_UP
from xml.sax.saxutils import escape

import pikepdf
import reportlab.rl_config
from PIL import ImageCms
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

reportlab.rl_config.invariant = 1
ROOT = pathlib.Path(__file__).resolve().parent.parent
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
pdfmetrics.registerFont(TTFont("DejaVu", FONT))

GUIDE = {"EN16931": "urn:cen.eu:en16931:2017", "BASICWL": "urn:factur-x.eu:1p0:basicwl",
         "MINIMUM": "urn:factur-x.eu:1p0:minimum"}
LEVEL = {"EN16931": "EN 16931", "BASICWL": "BASIC WL", "MINIMUM": "MINIMUM"}

SELLER = {"name": "Atelier Fictif Lumen SAS", "siren": "995510211", "vat": True,
          "street": "1 rue de l'Exemple", "zip": "99999", "city": "Ville-Exemple"}
BUYER = {"name": "Comptoir Imaginaire SARL", "siren": "997567227", "vat": True,
         "street": "2 avenue du Test", "zip": "99999", "city": "Ville-Exemple"}
FRANCHISE = dict(SELLER, name="Studio Fictif Brume EI", siren="998367577", vat=False, fc=True)


def vat_id(siren):
    return f"FR{(12 + 3 * (int(siren) % 97)) % 97:02d}{siren}"


def q(x):
    return D(x).quantize(D("0.01"), ROUND_HALF_UP)


def base(number, **kw):
    inv = dict(number=number, type="380", profile="EN16931", seller=dict(SELLER), buyer=dict(BUYER),
               lines=[("Prestation de conseil fictive", "2", "150.00", "S", "20")],
               allowance=None, prepaid="0", exempt=None, ref=None)
    inv.update(kw)
    return inv


def compute(inv):
    """Returns the amounts of a consistent invoice."""
    lines = [(n, D(qty), D(price), cat, D(rate), q(D(qty) * D(price)))
             for n, qty, price, cat, rate in inv["lines"]]
    line_total = sum((l[5] for l in lines), D("0.00"))
    allow = q(inv["allowance"][0]) if inv["allowance"] else D("0.00")
    taxes = {}
    for l in lines:
        taxes.setdefault((l[3], l[4]), D("0.00"))
        taxes[(l[3], l[4])] += l[5]
    if inv["allowance"]:
        taxes[(inv["allowance"][1], D(inv["allowance"][2]))] -= allow
    tax = [{"cat": c, "rate": r, "basis": b, "amount": q(b * r / 100)} for (c, r), b in taxes.items()]
    t = {"lines": lines, "tax": tax, "line_total": line_total, "allow": allow,
         "basis": line_total - allow, "tax_total": sum((x["amount"] for x in tax), D("0.00"))}
    t["grand"] = t["basis"] + t["tax_total"]
    t["prepaid"] = q(inv["prepaid"])
    t["due"] = t["grand"] - t["prepaid"]
    return t


def el(tag, text="", attrs="", keep=False):
    if text == "" and not keep:
        return f"<{tag}{attrs}/>"
    return f"<{tag}{attrs}>{text}</{tag}>"


def date(tag, d, ns="udt"):
    return el(tag, f'<{ns}:DateTimeString format="102">{d}</{ns}:DateTimeString>')


def party(tag, p, profile, seller, drop_ids=False):
    x = el("ram:Name", escape(p["name"]))
    if not drop_ids:
        x += el("ram:SpecifiedLegalOrganization", el("ram:ID", p["siren"], ' schemeID="0002"'))
    addr = el("ram:CountryID", "FR")
    if profile != "MINIMUM":
        addr = (el("ram:PostcodeCode", p["zip"]) + el("ram:LineOne", escape(p["street"]))
                + el("ram:CityName", p["city"]) + addr)
    if seller or profile != "MINIMUM":
        x += el("ram:PostalTradeAddress", addr)
    if profile != "MINIMUM":
        x += el("ram:URIUniversalCommunication", el("ram:URIID", p["siren"], ' schemeID="0225"'))
    if p["vat"] and not drop_ids and (seller or profile != "MINIMUM"):
        x += el("ram:SpecifiedTaxRegistration", el("ram:ID", vat_id(p["siren"]), ' schemeID="VA"'))
    elif p.get("fc"):
        x += el("ram:SpecifiedTaxRegistration", el("ram:ID", p["siren"], ' schemeID="FC"'))
    return el(tag, x)


def money(tag, v, attrs=""):
    return el(tag, f"{v:.2f}", attrs)


def build_xml(inv):
    t = compute(inv)
    t.update(inv.get("override", {}))  # the single deliberate error of the XML cases
    for i, amount in inv.get("tax_override", {}).items():
        t["tax"][i]["amount"] = amount
    prof = inv["profile"]
    full = prof != "MINIMUM"
    context = el("ram:BusinessProcessSpecifiedDocumentContextParameter", el("ram:ID", "S1")) + el(
        "ram:GuidelineSpecifiedDocumentContextParameter", el("ram:ID", GUIDE[prof]))
    doc = el("ram:ID", inv["number"]) + el("ram:TypeCode", inv["type"]) + date("ram:IssueDateTime", "20261215")
    if full:
        for code, text in (("PMD", "Pénalités de retard : trois fois le taux d'intérêt légal."),
                           ("PMT", "Indemnité forfaitaire pour frais de recouvrement : 40 euros."),
                           ("AAB", "Aucun escompte pour paiement anticipé.")):
            doc += el("ram:IncludedNote", el("ram:Content", escape(text)) + el("ram:SubjectCode", code))

    trade = ""
    if prof == "EN16931":
        for i, (name, qty, price, cat, rate, total) in enumerate(t["lines"], 1):
            trade += el("ram:IncludedSupplyChainTradeLineItem",
                        el("ram:AssociatedDocumentLineDocument", el("ram:LineID", str(i)))
                        + el("ram:SpecifiedTradeProduct", el("ram:Name", escape(name)))
                        + el("ram:SpecifiedLineTradeAgreement",
                             el("ram:NetPriceProductTradePrice", money("ram:ChargeAmount", price)))
                        + el("ram:SpecifiedLineTradeDelivery", el("ram:BilledQuantity", str(qty), ' unitCode="C62"'))
                        + el("ram:SpecifiedLineTradeSettlement",
                             el("ram:ApplicableTradeTax", el("ram:TypeCode", "VAT") + el("ram:CategoryCode", cat)
                                + el("ram:RateApplicablePercent", str(rate)))
                             + el("ram:SpecifiedTradeSettlementLineMonetarySummation",
                                  money("ram:LineTotalAmount", total))))
    trade += el("ram:ApplicableHeaderTradeAgreement",
                party("ram:SellerTradeParty", inv["seller"], prof, True, inv.get("no_seller_ids", False))
                + party("ram:BuyerTradeParty", inv["buyer"], prof, False))
    delivery = ""
    if full:
        delivery = el("ram:ActualDeliverySupplyChainEvent", date("ram:OccurrenceDateTime", "20261214"))
    trade += el("ram:ApplicableHeaderTradeDelivery", delivery)

    s = el("ram:InvoiceCurrencyCode", "EUR")
    if full:
        for x in t["tax"]:
            b = money("ram:CalculatedAmount", x["amount"]) + el("ram:TypeCode", "VAT")
            if x["cat"] == "E" and inv["exempt"]:
                b += el("ram:ExemptionReason", escape(inv["exempt"]))
            b += money("ram:BasisAmount", x["basis"]) + el("ram:CategoryCode", x["cat"])
            b += el("ram:RateApplicablePercent", str(x["rate"]))
            s += el("ram:ApplicableTradeTax", b)
        if inv["allowance"]:
            amount, cat, rate = inv["allowance"]
            s += el("ram:SpecifiedTradeAllowanceCharge",
                    el("ram:ChargeIndicator", el("udt:Indicator", "false"))
                    + money("ram:ActualAmount", t["allow"]) + el("ram:Reason", "Remise commerciale")
                    + el("ram:CategoryTradeTax", el("ram:TypeCode", "VAT") + el("ram:CategoryCode", cat)
                         + el("ram:RateApplicablePercent", rate)))
        s += el("ram:SpecifiedTradePaymentTerms", date("ram:DueDateDateTime", "20270114"))
    m = ""
    if full:
        m += money("ram:LineTotalAmount", t["line_total"])
        if inv["allowance"]:
            m += money("ram:AllowanceTotalAmount", t["allow"])
    m += money("ram:TaxBasisTotalAmount", t["basis"])
    m += money("ram:TaxTotalAmount", t["tax_total"], ' currencyID="EUR"')
    m += money("ram:GrandTotalAmount", t["grand"])
    if full and t["prepaid"]:
        m += money("ram:TotalPrepaidAmount", t["prepaid"])
    m += money("ram:DuePayableAmount", t["due"])
    s += el("ram:SpecifiedTradeSettlementHeaderMonetarySummation", m)
    if full and inv["ref"]:
        s += el("ram:InvoiceReferencedDocument", el("ram:IssuerAssignedID", inv["ref"])
                + date("ram:FormattedIssueDateTime", "20261201", "qdt"))
    trade += el("ram:ApplicableHeaderTradeSettlement", s)

    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<rsm:CrossIndustryInvoice'
           ' xmlns:rsm="urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100"'
           ' xmlns:ram="urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100"'
           ' xmlns:udt="urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100"'
           ' xmlns:qdt="urn:un:unece:uncefact:data:standard:QualifiedDataType:100">'
           + el("rsm:ExchangedDocumentContext", context) + el("rsm:ExchangedDocument", doc)
           + el("rsm:SupplyChainTradeTransaction", trade) + "</rsm:CrossIndustryInvoice>\n")
    return xml.encode(), t


def render(inv, t, font):
    out = io.BytesIO()
    c = canvas.Canvas(out, pagesize=(595.28, 841.89), initialFontName=font)
    y = 790

    def line(text, size=10, gap=18):
        nonlocal y
        c.setFont(font, size)
        c.drawString(50, y, text)
        y -= gap

    line("FICHIER DE TEST. SOCIÉTÉS FICTIVES. NE PAS PAYER.", 11, 30)
    line(f"{'Avoir' if inv['type'] == '381' else 'Facture'} {inv['number']} du 15/12/2026", 16, 30)
    for label, p in (("Vendeur", inv["seller"]), ("Acheteur", inv["buyer"])):
        ids = "" if label == "Vendeur" and inv.get("no_seller_ids") else f", SIREN {p['siren']}"
        line(f"{label} : {p['name']}{ids}")
        line(f"{p['street']}, {p['zip']} {p['city']}", gap=24)
    if inv["profile"] == "EN16931":
        for name, qty, price, _cat, rate, total in t["lines"]:
            line(f"{name} : {qty} x {price:.2f} EUR, TVA {rate} %, total {total:.2f} EUR")
    y -= 12
    if inv["allowance"]:
        line(f"Remise : {t['allow']:.2f} EUR")
    for label, v in (("Total HT", t["basis"]), ("TVA", t["tax_total"]), ("Total TTC", t["grand"]),
                     ("Acompte versé", t["prepaid"]), ("Net à payer", t["due"])):
        if label != "Acompte versé" or v:
            line(f"{label} : {v:.2f} EUR")
    if inv["exempt"]:
        line(inv["exempt"])
    c.showPage()
    c.save()
    return out.getvalue()


def xmp(inv, pdfa, fx, level):
    title = f"Facture de test {escape(inv['number'])}"
    body = ""
    if pdfa:
        body += ('<rdf:Description rdf:about="" xmlns:pdfaid="http://www.aiim.org/pdfa/ns/id/">'
                 "<pdfaid:part>3</pdfaid:part><pdfaid:conformance>B</pdfaid:conformance></rdf:Description>")
    body += ('<rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/">'
             f'<dc:title><rdf:Alt><rdf:li xml:lang="x-default">{title}</rdf:li></rdf:Alt></dc:title>'
             "</rdf:Description>"
             '<rdf:Description rdf:about="" xmlns:xmp="http://ns.adobe.com/xap/1.0/">'
             "<xmp:CreateDate>2026-12-15T00:00:00Z</xmp:CreateDate>"
             "<xmp:ModifyDate>2026-12-15T00:00:00Z</xmp:ModifyDate></rdf:Description>")
    if fx:
        ns = "urn:factur-x:pdfa:CrossIndustryDocument:invoice:1p0#"
        body += (f'<rdf:Description rdf:about="" xmlns:fx="{ns}"><fx:DocumentType>INVOICE</fx:DocumentType>'
                 "<fx:DocumentFileName>factur-x.xml</fx:DocumentFileName><fx:Version>1.0</fx:Version>"
                 f"<fx:ConformanceLevel>{level}</fx:ConformanceLevel></rdf:Description>")
        props = "".join(
            f'<rdf:li rdf:parseType="Resource"><pdfaProperty:name>{n}</pdfaProperty:name>'
            "<pdfaProperty:valueType>Text</pdfaProperty:valueType>"
            "<pdfaProperty:category>external</pdfaProperty:category>"
            f"<pdfaProperty:description>{n}</pdfaProperty:description></rdf:li>"
            for n in ("DocumentFileName", "DocumentType", "Version", "ConformanceLevel"))
        body += ('<rdf:Description rdf:about="" xmlns:pdfaExtension="http://www.aiim.org/pdfa/ns/extension/"'
                 ' xmlns:pdfaSchema="http://www.aiim.org/pdfa/ns/schema#"'
                 ' xmlns:pdfaProperty="http://www.aiim.org/pdfa/ns/property#"><pdfaExtension:schemas><rdf:Bag>'
                 '<rdf:li rdf:parseType="Resource"><pdfaSchema:schema>Factur-X PDFA Extension Schema</pdfaSchema:schema>'
                 f"<pdfaSchema:namespaceURI>{ns}</pdfaSchema:namespaceURI><pdfaSchema:prefix>fx</pdfaSchema:prefix>"
                 f"<pdfaSchema:property><rdf:Seq>{props}</rdf:Seq></pdfaSchema:property></rdf:li>"
                 "</rdf:Bag></pdfaExtension:schemas></rdf:Description>")
    return ('<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>\n'
            '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
            + body + '</rdf:RDF></x:xmpmeta>\n<?xpacket end="w"?>').encode()


def build_pdf(inv, xml, t, path):
    opt = inv.get("pdf", {})
    pdfa = opt.get("pdfa", True)
    # The "ordinary PDF" case uses a font that is not embedded and declares no PDF/A.
    pdf = pikepdf.open(io.BytesIO(render(inv, t, "DejaVu" if pdfa else "Helvetica")))
    if "/Info" in pdf.trailer:
        del pdf.trailer["/Info"]
    if pdfa:
        icc = pdf.make_stream(ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
        icc.N = 3
        pdf.Root.OutputIntents = pikepdf.Array([pdf.make_indirect(pikepdf.Dictionary(
            Type=pikepdf.Name.OutputIntent, S=pikepdf.Name.GTS_PDFA1,
            OutputConditionIdentifier=pikepdf.String("sRGB"), DestOutputProfile=icc))])
    meta = pdf.make_stream(xmp(inv, pdfa, opt.get("fx", True), opt.get("level", LEVEL[inv["profile"]])))
    meta.Type, meta.Subtype = pikepdf.Name.Metadata, pikepdf.Name.XML
    pdf.Root.Metadata = meta

    name = opt.get("name", "factur-x.xml")
    default_rel = "Data" if inv["profile"] in ("MINIMUM", "BASICWL") else "Alternative"
    ef = pdf.make_stream(xml)
    ef.Type, ef.Subtype = pikepdf.Name.EmbeddedFile, pikepdf.Name("/text/xml")
    ef.Params = pikepdf.Dictionary(ModDate=pikepdf.String("D:20261215000000Z"), Size=len(xml))
    spec = pdf.make_indirect(pikepdf.Dictionary(
        Type=pikepdf.Name.Filespec, F=pikepdf.String(name), UF=pikepdf.String(name),
        AFRelationship=pikepdf.Name("/" + opt.get("relationship", default_rel)),
        Desc=pikepdf.String("Factur-X XML"), EF=pikepdf.Dictionary(F=ef, UF=ef)))
    pdf.Root.Names = pikepdf.Dictionary(EmbeddedFiles=pikepdf.Dictionary(
        Names=pikepdf.Array([pikepdf.String(name), spec])))
    pdf.Root.AF = pikepdf.Array([spec])
    pdf.save(path, static_id=True, fix_metadata_version=False, min_version="1.7")


FR = "France reform: accepted profile (EN 16931)"


def cases():
    two = [("Prestation de conseil fictive", "2", "150.00", "S", "20"), ("Livre imaginaire", "4", "25.00", "S", "5.5")]
    free = [("Création graphique fictive", "1", "400.00", "E", "0")]
    exempt = "TVA non applicable, art. 293 B du CGI"
    valid = [
        ("V1", "en16931-une-ligne-20", base("TEST-V1"), "EN 16931, one line at 20 %"),
        ("V2", "en16931-deux-taux", base("TEST-V2", lines=two), "EN 16931, two VAT rates (20 % and 5.5 %)"),
        ("V3", "franchise-tva", base("TEST-V3", seller=dict(FRANCHISE), lines=free, exempt=exempt),
         "VAT exemption (category E) with reason art. 293 B CGI"),
        ("V4", "avoir-381", base("TEST-V4", type="381", ref="TEST-V1"), "Credit note (type 381)"),
        ("V5", "acompte", base("TEST-V5", prepaid="100.00"), "Prepaid amount (BT-113)"),
        ("V6", "remise-globale", base("TEST-V6", allowance=("30.00", "S", "20")), "Document level allowance (BT-107)"),
        ("V7", "basic-wl", base("TEST-V7", profile="BASICWL"), "BASIC WL profile"),
        ("V8", "minimum", base("TEST-V8", profile="MINIMUM"), "MINIMUM profile"),
    ]

    def bad(number, **kw):
        return base(number, **kw)

    x3, x4, x5, x6 = bad("TEST-X3"), bad("TEST-X4"), bad("TEST-X5"), bad("TEST-X6")
    c = compute(x3)
    x3["override"] = dict(line_total=c["line_total"] + 10, basis=c["basis"] + 10,
                          grand=c["grand"] + 10, due=c["due"] + 10)
    c = compute(x4)
    x4["override"] = dict(basis=c["basis"] + 10, grand=c["grand"] + 10, due=c["due"] + 10)
    c = compute(x5)
    x5["override"] = dict(tax_total=c["tax_total"] + 1, grand=c["grand"] + 1, due=c["due"] + 1)
    c = compute(x6)
    x6["override"] = dict(grand=c["grand"] + D("0.01"), due=c["due"] + D("0.01"))
    x7 = bad("TEST-X7", prepaid="100.00")
    x7["override"] = dict(due=compute(x7)["grand"])
    x8 = bad("TEST-X8")
    c = compute(x8)
    x8["tax_override"] = {0: c["tax"][0]["amount"] + 2}
    x8["override"] = dict(tax_total=c["tax_total"] + 2, grand=c["grand"] + 2, due=c["due"] + 2)

    xmlbad = [
        ("X1", "numero-vide", bad(""), "BR-02", "Empty invoice number"),
        ("X2", "vendeur-sans-nom", bad("TEST-X2", seller=dict(SELLER, name="")), "BR-06", "Empty seller name"),
        ("X3", "somme-des-lignes", x3, "BR-CO-10", "Sum of line amounts is 10.00 too high"),
        ("X4", "total-ht", x4, "BR-CO-13", "Total without VAT is 10.00 too high"),
        ("X5", "total-tva", x5, "BR-CO-14", "Total VAT differs by 1.00 from the VAT breakdown"),
        ("X6", "ttc-un-centime", x6, "BR-CO-15", "Total with VAT is 0.01 too high"),
        ("X7", "acompte-non-deduit", x7, "BR-CO-16", "Prepaid amount not deducted from amount due"),
        ("X8", "tva-par-taux", x8, "BR-CO-17", "VAT of one rate is 2.00 too high (the rule tolerates up to 1)"),
        ("X9", "exoneration-sans-motif",
         bad("TEST-X9", seller=dict(FRANCHISE), lines=free), "BR-E-10", "Exemption without a reason"),
        ("X10", "vendeur-sans-identifiant",
         bad("TEST-X10", seller=dict(FRANCHISE), lines=free, exempt=exempt, no_seller_ids=True),
         "BR-CO-26", "Seller has no identifier, legal registration or VAT number"),
    ]
    pdfbad = [
        ("P1", "pdf-ordinaire", bad("TEST-P1", pdf={"pdfa": False}), "BR-HYBRID-02", "Fatal",
         "Ordinary PDF instead of PDF/A-3"),
        ("P2", "xmp-facturx-absent", bad("TEST-P2", pdf={"fx": False}), "BR-HYBRID-03", "Fatal",
         "Factur-X XMP metadata and extension schema are missing"),
        ("P3", "nom-du-xml", bad("TEST-P3", pdf={"name": "facture.xml"}), "BR-HYBRID-13", "Fatal",
         "XML attached as facture.xml instead of factur-x.xml"),
        ("P4", "profil-xmp", bad("TEST-P4", pdf={"level": "BASIC"}), "BR-HYBRID-15", "Warning",
         "XMP says BASIC, XML is EN 16931"),
        ("P5", "minimum-alternative",
         bad("TEST-P5", profile="MINIMUM", pdf={"relationship": "Alternative"}), "BR-HYBRID-11", "Warning",
         "MINIMUM attached with AFRelationship Alternative instead of Data"),
    ]
    return valid, xmlbad, pdfbad


def main():
    valid, xmlbad, pdfbad = cases()
    manifest = []

    def emit(folder, cid, slug, inv, **info):
        d = ROOT / folder
        d.mkdir(exist_ok=True)
        xml, t = build_xml(inv)
        stem = f"{cid}-{slug}"
        (d / f"{stem}.xml").write_bytes(xml)
        build_pdf(inv, xml, t, d / f"{stem}.pdf")
        rule = info["targetRule"]
        if rule:
            info["source"] = ("Factur-X 1.07.2 specification, hybrid document rules (BR-HYBRID), p. 91"
                              if rule.startswith("BR-HYBRID") else "Factur-X 1.10 EN16931 Schematron")
        manifest.append({"id": cid, "pdf": f"{folder}/{stem}.pdf", "xml": f"{folder}/{stem}.xml",
                         "profile": LEVEL[inv["profile"]], **info})

    for cid, slug, inv, title in valid:
        fr = {"V7": "tolerated until 2027-09-01 (BASIC WL)",
              "V8": "no (MINIMUM profile)"}.get(cid, "yes (profile and BR-FR rules; no platform tested)")
        emit("valid", cid, slug, inv, title=title, targetRule=None, severity=None,
             expected={"formatConformant": True}, frenchReform=fr)
    for cid, slug, inv, rule, title in xmlbad:
        emit("invalid-xml", cid, slug, inv, title=title, targetRule=rule, severity="Fatal",
             expected={"formatConformant": False}, frenchReform="no (format error)")
    for cid, slug, inv, rule, sev, title in pdfbad:
        fr = "no (format error)" if sev == "Fatal" else "not determined by these tools"
        if inv["profile"] == "MINIMUM":
            fr = "no (MINIMUM profile)"
        emit("invalid-pdf", cid, slug, inv, title=title, targetRule=rule, severity=sev,
             expected={"formatConformant": sev != "Fatal"}, frenchReform=fr)
    (ROOT / "manifest.json").write_text(json.dumps({
        "name": "Factur-X test invoices", "facturXVersion": "1.10 (ZUGFeRD 2.6)",
        "generated": "2026-12-23", "licence": {"invoices": "CC0-1.0", "scripts": "MIT"},
        "files": manifest}, ensure_ascii=False, indent=2) + "\n")
    print(len(manifest), "cases written")


if __name__ == "__main__":
    main()

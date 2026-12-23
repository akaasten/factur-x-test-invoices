# Factur-X 1.10 (ZUGFeRD 2.6) test invoices

23 fictitious invoices: 8 valid and 15 deliberately faulty. Each one comes as a PDF with its XML next to it. Profiles covered: EN 16931, BASIC WL and MINIMUM.

*[Version française plus bas](#factures-de-test-factur-x-110-zugferd-26).*

## Layout

- `valid/`: V1 to V8 (one line, two VAT rates, VAT exemption, credit note, down payment, document discount, BASIC WL, MINIMUM).
- `invalid-xml/`: X1 to X10, one targeted data error per file (rules BR-02, BR-06, BR-CO-10, 13, 14, 15, 16, 17, 26 and BR-E-10).
- `invalid-pdf/`: P1 to P5, one error in the PDF container or in its link with the XML (BR-HYBRID rules).
- `manifest.json`: for each file, the `expected` result, what the tools reported (`observed`), the `triggeredRules` and `frenchReform`. Text values are in French.

P4 and P5 only raise a warning, so the set counts them as compliant. Company names, French company numbers (SIREN) and amounts are invented.

## What was run

veraPDF 1.30.4 (PDF/A-3b), Mustang-CLI 2.27.0, the XSD and Schematron files of the Factur-X 1.10 package, the French BR-FR rules published by Akretion (commit `a83409fa`), our own partial PDF/XML link checks in `scripts/check.py`, and [facturx-validator-mcp](https://github.com/akaasten/facturx-validator-mcp) at commit `99542f5`. The full result table is in the French section below.

To replay: install `scripts/requirements.txt`, set `JAVA_HOME`, `VERAPDF`, `MUSTANG`, `FX110` (and optionally `BRFR`), then run `python scripts/check.py`. You need the `schema/` and `xslt/` folders of the Factur-X 1.10 package and DejaVu Sans; they are not included here.

## Limits

- No BASIC, EXTENDED, XRechnung or Order-X invoice.
- No accredited e-invoicing platform was tested. Passing this set does not show that a platform will accept an invoice.
- The BR-HYBRID rules come from specification 1.07.2, not 1.10.
- The results use the Schematron of the Factur-X 1.10 package, not CEN 1.3.17.
- PDF/XML link checks cover rules 02, 03, 11, 13, 14 and 15 only.
- facturx-validator-mcp looks for the XML anywhere in the PDF. It does not check that this XML comes from the attachment whose name it checks.

## Licences

Invoices and `manifest.json`: CC0 1.0 (`LICENSE-CC0.txt`). Scripts: MIT (`scripts/LICENSE`). The DejaVu font embedded in the PDFs keeps its own licence (`LICENSE-DejaVu.txt`).

## Related

- Validator: [facturx-validator-mcp](https://github.com/akaasten/facturx-validator-mcp)
- Online check: [checkfacturx.app](https://checkfacturx.app)

---

# Factures de test Factur-X 1.10 (ZUGFeRD 2.6)

23 factures fictives : 8 valides et 15 volontairement fautives. Chaque fichier existe en PDF, avec son XML à côté. `manifest.json` donne pour chacun la règle visée, le résultat annoncé et ce que les outils ont renvoyé.

## Contenu

- `valid/` : V1 à V8 (une ligne, deux taux, franchise, avoir, acompte, remise globale, BASIC WL, MINIMUM).
- `invalid-xml/` : X1 à X10, une erreur visée par fichier dans les données.
- `invalid-pdf/` : P1 à P5, une erreur dans l'enveloppe PDF ou dans son lien avec le XML.
- `manifest.json` : `expected`, `observed`, `triggeredRules`, `frenchReform`.

Les noms, les SIREN (995510211, 997567227, 998367577) et les montants sont inventés.

## Rejouer

Il faut Python, Java, veraPDF, Mustang-CLI, les dossiers `schema/` et `xslt/` du paquet Factur-X 1.10 et la police DejaVu Sans.

```
pip install -r scripts/requirements.txt
export JAVA_HOME=... VERAPDF=... MUSTANG=... FX110=... BRFR=...
python scripts/check.py      # compare avec manifest.json, sortie 1 au moindre écart
python scripts/generate.py   # régénère les fichiers
```

`BRFR` est facultatif. Les PDF régénérés ne sont pas identiques à l'octet près (le profil couleur ICC porte une date).

## Outils utilisés

- veraPDF 1.30.4, profil PDF/A-3b.
- Mustang-CLI 2.27.0.
- XSD et Schematron (XSLT) du paquet Factur-X 1.10.
- Règles françaises BR-FR : XSLT publié par Akretion, commit `a83409fa`.
- [facturx-validator-mcp](https://github.com/akaasten/facturx-validator-mcp), commit `99542f5` (l'ancienne version publique était `9e86343`), en ligne de commande, sur les PDF. Il n'est pas rejoué par `check.py`.
- Liens PDF/XML (BR-HYBRID) : notre propre code dans `check.py`, écrit d'après la spécification 1.07.2 (p. 91). Il ne couvre que les règles 02, 03, 11, 13, 14 et 15.

## Résultats du 23/12/2026

| Fichier | Annoncé | veraPDF 3b | Mustang (global / PDF / XML, sortie) | XSD | Schematron FX 1.10 | Liens PDF/XML | BR-FR | facturx-validator-mcp |
|---|---|---|---|---|---|---|---|---|
| V1-en16931-une-ligne-20 | conforme | conforme | valide / valide / valide, 0 | valide | aucune | aucune | aucune | accepté |
| V2-en16931-deux-taux | conforme | conforme | valide / valide / valide, 0 | valide | aucune | aucune | aucune | accepté |
| V3-franchise-tva | conforme | conforme | valide / valide / valide, 0 | valide | aucune | aucune | aucune | accepté |
| V4-avoir-381 | conforme | conforme | valide / valide / valide, 0 | valide | aucune | aucune | aucune | accepté |
| V5-acompte | conforme | conforme | valide / valide / valide, 0 | valide | aucune | aucune | aucune | accepté |
| V6-remise-globale | conforme | conforme | valide / valide / valide, 0 | valide | aucune | aucune | aucune | accepté |
| V7-basic-wl | conforme | conforme | valide / valide / valide, 0 | valide | aucune | aucune | aucune | accepté |
| V8-minimum | conforme | conforme | valide / valide / valide, 0 | valide | aucune | aucune | BR-FR-05, BR-FR-12, BR-FR-13 | accepté |
| X1-numero-vide | non conforme (BR-02, Fatal) | conforme | invalide / valide / invalide, 255 | valide | BR-02, PEPPOL-EN16931-R008 | aucune | BR-FR-02 | refusé (MISSING_BT_1) |
| X2-vendeur-sans-nom | non conforme (BR-06, Fatal) | conforme | invalide / valide / invalide, 255 | valide | BR-06, PEPPOL-EN16931-R008 | aucune | aucune | refusé (MISSING_BT_27) |
| X3-somme-des-lignes | non conforme (BR-CO-10, Fatal) | conforme | invalide / valide / invalide, 255 | valide | BR-CO-10 | aucune | aucune | refusé (LINE_TOTAL_MISMATCH) |
| X4-total-ht | non conforme (BR-CO-13, Fatal) | conforme | invalide / valide / invalide, 255 | valide | BR-CO-13 | aucune | aucune | refusé (ARITHMETIC_MISMATCH_TAX_BASIS) |
| X5-total-tva | non conforme (BR-CO-14, Fatal) | conforme | invalide / valide / invalide, 255 | valide | BR-CO-14 | aucune | aucune | refusé (VAT_TOTAL_MISMATCH) |
| X6-ttc-un-centime | non conforme (BR-CO-15, Fatal) | conforme | invalide / valide / invalide, 255 | valide | BR-CO-15 | aucune | aucune | refusé (ARITHMETIC_MISMATCH_HT_TVA_TTC) |
| X7-acompte-non-deduit | non conforme (BR-CO-16, Fatal) | conforme | invalide / valide / invalide, 255 | valide | BR-CO-16 | aucune | aucune | refusé (ARITHMETIC_MISMATCH_DUE_PAYABLE) |
| X8-tva-par-taux | non conforme (BR-CO-17, Fatal) | conforme | invalide / valide / invalide, 255 | valide | BR-CO-17, BR-S-09 | aucune | aucune | refusé (VAT_CATEGORY_MISMATCH) |
| X9-exoneration-sans-motif | non conforme (BR-E-10, Fatal) | conforme | invalide / valide / invalide, 255 | valide | BR-E-10 | aucune | aucune | refusé (MISSING_EXEMPTION_REASON) |
| X10-vendeur-sans-identifiant | non conforme (BR-CO-26, Fatal) | conforme | invalide / valide / invalide, 255 | valide | BR-CO-26 | aucune | BR-FR-10 | refusé (MISSING_SELLER_ID) |
| P1-pdf-ordinaire | non conforme (BR-HYBRID-02, Fatal) | échec 6.2.11.4.1-1, 6.2.4.3-4, 6.6.4-1 | valide / invalide / valide, 0 | valide | aucune | BR-HYBRID-02 | aucune | accepté |
| P2-xmp-facturx-absent | non conforme (BR-HYBRID-03, Fatal) | conforme | valide / invalide / valide, 0 | valide | aucune | BR-HYBRID-03 | aucune | refusé (PDF_XMP_FACTURX_MISSING) |
| P3-nom-du-xml | non conforme (BR-HYBRID-13, Fatal) | conforme | invalide / valide / -, 255 | valide | aucune | BR-HYBRID-13, BR-HYBRID-14 | aucune | refusé (PDF_ATTACHMENT_NAME) |
| P4-profil-xmp | conforme (BR-HYBRID-15, Warning) | conforme | valide / valide / valide, 0 | valide | aucune | BR-HYBRID-15 | aucune | accepté |
| P5-minimum-alternative | conforme (BR-HYBRID-11, Warning) | conforme | valide / valide / valide, 0 | valide | aucune | BR-HYBRID-11 | BR-FR-05, BR-FR-12, BR-FR-13 | accepté |

## Écarts constatés

- **Mustang, P1 et P2** : la section PDF est « invalide », mais le statut global reste « valide » avec une sortie 0. Un script qui lit seulement le code de sortie laisse passer ces deux fichiers.
- **Mustang, P4 et P5** : rien n'est signalé (profil XMP différent du XML, `AFRelationship` interdit en MINIMUM).
- **Mustang, P3** : refusé, mais parce qu'il ne trouve pas le XML.
- **veraPDF** : ne contrôle que le PDF/A. Il ne voit que P1.
- **V8 et P5 (MINIMUM)** : des règles BR-FR échouent, ce qui est attendu. Ce profil ne suffit pas pour la réforme française.
- **facturx-validator-mcp (`99542f5`)** : accepte encore P1, P4 et P5. P1 passe parce que le PDF/A n'est pas contrôlé ; le profil XMP (P4) et `AFRelationship` (P5) ne sont pas comparés, et le jeu classe ces deux fichiers « conforme (Warning) ». Il accepte les 8 valides.
- **facturx-validator-mcp, ancienne version (`9e86343`)** : accepte 10 des 15 fichiers fautifs (X3, X5, X6, X8, X9, P1 à P5).

## Limites

- Ni BASIC, ni EXTENDED, ni XRechnung, ni Order-X.
- facturx-validator-mcp cherche le XML dans tout le PDF. Il ne vérifie pas qu'il vient de la pièce jointe dont il contrôle le nom.
- Aucune plateforme agréée n'a été testée.
- Les règles BR-HYBRID viennent de la spécification 1.07.2 : la 1.10 se télécharge contre une adresse email, que nous n'avons pas donnée.
- La demande initiale citait le Schematron CEN 1.3.17. Les résultats ci-dessus utilisent celui du paquet Factur-X 1.10.
- [CheckFacturX](https://checkfacturx.app) (en ligne depuis le 23/12/2026) lit le XMP Factur-X, `AFRelationship` et la déclaration PDF/A-3, mais ne contrôle ni le respect réel du PDF/A-3, ni le XSD, ni le Schematron EN 16931 complet.

## Licences

Factures (`valid/`, `invalid-xml/`, `invalid-pdf/`, `manifest.json`) : CC0 1.0, voir `LICENSE-CC0.txt`. Scripts : MIT, voir `scripts/LICENSE`. La police DejaVu incorporée dans les PDF garde sa propre licence (`LICENSE-DejaVu.txt`).

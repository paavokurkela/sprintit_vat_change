<!-- BEGIN CENTRAL ODOO POLICY: managed by odoo-development-policy -->

# Pakollinen Git-käytäntö

Noudata seuraavia sääntöjä AINA kaikessa projektin moduulikehityksessä.

## Haararakenne

- main: viimeisin hyväksytty ja tuotantoon asennettu versio.
- dev: kehitys ja testaus.
- feature/*: yksittäisten toimintojen kehitys.
- release/*: tuotantopäivitysten asennuspaketit.
- migration/*: palvelinsiirtojen tilannekuvat ja varmistukset.

## Toimintaperiaatteet

- Jokaisella moduulilla on oma yksityinen GitHub-repository.
- Kehitystä ei tehdä suoraan main-haaraan.
- Muutokset testataan testipalvelimella ennen tuotantopäivitystä.
- Ennen tuotantopäivitystä otetaan varmennettu varmuuskopio.
- Onnistuneen tuotantopäivityksen jälkeen main päivitetään aina vastaamaan tuotantoversiota.
- GitHubin ja tuotantopalvelimen koodin vastaavuus varmistetaan jokaisen tuotantopäivityksen jälkeen.
- Moduulin versionumero päivitetään jokaisen julkaisun yhteydessä.
- Muutokset, testitulokset ja julkaisut dokumentoidaan.
- Git-historiaa ei ylikirjoiteta.
- Tuotantopalvelimella ei tehdä dokumentoimattomia koodimuutoksia.
- Salaisuuksia tai asiakasdataa ei tallenneta GitHubiin.
- Sama Git-käytäntö ylläpidetään kaikkien repositorioiden AGENTS.md-tiedostoissa.
- Codexia tai sen käyttökiintiötä kuluttavia työkaluja ei käytetä ilman käyttäjän nimenomaista lupaa.

Ohje on pysyvä ja velvoittava kaikissa projektin keskusteluissa ja kehitystehtävissä.

<!-- END CENTRAL ODOO POLICY -->

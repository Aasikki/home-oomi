[![Validate](https://github.com/Aasikki/home-oomi/actions/workflows/validate.yaml/badge.svg)](https://github.com/Aasikki/home-oomi/actions/workflows/validate.yaml)
[![Validate with hassfest](https://github.com/Aasikki/home-oomi/actions/workflows/hassfest.yaml/badge.svg)](https://github.com/Aasikki/home-oomi/actions/workflows/hassfest.yaml)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Aasikki&repository=home-oomi&category=integration)


# [FIN] OmaOomi Home Assistantille

Hakee sähkönkulutustiedot OmaOomi-verkkopalvelusta ([omaoomi.fi](https://omaoomi.fi)) ja tuo ne Home Assistantiin.

## Ominaisuudet

- Tuntikohtainen sähkönkulutus, päivitys 15 minuutin välein.
- Neljä sensoria: **Sähkönkulutus yhteensä** (kasvava kokonaissumma), **Sähkönkulutus tänään** (päivän kulutus tähän mennessä), **Sähkökustannus yhteensä** ja **Sähkökustannus tänään**.
- Pitkän aikavälin tilastot kulutuksesta ja kustannuksesta, joita voi käyttää Energia-kojelaudassa ja kaavioissa. Historia tuodaan automaattisesti kaikilta vuosilta, joilta OmaOomissa on dataa, ja uusi data lisätään päivitysten yhteydessä.
- Mittauspisteen valinta pudotusvalikosta osoitteen mukaan.

## Asennus

1. Mene `Asetukset` > `Marketplace`.
2. Valitse oikeasta yläkulmasta `Lisää linkistä`.
3. Lisää `GitHub-linkki` kohtaan tämän repositorion osoite: `https://github.com/Aasikki/home-oomi`
4. Valitse `Lisää`.

Repositorio ilmestyy tämän jälkeen listaan. Valitse repositorio listasta avataksesi sen sivun, ja asenna se.

## Energia-kojelauta

`Asetukset -> Kojelaudat -> Energia -> Sähköverkko -> Lisää kulutus` ja valitse **OmaOomi electricity consumption**. Tilastot päivittyvät automaattisesti.

## Huomautus

OmaOomi on epävirallinen, yhteisön tekemä integraatio. Se ei ole millään tavalla yhteydessä Oomiin eikä sen tuotteisiin tai palveluihin, eikä Oomi tue tai hyväksy sitä.

- Integraatio käyttää OmaOomi-verkkopalvelun sisäistä rajapintaa, jota Oomi ei dokumentoi. Rajapinta voi muuttua ilman ilmoitusta, jolloin integraatio voi lakata toimimasta.
- Kulutustiedot päivittyvät Oomin palveluun ja täten myös Home Assistanttiin viiveellä.
- Sähköposti ja salasana tallennetaan Home Assistantin kokoonpanotietoihin.
- Tämä ei ole virallinen tuote. Käytä omalla vastuulla.

<br>

# [ENG] OmaOomi for Home Assistant

Fetches electricity consumption data from the OmaOomi web service ([omaoomi.fi](https://omaoomi.fi)) and brings it into Home Assistant.

## Features

- Hourly electricity consumption, updated every 15 minutes.
- Four sensors: **Total electricity consumption** (running total), **Electricity consumption today** (consumption so far today), **Total electricity cost** and **Electricity cost today**.
- Long-term statistics for consumption and cost, for the Energy dashboard and graphs. History is imported automatically for every year OmaOomi has data for, and new data is added on each update.
- Choose the metering point from a dropdown that shows its address.

## Installation

1. Go to `Settings` > `Marketplace`.
2. In the upper-right corner, select `Add from link`.
3. Under `GitHub link`, enter the address of this repository: `https://github.com/Aasikki/home-oomi`
4. Select `Add`.

The repository then appears in the list. Select the repository to open its page, then install it.

## Energy dashboard

`Settings -> Dashboards -> Energy -> Electricity grid -> Add consumption` and choose **OmaOomi electricity consumption**. The statistics update automatically.

## Disclaimer

OmaOomi is not affiliated with, endorsed by, or supported by Oomi. The "Oomi" and "OmaOomi" names and logos belong to their respective owners and are used solely to identify the service this integration connects to.

- The integration uses OmaOomi's internal web API, which Oomi does not document. The API can change without notice, and the integration may stop working when it does.
- Consumption data updates to Oomi's service—and consequently to Home Assistant—with a delay.
- Your email address and password are stored in the Home Assistant config entry.
- This is not an official product. Use it at your own risk.

# Nikon cenu trekeris

Katru dienu nolasa Nikon, Canon un Sony fototehnikas cenas interneta veikalos, krāj vēsturi un parāda to lapā ar grafikiem. Viss darbojas GitHub vidē; atsevišķs serveris nav vajadzīgs.

- **Izvēlne Nikon / Canon / Sony** lapas augšā; lapa vienmēr atveras ar Nikon
- **Canon (188) un Sony (461):** bezspoguļa kameras un kompaktkameras bez komplektiem, ražotāja RF vai E/FE objektīvi un citu ražotāju objektīvi, ko pārdod vismaz divi no šiem veikaliem. Spoguļkameru un EF tehnikas nav
- **Nikon (465):** Nikon Z kameras (bez objektīva), Nikkor Z objektīvi, citu ražotāju objektīvi ar Z bajonetu (Viltrox, Sigma, Tamron, Laowa, TTArtisan, Voigtländer u. c.), adapteri un starpgredzeni
- **11 veikali:** mpPhoto, Master Foto, Pro-mix.lv, Sony Center (center.lv), Dateks.lv, FotoFoto.lt, Foto Erhardt; preces no valstīm ārpus ES ieved E-Infinity, CamerasDori un ražotāju veikali Laowa (venuslens.net) un Viltrox (viltrox.com). Ne katrā ir visas preces
- **Paziņojumi:** ja cena krītas par 5 % vai vairāk, vai ir vismaz 1 % zem līdzšinējā minimuma, repozitorijā tiek izveidots "Issue". GitHub par to var atsūtīt e-pastu.

## Uzstādīšana

1. Izveido GitHub repozitoriju ar zaru `main` un ievieto tajā visus failus, arī slēpto mapi `.github`.
2. **Settings → Pages → Source:** izvēlies **GitHub Actions**. Bezmaksas GitHub plānā Pages darbojas tikai publiskam repozitorijam.
3. **Actions → Cenu savākšana → Run workflow**, lai palaistu pirmo reizi. Pēc tam tas notiek katru dienu ap 06:23 (vasarā 07:23); GitHub mēdz kavēties.

Lapas adrese būs `https://<lietotājs>.github.io/<repozitorijs>/`.

## Kā pievienot preci vai veikalu

Papildini `config.yaml`; faila sākumā ir paskaidrots katrs lauks. Precei vajag nosaukuma pazīmi (`match`), aptuveno cenu (`ref`) un produktu lapu adreses. Veikalam vajag nolasīšanas veidu (`strategy`); parasti der `jsonld` vai `meta`. Pēc izmaiņu saglabāšanas cenas tiek savāktas uzreiz.

Nikon preces ir `config.yaml`, Canon un Sony preces ir `katalogs/canon.yaml` un `katalogs/sony.yaml` ar tādiem pašiem laukiem; tur `match` ir atslēga no `tracker/mounts.py`, piemēram, `r6 ii` vai `24-70 f2.8 ii`.

Nikon sarakstā citu ražotāju objektīviem `match` ir atslēga, ko no veikala nosaukuma izveido `tracker/zmount.py`, piemēram, `viltrox 35 f1.8 ii`. Ja vairāki veikali vienu objektīvu raksta dažādi, atslēga tik un tā ir viena.

## Kur ir dati

- `data/prices.csv`: visa vēsture. Viena rinda ir laika posms (`first`-`last`), kurā cena un pieejamība veikalā nemainījās.
- `data/status.json`: pēdējās palaišanas laiks un kļūdas. Tās redzamas arī lapas apakšā, veikalu tabulā.
- `docs/index.html`: gatavā lapa. To katrreiz pārbūvē no `tracker/sablons.html`, tāpēc labo veidni, nevis šo failu.

## Poga "Atjaunot"

Tā palaiž savākšanu no lapas. Pirmajā reizē jāievada GitHub atslēga, kam ir tikai šī repozitorija Actions atļauja; tā glabājas tikai tavā pārlūkā. Bez atslēgas to pašu var izdarīt GitHub sadaļā Actions.

## Kā cenas tiek pārbaudītas

Pirms ierakstīšanas trekeris salīdzina preces nosaukumu un cenu ar `config.yaml`. Komplekti, lietotas preces un neticamas cenas netiek ierakstītas. Ja prece veikalā nav nolasīta 7 dienas, tās cena vairs neskaitās zemākā.

## Ierobežojumi

- Laowa un Viltrox veikalu cenas ir dolāros. Vēsturē glabājas veikala cena USD, bet lapā tā pārrēķināta pēc jaunākā ECB kursa (Laowa: arī ar 21 % PVN). Muita var būt papildus.
- Tiek ņemta lapā publiski redzamā cena. Lojalitātes programmu cenas, kuponi un piegāde nav ieskaitīti.
- Trekeris ievēro `robots.txt` un pauzes, un neapiet robotu aizsardzību. Tāpēc nav iekļauti 1a.lv, KurPirkt.lv, B&H Photo, Smartech.ee un MPB, bet 220.lv, RD Electronics, Photopoint un AiO.lv ir sagatavoti `config.yaml` un izslēgti (`enabled: false`), jo GitHub serverus noraida.
- Ja veikals maina lapas uzbūvi vai produkta adresi, attiecīgais ieraksts jāatjauno `config.yaml`.

## Darbināšana savā datorā

```bash
pip install -r requirements.txt pytest
python -m tracker                      # savākt cenas un pārbūvēt docs/index.html
python -m pytest                       # testi

```

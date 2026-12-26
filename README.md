# Nikon cenu trekeris

Katru dienu nolasa Nikon fototehnikas cenas interneta veikalos, krāj vēsturi un parāda to lapā ar grafikiem. Viss darbojas GitHub vidē; atsevišķs serveris nav vajadzīgs.

- **9 preces:** Z50II, Z5II, Z6III, Zf, Z8, Z9, ZR, Nikkor Z 24-120mm f/4 S, Nikkor Z 180-600mm f/5.6-6.3 VR
- **4 veikali:** mpPhoto, Master Foto, FotoFoto.lt un Foto Erhardt (Vācija); ne katrā ir visas preces
- **Paziņojumi:** ja cena krītas par 5 % vai vairāk, vai ir vismaz 1 % zem līdzšinējā minimuma, repozitorijā tiek izveidots "Issue". GitHub par to var atsūtīt e-pastu.

## Uzstādīšana

1. Izveido GitHub repozitoriju ar zaru `main` un ievieto tajā visus failus, arī slēpto mapi `.github`.
2. **Settings → Pages → Source:** izvēlies **GitHub Actions**. Bezmaksas GitHub plānā Pages darbojas tikai publiskam repozitorijam.
3. **Actions → Cenu savākšana → Run workflow**, lai palaistu pirmo reizi. Pēc tam tas notiek katru dienu ap 06:23 (vasarā 07:23); GitHub mēdz kavēties.

Lapas adrese būs `https://<lietotājs>.github.io/<repozitorijs>/`.

## Kā pievienot preci vai veikalu

Papildini `config.yaml`. Precei vajag nosaukuma izteiksmi (`match`), ticamu cenu robežas (`range`) un produktu lapu adreses. Veikalam vajag nolasīšanas veidu (`strategy`); parasti der `jsonld` vai `meta`. Pēc izmaiņu saglabāšanas cenas tiek savāktas uzreiz.

## Kur ir dati

- `data/prices.csv`: visa vēsture, viena rinda precei veikalā dienā. `source` ir `auto` trekera nolasītām cenām un `manual` 2026-12-26 sākuma datiem, kas savākti bez trekera.
- `data/status.json`: pēdējās palaišanas laiks un kļūdas. Tās redzamas arī lapas apakšā.

## Kā cenas tiek pārbaudītas

Pirms ierakstīšanas trekeris salīdzina preces nosaukumu un cenu ar `config.yaml`. Komplekti, lietotas preces un neticamas cenas netiek ierakstītas. Ja veikals nav nolasīts 7 dienas, tā cena vairs neskaitās "zemākā tagad".

## Ierobežojumi

- Tiek ņemta lapā publiski redzamā cena. Lojalitātes programmu cenas, kuponi un piegāde nav ieskaitīti.
- Trekeris ievēro `robots.txt` un pauzes, un neapiet robotu aizsardzību. Tāpēc nav iekļauti 1a.lv un KurPirkt.lv, bet 220.lv, RD Electronics, Photopoint un AiO.lv ir sagatavoti `config.yaml` un izslēgti (`enabled: false`), jo GitHub serverus noraida.
- Ja veikals maina lapas uzbūvi vai produkta adresi, attiecīgais ieraksts jāatjauno `config.yaml`.

## Darbināšana savā datorā

```bash
pip install -r requirements.txt pytest
python -m tracker                      # savākt cenas
python -m pytest                       # testi
python -m http.server -d docs 8000     # lapa: http://localhost:8000
```

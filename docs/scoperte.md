# Scoperte sul firmware MECHEN M30

*Versione inglese, di riferimento: [findings.md](findings.md).*

Cosa abbiamo imparato rifacendo l'interfaccia del MECHEN M30 (Actions ATJ2127, schermo 320×240 RGB565). Qui c'è solo quello che non era già documentato nei repository di [averagenative](https://github.com/averagenative/mechen-m30-firmware), [entropiee12](https://github.com/entropiee12/mechen-m30-firmware) e [berkankarakus](https://github.com/berkankarakus/mechen-m30-firmware), oppure che lì era solo un'ipotesi e qui è stato verificato sul lettore.

Offset e numeri valgono per la release MECHEN **2025-06-26** e per la **0.1.0 di entropiee12**. Salvo dove indicato, i file citati sono identici nelle due versioni (`common.sty`, `music.sty`, `mainmenu.sty`, e `music.ap` negli offset indicati). Gli strumenti citati sono in `tools/rework/`.

---

## 1. Decifrare il firmware senza `atjboottool`

Il cifrario del FWU (vedi `tools/fwu_repack.py`) riparte da capo a ogni settore di 512 byte con le stesse parole di chiave k1..k7, e ogni blocco da 32 byte dipende dalla parola 7 cifrata del blocco precedente. Ne seguono due cose:

- un settore di testo in chiaro tutto a zero si cifra, nel primo blocco, nelle parole di chiave stesse (`c[0..6] = k1..k7`, `c[7] = k1 ^ k4`);
- i settori a zero sono i più frequenti del payload.

Quindi la chiave si ricava dal primo blocco più frequente (con il controllo `c[7] == k1 ^ k4`), poi si decifra tutto. `fwu_unpack.py` lo fa e controlla ogni checksum: somma del FWU, intestazione AFI, voce e directory di `FWIMAGE.FW`, ogni file. Decifrando e poi ricifrando con `repack_fw.py` senza modifiche si ottiene un file **identico byte per byte** all'originale. Tutto il lavoro è quindi possibile su Windows, senza Linux né `atjboottool`.

## 2. I file `.sty` contengono anche il layout

Oltre a immagini e testi tradotti, ogni `.sty` con interfaccia ha una tabella di stile:

- il u32 a `0x08` punta a `'sty\0'`, u32 conteggio, u32 directory, u16 altezza, u16 larghezza;
- la directory contiene 11 coppie `{u32 offset, u32 conteggio}`, una per gruppo.

| Gruppo | Record | Contenuto |
|---|---|---|
| 0 | 20 B | **Scene**: a `+12` u16 numero di elementi, u32 puntatore a coppie `{u16 visibile, u16 widget}`, con widget = gruppo×0x1000 + indice |
| 1 | 32 B | **Picture box**: u16, s16 x, s16 y, u8 flag, u8 n, 12×u16 fotogrammi |
| 2 | 20 B | **Testo**: u16, s16 x, s16 y, u16 w, u16 h, s16 x sfondo, s16 y sfondo, u16 sfondo, u16 inchiostro (RGB565), u16 flag |
| 3 | 28 B | **Numero** (es. "3/18"): x, y, w, h, prima cifra, separatore, …, immagine gomma |
| 4 | 36 B | **Tempo**: x, y, w, h, prima cifra, separatore `:`, …, a `+30` l'immagine gomma |
| 5 | 36 B | **Barra di avanzamento**: base, x, y, traccia, colonna piena, colonna vuota |
| 6 | 28 B | **Listbox**, solo in `common.sty` (vedi §3) |

- **Riferimenti alle immagini:** un valore ≥ `0x8000` indica un'immagine di `common.sty` (valore − 0x8000), `0xFFFF` indica nessuna immagine.
- **Sfondo dei testi:** il campo sfondo è un indice di immagine se è minore del numero di immagini del file, altrimenti è un colore RGB565.

Questi campi **si possono modificare** senza cambiare la dimensione del file: posizioni, dimensioni, colore dell'inchiostro, colore o immagine di sfondo. Il tema lo fa con `layout.json`. Lo strumento è `sty_layout.py`.

## 3. Le liste: record listbox di `common.sty`

Il gruppo 6 di `common.sty` contiene 7 stili di lista. Ogni record ha 4 u32 che puntano a intestazione, scrollbar, righe e coda, poi lo sfondo (`0x801A` = `common_26`) e alcuni flag. Le righe sono record da **44 byte**, tutti uguali; **il passo di 30 px lo aggiunge il codice**.

```
s16 ?, pic icona normale, pic icona selezionata, x, y         (icona 26×26 a 5,33)
pic sfondo riga, pic barra selezione, x, y                     (310×29 a 0,31)
pic spunta normale, pic spunta selezionata, x, y               (opzione attiva, a 275,33)
testo x, y, w, h, u16 colore normale, u16 colore selezionato   (C618 / FFFF)
```

| Listbox | Righe | Icona | Testo | Note |
|---|---|---|---|---|
| 0 | 7 | cartella `73`/`75` (brano `74`/`76`) | x 35, w 205 | vista cartelle |
| 1, 2, 5 | 7 | nessuna | x 5, w 205/237 | menu e opzioni con spunta |
| 3 | 7 | numero `57+k`/`50+k` a (0,40) | x 20, w 237 | lista numerata |
| 4 | 6 | nessuna | x 5, y 67 | intestazione a (0,37), righe da y 61, scrollbar `140` |
| 6 | 5 | nessuna | x 5 | usa lo sfondo di riga `131` e la spunta `66` |

- **Scrollbar:** traccia `137` (10×210) a (310,30), cursore `138`. Il cursore alternativo `139` è un pezzo di traccia che cancella la posizione precedente del cursore.
- **Icone:** hanno lo sfondo "cotto" nell'immagine. Quelle della riga selezionata vanno disegnate sul colore della barra di selezione, le altre sul colore di sfondo.
- **Posizione del testo:** spostando `testo x` nei record si sposta il testo di tutte le righe. Il tema lo usa per staccare il testo dalla tacca verde della barra.

Strumenti: `listbox.py` decodifica, `preview_ui.py` ricostruisce le schermate.

## 4. Copie nascoste delle immagini

Subito dopo alcune immagini, i `.sty` contengono una **seconda copia identica** dei pixel che **nessuna voce della tabella elenca**. Il firmware le usa per ridisegnare. Ridipingendo solo l'immagine elencata, la copia resta originale. È così che è comparso il rosso dietro il testo che scorre.

| File | Copia nascosta di | Offset della copia |
|---|---|---|
| `common.sty` | `common_80` barra di selezione 310×29 | `0x4b6cc` |
| `common.sty` | `common_49` 110×20 | `0x3f6f8` |
| `mainmenu.sty` | `mainmenu_17` sfondo del titolo 160×24 | `0x1129c0` |
| `music.sty` | `music_10` sfondo delle righe 129×20 | `0x11bc0` |
| `music.sty` | `music_16` gomma del tempo 64×12 | `0x143f8` |
| `music.sty` | `music_17` barra di avanzamento 231×6 | `0x154cc` |
| `music.sty` | `music_38` gomma del numero 70×12 | `0x19b7c` |
| `playlist.sty` | `playlist_1` 320×3 | `0x1780` |

**Trappola:** la copia di `common_80` (sfondo del testo che scorre nelle liste) viene letta **con una larghezza di riga diversa da 310**. Un'immagine non uniforme, come una barra con una tacca colorata a sinistra, si "spalma" in puntini disposti in diagonale. Questa copia deve quindi essere di **colore uniforme**.

`build_fw.py` riconosce da solo le copie (zona non elencata, subito dopo l'immagine, con byte identici) e le ridipinge insieme all'immagine. Il tema può darle un'immagine dedicata con `<stem>_<i>_twin.ppm`.

## 5. Colori e rettangoli dipinti dal codice

Non tutto lo sfondo arriva da immagini. `music.ap` riempie dei rettangoli con colori fissi, caricati con una coppia MIPS16 `EXTEND + LI v2, imm16` accanto alle coordinate del rettangolo:

| Offset in `music.ap` | Rettangolo | Colore originale | Cosa |
|---|---|---|---|
| `0x3646` | (0, 28, 320×151) | `0x39E7` #3A3D3A | pannello dietro copertina e informazioni |
| `0xea78` | (0, 28, 150×150) | `0x39E7` | zona copertina |
| `0x2f36` | (0, 28, 150×150) | `0x528A` #525152 | zona copertina nella schermata dei testi |
| `0x3610` | barra in alto | `0x18C3` #191819 | (già il colore di sfondo) |

Nell'originale le barre dietro le righe (`music_10`) e le icone avevano lo stesso grigio del pannello, quindi non si vedeva nulla. Con un tema scuro bisogna cambiare anche queste costanti: il tema lo fa con `binpatch`, che controlla i byte originali prima di scrivere.

**Come trovarle:** `mips16_find.py li <fw> 0x39e7` elenca i caricamenti di un valore; `mips16_find.py ctx <file> <offset>` mostra le costanti vicine (x, y, w, h). Un colore RGB565 si codifica come `EXTEND (imm[10:5]<<5 | imm[15:11])` seguito da `LI rx, imm[4:0]`.

Nelle app delle liste (browser, impostazioni, libreria) non c'è nessun colore rosso fisso: lì il rosso arrivava solo dalle immagini e dalle loro copie nascoste.

## 6. Menu principale

- **Immagini e scene:** sei immagini 320×211 a (0,29), una per voce selezionata, nell'ordine della ghiera originale: Musica `19`, Impostazioni `23`, Riproduzione `0`, Preferiti `22`, Equalizzatore `21`, Cartelle `15`. `mainmenu_20` (320×176, arancione) non è usata (§12b). La barra in alto è `mainmenu_1` (320×29).
- **Riquadri del titolo disallineati:** il nome della voce lo scrive il firmware in riquadri che nell'originale **non sono uguali per tutte le voci**. Musica ha (80,4) 160×20, Preferiti e Impostazioni (82,0) 160×24, le altre (80,0) 160×24. Il nome quindi salta di 2 px tra una voce e l'altra. Il tema li uniforma a (80,3) 160×24, con lo sfondo spostato allo stesso modo.
- **Fascia ridipinta:** a ogni scatto della rotella il firmware ridipinge per un attimo una fascia alta circa 24 px **subito sotto la barra** (y 29–53), prima dell'immagine nuova. Probabilmente è lo sfondo del titolo (160×24) o la sua copia. Sul lettore appare come una linea scura sopra qualunque cosa chiara stia lì. Il tema lascia quella fascia sempre a colore di sfondo, e il generatore si rifiuta di disegnarci sopra.
- **Ordine di disegno:** prima arriva l'immagine nuova, scritta progressivamente (in video si vedono due icone sovrapposte), poi il titolo. Non c'è animazione.
- **Elementi nascosti:** la fascia y 185–209 contiene riquadri di testo nascosti con sfondo `#191819`. Una prova diagnostica ha mostrato che durante la normale navigazione non vengono disegnati.

## 6b. Equalizzatore (`mainmenu.sty`, scena 9)

- **Grafico:** picture box 8 a (0,24), 320×150. Fotogrammi `2`–`8` per i preset, `9` vuoto per il personalizzato.
- **Binari:** 7, centrati a x = 46 + 40·k.
- **Cursori:** centri misurati sui preset originali, in coordinate del grafico: +6 → 16, +5 → 28, +4 → 38, +2 → 60, 0 → 78, −2 → 100, −4 → 122.
- **Preset personalizzato:** il codice incolla il cursore `mainmenu_10` (17×10) centrato sul binario e, quando lo sposta, **cancella con `mainmenu_13`** (17×10, un ritaglio del binario). Ritaglio e binari devono quindi coincidere al pixel. Una linea orizzontale che attraversi i binari verrebbe interrotta dalla toppa: il tema disegna la linea dello 0 dB solo tra un binario e l'altro.
- **Barra in basso:** `mainmenu_11` (320×66) a (0,174), con frequenze e frecce. È anche lo sfondo del nome del preset (testo 17 a (50,204) 220×24).
- **Indicatore della banda selezionata:** `mainmenu_12` (9×9, nell'originale una freccina verso il basso) con la sua gomma `mainmenu_14` (10×9), disegnati dal codice. Misurato sul lettore: stanno a x = centro del binario − 5, y = cima del grafico + 1. Il centro dell'indicatore è quindi la colonna 5 dell'immagine, non la 4. La gomma, quando la selezione si sposta, cancella le righe 1–9 del grafico sopra la banda lasciata: i binari devono partire da y ≥ 10, altrimenti restano con la cima mangiata (il tema li fa partire da y 11).

## 7. Schermata di riproduzione (`music.sty`)

| Elemento | Posizione |
|---|---|
| Copertina o segnaposto | `music_0` 150×150 a (0,28). La copertina vera viene disegnata sopra |
| Icone delle righe (20×20) | a x 160: titolo `37` (y 40), artista `3` (75), album `2` (111), quarta riga `4` (147) |
| Testi delle righe | a x 190, 129×20, ripuliti con `music_10` (e la sua copia nascosta quando il testo scorre) |
| Numero del brano | (45,181); cifre `music_18`–`27` (8×12), separatore `/` `music_36`, gomma `music_38` |
| Tempi | (70,202) e (235,202), formato **h:mm:ss**; separatore `:` `music_5`, gomma `music_16` |
| Barra di avanzamento | (70,220): base `music_17` 231×6, poi colonne 1×6 `music_31` (piena) e `music_32` (vuota) |
| Pulsante | picture box 4 a (15,197): fotogrammi `30` play, `29` pausa, `8`, `7` |
| Ripetizione | (90,3), fotogrammi `15,14,12,13,11` (normale, uno, tutto, intro, cartella) |
| Shuffle | (65,3): `34` spento, `35` acceso |
| Preset EQ | `music_6` (124×24, con la scritta "EQ:" dentro l'immagine) a (115,0); il nome del preset è il testo 5 a (149,3) |
| Scena 1 (testi del brano) | testo 6 (0,51) 150×128 con sfondo colore `0x528A`, testo 7 (151,157) con `0x39E7` |

L'inchiostro dei testi si cambia nei record. Il tema lascia il titolo bianco e mette artista, album, quarta riga e preset in `0xC618`.

## 8. Barra di stato, popup e scene di `common.sty`

| Elemento | Posizione e immagini |
|---|---|
| Icona dell'app corrente | (10,3): `20,25,21,22,18,24,23,19,127,128,129` |
| Batteria | (287,0): `32,27,28,29,30,31` |
| Scheda | (247,0): `34,33,35` |
| Stato di riproduzione | (267,0): `0,1,2` |

Tutte le icone originali hanno sfondo `#191819`. Usare **esattamente** quel colore come sfondo del tema permette di ridisegnare l'interfaccia un pezzo alla volta, senza riquadri attorno alle icone non ancora toccate.

Il **volume nella barra** non è in nessuna scena: lo disegna il codice con l'altoparlante `common_3` (circa a (4,3)) e le cifre `common_4`–`13` (10×15) subito dopo, verificato sulle foto del lettore.

**Scene di `common.sty`:**

| Scena | Elementi | Cosa |
|---|---|---|
| 0 | pic 0 (icona app, nascosta), 1, 2, 3 | barra di stato |
| 2 | testi 0, 1; pic 5–8 | messaggio con icona 57×57 (spunta `16` o avviso `17`) e batteria grande `14`/`15` |
| 3 | pic 9, 10 | blocco tasti: lucchetto 180×180 `81`–`83` a (70,30) |
| 5–7 | gruppo 8, record 0–2 | riquadri delle finestre: (19,12) 300×225, (40,20) 240×180, (100,0) 140×40 |
| 8–14 | gruppo 6 | i 7 listbox (§3) |
| 15–18 | gruppo 7 | campi numerici con 1, 2 o 3 valori: probabilmente l'impostazione di data e ora (vedi sotto) |
| 19 | pic 11–16, gruppo 5 rec. 0, testo 2 | **popup volume a barra** |
| 21 | testo 3, pic 17 | animazione di spunta (`common_38`–`45`, 36×26) a (140,50) |
| 22 | gruppo 5 rec. 1, pic 18–20, testi 4, 5 | **popup luminosità a barra** |
| 23 | pic 21, testo 6 | **popup volume a tutto schermo**: `common_122` con il valore nel testo 6 a (142,38), sfondo `common_123` |

**Barra dei popup** (gruppo 5, record da 36 byte):
- base `common_126` (220×24) a (50,105);
- riempimento con colonne 1×24: **`common_124`** per la parte piena (rossa nell'originale) e `common_125` per la parte vuota;
- un indicatore `common_141`;
- frecce `117`/`120` a (18,105) e (278,105);
- icona `121` (volume), `114` (muto) o `95` (luminosità), con il valore in un testo ripulito con `common_36`.

**Correzione rispetto a un'ipotesi precedente:** all'inizio avevamo attribuito il rosso dietro il testo che scorre a `common_124`. In realtà `common_124` è il riempimento della barra del volume, e il rosso del testo veniva dalla copia nascosta di `common_80` (§4).

**Gruppo 7 (record da 64 byte), rilettura:** prima lo avevamo preso per le finestre con i pulsanti, ma i numeri non tornano. Dopo i tre puntatori ai testi ci sono:
- il numero di campi (1, 2, 3, 3);
- le loro x (45 | 67, 213 | 40, 140, 225 | 40, 140, 240) con larghezza 66 o 80;
- nei record da 2 e 3 campi, un separatore `common_101` o `common_100` (4×12) a (162,115) o (113,115).

Due pulsanti da 148 px a x 67 e 213 si sovrapporrebbero; tre campi da 66 px con un separatore in mezzo sono invece un editor di ore:minuti o giorno/mese/anno, con le cifre grandi `common_102`–`111` (18×28), `112` (vuota) e i due punti `113`. Dove il firmware disegni i pulsanti `common_46`–`48` resta da vedere sul lettore.

**Altri elementi del tema in `common.sty`:**
- `16`/`17`: icone dei messaggi della scena 2 (esito positivo, avviso);
- `38`–`45`: la spunta animata della scena 21, otto fotogrammi in cui il tratto si allunga;
- `81`–`83`: lucchetto del blocco tasti, `83` chiuso (fermo), `81` → `83` animazione di chiusura;
- `37`, `49`: gomme a tinta unita.

Il tema sposta il testo 6 al centro della manopola, a (142,115): un'altra prova che i record dei testi si possono riposizionare.

**Arco del livello nel popup a manopola:** non è un'immagine, lo disegna il codice sopra `common_122`.
- **Percorso:** è una tabella di **151 coppie (x,y) da un byte** in `drv_ui.drv` (`0xfe6c`–`0xff9a`) per la metà sinistra, specchiata per la destra. È un cerchio di **centro (160,120) e raggio 60** (scarto massimo 0,5 px), aperto in basso tra (140,177) e (180,177).
- **Colori:** parte piena `0xD2A2` (arancione), parte vuota `0x4A69` (il grigio di fondo del popup originale, quindi invisibile). Sono caricati con `EXTEND+LI v3` nel blocco condiviso del popup, presente in 7 app (`browser`, `config`, `mainmenu`, `music`, `playlist`, `setting`, `upgrade`) agli offset +`0x24`/+`0x74` (piena) e +`0x8e` (vuota) dall'inizio del blocco (es. `mainmenu.ap` `0x1fc00`).

Un fondo diverso va costruito attorno a quel cerchio, e conviene cambiare entrambi i colori. Il tema usa verde per la parte piena e, per quella vuota, il grigio esatto del binario disegnato sotto l'arco.

## 9. Testi tradotti (`setting.sty` e altri)

- **Struttura:** ogni lingua è un gruppo di tipo 1. All'inizio c'è una tabella `{u32 offset, u32 lunghezza}`, una voce per chiave, nell'ordine dei nomi nell'XML `<ResDescriptor>` in fondo al file. **Gli offset sono assoluti nel file**, e i blocchi delle lingue sono pieni, senza byte liberi. Nell'originale nessuna voce punta fuori dal blocco della propria lingua. Lo strumento è `sty_strings.py`.
- **"N/A" nel messaggio di aggiornamento:** `s_select_file_upgrade` ("Select to upgrade with[%s]") è tradotto solo in inglese, ceco, greco, danese e cinese. In tutte le altre lingue, italiano compreso, c'è il segnaposto **"N/A"**, quindi il nome del file non compare.
- **Come l'abbiamo corretto:** in italiano "Informazioni lettore" è scritto due volte (chiavi 117 e 118). Facendo puntare la 118 alla copia della 117 si liberano 42 byte dentro il blocco italiano, dove abbiamo scritto "Aggiorna con [%s]". Tutto resta nel blocco della lingua, come nell'originale.
- **Nome del firmware con l'errore:** il nome mostrato al posto di `%s` è fisso nel codice con un errore di battitura di MECHEN: `MECHE_M30.HEX` in `setting.ap` (offset `0x5e0c`). Accanto ci sono `MECHE_M30 HEX` e `MECHEN_M30.HEX` (UTF-16, quello usato per aprire il file). Lo stesso schema compare in `upgrade.ap`. Non l'abbiamo modificato, perché è la funzione di aggiornamento.

- **Versione in Informazioni:** la riga "Versione software" e la riga "Build ID" di Informazioni lettore non sono testi tradotti. Nell'originale puntano a `"  V1.101.10"` e `"2025-06-25"` in `setting.ap`. La 0.1.0 di entropiee12 fa puntare le due righe a due spazi da `0x20` byte nella coda libera della stessa sezione (file `0x33b8` e `0x33d8`), dove scrive `0.1.0-release` e `0.1.0` (vedi il loro `docs/versioning.md`). Il tema sostituisce solo le due stringhe: `0.1.0 - dvd01` e `m30-rework`. L'etichetta "Build ID" è già scritta da loro in `setting.sty`.

## 9b. Logo di avvio, Crea lista, spegnimento, ricarica

- **Il logo di avvio non è in `logo.sty`.** `logo.sty` contiene 7 fotogrammi 320×240 del logo **"aigo"**, un residuo dell'SDK del produttore del chip, che il lettore non mostra. La scritta **MECHEN** dell'accensione è un'immagine 320×240 RGB565 dentro il **record di avvio `norbrec.bin`**, una delle voci del contenitore AFI fuori da `FWIMAGE.FW` (all'offset `0x3200` circa della voce; i dati letti a partire da lì mostrano la scritta, ma non perfettamente allineata). Il record di avvio gira prima del firmware: modificarlo vuol dire rischiare un lettore che si recupera solo in modalità ADFU. Il tema non lo tocca.
- **Crea lista** (`playlist.sty`, scena 0):
  - fascia `playlist_3` (320×53) a (0,90);
  - indicatore a (107,124) con i fotogrammi `4`–`10` e `11` (fermo). Nell'originale sono 7 pallini che si accendono uno alla volta, e il firmware li fa **girare in loop** mentre lavora: non sono un avanzamento. L'avanzamento vero è solo la percentuale. Una barra che si riempie, come nella prima versione del tema, sul lettore sembrava scollegata dalla percentuale; ora è un segmento che scorre lungo il binario;
  - etichetta nel testo 1 a (20,96), ripulita con `playlist_2` (160×24);
  - valore nel testo 0 a (180,96), ripulito con `playlist_0` (50×24).

  La fascia viene disegnata sopra la schermata corrente. È un'immagine larga quanto lo schermo, quindi copre anche la barra di scorrimento della lista (x 310–319). Il tema restringe la scheda (x 16–302), ridisegna nella fascia la riga della barra di scorrimento e sposta i due testi dentro la scheda (etichetta a x 28, valore a x 196).
- **Spegnimento** (`end.sty`): un'icona 80×80 a (120,80). L'originale contiene la scritta "Power off" dentro l'immagine. Lo schermo attorno è **nero**, non `#191819`: l'icona originale ha fondo nero puro. Con il fondo del tema, sul lettore si vedeva un quadrato attorno all'icona.
- **Ricarica** (`config.sty`): sfondo `config_0` (320×240) e batteria 145×180 a (90,30), fotogrammi `config_1`–`6`, da vuota a piena.

## 9c. Schermate USB e aggiornamento

- **USB disco** (`udisk.sty`, scena 0): sfondo intero `udisk_6` (320×240), scritta `udisk_7` (inglese) o `udisk_8` (cinese) a (182,136) 92×18, batteria `udisk_0`–`5` a (287,0). La scritta "USB connect" è **un'immagine**, non un testo tradotto: vale per tutte le lingue tranne il cinese. Nascosti: icona del lettore `9`, scritte MSC/MTP `10`/`11`, pallini `12`–`21` a (82, 103+12k), testo (20,40) sopra `udisk_22`.
- **Scheda audio USB** (`usound.sty`, scena 0, il lettore usato come DAC): icona USB `usound_0` a (11,4), lettore `usound_1` a (43,144), scritta MSC/MTP `2`/`3` a (134,96), titolo nel testo 0 a (102,58), cinque pallini a (115+30k, 177). La schermata non ha uno sfondo in immagine: il fondo dei testi è `#191819`.
- **Aggiornamento firmware** (`upgrade.sty`, scena 0): titolo (85,40), messaggio (35,110) 250×48, cinque pallini a (72+40k, 185). La barra di avanzamento non è nella scena: la disegna il codice con base `upgrade_12` (275×6) e colonne 1×6 `10` (piena, verde nell'originale) e `11` (vuota).
- **Pallini di attesa:** in tutte e tre le schermate ogni pallino ha due fotogrammi, con l'indice pari acceso e il dispari spento.

## 10. Ricostruzione automatica della lista file

Il firmware fa partire la ricostruzione di `MUSIC.LIB` da tre punti. Gli offset sono identici nell'originale MECHEN e nella 0.1.0; li ha individuati entropiee12 (ramo `main`, commit `e86c4b7`), che li blocca dietro un'impostazione Manuale/Automatica:

| Punto | Istruzione originale | Cosa decide |
|---|---|---|
| `config.ap` `0x1e0c` | `beqz v0, 0x1e28` (`0d22`) | avvio, cambio scheda, dopo un aggiornamento, impostazioni "sporche" |
| `udisk.ap` `0x1908` | `beqz v0, 0x191a` (`0822`) | fine di una sessione USB |
| banco eventi `0x48bd4600` (file offset del banco + `0x3de`) in `mainmenu.ap` (`0x21d00`), `browser.ap` (`0x1ff00`), `music.ap` (`0x34800`), `setting.ap` (`0x16900`), `config.ap` (`0x18000`), `playlist.ap` (`0x1e600`) | `EXTEND+LI v0, 0x861C` (`10f61c6a`) | messaggio "scheda cambiata → ricostruisci" |

**La forma "sempre manuale", senza compilatore:**
- i due `beqz` diventano salti incondizionati verso il ramo che il codice originale prende già quando non serve ricostruire (`0d10` e `0810`);
- il messaggio diventa `LI v0, 0 ; NOP` (`006a0065`), cioè il valore che il loro blocco lascia in modalità manuale.

La voce **Impostazioni → Crea lista** resta e ricostruisce la lista su richiesta.

## 11. Schermo, colori e prove

- **Antialiasing:** sullo schermo da circa 200 ppi i bordi con antialiasing a 1 livello risultano grezzi. Disegnare a 4× e ridurre con la media (`theme_m30.py`) dà bordi visibilmente migliori, anche dopo la riduzione a RGB565.
- **Foto e video:** con luce calda il telefono sposta i colori del display verso il blu e il ciano. Per giudicare i colori serve guardare lo schermo dal vivo.
- **Diagnosi:** per scoprire chi disegna un elemento sconosciuto, la cosa più rapida è una **build diagnostica** che colora ogni candidato di un colore acceso diverso. Per i fenomeni brevi serve un video a 60 fps estratto fotogramma per fotogramma con `ffmpeg`.
- **Recupero:** il tasto per la modalità di recupero USB (ADFU, `10d6:10d6`) è **Menu**, tenuto premuto mentre si collega il cavo a lettore spento. L'ha documentato entropiee12.

## 12. Ancora da capire

- Dove il codice disegna i pulsanti `common_46`–`48`, la barra di `upgrade_12` e le cifre grandi; il significato dei record del gruppo 8 (riquadri delle finestre).
- La composizione esatta del popup del volume e della schermata dell'equalizzatore.
- Il significato preciso di `music_4` (l'icona a libro della quarta riga) e la conferma sul lettore dell'abbinamento delle icone di ripetizione.

## 12b. Immagini mai viste: avanzi dell'SDK

Diciotto immagini non compaiono in nessuna scena, e nel codice non c'è un riferimento rintracciabile. Il codice non usa gli id `0x8000 + n` come costanti, quindi la ricerca diretta non trova nulla, nemmeno per le immagini che sappiamo disegnate dal codice. Gli indizi dicono però che sono avanzi del kit di sviluppo del chip:
- **`common_84`–`93`** (linee 74×1): sei sono interamente del colore di fondo `#191819`, quattro hanno solo 2 pixel grigio scuro al centro. Invisibili anche se usate.
- **`common_96`–`99`, `119`**: pezzi di barra blu, verde e grigi e un quadrato verde acqua, colori di un'altra veste grafica (l'originale M30 è rosso). Sembrano pezzi di misuratori di livello, ma nel firmware non ci sono le app radio e registratore.
- **`common_72`**: una cartella verde su un grigio `#4a494a` che nessuna lista del M30 usa (la selezione originale è rossa).
- **`common_94`**: linea tratteggiata chiara 265×1, senza indizi.
- **`mainmenu_20`**: il menu principale in **arancione**, con altre icone, usato dalle scene 5 e 8, che non fanno parte del carosello a 6 voci. I testi di `mainmenu.sty` contengono anche la scelta del tema colore (Blu, Grigio, Verde, Rosa, Rosso) e voci come Libro elettronico, Video, Immagini e Strumenti, che il M30 non ha.

Il tema le neutralizza: linee del colore di fondo o del binario, il pezzo verde nel colore d'accento, la cartella come quelle del tema, `mainmenu_20` come fotogramma del carosello. Se una comparisse, non stonerebbe. Restano fuori solo i 7 fotogrammi del logo "aigo" in `logo.sty`, che il lettore non mostra.

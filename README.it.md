# MECHEN M30 Rework

*[Read in English](README.md)*

Un rifacimento completo dell'interfaccia del lettore MP3 **MECHEN M30**: tema scuro, piatto, con un solo colore d'accento, al posto della grafica originale rossa e cromata.

![Menu, cartelle, riproduzione e manopola del volume in MECHEN M30 Rework](docs/img/m30-rework.png)

Il tema si applica sopra il firmware **[entropiee12/mechen-m30-firmware](https://github.com/entropiee12/mechen-m30-firmware) 0.1.0**, che a sua volta include le patch di [averagenative/mechen-m30-firmware](https://github.com/averagenative/mechen-m30-firmware): shuffle corretto, shuffle su tutta la scheda, scorrimento veloce con la rotella, tasti a schermo spento, libreria estesa e playlist M3U. Questa repository è un fork su GitHub di quella di entropiee12, per riconoscere il lavoro da cui parte; il ramo `m30-rework` contiene solo i file di questo progetto, mentre i sorgenti del loro firmware restano nella [loro repository](https://github.com/entropiee12/mechen-m30-firmware).

Del firmware cambiano grafica, alcune posizioni e pochi colori disegnati dal codice, più una sola modifica di funzionamento: la **lista file non si ricostruisce più da sola**. Con la libreria estesa della 0.1.0 la ricostruzione partiva dopo ogni collegamento USB e su schede grandi durava 20–25 minuti. Ora la avvii tu quando serve. È la forma "sempre manuale" del blocco introdotto da entropiee12 nel loro ramo di sviluppo.

> **Attenzione:** firmware non ufficiale, ottenuto per reverse engineering. Un'installazione fallita può lasciare il lettore non avviabile: leggi [Recupero](#recupero) prima di installare. Lo usi a tuo rischio.

## Branch

Questo branch, `m30-rework`, è la linea stabile **0.1.0**: il tema sopra la release 0.1.0 di entropiee12, e resta così com'è. Lo sviluppo continua su altri due branch:

- [`main`](https://github.com/dvd01/mechen-m30-rework/tree/main): una copia del `main` di entropiee12, tenuta allineata alla loro repo;
- [`develop`](https://github.com/dvd01/mechen-m30-rework/tree/develop): il loro `main` con tutti i loro file, più questo tema e alcune modifiche generali da proporre a loro come pull request. Le build che ne escono vengono pubblicate come pre-release. I dettagli sono in [docs/m30-rework.md](https://github.com/dvd01/mechen-m30-rework/blob/develop/docs/m30-rework.md) su quel branch, in inglese.

Per l'uso di tutti i giorni la versione da installare è la release 0.1.0.

## Stato

| Schermata | Stato |
|---|---|
| Menu principale | Fatto. Carosello grande, nome della voce di sistema in alto (segue la lingua del lettore) |
| Liste (cartelle, libreria, impostazioni, opzioni, preferiti) | Fatto, incluso il testo che scorre |
| In riproduzione | Fatto. Pannello, righe, tempi, barra di avanzamento, pulsanti, shuffle e ripetizione |
| Messaggio di aggiornamento in italiano | Corretto: "Aggiorna con [file]" al posto di "N/A" |
| Lista file (libreria) | **Solo manuale**: non si ricostruisce più dopo ogni USB. Si aggiorna da Impostazioni → Crea lista |
| Barra di stato (volume, scheda, play, batteria) | Fatto |
| Popup volume e luminosità (a barra e a manopola) | Fatto. Nella manopola il valore è al centro e l'arco del livello è verde |
| Equalizzatore | Fatto (preset e personalizzato) |
| Messaggi, spunta animata, blocco tasti, cifre grandi, pulsanti | Fatto; non tutte le schermate sono state viste sul lettore |
| Crea lista (avanzamento) | Fatto. Scheda più stretta della barra di scorrimento; l'indicatore è un segmento che scorre, l'avanzamento vero è la percentuale |
| Spegnimento, ricarica | Fatto |
| Logo di avvio | Lasciato com'è: la scritta MECHEN sta nel record di avvio (`norbrec.bin`), fuori dall'interfaccia, e modificarlo è rischioso |
| USB (disco e scheda audio) e schermata di aggiornamento | Fatto; non tutte le schermate sono state viste sul lettore |

![Equalizzatore, Crea lista, domanda con pulsanti, blocco tasti, USB e ricarica](docs/img/more-screens.png)

Le anteprime sono generate da `build_all.py` con le immagini e le posizioni vere del firmware; i testi sono simulati con un font del computer.

Il tema è stato provato su un MECHEN M30 (firmware Actions ATJ2127, release MECHEN 2025-06-26). Alcune schermate rare non sono ancora comparse sul lettore durante le prove: sono indicate nella tabella.

## Scaricare la release

La versione attuale è la **0.1.0**. Sul lettore la trovi in **Impostazioni → Informazioni → Informazioni lettore**: versione software `0.1.0 - dvd01`, Build ID `m30-rework`. Il numero di versione si cambia in `tools/rework/theme_m30.py` (`RELEASE`).

Ogni release contiene:
- `MECHEN_M30.HEX`: il firmware pronto, da copiare sulla scheda (vedi [Installare sul lettore](#installare-sul-lettore));
- `MECHEN_M30-rework-X.Y.Z.bps`: una patch che trasforma il firmware originale MECHEN **2025-06-26** (`MECHEN_M30.HEX`, SHA-256 `6c7e27c8c90c4942664d66a0d6c9f9e48f8d3bc7d2d24223568255e233551258`) nello stesso file. La stessa patch è nella cartella [`patches`](patches);
- `SHA256SUMS.txt`: le impronte dei file.

Per usare la patch senza Python apri [Rom Patcher JS](https://www.marcrobledo.com/RomPatcher.js/), scegli il `MECHEN_M30.HEX` originale come ROM e il `.bps` come patch, poi rinomina il risultato in `MECHEN_M30.HEX`. Funziona anche [Floating IPS](https://github.com/Alcaro/Flips). Con Python:
```
python tools/bps.py apply MECHEN_M30.HEX patches/MECHEN_M30-rework-0.1.0.bps MECHEN_M30_nuovo.HEX
```
Se il file di partenza non è l'originale 2025-06-26, la patch si ferma con un errore e non scrive nulla.

Funziona solo sul MECHEN M30 con firmware Actions, non sulla "Version 2.0" con chip Rockchip.

## Requisiti per costruirlo da sé

- Python 3 (provato con 3.14) con **Pillow** e **PyMuPDF**:
  ```
  pip install pillow pymupdf
  ```
- Il firmware base `MECHEN_M30.HEX` della release **0.1.0 di entropiee12** (SHA-256 `9385c18c29e43ba9af80b5baa16d93947ca6890f425d6da2919c95bda02e1e1d`).

Non servono compilatore, `atjboottool` né Linux: decifratura, modifica e ricifratura del firmware sono fatte in Python, anche su Windows.

## Costruire il firmware

1. Copia il firmware base in `local/firmware/MECHEN_M30_entropiee12_0.1.0.HEX`.
2. Dalla cartella principale esegui:
   ```
   python -I tools/rework/build_all.py
   ```

Lo script:
1. decifra il firmware base in `local/work/`;
2. disegna tutte le immagini del tema in `local/theme/rework/`;
3. crea le anteprime dell'originale e del tema, con una pagina di confronto, in `local/preview/screens/`;
4. costruisce **`local/build/MECHEN_M30_rework.HEX`** e lo verifica. La verifica decifra di nuovo il risultato, controlla ogni checksum e che siano cambiati solo i file attesi;
5. rigenera `docs/resource-map.md`.

Il build è riproducibile: con la stessa base produce sempre lo stesso file (SHA-256 attuale `32da203e54fd0341ebf9a157aa58fc8b79a68752f52c16168cbc4529c5b4eb50`).

## Installare sul lettore

1. Collega il lettore al computer.
2. Nella cartella principale della scheda cancella eventuali `MECHEN_M30.HEX` e `MECHEN_M30~.HEX`.
3. Copia il firmware (della release, o costruito e rinominato) come **`MECHEN_M30.HEX`**. Deve essere l'unico `.HEX` sulla scheda.
4. Scollega il lettore, vai in **Impostazioni → Auto aggiornamento** e conferma. Non spegnere il lettore finché l'aggiornamento non è finito.

Dopo l'aggiornamento il lettore rinomina il file in `MECHEN_M30~.HEX`, così non lo reinstalla. Poi esegui **Impostazioni → Crea lista** per costruire la libreria.

**Dopo aver aggiunto o tolto musica** vai in **Impostazioni → Crea lista** per aggiornare le viste della libreria (Tutti i brani, Artisti, Album, Generi). La vista **Cartelle** legge la scheda direttamente, quindi è sempre aggiornata anche senza farlo.

## Recupero

- **Se il lettore si avvia ancora:** reinstalla un firmware funzionante, per esempio la 0.1.0 di entropiee12 o l'originale MECHEN, con la stessa procedura.
- **Se resta bloccato sul logo o a schermo nero:** usa la modalità di recupero USB (ADFU). A lettore spento e scollegato **tieni premuto Menu mentre colleghi il cavo USB**. Poi, con lo strumento di aggiornamento Windows di MECHEN, installa l'immagine `.fw` originale del M30. Il tasto di recupero è stato documentato da entropiee12. Conviene scaricare e tenere da parte il `.fw` originale prima di fare prove.

## Struttura

```
README.md                 README in inglese (questo è README.it.md)
LICENSE                   MIT
docs/findings.md          cosa abbiamo scoperto sul firmware, in inglese
docs/scoperte.md          lo stesso, in italiano
docs/resource-map.md      ogni immagine del firmware: ruolo, dove viene disegnata, se è nel tema
                          (generata dal build, non modificarla a mano)
docs/img/                 anteprime
patches/MECHEN_M30-rework-*.bps   la patch di ogni release, sull'originale 2025-06-26
tools/rework/             gli strumenti di questo progetto (vedi sotto)
tools/bps.py, tools/repack_fw.py, tools/fwu_repack.py, tools/theme/sty.py
                          strumenti di averagenative / entropiee12, copiati invariati (MIT):
                          servono al build per decifrare, ricostruire e applicare le patch
local/                    solo locale, escluso da git: firmware, file decifrati, build,
                          anteprime con grafica originale, file delle release
```

### Strumenti in `tools/rework/`

| Script | A cosa serve |
|---|---|
| `build_all.py` | Tutta la catena in un comando: decifra, tema, anteprime, firmware verificato |
| `theme_m30.py` | Definisce il tema: disegna ogni immagine in SVG, la rasterizza con sovracampionamento 4×, scrive `layout.json` |
| `build_fw.py` | Applica un tema a un firmware: immagini, copie nascoste, layout, testi, costanti nel codice. Ricifra e verifica |
| `fwu_unpack.py` | Decifra un `.HEX` e spacchetta `FWIMAGE.FW` senza `atjboottool` |
| `preview_ui.py` | Anteprime di liste, riproduzione, popup e schermate di sistema con immagini e posizioni vere del firmware |
| `listbox.py` | Decodifica i 7 stili di lista di `common.sty` |
| `sty_layout.py` | Stampa scene, picture box e riquadri di testo di un `.sty` |
| `sty_strings.py` | Stampa o confronta i testi tradotti di un `.sty` |
| `mips16_find.py` | Trova costanti (colori, coordinate) nel codice MIPS16 delle app |
| `resource_map.py` | Genera `docs/resource-map.md` dai dati del firmware |
| `extract_ui.py`, `make_gallery.py` | Estraggono tutte le immagini di un firmware in PNG, con una galleria HTML |
| `make_compare.py`, `embed_previews.py` | Pagine HTML di confronto e anteprima |

## Prossimi passi

1. Quando capitano sul lettore: controllare pulsanti, cifre grandi e barra di aggiornamento, la cui posizione la decide il codice.

Messi da parte per ora:
- Layout delle schermate: posizioni e dimensioni sono nei record dei file `.sty` e si possono cambiare (vedi `docs/scoperte.md`).
- Varianti di colore (la tavolozza è già separata in `theme_m30.py`).
- Libreria dopo l'USB: oggi, alla fine di una sessione USB, il firmware considera la lista non più valida, e le viste della libreria restano vuote fino a **Crea lista**. Da studiare: lasciare valida la lista precedente, così i brani già presenti si vedono subito.

## Crediti e licenza

- [averagenative/mechen-m30-firmware](https://github.com/averagenative/mechen-m30-firmware): strumenti di decifratura e ricostruzione del firmware, patch originali.
- [entropiee12/mechen-m30-firmware](https://github.com/entropiee12/mechen-m30-firmware): release 0.1.0 usata come base, strumenti `sty.py` e `bps.py`, documentazione del tasto di recupero.
- [berkankarakus/mechen-m30-firmware](https://github.com/berkankarakus/mechen-m30-firmware): ricerche sul layout delle liste da cui è partita la decodifica dei listbox.

Il codice è rilasciato con licenza MIT (vedi `LICENSE`). Il firmware MECHEN M30 appartiene ai rispettivi proprietari e non è incluso in questo repository. Il progetto non è affiliato a MECHEN né ad Actions Semiconductor.

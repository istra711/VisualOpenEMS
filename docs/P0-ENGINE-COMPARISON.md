# openEMS 0.37 vs. 0.0.36: Engine-Vergleich

**Stand:** 04.12.2026  
**Bezug:** VisualopenEMS 0.13.14, openEMS 0.37.0, CSXCAD 0.7.0, openEMS 0.0.36, CSXCAD 0.6.3

## Zweck

Dieses Dokument begründet die Empfehlung **openEMS 0.37 für neue
Simulationen** und den weiterhin unterstützten **Fallback auf 0.0.36**. Die
GUI selbst bündelt 0.0.36 für CSX-Aufbau und Vorschau; der generierte
`project_run.py` läuft mit dem in den Einstellungen gewählten externen
Simulations-Python.

Alle A/B-Läufe verwendeten **dasselbe generierte Skript** und dieselben
Geometrien, Ports und Randbedingungen. Getauscht wurden nur Simulations-Python
und damit openEMS/CSXCAD.

## Setup

| Projekt | Mesh | Besonderheit |
|---|---|---|
| Patch-Antenne 2,45 GHz | Medium, 20 Zellen/λ | Felddump + NF2FF |
| Wilkinson-Divider 4 GHz | Medium, 10 Zellen/λ, `min_cellsize=0.05 mm` | Original-Mesh auf Medium normalisiert (16-nm-Zelle entfernt) |
| Hairpin-Filter 2,44 GHz | High, 20 Zellen/λ | unverändertes Projekt, Felddumps/NF2FF deaktiviert |
| Horn 10,7–14,5 GHz | 0.37-Referenzlauf | 9 Frequenzen; NF2FF gegen Referenzhorn validiert |

## Ergebnisse

### Patch-Antenne 2,45 GHz

| Kenngröße | 0.37.0 | 0.0.36 | Verhältnis |
|---|---:|---:|---:|
| Wandzeit inkl. Postprocessing | **191,7 s** | 317,5 s | **1,66× schneller** |
| Solver-Zeit | **143,99 s** | 259,61 s | **1,80× schneller** |
| Zeitschritte | 34.365 | 62.363 | 0,55× |
| FDTD-Zellen | 332.112 | 356.592 | 0,93× |
| S11 bei 2,45 GHz | −39,66 dB | −40,19 dB | ±0,53 dB |
| NF2FF Dmax | 9,68 dBi | 9,66 dBi | ±0,02 dB |
| NF2FF Wirkungsgrad | 0,747 | 0,750 | ±0,003 |

### Wilkinson-Divider 4 GHz

| Kenngröße | 0.37.0 | 0.0.36 | Verhältnis |
|---|---:|---:|---:|
| Wandzeit inkl. Postprocessing | **197,9 s** | 414,1 s | **2,09× schneller** |
| Solver-Zeit | **194,09 s** | 407,31 s | **2,10× schneller** |
| Zeitschritte | 27.750 | 47.397 | 0,59× |
| FDTD-Zellen | 528.390 | 528.390 | 1,00× |
| S11 bei 4 GHz | −31,81 dB | −31,81 dB | identisch |
| S21 / S31 bei 4 GHz | −2,84 / −2,84 dB | −2,84 / −2,84 dB | identisch |

### Hairpin-Filter 2,44 GHz

| Kenngröße | 0.37.0 | 0.0.36 | Verhältnis |
|---|---:|---:|---:|
| Wandzeit inkl. Postprocessing | **43,5 s** | 79,2 s | **1,82× schneller** |
| Solver-Zeit | **41,41 s** | 77,59 s | **1,87× schneller** |
| Zeitschritte | 20.640 | 34.034 | 0,61× |
| FDTD-Zellen | 216.000 | 216.000 | 1,00× |
| S11 bei 2,44 GHz | −4,65 dB | −4,65 dB | identisch |
| S21 bei 2,44 GHz | −4,11 dB | −4,11 dB | identisch |

### Horn 10,7–14,5 GHz

Der 0.37-Referenzlauf (9 Frequenzen) benötigte **445 s** und lieferte:

| Kenngröße | 0.37.0 | Referenz |
|---|---:|---:|
| Dmax | **19,85 dBi** | 19,78 dBi |
| Aperture-Efficiency | **64,2 %** | 63,2 % |
| S11 | **−24,74 dB** | — |

Das Horn ist damit ein **0.37-Referenz- und NF2FF-Validierungsfall**, kein
frischer 0.36-A/B-Lauf: Der Referenzaufbau mit Deckel/Backshort unterscheidet
sich vom früheren 0.36-Modell. Die 0.36-Parität wird durch Patch, Wilkinson
und Hairpin abgedeckt; die Horn-Feld-/NF2FF-Kette ist im
`NF2FF-NORMALIZATION.md` dokumentiert.

## Einordnung

- Der dominierende Gewinn ist der **Zeitschritt**: 0.37 berechnet den
  CFL-Schritt selbst; 0.0.36 erzwingt bei sehr dünnen Zellen einen deutlich
  konservativeren Schritt.
- Der Durchsatz pro Zelle ist bei 0.37 nicht grundsätzlich höher; der
  Netto-Gewinn kommt aus weniger Zeitschritten und teilweise gröberem
  CSXCAD-0.7-Gitter.
- S-Parameter und NF2FF stimmen im Rahmen der Mesh-/Frequenzauflösung.
- **Empfehlung:** 0.37 für neue Simulationen; 0.0.36 bleibt der Fallback für
  alte Projekte und Umgebungen ohne Python 3.13.

## Reproduktion

```powershell
# 0.37
& 'C:\openEMS-0.37\venv313\Scripts\python.exe' <work>\project_run.py

# 0.0.36
& 'C:\Python\WPy64-31150\python-3.11.5.amd64\python.exe' <work>\project_run.py
```

Rohdaten und Logs:

- `docs/P0-BENCHMARK-2026-12-01.md` (Patch)
- `docs/P0-BENCHMARK-2026-12-02.md` (Wilkinson, Hairpin)
- `docs/NF2FF-NORMALIZATION.md` (Horn)
- `C:\Users\istra\AppData\Local\Temp\opencode\bench_patch_real\`
- `C:\Users\istra\AppData\Local\Temp\opencode\bench_p2\`

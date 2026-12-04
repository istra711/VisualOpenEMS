# Resonanzfrequenz und geladene Q im S-Parameter-Viewer

**Stand:** 04.12.2026  
**Bezug:** VisualopenEMS 0.13.16, openEMS#487 (Resonanzschätzung)

## Zweck

Der S-Parameter-Viewer erkennt Resonanzen auf der primären Kurve und zeigt
**f0**, **3-dB-Bandbreite** und **geladene Q**. Die Auswertung ist bewusst
konservativ: Sie nutzt nur die gemessene Frequenzauflösung, verfeinert das
Maximum/Minimum parabelförmig und berechnet Q nur, wenn beide 3-dB-Flanken im
Sweep liegen.

## Bedienung

- **Q…** in der Werkzeugleiste oder
- Rechtsklick im Plot → **Resonances / Q…** oder
- Analyse-Dialog → **Resonanzen / Q…**

Die Tabelle zeigt alle gefundenen Resonanzen; **„Mark f0 on plot“** setzt für
jede Resonanz einen Marker, **„Copy table“** kopiert die Werte. Der Helfer
**„Mark -3 dB points“** nutzt für Reflexion dieselbe akzeptierte Leistung
`1−|Sii|²` wie die Q-Tabelle; Marker- und Q-Bandbreite stimmen dadurch überein.

## Methode

| Kurve | Kriterium | Q |
|---|---|---|
| Reflexion `Sii` | Minimum von `|Sii|`; akzeptierte Leistung `P = 1 − |Sii|²` | `f0 / BW` aus den −3-dB-Punkten von `P` |
| Transmission `Sij` | Maximum von `|Sij|` | `f0 / BW` aus den −3-dB-Punkten von `|Sij|²` |

- Nur lokale Extrema mit mindestens **3 dB Prominenz** werden als Resonanz
  akzeptiert.
- Bei Transmission werden Peaks mehr als **30 dB** unter dem stärksten Peak
  als Rausch-/Stopband-Artefakt verworfen.
- Bei Reflexion werden Dips mit weniger als **3 dB Return Loss** verworfen.
- `f0` wird parabelförmig aus den drei Samples um das Extremum verfeinert.
- **Geladene Q**, nicht ungeladene Q: Port-/Anpassungsverluste sind enthalten.
  Für ungeladene Q wäre eine De-Embedding-/Kalibrierung nötig.

## Validierung

### Synthetisch, hohe Q

| Fall | Soll | Ergebnis |
|---|---:|---:|
| S21-Lorentzpeak, 2,45 GHz, Q=100 | 100 | **100,25** |
| S11-Dip, 2,45 GHz, Q=100 (accepted power) | 100 | **100,25** |
| S21-Kavität, 5,0 GHz, Q=5000 (1-kHz-Raster) | 5000 | **innerhalb 2 %** |

Der S11-Fall ist der wichtige Regressionstest: Die naive Rechnung mit
`|S11| +3 dB` ergäbe hier ca. **Q≈1000**; die akzeptierte Leistung
`1−|S11|²` liefert die physikalisch erwartete geladene Q.

### Realer Hoch-Q-Kavitätslauf (openEMS 0.37)

WR-90-Kavität 22,86 × 10,16 × 30 mm, PEC-Wände, verlustbehaftete Füllung
κ = 3·10⁻⁴ S/m. Der TE101-Modus liegt bei 8,244 GHz; die analytische
ungeladene Q ist `Q0 = ωε0/κ = 1529`. Eine freie 2-mm-Sonde in y-Richtung am
E-Feld-Maximum (x = a/2, z = d/2) koppelt über einen 150-Ω-Lumped-Port; eine
E_y-Feldsonde im Zentrum zeichnet den Ringdown auf. Gitter 0,5 mm,
63.074 Zellen, Anregung 8,25 GHz ± 1,2 GHz, openEMS 0.37.0 / CSXCAD 0.7.0.

| Größe | Wert |
|---|---:|
| f0 (S11-Dip) | 8,231 GHz |
| \|S11\|min | −7,87 dB |
| Kopplung β (Dip / Ringdown) | 0,42 / 0,38 |
| Q geladen (GUI, 1−\|S11\|²) | 1068 |
| Q geladen (Ringdown, E_y) | 1106 |
| 3-dB-Bandbreite (GUI) | 7,71 MHz |
| Q0 = Q_L(1+β), GUI-Q | 1521 (−0,5 % vs. analytisch) |
| Q0 = Q_L(1+β), Ringdown-Q | 1575 (+3,0 % vs. analytisch) |
| Q0 analytisch | 1529 |
| Abweichung GUI ↔ Ringdown | −3,4 % |

Die drei Wege stimmen im Rahmen der 3-dB-Schätzung überein. Der Dip ist mit
−7,87 dB tief genug für die Q-Tabelle; die Sonde ist mit β ≈ 0,42
unterkritisch gekoppelt, und `Q0 = Q_L·(1+β)` trifft die analytische Q0 auf
0,5 %.

### Reale Filter

| Projekt | Kurve | f0 | Q | Pegel |
|---|---|---:|---:|---:|
| Hairpin 3-pol (CST V3) | S11 | 3,344 GHz | 6,7 | −31,6 dB |
| Hairpin 3-pol (CST V3) | S21 | 3,343 GHz | 6,7 | 0,0 dB |
| Coupled-line Filter 3 GHz | S11 | 2,571 GHz | 13,1 | −5,2 dB |
| Coupled-line Filter 3 GHz | S21 | 2,589 GHz | 15,1 | −4,2 dB |
| WR-90 Iris-Filter | S11 | 9,926 GHz | 14,2 | −54,1 dB |
| WR-90 Iris-Filter | S21 | 9,665 GHz | 14,0 | 0,1 dB |

Die 30-dB-Dynamikgrenze entfernt die numerischen Stopband-Spikes des Hairpins
(z. B. −50-dB-Peaks), die sonst als viele Scheinresonanzen erschienen wären.

## Grenzen

- Bei sehr hoher Q muss der Frequenzsweep fein genug sein, sonst liegen die
  −3-dB-Flanken nicht im Raster; die Tabelle zeigt dann `Q = —`.
- Die Methode ist eine **3-dB-Schätzung**, kein Circle-Fit und keine
  Phasen-/Gruppenlaufzeit-Auswertung.
- Der Hoch-Q-Fall ist eine **Simulation** mit PEC-Wänden und vorgegebener
  dielektrischer Verlustleitfähigkeit, keine Messung. Die analytische Q0 ist
  dadurch exakt bekannt; Wandverluste, Fertigungstoleranzen und
  Messunsicherheiten einer realen Kavität sind nicht enthalten.
- Die Kopplung hängt von der Sondengeometrie ab; für andere Sonden muss β neu
  bestimmt werden.

## Tests

- `tests/test_resonance_q.py`: S21/S11-Q=100, Q=5000, Rausch-Spike, flache Kurve.
- `tests/sparam_q_smoke.py`: Viewer-Tabelle, Marker-Platzierung und
  Marker/Q-Bandbreiten-Konsistenz bei S11.
- Beide laufen im Release-Gate.

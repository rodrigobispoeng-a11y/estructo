## 12/12/2026 — VI.5h (OBRA-10): apoio elástico da planta sem a mola da laje no VI e canto em L oblíquo (D-2048)

- Modelo VI: o apoio elástico da planta (fundação fictícia do TQS) fica só com as molas do ELA, como o FOR0001.POR;
  a mola da grelha (D-1372) contava a laje duas vezes.
- Canto em L: a viga avança só até sair da outra (eixo e cantos da face da ponta), não até a ponta distante dela
  (num L oblíquo isso dava 0,73 m³ de peso na V317 da OBRA-10, 0,08 de verdade). Muda o volume no 3D/somatório só
  nesses cantos.
- OBRA-10 |M| média 5,29 → 4,53 %; balanço da V314 = TQS (uz −3,15 × −3,03 mm); OBRA-9 igual (3,57 %).
- Testes: `test_tqs_apoio_na_planta.py`, `test_encontros.py` (novos casos).

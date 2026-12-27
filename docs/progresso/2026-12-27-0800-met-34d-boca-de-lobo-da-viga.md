## 27/12/2026 — MET.34d: boca de lobo da viga em tubo, gabarito do tubo soldado e encontro com o perfil curvo

- A viga do pavimento em tubo que chega em tubo redondo sai com a boca de lobo no 3D, na fabricação e no gabarito, horizontal, inclinada ou torta em planta (D-3465).
- A viga apoiada em outra deixava um toco dentro do apoio quando a ligação cortava além da face: agora o corte leva junto o trecho dentro do apoio.
- O tubo de conjunto soldado tem gabarito, na prancha e no DXF, com os lados e as pontas nomeados pelo desenho do conjunto. Vigas e pilares em tubo também.
- O recorte no encontro aceita o perfil curvo: a peça reta que chega nele, inclusive em boca de lobo, e a ponta dele na face de outra peça (D-3466).
- Testes: `test_boca_de_lobo_da_viga_met34d.py` e `test_recorte_no_encontro_curvo_met34d.py`, com contas de cilindro, círculo e toro feitas à mão e a barra igual como oráculo da viga.
- Capturas: `docs/capturas/MET.34d-*.png`, por `tools/bench/capturar_met34d.py`.
- Ok visual do Eng. Rodrigo em 27/12/2026. Pendências: gabarito das barras em tubo da treliça, que não têm marca própria.

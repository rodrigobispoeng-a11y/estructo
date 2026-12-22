## 11/12/2026 — VI.10d9g: momento nos apoios das vigas de equilíbrio e BE1 da OBRA-4

- `analitico/portico.py` (`ligacao_do_apoio`): a viga apoiada direto na fundação (D-1674) passa contínua pelo nó da
  planta, ligado ao apoio 0,10 m abaixo por um trecho P1, como o pórtico do TQS (D-1862, medido no .POR/.RSX da OBRA-4).
- `tqs/importar_ldf.py`: pilar que nasce em fundação do TQS com DFS tem a base do pórtico descida pelo DFS (D-1860).
- `fundacoes/blocos/processamento.py`: bloco de uma estaca sob pilar recebe só N (momento e horizontais às vigas) com o critério
  «travamento» (D-1861); o aviso dá o maior momento de ELU.
- `docs/inventario/TQS-PORTICO-RSX.md`: formato dos resultados do pórtico espacial do TQS (esforços por barra).
- Oráculos: `test_portico_p1_apoio_d1862.py` (I do P1 à mão; giro × momento = 1,4·G·I/0,10), `test_portico_base_dfs_d1860.py`,
  `test_blocos_uma_estaca_sem_momento_d1861.py`; `test_tqs_apoio_na_planta.py` ajustado (vínculo 0,10 m abaixo).
- OBRA-4 × TQS (Mx no apoio, PP + permanente + acidental, tf·m): BE4 36,0 × 36,2 (antes 42,6), BE2 11,1 × 11,3, BE3
  19,6 × 21,8; Nk do BE4 83,5 / 76,0 × 83,8 / 76,6. BE1 armado 3 ø10 por direção e lateral 3 ø5, igual ao TQS; a Central
  ainda acusa BLO-06 porque o P901 está 22,5 cm fora do eixo da estaca e o N·e passa pelos arranques (o TQS ignora).
- Na mesma rodada, com a main de hoje (D-1556/D-1557/D-1770), o P-Δ da ELU5 da OBRA-4 foi de RM2M1 2,05 a 17,9 e 9 blocos
  do térreo passaram a recusar; não é desta fatia (com o P1 do apoio rígido o valor é o mesmo).

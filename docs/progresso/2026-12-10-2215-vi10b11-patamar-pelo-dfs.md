## 11/12/2026 — VI.10b11: patamar da escada pelo desnível real dos lances (OBRA-8 E7/E8)

- `tqs/importar_ldf.py` (`_niveis_auxiliares`): sem desnível do PAX no LDF, o patamar fica à altura real do lance (DFS
  dos cantos), não ao nominal espelho × n (D-1770). OBRA-8 04-TIPO_02: PAX 1 1,70 → 1,53 m; as pontas E7 topo e E8 pé
  (cota 7,96) passam a achar a grelha do nível auxiliar 1 (antes caíam fora, metade de cada lance perdida).
- Oráculo: nós de patamar do FOR0001.POR da obra, 1,53 m abaixo de cada piso tipo (pisos a cada 3,06 m).
- Testes: `test_pax_pelo_dfs_dos_lances_vi10b11.py` (2 novos; falham na main, passam aqui); `test_importar_ldf.py` e
  os testes de escada (449) seguem passando.
- Pendente: as pontas no patamar sem viga continuam com o aviso «sem viga de apoio» (a carga vai à grelha do patamar
  pela cota, como antes).

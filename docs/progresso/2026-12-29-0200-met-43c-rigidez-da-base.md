## 29/12/2026 — MET.43c, rigidez calculada da placa de base no pórtico

- A base entra na comparação, no botão «Levar a rigidez ao pórtico», nos avisos da Central e em «Repetir até estabilizar», como já era com a ponta de viga.
- O pé do pilar, do pavimento ou lançado como barra, passa a ter a mola Sj na ponta da barra, em série com as molas da fundação. Rígida desde 30·E·I/L (EN 1993-1-8, 5.2.2.5) (D-4492).
- No painel do pilar, «Articular a base» mostra «Semirrígida (…/rad)» quando a mola veio da ligação; escolher Sim ou Não a tira.
- Testes: pórtico de um vão com mola nos pés, poste em balanço com a mola sozinha e em série com a do solo, e a repetição até o ponto em que placa e pórtico batem, tudo à mão.
- Galpão pequeno, com elementos finitos de malha de 80 mm: a placa de base sugerida sai semirrígida, com 68 % do engaste. O momento no pé caiu de 29,4 para 24,5 kN·m, em 2 repetições.
- Pavimento repetido: a mola não varia por ocorrência. A placa rotulada vai como mola quase nula, para o pilar não perder as molas da sondagem.
- Tela conferida em `docs/capturas/met43c-*.png` (`tools/bench/capturar_met43c.py`).
- Fila: emenda (MET.43d) e cumeeira (MET.43e).

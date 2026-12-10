## 10/12/2026 — IP.2k (T.10r8b): laje do ático no pórtico pelo Modelo VI

- Junta e atualiza com a main os ramos do Modelo VI (VI.2b/VI.3, VI.3b/VI.3c, VI.3d; antes nos PRs #1187 e #1195):
  edifício com `modelo_estrutural = "VI"` processa com as lajes de todas as plantas dentro do pórtico.
- Conflitos com a main: `test_criterios_por_elemento.py` fica com a regra da main (C2); `edificio_pasta.py` mantém a
  leitura do `PORFOR.LST` e o comentário da main; ROADMAP regerado.
- OBRA-10 × TQS (FOR0001.RSX, Modelo VI, G+Q), |Mz| da base Estructo/TQS dos P302–P307:
  main (IV + IP.2) 0,93 0,88 0,77 0,93 0,94 0,72; IV com o maciço da VI.3d 1,11 1,02 0,99 1,14 1,10 1,02;
  VI 1,10 1,03 0,86 1,18 1,14 0,90. Topo em VI 1,26 1,31 1,31 1,09 1,07 1,02.
- Pendência: P304 e P307 em VI ficam baixos porque a cobertura desce menos que no TQS (uz da base do P304
  −14,5 × −24,4 mm). Segue na thread «Igualar o P304 e o P307», pela grelha da cobertura.
- D-1414 (achado da thread «Igualar o P304 e o P307»): em VI a viga entra retangular no pórtico, como o FOR0001.POR
  do TQS (I = 0,40·b·h³/12, sem mesa). Comparação certa é o caso 5 do FOR0001.RSX (VTN = pórtico principal do
  Estructo), não o caso 1 (MULETR 10). Base Mz Estructo/TQS caso 5: main 0,87 0,78 0,75 0,82 0,79 0,69; VI com viga T
  1,02 0,91 0,83 1,04 0,96 0,87; VI com viga retangular 1,06 0,95 0,91 1,09 1,02 0,96. Topo 1,23 1,28 1,32 1,11 1,07 1,04.
- Testes: VI, superelemento, critérios, importação, transferência e treliçadas (176 passam).

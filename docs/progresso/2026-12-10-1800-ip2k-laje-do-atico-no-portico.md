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
- Testes: VI, superelemento, critérios, importação, transferência e treliçadas (176 passam).

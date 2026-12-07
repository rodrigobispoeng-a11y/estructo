## 07/12/2026 — T.10m2: cobrimento das vigas fora do RELGER pelo ESTRIB.LST e pelos critérios do TQS

Thread «Importar o cobrimento das vigas fora do RELGER» (achado C10 da VI.10b8, D-1228).

O que mudou:
- `tqs.resultados_vigas.ler_estrib_cobrimentos`: cobrimento (e o superior adicional) de cada viga pelo cabeçalho do
  `VIGAS/ESTRIB.LST`.
- `tqs.edificio_pasta.cobrimentos_das_vigas`: RELGER primeiro, ESTRIB para as vigas que o RELGER não lista; aviso
  quando o TQS tem cobrimento superior adicional.
- `tqs.volta._cobrimentos`: com `beamCover` diferente do cobrimento «viga/pilar» do edifício, as vigas sem cobrimento
  próprio recebem o de vigas do TQS.
- D-1214 (hipótese). Testes: `tests/test_tqs_cobrimento_estrib_d1214.py` (5); importação TQS 666 testes passam.

Pendências: rodar de novo as obras da VI.10 (02-SUPERIOR/02-COBERTURA passam a 2,0 cm); leitura do EDIFICIO.BDE não
feita (mapa não confirmado).

## 22/12/2026 — VI.11e3c: aço das maciças como as faixas FAP/FAN do TQS (D-2463)

**O que mudou**
- `lajes/dimensionamento.py`: `ParametrosLaje.camadas_tqs` (d pela direção das barras: y com 1,0 cm a menos) e
  `minima_md_min_tqs` (As,mín = maior(ρmín·b·h; As do Md,mín), `md_minimo`); `lajes/lisa.py` com o mesmo d.
- `lajes/faixas.py`: `Agrupamento.unica` e `media_na_unica()` (faixa única com M̄); `lajes/processamento.py` liga os
  três pelos critérios novos `lajes_altura_util_camadas_tqs`, `lajes_minima_md_min_tqs` e
  `lajes_faixa_unica_media_tqs` (todos desligados).
- `tools/bench/camadas_lajes_tqs.py`: camada a camada (Md, d, As) do Estructo ao lado das faixas do TQS numa planta.

**Placar (nuvem, com os três ligados):** maciças 10 → 20 dentro com %M1 = 0,85 (12 com 0,80); total 1692/56 → 1704/44.

**Testes:** `tests/test_lajes_faixas_tqs_d2463.py` (contas à mão e valores das faixas do TQS); critérios, faixas e
fatia de lajes: passam.

**Pendências:** ligar por padrão (ok do Eng. Rodrigo, muda as pranchas) e o %M1 da obra (85 %?); L2 da Cobertura
com furo; faixas estreitas da laje lisa do Tipo.

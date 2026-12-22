## 16/12/2026 — VI.11z24: folga do .GRE com 3 casas nas vigas (D-2354, decisão do Eng. Rodrigo)

- **Item:** VI.11 obra-padrão × TQS, as 6 vigas fora do placar 55.
- **O que mudou:** `comparar_vigas.com_folga_da_variante` (folga |E(variante) − E| por linha de esforço e reação; a
  «maior diferença nos 13 pontos» lida no mesmo ponto da série); `validar_obra.folga_vigas_tres_casas` roda só as vigas
  de novo com `grelha_cargas_tres_casas_tqs` e aplica a folga (`--sem-folga-tres-casas` desliga; ~1 min a mais).
- **Medido:** placar 56 (`obra-padrao/placar56`): esforços 1590 → 1592/1596, reações 266 → 268/268 (a V10 na V5 entra); aço igual.
- **Correção:** as 3 casas não explicam as 6 vigas (o «entram» do placar 55 com o critério era o piso do D-1881
  subindo); explicam 2 e parte da Transição V5 (D-2354).
- **Teste:** `tests/test_folga_tres_casas_vigas_d2354.py`.
- **Pendências:** Piso 2 V4 vão 1, V1 vãos 1 e 4 (transferência laje → viga na grelha, PP −0,43 kN na V4 vão 1) e
  Transição V5 vão 1.

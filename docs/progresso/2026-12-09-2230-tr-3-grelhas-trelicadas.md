## 10/12/2026 — TR.3: grelhas que não montavam nas obras reais (treliçadas sem cálculo)

- FERNANDO Subsolo/Térreo/Superior (S2-MOLA-REGRA): viga com eixo fora do pilar circular P26 não apoia nele (D-1433).
- WELINGTON 04-ÁTICO (S2-ELO-APOIO, derrubava 02-SUPERIOR e 03-COBERTURA): ponta do trecho rígido por viga no apoio
  independente (D-1432).
- RAQUEL 02-SUPERIOR (mecanismo): V901 ilegível no LDF por «AZE/AZD» (D-1430) e P105 nascendo a 5 mm do nó (D-1431).
- FERNANDO Superior (mecanismo depois do P26): estações de laje a menos de 1 cm usam o nó existente (D-1434).
- Censo (`processar_pavimento` nos .estr da emissão em lote; RAQUEL reimportada): as 5 grelhas montam e resolvem;
  das 31 treliçadas desses pavimentos, 22 dimensionam (25 com a TR.2b, PR #1148). Faltam 6: borda livre (FERNANDO
  L202, WELINGTON L103, L.7c) e negativo que não cabe na nervura (FERNANDO L203/L210/L211, RAQUEL L111, TR.4).
- Testes: `tests/test_grelha_montagem_tr3.py` (7; os 4 de regra falham no código antigo), `test_tqs_ldf` (+1); dois
  testes do pilar circular trocados para a regra do TQS.
- Pendência: reimportar e emitir RAQUEL e WELINGTON para o lote (V901/V102 agora entram).

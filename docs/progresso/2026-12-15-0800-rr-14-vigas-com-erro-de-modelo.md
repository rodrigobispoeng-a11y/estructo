## 15/12/2026 — RR.14: 2º global da OBRA-7 reaproveita as vigas mesmo com erro de modelo numa planta

Pedido do coordenador: confirmar se o pórtico da OBRA-7 ainda não monta desde o #1563 e medir o #1671 (RR.12) na
OBRA-7.

- O pórtico monta na main de hoje: a falha da 01-TOPO-FUND1 («grau de liberdade sem rigidez») foi corrigida pelo #1589
  (14/12, giro sem rigidez preso no nó de barras sem torção). Global da OBRA-7 (`BOTANIQUE-EMISSAO`, fôrmas, grelhas,
  pórtico, lajes e vigas, sem detalhar, nuvem 4 CPUs) com o #1671: 1ª vez 820 s (pórtico 549), 2ª vez 648 s (pórtico
  1,1 s); vigas `26a42cddb162` e documentos `9143ba07197b` iguais.
- As vigas não voltavam da memória: uma planta tem erro da conferência do modelo analítico (S2-MOLA-REGRA, mola de
  pilar fictício sem fórmula conferida, D-183/D-375), e o PG.56 não guardava nada com erro. Esse erro sai do modelo e
  do programa, como as vigas: com os dois iguais, ele se repete.

O que mudou: `memoria_global.erros_de_modelo` (cada parte do texto começa por um código «S<n>-…» da conferência do
modelo); com eles, `gravar_vigas` guarda as vigas das outras plantas e os erros, e o global seguinte devolve os dois.
Qualquer outro erro (memória, processo, exceção) continua sem guardar nada. Formato da memória 2 (a chave muda: as
memórias de antes não são lidas).

Medida (OBRA-7, mesmos grupos): 1ª vez 944,7 s, 2ª vez 22,0 s (pórtico 1,1 s, vigas 4,7 s); vigas e documentos iguais
aos da 1ª. `tools/bench/global_assinatura.py` ganhou `GRUPOS` e `DETALHAR=0`.

Testes: `tests/test_memoria_vigas_com_erro_rr14.py` (5; oráculo: a 1ª rodada), com os do PG.56 e do RR.12 (27 no todo).

## 21/12/2026 — VI.11c2s: folga do .GRE com 3 casas também nos pilares (D-2427)

- Item: fila da frente A, geometria, momentos do eixo menor do P6 (lances 2 e 4) e do P8 (lance 3).
- Causa: as cargas das lajes no .GRE do TQS em 3 casas (L1 +1,1 %, L3 +0,4 % na Variável) desequilibram os vãos da
  viga que passa pelo pilar interno; com `grelha_cargas_tres_casas_tqs` o Estructo bate (P6 l4, P8 l3).
- O que mudou: `tools/validar_obra.py` processa os pilares na 2ª rodada (3 casas) e dá a folga da D-2354 às linhas de
  esforço do «Pórtico (VTN)» e dos «Pilares»; `com_folga_da_variante` lê também o limite «(±x)».
- Placar (geometria, placar18 × placar16): esforços na meta 731 → 737/744, apertada 715 → 722; fora 13 → 7.
- Pendências: P7 l1/l2 (cancelamento), P6 l2 e P5 l1 (fora mesmo com a folga), restos da D-2421.

## Custo da 2ª rodada (placar81)

Na obra-padrão a 2ª rodada com os pilares levou 677 s (67 s só com as vigas) e não mudou o placar (3031/105, igual ao
placar80): os lances já estão todos dentro. Agora os pilares só entram na 2ª rodada quando algum lance do pórtico VTN
ou das listagens está fora do julgamento ou da meta apertada (`_pilares_fora`); senão a rodada fica só nas vigas.

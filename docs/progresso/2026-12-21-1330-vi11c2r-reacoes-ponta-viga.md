## 21/12/2026 — VI.11c2r: reações das pontas da viga como o TQS (D-2426)

- Item: fila da frente A, geometria, Tipo V1 com as reações 3 % abaixo do TQS nos três apoios (as 6 linhas da meta
  apertada de reações).
- Causas (FOR0004M.GRE e ESPACIAL/FOR0001.POR do TQS V25): 1) na ponta desenhada até o centro do P1 o TQS apoia a V1
  no fim do trecho rígido (x = 0,03 = 0,15 − 0,3 × 0,40), sem elo até o centro; 2) a parede em trecho (DIP) que cai
  sobre o pilar fica na barra da viga no TQS e ia direto ao pilar no Estructo.
- O que mudou: critérios `grelha_apoio_fim_trecho_rigido` (1) e `cargas_trecho_viga_no_pilar_na_viga` (sim), os dois
  como o TQS. Ferramentas: `tools/bench/cargas_portico_regiao.py` e `gre_tqs_solver.py` (sem mudança) acharam as duas.
- Placar (geometria, placar17 contra o placar16): reações na apertada 118 → 124/124 (todas ≤ 1 %); esforços na apertada
  715 → 720/744; total fora 50 → 43. Obra-padrão (placar80): igual ao placar79.
- Pendências: P6 l1/l2/l4 e P8 l3 (eixo menor), P7 (cancelamento), restos da D-2421.

## 21/12/2026 — VI.11c2x P3 l5 da geometria: ℓe pela viga e Nd da base (D-2432, D-2433); αv2 nominal (D-2434)

- P3 lance 5 da geometria especial (+5,5 % de aço necessário acima do TQS): os esforços batiam (45,25 × 45,54 kN·m no
  topo); a diferença era o N. O PARTEPL.LST do TQS Pilar usa um só Nd por combinação no lance inteiro, o da base
  (FICt = FZ da base × 1,4 no topo, no meio e na base). Critério `pilares_n_da_base_no_lance` (sim): P3 l5 3,694 →
  3,504 × 3,50 cm² (ASFOCS). O As do Estructo com o N do topo foi conferido com um cálculo de fibras à parte.
- λ dos lances de cima 55,4 × 52,0 do TQS: o ℓ por direção pegava o eixo da laje em cima e o da viga embaixo
  (3,19 m); o INICIA.LST tem uma viga por direção (HV 50, ℓe = PD = 3,00). Critério `pilares_le_viga_antes_da_laje`
  (sim): a laje só trava a direção sem viga. λ igual ao do TQS; nenhum As mudou.
- D-2434: com as resistências em kgf/cm² (D-2429), o αv2 do VRd2/TRd2 das vigas fica com o fck nominal (RELGER 34,90
  tf exato na V6 do Tipo; h − 4,25 nas três seções). Sem efeito no placar (só a verificação da biela).
- Medido (`tools/bench/linhas_validar_obra.py`, sem a folga de 3 casas): geometria fora 37 → 36, aço 260/260 com
  259 na meta apertada (o P3 l5 entra no ≤ 1 %); obra-padrão: placar igual linha a linha no aço, esforços e reações
  (só os informativos «Esforços de cálculo» mudam: Nd da seção e λ).
- Testes vizinhos (175 arquivos de pilares e 251 de vigas, relatórios e memórias): 5 módulos escritos com o N de cada
  seção presos com `pilares_n_topo_antes_d2433`, sem mudar oráculo; a D-2432 e a D-2434 não mudam nenhum.
- `tools/bench/linhas_validar_obra.py` grava também a grandeza do placar, a folga e a diferença relativa de cada linha.

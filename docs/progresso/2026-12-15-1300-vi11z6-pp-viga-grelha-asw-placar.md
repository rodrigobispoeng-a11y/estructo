## 15/12/2026 — VI.11z6 peso próprio da viga na grelha (D-2329), Asw do placar com a mínima e γ do TQS (D-2328)

- Grelha: peso próprio da viga por γ·bw·h em cada barra (`cargas_viga_pp_pela_secao`, padrão sim), como o .GRE.
- Placar: o «Asw calc. (cis. + torção)» do Estructo entra com a taxa mínima, como o Asw[C+T] do RELGER (Piso 2 V6
  vão 1: 0,66 × 1,70 → igual).
- D-2328: o γ do concreto do TQS (CRESCRIT.DAT, 2,5 tf/m³) é lido mas não aplicado: com ele as reações pioraram
  (248 → 238).
- Placar 35b: vigas flexão 280/280, reações 248/268, cisalhamento 288/294, esforços 566/588; VTN 495/500.

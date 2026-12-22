# TQS: PILAR.REP da pasta PILAR (formato estudado em 22/12/2026, PL.9)

Lido só para leitura na obra-padrão (TQS V26.8). É o que o visualizador de relatórios mostra em Pilares › Pilar › Lance ›
Combinação e no Cisalhamento. Nada é gravado na pasta do TQS. Leitor: `tools/bench/comparar_pilar_rep.py`.

gzip de um XML «DynamicTreeDataRepository», como o VIGAS.REP (`TQS-VIGAS-REP-FAIXESTR.md`). Unidades: N, m, N·m e Pa;
`TENSAOCALC` em MPa. Não traz o layout nem os textos da tela, só os dados.

- `COLUMN[i]`: NAME. `COLUMN[i]/SPAN[j]` (do topo para a base; INDEX = número do lance no TQS):
  - seção e armadura: SECTION_AREA, FCK, COBR, N_AS, FI_AS, AS, RO_AS, ROT_AS (ρTras), FI_ASW, ESP_ASW, SECTIONPTO[k],
    REINFORCEMENT_PTO[k], LAMINA[k];
  - TENSAOCALC (σ) e AXIAL_NI (ν): da primeira ELU, `ELU1/PERM/PP+PERM`, só com as permanentes e com γn (D-2572);
  - 2AORDEM: `KAPA`, `CURV`, `N,M,1/r` ou vazio; MINIMUMENVELOPEBDMOM[k]: os 8 pontos da envoltória mínima.
- `INTERNALFORCES_CASE[n]`: CASE_INDEX, CASE_NAME, TOP_NSD, AXIAL_NI2; por seção TOP_/MIDDLE_/BOTTOM_: MSDX, MSDY,
  MSDINI_X/Y (iniciais), MSD_BDMIMX/Y (M1d,mín) e SDRD (só das seções verificadas); no meio, por direção: M1DA, M1DB, ALFAB,
  LAMBDA1, MSD_IMP, SLENDER_LE, SLENDER_LAMBDA, BDM_MDTOT; RIGID_KAPPA (κ) e RIGID_CURV (1/r) só quando há 2ª ordem. O
  sufixo da κ é o do eixo contrário: `RIGID_KAPPAy` sai com o Md,tot de `BDM_MDTOTx` (κ = 32·(1 + 5·Md/(h·Nd))·ν confere).
- `CORTE_CASE[n]`: NU (N com γf = 1,0, sem γn), e por direção (`NORMALX_`, `NORMALY_`): MU, VU, BC (bw), D, VC, AS, ASWMIN,
  VRD2, SDRD (= VU/VRD2), M0; VSDVC = a maior VU/VC. `ROTULAX_/ROTULAY_` = as mesmas grandezas na rótula do sismo (zero
  sem sismo).

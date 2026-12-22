## 21/12/2026 — VE.19: cores das hachuras e das estações pelo núcleo compilado

- Item: VE.19 (`docs/roadmap/40-ve.md`), a sobra do VE.18: as cores das 280 mil hachuras da 06-LAZER (OBRA-7).
- Medida na main atual (pickle `privado/DESEMPENHO/VE/o7-portico-04-06-main-e8ad710.pk`, CPU sem perfil, P50 de 20
  trocas, mesmo container, com e sem `ESTRUCTO_NUCLEO=python`): 06-LAZER 51 → 37 ms, 04-TÉRREO 24 → 19 ms. Perfil
  por linha: hachura 15 → 5 ms (cor, × 0,72 e as duas pontas), estações 7 → 3 ms.
- O que mudou: `nucleo/src/cores.rs` (`cores_tqs`: as mesmas contas de cada valor da referência em numpy, sem fma,
  numa passada, escrevendo direto no array de saída); `ve.cores_tqs` ganhou `fator` e `repetir` e chama o núcleo
  quando existe (`_nucleo_cores`, que aceita núcleo antigo sem a função); a hachura do visualizador pede cor,
  escurecimento e repetição numa chamada.
- Conferência: `tests/test_cores_tqs_nucleo_ve19.py` (núcleo × numpy bit a bit e × `cor_tqs`, o oráculo do VE.1:
  âncora do zero, pontas, ±inf, NaN, ±0, legenda degenerada, laje escalar/vetor, fator e repetição), no job do
  núcleo do CI; `tools/bench/igual_diagramas.py` 360 casos iguais à main.
- Pendências: pontos das hachuras (~5 ms: dois `take` n × 3 e as contas) e valores interpolados (~2 ms) no núcleo
  (VE.20).

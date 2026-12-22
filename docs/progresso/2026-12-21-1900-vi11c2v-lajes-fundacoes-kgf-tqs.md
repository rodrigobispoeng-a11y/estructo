## 21/12/2026 — VI.11c2v: lajes e fundações com fck e fyk em kgf/cm² como o TQS (D-2430)

- Item: fila da frente A, «D-2429 nos pilares, lajes e fundações» (medir antes de estender).
- Medido antes (linha a linha, `tools/bench/linhas_validar_obra.py`, novo): blocos B1–B3 da obra-padrão 2,1–2,7 %
  abaixo do Prin. do TQS; sapatas S6/S7 da geometria 3,5–4,3 % abaixo; pilares P7/P8/P9 l1 ~2 % abaixo (os demais na
  mínima, iguais); lajes: o As das faixas FAP do TQS bate exato com 29,42/490,3 MPa.
- O que mudou: conversão única em `normas.materiais_6118` (`fck_kgf_tqs`, `fyk_kgf_tqs`; as vigas da D-2429 passam a
  usá-la); critérios `lajes_materiais_kgf_tqs` (As de flexão das lajes) e `fundacoes_materiais_kgf_tqs` (cálculo de
  blocos e sapatas; detalhe dos blocos com os valores da classe), os dois «sim», como o TQS.
- Placar (sem a folga de 3 casas, antes × depois): obra-padrão aço até 1 % 500 → 506/536 (B1–B3 a 0,5 %); geometria
  S6/S7 −4 → −2 %; esforços e reações iguais.
- Pendências: pilares (VI.11c2w, D-2431); S6/S7 da geometria ainda −2 % (largura da seção da flexão, a conferir).

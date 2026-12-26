## 08/12/2026 — Treliçadas das obras reais: justapostas e negativo na face (D-1390, D-1391)

- Item: diagnóstico «por que as treliçadas não são dimensionadas nas obras reais» (thread própria; censo nos .estr
  processados da emissão em lote: OBRA-2, OBRA-3, OBRA-10, OBRA-12, OBRA-11, OBRA-13, OBRA-9; ~120 treliçadas).
- Causas medidas: contorno não retangular (24), grelha do pavimento que não monta (31, três obras), V > VRd1 e negativo
  «não cabe na nervura» falsos nas vigotas justapostas (o esforço por metro × intereixo; a justaposta tem 9 cm), lado
  sem viga (3).
- O que mudou:
  - `trelicada.larguras_das_vigotas` (D-1391): a vigota leva a largura dela (intereixo; justaposta ≈ 9 cm).
  - `esforcos.MomentosLaje.negativo_face`/`faixas_face` e `trelicada.negativo(..., faixas=)` (D-1390): negativo da
    treliçada na face do apoio, nervura a nervura (Md = m·b da barra). OBRA-3 L103 sai com o φ6,3 c/15 da entrega.
  - `processamento._continuidades`: a recusa do negativo de continuidade fica na laje (antes derrubava o pavimento).
- Medido: V > VRd1 em 10 → 4 lajes; «não cabe» 3 → 1; OBRA-3 17 de 22 treliçadas dimensionadas (antes 15), OBRA-12
  12 de 17 (antes 6 sem aviso).
- Testes: `tests/test_trelicada_justapostas_face_d1390.py` (oráculos à mão).
- Pendências: contorno não retangular (fatia seguinte), grelha que não monta (S2-ELO-APOIO, S2-MOLA-REGRA,
  mecanismo), lado sem viga, VRd1 em vigotas correntes (OBRA-10 L203, OBRA-11 L203: aviso, como o TQS detalha).

## 15/12/2026 — GR.1 Desenho da grelha do pavimento como o do TQS

- `estructo/analitico/desenho_grelha.py` (sem Qt): monta do snapshot da grelha o desenho de dados no formato do
  GRE####.DWG (níveis 1, 2, 4–6, 11, 74, 81, 84, 85; textos «.35/.12c.096a2c.052a3c.017a4c.026T6», «ELA.18/.35/2.88/4/4»,
  «.19(2)»; blocos X, E, R, $ELA, $APOELA, ART). Exporta DXF com as cores do arquivo do TQS.
- Pasta do pavimento › Grelha › «Desenho da grelha» abre `JanelaDesenhoGrelha` (níveis liga/desliga, zoom, DXF).
- Cores da tela pela figura do editor de grelhas (D-2340).
- Testes: `tests/test_desenho_grelha_gr1.py` (textos e coeficientes G11 invertidos à mão), `test_pv1_produtos_pavimento`.
- Capturas: `tools/bench/capturar_gr1.py`; lado a lado com o GRE0004 fora do repositório.
- Diferença de modelo vista no desenho (não do desenho): a primeira barra de laje junto à viga de borda sai com
  b = 0,45 no Estructo e 0,35 no TQS; fica para a frente de validação da grelha.

AGUARDA VALIDAÇÃO: ok visual do Eng. Rodrigo no desenho da grelha.

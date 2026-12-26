## 10/12/2026 — rev-F841: variáveis sem uso tiradas à mão

Revisão do código inteiro, lote 1 (continuação das limpezas I4, #1205). Nada muda em cálculo, desenho ou tela.

- 39 sítios do ruff F841 (variável atribuída e nunca lida) corrigidos à mão em 26 arquivos: a atribuição sai
  inteira quando o lado direito não tem efeito (`z = {...}`, `nrm = (...)`, `fino = QPen(...)`), ou só o nome sobrando
  sai da desmontagem (`f, t, b = ...` → `f, b = ...`). Em `tools/ensaio_renderer/captura_three.py` o `app` vira `_app`:
  a referência mantém o QApplication vivo.
- `viga_desenho`: a busca do furo pelo nome (`f = next(...)`), cujo resultado não era usado, saiu.
- Ficam de fora, de propósito, os 12 sítios das cópias dos apps da família (motor da cortina e `muros/motor/estacas`,
  SapataCalc, VigaCalc, CalcPunc): essas cópias só mudam junto com o app de origem.

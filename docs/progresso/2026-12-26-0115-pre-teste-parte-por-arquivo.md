## 26/12/2026 — Pré-teste dividido por arquivo, não por teste

No pré-teste com CI_PARTE, cada processo do pytest (os 3 do xdist e a coleta dos seriais) coletava todos os arquivos
afetados e o conftest descartava os de outras partes. Com 2.082 arquivos (#2383), só a coleta levava de 8 a 14 min por
rodada, duas rodadas por parte: a parte 1 foi cortada no limite de 90 min sem falha.

`tools/ci/falhas.py` agora divide por arquivo quando há CI_PARTE: o maior arquivo vai para a parte menos carregada
(tamanho em bytes, mesma conta em toda máquina) e os processos rodam sem CI_PARTE. Na suíte inteira, 6 partes de 425
arquivos com o mesmo tamanho total; a coleta de uma parte leva ~2 min aqui. Nenhum teste muda de conteúdo; a suíte do
lote (8 partes pelo conftest) não muda. Testes em `tests/test_fila_ci.py`.

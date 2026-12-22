## 19/12/2026 — JA.8c: caixas só nas linhas que aparecem

Esquema de plotagem, Configuração do DWG e Estilos de plotagem montavam, ao abrir, as caixas de número e de lista das
93 partes (558, 372 e 279 caixas): era quase todo o tempo de abertura (perfil: `setCellWidget` e `addItems`).

- `estructo_ui/janelas/tabela_caixas.py` (`TabelaCaixas`): a linha ganha as caixas quando fica visível (mostrar, rolar,
  redimensionar) ou quando alguém pede `cellWidget` dela. `valor`, `definir` e `habilitar` leem e gravam sem criar a
  linha; o valor guardado passa por uma caixa-modelo da coluna (fora da tela, sem sinais), com as regras do Qt (faixa,
  casas decimais, texto fora da lista). Na 1ª vez que aparece, as colunas se ajustam às caixas visíveis.
- As três janelas leem e gravam pela tabela (`valor`/`definir`); a pintura da cor do nível segue igual (sinal da caixa
  e, no DWG, ao criar a linha).

Medidas (OBRA-7, nuvem, xvfb, `tools/bench/medir_aberturas.py`): Esquema 679 → 138 ms, DWG 404 → 135 ms, Estilos
495 → 142 ms. Capturas das três janelas, abertas e roladas até o meio, iguais pixel a pixel às da main 3302298.
Testes: `tests/test_tabela_caixas_ja8c.py` (caixa do Qt como oráculo do valor guardado; janela com todas as linhas
criadas como oráculo do que se lê) e os do esquema, DWG e estilos (280 passaram).

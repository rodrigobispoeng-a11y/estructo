## 06/12/2026 — Caixas e quadros com largura fixa (varredura)

Pedido do Eng. Rodrigo (05/12/2026 22h52–23h Cuiabá, thread ESTILO DE PLOTAGEM): a coluna «Grupos padrão» dos
Parâmetros de visualização mudava de largura com o botão clicado; depois, varredura completa: caixas, quadros e
cartões não podem variar a largura dependendo do botão clicado.

Varredura: um plugin de teste (fora do repositório) guardou cada janela de diálogo aberta pelos 395 arquivos de teste
de tela (190 janelas), clicou cada botão (diálogos modais neutralizados) e mediu a janela e cada quadro (QGroupBox,
QFrame com moldura, abas). Achados e correções:
- `BarraAplicarCancelar` (54 janelas): o texto do motivo ao lado de Cancelar/Aplicar quebra linha e não dita largura.
- Parâmetros de visualização: coluna dos grupos padrão com 280 px fixos.
- Editor de armaduras: o pedido do comando (ex.: «Ferro genérico: …») alargava a janela em 58 px; agora sai cortado.
- Calculadora de pilar: a aba «Interação N-Mx-My» alargava a janela em 100 px; o gráfico rola dentro da aba.
- Calculadoras de viga, pilar, seção oblíqua e alavanca: abrir ou recolher uma seção mudava os quadros em 10 px (a
  barra de rolagem aparecia e sumia); a barra vertical fica sempre reservada.
- Sapata corrida: o texto do resultado (B = …) alargava a caixa em 25 px; agora quebra linha.
Depois das correções, a mesma varredura nessas janelas não acha variação.
Fora do alcance da varredura: a janela principal (modelador) e painéis que os testes não abrem.
Teste: `tests/test_larguras_fixas_06_12.py` (falha antes, passa depois).

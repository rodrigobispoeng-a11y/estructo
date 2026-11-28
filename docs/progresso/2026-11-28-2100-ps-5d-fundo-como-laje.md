## 28/11/2026 — PS.5d Fundo da piscina detalhado como laje

Pedido do Eng. Rodrigo (28/11/2026 15h48 Cuiabá): «A laje de fundo é detalhada como laje».

- `estructo/aplicacoes/piscina_fundo_desenho.py`: plantas «PIS1 LF1 - Armadura positiva» e «- Armadura negativa»,
  documentos `armadura_laje` (pasta Lajes) no formato de ferros da laje. Cada planta tem:
  - a forma, com o contorno do fundo e as paredes, e o título «PA1.1 20/165» fora do contorno;
  - «LF1 h=25» no centro;
  - uma barra representativa por direção, com as dobras do U rebatidas (positiva: para cima ou para a esquerda;
    negativa: o contrário);
  - a faixa com a seta aberta e a largura, e a chamada ao longo da barra.

  As chamadas e os textos das faixas são ajustados com as mesmas funções da planta de lajes. Não há tabela no
  detalhe. As marcas são as da piscina.
- `piscinas/armacao.py`: o fundo e as paredes não dividem mais uma posição (campo `parte`).
- `piscina_desenho.py`: os croquis só das paredes e uma nota remetendo às plantas do fundo. O fundo continua nos
  cortes.
- `detalhar._piscinas`: gera o detalhe e as duas plantas, na escala do critério `lajes_escala_planta`. O «Refazer pelo
  cálculo» acha o detalhador pela chave («armadura_laje», «piscina»).
- Planta de laje reconhecida também pelo formato «laje»: chamada do próprio ferro e seta na faixa vazia
  (`comandos_documento._planta_de_laje`). `tqs/trava.py` não trata o fundo da piscina como laje do TQS.
- Testes: `tests/test_piscina_ps5d_fundo.py`, com quantidades, comprimentos, faixas e dobras conferidos à mão. A soma
  entre o detalhe e as plantas é igual à armação. Também cobrem o DXF e o Detalhar elementos.
- Capturas: `docs/capturas/ps-5d-fundo-positiva.png` e `ps-5d-fundo-negativa.png`.

Pendente: ok visual do Eng. Rodrigo; o PR abre depois que o #729 for mesclado.

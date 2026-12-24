## 24/12/2026 — PRE.16a: prancha de fôrma das peças no formato do TQS

**O que mudou**
- `aplicacoes/peca_pre_moldada_desenho.py` refeito: viga com planta, elevação, seção em 1:25 e quadro por pavimento; pilar em pé em duas vistas, com
  níveis, trecho do cálice hachurado e cortes. Decisões na D-2788.
- Critérios novos: escala das seções e distância das alças. A escala da fôrma passou de 1:25 para 1:50.
- PRE.16 dividida em três partes e adiantada na fila, a pedido do Eng. Rodrigo.

**Testes:** `tests/test_peca_pre_moldada_pre4.py` e `tests/test_secoes_pecas_pre4b.py`, com as medidas, o volume e o peso conferidos à mão.

**Pendências**
- Conferir com o desenho gerado pelo TQS no notebook.
- Armadura do pilar (PRE.16b) e da viga (PRE.16c).
- Ok visual do Eng. Rodrigo.

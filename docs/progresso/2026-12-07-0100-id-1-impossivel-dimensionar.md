## 07/12/2026 — ID.1: tarja «IMPOSSÍVEL DIMENSIONAR» nos elementos recusados

Pedido do Eng. Rodrigo (07/12/2026 00h12 e 00h13 Cuiabá): o elemento recusado aparece com a tarja «IMPOSSÍVEL
DIMENSIONAR» no estilo da «IGUALADO», com a geometria desenhada, sem armaduras, e a tarja por cima a 45°.

O que mudou:
- `desenho/tarja_igualado.py`: `tarjar_impossivel` (nível 244, faixa a 45° centrada numa caixa, letra mínima de 5 mm);
  `_por_tarja` aceita ângulo fixo e caixa; vermelho na tela (`cores_tela`).
- `aplicacoes/impossivel_dimensionar.py` (novo): o crivo da recusa por tipo (D-1290) e o detalhe só com a geometria
  de viga (elevação com apoios e seção), pilar (seção), sapata, bloco (planta) e muro (seção por trecho).
- Vigas, pilares, sapatas (isoladas, associadas e corridas), blocos e muros recusados saem com esse detalhe no
  «Detalhar elementos» e no processamento global; lajes recusadas ficam na planta sem ferro, com a faixa sobre elas.
- `detalhar.chave`: o detalhe impossível conta como o do elemento; o pilar em trechos («P2 Lances 1 - 6») troca com o
  impossível («P2») nos dois sentidos, sem sobrar detalhe velho.

Testes: `tests/test_impossivel_dimensionar.py` (12) e os testes das aplicações tocadas.

Pendências: alavanca, escadas, piscinas e cortinas recusadas (próxima fatia); nome da laje recusada na planta.
Capturas: `docs/capturas/id-1-*.png`. Aguarda o ok visual do Eng. Rodrigo (PR em rascunho).

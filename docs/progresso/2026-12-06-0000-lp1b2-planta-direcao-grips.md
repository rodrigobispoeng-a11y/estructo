## 06/12/2026 — LP.1b (2ª parte): planta do editor de armaduras, direção ativa, grips e capturas

Pedidos do Eng. Rodrigo (05/12/2026, 19h30–19h33 Cuiabá), sobre a primeira versão do editor de lajes protendidas:

- A planta de referência é IDÊNTICA à do editor de armaduras de lajes: `laje_desenho.documento_forma` (forma das
  vigas e pilares, títulos e nome/espessura das lajes, nos níveis e cores do editor) num `VistaDocumento`; RPU e RTE
  por cima como sobreposição (só vista).
- RPUs lançadas por direção, uma de cada vez, de forma independente: direção ativa (Geral › Direção e Planta ›
  Direção); só as RPUs dela aparecem e são criadas; a RPU nova leva a direção ativa.
- RPU escolhida com grips: pontas (comprimento, a ponta anda na direção do trecho), desvios (pontos intermediários
  clicados no lançamento) e bordas laterais (largura).
- Capturas do editor de armaduras (mesma barra e os mesmos modos do modelador) nos pontos de RPU, RTE e grips.

Testes: `tests/test_lajes_protendidas_editor.py` (10). Capturas em lajes-protendidas/capturas-estructo/lp1b2-*.png
(fora do repositório). Pendente: ok visual. Hipótese: RTE vale para as duas direções (aparece sempre).

## Renumerar RPUs (05/12/2026 19h41–19h42 Cuiabá)

Botão Planta › RPU › «Renumerar»: `numeracao.renumerar(edificio, "RPU", pavimento)` com a lógica de «Renumerar vigas»
do modelador (horizontais de cima para baixo e da esquerda para a direita; depois verticais da esquerda para a
direita e de baixo para cima), as duas direções juntas, títulos «RPU n»; com uma RPU escolhida, só ela; Ctrl+Z desfaz.
Rodrigo: os cabos recebem a mesma numeração da RPU (a cumprir na LP.5, geração dos cabos).

## 06/12/2026 — L.7c6: bitola fora do pico do furo e chamadas encostadas nos cantos

- **O que mudou**
  - `lajes/furos.tirar_pico_do_furo`: a camada positiva de cada direção sai do maior m fora da zona do furo; o
    agrupamento %M1/%M2 é refeito com as faixas da zona limitadas a ele. O excesso das faixas da zona
    (`furos.deficit`) entra no reforço do lado delas (`reforcar(..., extra=)`). Critério novo `lajes_furo_zona_pico`.
  - CT-25d: positivo em x ø 10 c/12 → ø 8 c/15, em y ø 8 c/10 → ø 6,3 c/12; reforço refeito com o excesso.
  - `aplicacoes/laje_desenho._resolver_choques_finais`: passada final na planta de lajes. Cada ferro com texto encostado
    procura o ponto e o lado da chamada, onde a linha da faixa cruza a barra e o lado e o recuo da largura «(L)», sem
    encostar em quem ainda não encostava. A chamada cruzada por linha de outro ferro pesa como texto encostado. Quem não
    acha lugar sozinho empurra os vizinhos (que podem trocar a barra representativa). A chamada de canto pode passar a
    ponta de dentro da barra e, em último caso, ir com linha de chamada.
  - Correção: as buscas da chamada de canto e dos tocos do furo mediam os títulos da fôrma (inserção à esquerda) como
    se a inserção fosse o meio; a caixa saía meia largura deslocada e a chamada caía sobre o «20/20»
    (`_caixa_da_anotacao`).
- **Testes**: `tests/test_laje_macica_furo_pico.py`, 7 testes. Oráculos à mão: zona, camada pelo maior de fora, As pela
  17.2.2 resolvida à mão, excesso por lado, número de barras do reforço; no CT-25d a bitola, o reforço cobrindo o pico
  e nenhum texto encostado nas duas plantas.
- **Dúvidas**: D-1142.
- **Pendências**: os U das faces do furo (D-1141) seguem a bitola do positivo perpendicular e ficaram menores com ela;
  conferir na revisão. As chamadas de canto ainda cruzam a linha de barras do negativo de borda (como antes).

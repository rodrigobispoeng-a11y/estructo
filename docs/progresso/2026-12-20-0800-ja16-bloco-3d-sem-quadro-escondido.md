## 20/12/2026 — JA.16: 3D do bloco sem o quadro escondido

Notebook (20/12, main d190681, janela real; a pilha JA.10–JA.14 já na main): bloco 931 → 613 ms, alavanca 616 → 319,
muro 641 → 308, estaca 410 → 239, punção 395 → 196 (P50). Na montagem do bloco, 25,6 % em `coluna.addWidget(centro)`
do visualizador (árvore cheia com o 3D) e 16,8 % no `Render()` síncrono do VTK dentro do Calcular.

- `Vista3DBloco.desenhar`: com o interator escondido não desenha; o `paintEvent` do QVTKRenderWindowInteractor faz o
  1º quadro. Sem OpenGL (janela fora da tela) e à mostra, igual a antes. `imagem()` continua desenhando.
- Roteiros: `tools/bench/medir_calcular_bloco.py` (A/B do Calcular); `telas_iguais_janela.py` com `ROLAR=` e o
  retângulo das diferenças; `ab_construtor_janela.py` com `PERFIL=1`; `medir_aberturas.py` grava o JSON em UTF-8 (no
  Windows quebrava no «⚙ critérios», achado na rodada do notebook).

Nuvem (xvfb, A/B alternado, P50 de 15): Calcular + ocupado depois 741 → 343 ms. Telas iguais fora da área do 3D (que
já varia entre duas rodadas da main). Testes: 3 novos + os 114 do bloco (offscreen e xcb).

Medido e não entregue: o visualizador do bloco montado de fora para dentro mudava a largura mínima em ~23 px; a Central
de critérios de fora para dentro só passava o custo do construtor para o show (abertura igual na nuvem) e um teste via
a linha ainda escondida (mostrar na volta seguinte).

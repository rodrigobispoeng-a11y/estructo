## 24/12/2026 — Revisão do código (elementos finitos): carga que o modelo 2D não calcula vira aviso

Leitura inteira de `estructo/mef`. As fórmulas conferidas na leitura estão certas; dois pontos corrigidos:

- um modelo 3D com carga em Y passado para 2D perdia essa carga sem avisar. O cálculo segue igual e agora traz o aviso com o
  caso e a direção que ficaram de fora, também na carga última com armaduras;
- na faixa Cargas, o valor digitado numa direção que o 2D esconde continuava guardado no campo e ia para a carga nova. Agora
  vale zero enquanto o campo está escondido.

Testes em `tests/test_mef_analise.py` e `tests/test_mef_janela.py`. Nenhum resultado numérico muda.

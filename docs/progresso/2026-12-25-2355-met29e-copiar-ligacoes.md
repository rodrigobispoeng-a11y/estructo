## 25/12/2026 — MET.29e: copiar ligações com mestre e escravas

Pedido do Eng. Rodrigo, com o Advance Steel como referência: copiar uma ligação com base em outra e copiar várias vezes, com mestre e escravas.

- «Copiar ligação» leva o detalhe da ligação escolhida a outras peças; a cópia se muda à parte, e os valores podem mudar antes de criar.
- «Copiar com vínculo» cria escravas e continua até o Esc. O que muda na mestre se refaz em todas, num Ctrl+Z só; o painel diz antes quais mudam e qual não cabe.
- A escrava aberta no painel só mostra os valores: «Ir para a mestre», «Escolher o grupo», «Tornar mestre» e «Soltar da mestre».
- «Trocar as ligações que já estão nas peças» faz a existente virar cópia; a que é detalhe calculado de uma ligação do projeto não se troca.
- Um grupo só com as ligações do projeto (D-3470), e a escrava não herda o resultado do cálculo (D-3471).
- Campo numérico desligado agora aparece desligado também nas caixas de número com setas.
- Não muda o cálculo, nem desenho de concreto armado, protendido ou pré-moldado.

Testes: `tests/test_copiar_ligacoes_met29e.py`. Capturas: `tools/bench/capturar_met29e.py`.

Pendência: ok visual do Eng. Rodrigo.

## 22/11/2026 — P.17q Hachura no modelador

Pedidos do Eng. Rodrigo de 20h44 a 20h49 (Cuiabá). Hipóteses em D-512.

- Causa do «não funcionava»: fora do modo fôrmas o comando só avisava no rodapé. Agora entra no modo fôrmas e segue.
- Ribbon Desenho › Chamadas: «Hachura retangular» (novo, canto oposto no cursor até o 2º clique, com prévia) e
  «Hachura por contorno» (vértices; Enter, C ou o 1º vértice fecham; prévia do contorno fechado até o cursor).
- Capturas na hachura: meio, perpendicular e mais próximo de qualquer face ou linha, além das ligadas.
- Padrões do CAD (`estructo/desenho/padroes_hachura.py`): a tela traça as linhas do acadiso.pat pelo ezdxf e o DXF grava
  o mesmo padrão com a mesma escala; janela com a amostra de cada padrão. Novos: Concreto, Areia, Madeira, Brita,
  Tijolo, Aço, Isolamento.
- Testes: `tests/test_hachura_cad.py` (oráculo do espaçamento do ANSI31 à mão), teste antigo de 11/11 ajustado ao comando
  que abre o modo fôrmas e às linhas do padrão na tela. Capturas `docs/capturas/p-17q-*.png`.
- 21h01 a 21h07, personalização: escala, ângulo, fundo sólido com transparência, borda (cor, espessura, estilo ou sem
  borda), vértices por grips e pelo painel, painel Propriedades da hachura (antes não havia descrição para ela no
  painel), hachura só no modo de plotagem, hachuras do usuário (`estructo/desenho/biblioteca_hachuras.py`) no edifício
  e no template, com padrão do usuário e arquivo .HACHURAS (D-512, itens 6 a 9). Capturas
  `p-17q-hachura-personalizada.png` e `p-17q-hachura-janela.png`.
- 21h19: no modelador (estados modelador e verificação do esquema padrão), o pilar que continua tem as linhas da
  hachura vermelhas (nível 1, 1 px) e o que morre é cheio vermelho; a hachura clara da variação de seção segue cinza
  (nível 11). Teste `tests/test_pilar_hachura_vermelha.py`, captura `p-17q-pilares-vermelhos.png`.
- 21h20: F4 na hachura selecionada já a move presa ao cursor; a prévia passou a seguir o contorno dela (antes, a caixa).
- Pendente: ok visual do Eng. Rodrigo (PR #575).

- 21h23: com a captura do TQS, o pilar que morre e o que continua ficam cheios no vermelho escuro (nível 12, #A60000) e
  com a borda no vermelho vivo (nível 1); o que continua mantém as linhas vermelhas de 1 px por cima do cheio. Captura
  `docs/capturas/p-17q-pilares-vermelhos.png`.
- 21h30: «o pilar que continua não deve ter hachura sólida»: o cheio vermelho escuro fica só no pilar que morre; o que
  continua volta às linhas vermelhas de 1 px sobre o fundo, com a borda vermelho vivo.

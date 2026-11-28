# 2026-11-28 03h00 — P.6h9: janela de análise da cortina de estacas

Pedido do Eng. Rodrigo (28/11/2026): «uma janela de análise exclusiva para a cortina de estacas, mostrando diagramas de
empuxo, diagrama de esforços, etc. No estilo do pórtico espacial, mas que mostre somente a cortina».

- `fundacoes/cortinas/visualizador.py` (sem Qt): os diagramas que o motor do MuroCalc já devolve por fase (pressões,
  esforços, deslocada, reações) postos no espaço no formato do visualizador do pórtico (`Cena3D`): plano vertical
  normal à cortina, no meio do trecho ou em cada estaca; empuxo ativo do lado contido e passivo do lado escavado;
  envoltória das fases cota a cota. Nada é calculado aqui.
- `estructo_ui/janelas/analise_cortina.py`: a janela nas regiões do visualizador do pórtico (barra com fase e trecho,
  grupos Resultado/Diagrama/Estações/Vista; árvore da cortina; tabelas dos valores e dos apoios; 3D com o cubo de vistas,
  fundo escuro, gradiente e legenda dos mesmos atores do pórtico). O cálculo roda numa linha de trabalho quando a janela
  abre sem resultado.
- `visualizador_esforcos.atores_diagramas` ganhou `titulo` e `conversor` opcionais (o pórtico não muda).
- Abre pelo botão «Análise…» do grupo Análise do painel da cortina e pela janela «Calcular contenção».
- Testes: `tests/test_cortina_p6h9.py` (extremos iguais aos do caso C12 do MuroCalc, geometria à mão, apoios, janela,
  cálculo fora da linha da interface, botão do painel). `tests/test_cortina_p6h*.py`, `test_visualizador_esforcos.py`
  passam.
- Capturas: `docs/capturas/P.6h9-analise-cortina-*.png`.

Aprovado pelo Eng. Rodrigo em 28/11/2026 02h32 UTC («Aprovado»).

## 27/11/2026 — Visualizador de esforços 3D (pórtico e grelha) no estilo do TQS

Thread «TQS vs ESTRUCTO» (pedido do Eng. Rodrigo, 27/11 18h31 Cuiabá): o visualizador do pórtico espacial e da grelha
com aparência e fluidez parecidas com as do TQS. Referência: docs.tqs id 396712721 (V24+; a V22 instalada tem o
visualizador antigo). Aguarda o ok visual; PR em rascunho.

O que mudou:
- `estructo/analitico/visualizador_esforcos.py` (sem Qt): diagramas 3D de N, Vy, Vz, T, My, Mz e da deformada em cada
  barra, para caso, combinação ou envoltória; filtro de piso inicial e final; escala automática; escala de cores da
  legenda (azul → vermelho).
- `estructo_ui/janelas/visualizador_esforcos.py`: uma janela para pórtico e grelha nas 4 regiões do TQS (barra de
  seleção com menus Selecionar e Visualizar e acesso rápido; árvore do edifício; dados do elemento com a tabela de
  estações; área 3D com o view cube). Diagrama cheio com gradiente, contorno, rótulos sem sobreposição (máximos e
  mínimos, todos ou nenhum), legenda, zoom dos diagramas, discretização, duas cores, isolar e mostrar todos, modelo 3D
  sobreposto com transparência, medir distância. Cálculo em segundo plano.
- Ribbon › Resultados › «Visualizador de esforços», com ícone e dica próprios.
- D-695 (direção de desenho dos diagramas, hipótese adotada).
- Capturas: `docs/capturas/visualizador-esforcos-portico.png` e `visualizador-esforcos-grelha.png`.

Testes (só os do item): `tests/test_visualizador_esforcos.py` (6, oráculo do pilar em balanço à mão) e
`tests/test_aparencia_controles.py` passam.

Pendências (fila): captura da V26 no Mod-Padrão para ajustar a aparência; isovalores nas lajes, cerca, ELU/ELS;
meta de fluidez medida (quadro hoje ~35 ms em renderização por software; abrir o pórtico ~35 s, quase todo no
`portico_resolvido`).

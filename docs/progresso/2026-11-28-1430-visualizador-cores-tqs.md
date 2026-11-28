# 2026-11-28 14h30 UTC — Visualizador de esforços com a aparência do TQS V26

Pedido do Eng. Rodrigo (28/11 13h49 UTC): «Pode fazer os ajustes para ficar igual ao TQS na aparência».

## O que mudou
- Paleta do TQS V26 medida na legenda da captura 43 (Mod-Padrão, ELU2, Myz): 14 faixas e 15 rótulos lineares
  entre máximo e mínimo, cor da faixa pelo valor normalizado por sinal (positivo ÷ máximo, negativo ÷ |mínimo|).
- Na cena a cor é acesa (maior canal 240) e corre contínua entre os centros das faixas; com o gradiente ligado o
  eixo de cada barra é pintado pelo valor (barras quase nulas em verde-água, como no TQS).
- Legenda «Unidade: …» no canto superior esquerdo, em Courier cinza, maior que os valores.
- Fundo grafite do TQS, valores em rosa, títulos de pilar/viga/laje nas cores do TQS.
- Enquadramento pelas barras do modelo analítico e pelos diagramas (a grelha ficava no canto).
- Mantido o controle de sobreposição dos valores (regra de 28/11 06h21: não copiar o texto sobreposto do TQS).

## Testes
`tests/test_visualizador_esforcos.py` (oráculo: rótulos e cores da legenda da captura 43), `test_vista_analitica`,
`test_modelo_analitico_janela`: passam.

## Capturas
`docs/capturas/visualizador-esforcos-cores-tqs-portico.png`, `docs/capturas/visualizador-esforcos-cores-tqs-grelha.png`.
Lado a lado com o TQS fora do repositório (pasta do projeto, visualizador/lado-a-lado-28-11/).

## Pendências
- Vínculos da grelha: o TQS desenha cubos bege nos pilares; aqui continuam esferas (molas).
- AGUARDA VALIDAÇÃO: ok visual do Eng. Rodrigo.

## Pedidos de 28/11 10h17–10h19 (Cuiabá)
- Pilares da grelha (apoios elásticos) como cubos bege translúcidos, cor medida na captura 01 do TQS.
- Linhas de discretização dos diagramas como no TQS: 16 ordenadas por barra, na cor da faixa escurecida.
- Transparência do cheio dos diagramas no deslizante «Transparência» do grupo Diagrama.
- «Modelo 3D» (volumetria do edifício) grafite escuro, arestas discretas e 92 % transparente por padrão.

# Conceito A — referências de interface

Ideia inicial da interface, a ser seguida (Eng. Rodrigo, 05/11/2026). São estudos de composição e
interação, **não capturas de software nem resultados verificados**: cotas, seções, barras,
diagramas, valores e datas são ilustrativos e nunca servem de oráculo de cálculo.

| Arquivo | Tela | Uso principal |
|---|---|---|
| `estructo-modelagem-clara-v01.png` | Modelagem: planta do pavimento + 3D sincronizado + propriedades da viga | Shell, ribbon, árvore, inspector, lançamento com 3D (PLANEJAMENTO 5) |
| `estructo-acoes-combinacoes-conceito-a-v01.png` | Análise: vento em elevação, tabela de casos e combinações, propriedades da ação | Tabelas editáveis, entrada de dados no inspector |
| `estructo-modelo-analitico-conceito-a-v01.png` | Análise: planta analítica + pórtico espacial + consistência do modelo | Painel inferior de ocorrências com severidade |
| `estructo-resultados-conceito-a-v02.png` | Análise: deformada + esforços concomitantes + consulta e comparação TQS | Tabela de resultados, estados "aguardando validação" e "prévia ilustrativa" |
| `estructo-armaduras-ifc-v01.png` | Detalhamento: armadura da viga + 3D da ligação + propriedades da barra (IFC) | Editor de armaduras, tabela de barras, plano de corte |
| `estructo-plantas-pranchas-conceito-a-v01.png` | Detalhamento: planta de formas + prévia da prancha + conjunto de emissão | Vistas, pranchas, carimbo, revisões |
| `historico/estructo-resultados-conceito-a-v01.png` | Versão anterior de Resultados | Superada: sugere ler um arquivo `.tqs` proprietário, o que o PLANEJAMENTO proíbe. A v02 usa baseline JSON |

## Elementos comuns a reproduzir

1. **Barra de título** azul-marinho escura: logotipo, "ESTRUCTO | <obra>", separador, nome do ambiente atual.
2. **Ribbon** em fundo claro: abas na ordem Projeto, Modelagem, Vigas, Pilares, Lajes, Fundações, Protensão, Análise, Detalhamento, BIM. Aba ativa em negrito com sublinhado verde-petróleo. Comandos grandes (ícone + rótulo + seta de menu) e comandos pequenos empilhados em até 3 linhas, agrupados com o nome do grupo embaixo e separadores verticais.
3. **Painel Projeto** à esquerda: cabeçalho com título e fechar, barra de ícones (novo, abrir, salvar), árvore com ícones (Critérios, Materiais, Pavimentos com Cobertura → Térreo e Fundações, Vistas, Ações, Modelo analítico, Resultados, Pranchas). Item ativo com fundo verde-claro.
4. **Área central** com uma ou duas vistas lado a lado, cada uma com aba (título + fechar), barra de ferramentas própria (selecionar, mão, zoom, enquadrar, janela, camadas/visibilidade) e indicador de eixos XYZ no canto.
5. **Inspector** à direita: cabeçalho ("Propriedades", "Cota selecionada", "Consulta de resultados") com fixar e fechar; ícone e nome do objeto; grupos recolhíveis (Geral, Seção, Material, Outros…); rótulo à esquerda, campo à direita, **unidade fora do campo**; valores calculados em texto não editável; botão principal largo verde-petróleo no rodapé ("Aplicar").
6. **Painel inferior** opcional (tabela de barras, conjunto de emissão, consistência do modelo) com cabeçalho recolhível e ações à direita.
7. **Barra de estado**: à esquerda o estado do modelo com ícone âmbar ("Modelo alterado • análise pendente"); campo **Comando** com o pedido atual ("Primeiro ponto da viga:"); coordenadas X, Y, Z; **Capturas** com caixas Ponto, Extrem., Interseção, Perpend., Ortog.
8. Tipografia sem serifa, legível; ícones de traço fino de uma mesma família; seleção destacada em verde-petróleo nas vistas e nas tabelas.

## O que a interface precisa deixar claro sempre

- Dado ilustrativo, cálculo não verificado ou prévia aparecem com aviso explícito (âmbar), como "Prévia ilustrativa • não representa processamento executado".
- Estado nunca só por cor: ícone e texto.

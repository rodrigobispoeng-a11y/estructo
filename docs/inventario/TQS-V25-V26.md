# Novidades do TQS V25 e V26 como referência para o Estructo

Fonte: páginas públicas de novidades da TQS (https://www.tqs.com.br/v25/ e https://www.tqs.com.br/v26/),
lidas em 07/11/2026 a pedido do Eng. Rodrigo. Resumo com palavras nossas, sem copiar o texto das páginas.
A referência de paridade é a V26.8.42 desde 13/11/2026 (decisão do Eng. Rodrigo; antes, a V22 plena); a V25 é usada pelo Python oficial. Uma novidade
listada aqui é **referência de recurso**, não promessa de paridade: paridade só com caso comparado.

## O que já está no Estructo ou no ROADMAP

| Novidade TQS | Versão | Onde fica no Estructo |
|---|---|---|
| Identificação de elementos com prefixo, sufixo e dígitos | V25 | Feito em 07/11/2026: padrão de títulos com prefixo, dígitos, sufixo e próximo título livre para os quatro tipos; o botão funciona hoje em pilares e vigas (lajes e fundações quando forem lançadas) |
| Notas associadas a vigas, pilares, lajes e fundações que saem nos desenhos | V25 | Feito em 07/11/2026 (dado): nota do padrão de títulos com local (fôrmas, detalhamento). Desenho no G05A/G11A |
| Adaptação plástica em vigas | V25 | Campo da viga (D.2K); critério automático no dimensionamento (G08) |
| Cargas móveis por trem-tipo (NBR 7188:2024) | V25 | Comando Carga móvel registrado (D.2L); cálculo no G05 |
| Vento NBR 6123:2023: vizinhança, S2, dinâmico, conforto | V25 | Aba Vento (D.2Q) e assistente de vento (PLANEJAMENTO 9, G05/G14) |
| Gerenciador com avisos e erros em janela própria com filtros, tema claro/escuro | V25 | Painel Ocorrências (B.2/D.2J) e tema escuro (D.2M) |
| Visualizadores salvando a vista em DWG | V25/V26 | Exportação DXF/DWG das vistas (G03) |
| Importação de IFC com filtros, níveis de corte e prévia 3D | V25/V26 | Aba BIM (G.13) |
| Coordenadas compartilhadas com o Revit | V26 | Origem e norte do projeto já existem (C.1); uso no IFC (G.13) |
| Marcações de furação vindas do BIM (padrão Abrasip) | V26 | Compatibilização (D.2O) e furos em viga (D.2L); importação no G.13 |
| Viewport: camada de anotações que sobrevive à regeração | V26 | Princípio do PLANEJAMENTO 11.3 (reconciliação) e G.8 |
| Detalhes 3D automáticos de vigas, pilares e fundações | V26 | Prancha de cortes e perspectivas (G.10) |
| Catálogo de desenhos (blocos com categorias, miniaturas, notas típicas) | V26 | Blocos de detalhes típicos (D.2N, G.6) |
| Editor gráfico com árvore de objetos e tabela de propriedades | V26 | É o padrão do Estructo (árvore + painel Propriedades) |
| Ponderadores das combinações ELU (NBR 8681) nos Dados do edifício | V26 | Critérios por edifício (D.2F); combinações no G05 |
| Planta de cargas na base dos pilares | V26 | Planta de cargas (Análise › Resultados) e cargas para fundação (G09) |
| Curva N-Mx-My em 3D | V26 | Visualizador de verificação de pilares (G08) |
| Python: modelador interativo, pranchas, desenhos | V26 | API Python própria do Estructo (depois do R2) |
| Peso próprio de laje customizável por forma e material | V26 | Seções de laje do catálogo (C.3) e cargas (G05) |
| Restaurador de backup | V26 | Compactar e restaurar modelo (D.2N, G.15) |

## Ideias novas para avaliar (não entram sem decisão)

- Cotagem automática da planta de fôrmas (V25).
- Cores por diâmetro nas armaduras e impressão colorida sem tabela de plotagem (V25).
- Editor rápido de vigas com diagrama de armadura necessária × existente atualizado na edição (V25/V26).
- Comando para alterar a escala de todos os pavimentos de uma vez (V26).
- Unir nervuras (anuladores) em lajes nervuradas (V26).
- Índices de carbono incorporado no relatório de custos (V25/V26).
- Busca na documentação com resumo por IA dentro do programa (V25/V26).
- Pilares mistos (MetalCheck, NBR 8800:2024), alvenaria estrutural e paredes de concreto: fora do escopo atual.

## Observações

- A página da V26 diz que a emenda de 2026 da NBR 6118 ainda será avaliada pela TQS: a comparação com o
  TQS continua no perfil 2014 (PLANEJAMENTO 19.1A).
- A V25 exige conexão com a internet para processar; no Estructo o objetivo é processar sem depender de rede.

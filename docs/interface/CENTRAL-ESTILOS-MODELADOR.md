# Central de estilos do modelador (plano)

Pedido do Eng. Rodrigo em 10/11/2026 05h11: critérios para a letra do círculo de eixo, o tipo e a cor das linhas, e o
plano de uma central para editar critérios de desenho, estilo de letra, tamanhos, linhas e estilos de vista do modelador.

## O que já existe e fica

| Onde | O que guarda | Janela |
|---|---|---|
| `Projeto.estilo_3d` (`estructo/estilo3d.py`) | cor e transparência por tipo no 3D, seção cortada | Estilos de visualização (I.6c/I.6d) |
| `Projeto.modelos_vista` | o que cada modelo de vista mostra (modelagem, fôrmas, verificação) | Modelos de vista (D.2M) |
| `Projeto.padroes_titulo` | prefixo, sufixo e nota dos títulos por elemento | Padrões de título |
| `Projeto.criterios_pranchas` | folha, selo, margens, relação do aço | Critérios de distribuição |
| `DesenhoPlanta` (cada anotação) | fonte, negrito, itálico, altura, margem, borda | painel Propriedades |
| `Projeto.estilo_planta` (`estructo/estilo_planta.py`, novo) | eixos de locação: texto, bolha, linha, espessura, cor | Estilos da planta (primeira página da central) |

Os números de engenharia (γc, γs, grelha…) continuam na Central de critérios: são valores de cálculo, com norma,
escopo e invalidação. A central de estilos é só aparência do desenho e da vista: não invalida processamento.

## A central (uma janela, árvore à esquerda como a Central de critérios)

1. **Textos**: fonte padrão, altura em mm de papel por família (títulos de elementos, cotas, níveis, anotações),
   negrito e itálico. Hoje as alturas estão fixas em `estructo/planta.py` (`ALTURAS_TEXTO_MM`) e os símbolos em
   `estructo_ui/planta/vista.py` (`SIMBOLO_NIVEL_*`, `SETA_INCLINACAO_MM`, `CHAMADA_MM`, `NUVEM_MM`): passam a ler
   daqui, com os valores atuais como padrão.
2. **Linhas**: tipo (contínua, tracejada, traço-ponto…), espessura impressa e cor por categoria: eixos (feito),
   contorno de pilar e viga, linhas ocultas, vizinhos (Abaixo e Acima), cortes, linhas de construção.
3. **Eixos** (feito nesta etapa): altura da letra da bolha, raio da bolha, tipo, espessura e cor da linha.
4. **Estilos de vista**: as cores do fundo claro e escuro da planta, hachura de pilar, cor da seleção; entra junto
   com os Modelos de vista (D.2M) numa aba só.
5. **3D**: a janela de Estilos de visualização vira uma página da central (sem mudar o `estilo_3d`).
6. **Camadas DXF**: o mapa categoria → camada TQS (LAYERST.DAT do escritório) fica ao lado das linhas, para o
   DXF sair com o mesmo estilo da tela (quando a exportação DXF chegar).

## Regras

- Valores em mm de papel, como os textos: o desenho acompanha a escala da vista.
- Guardado no projeto (vai junto no arquivo) e pela pilha das configurações (como o estilo 3D); um modelo de
  estilo do escritório poderá ser importado e exportado (mesmo caminho dos templates de edifício).
- Cada página da central entra com teste: o valor alterado muda o desenho (altura medida, estilo da caneta, cor).

## Ordem proposta

1. Eixos (feito em 10/11/2026).
2. Textos (alturas e fonte) e Linhas da planta.
3. Juntar Modelos de vista e Estilos 3D na mesma janela.
4. Camadas DXF, quando o DXF de fôrmas entrar.

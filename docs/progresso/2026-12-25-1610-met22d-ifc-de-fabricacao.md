## 25/12/2026 — MET.22d: edifício metálico do IFC de fabricação e pranchas no padrão da referência

**O que mudou:** o comando «Edifício metálico do IFC» (aba BIM) cria no projeto o edifício com os pilares, as vigas e as peças exatas do arquivo: chapas, furos, parafusos,
chumbadores e blocos. As pranchas da estrutura metálica foram refeitas no padrão do projeto de referência: perspectiva, locação com as bases, planta de montagem com as
chamadas dos detalhes, torres de escada com planta, cortes e perspectiva, elevações, bases e ligações em planta e vistas, conjuntos em três vistas com trechos interrompidos,
cotas acumuladas e cortes, chapas com o contorno e a dobra, simbologia dos furos e lista de material. O edifício sem IFC usa as mesmas pranchas com as ligações dos
critérios. Dois critérios novos: escala do conjunto do pilar e da viga.

**Código:** `modelo/pecas_detalhadas.py`, `bim/leitura_aco_ifc.py`, `aco/pecas_exatas.py`, `geometria/vista_de_solidos.py` (vista em linhas com ocultas e cortes) e
`aplicacoes/metalica_{cena,vistas,bases,ligacoes,plantas,elevacoes,conjuntos}.py`. O `metalica_montagem.py` da MET.22 saiu. Cada conjunto grava em
`aplicacao["elementos"]` os ids do modelo que ele cobre.

**Desempenho:** a obra de referência (124 perfis de pilar, 1.106 de viga, 2.824 chapas) dá 227 desenhos em 47 folhas A1. As folhas são montadas em 6 s (eram 297 s, por
calcular de novo a caixa de cada desenho a cada folha tentada). O limite de 20 folhas de continuação não vale mais para a metálica.

**Conferência:** contra a contagem direta do arquivo, as mesmas 2.638 chapas com marca, os mesmos 1.198 perfis e barras e os mesmos 4.718 parafusos.

**Testes:** `tests/test_ifc_metalico_met22d.py`, com um IFC sintético gravado no teste e contas à mão (peso, comprimento, furos, contagem, blocos, comando). Corrigido por
eles: os eixos no edifício só com peças do IFC, as bases sem chumbadores no arquivo e o pilar sem bloco, que ficava fora da locação.
O teste da assinatura do edifício de concreto (`test_pre_moldado_dados_pre3.py`) passou a tirar os campos do vento da MET.21c2, que já ficavam fora da assinatura.

**Revisão independente:** a primeira rodada reprovou por casos de borda, todos corrigidos com teste: giro e translação do edifício, parafusos do elemento apagado, peças de
mesma marca com chapa ou furo em outro lugar, arquivo sem marcas, só com pilares ou com perfil fora do catálogo, fixador desconhecido, corpo sem geometria e marca repetida
entre o arquivo e os critérios (D-3164).

**Pendências:** ok visual do Eng. Rodrigo; soldas (D-3164); chapas de nó (MET.22b); verificação da ligação típica (MET.22c).

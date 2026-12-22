"""IU.F45 (11/12/2026): os nomes das ferramentas da aba «Protensão» e os cliques que cada uma pede, à parte de
`protensao.editor`. O registro das ferramentas do editor de armaduras (`desenho.ferramentas_protensao`) só precisa
destes nomes, e importar o editor de cabos levava junto o ezdxf (0,6 s) na partida do programa, antes de abrir
qualquer viga protendida. `protensao.editor` continua com os mesmos nomes (importados daqui). Sem Qt, sem ezdxf.
"""
from __future__ import annotations

# nome da ferramenta → número de cliques
FERRAMENTAS = {"Eixo": 1, "Seção": 1, "Cota": 2, "Ancoragem": 1, "Encontro": 1, "Mover eixo": 2,
               "Mover seção": 2, "Mover camada": 2, "Curva": 2, "Apagar": 1, "Elevação do cabo": 2,
               "Trecho reto do cabo": 3}
PEDIDOS = {"Eixo": ("Posição do eixo",), "Seção": ("Posição da seção",),
           "Cota": ("Primeiro ponto da cota", "Segundo ponto da cota"),
           "Ancoragem": ("Clique na ancoragem (ativa → passiva → sem)",),
           "Encontro": ("Ponto de encontro das camadas com o cabo médio",),
           "Mover eixo": ("Clique no eixo", "Nova posição"), "Mover seção": ("Clique na seção", "Nova posição"),
           "Mover camada": ("Clique na ancoragem da camada", "Nova altura na face"),
           "Curva": ("Clique no ponto de controle da curva", "Nova posição"),
           "Apagar": ("Clique no eixo, seção, cota, balão ou nó",),
           "Elevação do cabo": ("Ponto do cabo médio", "Nova altura"),
           "Trecho reto do cabo": ("Início do trecho", "Fim do trecho", "Altura do trecho")}

"""Constantes e auxiliares da janela principal usados por mais de um módulo de `estructo_ui.principal` (item 10 da
revisão de otimização, 24/11/2026). Copiados sem mudança de `janela_principal.py`, que os reexporta."""
from __future__ import annotations

from estructo_ui import volumetria as vol_ui


# J.3g: formas temporárias da aba Desenho (comando da planta → nome na barra de estado)
FORMAS_DESENHO = {"polilinha": ("Polilinha", "clique os vértices; clicar no primeiro fecha (Esc encerra)"),
                  "retangulo": ("Retângulo", "clique dois cantos opostos (ou digite @dx;dy)"),
                  "poligono": ("Polígono", "clique o centro e um vértice"),
                  "circulo": ("Círculo", "clique o centro e um ponto da circunferência (ou digite o raio)"),
                  "arco": ("Arco", "clique o início, um ponto do arco e o fim"),
                  "elipse": ("Elipse", "clique o centro, a ponta do primeiro eixo e o outro semi-eixo (clique ou digite)")}
# J.3h: texto e símbolos gravados da aba Desenho (comando da planta → nome e dica na barra de estado)
ANOTACOES_DESENHO = {"texto": ("Texto", "clique o ponto de inserção (canto de baixo à esquerda)"),
                     "detalhes_tipicos": ("Detalhe típico", "clique o ponto de inserção (canto de baixo à esquerda do detalhe)"),
                     "nivel": ("Nível em planta", "clique o ponto do símbolo"),
                     "nivel_vista": ("Nível em vista", "clique o ponto do nível (ponta do triângulo)"),
                     "inclinacao": ("Inclinação", "clique o início e o fim da seta (a ponta indica a descida)"),
                     "nota": ("Nota", "clique o canto de baixo à esquerda da caixa"),
                     "eixo": ("Eixo inclinado", "clique o início e o fim do eixo (o nome segue o último); o grip das "
                              "pontas é livre"),
                     # pedido de 11/11/2026 09h04: o grip dos eixos horizontal e vertical anda só na direção do eixo
                     "eixo_horizontal": ("Eixo horizontal", "clique o início e o fim do eixo: o fim fica na mesma altura "
                                         "(o nome segue o último)"),
                     "eixo_vertical": ("Eixo vertical", "clique o início e o fim do eixo: o fim fica no mesmo "
                                       "alinhamento (o nome segue o último)"),
                     "nivel_laje": ("Nível da laje", "clique dentro da laje onde vai a marca de nível"),
                     "tipo_vazio": ("Tipo do vazio", "clique dentro do vazio e escolha o nome (fosso do elevador, shaft, D.E....) ou «Não é vazio» (sai sem o X na emissão)"),
                     "furo_viga": ("Furo em viga", "clique na viga, no centro do furo"),
                     "consolo": ("Consolo", "clique na face do pilar ou da viga; no terço do meio da face do pilar, o consolo "
                                 "fica centrado"),
                     # fatia 1 da frente de cargas (22/11/2026, D-461)
                     "carga_pontual": ("Carga pontual", "clique no ponto da carga (pilar, viga ou laje); a janela pede "
                                       "FX, FY, FZ, MX e MY"),
                     "impacto_pilar": ("Impacto em pilar", "clique no pilar do estacionamento; a janela pede a proteção, a "
                                       "distância à via e a direção do tráfego (NBR 6120, Tabela 14)"),
                     "empuxo": ("Carga de empuxo", "clique o início e o fim da linha (o aterro fica à esquerda); a janela "
                                "pede a planta da base e as pressões"),   # EMP.3 (D-2274)
                     "parede_laje": ("Parede sobre laje", "clique os vértices da parede sobre a laje e Enter; a janela pede "
                                     "o tipo e a altura (ou o valor)"),
                     "carga_viga": ("Carga em trecho de viga", "clique no início e no fim do trecho, sobre a viga; a "
                                    "janela pede a parede ou o valor"),
                     "carga_regiao": ("Carga em região da laje", "clique os vértices da região dentro da laje e Enter; "
                                      "a janela pede o valor por área"),
                     "reservatorio_concreto": ("Reservatório", "clique onde fica o canto externo de baixo, à esquerda; Esc "
                                               "cancela"),            # RS.4
                     "adicional_laje": ("Adicional em laje", "clique dentro da laje; a janela pede o valor por área, "
                                        "que vale na laje inteira"),
                     "reservatorio": ("Reservatório", "clique no centro da caixa d'água; a janela pede o modelo "
                                      "(lista Fortlev) ou as dimensões"),
                     "cobertura": ("Carga de cobertura", "clique em dois cantos opostos do retângulo da cobertura; a "
                                   "janela pede o tipo de telhado"),
                     "dividir_viga": ("Dividir viga", "clique na viga, no ponto do corte"),
                     "viga_viga": ("Viga × viga", "clique perto da ponta da viga 1 e depois perto da viga 2: as pontas "
                                   "vão até o cruzamento dos eixos"),
                     "ajustar_face": ("Ajustar face", "clique perto da face da viga que vai andar e, depois, perto da "
                                      "face do pilar ou da viga de referência"),
                     "titulo_planta": ("Título da planta", "clique o ponto do título (a escala vai embaixo)"),
                     "nuvem": ("Nuvem de revisão", "clique dois cantos opostos da nuvem"),
                     "hachura": ("Hachura por contorno", "clique os vértices e Enter, C ou o primeiro vértice "
                                 "fecham (dois cantos e Enter: retângulo); abre o modo fôrmas (Ctrl+P)"),
                     "hachura_retangulo": ("Hachura retangular", "clique o primeiro canto; o canto oposto acompanha o "
                                           "cursor até o segundo clique; abre o modo fôrmas (Ctrl+P)"),
                     "chamada": ("Texto com chamada", "clique a ponta da chamada e depois onde vai o texto"),
                     "tag": ("Tag", "clique a ponta da chamada e depois o centro da tag"),
                     # CD.2 (Eng. Rodrigo, 05/12/2026: «comum a todos os editores»): a descrição do elemento clicado
                     "tag_inteligente": ("Tag inteligente", "clique no pilar, na viga ou na laje e depois onde vai a "
                                         "descrição (sai sozinha: «P1» e «20/40», «V2» e «15/50»)"),
                     # cotas (pedidos de 11/11/2026 00h28 a 00h32)
                     "cota_linear": ("Cota linear", "clique os dois pontos e depois a posição da linha de cota (acima "
                                     "ou abaixo dá cota horizontal; ao lado, vertical)"),
                     "cota_alinhada": ("Cota alinhada", "clique os dois pontos e depois a posição da linha de cota, "
                                       "paralela aos pontos"),
                     "cota_continua": ("Cota contínua", "clique os dois pontos e a posição da primeira cota; cada "
                                       "clique seguinte cota do último ponto até ele na mesma linha; Enter conclui"),
                     "cota_angular": ("Cota angular", "clique o vértice, um ponto de cada lado e a posição do arco"),
                     "cota_arco": ("Comprimento de arco", "clique o início, um ponto no meio e o fim do arco, e "
                                   "depois a posição da cota"),
                     "cota_raio": ("Cota de raio", "clique o centro e um ponto da circunferência"),
                     "cota_diametro": ("Cota de diâmetro", "clique o centro e um ponto da circunferência")}
ANOTACOES_DESENHO.update(vol_ui.DICAS)          # N.2: sólidos de volumetria
class CargaInternaPlanta:
    """23/11/2026: carga que mora numa lista da laje ou da viga (adicional, região, parede, carga na viga), escolhida
    na planta pelo ID derivado (`cargas_internas.id_da_carga`)."""

    def __init__(self, ident: str, dono, lista: str, indices, cargas) -> None:
        from estructo.modelo import cargas_internas as ci
        self.id, self.dono, self.lista, self.indices, self.cargas = ident, dono, lista, tuple(indices), list(cargas)
        self.nome = ci.nome_da_carga(dono, lista, self.cargas[0]) if self.cargas else dono.nome
def _edificio_do_local(local: str) -> str:
    return (local or "").split(" › ")[0]
def _mesmo_editor(aberto, alvo) -> bool:
    """Pedido de 10/11/2026 00h18: um só modelador por edifício; abrir outro pavimento troca a planta nele."""
    if aberto.modelador and alvo.modelador:
        return _edificio_do_local(aberto.local) == _edificio_do_local(alvo.local)
    return aberto.chave == alvo.chave
AVISO_LAJE_PRESA = "As lajes de contorno por vigas ficaram no lugar: o contorno vem das vigas"   # pedido de 10/11/2026 00h00
ALTURA_REVISAO_MM = 5.0          # número da revisão no meio da nuvem: maior que os textos comuns (2,5 mm)
PREFIXO_DESENHO = {"Texto": "T", "Nível": "N", "Inclinação": "I", "Nota": "NT", "Título": "TP", "Nuvem": "R",
                   "Chamada": "TC", "Tag": "TG", "Hachura": "HC", "Detalhe": "DT", **{t: "CT" for t in ("Cota linear", "Cota alinhada", "Cota angular",
                                                                      "Cota de arco", "Cota de raio",
                                                                      "Cota de diâmetro")}}
# Tipos do filtro de seleção da aba Modelo (D.2J, MOD-03)
TIPOS_SELECIONAVEIS = ("Pilares", "Vigas", "Lajes", "Fundações", "Cargas", "Cotas e textos")

"""Parâmetros de visualização da planta (pedido do Eng. Rodrigo, 11/11/2026 10h02 e 10h16; modelo: a janela de
parâmetros de visualização do TQS que ele enviou). Sem Qt.

Abas por elemento, uma caixa por item. Cada item liga ou desliga uma ou mais partes do esquema de plotagem
(`esquema_plotagem.PARTES`); o resto da aparência (cor, linha, espessura) continua vindo do esquema, no estado da
vista. Os grupos Modelo, Fôrmas e Verificação carregam o que o esquema mostra em cada estado; Predefinido 1 e Predefinido 2, e o
"padrão" (Ler/Gravar padrão), são do usuário.

Hipóteses (DUVIDAS D-72): as abas Fundações, Cargas, 3D e BIM do TQS ficam para quando esses desenhos existirem na
planta; trocar o estado da vista (Ctrl+P, Ctrl+Shift+V) volta aos itens do estado; um item ligado que o estado
esconde aparece com a aparência da verificação ou do modelador.
"""
from __future__ import annotations

from estructo.desenho import esquema_plotagem as ep

ABAS: dict[str, tuple[tuple[str, str, tuple[tuple[str, str], ...]], ...]] = {
    "Vigas": (
        ("viga.faces", "Faces", (("Viga", "face"), ("Viga", "oculta"), ("Viga", "preenchimento"))),
        ("viga.titulo", "Título", (("Viga", "titulo"),)),
        ("viga.dimensoes", "Dimensões", (("Viga", "dimensao"),)),
        ("viga.eixos", "Eixos", (("Viga", "eixo"),)),
        ("viga.vinculacoes", "Vinculações", (("Viga", "apoio"),)),
        ("viga.nos", "Nós", (("Viga", "no"),)),
        ("viga.furos", "Furos em vigas", (("Furo de viga", "quadro"), ("Furo de viga", "titulo"))),
        ("viga.consolos", "Consolos", (("Consolo", "contorno"), ("Consolo", "titulo"))),
        ("viga.desniveis", "Desníveis hachurados", (("Viga", "desnivel_negativo"), ("Viga", "desnivel_positivo"))),
        ("viga.protendidas", "Vigas protendidas hachuradas", (("Viga", "protendida"), ("Viga", "protendida_listras"))),
    ),
    "Pilares": (
        ("pilar.secao", "Seção", (("Pilar", "contorno"), ("Pilar", "preenchimento"), ("Pilar", "hachura_continua"),
                                  ("Pilar", "morre"))),
        ("pilar.titulo", "Título", (("Pilar", "titulo"),)),
        ("pilar.dimensoes", "Dimensões", (("Pilar", "dimensao"),)),
        ("pilar.centro", "Ponto do centro (CG)", (("Pilar", "centro"),)),
    ),
    "Lajes": (
        ("laje.mostrar", "Mostrar", (("Laje", "contorno"), ("Laje", "preenchimento"))),
        ("laje.titulo", "Título", (("Laje", "titulo"),)),
        ("laje.dimensoes", "Dimensões", (("Laje", "dimensao"),)),
        ("laje.desniveis", "Desníveis hachurados", (("Laje", "desnivel_negativo"), ("Laje", "desnivel_positivo"))),
        ("laje.furos", "Furos e aberturas", (("Abertura", "contorno"), ("Abertura", "diagonais"))),
        ("laje.bordos", "Bordos", (("Bordo", "linha"),)),
        ("laje.escadas", "Escadas", (("Escada", "contorno"), ("Escada", "degraus"))),   # K.9b3
        ("laje.paineis", "Painéis alveolares", (("Laje", "paineis"),)),                           # PRE.8
        ("laje.direcao", "Direção das vigotas", (("Laje", "direcao"),)),                          # P.11a
        ("laje.rampas", "Rampas hachuradas", (("Laje", "rampa"), ("Laje", "rampa_interrupcao"))),   # 13/12/2026
        ("laje.cubetas", "Cubetas e enchimentos", (("Cubeta", "contorno"), ("Cubeta", "interno"),
                                                   ("Cubeta", "enchimento"),
                                                   ("Cubeta", "enchimento_trelicada"))),   # P.14, P.14b2 (EPS)
        ("laje.muros", "Muros de arrimo", (("Muro", "contorno"), ("Muro", "preenchimento"), ("Muro", "base"),
                                           ("Muro", "titulo"), ("Muro", "dimensao"))),   # P.6c2
        ("laje.paredes", "Paredes de concreto (piscinas)", (("Parede", "contorno"), ("Parede", "preenchimento"),
                                                            ("Parede", "titulo"), ("Parede", "dimensao"))),   # PS.3b
        ("laje.blocos", "Blocos sobre estacas", (("Bloco", "contorno"), ("Bloco", "preenchimento"), ("Bloco", "concreto"), ("Bloco", "estacas"),
                                                 ("Bloco", "titulo"), ("Bloco", "dimensao"))),   # Q.2b2
        ("laje.cortinas", "Cortinas de estacas", (("Cortina", "contorno"), ("Cortina", "preenchimento"),
                                                  ("Cortina", "estacas"), ("Cortina", "titulo"),
                                                  ("Cortina", "dimensao"))),   # P.6h1
        ("laje.sondagens", "Sondagens", (("Sondagem", "contorno"), ("Sondagem", "preenchimento"),
                                         ("Sondagem", "titulo"), ("Sondagem", "dimensao"))),   # P.17f
    ),
    "Outros": (
        ("outros.eixos", "Eixos de locação", (("Eixo", "linha"), ("Eixo", "bolha"), ("Eixo", "texto"))),
        ("outros.cortes", "Cortes", (("Corte", "linha"), ("Corte", "texto"), ("Corte", "secao"))),
        ("outros.cotas", "Cotas", (("Cota", "linha"), ("Cota", "simbolo"), ("Cota", "texto"))),
        ("outros.textos", "Textos", (("Texto", "texto"),)),
        ("outros.notas", "Notas", (("Nota", "caixa"), ("Nota", "texto"))),
        ("outros.niveis", "Níveis", (("Nível", "simbolo"), ("Nível", "texto"))),
        ("outros.inclinacoes", "Inclinações", (("Inclinação", "seta"), ("Inclinação", "texto"))),
        ("outros.titulo_planta", "Título da planta", (("Título", "texto"), ("Título", "linha"), ("Título", "quadro"),
                                                         ("Título", "limite"))),
        ("outros.nuvens", "Nuvens de revisão", (("Nuvem", "linha"), ("Nuvem", "texto"))),
        ("outros.chamadas", "Textos com chamada", (("Chamada", "linha"), ("Chamada", "texto"))),
        ("outros.tags", "Tags", (("Tag", "forma"), ("Tag", "texto"))),
        ("outros.vizinhos", "Pisos vizinhos (abaixo e acima)", (("Vizinho", "linha"),)),
        ("outros.volumetria", "Volumetria (projeção)", (("Volumetria", "projecao"),)),   # N.2
        # 23/11/2026 10h26: ligadas no modelo, ocultas nas fôrmas por padrão
        ("outros.cargas", "Cargas", (("Carga", "simbolo"), ("Carga", "texto"))),
    ),
}
ITENS = {chave: (rotulo, partes) for aba in ABAS.values() for chave, rotulo, partes in aba}
ITEM_DA_PARTE = {parte: chave for chave, (_r, partes) in ITENS.items() for parte in partes}
GRUPOS_DO_ESQUEMA = {"Modelo": "modelador", "Fôrmas": "formas", "Verificação": "verificacao"}
GRUPOS_DO_USUARIO = ("Predefinido 1", "Predefinido 2")


def do_estado(esquema: ep.Esquema, estado: str) -> dict[str, bool]:
    """Os itens como o esquema mostra no estado: ligado se alguma parte do item é visível nele."""
    return {chave: any(esquema.propriedades(o, p, estado).visivel for o, p in partes)
            for chave, (_r, partes) in ITENS.items()}


def limpos() -> dict[str, bool]:
    return {chave: False for chave in ITENS}


def ler(dados, base: dict[str, bool]) -> dict[str, bool]:
    """Um conjunto gravado (grupo do usuário, padrão): os itens conhecidos com valor sim/não; o resto vem da base."""
    saida = dict(base)
    if isinstance(dados, dict):
        for chave, valor in dados.items():
            if chave in ITENS and isinstance(valor, bool):
                saida[chave] = valor
    return saida

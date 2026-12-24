"""P.14: enchimentos das lajes nervuradas e treliçadas (cubetas, lajotas, blocos de EPS). Sem Qt.

Pedido do Eng. Rodrigo (13/11/2026 16h27 e 16h28): no módulo de lajes do modelador, um botão com o catálogo de
enchimentos onde se escolhe o tamanho; o usuário seleciona a laje, conclui com o botão direito (ou Enter) e as cubetas
são distribuídas automaticamente pelos critérios de espaçamento de cada tipo de laje. Também dá para inserir uma
cubeta só, e depois mover, apagar uma ou todas e editar as cubetas como objetos do modelador. As dimensões seguem os
catálogos dos fabricantes.

Modelo: a cubeta (ou o bloco de enchimento) é o `VazioLaje` da `NervuraLaje` (K.3d8a, D-99), que a grelha e o peso
próprio já consomem. Na planta, cada vazio é um objeto com ID próprio, `<id da laje>#cubeta:<índice>` (como as marcas
de nível), e os comandos daqui devolvem a `Diferenca` da laje (desfazer, refazer e a mesma porta para a IA, M.2).

Catálogo: os itens vêm dos catálogos da instalação do TQS do usuário (FABNER.DAT para as fôrmas de nervurada e
ENCHTRE.DAT para os enchimentos de treliçada, lidos por `estructo.tqs.catalogo_lajes`, nunca copiados para o
repositório) e dos itens próprios do usuário. Nenhuma dimensão de fabricante fica no código (D-95).

Distribuição (D-320, hipóteses a conferir com o Eng. Rodrigo e com o "Distribuir formas" do TQS):
- malha nos eixos da fôrma (ângulo da nervura), passo igual ao intereixo em cada direção; na treliçada, o passo ao
  longo das vigotas é o comprimento do bloco mais a folga dos critérios;
- a região útil é o contorno da laje recuado do afastamento à borda, menos os furos, as vigas e os pilares da planta
  afastados (vigas e furos pelo afastamento à borda, pilares pelo afastamento aos pilares);
- só entram enchimentos inteiros (a pegada em planta, a maior das larguras de baixo e de cima, cabe inteira na região
  útil); onde não cabe fica maciço, o que é conservador para o peso próprio;
- alinhamento "centralizado": a malha fica no meio da caixa da região útil (sobras iguais dos dois lados);
  "a partir do canto": a primeira fileira encosta no canto de menor x e menor y da região útil, nos eixos da fôrma.
Polígonos pelo Clipper (Angus Johnson, Boost Software License; pyclipper, MIT), como em `geometria.encontros`.
Unidades: m, graus, kN/m³.
"""
from __future__ import annotations

import copy
import math
from dataclasses import asdict, dataclass, field, replace
from typing import Callable, Iterable, Sequence

import pyclipper

from estructo.modelo.formas_nervura import FormaNervura, extensoes_do_vazio, validar_forma

Ponto = tuple[float, float]

SEPARADOR_CUBETA = "#cubeta:"            # ID da cubeta na planta: "<id da laje>#cubeta:<índice>"
SEPARADOR_JUSTAPOSTA = "#justaposta:"    # P.14e: grupo de vigotas justapostas: "<id da laje>#justaposta:<índice>"
TIPOS_LAJE_ENCHIMENTO = ("Nervurada", "Treliçada")
ALINHAMENTOS = ("centralizado", "a partir do canto")
ORIGENS = ("TQS", "usuário", "escritório")
# D-320 (Eng. Rodrigo, 13/11/2026 16h50): depende do fabricante. Fôrma plástica com meia cubeta (Atex): entram meias
# peças; sem meia peça (Impacto, PavPlus): só inteiras e o resto é maciço; EPS da treliçada: recorte em qualquer medida
FRACIONAMENTOS = ("só inteiras", "meia peça", "recorte livre")
ESCALA = 1.0e5                           # m → inteiros do Clipper (0,01 mm)
TOL = 1e-6


# --- catálogo -------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class ItemEnchimento:
    """Um tamanho do catálogo: a fôrma (cubeta ou bloco) com a capa sugerida e o peso do material de enchimento."""
    nome: str
    fabricante: str
    tipo_laje: str                          # "Nervurada" ou "Treliçada"
    forma: FormaNervura
    capa: float = 0.0                       # m; 0 = a capa dos critérios
    peso_enchimento: float = 0.0            # kN/m³ (0 = cubeta, vazio sem material)
    origem: str = "usuário"                 # "TQS" (catálogo da instalação), "usuário" ou "escritório"
    fracionamento: str = FRACIONAMENTOS[0]  # peças menores que a inteira que o fabricante fornece (D-320)

    @property
    def chave(self) -> str:
        return f"{self.origem}|{self.fabricante}|{self.nome}"

    @property
    def medidas(self) -> tuple[float, float, float]:
        """(ao longo de x, ao longo de y, altura) da pegada em planta, m."""
        ex, ey = pegada(self.forma)
        return ex, ey, self.forma.altura

    @property
    def descricao(self) -> str:
        ex, ey, h = self.medidas
        return f"{ex * 100:g} × {ey * 100:g} × {h * 100:g} cm"


def item_de_forma_tqs(fc, com_meia: Iterable[str] = ()) -> ItemEnchimento:
    """Item do FABNER.DAT (`catalogo_lajes.FormaCatalogo`): nervurada uni ou bidirecional, com a capa do catálogo.
    `com_meia`: fabricantes que fornecem meia cubeta (critério); os outros só inteiras."""
    meia = fc.fabricante.strip().casefold() in {f.strip().casefold() for f in com_meia}
    return ItemEnchimento(fc.forma.nome, fc.fabricante, "Nervurada", copy.deepcopy(fc.forma), fc.capa,
                          fc.peso_enchimento, "TQS", FRACIONAMENTOS[1] if meia else FRACIONAMENTOS[0])


def item_de_enchimento_tqs(e, base_vigota: float, calha_no_comprimento: bool = False) -> ItemEnchimento:
    """Item do ENCHTRE.DAT (`catalogo_lajes.Enchimento`): treliçada unidirecional (vigotas em x). Pela leitura das telas
    do TQS (D-96): intereixo = largura inferior + base da vigota; nervura embaixo = base da vigota e em cima = base −
    (superior − inferior), logo vazio embaixo = largura inferior e em cima = largura superior. Bloco com calha
    transversal (bidirecional, D-2541): por padrão, como o TQS, a calha soma ao comprimento (49 + 2 · 4,5 = 58 de passo);
    `calha_no_comprimento`: o comprimento do catálogo já a inclui (40 + 2 · 4,5 = 49 de passo)."""
    if not base_vigota > 0:
        raise ValueError("a base da vigota deve ser maior que zero")
    forma = FormaNervura(e.nome, e.fabricante, "unidirecional", e.altura, e.intereixo(base_vigota),
                         e.largura_inferior, e.largura_superior,
                         comprimento=round(e.comprimento - (2 * e.calha if calha_no_comprimento else 0.0), 6),
                         calha=e.calha)
    return ItemEnchimento(e.nome, e.fabricante, "Treliçada", forma, 0.0, e.peso_especifico, "TQS", FRACIONAMENTOS[2])


# alturas padronizadas dos enchimentos de treliçada (cm): «Manual Técnico de Lajes Treliçadas», Belgo, tabela
# «Elementos de Enchimento» (enviado pelo Eng. Rodrigo em 22/11/2026)
ALTURAS_ENCHIMENTO = (7, 8, 10, 12, 16, 20, 24, 29)
# EPS: 12 a 25 kgf/m³ (mesmo manual, materiais D); adotado o maior (conservador): 25 kgf/m³ = 0,25 kN/m³
PESO_EPS = 0.25


def itens_do_escritorio(largura: float, comprimento: float, base_vigota: float, nervura: float,
                        alturas=ALTURAS_ENCHIMENTO) -> list[ItemEnchimento]:
    """Blocos de EPS padrão do escritório (Eng. Rodrigo, 22/11/2026: 40 × 100 cm, sapata de 13 × 3 cm, nervura de
    9 cm; D-449). `largura` é a largura total do bloco (em cima); embaixo, o encaixe sobre a sapata tira
    (base − nervura): 40 − (13 − 9) = 36; intereixo = largura + nervura = 49 cm. Um item por altura padronizada."""
    if not (largura > 0 and comprimento > 0 and base_vigota > nervura > 0):
        raise ValueError("bloco do escritório: largura, comprimento e base > nervura > 0")
    inferior = largura - (base_vigota - nervura)
    if inferior <= 0:
        raise ValueError("bloco do escritório: o encaixe na sapata é maior que o bloco")
    itens = []
    for h in alturas:
        nome = f"H{h:g}/{largura * 100:g}/{comprimento * 100:g}"
        forma = FormaNervura(nome, "EPS", "unidirecional", h / 100.0, largura + nervura, inferior, largura,
                             comprimento=comprimento)
        itens.append(ItemEnchimento(nome, "EPS", "Treliçada", forma, 0.0, PESO_EPS, "escritório", FRACIONAMENTOS[2]))
    return itens


def catalogo_tqs(ler_arquivo: Callable[[str], bytes | None], base_vigota: float,
                 com_meia: Iterable[str] = (), calha_no_comprimento: bool = False
                 ) -> tuple[list[ItemEnchimento], list[str]]:
    """Todos os itens dos catálogos do TQS e os avisos (CT.1: o que tem medidas incoerentes fica na lista, como no TQS,
    com aviso; a janela não deixa usar, `validar_item`). `ler_arquivo(nome)` devolve o conteúdo de FABNER.DAT ou
    ENCHTRE.DAT (None se não existe), para que a leitura do disco fique na borda."""
    from estructo.tqs import catalogo_lajes as cl
    itens, avisos = [], []
    com_meia = tuple(com_meia)
    for nome, ler, converter in (("FABNER.DAT", cl.ler_formas, lambda f: item_de_forma_tqs(f, com_meia)),
                                 ("ENCHTRE.DAT", cl.ler_enchimentos,
                                  lambda e: item_de_enchimento_tqs(e, base_vigota, calha_no_comprimento))):
        conteudo = ler_arquivo(nome)
        if conteudo is None:
            avisos.append(f"{nome} não encontrado")
            continue
        try:
            lidos = ler(conteudo)
        except ValueError as erro:
            avisos.append(f"{nome}: {erro}")
            continue
        for x in lidos:
            item = converter(x)
            erros = validar_item(item)
            if erros:
                avisos.append(f"{nome}: {'; '.join(erros)} (só consulta)")
            itens.append(item)
    return itens, avisos


def validar_item(item: ItemEnchimento) -> list[str]:
    erros = list(validar_forma(item.forma))
    if item.tipo_laje not in TIPOS_LAJE_ENCHIMENTO:
        erros.append(f"{item.nome}: tipo de laje {item.tipo_laje!r}")
    if item.tipo_laje == "Treliçada" and not item.forma.comprimento > 0:
        erros.append(f"{item.nome}: bloco de enchimento sem comprimento")
    if item.tipo_laje == "Nervurada" and item.forma.tipo == "unidirecional" and not item.forma.comprimento > 0:
        erros.append(f"{item.nome}: fôrma unidirecional sem comprimento do bloco (vazio contínuo não se distribui)")
    if item.fracionamento not in FRACIONAMENTOS:
        erros.append(f"{item.nome}: fracionamento {item.fracionamento!r}")
    if not (item.capa >= 0 and item.peso_enchimento >= 0):
        erros.append(f"{item.nome}: capa ou peso do enchimento negativo")
    return erros


def item_proprio(nome: str, fabricante: str, tipo_laje: str, altura: float, x_inferior: float, x_superior: float,
                 y_inferior: float, y_superior: float, passo_x: float, passo_y: float, capa: float = 0.0,
                 peso_enchimento: float = 0.0, fracionamento: str = "") -> ItemEnchimento:
    """Item do usuário pelas medidas em planta (m): larguras do vazio embaixo e em cima ao longo de x e de y e o passo
    (intereixo) em cada direção. Nervurada: cubeta bidirecional. Treliçada: bloco com o comprimento `x_inferior` ao longo
    das vigotas (x) e o intereixo `passo_y` (`passo_x` não entra). Convenção da D-99: `intereixo_x` e `vazio_*_x` são
    medidos em y."""
    if tipo_laje == "Treliçada":
        forma = FormaNervura(nome, fabricante, "unidirecional", altura, passo_y, y_inferior, y_superior,
                             comprimento=x_inferior)
    else:
        forma = FormaNervura(nome, fabricante, "bidirecional", altura, passo_y, y_inferior, y_superior, passo_x,
                             x_inferior, x_superior)
    fracionamento = fracionamento or (FRACIONAMENTOS[2] if tipo_laje == "Treliçada" else FRACIONAMENTOS[0])
    item = ItemEnchimento(nome, fabricante, tipo_laje, forma, capa, peso_enchimento, "usuário", fracionamento)
    erros = validar_item(item)
    if erros:
        raise ValueError("; ".join(erros))
    return item


def item_para_dados(item: ItemEnchimento) -> dict:
    """Item próprio do usuário em JSON (catálogo do usuário)."""
    from dataclasses import asdict
    dados = asdict(item)
    dados["forma"] = asdict(item.forma)
    return dados


def item_dos_dados(dados: dict) -> ItemEnchimento:
    d = dict(dados)
    d["forma"] = FormaNervura(**d["forma"])
    item = ItemEnchimento(**d)
    erros = validar_item(item)
    if erros:
        raise ValueError("; ".join(erros))
    return item


@dataclass(frozen=True)
class DirecaoDoEsquema:
    """As medidas da seção numa direção de nervura (m), com os nomes das telas de laje: médio, inferior, superior."""
    intereixo: float
    medio: float                            # TM: tamanho médio do vazio
    inferior: float                         # EI: largura da nervura embaixo
    superior: float                         # ES: largura da nervura em cima (bl na treliçada)


@dataclass(frozen=True)
class EsquemaDoItem:
    """CT.2: o que o quadro do bloco cota (m). Bloco em 3D: comprimento em x e largura em y, embaixo e em cima, e a
    altura; `encaixe` é a altura do rebaixo sobre a base da vigota (0 = faces inclinadas ou retas)."""
    x_inferior: float
    x_superior: float
    y_inferior: float
    y_superior: float
    altura: float
    encaixe: float
    horizontal: DirecaoDoEsquema            # nervuras que correm em x
    vertical: DirecaoDoEsquema | None       # nervuras que correm em y; None = unidirecional
    calha: float = 0.0                      # CT.3: aba de cada ponta, embaixo (`x_inferior` a inclui, `x_superior` não)
    altura_aba: float = 0.0                 # a da base da vigota


def esquema_do_item(item: ItemEnchimento, altura_vigota: float = 0.0) -> EsquemaDoItem | None:
    """Medidas do quadro do bloco, ou None se as do catálogo são incoerentes (`validar_item`). Pela D-99 a extensão em x
    vem de `vazio_*_y`. Treliçada com o bloco mais largo em cima: encaixe de `altura_vigota` sobre a base da vigota; com calha
    (D-2541), a parte de baixo passa `calha` em cada ponta."""
    if validar_item(item):
        return None
    f = item.forma
    (xi, xs), (yi, ys) = extensoes_do_vazio(f)
    duas = f.tipo == "bidirecional"
    if not duas:
        xi = xs = f.comprimento
    if min(xi, xs, yi, ys) <= 0:
        return None
    encaixe = altura_vigota if item.tipo_laje == "Treliçada" and ys > yi and 0 < altura_vigota < f.altura else 0.0

    calha = f.calha if 0 < altura_vigota < f.altura else 0.0
    xi += 2 * calha

    def direcao(e, inferior, superior):
        return DirecaoDoEsquema(e, (inferior + superior) / 2, e - inferior, e - superior)
    return EsquemaDoItem(xi, xs, yi, ys, f.altura, encaixe, direcao(f.intereixo_x, yi, ys),
                         direcao(f.intereixo_y, xi, xs) if duas else None, calha, altura_vigota if calha else 0.0)


# --- geometria ------------------------------------------------------------------------------------------------------
def pegada(forma: FormaNervura) -> tuple[float, float]:
    """Extensões da pegada em planta nos eixos da fôrma (ao longo de x, ao longo de y), m: a maior das larguras de
    baixo e de cima (convenção da D-99: a extensão em x vem de `vazio_*_y`). Unidirecional: em x, o comprimento do
    bloco."""
    (xi, xs), (yi, ys) = extensoes_do_vazio(forma)
    ex = max(xi, xs) if forma.tipo == "bidirecional" else forma.comprimento
    return ex, max(yi, ys)


def passo(forma: FormaNervura, folga: float = 0.0) -> tuple[float, float]:
    """Passo da malha (em x, em y), m: o intereixo das nervuras de cada direção; na unidirecional, em x, o comprimento
    do bloco mais a folga entre blocos; no bloco com calha (D-2541), mais a nervura de 2 · calha e sem folga: as abas
    encostam."""
    px = forma.intereixo_y if forma.tipo == "bidirecional" else forma.comprimento + (2 * forma.calha or folga)
    return px, forma.intereixo_x


def _girar(p: Ponto, angulo_graus: float, centro: Ponto = (0.0, 0.0)) -> Ponto:
    a = math.radians(angulo_graus)
    c, s = math.cos(a), math.sin(a)
    x, y = p[0] - centro[0], p[1] - centro[1]
    return (centro[0] + c * x - s * y, centro[1] + s * x + c * y)


def contorno_da_cubeta(forma: FormaNervura, angulo: float, vazio, face: str = "pegada") -> list[Ponto]:
    """Retângulo do vazio em planta (anti-horário), centrado em `vazio.centro` e girado pelo ângulo da fôrma. `face`:
    "pegada" (a maior das larguras), "inferior" ou "superior". Vazio cortado (`medida_x`/`medida_y`): as larguras que
    ficam (`formas_nervura.larguras_cortadas`)."""
    (xi, xs), (yi, ys) = extensoes_do_vazio(forma, getattr(vazio, "medida_x", 0.0), getattr(vazio, "medida_y", 0.0))
    if forma.tipo != "bidirecional":
        xi = xs = getattr(vazio, "medida_x", 0.0) or forma.comprimento
    escolha = {"pegada": max, "inferior": lambda a, b: a, "superior": lambda a, b: b}[face]
    ex, ey = escolha(xi, xs), escolha(yi, ys)
    cx, cy = vazio.centro
    cantos = [(-ex / 2, -ey / 2), (ex / 2, -ey / 2), (ex / 2, ey / 2), (-ex / 2, ey / 2)]
    a = math.radians(angulo)
    c, s = math.cos(a), math.sin(a)
    # EM.31: a conta de `_girar` em volta da origem, com o cosseno e o seno uma vez só (os mesmos números)
    return [(cx + (0.0 + c * x - s * y), cy + (0.0 + s * x + c * y)) for x, y in cantos]


def _int(pontos: Iterable[Ponto]) -> list[tuple[int, int]]:
    return [(round(x * ESCALA), round(y * ESCALA)) for x, y in pontos]


def _real(caminho) -> list[Ponto]:
    return [(x / ESCALA, y / ESCALA) for x, y in caminho]


def _offset(poligono: Sequence[Ponto], d: float) -> list[list[tuple[int, int]]]:
    """Polígono afastado de `d` (m; negativo recua), cantos vivos (junta em esquadro)."""
    caminho = _int(poligono)
    if abs(d) < TOL:
        return [caminho]
    o = pyclipper.PyclipperOffset(miter_limit=10.0)
    o.AddPath(caminho, pyclipper.JT_MITER, pyclipper.ET_CLOSEDPOLYGON)
    return o.Execute(d * ESCALA)


def regiao_util(contorno: Sequence[Ponto], furos: Iterable[Sequence[Ponto]] = (),
                obstaculos: Iterable[tuple[Sequence[Ponto], float]] = (), afastamento_borda: float = 0.0,
                afastamento_furos: float | None = None) -> list[list[tuple[int, int]]]:
    """Região onde cabem enchimentos (inteiros do Clipper): o contorno recuado de `afastamento_borda`, menos os furos
    afastados do mesmo valor e menos cada obstáculo (polígono, afastamento), como vigas e pilares."""
    sujeito = _offset(contorno, -afastamento_borda)
    if not sujeito:
        return []
    d_furos = afastamento_borda if afastamento_furos is None else afastamento_furos
    cortes = [c for f in furos if len(f) >= 3 for c in _offset(f, d_furos)]
    cortes += [c for poligono, d in obstaculos if len(poligono) >= 3 for c in _offset(poligono, d)]
    if not cortes:
        return sujeito
    pc = pyclipper.Pyclipper()
    pc.AddPaths(sujeito, pyclipper.PT_SUBJECT, True)
    pc.AddPaths(cortes, pyclipper.PT_CLIP, True)
    return pc.Execute(pyclipper.CT_DIFFERENCE, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)


def _cabe(retangulo: list[tuple[int, int]], regiao) -> bool:
    pc = pyclipper.Pyclipper()
    pc.AddPath(retangulo, pyclipper.PT_SUBJECT, True)
    pc.AddPaths(regiao, pyclipper.PT_CLIP, True)
    fora = pc.Execute(pyclipper.CT_DIFFERENCE, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
    # resto de arredondamento: menos de 1 mm² fora conta como dentro
    return sum(abs(pyclipper.Area(c)) for c in fora) / ESCALA ** 2 < 1e-6


@dataclass(frozen=True)
class CriteriosDistribuicao:
    afastamento_borda: float = 0.0          # m, da pegada à borda da laje, às vigas e aos furos
    afastamento_pilar: float = 0.0          # m, da pegada à face dos pilares
    alinhamento: str = ALINHAMENTOS[0]
    folga: float = 0.0                      # m, entre blocos ao longo das vigotas (treliçada)
    fracionamento: str = FRACIONAMENTOS[0]  # o do item escolhido (D-320)
    recorte_minimo: float = 0.10            # m, menor lado de peça recortada (recorte livre)
    # P.14d: nervuras transversais das lajes unidirecionais (faixas maciças perpendiculares às vigotas, em x da fôrma):
    # a primeira no meio do vão, depois a cada `blocos_transversal` blocos para os dois lados; 0 = sem nervura
    blocos_transversal: int = 0
    # P.14f (pedido de 13/11/2026 13h06): nervuras transversais automáticas nas duas faces das aberturas que cortam as
    # vigotas (armadura de reforço e de apoio das vigotas seccionadas), passando `vigotas_alem_abertura` intereixos
    # da abertura para cada lado
    # pedido de 13/11/2026 14h27 (Cuiabá): faixa maciça em volta das aberturas e shafts (nenhum enchimento dentro dela)
    faixa_abertura: float = 0.20            # m, pelo menos 20 cm (Eng. Rodrigo, 13/11/2026 14h32; D-320)
    fracao_minima_abertura: float = 0.5     # bloco cortado junto da abertura: menos que isto do comprimento sai
    nervura_abertura: bool = True
    vigotas_alem_abertura: int = 1
    largura_transversal: float = 0.10       # m


CHAVES_CRITERIOS = {"Nervurada": "nervurada", "Treliçada": "trelicada"}


def criterios_do_tipo(tipo_laje: str, ler: Callable[[str], object]) -> CriteriosDistribuicao:
    """Critérios de espaçamento do tipo de laje, lidos por `ler(chave)` (o valor efetivo do critério)."""
    t = CHAVES_CRITERIOS[tipo_laje]
    return CriteriosDistribuicao(float(ler(f"lajes_enchimento_afastamento_borda_{t}")),
                                 float(ler(f"lajes_enchimento_afastamento_pilar_{t}")),
                                 str(ler(f"lajes_enchimento_alinhamento_{t}")),
                                 float(ler("lajes_enchimento_folga_trelicada")) if t == "trelicada" else 0.0,
                                 recorte_minimo=float(ler("lajes_enchimento_recorte_minimo")),
                                 blocos_transversal=int(round(float(ler("lajes_enchimento_nervura_transversal_blocos")))),
                                 largura_transversal=float(ler("lajes_enchimento_nervura_transversal_largura")),
                                 faixa_abertura=float(ler("lajes_enchimento_faixa_abertura")),
                                 fracao_minima_abertura=float(ler("lajes_enchimento_fracao_minima_abertura")),
                                 nervura_abertura=bool(ler("lajes_enchimento_nervura_abertura")),
                                 vigotas_alem_abertura=int(round(float(ler("lajes_enchimento_nervura_abertura_vigotas")))))


def nervuras_transversais(minimo: float, maximo: float, comprimento_blocos: float, criterios: CriteriosDistribuicao
                          ) -> list[float]:
    """Eixos (x da fôrma) das nervuras transversais na faixa de `minimo` a `maximo` (P.14d, Eng. Rodrigo 13/11/2026):
    a primeira no meio, as outras a cada N blocos para os dois lados. `comprimento_blocos` é o que N blocos ocupam
    (N · passo − folga); o passo entre eixos é esse comprimento mais a largura da nervura. Só ficam as nervuras cuja
    faixa cabe inteira entre `minimo` e `maximo`."""
    n, b = int(criterios.blocos_transversal), criterios.largura_transversal
    if n <= 0 or maximo - minimo < b:
        return []
    if not b > 0:
        raise ValueError("largura da nervura transversal deve ser positiva")
    meio, p = (minimo + maximo) / 2, comprimento_blocos + b
    eixos = [meio]
    k = 1
    while meio - k * p - b / 2 >= minimo - TOL:
        eixos += [meio - k * p, meio + k * p]
        k += 1
    return sorted(eixos)


def nervuras_das_aberturas(furos, caixa, forma: FormaNervura, criterios: CriteriosDistribuicao,
                           fileiras: Sequence[tuple[float, float]] = ()) -> list[list[Ponto]]:
    """P.14f: retângulos (eixos da fôrma) das nervuras transversais nas duas faces de cada abertura que corta as
    vigotas: largura `largura_transversal`, encostadas na abertura. Na direção transversal vão das fileiras de blocos
    que a abertura corta até `vigotas_alem_abertura` fileiras além de cada lado, terminando na face do último bloco
    (encostada na vigota inteira que recebe as seccionadas). Sem `fileiras` (centro, largura), vão
    `vigotas_alem_abertura` intereixos além da abertura. Só aberturas que cruzam a caixa da laje."""
    b = criterios.largura_transversal
    n = max(int(criterios.vigotas_alem_abertura), 0)
    fileiras = sorted(fileiras)
    saida = []
    for f in furos:
        fx0, fx1 = min(x for x, _ in f), max(x for x, _ in f)
        fy0, fy1 = min(y for _, y in f), max(y for _, y in f)
        if fx1 <= caixa[0] or fx0 >= caixa[2] or fy1 <= caixa[1] or fy0 >= caixa[3]:
            continue
        cortadas = [k for k, (c, w) in enumerate(fileiras) if c - w / 2 < fy1 - TOL and c + w / 2 > fy0 + TOL]
        if cortadas:
            k0, k1 = max(cortadas[0] - n, 0), min(cortadas[-1] + n, len(fileiras) - 1)
            y0 = min(fy0, fileiras[k0][0] - fileiras[k0][1] / 2)
            y1 = max(fy1, fileiras[k1][0] + fileiras[k1][1] / 2)
        else:
            y0, y1 = fy0 - n * forma.intereixo_x, fy1 + n * forma.intereixo_x
        for x0, x1 in ((fx0 - b, fx0), (fx1, fx1 + b)):
            saida.append([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    return saida


def nervuras_das_aberturas_da_laje(laje, vigas=(), pilares=(), aberturas=()) -> list[list[Ponto]]:
    """S.5 (22/11/2026): as nervuras transversais das aberturas da laje treliçada (P.14f) em planta, as mesmas que a
    última distribuição de blocos deixou (critérios guardados na laje). As vigotas cortadas pela abertura apoiam nelas
    (grelha e detalhamento). Sem fôrma unidirecional, sem abertura ou com a opção desligada: lista vazia."""
    n = getattr(laje, "nervura", None)
    if n is None or n.forma.tipo == "bidirecional" or validar_forma(n.forma) or len(laje.contorno) < 3:
        return []
    furos = [f for f in (*laje.furos, *aberturas) if len(f) >= 3]
    if not furos:
        return []
    saida: list = []
    distribuir(laje.contorno, n.forma, n.angulo, criterios_guardados(n), furos, vigas, pilares, n.justapostas,
               _so_nervuras=saida)
    return saida


def _faixas(minimo: float, maximo: float, eixos: list[float], largura: float) -> list[tuple[float, float]]:
    """Trechos de `minimo` a `maximo` entre as faixas maciças das nervuras transversais (eixo ± largura/2)."""
    saida, inicio = [], minimo
    for e in sorted(eixos):
        if e - largura / 2 > inicio + TOL:
            saida.append((inicio, e - largura / 2))
        inicio = max(inicio, e + largura / 2)
    if maximo > inicio + TOL:
        saida.append((inicio, maximo))
    return saida


def _inicios(minimo: float, maximo: float, extensao: float, p: float, alinhamento: str) -> list[float]:
    """Centros da malha numa direção, de `minimo` a `maximo` (caixa da região útil, eixos da fôrma)."""
    largura = maximo - minimo
    if largura < extensao - TOL or not p > 0:
        return []
    n = int(math.floor((largura - extensao) / p + 1e-9)) + 1
    sobra = largura - ((n - 1) * p + extensao) if alinhamento == "centralizado" else 0.0
    primeiro = minimo + sobra / 2 + extensao / 2
    return [primeiro + k * p for k in range(n)]


def distribuir(contorno: Sequence[Ponto], forma: FormaNervura, angulo: float = 0.0,
               criterios: CriteriosDistribuicao = CriteriosDistribuicao(), furos: Iterable[Sequence[Ponto]] = (),
               vigas: Iterable[Sequence[Ponto]] = (), pilares: Iterable[Sequence[Ponto]] = (),
               justapostas: Iterable = (), _so_nervuras: list | None = None) -> list:
    """Vazios (`VazioLaje`, inteiros) distribuídos na laje pela malha da fôrma (D-320). Ordem: fileiras de y crescente
    e, em cada uma, x crescente, nos eixos da fôrma. `_so_nervuras` (uso interno de `nervuras_das_aberturas_da_laje`):
    recebe as nervuras transversais das aberturas em planta e a distribuição para aí."""
    erros = validar_forma(forma)
    if erros:
        raise ValueError("; ".join(erros))
    if criterios.alinhamento not in ALINHAMENTOS:
        raise ValueError(f"alinhamento {criterios.alinhamento!r} (use {', '.join(ALINHAMENTOS)})")
    ex, ey = pegada(forma)
    px, py = passo(forma, criterios.folga)
    if not (ex > 0 and ey > 0 and px > 0 and py > 0):
        raise ValueError(f"{forma.nome}: fôrma sem pegada ou sem passo para distribuir")
    if len(contorno) < 3:
        return []
    centro = tuple(sum(c) / len(contorno) for c in zip(*contorno))   # giro em torno de um ponto da laje: números
    local = lambda pts: [_girar(p, -angulo, centro) for p in pts]   # noqa: E731 (eixos da fôrma)
    obst = [(local(v), criterios.afastamento_borda) for v in vigas]
    obst += [(local(p), criterios.afastamento_pilar) for p in pilares]
    furos_locais = [local(f) for f in furos if len(f) >= 3]
    d_furos = max(criterios.afastamento_borda, criterios.faixa_abertura)     # faixa maciça das aberturas
    regiao = regiao_util(local(contorno), furos_locais, obst, criterios.afastamento_borda, d_furos)
    if not regiao:
        return []
    xs = [x for c in regiao for x, _ in c]
    ys = [y for c in regiao for _, y in c]
    caixa = (min(xs) / ESCALA, min(ys) / ESCALA, max(xs) / ESCALA, max(ys) / ESCALA)
    if criterios.fracionamento not in FRACIONAMENTOS:
        raise ValueError(f"fracionamento {criterios.fracionamento!r} (use {', '.join(FRACIONAMENTOS)})")
    inteiras = criterios.fracionamento == FRACIONAMENTOS[0]
    if forma.tipo != "bidirecional":                # P.14e: vigota na borda, máximo de inteiros, grupos justapostos
        base = base_da_vigota(forma)
        grupos = []
        for j in justapostas:
            (_, ya), (_, yb) = local([tuple(j.inicio), tuple(j.fim)])
            grupos.append(((ya + yb) / 2, int(j.quantidade) * base))
        # entre dois blocos fica a nervura em cima (intereixo − pegada; 9 cm na vigota de sapata 13 × 3 e bloco
        # 30/34, Eng. Rodrigo, 22/11/2026); a sapata (base) passa por baixo do encaixe dos blocos
        ys_ = _fileiras_unidirecionais(caixa[1], caixa[3], ey, py, max(py - ey, 0.0), grupos, criterios, inteiras)
        if criterios.nervura_abertura and furos_locais:     # P.14f: nervuras transversais junto das aberturas
            nervuras = nervuras_das_aberturas(furos_locais, caixa, forma, criterios, ys_)
            if _so_nervuras is not None:
                _so_nervuras.extend([_girar(q, angulo, centro) for q in r] for r in nervuras)
                return []
            if nervuras:
                regiao = regiao_util(local(contorno), furos_locais, obst + [(r, 0.0) for r in nervuras],
                                     criterios.afastamento_borda, d_furos)
    else:
        ys_ = _inicios(caixa[1], caixa[3], ey, py, criterios.alinhamento)
        if not inteiras:                            # D-320: peças fracionadas também nas células das pontas
            ys_ = _pontas(ys_, caixa[1], caixa[3], py, ey)
        ys_ = [(y, ey) for y in ys_]
    faixas = [(caixa[0], caixa[2], regiao, criterios.alinhamento)]
    # D-2541: no bloco com calha a nervura transversal é a do próprio bloco, a cada um; o critério não se aplica
    if forma.tipo != "bidirecional" and criterios.blocos_transversal > 0 and not forma.calha > 0:
        # P.14d: a primeira nervura no meio do vão da laje; os blocos encostam nas nervuras e as sobras ficam nas pontas
        lx = [x for x, _ in local(contorno)]
        n = int(criterios.blocos_transversal)
        eixos = nervuras_transversais(min(lx), max(lx), n * px - criterios.folga, criterios)
        meio = (min(lx) + max(lx)) / 2
        faixas = []
        for a, b in _faixas(caixa[0], caixa[2], eixos, criterios.largura_transversal):
            pc = pyclipper.Pyclipper()
            pc.AddPath(_int([(a, caixa[1] - 1), (b, caixa[1] - 1), (b, caixa[3] + 1), (a, caixa[3] + 1)]),
                       pyclipper.PT_CLIP, True)
            pc.AddPaths(regiao, pyclipper.PT_SUBJECT, True)
            parte = pc.Execute(pyclipper.CT_INTERSECTION, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
            if parte:
                faixas.append((a, b, parte, "da direita" if (a + b) / 2 < meio else "a partir do canto"))
    zona = []                                       # pedido de 13/11/2026 14h35: vizinhança das aberturas
    if criterios.fracao_minima_abertura > 0:        # treliçada e nervurada (pedido de 14h45)
        zona = [c for f in furos_locais for c in _offset(f, d_furos + 0.01)]
    saida = []
    for a, b, regiao, alinhamento in faixas:
        if alinhamento == "da direita":             # trecho antes do meio: a malha parte da nervura, para a esquerda
            xs_ = [a + b - x for x in reversed(_inicios(a, b, ex, px, "a partir do canto"))]
        else:
            xs_ = _inicios(a, b, ex, px, alinhamento)
        if not inteiras:
            xs_ = _pontas(xs_, a, b, px, ex)
        saida += _na_faixa(ys_, xs_, ex, ey, px, py, regiao, forma, angulo, centro, criterios, inteiras, zona)
    return saida


def _curta_junto_da_abertura(forma, centro, mx, my, ly, fracao, zona) -> bool:
    """Peça cortada junto de shaft com menos que `fracao` da medida inteira em alguma direção (pedidos de 13/11/2026
    14h35 e 14h45: sai, e fica um maciço em volta da abertura). Medidas nos termos do `VazioLaje` (larguras médias;
    na unidirecional, comprimento em x)."""
    if not zona or fracao <= 0:
        return False
    inteira_y = (forma.vazio_inferior_x + forma.vazio_superior_x) / 2
    if forma.tipo == "bidirecional":
        inteira_x = (forma.vazio_inferior_y + forma.vazio_superior_y) / 2
    else:
        inteira_x = forma.comprimento
    curta = (mx and mx < fracao * inteira_x - 1e-9) or (my and my < fracao * inteira_y - 1e-9)
    if not curta:
        return False
    ex, ey = pegada(forma)

    def pegada_cortada(m, inferior, superior):          # inverso de `_medida_cortada`
        return m + max(inferior, superior) / 2 - (inferior + superior) / 4
    if not mx:
        lx = ex
    elif forma.tipo == "bidirecional":
        lx = pegada_cortada(mx, forma.vazio_inferior_y, forma.vazio_superior_y)
    else:
        lx = mx
    ly_ = pegada_cortada(my, forma.vazio_inferior_x, forma.vazio_superior_x) if my else ly
    return _junto_da_abertura(centro, lx, ly_, zona)


def _junto_da_abertura(centro, lx, ly, zona) -> bool:
    if not zona:
        return False
    cx, cy = centro
    pc = pyclipper.Pyclipper()
    pc.AddPath(_int([(cx - lx / 2, cy - ly / 2), (cx + lx / 2, cy - ly / 2), (cx + lx / 2, cy + ly / 2),
                     (cx - lx / 2, cy + ly / 2)]), pyclipper.PT_SUBJECT, True)
    pc.AddPaths(zona, pyclipper.PT_CLIP, True)
    return bool(pc.Execute(pyclipper.CT_INTERSECTION, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO))


def _na_faixa(ys_, xs_, ex, ey, px, py, regiao, forma, angulo, centro, criterios, inteiras, zona=()) -> list:
    from estructo.modelo.elementos import VazioLaje
    saida = []
    for cy, ly in ys_:                              # ly < ey: fileira de blocos cortados entre justapostas (P.14e)
        my = 0.0 if ly >= ey - 1e-9 else _medida_cortada(ly, forma.vazio_inferior_x, forma.vazio_superior_x)
        if my is None:
            continue
        for cx in xs_:
            ret = _int([(cx - ex / 2, cy - ly / 2), (cx + ex / 2, cy - ly / 2), (cx + ex / 2, cy + ly / 2),
                        (cx - ex / 2, cy + ly / 2)])
            if _cabe(ret, regiao):
                x, y = _girar((cx, cy), angulo, centro)
                saida.append(VazioLaje((round(x, 6), round(y, 6)), 0.0, round(my, 6)))
            elif not inteiras or ly < ey - 1e-9:
                peca = _peca_fracionada(cx, cy, forma, ex, ly, px, py, regiao,
                                        criterios if ly >= ey - 1e-9 else replace(criterios,
                                                                                  fracionamento=FRACIONAMENTOS[2]))
                for (qx, qy), qmx, qmy in peca:
                    # pedido de 13/11/2026 14h35: bloco cortado junto da abertura com menos que a fração mínima do
                    # comprimento sai (fica um maciço em volta da abertura)
                    if _curta_junto_da_abertura(forma, (qx, qy), qmx, qmy, ly, criterios.fracao_minima_abertura,
                                                zona):
                        continue
                    x, y = _girar((qx, qy), angulo, centro)
                    saida.append(VazioLaje((round(x, 6), round(y, 6)), round(qmx, 6), round(qmy, 6)))
    return saida


def base_da_vigota(forma: FormaNervura) -> float:
    """Largura da base da vigota de uma fôrma unidirecional: intereixo − largura inferior do bloco (D-96)."""
    return max(forma.intereixo_x - forma.vazio_inferior_x, 0.0)


def _trecho_unidirecional(a: float, b: float, ey: float, py: float, base: float, vigota_embaixo: bool,
                          vigota_em_cima: bool, corta: bool, recorte_minimo: float, cortado_em_cima: bool
                          ) -> list[tuple[float, float]]:
    """Fileiras (centro, largura da peça) de um trecho em y da fôrma unidirecional (P.14e, pedidos de 13/11/2026 13h01
    e 13h05). Junto de um grupo de justapostas e (desde 22/11/2026) junto da borda da laje o bloco encosta; os
    parâmetros `vigota_embaixo`/`vigota_em_cima` ficam para o caso de uma vigota obrigatória num dos lados.
    Máximo de blocos inteiros (n · bloco + (n − 1) · vigota cabem); a sobra vira um só bloco cortado, com a vigota
    entre ele e o último inteiro, se `corta` e a largura cortada for ao menos `recorte_minimo`; senão fica maciça.
    O cortado vai em cima (`cortado_em_cima`) ou embaixo; os inteiros partem do outro lado."""
    inicio = a + (base if vigota_embaixo else 0.0)
    fim = b - (base if vigota_em_cima else 0.0)
    livre = fim - inicio
    if livre < min(ey, recorte_minimo) - 1e-9:
        return []
    n = max(int(math.floor((livre + base) / py + 1e-9)), 0)
    sobra = livre - (n * ey + max(n - 1, 0) * base)
    corte = sobra - (base if n else 0.0)               # entre o último inteiro e o cortado vai uma vigota
    pecas = [ey] * n
    if corta and sobra > 1e-9 and corte >= recorte_minimo - 1e-9:
        pecas.append(corte)
    saida, y = [], 0.0
    for k, largura in enumerate(pecas):
        saida.append((y + largura / 2, largura))
        y += largura + base
    if cortado_em_cima:
        return [(inicio + c, w) for c, w in saida]
    return [(fim - c, w) for c, w in reversed(saida)]


def _fileiras_unidirecionais(minimo: float, maximo: float, ey: float, py: float, base: float, grupos, criterios,
                             inteiras: bool) -> list[tuple[float, float]]:
    """P.14e: fileiras de blocos (centro em y da fôrma, largura da peça) da laje unidirecional, com ou sem grupos de
    vigotas justapostas. Cada grupo ocupa quantidade · base em volta do eixo e os blocos encostam nele. Entre dois
    grupos o bloco cortado é obrigatório (o grupo fica no eixo definido, pedido de 13h01) e vai junto do de cima; entre
    a borda e um grupo os inteiros partem do grupo e o cortado fica na borda; sem grupo, o cortado fica no fim."""
    faixas = sorted((y - w / 2, y + w / 2) for y, w in grupos)
    trechos, inicio, de_grupo = [], minimo, False
    for a, b in faixas:
        trechos.append((inicio, a, de_grupo, True))
        inicio, de_grupo = max(inicio, b), True
    trechos.append((inicio, maximo, de_grupo, False))
    saida: list[tuple[float, float]] = []
    for a, b, grupo_embaixo, grupo_em_cima in trechos:
        if b - a <= TOL:
            continue
        forcado = grupo_embaixo and grupo_em_cima
        # pedido de 22/11/2026 (10h33, Cuiabá): sem a vigota obrigatória junto da borda da laje; o bloco (inteiro ou
        # cortado) encosta na viga, como na prancha 015 do escritório
        saida += _trecho_unidirecional(a, b, ey, py, base, False, False,
                                       forcado or not inteiras, criterios.recorte_minimo,
                                       cortado_em_cima=not (grupo_em_cima and not grupo_embaixo))
    return saida


def _pontas(centros: list[float], minimo: float, maximo: float, p: float, extensao: float) -> list[float]:
    """A malha com uma célula a mais em cada ponta (onde só cabe peça fracionada)."""
    if not centros:                                 # nem uma inteira: a malha parte do canto
        centros = [minimo + extensao / 2]
    saida = list(centros)
    while saida[0] - extensao / 2 > minimo + 1e-9:
        saida.insert(0, saida[0] - p)
    while saida[-1] + extensao / 2 < maximo - 1e-9:
        saida.append(saida[-1] + p)
    return saida


def _medida_cortada(pegada_peca: float, inferior: float, superior: float) -> float | None:
    """`medida` do `VazioLaje` (largura média que fica, `larguras_cortadas`) para a pegada da peça; None se a peça é
    estreita demais para o corte vertical da D-99."""
    media = (inferior + superior) / 2
    m = pegada_peca - max(inferior, superior) / 2 + media / 2
    if m >= media - 1e-9:
        return 0.0
    return m if m > abs(inferior - superior) / 4 + 1e-6 else None


def _peca_fracionada(cx, cy, forma, ex, ey, px, py, regiao, criterios) -> list:
    """Peça menor na célula (cx, cy) onde a inteira não cabe (D-320): a parte da pegada dentro da região útil, se for um
    retângulo. Meia peça: em uma direção, metade do módulo (pegada − passo/2), encostada no lado da célula que segue a
    malha; recorte livre: o retângulo que cabe, com lados de ao menos `recorte_minimo`. Devolve (centro, medida_x,
    medida_y) nos eixos da fôrma de cada peça; lista vazia: fica maciço."""
    x0, x1, y0, y1 = cx - ex / 2, cx + ex / 2, cy - ey / 2, cy + ey / 2
    pc = pyclipper.Pyclipper()
    pc.AddPath(_int([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]), pyclipper.PT_SUBJECT, True)
    pc.AddPaths(regiao, pyclipper.PT_CLIP, True)
    dentro = pc.Execute(pyclipper.CT_INTERSECTION, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
    if len(dentro) > 1 and criterios.fracionamento == FRACIONAMENTOS[2]:
        # P.14f: célula partida (nervura transversal no meio do bloco): cada parte vira um bloco cortado
        pecas = [_peca_do_caminho(c, x0, x1, y0, y1, forma, ex, ey, px, py, criterios) for c in dentro]
        return [q for q in pecas if q is not None]
    if len(dentro) != 1:
        return []
    peca = _peca_do_caminho(dentro[0], x0, x1, y0, y1, forma, ex, ey, px, py, criterios)
    return [peca] if peca is not None else []


def _peca_do_caminho(caminho, x0, x1, y0, y1, forma, ex, ey, px, py, criterios):
    pts = _real(caminho)
    bx0, bx1 = min(x for x, _ in pts), max(x for x, _ in pts)
    by0, by1 = min(y for _, y in pts), max(y for _, y in pts)
    area = abs(pyclipper.Area(caminho)) / ESCALA ** 2
    if area < (bx1 - bx0) * (by1 - by0) - 1e-6:     # recorte que não é retângulo (canto de pilar): maciço
        return None
    if criterios.fracionamento == FRACIONAMENTOS[1]:
        lx, ly = ex - px / 2, ey - py / 2           # meia peça: metade do módulo (a nervura entre as duas metades)
        cabe_x, cabe_y = bx1 - bx0 >= ex - 1e-9, by1 - by0 >= ey - 1e-9
        if cabe_y and not cabe_x and bx1 - bx0 >= lx - 1e-9:
            bx0, bx1 = (x1 - lx, x1) if abs(bx1 - x1) < 1e-9 else (x0, x0 + lx)
        elif cabe_x and not cabe_y and by1 - by0 >= ly - 1e-9:
            by0, by1 = (y1 - ly, y1) if abs(by1 - y1) < 1e-9 else (y0, y0 + ly)
        else:
            return None                             # sem quarto de peça: maciço
    elif min(bx1 - bx0, by1 - by0) < criterios.recorte_minimo - 1e-9:
        return None
    lx, ly = bx1 - bx0, by1 - by0
    if forma.tipo == "bidirecional":
        mx = _medida_cortada(lx, forma.vazio_inferior_y, forma.vazio_superior_y)
    else:
        mx = 0.0 if lx >= forma.comprimento - 1e-9 else lx
    my = _medida_cortada(ly, forma.vazio_inferior_x, forma.vazio_superior_x)
    if mx is None or my is None:
        return None
    return ((bx0 + bx1) / 2, (by0 + by1) / 2), mx, my


# --- IDs dos objetos na planta --------------------------------------------------------------------------------------
def id_da_cubeta(laje_id: str, indice: int) -> str:
    return f"{laje_id}{SEPARADOR_CUBETA}{indice}"


def cubeta_do_id(ident: str) -> tuple[str, int] | None:
    """(id da laje, índice) de uma cubeta; None se o ID não é de cubeta."""
    if SEPARADOR_CUBETA not in (ident or ""):
        return None
    laje_id, _, k = ident.rpartition(SEPARADOR_CUBETA)
    return (laje_id, int(k)) if k.isdigit() else None


def id_da_justaposta(laje_id: str, indice: int) -> str:
    return f"{laje_id}{SEPARADOR_JUSTAPOSTA}{indice}"


def justaposta_do_id(ident: str) -> tuple[str, int] | None:
    """(id da laje, índice) de um grupo de vigotas justapostas; None se o ID não é de grupo."""
    if SEPARADOR_JUSTAPOSTA not in (ident or ""):
        return None
    laje_id, _, k = ident.rpartition(SEPARADOR_JUSTAPOSTA)
    return (laje_id, int(k)) if k.isdigit() else None


def objeto_da_laje(ident: str) -> tuple[str, int] | None:
    """(id da laje, índice) de uma cubeta ou de um grupo de vigotas justapostas (objetos que vivem dentro da laje)."""
    return cubeta_do_id(ident) or justaposta_do_id(ident)


def separar(ids: Iterable[str]) -> tuple[list[str], list[str]]:
    """(IDs de cubeta e de vigotas justapostas, os outros), na ordem."""
    ids = list(dict.fromkeys(ids))
    cubetas = [i for i in ids if objeto_da_laje(i) is not None]
    return cubetas, [i for i in ids if i not in cubetas]


# --- comandos de domínio --------------------------------------------------------------------------------------------
def obstaculos_da_planta(edificio, pavimento_id: str, laje_id: str = "") -> tuple[list, list, list]:
    """(contornos das vigas, seções dos pilares, contornos dos shafts) da planta do pavimento: o que a distribuição
    contorna. Os shafts entram como furos (P.14f: com nervuras transversais nas faces, na unidirecional); a abertura
    do tipo "Furo em laje" fica de fora (pedido de 13/11/2026 14h37)."""
    from estructo import planta as pl
    figuras = pl.figuras_da_planta(edificio, pavimento_id, "Nenhum")
    vigas = [c for f in figuras if f.camada == "ativo" and f.tipo in ("Viga", "Muro") for c in f.contornos]
    pilares = [c for f in figuras if f.camada == "ativo" and f.tipo == "Pilar" for c in f.contornos]
    pavimento = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    aberturas = [list(a.contorno) for a in getattr(pavimento, "aberturas", ())        # só os shafts (pedido 14h37)
                 if getattr(a, "tipo", "Shaft") != "Furo em laje" and len(a.contorno) >= 3]
    return vigas, pilares, aberturas


def _laje(edificio, laje_id: str):
    from estructo.modelo import comandos as cm
    from estructo.modelo.elementos import Laje
    tipo, pav_id, _, obj = cm.localizar(edificio, laje_id)
    if not isinstance(obj, Laje):
        raise cm.ComandoRecusado(f"{getattr(obj, 'nome', laje_id)} não é laje")
    return pav_id, obj


def _nervura_do_item(laje, item: ItemEnchimento, capa: float, angulo: float):
    from estructo.modelo.elementos import NervuraLaje
    antiga = laje.nervura
    return NervuraLaje(forma=copy.deepcopy(item.forma), capa=capa, angulo=angulo,
                       peso_enchimento=item.peso_enchimento, vazios=[],
                       capiteis=copy.deepcopy(antiga.capiteis) if antiga is not None else [],
                       justapostas=copy.deepcopy(antiga.justapostas)
                       if antiga is not None and item.forma.tipo != "bidirecional" else [])


def distribuir_nas_lajes(edificio, laje_ids: Iterable[str], item: ItemEnchimento, capa: float, angulo: float,
                         criterios: CriteriosDistribuicao | Callable[[str], CriteriosDistribuicao]):
    """Comando "Distribuir enchimentos": cada laje vira do tipo do item, com a fôrma, a capa, o ângulo e os vazios
    distribuídos (os anteriores saem); espessura = capa + altura da fôrma. `criterios` pode ser uma função do ID da
    laje (critério por elemento). Recusa laje sem contorno e item inválido."""
    from estructo.modelo import comandos as cm
    erros = validar_item(item)
    if erros:
        raise cm.ComandoRecusado("; ".join(erros))
    if not capa > 0:
        raise cm.ComandoRecusado("a capa deve ter espessura maior que zero")
    alterados, nomes, total = [], [], 0
    cache: dict[str, tuple] = {}
    for laje_id in dict.fromkeys(laje_ids):
        pav_id, laje = _laje(edificio, laje_id)
        if len(laje.contorno) < 3:
            raise cm.ComandoRecusado(f"{laje.nome}: laje sem contorno fechado")
        if pav_id not in cache:
            cache[pav_id] = obstaculos_da_planta(edificio, pav_id)
        vigas, pilares, aberturas = cache[pav_id]
        crit = criterios(laje_id) if callable(criterios) else criterios
        crit = replace(crit, fracionamento=item.fracionamento)
        depois = copy.deepcopy(laje)
        depois.tipo = item.tipo_laje
        depois.espessura = round(capa + item.forma.altura, 9)
        depois.nervura = _nervura_do_item(laje, item, capa, angulo)
        depois.nervura.distribuicao = asdict(crit)          # P.14e: para redistribuir sozinho depois
        depois.nervura.vazios = distribuir(laje.contorno, item.forma, angulo, crit, [*laje.furos, *aberturas], vigas,
                                           pilares, depois.nervura.justapostas)
        total += len(depois.nervura.vazios)
        nomes.append(laje.nome)
        alterados.append(cm.Entrada(laje_id, "Laje", pav_id, antes=copy.deepcopy(laje), depois=depois))
    if not alterados:
        raise cm.ComandoRecusado("selecione ao menos uma laje")
    return cm.Diferenca(f"Distribuir {item.nome} em {', '.join(nomes)} ({total} enchimento(s))", edificio.id,
                        alterados=tuple(alterados))


def inserir_cubeta(edificio, laje_id: str, centro: Ponto, item: ItemEnchimento | None = None, capa: float = 0.0,
                   angulo: float | None = None):
    """Comando "Inserir cubeta": um vazio inteiro com o centro no ponto. Laje já com fôrma: usa a fôrma dela (o item, se
    dado, precisa ser a mesma fôrma); laje sem fôrma: o item define tipo, fôrma, capa e ângulo, como na distribuição."""
    from estructo.modelo import comandos as cm
    from estructo.modelo.elementos import VazioLaje
    pav_id, laje = _laje(edificio, laje_id)
    depois = copy.deepcopy(laje)
    if laje.nervura is None or (item is not None and laje.nervura.forma != item.forma):
        if item is None:
            raise cm.ComandoRecusado(f"{laje.nome}: escolha o enchimento no catálogo antes")
        erros = validar_item(item)
        if erros:
            raise cm.ComandoRecusado("; ".join(erros))
        if laje.nervura is not None and laje.nervura.vazios:
            raise cm.ComandoRecusado(f"{laje.nome} já tem enchimentos de outra fôrma ({laje.nervura.forma.nome}); "
                                     "apague-os ou redistribua com o tamanho novo")
        capa = capa if capa > 0 else (laje.nervura.capa if laje.nervura is not None else item.capa)
        if not capa > 0:
            raise cm.ComandoRecusado("a capa deve ter espessura maior que zero")
        ang = angulo if angulo is not None else (laje.nervura.angulo if laje.nervura is not None else 0.0)
        depois.tipo = item.tipo_laje
        depois.espessura = round(capa + item.forma.altura, 9)
        depois.nervura = _nervura_do_item(laje, item, capa, ang)
    depois.nervura.vazios.append(VazioLaje((round(float(centro[0]), 6), round(float(centro[1]), 6))))
    return cm.Diferenca(f"Inserir cubeta em {laje.nome}", edificio.id,
                        alterados=(cm.Entrada(laje_id, "Laje", pav_id, antes=copy.deepcopy(laje), depois=depois),))


def _por_laje(ids: Iterable[str], qual=cubeta_do_id) -> dict[str, set[int]]:
    por_laje: dict[str, set[int]] = {}
    for ident in ids:
        c = qual(ident)
        if c is not None:
            por_laje.setdefault(c[0], set()).add(c[1])
    return por_laje


# --- P.14e: vigotas justapostas (pedido do Eng. Rodrigo de 13/11/2026 13h01 Cuiabá) -------------------------------
def criterios_guardados(nervura) -> CriteriosDistribuicao:
    """Os critérios da última distribuição da laje; sem eles (blocos inseridos à mão), o padrão com recorte livre."""
    dados = dict(getattr(nervura, "distribuicao", None) or {})
    campos = set(CriteriosDistribuicao.__dataclass_fields__)
    if dados and set(dados) <= campos:
        return CriteriosDistribuicao(**dados)
    return CriteriosDistribuicao(fracionamento=FRACIONAMENTOS[2])


def lajes_afetadas_por_aberturas(dif) -> list[str]:
    """IDs das lajes cuja vizinhança de aberturas muda com a diferença: hospedeiras das aberturas criadas, alteradas
    ou apagadas, e lajes com os furos alterados."""
    ids = []
    for e in (*dif.criados, *dif.alterados, *dif.apagados):
        if e.tipo == "Abertura":
            for obj in (e.objeto, e.antes, e.depois):
                laje_id = getattr(obj, "laje_id", "")
                if laje_id and laje_id not in ids:
                    ids.append(laje_id)
    for e in dif.alterados:
        if e.tipo == "Laje" and getattr(e.antes, "furos", None) != getattr(e.depois, "furos", None) \
                and e.id not in ids:
            ids.append(e.id)
    return ids


def redistribuir(edificio, pav_id: str, laje) -> None:
    """Refaz os vazios da laje (`laje` é a cópia do `depois`) com a fôrma, o ângulo, os grupos de vigotas justapostas
    e os critérios guardados (P.14e: os EPS se reajustam sozinhos)."""
    n = laje.nervura
    vigas, pilares, aberturas = obstaculos_da_planta(edificio, pav_id)
    n.vazios = distribuir(laje.contorno, n.forma, n.angulo, criterios_guardados(n), [*laje.furos, *aberturas], vigas,
                          pilares, n.justapostas)


def alterar_nervura(edificio, laje_ids: Iterable[str], capa: float | None = None, angulo: float | None = None):
    """P.11a: capa (m) e ângulo das vigotas (graus, do x da planta ao x da fôrma, anti-horário) da laje nervurada ou
    treliçada, pelo painel. A capa refaz a espessura (capa + altura da fôrma, D-99). O ângulo novo refaz a distribuição
    dos enchimentos com os critérios guardados; os grupos de vigotas justapostas, que eram paralelos às vigotas antigas,
    saem (a recusa da linha não paralela, `definir_justapostas`, valeria para eles). Laje sem fôrma é ignorada."""
    from estructo.modelo import comandos as cm
    if capa is not None and not (isinstance(capa, (int, float)) and math.isfinite(capa) and capa > 0):
        raise cm.ComandoRecusado("a capa da laje precisa ser maior que zero")
    if angulo is not None and not (isinstance(angulo, (int, float)) and math.isfinite(angulo)):
        raise cm.ComandoRecusado("o ângulo das vigotas precisa ser um número")
    alterados = []
    for laje_id in dict.fromkeys(laje_ids):
        pav_id, laje = _laje(edificio, laje_id)
        n = laje.nervura
        if n is None:
            continue
        depois = copy.deepcopy(laje)
        d = depois.nervura
        if capa is not None:
            d.capa = float(capa)
            depois.espessura = round(float(capa) + d.forma.altura, 9)
        if angulo is not None and abs(float(angulo) - n.angulo) > 1e-9:
            d.angulo = float(angulo)
            d.justapostas = []
            if n.vazios or n.distribuicao:
                redistribuir(edificio, pav_id, depois)
        alterados.append(cm.Entrada(laje_id, "Laje", pav_id, antes=copy.deepcopy(laje), depois=depois))
    return cm.Diferenca(f"Alterar a nervura de {len(alterados)} laje(s)", edificio.id, alterados=tuple(alterados))


def _paralela(p1: Ponto, p2: Ponto, angulo: float, tolerancia: float = 2.0) -> bool:
    direcao = math.degrees(math.atan2(p2[1] - p1[1], p2[0] - p1[0]))
    d = (direcao - angulo) % 180.0
    return min(d, 180.0 - d) <= tolerancia


def definir_justapostas(edificio, laje_id: str, inicio: Ponto, fim: Ponto, quantidade: int = 2,
                        criterios: CriteriosDistribuicao | None = None):
    """Comando "Definir vigotas justapostas": a linha (paralela às vigotas, no alinhamento de uma alvenaria) vira um
    grupo de 2, 3 ou 4 vigotas lado a lado e os blocos da laje se redistribuem em volta (P.14e). `criterios`, se dado,
    substitui os guardados (laje ainda sem distribuição)."""
    from estructo.modelo import comandos as cm
    from estructo.modelo.elementos import QUANTIDADES_JUSTAPOSTAS, VigotasJustapostas
    pav_id, laje = _laje(edificio, laje_id)
    n = laje.nervura
    if n is None or n.forma.tipo == "bidirecional":
        raise cm.ComandoRecusado(f"{laje.nome}: vigotas justapostas só em laje treliçada (ou nervurada unidirecional) "
                                 "com enchimentos")
    if int(quantidade) not in QUANTIDADES_JUSTAPOSTAS:
        raise cm.ComandoRecusado(f"quantidade de vigotas justapostas: {', '.join(map(str, QUANTIDADES_JUSTAPOSTAS))}")
    inicio, fim = (float(inicio[0]), float(inicio[1])), (float(fim[0]), float(fim[1]))
    if math.dist(inicio, fim) <= 1e-6:
        raise cm.ComandoRecusado("a linha precisa de dois pontos distintos")
    if not _paralela(inicio, fim, n.angulo):
        raise cm.ComandoRecusado("a linha precisa ser paralela às vigotas (alvenaria perpendicular às vigotas não "
                                 "pede vigotas justapostas)")
    depois = copy.deepcopy(laje)
    depois.nervura.justapostas.append(VigotasJustapostas((round(inicio[0], 6), round(inicio[1], 6)),
                                                         (round(fim[0], 6), round(fim[1], 6)), int(quantidade)))
    if criterios is not None:
        depois.nervura.distribuicao = asdict(criterios)
    redistribuir(edificio, pav_id, depois)
    return cm.Diferenca(f"Definir {int(quantidade)} vigotas justapostas em {laje.nome}", edificio.id,
                        alterados=(cm.Entrada(laje_id, "Laje", pav_id, antes=copy.deepcopy(laje), depois=depois),))


def _entradas_justapostas(edificio, ids, fora, mudar) -> list:
    from estructo.modelo import comandos as cm
    saida = []
    for laje_id, indices in _por_laje(ids, justaposta_do_id).items():
        if laje_id in fora:
            continue
        pav_id, laje = _laje(edificio, laje_id)
        if laje.nervura is None:
            continue
        depois = copy.deepcopy(laje)
        depois.nervura.justapostas = [g for k, g in ((k, mudar(k, g, indices))
                                                     for k, g in enumerate(depois.nervura.justapostas)) if g is not None]
        redistribuir(edificio, pav_id, depois)
        saida.append(cm.Entrada(laje_id, "Laje", pav_id, antes=copy.deepcopy(laje), depois=depois))
    return saida


def entradas_mover(edificio, ids: Iterable[str], dx: float, dy: float, fora: Iterable[str] = ()) -> list:
    """Entradas da diferença que movem as cubetas (as das lajes em `fora`, que andam inteiras, ficam de fora)."""
    from estructo.modelo import comandos as cm
    saida = []
    fora = set(fora)
    for laje_id, indices in _por_laje(ids).items():
        if laje_id in fora:
            continue
        pav_id, laje = _laje(edificio, laje_id)
        if laje.nervura is None:
            continue
        depois = copy.deepcopy(laje)
        for k in indices:
            if 0 <= k < len(depois.nervura.vazios):
                v = depois.nervura.vazios[k]
                depois.nervura.vazios[k] = replace(v, centro=(round(v.centro[0] + dx, 6), round(v.centro[1] + dy, 6)))
        saida.append(cm.Entrada(laje_id, "Laje", pav_id, antes=copy.deepcopy(laje), depois=depois))

    def andar(k, g, indices):
        if k not in indices:
            return g
        return replace(g, inicio=(round(g.inicio[0] + dx, 6), round(g.inicio[1] + dy, 6)),
                       fim=(round(g.fim[0] + dx, 6), round(g.fim[1] + dy, 6)))
    return saida + _entradas_justapostas(edificio, ids, fora | {e.id for e in saida}, andar)


# --- P.14b: copiar, espelhar e editar cubetas pelo painel ------------------------------------------------------------
def _refletir(p: Ponto, a: Ponto, b: Ponto) -> Ponto:
    """Reflexão de p pela reta de a a b: p' = 2·proj − p (projeção ortogonal sobre a reta)."""
    ux, uy = b[0] - a[0], b[1] - a[1]
    t = ((p[0] - a[0]) * ux + (p[1] - a[1]) * uy) / (ux * ux + uy * uy)
    q = (a[0] + t * ux, a[1] + t * uy)
    return (2 * q[0] - p[0], 2 * q[1] - p[1])


def entradas_transformar(edificio, ids: Iterable[str], transformar: Callable[[Ponto], Ponto], copiar: bool,
                         fora: Iterable[str] = ()) -> list:
    """P.14b: os vazios escolhidos com o centro levado por `transformar` (translação ou reflexão). Copiando, os vazios
    novos entram no fim da lista da mesma laje e os originais ficam; a cópia com o centro fora da laje é recusada (a
    cubeta não muda de laje: a outra pode ter outra fôrma). O vazio fica alinhado à fôrma da laje (o ângulo é o da
    nervura): no espelho por uma reta oblíqua aos eixos da fôrma só o centro é refletido."""
    from estructo.geometria import poligonos as pg
    from estructo.modelo import comandos as cm
    saida = []
    fora = set(fora)
    for laje_id, indices in _por_laje(ids).items():
        if laje_id in fora:
            continue
        pav_id, laje = _laje(edificio, laje_id)
        if laje.nervura is None:
            continue
        depois = copy.deepcopy(laje)
        novos = []
        for k in sorted(indices):
            if not 0 <= k < len(depois.nervura.vazios):
                continue
            v = depois.nervura.vazios[k]
            c = transformar(tuple(v.centro))
            nv = replace(v, centro=(round(c[0], 6), round(c[1], 6)))
            if copiar:
                novos.append(nv)
            else:
                depois.nervura.vazios[k] = nv
        if copiar:
            if any(pg.ponto_no_poligono(v.centro, laje.contorno) == pg.FORA for v in novos):
                raise cm.ComandoRecusado(f"a cópia da cubeta cai fora da laje {laje.nome}; as cubetas não mudam de laje")
            depois.nervura.vazios += novos
        saida.append(cm.Entrada(laje_id, "Laje", pav_id, antes=copy.deepcopy(laje), depois=depois))
    return saida


def copiar_cubetas(edificio, ids: Iterable[str], dx: float, dy: float):
    from estructo.modelo import comandos as cm
    alterados = entradas_transformar(edificio, ids, lambda p: (p[0] + dx, p[1] + dy), True)
    n = sum(len(v) for v in _por_laje(ids).values())
    return cm.Diferenca(f"Copiar {n} cubeta(s)", edificio.id, alterados=tuple(alterados))


def espelhar_cubetas(edificio, ids: Iterable[str], a: Ponto, b: Ponto, apagar_originais: bool = False):
    from estructo.modelo import comandos as cm
    if math.dist(a, b) <= 1e-9:
        raise cm.ComandoRecusado("o eixo de simetria precisa de dois pontos diferentes")
    alterados = entradas_transformar(edificio, ids, lambda p: _refletir(p, a, b), not apagar_originais)
    n = sum(len(v) for v in _por_laje(ids).values())
    return cm.Diferenca(f"Espelhar {n} cubeta(s)", edificio.id, alterados=tuple(alterados))


def ids_novos(dif, ids: Iterable[str]) -> list[str]:
    """IDs das cubetas que uma cópia acrescentou (as do fim da lista de cada laje), para a seleção ir para elas."""
    saida = []
    for e in dif.alterados:
        a, d = getattr(e.antes, "nervura", None), getattr(e.depois, "nervura", None)
        if a is not None and d is not None and len(d.vazios) > len(a.vazios):
            saida += [id_da_cubeta(e.id, k) for k in range(len(a.vazios), len(d.vazios))]
    return saida


def alterar_cubetas(edificio, ids: Iterable[str], x: float | None = None, y: float | None = None,
                    medida_x: float | None = None, medida_y: float | None = None):
    """P.14b: o painel de propriedades da cubeta. `x`, `y`: centro na planta (m); `medida_x`, `medida_y`: largura média
    que fica nos eixos da fôrma (m; 0 = a peça inteira, `VazioLaje`). Medida negativa ou maior que a da fôrma é
    recusada. Com várias cubetas, o campo dado vale para todas."""
    from estructo.modelo import comandos as cm
    for nome, valor in (("medida_x", medida_x), ("medida_y", medida_y)):
        if valor is not None and not (isinstance(valor, (int, float)) and math.isfinite(valor) and valor >= 0):
            raise cm.ComandoRecusado(f"{nome}: a medida da cubeta é um número de 0 (inteira) para cima")
    alterados = []
    for laje_id, indices in _por_laje(ids).items():
        pav_id, laje = _laje(edificio, laje_id)
        if laje.nervura is None:
            continue
        n = laje.nervura
        (xi, xs), (yi, ys) = extensoes_do_vazio(n.forma)
        maximo_x = n.forma.comprimento if n.forma.tipo != "bidirecional" else max(xi, xs)
        if medida_x is not None and medida_x > maximo_x + 1e-9 or medida_y is not None and medida_y > max(yi, ys) + 1e-9:
            raise cm.ComandoRecusado(f"a medida passa da fôrma {n.forma.nome} ({maximo_x * 100:g} × "
                                     f"{max(yi, ys) * 100:g} cm)")
        depois = copy.deepcopy(laje)
        for k in indices:
            if 0 <= k < len(depois.nervura.vazios):
                v = depois.nervura.vazios[k]
                centro = (v.centro[0] if x is None else float(x), v.centro[1] if y is None else float(y))
                depois.nervura.vazios[k] = replace(
                    v, centro=centro, medida_x=v.medida_x if medida_x is None else float(medida_x),
                    medida_y=v.medida_y if medida_y is None else float(medida_y))
        alterados.append(cm.Entrada(laje_id, "Laje", pav_id, antes=copy.deepcopy(laje), depois=depois))
    n = sum(len(v) for v in _por_laje(ids).values())
    return cm.Diferenca(f"Alterar {n} cubeta(s)", edificio.id, alterados=tuple(alterados))


def mover_cubetas(edificio, ids: Iterable[str], dx: float, dy: float):
    from estructo.modelo import comandos as cm
    alterados = entradas_mover(edificio, ids, dx, dy)
    n = sum(len(v) for v in _por_laje(ids).values())
    return cm.Diferenca(f"Mover {n} cubeta(s)", edificio.id, alterados=tuple(alterados))


def entradas_apagar(edificio, ids: Iterable[str], fora: Iterable[str] = ()) -> list:
    from estructo.modelo import comandos as cm
    saida = []
    fora = set(fora)
    for laje_id, indices in _por_laje(ids).items():
        if laje_id in fora:
            continue
        pav_id, laje = _laje(edificio, laje_id)
        if laje.nervura is None:
            continue
        depois = copy.deepcopy(laje)
        depois.nervura.vazios = [v for k, v in enumerate(laje.nervura.vazios) if k not in indices]
        saida.append(cm.Entrada(laje_id, "Laje", pav_id, antes=copy.deepcopy(laje), depois=depois))
    return saida + _entradas_justapostas(edificio, ids, fora | {e.id for e in saida},
                                         lambda k, g, indices: None if k in indices else g)


def sem_cubetas(laje, ids: Iterable[str]):
    """A laje (cópia já feita pelo chamador) sem os vazios dela que estão em `ids`."""
    indices = _por_laje(ids).get(laje.id)
    if indices and laje.nervura is not None:
        laje.nervura.vazios = [v for k, v in enumerate(laje.nervura.vazios) if k not in indices]
    return laje


def apagar_cubetas(edificio, ids: Iterable[str]):
    """Delete nas cubetas escolhidas: saem só os vazios; a laje continua nervurada (sem vazio, maciça na conta)."""
    from estructo.modelo import comandos as cm
    alterados = entradas_apagar(edificio, ids)
    n = sum(len(v) for v in _por_laje(ids).values())
    return cm.Diferenca(f"Apagar {n} cubeta(s)", edificio.id, alterados=tuple(alterados))


def apagar_todas(edificio, laje_ids: Iterable[str]):
    """Apaga todos os enchimentos das lajes (a fôrma, a capa e o tipo ficam)."""
    from estructo.modelo import comandos as cm
    alterados = []
    for laje_id in dict.fromkeys(laje_ids):
        pav_id, laje = _laje(edificio, laje_id)
        if laje.nervura is None or not laje.nervura.vazios:
            continue
        depois = copy.deepcopy(laje)
        depois.nervura.vazios = []
        alterados.append(cm.Entrada(laje_id, "Laje", pav_id, antes=copy.deepcopy(laje), depois=depois))
    return cm.Diferenca("Apagar os enchimentos", edificio.id, alterados=tuple(alterados))


@dataclass(frozen=True)
class CubetaNaPlanta:
    """O que a planta desenha de um vazio: ID, laje, contorno da pegada e o da outra face (linha interna)."""
    ident: str
    laje_id: str
    contorno: tuple[Ponto, ...]
    interno: tuple[Ponto, ...] = ()
    nome: str = ""
    forma: str = ""
    centro: Ponto = (0.0, 0.0)
    tipo_laje: str = "Nervurada"
    avisos: tuple[str, ...] = field(default_factory=tuple)


def cubetas_da_laje(laje) -> list[CubetaNaPlanta]:
    """Os vazios da laje como objetos da planta (contorno da pegada e o da face menor, quando diferem)."""
    n = laje.nervura
    if n is None or not n.vazios or validar_forma(n.forma):
        return []
    saida = []
    for k, v in enumerate(n.vazios):
        try:
            externo = contorno_da_cubeta(n.forma, n.angulo, v, "pegada")
            inf = contorno_da_cubeta(n.forma, n.angulo, v, "inferior")
            sup = contorno_da_cubeta(n.forma, n.angulo, v, "superior")
        except (TypeError, ValueError):
            continue
        interno = sup if inf == externo else inf
        saida.append(CubetaNaPlanta(id_da_cubeta(laje.id, k), laje.id, tuple(externo),
                                    tuple(interno) if interno != externo else (), f"{laje.nome}-C{k + 1}",
                                    n.forma.nome, tuple(v.centro), laje.tipo))
    return saida


def pegadas_da_laje(laje) -> list[tuple[str, tuple[Ponto, ...]]]:
    """EM.31: (ID, contorno da pegada) dos vazios de `cubetas_da_laje`, sem a face menor nem os textos (os sólidos)."""
    n = laje.nervura
    if n is None or not n.vazios or validar_forma(n.forma):
        return []
    saida = []
    for k, v in enumerate(n.vazios):
        try:
            contorno = tuple(contorno_da_cubeta(n.forma, n.angulo, v))
        except (TypeError, ValueError):
            continue
        saida.append((id_da_cubeta(laje.id, k), contorno))
    return saida


def justapostas_da_laje(laje) -> list[CubetaNaPlanta]:
    """P.14e: cada grupo de vigotas justapostas como objeto da planta: faixa de quantidade · base em volta do eixo, ao
    longo da laje toda (as vigotas vão de apoio a apoio); arestas internas: as divisas entre as vigotas."""
    n = laje.nervura
    if n is None or not n.justapostas or len(laje.contorno) < 3 or n.forma.tipo == "bidirecional":
        return []
    base = base_da_vigota(n.forma)
    u = (math.cos(math.radians(n.angulo)), math.sin(math.radians(n.angulo)))
    v = (-u[1], u[0])
    ts = [x * u[0] + y * u[1] for x, y in laje.contorno]
    saida = []
    for k, g in enumerate(n.justapostas):
        m = ((g.inicio[0] + g.fim[0]) / 2, (g.inicio[1] + g.fim[1]) / 2)
        t0, t1 = min(ts) - (m[0] * u[0] + m[1] * u[1]), max(ts) - (m[0] * u[0] + m[1] * u[1])
        w = g.quantidade * base

        def ponto(t, d):
            return (m[0] + u[0] * t + v[0] * d, m[1] + u[1] * t + v[1] * d)
        contorno = (ponto(t0, -w / 2), ponto(t1, -w / 2), ponto(t1, w / 2), ponto(t0, w / 2))
        divisas = []
        for i in range(1, g.quantidade):
            d = -w / 2 + i * base
            divisas += [ponto(t0, d), ponto(t1, d)]
        saida.append(CubetaNaPlanta(id_da_justaposta(laje.id, k), laje.id, contorno, tuple(divisas),
                                    f"{laje.nome}-VJ{k + 1}", n.forma.nome, m, laje.tipo))
    return saida


# --- pedido de 13/11/2026 14h27 (Cuiabá): enchimento na faixa maciça das aberturas é erro --------------------------
def enchimentos_na_faixa_das_aberturas(edificio, pavimento_id: str) -> list[tuple[str, int, str]]:
    """(id da laje, índice do vazio, ID da cubeta) dos enchimentos que invadem a faixa maciça em volta de uma abertura
    ou shaft (furo da laje ou `Abertura` da planta), com a largura dos critérios guardados na laje (os da última
    distribuição; sem eles, o padrão). Encostar na faixa não conta."""
    pavimento = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    if pavimento is None:
        return []
    aberturas = None
    saida = []
    for laje in pavimento.lajes:
        n = laje.nervura
        if n is None or not n.vazios or validar_forma(n.forma):
            continue
        if aberturas is None:
            aberturas = obstaculos_da_planta(edificio, pavimento_id)[2]
        furos = [f for f in [*laje.furos, *aberturas] if len(f) >= 3]
        if not furos:
            continue
        faixa = criterios_guardados(n).faixa_abertura
        zona = [c for f in furos for c in _offset(f, max(faixa - 1e-4, 0.0))]
        if not zona:
            continue
        for k, v in enumerate(n.vazios):
            try:
                pc = pyclipper.Pyclipper()
                pc.AddPath(_int(contorno_da_cubeta(n.forma, n.angulo, v, "pegada")), pyclipper.PT_SUBJECT, True)
                pc.AddPaths(zona, pyclipper.PT_CLIP, True)
                dentro = pc.Execute(pyclipper.CT_INTERSECTION, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
            except (TypeError, ValueError, pyclipper.ClipperException):
                continue
            if sum(abs(pyclipper.Area(c)) for c in dentro) / ESCALA ** 2 > 1e-6:
                saida.append((laje.id, k, id_da_cubeta(laje.id, k)))
    return saida


# --- P.14 / P.13 (Central de avisos, contrato em docs/interface/CENTRAL-AVISOS.md): avisos ENC- ----------------------
def _area_comum(a: Sequence[Ponto], b: Sequence[Ponto]) -> float:
    """Área (m²) da interseção de dois polígonos em planta (Clipper)."""
    pc = pyclipper.Pyclipper()
    pc.AddPath(_int(a), pyclipper.PT_SUBJECT, True)
    pc.AddPath(_int(b), pyclipper.PT_CLIP, True)
    return sum(abs(pyclipper.Area(c)) for c in pc.Execute(pyclipper.CT_INTERSECTION, pyclipper.PFT_NONZERO,
                                                           pyclipper.PFT_NONZERO)) / ESCALA ** 2


def _area_fora(peca: Sequence[Ponto], contorno: Sequence[Ponto], furos) -> float:
    """Área (m²) da peça fora da laje (fora do contorno ou dentro de um furo)."""
    pc = pyclipper.Pyclipper()
    pc.AddPath(_int(peca), pyclipper.PT_SUBJECT, True)
    pc.AddPath(_int(contorno), pyclipper.PT_CLIP, True)
    for f in furos:
        pc.AddPath(_int(f), pyclipper.PT_CLIP, True)
    dentro = pc.Execute(pyclipper.CT_INTERSECTION, pyclipper.PFT_NONZERO, pyclipper.PFT_EVENODD)
    return max(0.0, abs(pyclipper.Area(_int(peca))) / ESCALA ** 2
               - sum(abs(pyclipper.Area(c)) for c in dentro) / ESCALA ** 2)


AREA_TOLERADA = 1e-4          # m² (1 cm²): sobreposição ou sobra fora da laje menor que isso é resto numérico


def avisos_de_enchimentos(projeto, edificio, resultados=None) -> list:
    """Lista da Central para os enchimentos (origem "enchimentos"). Erro (o resultado não serve como está):
    - ENC-01: enchimento na faixa maciça em volta de abertura ou shaft (pedido de 13/11/2026 14h27: o usuário retira);
    - ENC-02: enchimento fora da laje (parte da pegada fora do contorno ou dentro de um furo);
    - ENC-03: enchimentos sobrepostos.
    Aviso (serve, mas pede atenção):
    - ENC-04: peça cortada abaixo do recorte mínimo dos critérios (exequibilidade em obra, pedido de 13/11/2026);
    - ENC-05: laje nervurada ou treliçada com a fôrma e sem nenhum enchimento (a conta a trata como maciça).
    As peças movidas ou editadas à mão (Mover, painel da cubeta) são as que costumam gerar ENC-02 a ENC-04. `projeto` e
    `resultados` ficam pelo contrato comum (os critérios lidos são os guardados na laje)."""
    from estructo import avisos as av
    origem = "enchimentos"
    saida: list = []
    for pav in edificio.pavimentos:
        na_faixa = {ident for _l, _k, ident in enchimentos_na_faixa_das_aberturas(edificio, pav.id)}
        for laje in pav.lajes:
            n = laje.nervura
            if n is None or validar_forma(n.forma) or len(laje.contorno) < 3:
                continue
            onde = f"{laje.nome} ({pav.nome})"
            if not n.vazios:
                if laje.tipo in TIPOS_LAJE_ENCHIMENTO:
                    saida.append(av.Aviso("ENC-05", av.AVISO, f"{onde}: laje {laje.tipo.lower()} sem enchimentos; "
                                          "a conta a trata como maciça. Use Lajes › Distribuir enchimentos.",
                                          laje.id, origem, pav.id))
                continue
            crit = criterios_guardados(n)
            pecas = []
            for k, v in enumerate(n.vazios):
                try:
                    c = contorno_da_cubeta(n.forma, n.angulo, v, "pegada")
                except (TypeError, ValueError):
                    continue
                if pyclipper.Area(_int(c)) == 0:
                    continue        # T.1b: vazio contínuo da unidirecional (fôrma sem comprimento): faixa, não peça
                pecas.append((k, v, c))
            caixas = {k: (min(x for x, _ in c), min(y for _, y in c), max(x for x, _ in c), max(y for _, y in c))
                      for k, _v, c in pecas}
            sobrepostas: set[int] = set()
            for i, (ka, _va, ca) in enumerate(pecas):
                xa = caixas[ka]
                for kb, _vb, cb in pecas[i + 1:]:
                    xb = caixas[kb]
                    if xa[0] < xb[2] and xb[0] < xa[2] and xa[1] < xb[3] and xb[1] < xa[3] \
                            and _area_comum(ca, cb) > AREA_TOLERADA:
                        sobrepostas.update((ka, kb))
            furos = [f for f in laje.furos if len(f) >= 3]
            for k, v, c in pecas:
                ident = id_da_cubeta(laje.id, k)
                nome = f"{laje.nome}-C{k + 1} ({pav.nome})"
                ponto = tuple(v.centro)
                if ident in na_faixa:
                    saida.append(av.Aviso("ENC-01", av.ERRO, f"{nome}: enchimento na faixa maciça de "
                                          f"{_txt_cm(crit.faixa_abertura)} cm em volta da abertura; retire a peça.",
                                          ident, origem, pav.id, ponto))
                if _area_fora(c, laje.contorno, furos) > AREA_TOLERADA:
                    saida.append(av.Aviso("ENC-02", av.ERRO, f"{nome}: enchimento fora da laje {laje.nome}; mova ou "
                                          "apague a peça.", ident, origem, pav.id, ponto))
                if k in sobrepostas:
                    saida.append(av.Aviso("ENC-03", av.ERRO, f"{nome}: enchimento sobreposto a outro; mova ou apague "
                                          "uma das peças.", ident, origem, pav.id, ponto))
                cortes = [m for m in (v.medida_x, v.medida_y) if m and m > 0]
                if cortes and min(cortes) < crit.recorte_minimo - 1e-9:
                    saida.append(av.Aviso("ENC-04", av.AVISO, f"{nome}: peça cortada com {_txt_cm(min(cortes))} cm, "
                                          f"abaixo do recorte mínimo de {_txt_cm(crit.recorte_minimo)} cm dos critérios.",
                                          ident, origem, pav.id, ponto))
    return saida


def _txt_cm(m: float) -> str:
    return f"{m * 100:.1f}".rstrip("0").rstrip(".").replace(".", ",")

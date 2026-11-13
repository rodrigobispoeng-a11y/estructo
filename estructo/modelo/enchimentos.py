"""P.13: enchimentos das lajes nervuradas e treliçadas (cubetas, lajotas, blocos de EPS). Sem Qt.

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
from dataclasses import dataclass, field, replace
from typing import Callable, Iterable, Sequence

import pyclipper

from estructo.modelo.formas_nervura import FormaNervura, extensoes_do_vazio, validar_forma

Ponto = tuple[float, float]

SEPARADOR_CUBETA = "#cubeta:"            # ID da cubeta na planta: "<id da laje>#cubeta:<índice>"
TIPOS_LAJE_ENCHIMENTO = ("Nervurada", "Treliçada")
ALINHAMENTOS = ("centralizado", "a partir do canto")
ORIGENS = ("TQS", "usuário")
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
    origem: str = "usuário"                 # "TQS" (catálogo da instalação) ou "usuário"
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


def item_de_enchimento_tqs(e, base_vigota: float) -> ItemEnchimento:
    """Item do ENCHTRE.DAT (`catalogo_lajes.Enchimento`): treliçada unidirecional (vigotas em x). Pela leitura das telas
    do TQS (D-96): intereixo = largura inferior + base da vigota; nervura embaixo = base da vigota e em cima = base −
    (superior − inferior), logo vazio embaixo = largura inferior e em cima = largura superior."""
    if not base_vigota > 0:
        raise ValueError("a base da vigota deve ser maior que zero")
    forma = FormaNervura(e.nome, e.fabricante, "unidirecional", e.altura, e.intereixo(base_vigota),
                         e.largura_inferior, e.largura_superior, comprimento=e.comprimento)
    return ItemEnchimento(e.nome, e.fabricante, "Treliçada", forma, 0.0, e.peso_especifico, "TQS", FRACIONAMENTOS[2])


def catalogo_tqs(ler_arquivo: Callable[[str], bytes | None], base_vigota: float,
                 com_meia: Iterable[str] = ()) -> tuple[list[ItemEnchimento], list[str]]:
    """Itens válidos dos catálogos do TQS e os avisos. `ler_arquivo(nome)` devolve o conteúdo de FABNER.DAT ou
    ENCHTRE.DAT (None se não existe), para que a leitura do disco fique na borda."""
    from estructo.tqs import catalogo_lajes as cl
    itens, avisos = [], []
    com_meia = tuple(com_meia)
    for nome, ler, converter in (("FABNER.DAT", cl.ler_formas, lambda f: item_de_forma_tqs(f, com_meia)),
                                 ("ENCHTRE.DAT", cl.ler_enchimentos,
                                  lambda e: item_de_enchimento_tqs(e, base_vigota))):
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
                avisos.append(f"{nome}: {'; '.join(erros)} (fora do catálogo)")
            else:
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
    do bloco mais a folga entre blocos."""
    px = forma.intereixo_y if forma.tipo == "bidirecional" else forma.comprimento + folga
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
    return [(cx + x, cy + y) for x, y in (_girar(c, angulo) for c in cantos)]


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
                obstaculos: Iterable[tuple[Sequence[Ponto], float]] = (), afastamento_borda: float = 0.0
                ) -> list[list[tuple[int, int]]]:
    """Região onde cabem enchimentos (inteiros do Clipper): o contorno recuado de `afastamento_borda`, menos os furos
    afastados do mesmo valor e menos cada obstáculo (polígono, afastamento), como vigas e pilares."""
    sujeito = _offset(contorno, -afastamento_borda)
    if not sujeito:
        return []
    cortes = [c for f in furos if len(f) >= 3 for c in _offset(f, afastamento_borda)]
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
    # P.13d: nervuras transversais das lajes unidirecionais (faixas maciças perpendiculares às vigotas, em x da fôrma):
    # a primeira no meio do vão, depois a cada `blocos_transversal` blocos para os dois lados; 0 = sem nervura
    blocos_transversal: int = 0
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
                                 largura_transversal=float(ler("lajes_enchimento_nervura_transversal_largura")))


def nervuras_transversais(minimo: float, maximo: float, comprimento_blocos: float, criterios: CriteriosDistribuicao
                          ) -> list[float]:
    """Eixos (x da fôrma) das nervuras transversais na faixa de `minimo` a `maximo` (P.13d, Eng. Rodrigo 13/11/2026):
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
               vigas: Iterable[Sequence[Ponto]] = (), pilares: Iterable[Sequence[Ponto]] = ()) -> list:
    """Vazios (`VazioLaje`, inteiros) distribuídos na laje pela malha da fôrma (D-320). Ordem: fileiras de y crescente
    e, em cada uma, x crescente, nos eixos da fôrma."""
    from estructo.modelo.elementos import VazioLaje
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
    regiao = regiao_util(local(contorno), [local(f) for f in furos], obst, criterios.afastamento_borda)
    if not regiao:
        return []
    xs = [x for c in regiao for x, _ in c]
    ys = [y for c in regiao for _, y in c]
    caixa = (min(xs) / ESCALA, min(ys) / ESCALA, max(xs) / ESCALA, max(ys) / ESCALA)
    if criterios.fracionamento not in FRACIONAMENTOS:
        raise ValueError(f"fracionamento {criterios.fracionamento!r} (use {', '.join(FRACIONAMENTOS)})")
    inteiras = criterios.fracionamento == FRACIONAMENTOS[0]
    ys_ = _inicios(caixa[1], caixa[3], ey, py, criterios.alinhamento)
    if not inteiras:                                # D-320: peças fracionadas também nas células das pontas
        ys_ = _pontas(ys_, caixa[1], caixa[3], py, ey)
    faixas = [(caixa[0], caixa[2], regiao, criterios.alinhamento)]
    if forma.tipo != "bidirecional" and criterios.blocos_transversal > 0:
        # P.13d: a primeira nervura no meio do vão da laje; os blocos encostam nas nervuras e as sobras ficam nas pontas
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
    saida = []
    for a, b, regiao, alinhamento in faixas:
        if alinhamento == "da direita":             # trecho antes do meio: a malha parte da nervura, para a esquerda
            xs_ = [a + b - x for x in reversed(_inicios(a, b, ex, px, "a partir do canto"))]
        else:
            xs_ = _inicios(a, b, ex, px, alinhamento)
        if not inteiras:
            xs_ = _pontas(xs_, a, b, px, ex)
        saida += _na_faixa(ys_, xs_, ex, ey, px, py, regiao, forma, angulo, centro, criterios, inteiras)
    return saida


def _na_faixa(ys_, xs_, ex, ey, px, py, regiao, forma, angulo, centro, criterios, inteiras) -> list:
    from estructo.modelo.elementos import VazioLaje
    saida = []
    for cy in ys_:
        for cx in xs_:
            ret = _int([(cx - ex / 2, cy - ey / 2), (cx + ex / 2, cy - ey / 2), (cx + ex / 2, cy + ey / 2),
                        (cx - ex / 2, cy + ey / 2)])
            if _cabe(ret, regiao):
                x, y = _girar((cx, cy), angulo, centro)
                saida.append(VazioLaje((round(x, 6), round(y, 6))))
            elif not inteiras:
                peca = _peca_fracionada(cx, cy, forma, ex, ey, px, py, regiao, criterios)
                if peca is not None:
                    (qx, qy), mx, my = peca
                    x, y = _girar((qx, qy), angulo, centro)
                    saida.append(VazioLaje((round(x, 6), round(y, 6)), round(mx, 6), round(my, 6)))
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


def _peca_fracionada(cx, cy, forma, ex, ey, px, py, regiao, criterios):
    """Peça menor na célula (cx, cy) onde a inteira não cabe (D-320): a parte da pegada dentro da região útil, se for um
    retângulo. Meia peça: em uma direção, metade do módulo (pegada − passo/2), encostada no lado da célula que segue a
    malha; recorte livre: o retângulo que cabe, com lados de ao menos `recorte_minimo`. Devolve (centro, medida_x,
    medida_y) nos eixos da fôrma, ou None (fica maciço)."""
    x0, x1, y0, y1 = cx - ex / 2, cx + ex / 2, cy - ey / 2, cy + ey / 2
    pc = pyclipper.Pyclipper()
    pc.AddPath(_int([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]), pyclipper.PT_SUBJECT, True)
    pc.AddPaths(regiao, pyclipper.PT_CLIP, True)
    dentro = pc.Execute(pyclipper.CT_INTERSECTION, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
    if len(dentro) != 1:
        return None
    pts = _real(dentro[0])
    bx0, bx1 = min(x for x, _ in pts), max(x for x, _ in pts)
    by0, by1 = min(y for _, y in pts), max(y for _, y in pts)
    area = abs(pyclipper.Area(dentro[0])) / ESCALA ** 2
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


def separar(ids: Iterable[str]) -> tuple[list[str], list[str]]:
    """(IDs de cubeta, os outros), na ordem."""
    ids = list(dict.fromkeys(ids))
    cubetas = [i for i in ids if cubeta_do_id(i) is not None]
    return cubetas, [i for i in ids if i not in cubetas]


# --- comandos de domínio --------------------------------------------------------------------------------------------
def obstaculos_da_planta(edificio, pavimento_id: str, laje_id: str = "") -> tuple[list, list]:
    """(contornos das vigas, seções dos pilares) da planta do pavimento: o que a distribuição contorna."""
    from estructo import planta as pl
    figuras = pl.figuras_da_planta(edificio, pavimento_id, "Nenhum")
    vigas = [c for f in figuras if f.camada == "ativo" and f.tipo in ("Viga", "Muro") for c in f.contornos]
    pilares = [c for f in figuras if f.camada == "ativo" and f.tipo == "Pilar" for c in f.contornos]
    return vigas, pilares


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
                       capiteis=copy.deepcopy(antiga.capiteis) if antiga is not None else [])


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
        vigas, pilares = cache[pav_id]
        crit = criterios(laje_id) if callable(criterios) else criterios
        crit = replace(crit, fracionamento=item.fracionamento)
        depois = copy.deepcopy(laje)
        depois.tipo = item.tipo_laje
        depois.espessura = round(capa + item.forma.altura, 9)
        depois.nervura = _nervura_do_item(laje, item, capa, angulo)
        depois.nervura.vazios = distribuir(laje.contorno, item.forma, angulo, crit, laje.furos, vigas, pilares)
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


def _por_laje(ids: Iterable[str]) -> dict[str, set[int]]:
    por_laje: dict[str, set[int]] = {}
    for ident in ids:
        c = cubeta_do_id(ident)
        if c is not None:
            por_laje.setdefault(c[0], set()).add(c[1])
    return por_laje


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
    return saida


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
    return saida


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

"""Chamadas automáticas das perspectivas da estrutura (G.10b1; pedido do Eng. Rodrigo de 26/11/2026 23h20 Cuiabá,
prancha 001-SCO-PE-TREL-PER-GERAL-R00 do escritório como referência). Sem Qt e sem VTK.

Na referência, cada quina isométrica leva textos em caixa alta com uma linha de chamada fina até a peça: as fachadas
(«FACHADA FRONTAL (RUA ...)», «FACHADA LATERAL ESQUERDA (RUA ...)»), o reservatório superior, a rampa, a parede de
contenção («VER DETALHAMENTO EM PRANCHA ESPECÍFICA»). Aqui:

- `alvos`: o que se chama, tirado do modelo (lados do edifício, pavimentos de reservatório e casa de máquinas,
  contenções e escadas), com pontos candidatos na superfície das peças e a normal da face;
- `visivel`: o ponto só serve se nenhuma outra peça o esconde da câmera (raio do ponto para a câmera contra os prismas
  extrudados; geometria analítica, sem o renderizador);
- `chamadas_da_figura`: a escolha do ponto e o arranjo dos textos fora da silhueta do edifício, do lado em que a
  peça aparece, sem texto sobre texto nem sobre a figura (vão de uma altura de letra entre blocos, regra 49 das
  lições). O resultado são anotações «Chamada» do documento (linha fina sem seta, patamar e texto), editáveis como
  qualquer chamada.

Projeção: a mesma da folha (`estructo.perspectiva`): u = P·direita, v = P·cima; na figura, x = u − u0, y = v − v0.
Hipóteses de escolha (lados, nomes, alturas) em D-800.
"""
from __future__ import annotations

import functools
import math
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass, field

from estructo import perspectiva as pv
from estructo.geometria import poligonos as pg

Vetor = tuple[float, float, float]

# os quatro lados do edifício (o «frontal» é o de y mínimo, como em `perspectiva.VISTAS`) e a normal de fora
LADOS: dict[str, Vetor] = {
    "Frontal": (0.0, -1.0, 0.0),
    "Lateral direita": (1.0, 0.0, 0.0),
    "Posterior": (0.0, 1.0, 0.0),
    "Lateral esquerda": (-1.0, 0.0, 0.0),
}
TEXTO_CONTENCAO = "PAREDE DE CONTENÇÃO\n(VER DETALHAMENTO EM PRANCHA ESPECÍFICA)"
# pavimentos chamados pelo nome (reservatório superior, casa de máquinas, barrilete), pelo tipo ou pelo nome
PADRAO_PAVIMENTO_CHAMADO = re.compile(r"reservat|caixa d|\bcx|barrilete|casa de m", re.IGNORECASE)
TIPOS_FACHADA = ("Pilar", "Viga", "Laje")
TIPOS_CONTENCAO = ("Muro", "Cortina")
CARACTERES_POR_LINHA = 20       # a referência quebra os textos em linhas curtas («FACHADA FRONTAL / (RUA ...»)
FOLGA_FACE = 0.02               # m: o ponto sai da face para fora, para o raio não bater na própria peça
LONGE = 1.0e4                   # m: comprimento do raio até a câmera (paralela)
# no papel (mm): linha de chamada mínima até o patamar, vão entre o texto e a silhueta, vão entre blocos de texto
CHAMADA_MINIMA_MM, VAO_SILHUETA_MM = 8.0, 3.0
# patamar + folga do texto da anotação «Chamada» (`dxf_documento.PATAMAR_MM + FOLGA_MM`) e entrelinha
PATAMAR_E_FOLGA_MM, ENTRELINHA = 3.0, 1.6


def _sem_acento(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def quebrar(texto: str, caracteres: int = CARACTERES_POR_LINHA) -> list[str]:
    """O texto em caixa alta, quebrado nas palavras em linhas de até `caracteres` (palavra maior fica inteira)."""
    linhas: list[str] = []
    for paragrafo in texto.upper().split("\n"):        # «\n» força a quebra (antes do nome da rua)
        novo = True
        for palavra in paragrafo.split():
            if linhas and not novo and len(linhas[-1]) + 1 + len(palavra) <= caracteres:
                linhas[-1] += " " + palavra
            else:
                linhas.append(palavra)
            novo = False
    return linhas


@dataclass
class Alvo:
    """O que se chama: o texto e os pontos candidatos (ponto na superfície, normal da face, já afastado da face)."""
    texto: str
    candidatos: list[tuple[Vetor, Vetor]] = field(default_factory=list)
    prisma_ids: frozenset = frozenset()     # os prismas da própria peça (o raio não testa contra eles)
    lado: str = ""                          # fachadas: o lado do edifício
    prioridade: int = 0                     # menor primeiro (fachada, pavimento, contenção, escada)


def _caixa(prismas) -> tuple[float, float, float, float, float, float]:
    pts = pv.vertices_dos_prismas(prismas)
    xs, ys, zs = zip(*pts)
    return min(xs), min(ys), min(zs), max(xs), max(ys), max(zs)


def _faces_verticais(p, normal: Vetor | None = None, tolerancia: float = 0.9):
    """(meio da aresta (x, y), normal de fora (nx, ny)) das faces verticais do contorno do prisma (anti-horário: a
    normal de fora é a aresta girada −90°); só as alinhadas com `normal` quando dada."""
    cont = list(p.contorno)
    if pg.area_assinada(cont) < 0:
        cont = cont[::-1]
    for (x0, y0), (x1, y1) in zip(cont, cont[1:] + cont[:1]):
        comp = math.hypot(x1 - x0, y1 - y0)
        if comp < 0.05:
            continue
        nx, ny = (y1 - y0) / comp, -(x1 - x0) / comp
        if normal is not None and nx * normal[0] + ny * normal[1] < tolerancia:
            continue
        yield ((x0 + x1) / 2, (y0 + y1) / 2), (nx, ny), comp


def _pontos_da_face(meio, n, z0: float, z1: float, fracoes=(0.5,)) -> list[tuple[Vetor, Vetor]]:
    return [((meio[0] + n[0] * FOLGA_FACE, meio[1] + n[1] * FOLGA_FACE, z0 + f * (z1 - z0)), (n[0], n[1], 0.0))
            for f in fracoes]


def _pontos_da_malha(p, area_minima: float) -> list[tuple[Vetor, Vetor]]:
    """Pontos candidatos de um sólido em malha (muro, escada): o centro de cada triângulo de área ≥ `area_minima`
    (m²), afastado da face pela normal de fora."""
    vs = p.vertices
    centro = tuple(sum(v[i] for v in vs) / len(vs) for i in range(3))
    saida = []
    for tri in getattr(p, "triangulos", ()):
        a, b, c = (vs[i] for i in tri)
        u = [b[i] - a[i] for i in range(3)]
        w = [c[i] - a[i] for i in range(3)]
        n = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
        dobro = math.sqrt(sum(x * x for x in n))
        if dobro / 2 < area_minima:
            continue
        n = tuple(x / dobro for x in n)
        meio = tuple((a[i] + b[i] + c[i]) / 3 for i in range(3))
        if sum(n[i] * (meio[i] - centro[i]) for i in range(3)) < 0:     # a normal para fora do sólido
            n = tuple(-x for x in n)
        g = tuple((a[i] + b[i] + c[i]) / 3 + n[i] * FOLGA_FACE for i in range(3))
        saida.append((g, n))
    return saida


def alvos(edificio, prismas, fachadas: dict | None = None) -> list[Alvo]:
    """Os alvos das chamadas do edifício: os quatro lados (fachadas: faces de pilares e vigas a até 0,30 m da face
    extrema deles naquele lado; só lajes quando não há pilar nem viga), os pavimentos de reservatório, casa de máquinas e barrilete (topo das
    lajes), as contenções (muros e cortinas) e as escadas. `fachadas`: lado → nome da rua (opcional)."""
    fachadas = fachadas or {}
    saida: list[Alvo] = []
    # a fachada pelos pórticos (pilares e vigas): laje em balanço (patamar, sacada) não define o lado do edifício;
    # sem pilar nem viga, as lajes
    estrutura = [p for p in prismas if p.tipo in TIPOS_FACHADA[:2] and not getattr(p, "vertices", ())] or \
        [p for p in prismas if p.tipo in TIPOS_FACHADA and not getattr(p, "vertices", ())]
    if estrutura:
        x0, y0, _z0, x1, y1, _z1 = _caixa(estrutura)
        extremo = {"Frontal": -y0, "Posterior": y1, "Lateral esquerda": -x0, "Lateral direita": x1}
        for lado, normal in LADOS.items():
            cands, ids = [], set()
            for p in estrutura:
                if p.altura < 0.05:
                    continue
                for meio, n, _comp in _faces_verticais(p, normal):
                    if meio[0] * normal[0] + meio[1] * normal[1] < extremo[lado] - 0.30:
                        continue
                    cands += _pontos_da_face(meio, n, p.z0, p.z1, (0.25, 0.5, 0.75) if p.tipo == "Pilar" else (0.5,))
                    ids.add(p.id)
            if cands:
                rua = str(fachadas.get(lado, "") or "").strip()
                nome = "FACHADA " + lado.upper() + (f"\n({rua.upper()})" if rua else "")
                saida.append(Alvo(nome, cands, frozenset(ids), lado, 0))
    pavs = {p.id: p for p in getattr(edificio, "pavimentos", [])}
    chamados = {pid for pid, p in pavs.items()
                if PADRAO_PAVIMENTO_CHAMADO.search(_sem_acento(f"{p.nome} {p.tipo}"))}
    for pid in sorted(chamados, key=lambda k: -pavs[k].cota):
        lajes = [p for p in prismas if p.pavimento_id == pid and p.tipo == "Laje" and not getattr(p, "vertices", ())]
        if not lajes:
            continue
        cands = []
        for p in lajes:
            cx, cy = pg.centroide(list(p.contorno))
            for x, y in [(cx, cy)] + [(cx + 0.5 * (vx - cx), cy + 0.5 * (vy - cy)) for vx, vy in p.contorno]:
                cands.append(((x, y, p.z1 + FOLGA_FACE), (0.0, 0.0, 1.0)))
        saida.append(Alvo(pavs[pid].nome.upper(), cands, frozenset(p.id for p in lajes), "", 1))
    contencoes = [p for p in prismas if p.tipo in TIPOS_CONTENCAO]
    if contencoes:
        cands = []
        for p in contencoes:
            if getattr(p, "vertices", ()):
                cands += _pontos_da_malha(p, area_minima=0.25)
                continue
            for meio, n, comp in _faces_verticais(p):
                if comp >= 0.5:                      # a face comprida do muro, não a ponta
                    cands += _pontos_da_face(meio, n, p.z0, p.z1, (0.5, 0.8))
        if cands:
            saida.append(Alvo(TEXTO_CONTENCAO, cands, frozenset(p.id for p in contencoes), "", 2))
    escadas = [p for p in prismas if p.tipo == "Escada"]
    if escadas:
        cands = []
        for p in escadas:
            if getattr(p, "vertices", ()):
                cands += _pontos_da_malha(p, area_minima=0.05)
            else:
                cx, cy = pg.centroide(list(p.contorno))
                cands.append(((cx, cy, p.z1 + FOLGA_FACE), (0.0, 0.0, 1.0)))
                for meio, n, _comp in _faces_verticais(p):
                    cands += _pontos_da_face(meio, n, p.z0, p.z1)
        if cands:
            saida.append(Alvo("ESCADA", cands, frozenset(p.id for p in escadas), "", 3))
    return saida


# --- visibilidade -------------------------------------------------------------------------------------------------
def _segmento_no_poligono(a, b, poligono) -> bool:
    """O segmento ab toca o interior do polígono (ponta dentro ou cruza uma aresta)."""
    if pg.ponto_no_poligono(a, poligono) == pg.DENTRO or pg.ponto_no_poligono(b, poligono) == pg.DENTRO:
        return True
    n = len(poligono)
    for i in range(n):
        if pg.segmentos_se_tocam(a, b, poligono[i], poligono[(i + 1) % n]):
            return True
    return False


@functools.lru_cache(maxsize=100_000)
def _caixa_planta(contorno) -> tuple[float, float, float, float]:
    xs = [c[0] for c in contorno]
    ys = [c[1] for c in contorno]
    return min(xs), min(ys), max(xs), max(ys)


def esconde(p, ponto: Vetor, d: Vetor) -> bool:
    """O prisma `p` corta o raio ponto + t·d (t > 0) até a câmera."""
    px, py, pz = ponto
    dx, dy, dz = d
    vs = getattr(p, "vertices", ())
    if vs:                                     # malha (escada, peça inclinada): a caixa dela
        xs, ys, zs = zip(*vs)
        lo, hi = (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))
        t0, t1 = 1e-6, LONGE
        for o, di, a, b in ((px, dx, lo[0], hi[0]), (py, dy, lo[1], hi[1]), (pz, dz, lo[2], hi[2])):
            if abs(di) < 1e-12:
                if not a < o < b:
                    return False
                continue
            ta, tb = sorted(((a - o) / di, (b - o) / di))
            t0, t1 = max(t0, ta), min(t1, tb)
            if t0 > t1:
                return False
        return True
    if abs(dz) < 1e-12:
        if not p.z0 < pz < p.z1:
            return False
        ta, tb = 1e-6, LONGE
    else:
        ta, tb = sorted(((p.z0 - pz) / dz, (p.z1 - pz) / dz))
        ta, tb = max(ta, 1e-6), min(tb, LONGE)
        if ta >= tb:
            return False
    a = (px + ta * dx, py + ta * dy)
    b = (px + tb * dx, py + tb * dy)
    # rejeição pela caixa em planta (exata: os testes abaixo só dão verdadeiro dentro da caixa do contorno aumentada
    # da tolerância `pg.TOL`; otimização bit a bit igual, 28/11/2026)
    cx0, cy0, cx1, cy1 = _caixa_planta(p.contorno)
    folga = 2 * pg.TOL
    if (max(a[0], b[0]) < cx0 - folga or min(a[0], b[0]) > cx1 + folga or max(a[1], b[1]) < cy0 - folga
            or min(a[1], b[1]) > cy1 + folga):
        return False
    if math.dist(a, b) < 1e-9:
        return pg.ponto_no_poligono(a, list(p.contorno)) == pg.DENTRO
    if not _segmento_no_poligono(a, b, list(p.contorno)):
        return False
    # o raio pode passar só por um furo (abertura da laje): dentro do furo o prisma não esconde
    for furo in getattr(p, "furos", ()) or ():
        f = list(furo)
        if pg.ponto_no_poligono(a, f) == pg.DENTRO and pg.ponto_no_poligono(b, f) == pg.DENTRO:
            return False
    return True


def visivel(ponto: Vetor, d: Vetor, prismas, ignorar: frozenset = frozenset()) -> bool:
    """O ponto aparece na vista de direção `d` (do alvo para a câmera): nenhum prisma fora de `ignorar` o esconde."""
    return not any(esconde(p, ponto, d) for p in prismas if p.id not in ignorar)


# --- silhueta e arranjo dos textos --------------------------------------------------------------------------------
def _casco(pontos: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Casco convexo (cadeia monótona), anti-horário."""
    pts = sorted(set(pontos))
    if len(pts) <= 2:
        return pts

    def vet(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    baixo, cima = [], []
    for p in pts:
        while len(baixo) >= 2 and vet(baixo[-2], baixo[-1], p) <= 0:
            baixo.pop()
        baixo.append(p)
    for p in reversed(pts):
        while len(cima) >= 2 and vet(cima[-2], cima[-1], p) <= 0:
            cima.pop()
        cima.append(p)
    return baixo[:-1] + cima[:-1]


def silhueta(prismas, vista: str, elevacao: float = pv.ELEVACAO_ISOMETRICA, origem=(0.0, 0.0)) -> list:
    """Os cascos convexos projetados de cada prisma (m da figura: u − origem[0], v − origem[1])."""
    direita, cima = pv.base_da_vista(pv.direcao_da_vista(vista, elevacao))
    cascos = []
    for p in prismas:
        vs = pv.vertices_dos_prismas([p])
        pts = [(sum(q[i] * direita[i] for i in range(3)) - origem[0], sum(q[i] * cima[i] for i in range(3)) - origem[1])
               for q in vs]
        c = _casco(pts)
        if len(c) >= 3:
            cascos.append(c)
    return cascos


def _x_na_faixa(casco, y0: float, y1: float) -> tuple[float, float] | None:
    """(xmin, xmax) do casco na faixa horizontal y0 ≤ y ≤ y1 (None se não toca a faixa)."""
    xs = [x for x, y in casco if y0 <= y <= y1]
    n = len(casco)
    for i in range(n):
        (xa, ya), (xb, yb) = casco[i], casco[(i + 1) % n]
        for yc in (y0, y1):
            if (ya - yc) * (yb - yc) < 0:
                xs.append(xa + (yc - ya) * (xb - xa) / (yb - ya))
    return (min(xs), max(xs)) if xs else None


def borda_da_silhueta(cascos, y0: float, y1: float, lado: int) -> float | None:
    """A borda da silhueta na faixa: o menor x (lado −1, à esquerda) ou o maior (lado +1)."""
    valores = []
    for c in cascos:
        r = _x_na_faixa(c, y0, y1)
        if r is not None:
            valores.append(r[0] if lado < 0 else r[1])
    if not valores:
        return None
    return min(valores) if lado < 0 else max(valores)


@dataclass
class Chamada:
    """Uma chamada pronta, em m da figura: a ponta (na peça), a quebra (início do patamar) e o texto em linhas."""
    texto: list[str]
    ponta: tuple[float, float]
    quebra: tuple[float, float]
    lado: int                       # −1: texto à esquerda da quebra; +1: à direita
    caixa: tuple[float, float, float, float]    # do bloco de texto (com o patamar), m da figura


def _largura_mm(linhas: Sequence[str], altura_mm: float) -> float:
    from estructo.desenho.fonte_romans import largura_do_texto
    return max(largura_do_texto(t, altura_mm) for t in linhas)


def _linha_na_caixa(a, b, caixa, vao: float) -> bool:
    """O segmento ab passa pelo retângulo `caixa` aumentado de `vao`."""
    x0, y0, x1, y1 = caixa[0] - vao, caixa[1] - vao, caixa[2] + vao, caixa[3] + vao
    ret = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return _segmento_no_poligono(a, b, ret)


def sobreposicoes(chamadas: list) -> list[tuple[int, int, str]]:
    """Conferência «sem sobreposição» (regra 43 das lições): (i, j, tipo) de texto × texto, linha × texto e linha ×
    linha entre chamadas diferentes. Vazio = arranjo limpo."""
    saida = []
    for i, a in enumerate(chamadas):
        for j, b in enumerate(chamadas):
            if j <= i:
                continue
            if _sobrepoe(a.caixa, b.caixa, 0.0):
                saida.append((i, j, "texto × texto"))
            if _linha_na_caixa(a.ponta, a.quebra, b.caixa, 0.0) or _linha_na_caixa(b.ponta, b.quebra, a.caixa, 0.0):
                saida.append((i, j, "linha × texto"))
            if pg.segmentos_se_tocam(a.ponta, a.quebra, b.ponta, b.quebra):
                saida.append((i, j, "linha × linha"))
    return saida


def _sobrepoe(a, b, vao: float) -> bool:
    return not (a[2] + vao <= b[0] or b[2] + vao <= a[0] or a[3] + vao <= b[1] or b[3] + vao <= a[1])


@dataclass
class Figura:
    """O que a figura precisa para arranjar as chamadas em qualquer escala: os pontos escolhidos e a silhueta."""
    escolhidos: list                 # (texto, ponta (x, y) m da figura, lado)
    cascos: list
    largura: float
    altura: float


def preparar(edificio, prismas, vista: str, fachadas: dict | None = None,
             elevacao: float = pv.ELEVACAO_ISOMETRICA, lista_alvos: list[Alvo] | None = None) -> Figura:
    """Os pontos das chamadas de uma figura (vista de `prismas`), em m da figura (origem no canto inferior esquerdo
    da extensão projetada). Um ponto por alvo, o mais perto da borda da silhueta do lado em que o texto vai (linha de
    chamada curta) e, nas fachadas, perto de 60 % da altura, entre os visíveis; alvo sem ponto visível fica de fora."""
    if not prismas:
        return Figura([], [], 0.0, 0.0)
    d = pv.direcao_da_vista(vista, elevacao)
    direita, cima = pv.base_da_vista(d)
    pontos = pv.vertices_dos_prismas(prismas)
    u0, v0, u1, v1 = pv.extensao_projetada(pontos, vista, elevacao)
    uc = (u0 + u1) / 2
    alvos_ = lista_alvos if lista_alvos is not None else alvos(edificio, prismas, fachadas)
    escolhidos = []                                 # (alvo, ponta (x, y), lado)
    for alvo in sorted(alvos_, key=lambda a: a.prioridade):
        if alvo.lado and LADOS[alvo.lado][0] * d[0] + LADOS[alvo.lado][1] * d[1] <= 0.05:
            continue                                # fachada de costas para a câmera
        melhor = None
        for ponto, normal in alvo.candidatos:
            if sum(normal[i] * d[i] for i in range(3)) <= 0.05:
                continue                            # face de costas para a câmera
            u = sum(ponto[i] * direita[i] for i in range(3))
            v = sum(ponto[i] * cima[i] for i in range(3))
            if alvo.lado:
                lado = 1 if sum(LADOS[alvo.lado][i] * direita[i] for i in range(3)) > 0 else -1
            else:
                lado = 1 if u >= uc else -1
            # a ponta mais perto da borda daquele lado (linha curta) e, nas fachadas, perto de 60 % da altura
            nota = (u1 - u if lado > 0 else u - u0) + (abs((v - v0) - 0.6 * (v1 - v0)) * 0.5 if alvo.lado else 0.0)
            if melhor is not None and nota >= melhor[0]:
                continue
            if not visivel(ponto, d, prismas, alvo.prisma_ids):
                continue
            melhor = (nota, (u - u0, v - v0), lado)
        if melhor is not None:
            escolhidos.append((alvo.texto, melhor[1], melhor[2]))
    return Figura(escolhidos, silhueta(prismas, vista, elevacao, (u0, v0)), u1 - u0, v1 - v0)


def chamadas_da_figura(figura: Figura, escala: int, altura_texto_mm: float = 2.0) -> list[Chamada]:
    """As chamadas da figura na escala 1:`escala` (m da figura): por lado, de cima para baixo, o bloco de texto fora
    da silhueta na altura da ponta, descendo até não tocar o bloco de cima (vão de uma altura de letra)."""
    mm = escala / 1000.0
    h = altura_texto_mm * mm
    cascos = figura.cascos
    escolhidos = figura.escolhidos
    # arranjo: por lado, de cima para baixo; o bloco fora da silhueta na altura da ponta, sem tocar outro bloco
    saida: list[Chamada] = []
    vao = h                                         # vão de uma altura de letra entre blocos e linhas
    for lado in (-1, 1):
        do_lado = sorted((e for e in escolhidos if e[2] == lado), key=lambda e: -e[1][1])
        for texto, (px, py), _ in do_lado:
            linhas = quebrar(texto)
            larg = (_largura_mm(linhas, altura_texto_mm) + PATAMAR_E_FOLGA_MM) * mm
            alt = (len(linhas) - 1) * ENTRELINHA * h + h
            y = py
            for _tentativa in range(60):
                y_a, y_b = y - alt / 2 - vao, y + alt / 2 + vao
                borda = borda_da_silhueta(cascos, y_a, y_b, lado)
                if borda is None:
                    borda = px
                if lado < 0:
                    qx = min(borda - VAO_SILHUETA_MM * mm, px - CHAMADA_MINIMA_MM * mm)
                    caixa = (qx - larg, y - alt / 2, qx, y + alt / 2)
                else:
                    qx = max(borda + VAO_SILHUETA_MM * mm, px + CHAMADA_MINIMA_MM * mm)
                    caixa = (qx, y - alt / 2, qx + larg, y + alt / 2)
                quebra = (qx, y)
                if not any(_sobrepoe(caixa, c.caixa, vao) or _linha_na_caixa((px, py), quebra, c.caixa, vao / 2)
                           or _linha_na_caixa(c.ponta, c.quebra, caixa, vao / 2)
                           or pg.segmentos_se_tocam((px, py), quebra, c.ponta, c.quebra) for c in saida):
                    break
                y -= alt / 2 + vao                  # desce até sair do bloco de cima
            saida.append(Chamada(linhas, (px, py), (qx, y), lado, caixa))
    return saida


def anotacao(chamada: Chamada, dx: float, dy: float, altura_texto_mm: float):
    """A anotação «Chamada» do documento (linha fina sem seta, como a referência) deslocada de (dx, dy) m."""
    from estructo.modelo.elementos import DesenhoPlanta
    return DesenhoPlanta(tipo="Chamada", pontos=[(chamada.ponta[0] + dx, chamada.ponta[1] + dy),
                                                 (chamada.quebra[0] + dx, chamada.quebra[1] + dy)],
                         texto="\n".join(chamada.texto), altura_texto=altura_texto_mm, terminacao="Ponto")


def extensao(chamadas: list[Chamada], largura: float, altura: float) -> tuple[float, float, float, float]:
    """(esquerda, baixo, direita, cima): quanto os textos passam da caixa da figura (0..largura × 0..altura), m."""
    if not chamadas:
        return (0.0, 0.0, 0.0, 0.0)
    xs0 = min(min(c.caixa[0], c.ponta[0]) for c in chamadas)
    ys0 = min(c.caixa[1] for c in chamadas)
    xs1 = max(max(c.caixa[2], c.ponta[0]) for c in chamadas)
    ys1 = max(c.caixa[3] for c in chamadas)
    return (max(0.0, -xs0), max(0.0, -ys0), max(0.0, xs1 - largura), max(0.0, ys1 - altura))

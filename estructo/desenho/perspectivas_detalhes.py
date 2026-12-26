"""Detalhes ampliados das perspectivas da estrutura (G.10b3; pedido do Eng. Rodrigo de 26/11/2026 23h20 Cuiabá,
prancha 001-SCO-PE-TREL-PER-GERAL-R00 do escritório como referência). Sem Qt e sem VTK.

Na referência, uma região pequena de uma perspectiva geral (a contenção do subsolo, a rampa) é marcada por um
retângulo tracejado e aparece ampliada ao lado, sozinha (só as peças da região, cortadas na caixa dela), dentro de uma
moldura tracejada com dois cantos arredondados (o superior direito e o inferior esquerdo), ligada à região por uma
linha fina. Aqui:

- `regioes`: o que se amplia, tirado do modelo (grupos de contenções, escadas, pavimentos de reservatório), com a
  caixa 3D da região (a peça com 1 m em volta; descendo até a fundação quando a peça nasce no pé do edifício);
- `recortar_regiao`: as peças da região cortadas na caixa (em planta pelo Clipper, na vertical pelas cotas);
- `posicionar`: o lugar livre da folha para a moldura (mapa de ocupação no papel com as silhuetas, as chamadas e o
  título; a maior ampliação que cabe, o lugar mais perto da região);
- `moldura`, `retangulo`, `ligacao`: as primitivas do desenho (no nível tracejado e no das chamadas).

Hipóteses de escolha (quais peças, margem, ampliações, quantos) em D-802.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np
import pyclipper

from estructo import perspectiva as pv
from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import perspectivas_chamadas as pc
from estructo.geometria import poligonos as pg

MARGEM_REGIAO = 1.0                    # m em volta da peça (a região da referência pega a vizinhança imediata)
PE_DO_EDIFICIO = 0.5                   # m: peça que começa até aqui acima da base leva a fundação junto
TIPOS_FUNDACAO = ("Bloco", "Estaca", "Sapata", "Tubulão", "VigaAlavanca")
FATORES = (4.0, 3.0, 2.5, 2.0, 1.5)    # ampliações tentadas, da maior para a menor
MAIOR_IMAGEM_MM, MENOR_IMAGEM_MM = 150.0, 35.0     # a imagem ampliada no papel (maior lado)
FOLGA_MOLDURA_MM, FOLGA_REGIAO_MM = 4.0, 2.0       # da imagem à moldura; da peça ao retângulo da região
RAIO_MM = 6.0                          # cantos arredondados da moldura
VAO_MM = 3.0                           # vão livre em volta de tudo que já está na folha
CELULA_MM = 1.0                        # malha do mapa de ocupação no papel
AREA_MAXIMA = 0.25                     # região que já ocupa mais que isso da figura não se amplia


@dataclass
class Regiao:
    texto: str
    alvo_ids: frozenset                # os prismas da peça (a visibilidade e a escolha da figura)
    caixa: tuple                       # x0, y0, z0, x1, y1, z1 (m do modelo); 15 números na caixa livre salva
    prioridade: int = 0
    salva: bool = False                # caixa de corte salva da vista 3D (escolhida pelo engenheiro)


def _caixa(prismas) -> tuple:
    return pc._caixa(prismas)


def _grupos(prismas, distancia: float) -> list[list]:
    """Prismas agrupados por proximidade das caixas em planta (até `distancia` m)."""
    caixas = [p.caixa for p in prismas]
    pai = list(range(len(prismas)))

    def raiz(i):
        while pai[i] != i:
            pai[i] = pai[pai[i]]
            i = pai[i]
        return i
    for i, a in enumerate(caixas):
        for j in range(i + 1, len(caixas)):
            b = caixas[j]
            if a[0] - distancia <= b[3] and b[0] - distancia <= a[3] and a[1] - distancia <= b[4] and \
                    b[1] - distancia <= a[4]:
                pai[raiz(i)] = raiz(j)
    grupos: dict[int, list] = {}
    for i, p in enumerate(prismas):
        grupos.setdefault(raiz(i), []).append(p)
    return sorted(grupos.values(), key=lambda g: min(p.id for p in g))


def regioes(edificio, prismas) -> list[Regiao]:
    """As regiões candidatas a detalhe ampliado, na ordem de preferência: cada grupo de contenções (muros e cortinas
    a até 1 m um do outro), cada grupo de escadas, cada pavimento de reservatório, casa de máquinas ou barrilete
    (todas as peças dele). Caixa: a da peça com `MARGEM_REGIAO` em planta; na vertical a da peça, descendo até o fundo
    da fundação quando a peça começa no pé do edifício (a contenção com os blocos e as estacas, como a referência)."""
    if not prismas:
        return []
    estrutura = [p for p in prismas if p.tipo not in TIPOS_FUNDACAO]
    base = min(p.z0 for p in estrutura) if estrutura else min(p.z0 for p in prismas)
    fundo = min(p.z0 for p in prismas)
    saida: list[Regiao] = []

    def nova(texto, grupo, prioridade):
        x0, y0, z0, x1, y1, z1 = _caixa(grupo)
        if z0 <= base + PE_DO_EDIFICIO:
            z0 = fundo
        m = MARGEM_REGIAO
        saida.append(Regiao(texto, frozenset(p.id for p in grupo), (x0 - m, y0 - m, z0, x1 + m, y1 + m, z1),
                            prioridade))
    for g in _grupos([p for p in prismas if p.tipo in pc.TIPOS_CONTENCAO], MARGEM_REGIAO):
        nova("PAREDE DE CONTENÇÃO", g, 0)
    for g in _grupos([p for p in prismas if p.tipo == "Escada"], MARGEM_REGIAO):
        nova("ESCADA", g, 1)
    pavs = {p.id: p for p in getattr(edificio, "pavimentos", [])}
    for pid in sorted(pavs, key=lambda k: -pavs[k].cota):
        p = pavs[pid]
        if not pc.PADRAO_PAVIMENTO_CHAMADO.search(pc._sem_acento(f"{p.nome} {p.tipo}")):
            continue
        grupo = [q for q in prismas if q.pavimento_id == pid]
        if grupo:
            nova(p.nome.upper(), grupo, 2)
    return saida


def regioes_das_caixas(edificio, prismas) -> list[Regiao]:
    """As caixas de corte salvas da vista 3D marcadas «na prancha» (`Edificio.caixas_corte`), na ordem da lista:
    cada uma é uma região com as peças que ela corta. Caixa que não pega nada fica de fora."""
    from estructo.modelo.caixas_corte import recorte_da_caixa, validar_caixa
    saida = []
    for c in getattr(edificio, "caixas_corte", None) or []:
        if not c.na_prancha or validar_caixa(c):
            continue
        recorte = recorte_da_caixa(c.corte)
        pecas = recortar_regiao(prismas, recorte)
        if pecas:
            ids = frozenset(p.id.split("~r")[0] for p in pecas)
            saida.append(Regiao(c.nome.strip().upper(), ids, recorte, -1, salva=True))
    return saida


# --- recorte ------------------------------------------------------------------------------------------------------
def _clipper(pontos):
    return [(round(x * 1_000_000), round(y * 1_000_000)) for x, y in pontos]


def planta_da_caixa(caixa) -> tuple[list, float, float]:
    """(polígono em planta anti-horário, z0, z1) da caixa do recorte: 6 números (x0, y0, z0, x1, y1, z1) alinhada;
    15 números (mínimo, máximo, u, v, w) a caixa livre da vista 3D (`modelo.caixas_corte.recorte_da_caixa`). Livre
    com w vertical: o retângulo girado e as cotas exatas. Livre inclinada: a envoltória convexa dos 8 cantos em planta
    e as cotas extremas dos cantos, que contém a caixa (hipótese D-804: o detalhe mostra um pouco a mais, nunca a
    menos)."""
    if len(caixa) == 6:
        x0, y0, z0, x1, y1, z1 = caixa
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1
    if len(caixa) != 15:
        raise ValueError("recorte com 6 ou 15 números")
    lo, hi, e = caixa[0:3], caixa[3:6], (caixa[6:9], caixa[9:12], caixa[12:15])
    cantos = [tuple(i * e[0][c] + j * e[1][c] + k * e[2][c] for c in range(3))
              for k in (lo[2], hi[2]) for j in (lo[1], hi[1]) for i in (lo[0], hi[0])]
    if abs(e[2][2] - 1.0) < 1e-9:
        base = [cantos[q] for q in (0, 1, 3, 2)]
        return [(x, y) for x, y, _ in base], lo[2], hi[2]
    return _envoltoria([(x, y) for x, y, _ in cantos]), min(c[2] for c in cantos), max(c[2] for c in cantos)


def _envoltoria(pontos) -> list:
    """Envoltória convexa anti-horária (cadeia monótona de Andrew)."""
    ps = sorted(set(pontos))
    if len(ps) < 3:
        return ps

    def giro(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    baixo, cima = [], []
    for q in ps:
        while len(baixo) >= 2 and giro(baixo[-2], baixo[-1], q) <= 0:
            baixo.pop()
        baixo.append(q)
    for q in reversed(ps):
        while len(cima) >= 2 and giro(cima[-2], cima[-1], q) <= 0:
            cima.pop()
        cima.append(q)
    return baixo[:-1] + cima[:-1]


def _no_convexo(poligono, q) -> bool:
    """O ponto no polígono convexo anti-horário (borda inclusa)."""
    n = len(poligono)
    for k in range(n):
        a, b = poligono[k], poligono[(k + 1) % n]
        if (b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0]) < -1e-9:
            return False
    return True


def recortar_regiao(prismas, caixa) -> list:
    """As peças que entram na caixa 3D `caixa`, cortadas nela: em planta, a interseção do contorno (com os furos) com
    o retângulo da caixa; na vertical, as cotas limitadas à caixa. Sólido em malha (escada, objeto de volumetria)
    entra inteiro quando a caixa dele toca a região (sem corte)."""
    from estructo.geometria.encontros import _pedacos
    from estructo.geometria.solidos import _anti_horario
    planta, z0, z1 = planta_da_caixa(caixa)
    x0, y0 = min(x for x, _ in planta), min(y for _, y in planta)
    x1, y1 = max(x for x, _ in planta), max(y for _, y in planta)
    alinhada = len(caixa) == 6
    ret = _clipper(planta)
    saida = []
    for p in prismas:
        a = p.caixa
        if a[0] >= x1 or a[3] <= x0 or a[1] >= y1 or a[4] <= y0 or a[2] >= z1 or a[5] <= z0:
            continue
        if getattr(p, "vertices", ()):
            saida.append(p)
            continue
        cz0, cz1 = max(p.z0, z0), min(p.z1, z1)
        if cz1 - cz0 < 1e-6:
            continue
        if (a[0] >= x0 and a[3] <= x1 and a[1] >= y0 and a[4] <= y1) if alinhada else \
                all(_no_convexo(planta, q) for q in p.contorno):
            pedacos = [(tuple(p.contorno), tuple(p.furos))]
        else:
            cl = pyclipper.Pyclipper()
            cl.AddPath(_clipper(p.contorno), pyclipper.PT_SUBJECT, True)
            for f in p.furos:
                cl.AddPath(_clipper(f), pyclipper.PT_SUBJECT, True)
            cl.AddPath(ret, pyclipper.PT_CLIP, True)
            arvore = cl.Execute2(pyclipper.CT_INTERSECTION, pyclipper.PFT_EVENODD, pyclipper.PFT_NONZERO)
            pedacos = [(c, f) for c, f in _pedacos(arvore) if pg.area(c) - sum(pg.area(x) for x in f) > 1e-8]
            pedacos.sort(key=lambda cf: min(cf[0]))
            pedacos = [(_anti_horario(c), tuple(_anti_horario(x) for x in f)) for c, f in pedacos]
        cortado = (cz0, cz1) != (p.z0, p.z1) or len(pedacos) != 1 or pedacos[0][0] != tuple(p.contorno)
        for k, (c, f) in enumerate(pedacos, start=1):
            novo = replace(p, id=p.id if k == 1 else f"{p.id}~r{k}", contorno=tuple(c), furos=tuple(f),
                           z0=cz0, z1=cz1)
            if cortado:                 # as marcas de emenda valem para os anéis e cotas do prisma inteiro
                novo = replace(novo, emendas=frozenset(), topo_coberto=p.topo_coberto and cz1 == p.z1)
            saida.append(novo)
    return saida


def caixa_projetada(prismas, vista: str, elevacao: float = pv.ELEVACAO_ISOMETRICA,
                    origem=(0.0, 0.0)) -> tuple[float, float, float, float]:
    """(x0, y0, x1, y1) da projeção dos prismas na vista, em m da figura (u − origem[0], v − origem[1])."""
    u0, v0, u1, v1 = pv.extensao_projetada(pv.vertices_dos_prismas(prismas), vista, elevacao)
    return u0 - origem[0], v0 - origem[1], u1 - origem[0], v1 - origem[1]


def pontos_de_visibilidade(prismas) -> list:
    """Pontos na superfície da peça (centro do topo e meio das faces) para saber em que vista ela aparece."""
    saida = []
    for p in prismas:
        if getattr(p, "vertices", ()):
            saida += pc._pontos_da_malha(p, area_minima=0.05)
            continue
        cx, cy = pg.centroide(list(p.contorno))
        saida.append(((cx, cy, p.z1 + pc.FOLGA_FACE), (0.0, 0.0, 1.0)))
        for meio, n, _comp in pc._faces_verticais(p):
            saida += pc._pontos_da_face(meio, n, p.z0, p.z1)
    return saida


def pontos_visiveis(pontos, vista: str, prismas, ignorar: frozenset,
                    elevacao: float = pv.ELEVACAO_ISOMETRICA) -> int:
    d = pv.direcao_da_vista(vista, elevacao)
    return sum(1 for ponto, n in pontos
               if sum(n[i] * d[i] for i in range(3)) > 0.05 and pc.visivel(ponto, d, prismas, ignorar))


# --- lugar na folha -----------------------------------------------------------------------------------------------
LIMITE_CANDIDATOS = 20000     # lugares livres testados para a linha de ligação, do mais perto ao mais longe


class Ocupacao:
    """Mapa do que já está no papel (células de `CELULA_MM`), em m do documento: retângulo (x0, y0)–(x1, y1)."""

    def __init__(self, x0: float, y0: float, x1: float, y1: float, escala: int):
        from PIL import Image, ImageDraw
        self.x0, self.y0, self.m = x0, y0, escala / 1000.0 * CELULA_MM       # m do documento por célula
        self.nx = max(1, math.floor((x1 - x0) / self.m))
        self.ny = max(1, math.floor((y1 - y0) / self.m))
        self._img = Image.new("1", (self.nx, self.ny), 0)
        self._draw = ImageDraw.Draw(self._img)

    def _px(self, x: float, y: float) -> tuple[float, float]:
        return (x - self.x0) / self.m, (y - self.y0) / self.m

    def poligono(self, pontos) -> None:
        if len(pontos) >= 3:
            self._draw.polygon([self._px(*p) for p in pontos], fill=1, outline=1)

    def retangulo(self, c) -> None:
        self.poligono([(c[0], c[1]), (c[2], c[1]), (c[2], c[3]), (c[0], c[3])])

    def linha(self, a, b) -> None:
        self._draw.line([self._px(*a), self._px(*b)], fill=1, width=1)

    def bloquear_fora(self, livres) -> None:
        """Ocupa as células que não estão em nenhum dos retângulos `livres` (m do documento)."""
        a = np.array(self._img, dtype=bool)
        dentro = np.zeros_like(a)
        for c in livres:
            i0, j0 = self._px(c[0], c[1])
            i1, j1 = self._px(c[2], c[3])
            i0, j0 = max(0, math.ceil(i0 - 1e-9)), max(0, math.ceil(j0 - 1e-9))
            i1, j1 = min(self.nx, math.floor(i1 + 1e-9)), min(self.ny, math.floor(j1 + 1e-9))
            if i1 > i0 and j1 > j0:
                dentro[j0:j1, i0:i1] = True
        from PIL import Image, ImageDraw
        self._img = Image.fromarray(a | ~dentro)
        self._draw = ImageDraw.Draw(self._img)

    def cruza(self, a, b) -> bool:
        """A linha a–b passa por alguma célula ocupada (sem o vão)? Amostrada a cada meia célula."""
        if not hasattr(self, "_cru") or self._cru[0] is not self._img:
            self._cru = (self._img, np.array(self._img, dtype=bool))
        cru = self._cru[1]
        (xa, ya), (xb, yb) = self._px(*a), self._px(*b)
        n = max(2, math.ceil(2 * math.hypot(xb - xa, yb - ya)) + 1)
        xs = np.floor(np.linspace(xa, xb, n)).astype(int)
        ys = np.floor(np.linspace(ya, yb, n)).astype(int)
        ok = (xs >= 0) & (xs < self.nx) & (ys >= 0) & (ys < self.ny)
        return bool(cru[ys[ok], xs[ok]].any())

    def matriz(self, vao_mm: float = VAO_MM) -> np.ndarray:
        from scipy import ndimage
        a = np.array(self._img, dtype=bool)
        k = math.ceil(vao_mm / CELULA_MM)
        if k > 0 and a.any():
            a = ndimage.binary_dilation(a, iterations=k)
        return a

    def livre(self, caixa) -> bool:
        a = self.matriz()
        i0, j0 = self._px(caixa[0], caixa[1])
        i1, j1 = self._px(caixa[2], caixa[3])
        i0, j0, i1, j1 = math.floor(i0), math.floor(j0), math.ceil(i1), math.ceil(j1)
        if i0 < 0 or j0 < 0 or i1 > self.nx or j1 > self.ny:
            return False
        return not a[j0:j1, i0:i1].any()


def posicionar(ocupacao: Ocupacao, largura: float, altura: float, alvo: tuple[float, float], aceita=None):
    """O canto inferior esquerdo (m do documento) do retângulo largura × altura livre no mapa mais perto de `alvo`
    (centro do retângulo ao ponto); None se não cabe. `aceita(lugar)`: filtro dos lugares, do mais perto ao mais
    longe (até `LIMITE_CANDIDATOS`)."""
    a = ocupacao.matriz()
    w = math.ceil(largura / ocupacao.m)
    h = math.ceil(altura / ocupacao.m)
    if w > ocupacao.nx or h > ocupacao.ny:
        return None
    s = np.zeros((ocupacao.ny + 1, ocupacao.nx + 1), dtype=np.int64)
    s[1:, 1:] = a.astype(np.int64).cumsum(0).cumsum(1)
    soma = s[h:, w:] - s[:-h, w:] - s[h:, :-w] + s[:-h, :-w]          # (ny−h+1) × (nx−w+1)
    livres = np.argwhere(soma == 0)
    if not len(livres):
        return None
    ax, ay = ocupacao._px(*alvo)
    cx = livres[:, 1] + w / 2
    cy = livres[:, 0] + h / 2
    d2 = (cx - ax) ** 2 + (cy - ay) ** 2
    if aceita is None:
        j, i = livres[int(np.argmin(d2))]
        return ocupacao.x0 + i * ocupacao.m, ocupacao.y0 + j * ocupacao.m
    for k in np.argsort(d2, kind="stable")[:LIMITE_CANDIDATOS]:
        j, i = livres[k]
        lugar = (ocupacao.x0 + i * ocupacao.m, ocupacao.y0 + j * ocupacao.m)
        if aceita(lugar):
            return lugar
    return None


# --- desenho ------------------------------------------------------------------------------------------------------
def retangulo(caixa) -> dt.Primitiva:
    x0, y0, x1, y1 = caixa
    return dt.Primitiva("Polilinha", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], fechada=True)


def moldura(caixa, raio: float) -> list[dt.Primitiva]:
    """A moldura da referência: retângulo com o canto superior direito e o inferior esquerdo arredondados (`raio`),
    em duas polilinhas e dois arcos (o tracejado corre inteiro em cada trecho)."""
    x0, y0, x1, y1 = caixa
    r = min(raio, (x1 - x0) / 2, (y1 - y0) / 2)
    return [
        dt.Primitiva("Polilinha", [(x0, y0 + r), (x0, y1), (x1 - r, y1)]),           # esquerdo e topo
        dt.Primitiva("Arco", [(x1 - r, y1 - r)], raio=r, inicio=0.0, varredura=math.pi / 2),
        dt.Primitiva("Polilinha", [(x1, y1 - r), (x1, y0), (x0 + r, y0)]),           # direito e base
        dt.Primitiva("Arco", [(x0 + r, y0 + r)], raio=r, inicio=math.pi, varredura=math.pi / 2),
    ]


def _mais_perto(c, p) -> tuple[float, float]:
    return min(max(p[0], c[0]), c[2]), min(max(p[1], c[1]), c[3])


def ligacao(regiao, quadro) -> dt.Primitiva:
    """A linha fina da moldura à região: do canto do retângulo da região mais perto da moldura até o ponto da moldura
    mais perto dele (na referência, a linha sai da moldura e chega ao retângulo da região)."""
    cantos = [(regiao[0], regiao[1]), (regiao[2], regiao[1]), (regiao[2], regiao[3]), (regiao[0], regiao[3])]
    canto = min(cantos, key=lambda c: math.dist(c, _mais_perto(quadro, c)))
    return dt.Primitiva("Linha", [_mais_perto(quadro, canto), canto])


@dataclass
class Detalhe:
    """Um detalhe pronto, em m do documento: a região na figura geral, a imagem ampliada e a moldura."""
    texto: str
    figura: int                     # índice da figura geral que leva o retângulo da região
    regiao: tuple                   # retângulo da região (x0, y0, x1, y1)
    imagem: tuple                   # caixa da imagem ampliada
    quadro: tuple                   # a moldura
    fator: float                    # ampliação (a escala do detalhe = escala geral / fator)
    recorte: tuple                  # a caixa 3D da região (m do modelo)


def ampliar(regiao: Regiao, prismas, vista: str, origem_figura, escala: int, ocupacao: Ocupacao,
            elevacao: float = pv.ELEVACAO_ISOMETRICA, obstaculos: Ocupacao | None = None) -> Detalhe | None:
    """O detalhe da região na figura de `vista` (origem da figura em m do documento: (ix − u0, iy − v0)): a maior
    ampliação de `FATORES` cuja moldura acha lugar livre (imagem entre `MENOR_IMAGEM_MM` e `MAIOR_IMAGEM_MM`); o lugar
    mais perto da região. None se a região não tem peças ou não cabe. Marca a moldura e a ligação na ocupação.
    `obstaculos`: o que a linha de ligação não pode cruzar (as outras figuras e molduras)."""
    pecas = recortar_regiao(prismas, regiao.caixa)
    if not pecas:
        return None
    mm = escala / 1000.0
    u0, v0, u1, v1 = caixa_projetada(pecas, vista, elevacao)
    f = FOLGA_REGIAO_MM * mm
    reg = (u0 + origem_figura[0] - f, v0 + origem_figura[1] - f, u1 + origem_figura[0] + f,
           v1 + origem_figura[1] + f)
    centro = ((reg[0] + reg[2]) / 2, (reg[1] + reg[3]) / 2)
    maior = max(u1 - u0, v1 - v0) / mm                # mm de papel na escala geral
    folga = FOLGA_MOLDURA_MM * mm
    for fator in FATORES:
        if maior * fator > MAIOR_IMAGEM_MM:
            continue
        if maior * fator < MENOR_IMAGEM_MM and fator != FATORES[0]:
            break
        w, h = (u1 - u0) * fator, (v1 - v0) * fator
        def aceita(p, w=w, h=h):
            q = (p[0], p[1], p[0] + w + 2 * folga, p[1] + h + 2 * folga)
            return not obstaculos.cruza(*ligacao(reg, q).pontos)
        lugar = posicionar(ocupacao, w + 2 * folga, h + 2 * folga, centro,
                           aceita if obstaculos is not None else None)
        if lugar is None:
            continue
        quadro = (lugar[0], lugar[1], lugar[0] + w + 2 * folga, lugar[1] + h + 2 * folga)
        imagem = (quadro[0] + folga, quadro[1] + folga, quadro[2] - folga, quadro[3] - folga)
        ocupacao.retangulo(quadro)
        lig = ligacao(reg, quadro)
        ocupacao.linha(*lig.pontos)
        return Detalhe(regiao.texto, -1, reg, imagem, quadro, fator, tuple(regiao.caixa))
    return None

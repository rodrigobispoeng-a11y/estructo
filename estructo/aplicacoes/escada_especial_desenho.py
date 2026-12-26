"""K.9d3b: documento de desenho das escadas especiais (helicoidal, em L, em U, em balanço e com viga central), no padrão das
escadas do modelo (`escada_desenho`, rotina de escadas do escritório). Sem Qt.

- planta com os degraus, a subida, as cotas e as marcas dos cortes;
- um corte ao longo de cada lance (A-A, B-B; na helicoidal, desenvolvido no eixo) com as barras no lugar e, acima e abaixo dele,
  cada barra desenhada fora com as medidas e a chamada; ao lado, a seção transversal do lance e o estribo;
- o patamar em duas plantas, a armadura de baixo e a de cima, com a faixa de cada posição;
- escadas com viga: o corte ao longo da viga, a seção no meio de um degrau e a seção do degrau.
"""
from __future__ import annotations

import math
from dataclasses import asdict, replace

from estructo.aplicacoes import escada_desenho as ed
from estructo.aplicacoes import escada_especial_armacao as ea
from estructo.aplicacoes import escada_plissada_desenho as epd
from estructo.aplicacoes import sapata_desenho as sd
from estructo.desenho import documento as dd
from estructo.desenho.ferro_desenho import FORMATO_ESCRITORIO
from estructo.desenho.fonte_romans import largura_do_texto
from estructo.escadas_especiais import analise as an

ESCALA = 25
NOMES = {"Helicoidal": "ESCADA HELICOIDAL", "Em L": "ESCADA EM L", "Em U": "ESCADA EM U", "Balanço": "ESCADA EM BALANÇO",
         "Viga central": "ESCADA COM VIGA CENTRAL"}
TOCO = 0.45                      # m, o pedaço de lance desenhado nas plantas do patamar


class _Folha(ed._Desenho):
    """As ferramentas de desenho da escada lisa (faixas, barras fora, pontos), sem o lance dela."""

    def __init__(self, arm: ea.Armacao, escala: int):
        self.arm, self.e = arm, arm.escada
        self.f = sd._Folha(escala)
        self.t = self.f.t

    def forma(self, tipo, pts, fechada=False, nivel=ed.N_FORMA, raio=0.0):
        self.f.prim(nivel, tipo, pts, fechada=fechada, raio=raio)

    def barra(self, b, pts, fechada=False):
        with self.f.no_conjunto(f"N{b.marca}"):
            self.f.prim(ed.N_FERRO, "Polilinha" if len(pts) > 2 else "Linha", pts, fechada=fechada)

    def cortadas(self, b, pontos):
        with self.f.no_conjunto(f"N{b.marca}"):
            for x, z in pontos:
                self._ponto(x, z, b.bitola)

    def titulo(self, texto, x, y):
        self.f.texto(ed.N_VISTAS, texto, (x, y), altura_mm=ed.TITULO_MM, alinhar="esquerda")

    def rotulo(self, b, texto, centro, angulo=0.0):
        with self.f.no_conjunto(f"N{b.marca}"):
            self.f.texto(ed.N_COTA, texto, centro, angulo=angulo)

    def largura(self, texto, mm=ed.TEXTO_MM):
        return largura_do_texto(texto, mm) * self.f.mm

    def montar(self, desenhar, x, y_topo) -> tuple:
        """O que `desenhar()` faz na origem vai para o canto de cima à esquerda (x, y_topo); devolve a caixa."""
        n0 = len(self.f.objetos)
        self.ocupacao_desde(n0)
        desenhar()
        novos = self.f.objetos[n0:]
        cx = self.f.caixa(novos)
        sd._mover_croqui(novos, x - cx[0], y_topo - cx[3])
        return self.f.caixa(novos)

    def marca_de_corte(self, letra, p, dir_, olhar):
        """Traço da linha de corte para fora em `dir_` a partir de `p`, com o sentido do olhar e a letra."""
        t = self.t
        if self.arm.direita:                               # o corte é visto do mesmo lado do lance; a planta inverte depois
            olhar = (-olhar[0], -olhar[1])
        q = (p[0] + 1.8 * t * dir_[0], p[1] + 1.8 * t * dir_[1])
        self.forma("Linha", [p, q], nivel=ed.N_CORTE)
        self.forma("Linha", [q, (q[0] + 0.9 * t * olhar[0], q[1] + 0.9 * t * olhar[1])], nivel=ed.N_CORTE)
        m = (q[0] + 1.2 * t * dir_[0], q[1] + 1.2 * t * dir_[1])
        self.f.texto(ed.N_CORTE, letra, m, altura_mm=ed.TITULO_MM)


# --------------------------------------------------------------------------------------------------------------- planta
def _seta(d, p, dir_, perna):
    a = math.radians(30)
    for sg in (1, -1):
        c, s = math.cos(math.pi + sg * a), math.sin(math.pi + sg * a)
        d.forma("Linha", [p, (p[0] + perna * (dir_[0] * c - dir_[1] * s), p[1] + perna * (dir_[0] * s + dir_[1] * c))])


def _lance_na_planta(d, origem, dir_, n, ini_sobe=True, largura=0.0):
    """Contorno, degraus e a linha de subida de um lance reto que sai de `origem` (no eixo) no sentido `dir_`."""
    e, t = d.e, d.t
    n -= e.degrau_no_patamar                               # o último piso é o patamar ou a chegada
    L, b, esq = n * e.piso, largura or e.largura, (-dir_[1], dir_[0])

    def pt(s, y):
        return (origem[0] + s * dir_[0] + y * esq[0], origem[1] + s * dir_[1] + y * esq[1])
    y1 = b / 2
    d.forma("Polilinha", [pt(0, -y1), pt(L, -y1), pt(L, y1), pt(0, y1)], True)
    for k in range(1, n):
        d.forma("Linha", [pt(k * e.piso, -y1), pt(k * e.piso, y1)])
    ini = 0.0
    if ini_sobe:                                           # «SOBE» no primeiro degrau, escrito ao longo do piso
        w = max(e.piso, 1.6 * t)
        ini = e.piso * math.ceil(w / e.piso - 1e-9)
        ang = ed._legivel(math.atan2(esq[1], esq[0]))
        d.f.texto(ed.N_INDICACAO, "SOBE", pt(ini / 2, 0.0), angulo=ang)
    d.forma("Linha", [pt(ini, 0), pt(L, 0)])
    _seta(d, pt(L, 0), dir_, min(b / 5, 0.8 * e.piso))
    return pt


def _planta_reta(d) -> None:
    e, t, f = d.e, d.t, d.f
    b, b2 = e.largura, e.b2
    L1, L2 = e.planta_1, e.planta_2
    _lance_na_planta(d, (0.0, 0.0), (1.0, 0.0), e.degraus)
    f.cota((0.0, -b / 2), (L1, -b / 2), (0.0, -1.0), 2.5 * t, L1)
    f.cota((0.0, -b / 2), (0.0, b / 2), (-1.0, 0.0), 2.5 * t, b)
    d.marca_de_corte("A", (-5.0 * t, 0.0), (-1.0, 0.0), (0.0, 1.0))
    if e.tipo in an.COM_VIGA:
        return
    pat = e.patamar_x
    if e.tipo == "Em L":
        d.forma("Polilinha", [(L1, -b / 2), (L1 + b2, -b / 2), (L1 + b2, b / 2), (L1, b / 2)], True)
        _lance_na_planta(d, (L1 + b2 / 2, b / 2), (0.0, 1.0), e.degraus_2, False, b2)
        f.cota((L1 + b2, b / 2), (L1 + b2, b / 2 + L2), (1.0, 0.0), 2.5 * t, L2)
        f.cota((L1 + b2, -b / 2), (L1 + b2, b / 2), (1.0, 0.0), 2.5 * t, b)
        f.cota((L1, -b / 2), (L1 + b2, -b / 2), (0.0, -1.0), 2.5 * t, b2)
        d.marca_de_corte("A", (L1 + b2 + 5.0 * t, 0.0), (1.0, 0.0), (0.0, 1.0))
        d.marca_de_corte("B", (L1 + b2 / 2, -b / 2 - 5.0 * t), (0.0, -1.0), (-1.0, 0.0))
        d.marca_de_corte("B", (L1 + b2 / 2, b / 2 + L2 + 1.0 * t), (0.0, 1.0), (-1.0, 0.0))
        return
    y2 = b / 2 + e.vao_central
    larg = e.patamar_y
    d.forma("Polilinha", [(L1, -b / 2), (L1 + pat, -b / 2), (L1 + pat, y2 + b2), (L1, y2 + b2)], True)
    _lance_na_planta(d, (L1, y2 + b2 / 2), (-1.0, 0.0), e.degraus_2, False, b2)
    f.cota((L1 - L2, y2 + b2), (L1, y2 + b2), (0.0, 1.0), 2.5 * t, L2)
    f.cota((L1, -b / 2), (L1 + pat, -b / 2), (0.0, -1.0), 2.5 * t, pat)
    f.cota((L1 + pat, -b / 2), (L1 + pat, y2 + b2), (1.0, 0.0), 2.5 * t, larg)
    if e.vao_central > 1e-6:
        x = min(0.0, L1 - L2)
        f.cota((x, b / 2), (x, y2), (-1.0, 0.0), 2.5 * t, e.vao_central)
    f.cota((min(0.0, L1 - L2), y2), (min(0.0, L1 - L2), y2 + b2), (-1.0, 0.0), 2.5 * t, b2)
    d.marca_de_corte("A", (L1 + pat + 5.0 * t, 0.0), (1.0, 0.0), (0.0, 1.0))
    d.marca_de_corte("B", (L1 + pat + 5.0 * t, y2 + b2 / 2), (1.0, 0.0), (0.0, -1.0))
    d.marca_de_corte("B", (min(0.0, L1 - L2) - 5.0 * t, y2 + b2 / 2), (-1.0, 0.0), (0.0, -1.0))


def _nomes_das_pecas(d, pecas) -> None:
    """Os nomes dos lances e do patamar na planta, fora das linhas de subida: nos lances, na metade de fora do degrau do meio."""
    e = d.e
    b, b2, L1 = e.largura, e.b2, e.planta_1
    s1, s2 = (((k.degraus - 1) // 2 + 0.5) * e.piso for k in (e, replace(e, degraus=e.degraus_2)))
    if e.tipo == "Em L":
        onde = ((s1, -b / 4, math.pi / 2), (L1 + 3 * b2 / 4, b / 2 + s2, 0.0), (L1 + b2 / 2, 0.0, 0.0))
    else:
        y2 = b / 2 + e.vao_central
        onde = ((s1, -b / 4, math.pi / 2), (L1 - s2, y2 + 3 * b2 / 4, math.pi / 2), (L1 + e.patamar_x / 2, (y2 + b2 - b / 2) / 2, 0.0))
    for nome, (x, y, ang) in zip(pecas, onde):
        d.f.texto(ed.N_INDICACAO, nome, (x, y), angulo=ang)


def _planta_com_viga(d) -> None:
    e, t, f = d.e, d.t, d.f
    L, y0 = e.degraus * e.piso, e.viga_b / 2
    ya, yb = (-e.largura / 2, e.largura / 2) if e.tipo == "Viga central" else (-y0 - e.largura, y0)
    d.forma("Polilinha", [(0.0, ya), (L, ya), (L, yb), (0.0, yb)], True)
    for k in range(1, e.degraus):
        d.forma("Linha", [(k * e.piso, ya), (k * e.piso, yb)])
    for y in {-y0, y0} - {ya, yb}:                         # a viga embaixo dos degraus
        d.forma("Linha", [(0.0, y), (L, y)], nivel=ed.N_PROJECAO)
    ys = (ya - y0) / 2                                     # a subida no meio do balanço da direita
    f.texto(ed.N_INDICACAO, "SOBE", (e.piso / 2, ys), angulo=math.pi / 2)
    d.forma("Linha", [(e.piso, ys), (L, ys)])
    _seta(d, (L, ys), (1.0, 0.0), 0.8 * e.piso)
    f.cota((0.0, ya), (L, ya), (0.0, -1.0), 2.5 * t, L)
    f.cota((L, ya), (L, -y0), (1.0, 0.0), 2.5 * t, -y0 - ya)
    f.cota((L, -y0), (L, y0), (1.0, 0.0), 2.5 * t, e.viga_b)
    if yb > y0:
        f.cota((L, y0), (L, yb), (1.0, 0.0), 2.5 * t, yb - y0)
    d.marca_de_corte("A", (-1.0 * t, 0.0), (-1.0, 0.0), (0.0, 1.0))
    d.marca_de_corte("A", (L + 5.0 * t, 0.0), (1.0, 0.0), (0.0, 1.0))
    x = (e.degraus // 2 + 0.5) * e.piso
    d.marca_de_corte("B", (x, yb + 1.0 * t), (0.0, 1.0), (1.0, 0.0))
    d.marca_de_corte("B", (x, ya - 5.0 * t), (0.0, -1.0), (1.0, 0.0))


def _arco(r, a0, a1, R):
    n = max(2, math.ceil(abs(a1 - a0) / math.radians(3)))
    return [(r * math.sin(a0 + (a1 - a0) * i / n), R - r * math.cos(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


def _planta_helicoidal(d) -> None:
    e, t, f = d.e, d.t, d.f
    R, b = e.raio, e.largura
    ang = e.degraus * e.piso / R
    ri, re = R - b / 2, R + b / 2

    def pt(fi, r):
        return (r * math.sin(fi), R - r * math.cos(fi))
    d.forma("Polilinha", _arco(re, 0, ang, R) + _arco(ri, ang, 0, R), True)
    for k in range(1, e.degraus):
        fi = ang * k / e.degraus
        d.forma("Linha", [pt(fi, ri), pt(fi, re)])
    dfi = ang / e.degraus
    f.texto(ed.N_INDICACAO, "SOBE", pt(dfi / 2, R), angulo=ed._legivel(dfi / 2 + math.pi / 2))
    d.forma("Polilinha", _arco(R, dfi, ang, R))
    _seta(d, pt(ang, R), (math.cos(ang), math.sin(ang)), min(b / 5, 0.8 * e.piso))
    C = (0.0, R)
    c = 0.8 * t
    for a, q in (((C[0] - c, C[1]), (C[0] + c, C[1])), ((C[0], C[1] - c), (C[0], C[1] + c))):
        d.forma("Linha", [a, q], nivel=ed.N_CORTE)
    f.cota(pt(0, re), pt(0, ri), (-1.0, 0.0), 2.5 * t, b)
    # os raios das duas bordas, em linhas de chamada do centro até a borda, no meio do ângulo e fora dos degraus
    for r, nome, fi in ((ri, "INTERNO", ang * 0.35), (re, "EXTERNO", ang * 0.65)):
        texto = f"R {nome} = {sd.texto_cm(r)}"
        ini, fim = pt(fi, 1.0 * t), pt(fi, r)
        d.forma("Linha", [ini, fim], nivel=ed.N_COTA)
        dir_ = (math.sin(fi), -math.cos(fi))
        for rr in _ponta_de_seta(d, fim, dir_):
            d.forma("Linha", list(rr), nivel=ed.N_COTA)
        w = d.largura(texto)
        meio = pt(fi, min(max(ri * 0.5, w / 2 + 1.5 * t), max(ri - w / 2 - 0.5 * t, w / 2)))
        a_, lado = ed._legivel(math.atan2(dir_[1], dir_[0])), -t if d.arm.direita else t
        f.texto(ed.N_COTA, texto, (meio[0] - math.sin(a_) * lado, meio[1] + math.cos(a_) * lado), angulo=a_)
    # fora do arco: o desenvolvimento e o giro
    d.marca_de_corte("A", pt(-5.0 * t / R, R), (-1.0, 0.0), (0.0, 1.0))
    dir_ = (math.cos(ang), math.sin(ang))
    q = pt(ang, R)
    d.marca_de_corte("A", (q[0] + 1.0 * t * dir_[0], q[1] + 1.0 * t * dir_[1]), dir_, (-dir_[1], dir_[0]))
    giro = f"GIRO = {math.degrees(ang):.1f}".replace(".", ",") + "°"
    f.texto(ed.N_COTA, giro, (-1.8 * t, R), alinhar="direita")


def _armadura_helicoidal(d, face, ox) -> None:
    """As barras ao longo do lance de uma `face`, em planta, no formato real: em arco no lance e retas dentro dos apoios. Da malha, o
    ferro médio (no eixo, R); as que não correm inteiras, uma de cada ponta; as avulsas das bordas, todas."""
    e, t, f, arm = d.e, d.t, d.f, d.arm
    R, b = e.raio, e.largura
    L = e.degraus * e.piso
    ang = L / R

    def pt(s, r):
        """`s`: m no eixo; fora do lance a barra segue reta, na tangente da ponta."""
        fi = min(max(s, 0.0), L) / R
        fora = s - fi * R
        return (ox + r * math.sin(fi) + fora * math.cos(fi), R - r * math.cos(fi) + fora * math.sin(fi))
    d.forma("Polilinha", [(x + ox, y) for x, y in _arco(R + b / 2, 0, ang, R) + _arco(R - b / 2, ang, 0, R)], True)
    ap = arm.apoio, arm.apoio_topo or arm.apoio
    for s0, sinal, a in ((0.0, -1, ap[0]), (L, 1, ap[1])):
        s1 = s0 + sinal * (TOCO if a.laje else max(a.largura - a.dentro, 0.0))
        ri, re = R - b / 2, R + b / 2
        for r in (ri, re):
            d.forma("Linha", [pt(s0, r), pt(s1, r)])
        if a.laje:
            _interrupcao(d, pt(s1, ri), pt(s1, re))
        else:
            d.forma("Linha", [pt(s1, ri), pt(s1, re)])
            if a.dentro:                                   # a face de dentro é reta: cada borda a encontra num ângulo
                d.forma("Linha", [pt(s0 - sinal * R * math.asin(min(a.dentro / r, 1.0)), r) for r in (ri, re)])
    usados = 0
    for x in arm.da_vista("Lance"):
        if x.face != face or x.direcao != 1:
            continue
        ss = [p[0] for p in x.pontos]
        s0, s1 = min(ss), max(ss)
        malha = bool(x.espacamento)
        raios = [R - v for v in x.posicoes]
        if malha:                                          # a primeira no eixo; as outras, numa posição delas perto de b/4
            raios = [R if not usados else min(raios, key=lambda r: abs(r - (R - b / 4)))]
            usados += 1
        meio = (max(s0, 0.0) + min(s1, L)) / 2 + (0.18 * L if malha else 0.0)
        for r in raios:
            n = max(2, math.ceil((min(s1, L) - max(s0, 0.0)) / R / math.radians(3)))
            arco = [max(s0, 0.0) + (min(s1, L) - max(s0, 0.0)) * i / n for i in range(n + 1)]
            d.barra(x, [pt(s, r) for s in ([s0] if s0 < 0 else []) + arco + ([s1] if s1 > L else [])])
            fi = meio / R
            texto = f"N{x.marca} (FERRO MÉDIO)" if malha and r == R else f"N{x.marca}"
            d.rotulo(x, texto, pt(meio, r + 0.9 * t), ed._legivel(fi))               # por fora do arco: a curva se afasta do texto
        if malha:
            na = max(s0, 0.0) + (0.25 if s0 <= 0 else 0.6) * (min(s1, L) - max(s0, 0.0))
            p, q = pt(na, R - x.posicoes[0]), pt(na, R - x.posicoes[-1])
            a_ = ed._legivel(math.atan2(q[1] - p[1], q[0] - p[0]))
            v, lado = (math.cos(a_ + math.pi / 4), math.sin(a_ + math.pi / 4)), -0.9 * t if arm.direita else 0.9 * t
            d.forma("Linha", [p, q], nivel=ed.N_COTA)
            for z in (p, q):
                d.forma("Linha", [(z[0] - 0.4 * t * v[0], z[1] - 0.4 * t * v[1]), (z[0] + 0.4 * t * v[0], z[1] + 0.4 * t * v[1])],
                        nivel=ed.N_COTA)
            m = pt(na, R + b / 4)                          # entre o ferro médio e a borda de fora
            d.rotulo(x, f"{len(x.posicoes)} N{x.marca} C/{100 * x.espacamento:g}", (m[0] - math.sin(a_) * lado, m[1] + math.cos(a_) * lado), a_)
    # o raio do ferro médio, do centro até ele
    fi = 0.5 * ang
    ini, fim, dir_ = (ox, R), pt(fi * R, R), (math.sin(fi), -math.cos(fi))
    d.forma("Linha", [ini, fim], nivel=ed.N_COTA)
    for rr in _ponta_de_seta(d, fim, dir_):
        d.forma("Linha", list(rr), nivel=ed.N_COTA)
    texto = f"R MÉDIO = {sd.texto_cm(R)}"
    w = d.largura(texto)
    q = max((R - b / 2) / 2, w / 2 + 1.5 * t)
    a_, lado = ed._legivel(math.atan2(dir_[1], dir_[0])), -t if arm.direita else t
    f.texto(ed.N_COTA, texto, (ini[0] + q * dir_[0] - math.sin(a_) * lado, ini[1] + q * dir_[1] + math.cos(a_) * lado), angulo=a_)


def _ponta_de_seta(d, p, u):
    from estructo.desenho.ferro_desenho import seta_aberta
    return seta_aberta(p, u, d.f.mm)


# ------------------------------------------------------------------------------------------------- cortes dos lances
def _espelhar(d, n0: int) -> None:
    """K.9d5: a planta desenhada desde `n0` com o giro para a direita: y troca de sinal, os textos continuam legíveis."""
    from estructo.desenho.fonte_romans import largura_do_texto as largura
    mm = d.f.mm
    for o in d.f.objetos[n0:]:
        if o.primitiva is not None:
            o.primitiva.pontos = [(x, -y) for x, y in o.primitiva.pontos]
            continue
        a = o.anotacao
        if a.tipo != "Texto":
            a.pontos = sd._cota_legivel([(x, -y) for x, y in a.pontos])
            continue
        (x, y), w, h = a.pontos[0], largura(a.texto, a.altura_texto) * mm / 2, a.altura_texto * mm / 2
        c, s = math.cos(a.angulo), math.sin(a.angulo)
        meio = (x + c * w - s * h, -(y + s * w + c * h))
        a.angulo = ed._legivel(-a.angulo)
        c, s = math.cos(a.angulo), math.sin(a.angulo)
        a.pontos = [(meio[0] - c * w + s * h, meio[1] - s * w - c * h)]


def _forma_com_apoios(d, polis, apoios) -> None:
    for pol in _uniao([*polis, *apoios]):
        d.forma("Polilinha", pol, True)


def _uniao(polis):
    """O contorno da união, com todos os polígonos no mesmo sentido (com sentidos opostos a parte comum se anula)."""
    import pyclipper
    k, pc = 1e6, pyclipper.Pyclipper()
    for pol in polis:
        cam = [(round(x * k), round(z * k)) for x, z in pol]
        if abs(pyclipper.Area(cam)) > 1.0:
            pc.AddPath(cam if pyclipper.Orientation(cam) else cam[::-1], pyclipper.PT_SUBJECT, True)
    return [[(x / k, z / k) for x, z in pol]
            for pol in pc.Execute(pyclipper.CT_UNION, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)]


def _cotas_do_corte(d, x_esq, H, apoios, meio=0.0, sem_largura=(), sem_altura=()) -> None:
    """O desnível à esquerda de tudo e as medidas de cada apoio, para fora de `meio`. `sem_largura` e `sem_altura`: os
    índices dos apoios que o corte mostra interrompidos."""
    f, t = d.f, d.t
    f.cota((x_esq, 0.0), (x_esq, H), (-1.0, 0.0), 6.0 * t, H)
    for i, a in enumerate(apoios):
        (xa, z0), (xb, _z), (_x, z1), _p = a
        if i not in sem_largura:
            f.cota((xa, z0), (xb, z0), (0.0, -1.0), 2.5 * t, xb - xa)
        if i in sem_altura:
            continue
        if xa < meio:
            f.cota((xa, z0), (xa, z1), (-1.0, 0.0), 2.5 * t, z1 - z0)
        else:
            f.cota((xb, z0), (xb, z1), (1.0, 0.0), 2.5 * t, z1 - z0)


def _apoio(s_face, sinal, piso, ap):
    x = sorted((s_face - sinal * ap.dentro, s_face + sinal * (ap.largura - ap.dentro)))
    piso -= ap.rebaixo
    return [(x[0], piso - ap.altura), (x[1], piso - ap.altura), (x[1], piso), (x[0], piso)]


def _uma_por_forma(barras):
    vistas, saida = set(), []
    for b in barras:
        chave = (b.pontos, b.bitola)
        if chave not in vistas:
            vistas.add(chave)
            saida.append(b)
    return saida


def _ate(poligono, s: float) -> list:
    """O polígono até a vertical `s`."""
    from shapely.geometry import Polygon, box
    p = Polygon(poligono)
    corte = p.intersection(box(p.bounds[0] - 1.0, p.bounds[1] - 1.0, s, p.bounds[3] + 1.0))
    return [list(g.exterior.coords)[:-1] for g in getattr(corte, "geoms", [corte]) if g.geom_type == "Polygon" and not g.is_empty]


def concreto_do_corte(arm, ln) -> tuple[list, list, list]:
    """(apoios, retângulo de cada um, polígonos do lance) no corte (s, z) do lance `ln`; também o concreto do 3D (K.9d6)."""
    h, tg, u, L, H = ln.h, ln.tg, ln.u, ln.L, ln.H
    do_lance, quais, apoios = arm.apoios(ln), [], []
    for a, s_face, sinal, piso in ((do_lance[0], 0.0, -1, 0.0), (do_lance[1], L, 1, H)):
        if a is None:
            continue
        if a.laje:                                         # da laje, só até passar das barras que entram nela
            alem = max((sinal * (p[0] - s_face) for b in arm.da_vista(ln.nome) for p in b.pontos if b.familia != "estribo"), default=0.0)
            a = replace(a, largura=min(a.largura, a.dentro + alem + 0.15))
        quais.append(a)
        apoios.append(_apoio(s_face, sinal, piso, a))
    polis = [ea.perfil(ln)]
    fim = do_lance[1]
    if fim and not fim.laje and fim.largura < fim.dentro - 1e-9:                # VI.10e8: a viga da chegada é mais estreita que o piso
        polis = _ate(polis[0], L - fim.dentro + fim.largura)
    if do_lance[1] and do_lance[1].laje and (dq := ea.quina_da_laje(ln, do_lance[1])) > 0:      # o fundo do lance vai até o da laje
        polis.append([(L, H - h * u), (L + dq, H - h * u + dq * tg), (L, H - h * u + dq * tg)])
    return quais, apoios, polis


def linha_dos_estribos(arm, ln) -> tuple[tuple[float, float], tuple[float, float]]:
    """O pé do primeiro e o do último estribo do lance, no fundo dele (s, z)."""
    h, tg, u, q, (dentro0, dentro1) = ln.h, ln.tg, ln.u, ln.quina, arm.dentro(ln)
    ini = ea.RECUO_ESTRIBO / u + (q if ln.patamar_antes else h * tg / u) + dentro0
    fim = ln.L - ea.RECUO_ESTRIBO / u + (q if ln.patamar_depois else 0.0) - dentro1
    return (ini, ini * tg - h * u), (fim, fim * tg - h * u)


def _corte_do_lance(d, ln, patamar) -> None:
    """`patamar`: as barras do patamar que correm no plano do corte, e as que ele corta."""
    arm, f, t = d.arm, d.f, d.t
    c, h, tg, u, L, H = arm.resultado.parametros.cobrimento, ln.h, ln.tg, ln.u, ln.L, ln.H
    quais, apoios, polis = concreto_do_corte(arm, ln)
    _forma_com_apoios(d, polis, apoios)
    _cotas_do_corte(d, min(-ln.patamar_antes, *(p[0] for a in apoios for p in a)), H, apoios, L / 2,
                    [i for i, a in enumerate(quais) if a.laje], [i for i, a in enumerate(quais) if a.corta])
    D = 4.2 * t                                            # da face de baixo do lance à faixa dos estribos
    p0, p1 = linha_dos_estribos(arm, ln)
    for a, r in zip(quais, apoios):
        if not a.nome:
            continue
        x, z = (r[0][0] + r[1][0]) / 2, r[0][1] - (1.2 if a.laje else 4.6) * t
        fim = p1[0] + tg / u * D, p1[1] - D / u
        if not a.laje and x > L / 2 and fim[0] > x - d.largura(a.nome) / 2 - 0.6 * t and fim[1] < z + 1.0 * t:
            f.texto(ed.N_INDICACAO, a.nome, (r[1][0] + 0.8 * t, r[0][1] - 1.2 * t), alinhar="esquerda")          # a faixa passa ali
        else:
            f.texto(ed.N_INDICACAO, a.nome, (x, z))
    no_plano, cortadas = patamar
    longas = [b for b in arm.da_vista(ln.nome) if b.familia != "estribo"]
    est = next(b for b in arm.da_vista(ln.nome) if b.familia == "estribo")
    for b in _uma_por_forma(longas) + _uma_por_forma(no_plano):
        d.barra(b, [tuple(p) for p in b.pontos])
    # estribos na perpendicular à rampa
    n_ = (-tg / u, 1 / u)
    k = est.quantidade if ln.nome != "Lance" else 1 + math.ceil(math.dist(p0, p1) / est.espacamento)
    with f.no_conjunto(f"N{est.marca}"):
        for i in range(k):
            x, z = (a + (b - a) * i / (k - 1) for a, b in zip(p0, p1))
            f.prim(ed.N_FERRO, "Linha", [(x + n_[0] * c, z + n_[1] * c), (x + n_[0] * (h - c), z + n_[1] * (h - c))])
        v = (tg / u, -1 / u)
        rot = f"N{est.marca} ø {est.bitola:g} C/{100 * est.espacamento:g}" + (" NA BORDA DE FORA" if ln.nome == "Lance" else "")
        d._faixa(p0, p1, (p0[0] + v[0] * D, p0[1] + v[1] * D), (p1[0] + v[0] * D, p1[1] + v[1] * D), v, rot)
    pat = ln.patamar_antes or ln.patamar_depois
    if pat:
        a, b_, piso = (-ln.patamar_antes, 0.0, 0.0) if ln.patamar_antes else (L - ln.no_patamar, L + ln.patamar_depois, H)
        for b in cortadas:
            # `posicoes` na planta; no corte, medidas a partir da borda livre do patamar
            z = piso - ln.hp + b.pontos_corte if b.face == "inferior" else piso - b.pontos_corte
            d.cortadas(b, [(a + s, z) for s in b.no_corte if a - 1e-9 <= a + s <= b_ + 1e-9])
    _fora(d, _por_face(longas + no_plano))


def _por_face(barras):
    """(as de cima, as de baixo), cada uma do lance para o patamar."""
    return [b for b in barras if b.face == "superior"], [b for b in barras if b.face != "superior"]


def _fora(d, faces) -> None:
    """As barras desenhadas fora, na vertical do corte: as de cima em cima dele, as de baixo embaixo."""
    f, t = d.f, d.t
    n0 = getattr(d, "_oc_ini", 0)
    for barras, sinal in zip(faces, (1, -1)):
        for b in barras:
            pts = [tuple(p) for p in b.pontos]
            # a mais perto que não toca o que já está desenhado, medida na vertical
            desl = _deslocamento(d, f.objetos[n0:], pts, sinal, 1.0 * t)
            d._barra_fora(b, [(x, z + desl) for x, z in pts], getattr(b, "faixa", None))
            if b.faixa_cm:
                ferro = next(x.ferro for x in reversed(f.objetos) if x.ferro is not None)
                ferro.comprimento_variavel = True
                k = max(range(len(pts) - 1), key=lambda i: math.dist(pts[i], pts[i + 1]))
                (x0, z0), (x1, z1) = ferro.pontos[k], ferro.pontos[k + 1]
                ang = math.atan2(z1 - z0, x1 - x0)
                off = 5.4 * t
                texto = f"DE {b.faixa_cm[0]} (BORDA DE DENTRO) A {b.faixa_cm[1]} (BORDA DE FORA)"
                if d.largura(texto) > math.dist((x0, z0), (x1, z1)):                     # nas barras curtas, sem invadir a perna
                    texto = f"DE {b.faixa_cm[0]} A {b.faixa_cm[1]}"
                d.rotulo(b, texto,
                         ((x0 + x1) / 2 + math.sin(ang) * off, (z0 + z1) / 2 - math.cos(ang) * off), ang)


def _segmentos(objetos, f):
    for o in objetos:
        if o.ferro is not None:
            pts = o.ferro.pontos
            k = max(range(len(pts) - 1), key=lambda i: math.dist(pts[i], pts[i + 1]))
            yield tuple((x, z - 4.6 * f.t) for x, z in pts[k:k + 2])                 # a chamada, embaixo do trecho mais longo
            yield from zip(pts, pts[1:])
        elif o.primitiva is not None:
            pts = list(o.primitiva.pontos)
            if o.primitiva.tipo == "Círculo":
                continue
            if o.primitiva.fechada:
                pts = pts + pts[:1]
            yield from zip(pts, pts[1:])
        else:
            x0, y0, x1, y1 = f.caixa([o])
            pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            yield from zip(pts, pts[1:])


def _deslocamento(d, objetos, pts, sinal, folga) -> float:
    """O menor deslocamento vertical (com o sinal) que deixa `pts` a `folga` de tudo, com a chamada e as medidas dela."""
    t, xs = d.t, [p[0] for p in pts]
    abaixo, acima = 5.6 * t, 2.2 * t                       # o que a barra leva embaixo (a chamada) e em cima (as medidas)
    x0, x1 = min(xs) - 1.5 * t, max(xs) + 1.5 * t
    n = 80
    passo = (x1 - x0) / n
    grade = [x0 + (x1 - x0) * i / n for i in range(n + 1)]

    def em(segs, x):
        zs = []
        for (ax, az), (bx, bz) in segs:
            pe = abs(ax - bx) < 1e-9
            if min(ax, bx) - (passo if pe else 1e-9) <= x <= max(ax, bx) + (passo if pe else 1e-9):     # a perna cai entre dois pontos
                zs += [az, bz] if pe else [az + (bz - az) * (x - ax) / (bx - ax)]
        return zs
    fixos, meus = list(_segmentos(objetos, d.f)), list(zip(pts, pts[1:]))
    desl = 0.0
    for x in grade:
        a = [z for dx in (-passo, 0.0, passo) for z in em(fixos, x + dx)]
        b = [z for dx in (-passo, 0.0, passo) for z in em(meus, x + dx)]
        if not a or not b:
            continue
        desl = max(desl, max(a) - min(b) + abaixo) if sinal > 0 else min(desl, min(a) - max(b) - acima)
    return desl + sinal * folga


# ------------------------------------------------------------------------------------------------- seções transversais
def _secao_do_lance(d, ln) -> None:
    arm, f, t = d.arm, d.f, d.t
    e, par = arm.escada, arm.resultado.parametros
    b, h, c = e.largura_de(ln.nome), ln.h, par.cobrimento
    d.forma("Polilinha", [(-b / 2, 0.0), (b / 2, 0.0), (b / 2, h), (-b / 2, h)], True)
    barras = arm.da_vista(ln.nome)
    est = next(x for x in barras if x.familia == "estribo")
    m, z0, z1 = b / 2 - c - est.bitola / 2000, c + est.bitola / 2000, h - c - est.bitola / 2000
    d.barra(est, [(-m, z0), (m, z0), (m, z1), (-m, z1)], True)
    for x in barras:
        if x is est:
            continue
        a = c + (est.bitola + x.bitola / 2) / 1000
        z = a if x.face == "inferior" else h - a
        d.cortadas(x, [(-v, z) for v in x.posicoes])       # a esquerda de quem sobe fica à esquerda
    for face, y in (("superior", h + 1.4 * t), ("inferior", -1.4 * t)):
        do_lado = [x for x in barras if x.face == face]
        # as curtas do pé e do topo ficam no mesmo lugar da seção: «N3/N4»
        grupos: dict = {}
        for x in do_lado:
            grupos.setdefault(x.familia.removesuffix(" pé").removesuffix(" topo") + ("*" if x.familia.endswith((" pé", " topo")) else ""),
                              []).append(x)
        texto = " + ".join(f"{g[0].quantidade} " + "/".join(f"N{x.marca}" for x in g)
                           + (" (BORDAS)" if not g[0].espacamento else f" C/{100 * g[0].espacamento:g}") for g in grupos.values())
        with f.no_conjunto(*(f"N{x.marca}" for x in do_lado)):
            f.texto(ed.N_COTA, texto, (0.0, y))
    f.cota((-b / 2, 0.0), (b / 2, 0.0), (0.0, -1.0), 5.0 * t, b)
    f.cota((b / 2, 0.0), (b / 2, h), (1.0, 0.0), 2.5 * t, h)
    epd._estribo_fora(d, est, -m, -10.0 * t)


# ------------------------------------------------------------------------------------------------------------ patamar
def _planta_do_patamar(d, face, ox, oy) -> None:
    """A planta do patamar com as barras de uma face, deslocada de (ox, oy) em relação à planta geral."""
    arm = d.arm
    e, em_u = arm.escada, arm.escada.tipo == "Em U"
    b, L1 = e.largura, e.planta_1
    px, py = e.patamar_x, e.patamar_y
    x0, y0 = L1 + ox, -b / 2 + oy
    x1, y1 = x0 + px, y0 + py
    d.forma("Polilinha", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], True)
    for ya, b in ((y0, b), (y1 - e.b2, e.b2)) if em_u else ((y0, b),):          # os tocos dos lances, com a linha de interrupção
        for y in (ya, ya + b):
            d.forma("Linha", [(x0 - TOCO, y), (x0, y)])
        _interrupcao(d, (x0 - TOCO, ya), (x0 - TOCO, ya + b))
        d.forma("Linha", [(x0 - e.piso, ya), (x0 - e.piso, ya + b)])
    if not em_u:
        for x in (x0, x1):
            d.forma("Linha", [(x, y1), (x, y1 + TOCO)])
        _interrupcao(d, (x0, y1 + TOCO), (x1, y1 + TOCO))
        d.forma("Linha", [(x0, y1 + e.piso), (x1, y1 + e.piso)])
    barras = [x for x in arm.da_vista("Patamar") if x.face == face]
    d1, d2 = [x for x in barras if x.direcao == 1], [x for x in barras if x.direcao == 2]
    for x in d1:
        ln = ea.lances(e)[1 if x.familia.endswith("Lance 2") else 0]
        ss = [p[0] for p in x.pontos]
        livre = not x.familia.endswith(("Lance 1", "Lance 2"))
        if livre:
            xa, xb = x0 + px / 2 + min(ss), x0 + px / 2 + max(ss)
        elif ln.patamar_depois:
            xa, xb = x0 + min(ss) - e.planta_1, x0 + max(ss) - e.planta_1
        else:
            xa, xb = x0 - max(ss), x0 - min(ss)
        _barra_na_planta(d, x, [(v + oy, xa, xb) for v in x.posicoes], True, x0 + 0.24 * px, em_u)
    for x in d2:
        ss = [p[0] for p in x.pontos]
        ya, yb = (y0 + py / 2 + min(ss), y0 + py / 2 + max(ss)) if em_u else (y1 + min(ss), y1 + max(ss))
        _barra_na_planta(d, x, [(v + ox, ya, yb) for v in x.posicoes], False, y0 + (0.5 if em_u else 0.2) * py, em_u)


def _interrupcao(d, a, b) -> None:
    """Linha de interrupção com o zigue-zague no meio."""
    L = math.dist(a, b)
    u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    n, z, m = (-u[1], u[0]), 0.8 * d.t, L / 2
    pts = [(0.0, 0.0), (m - z, 0.0), (m - z / 3, z), (m + z / 3, -z), (m + z, 0.0), (L, 0.0)]
    d.forma("Polilinha", [(a[0] + s * u[0] + v * n[0], a[1] + s * u[1] + v * n[1]) for s, v in pts])


def _barra_na_planta(d, x, linhas, horizontal, faixa_em, nome_no_fim=True) -> None:
    """Uma barra desenhada (a do meio) com o nome e, para a malha, a faixa em `faixa_em`; as avulsas, todas desenhadas."""
    t = d.t
    pt = (lambda s, v: (s, v)) if horizontal else (lambda s, v: (v, s))
    malha = bool(x.espacamento)
    quais = [linhas[(len(linhas) // 6 if nome_no_fim else 2 * len(linhas) // 3) if horizontal else len(linhas) // 2 if nome_no_fim else 5 * len(linhas) // 6]] if malha else linhas
    for v, a, b in quais:
        d.barra(x, [pt(a, v), pt(b, v)])
        w = d.largura(f"N{x.marca}")
        s = b - w / 2 - 0.6 * t if nome_no_fim else a + w / 2 + 0.6 * t
        lado = -0.9 * t if horizontal and d.arm.direita else 0.9 * t
        d.rotulo(x, f"N{x.marca}", (s, v + lado) if horizontal else (v - lado, s), 0.0 if horizontal else math.pi / 2)
    if malha:
        x.faixa = [pt(faixa_em, linhas[0][0]), pt(faixa_em, linhas[-1][0]), x.espacamento, len(linhas)]


# ------------------------------------------------------------------------------------------------------ escadas com viga
def _corte_da_viga(d) -> None:
    arm, f, t = d.arm, d.f, d.t
    e, par = arm.escada, arm.resultado.parametros
    p, esp, h = e.piso, e.espelho, e.espessura
    tg = esp / p
    L, H, u = e.degraus * p, e.degraus * esp, math.hypot(1.0, tg)
    z0 = ea.topo_da_viga(e, 0.0)
    viga = [(0.0, z0), (L, z0 + L * tg), (L, z0 + L * tg - e.viga_h * u), (0.0, z0 - e.viga_h * u)]
    polis = [viga]
    for k in range(e.degraus):                             # a placa e a cunha até a viga
        s, T = k * p, (k + 1) * esp
        polis += [[(s, T - h), (s + p, T - h), (s + p, T), (s, T)],
                  [(s, z0 + s * tg), (s + p, z0 + (s + p) * tg), (s + p, T - h), (s, T - h)]]
    apoios = [_apoio(0.0, -1, 0.0, arm.apoio), _apoio(L, 1, H, arm.apoio)]
    _forma_com_apoios(d, polis, apoios)
    _cotas_do_corte(d, -arm.apoio.largura, H, apoios)
    da_viga = [b for b in arm.da_vista("Viga") if b.familia != "estribo"]
    for b in da_viga:
        d.barra(b, [tuple(q) for q in b.pontos])
    sup = next(b for b in arm.barras if b.familia == "degrau superior")
    inf = next(b for b in arm.barras if b.familia == "degrau inferior")
    for k in range(e.degraus):
        xm, T = (k + 0.5) * p, (k + 1) * esp
        for b in (sup, inf):
            d.cortadas(b, [(xm + v, T + b.pontos[0][1]) for v in b.posicoes])
    lig = next((b for b in arm.barras if b.familia == "degrau ligação"), None)
    if lig is not None:                                    # os U da ligação, na perpendicular ao eixo da viga
        perna, n = -lig.pontos[0][1], lig.quantidade // lig.grupos
        r = par.cobrimento + lig.bitola / 2000
        with f.no_conjunto(f"N{lig.marca}"):
            for k in range(e.degraus):
                for i in range(n):
                    s, z = k * p + r + (p - 2 * r) * i / (n - 1), (k + 1) * esp - r
                    f.prim(ed.N_FERRO, "Linha", [(s, z), (s + perna * tg / u, z - perna / u)])
    est = next(b for b in arm.da_vista("Viga") if b.familia == "estribo")
    cv, hv = par.cobrimento_viga, e.viga_h
    (p0, p1), n_ = linha_dos_estribos_da_viga(e), (-tg / u, 1 / u)
    with f.no_conjunto(f"N{est.marca}"):
        k = 1 + math.ceil(math.dist(p0, p1) / est.espacamento - 1e-6)
        for i in range(k):
            x, z = (a + (b - a) * i / (k - 1) for a, b in zip(p0, p1))
            f.prim(ed.N_FERRO, "Linha", [(x + n_[0] * cv, z + n_[1] * cv), (x + n_[0] * (hv - cv), z + n_[1] * (hv - cv))])
        D, v = 4.2 * t, (tg / u, -1 / u)
        d._faixa(p0, p1, (p0[0] + v[0] * D, p0[1] + v[1] * D), (p1[0] + v[0] * D, p1[1] + v[1] * D), v,
                 f"N{est.marca} ø {est.bitola:g} C/{100 * est.espacamento:g}")
    _fora(d, ([b for b in da_viga if b.face == "superior"], [b for b in da_viga if b.face != "superior"]))


def linha_dos_estribos_da_viga(e) -> tuple[tuple[float, float], tuple[float, float]]:
    """O pé do primeiro e o do último estribo, no fundo da viga (s, z); também os do 3D (K.9d7)."""
    tg = e.espelho / e.piso
    u, z0 = math.hypot(1.0, tg), ea.topo_da_viga(e, 0.0)
    return tuple((s, z0 + s * tg - e.viga_h * u) for s in ((ea.RECUO_ESTRIBO + e.viga_h * tg) / u,
                                                           e.degraus * e.piso - ea.RECUO_ESTRIBO / u))


def estribos_do_degrau(arm) -> list[float]:
    """m, para a direita de quem sobe a partir do eixo da viga: onde ficam os estribos de um degrau; também os do 3D (K.9d7)."""
    e = arm.escada
    est = next(b for b in arm.da_vista("Degrau") if b.familia == "estribo")
    central = e.tipo == "Viga central"
    lados, ponta = (1, -1) if central else (1,), e.largura / 2 if central else e.viga_b / 2 + e.largura
    n = est.quantidade // est.grupos // len(lados)
    p0, p1 = e.viga_b / 2 + ea.RECUO_ESTRIBO, ponta - arm.resultado.parametros.cobrimento - est.bitola / 2000
    return [sg * (p0 + (p1 - p0) * i / max(1, n - 1)) for sg in lados for i in range(n)]


def _secao_do_degrau(d) -> None:
    """No meio de um degrau, no sentido da subida: a direita de quem sobe à direita. z = 0 no topo da placa."""
    arm, f, t = d.arm, d.f, d.t
    e, r, par = arm.escada, arm.resultado, arm.resultado.parametros
    h, bv, hv, c, cv = e.espessura, e.viga_b, e.viga_h, par.cobrimento, par.cobrimento_viga
    u = math.hypot(1.0, e.espelho / e.piso)
    zt = -e.espelho / 2 - (h if e.tipo == "Viga central" else 0.0)
    zb = zt - hv * u
    xa, xb = (-e.largura / 2, e.largura / 2) if e.tipo == "Viga central" else (-bv / 2, bv / 2 + e.largura)
    for pol in _uniao([[(xa, -h), (xb, -h), (xb, 0.0), (xa, 0.0)], [(-bv / 2, zb), (bv / 2, zb), (bv / 2, min(zt, 0.0)), (-bv / 2, min(zt, 0.0))],
                       [(-bv / 2, min(zt, -h)), (bv / 2, min(zt, -h)), (bv / 2, -h), (-bv / 2, -h)]]):
        d.forma("Polilinha", pol, True)
    por = {b.familia: b for b in arm.barras if b.familia != "estribo" and b.familia != "viga lateral"}
    est_v = next(b for b in arm.da_vista("Viga") if b.familia == "estribo")
    est_d = next(b for b in arm.da_vista("Degrau") if b.familia == "estribo")
    m = bv / 2 - cv - est_v.bitola / 2000
    ze0, ze1 = zb + (cv + est_v.bitola / 2000) * u, zt - (cv + est_v.bitola / 2000) * u
    d.barra(est_v, [(-m, ze0), (m, ze0), (m, ze1), (-m, ze1)], True)
    v = r.viga
    for b, prof in ((por["viga inferior"], hv - cv - (est_v.bitola + v.bitola_inf / 2) / 1000),
                    (por["viga superior"], cv + (est_v.bitola + v.bitola_sup / 2) / 1000)):
        d.cortadas(b, [(y, zt - prof * u) for y in b.posicoes])
    lat = [b for b in arm.barras if b.familia == "viga lateral"]
    for b in lat:
        y = m - (est_v.bitola + b.bitola) / 2000
        d.cortadas(b, [(sg * y, zt - b.posicoes[1] * u) for sg in (-1, 1)])
    for nome in ("degrau superior", "degrau inferior"):
        d.barra(por[nome], [tuple(q) for q in por[nome].pontos])
    lig = por.get("degrau ligação")
    if lig is not None:
        z = -c - lig.bitola / 2000
        d.barra(lig, [(x, z + y * u) for x, y in lig.pontos])
    # estribos do degrau
    onde, a = estribos_do_degrau(arm), c + est_d.bitola / 2000
    por_lado = sum(x > 0 for x in onde)
    with f.no_conjunto(f"N{est_d.marca}"):
        for x in onde:
            f.prim(ed.N_FERRO, "Linha", [(x, -a), (x, -h + a)])
    k0, k1 = (bv / 2 + ea.RECUO_ESTRIBO, -h), (abs(xb) - c, -h)
    with f.no_conjunto(f"N{est_d.marca}"):
        rot = f"{por_lado} N{est_d.marca} C/{100 * est_d.espacamento:g}"
        d._faixa_patamar(k0, k1, (0.0, -1.0), rot if d.largura(rot) < k1[0] - k0[0] - 2.0 * t else f"{por_lado} N{est_d.marca}")
    # nomes das barras da viga à esquerda e as cotas
    esq = -bv / 2 - 0.8 * t
    nomes = [(lig, (zt - h) / 2)] if lig is not None else []
    for b, z in (*nomes, (por["viga superior"], ze1), *((x, zt - x.posicoes[1] * u) for x in lat), (por["viga inferior"], ze0)):
        with f.no_conjunto(f"N{b.marca}"):
            texto = f"{b.quantidade // b.grupos} N{b.marca}"
            f.texto(ed.N_COTA, texto, (esq - 0.4 * t, z), alinhar="direita")
            f.prim(ed.N_COTA, "Linha", [(esq, z), (-m + 0.2 * t, z)])
    f.cota((-bv / 2, zb), (bv / 2, zb), (0.0, -1.0), 2.5 * t, bv)
    f.cota((xb, -h), (xb, 0.0), (1.0, 0.0), 2.5 * t, h)
    if e.tipo == "Viga central":
        f.cota((xa, 0.0), (xb, 0.0), (0.0, 1.0), 2.5 * t, xb - xa)
    else:
        f.cota((bv / 2, 0.0), (xb, 0.0), (0.0, 1.0), 2.5 * t, xb - bv / 2)
        f.cota((-bv / 2, 0.0), (bv / 2, 0.0), (0.0, 1.0), 2.5 * t, bv)
    _fora(d, ([], [por["degrau superior"], por["degrau inferior"]]))


def _secao_da_placa(d) -> None:
    """Seção do degrau, na perpendicular às barras dele, com os croquis dos estribos e da ligação."""
    arm, f, t = d.arm, d.f, d.t
    e, par = arm.escada, arm.resultado.parametros
    p, h, c = e.piso, e.espessura, par.cobrimento
    d.forma("Polilinha", [(-p / 2, -h), (p / 2, -h), (p / 2, 0.0), (-p / 2, 0.0)], True)
    deg = arm.da_vista("Degrau")
    est = next(b for b in deg if b.familia == "estribo")
    a = c + est.bitola / 2000
    d.barra(est, [(-p / 2 + a, -h + a), (p / 2 - a, -h + a), (p / 2 - a, -a), (-p / 2 + a, -a)], True)
    for nome, y in (("degrau superior", 1.4 * t), ("degrau inferior", -h - 1.4 * t)):
        b = next(x for x in deg if x.familia == nome)
        d.cortadas(b, [(v, b.pontos[0][1]) for v in b.posicoes])
        d.rotulo(b, f"{len(b.posicoes)} N{b.marca}", (0.0, y))
    f.cota((-p / 2, -h), (p / 2, -h), (0.0, -1.0), 5.0 * t, p)
    f.cota((p / 2, -h), (p / 2, 0.0), (1.0, 0.0), 2.5 * t, h)
    epd._estribo_fora(d, est, -p / 2 + a, -h - 10.0 * t)


def _croquis(d, barras) -> None:
    """Estribo da viga e U da ligação, um ao lado do outro."""
    x = 0.0
    for b in barras:
        if b.familia == "estribo":
            epd._estribo_fora(d, b, x, 0.0)
        else:
            topo = max(z for _x, z in b.pontos)
            d._barra_fora(b, [(q + x + 6.0 * d.t, z - topo) for q, z in b.pontos], None, horizontal=True)
        x = d.f.caixa(d.f.objetos[d._oc_ini:])[2] + 5.0 * d.t


def _em_pilha(d, barras) -> None:
    """Croquis de barras, um embaixo do outro."""
    topo = 0.0
    for b in barras:
        n0 = len(d.f.objetos)
        x0, z0 = min(p[0] for p in b.pontos), max(p[1] for p in b.pontos)
        d._barra_fora(b, [(x - x0, topo + z - z0) for x, z in b.pontos], None, horizontal=True)
        cx = d.f.caixa(d.f.objetos[n0:])
        sd._mover_croqui(d.f.objetos[n0:], 0.0, topo - cx[3])
        topo -= cx[3] - cx[1] + 6.0 * d.t


# --------------------------------------------------------------------------------------------------------------- folha
def documento(arm: ea.Armacao, escala: int = ESCALA, nome: str = "", pecas: tuple = ()) -> dd.DocumentoDesenho:
    """`nome`: o da escada do modelo, no título e no documento; sem ele, o do tipo. `pecas`: os nomes do 1º lance, do 2º e do patamar,
    quando são elementos separados do modelo (VI.10e8); a planta os mostra."""
    d = _Folha(arm, escala)
    f, t, e = d.f, d.t, arm.escada
    vao = 8.0 * t
    n0 = len(f.objetos)
    com_viga = e.tipo in an.COM_VIGA
    {"Helicoidal": _planta_helicoidal}.get(e.tipo, _planta_com_viga if com_viga else _planta_reta)(d)
    if pecas:
        _nomes_das_pecas(d, pecas)
    if arm.direita:
        _espelhar(d, n0)
    planta = f.caixa()
    f_esc = f"(ESCALA 1:{escala})"
    d.titulo("PLANTA", planta[0], planta[3] + 2.5 * t)
    d.titulo(f_esc, planta[0], planta[3] + 5.0 * t)
    f.texto(ed.N_TITULO, nome or NOMES[e.tipo], (planta[0], planta[3] + 8.0 * t), altura_mm=ed.NOME_MM, alinhar="esquerda")
    baixo = planta[1]
    if e.tipo == "Helicoidal":
        x = planta[2] + vao
        for face in ("inferior", "superior"):
            n0 = len(f.objetos)
            _armadura_helicoidal(d, face, x + 6.0 * t)
            if arm.direita:
                _espelhar(d, n0)
            cx = f.caixa(f.objetos[n0:])
            d.titulo(f"ARMADURA {face.upper()} EM PLANTA", cx[0], cx[3] + 3.5 * t)
            x = cx[2] + vao
            baixo = min(baixo, cx[1])
    elif not com_viga:
        L1 = e.planta_1
        x = planta[2] + vao
        for face, titulo in (("inferior", "PATAMAR, ARMADURA INFERIOR"), ("superior", "PATAMAR, ARMADURA SUPERIOR")):
            n0 = len(f.objetos)
            ox = x + TOCO + 2.0 * t - L1
            _planta_do_patamar(d, face, ox, 0.0)
            if arm.direita:
                _espelhar(d, n0)
                for x_ in arm.da_vista("Patamar"):
                    if x_.face == face and getattr(x_, "faixa", None):
                        x_.faixa = [(p[0], -p[1]) for p in x_.faixa[:2]] + x_.faixa[2:]
            cx = f.caixa(f.objetos[n0:])
            d.titulo(titulo, cx[0], cx[3] + 3.5 * t)
            x = max(cx[2], cx[0] + d.largura(titulo, ed.TITULO_MM)) + vao
    if com_viga:
        cx = d.montar(lambda: _corte_da_viga(d), planta[0], baixo - vao - 3.0 * t)
        d.titulo("CORTE A-A", cx[0], cx[3] + 3.5 * t)
        x, y = cx[2] + 1.5 * vao, cx[3]
        cb = d.montar(lambda: _secao_do_degrau(d), x, y)
        d.titulo("CORTE B-B", cb[0], cb[3] + 3.5 * t)
        cs = d.montar(lambda: _secao_da_placa(d), x, cb[1] - vao - 5.0 * t)
        d.titulo("SEÇÃO DO DEGRAU", cs[0], cs[3] + 3.5 * t)
        outras = [b for b in arm.barras if b.familia == "degrau ligação" or (b.familia == "estribo" and b.vista == "Viga")]
        d.montar(lambda: _croquis(d, outras), cs[2] + vao, cs[3])
    else:
        _marcar_cortadas(arm)
        x_corte = planta[0]                                      # os dois cortes lado a lado: cabe na folha e na tela
        for ln, letra in zip(ea.lances(e), "AB"):
            em_l2 = e.tipo == "Em L" and ln.nome == "Lance 2"
            pat = arm.da_vista("Patamar")
            no_plano = [b for b in pat if b.familia.endswith(ln.nome)]
            cortadas = [b for b in pat if b.direcao == (1 if em_l2 else 2)]
            cx = d.montar(lambda: _corte_do_lance(d, ln, (no_plano, cortadas)), x_corte, baixo - vao - 3.0 * t)
            d.titulo(f"CORTE {letra}-{letra}" + (" (DESENVOLVIDO NO EIXO)" if e.tipo == "Helicoidal" else ""), cx[0], cx[3] + 3.5 * t)
            cs = d.montar(lambda: _secao_do_lance(d, ln), cx[2] + vao, cx[3])
            d.titulo("SEÇÃO TRANSVERSAL" + ("" if e.tipo == "Helicoidal" else f" DO {ln.nome.upper()}").replace("LANCE 1", "1º LANCE")
                     .replace("LANCE 2", "2º LANCE"), cs[0], cs[3] + 3.5 * t)
            x_corte = max(cs[2], cs[0] + d.largura("SEÇÃO TRANSVERSAL DO 1º LANCE", ed.TITULO_MM)) + 1.5 * vao
        com_forma = {o.ferro.marca for o in f.objetos if o.ferro is not None}
        falta = [b for b in arm.barras if b.marca not in com_forma]
        if falta:                                              # as que nenhum corte mostra ao comprido
            cx = d.montar(lambda: _em_pilha(d, falta), x, planta[3])
            d.titulo("DEMAIS BARRAS DO PATAMAR", cx[0], cx[3] + 5.5 * t)
    doc = dd.DocumentoDesenho(tipo="armadura_escada", nome=nome or NOMES[e.tipo].capitalize(), escala=escala,
                              niveis=[dd.NivelDesenho(nv, nome) for nv, nome in ed.NIVEIS], objetos=f.objetos)
    doc.aplicacao = {"tipo": "escada_especial", "formato": FORMATO_ESCRITORIO, "escala": escala,
                     "pecas": [asdict(b) for b in arm.barras], "objetos": [o.id for o in doc.objetos],
                     "dados": {"escada": asdict(e), "parametros": asdict(arm.resultado.parametros), "pe": asdict(arm.apoio),
                               "topo": asdict(arm.apoio_topo or arm.apoio), "giro": "Direita" if arm.direita else "Esquerda"}}
    return doc


def _marcar_cortadas(arm) -> None:
    """Nas barras do patamar: a distância à face e a posição medida a partir do começo dele, no corte que as atravessa."""
    e = arm.escada
    for b in arm.da_vista("Patamar"):
        z = b.pontos[1][1]
        ln = ea.lances(e)
        piso = ln[0].H if b.familia.endswith("Lance 1") else 0.0
        b.pontos_corte = (z - piso + e.espessura_de("Patamar")) if b.face == "inferior" else (piso - z)
        ini = -e.largura / 2 if b.direcao == 1 else e.planta_1
        b.no_corte = [v - ini for v in b.posicoes]

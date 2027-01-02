"""Elevações dos eixos, torres e cortes das torres da estrutura metálica (MET.22d): as peças de um plano vistas de lado, com os níveis, as
cotas, as marcas e os parafusos de cada ligação. Sem Qt."""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.aco import fabricacao as fb
from estructo.aplicacoes import metalica_bases as mb
from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_ligacoes as ml
from estructo.aplicacoes import metalica_ligacoes_lidas as ll
from estructo.aplicacoes import metalica_plantas as mp
from estructo.aplicacoes import metalica_vistas as mv
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes.metalica_folha import (
    MONTAGEM,
    N_CHUMBADOR,
    N_CONCRETO,
    N_CORTE,
    N_EIXO,
    N_MARCA,
    PERTO_DO_EIXO,
    _documento,
    _escala,
    _Folha,
    _largura,
    _tracejar,
    _unicos,
)
from estructo.modelo import pecas_detalhadas as pd

ESCALAS_DE_ELEVACAO = (50, 75, 100, 125, 150, 200, 250, 500)
ESCALAS_DE_CORTE = (30, 40, 50, 60, 75, 100, 125, 150, 200)
ESCALAS_DA_TORRE = (40, 50, 60, 75, 80, 100, 125, 150, 200)
NIVEL_MM = 9.0                             # de papel, entre dois níveis com nome
ELEVACAO_MM, CORTE_MM, TORRE_MM = (740.0, 230.0), (300.0, 200.0), (300.0, 270.0)
PARTE_DO_EIXO = 0.40                       # do comprimento da elevação com vigas, para o eixo ganhar o desenho
MESMO_QUADRO = 1200.0                      # mm entre pilares do mesmo quadro da torre
EM_VOLTA = 1.7                             # m em volta das peças da torre


# --- a vista de lado --------------------------------------------------------------------------------------------------------
JUNTO_DO_PLANO = 150.0                    # mm, para cada lado: o que se vê da peça que atravessa
NO_PLANO_MM = 200.0                       # do nó ao plano, quando o apoio dele não está desenhado


@dataclass
class Plano:
    """Um corte ou uma elevação: a origem (mm), a direita (unitária, deitada) e o que se vê."""
    origem: np.ndarray
    direita: np.ndarray
    pecas: list
    eixos: list = field(default_factory=list)              # [(x em mm, nome)]
    ligacoes: bool = False                                 # com o texto dos parafusos
    lajes: list = field(default_factory=list)
    escadas: list = field(default_factory=list)            # as que chegam no plano, só com a locação
    atravessam: list = field(default_factory=list)         # as vigas que passam pelo plano: só o pedaço junto dele
    tesouras: list = field(default_factory=list)           # as que passam pelo plano, em que as terças dele se apoiam: só o pedaço junto dele
    niveis: list = field(default_factory=list)             # mm: os que se marcam mesmo sem viga
    prolongar: list = field(default_factory=list)          # x (mm) das linhas de pilar que se veem só como eixo
    fachada: int = 0                                       # AS.2y: o número da face da estrutura, vista de fora
    terreno: bool = True                                   # a linha do pé dos pilares

    def __post_init__(self) -> None:
        self.para = np.cross(self.direita, mv.Z)            # de quem se vê para quem olha


def vista(f: _Folha, o, cena: mc.Cena, pl: Plano, canto) -> tuple:
    """Desenha com a base dos pilares em `canto` (m da folha: x da esquerda, y do nível de baixo). Devolve a caixa ocupada pelas peças, em m."""
    d, org = pl.direita, pl.origem
    alturas = np.array([(p.caixa[0][2], p.caixa[1][2]) for p in pl.pecas])
    u = (np.vstack([fa for p in pl.pecas for c in p.corpos for fa in c.faces]) - org) @ d
    u0, u1 = min(float(u.min()), *pl.prolongar, math.inf), max(float(u.max()), *pl.prolongar, -math.inf)
    pilares = [p for p in pl.pecas if p.elemento == pd.PILAR]
    vigas = [p for p in pl.pecas if p.elemento == pd.VIGA]
    blocos = _blocos(cena, pilares)
    pes = [float(b.caixa[1][2]) for b, _p in blocos]
    zp = max(set(np.round(pes, 0)), key=lambda z: (sum(abs(z - q) < 5 for q in pes), -z)) if pes else float(alturas.min())
    zt = float(alturas.max())
    blocos += [(b, []) for b in cena.blocos if any(p.elemento not in (pd.PILAR, pd.VIGA) and _sob(b, p) for p in pl.pecas)]
    for b, _p in blocos:
        ub = [(q - org) @ d for fa in b.faces for q in fa]
        u0, u1 = min(u0, *ub), max(u1, *ub)
    f.em(canto[0] - u0 / 1000, canto[1])

    def q(x, z):
        return f.p((x, z - zp))
    oc = mv.Ocupado()
    _concreto(f, cena, blocos, pl, zp)
    for b, _p in blocos:                                    # as etiquetas passam ao largo do bloco, da base e dos chumbadores
        ub = [float((q - org) @ d) for fa in b.faces for q in fa]
        oc.caixa(*f.p((min(ub), float(b.caixa[0][2]) - zp)), *f.p((max(ub), float(b.caixa[1][2]) - zp + 200.0)))
    for laje in pl.lajes:
        ul = [(v - org) @ d for fa in laje.faces for v in fa]
        a, b = max(min(ul), u0 - 50), min(max(ul), u1 + 50)
        z0, z1 = float(laje.caixa[0][2]) - zp, float(laje.caixa[1][2]) - zp
        if b - a > 50:
            mv.hachura(f, [(a, z0), (b, z0), (b, z1), (a, z1)], "Concreto", 0.45)
            oc.caixa(*f.p((a, z0)), *f.p((b, z1)))
            zt = max(zt, z1 + zp)
    esq = f.p((u0, 0))[0]                                   # o lugar dos níveis e das cotas
    oc.caixa(esq - 60 * f.mm, f.p((0, -500))[1], esq - 5.5 * f.mm, f.p((0, zt - zp))[1])
    contra = _so_o_eixo(f, o, pl)
    das_barras = [b for b in cena.parafusos if any(id(p) in contra for p in b.pecas)]
    corpos = [c for p in pl.pecas if id(p) not in contra for c in p.corpos
              if max(c.caixa[1] - c.caixa[0]) > 0.7 * f.escala and not (contra and _chapa_de_no(c, das_barras))]
    for v in pl.atravessam:
        corpos += ml.cortado(v.corpos, [(org + JUNTO_DO_PLANO * pl.para, -pl.para), (org - JUNTO_DO_PLANO * pl.para, pl.para)])
        zt = max(zt, v.topo)
    for v in pl.tesouras:
        corpos += ml.cortado(v.corpos, [(org + JUNTO_DO_PLANO * pl.para, -pl.para), (org - JUNTO_DO_PLANO * pl.para, pl.para)])
    centro = org + mv.Z * (zp - org[2])
    pil = {id(p) for p in pilares}
    ls = mv.linhas(f, corpos, centro, d, mv.Z, ocultas=lambda c: c.tipo == pd.PERFIL and id(c.dono) in pil)
    ls = [x for x in ls if not x.oculta or abs(x.a[0] - x.b[0]) < 1.0 and abs(x.a[1] - x.b[1]) > 1000]
    mv.desenhar(f, mv.sem_coladas(ls, 0.3 * f.escala, True), traco=mv.TRACO_LONGO)
    for x in ls:
        oc.reta(f.p(x.a), f.p(x.b))
    for pontas in mp.eixos_dos_contraventamentos([p for p in pl.pecas if id(p) in contra], {b.id: b for b in contra.values()}):
        mp.eixo_tracejado(f, oc, *((float((v - centro) @ d), float(v[2] - centro[2])) for v in pontas))
    meus = {id(p) for p in pl.pecas if id(p) not in contra}
    vistos = set()
    for b in cena.parafusos:
        if len(b.pecas) > 1 and sum(id(p) in meus for p in b.pecas) > 1:
            m = b.p + b.d * b.mm / 2 - centro
            k = (round(float(m @ d) / 10), round(float(m[2]) / 10))
            if k not in vistos:
                vistos.add(k)
                mv.parafuso(f, b, centro, d, mv.Z, simples=True)
    for x in pl.prolongar:
        _tracejar(f, N_EIXO, q(x, zp - 300), q(x, zt), mv.EIXO_LONGO)
    # a linha do terreno (o topo dos blocos)
    if pl.terreno:
        f.prim(N_CONCRETO, "Linha", [q(u0 - 6 * f.mm * 1000, zp), q(u1 + 6 * f.mm * 1000, zp)])
    alto = _marcas(f, cena, pl, vigas, pilares, oc, zp, contra)
    zt = max(zt, zp + (alto - f.p((0, 0))[1]) * 1000)
    if pl.ligacoes:
        _parafusos(f, cena, pl, oc, zp)
    fundo = min((float(b.caixa[0][2]) for b, _p in blocos), default=zp)
    return u0, u1, zp, zt, fundo, oc


def _so_o_eixo(f: _Folha, o, pl: Plano) -> dict:
    """{id da peça: a barra lançada} dos contraventamentos ao longo da vista, que saem só com o eixo, menos na vista de perto."""
    if f.escala <= mp.DE_PERTO:
        return {}
    lancados = mp.contraventamentos(o.edificio)
    return {id(p): lancados[p.elemento_id] for p in pl.pecas if p.elemento_id in lancados and any(c.tipo == pd.PERFIL for c in p.corpos)
            and abs(float((p.pontas[1] - p.pontas[0]) @ pl.direita)) > 500}


def _chapa_de_no(c, parafusos) -> bool:
    """A chapa em que o contraventamento se aparafusa: sai no detalhe da ligação."""
    if c.tipo != pd.CHAPA:
        return False
    lo, hi = c.caixa[0] - 1.0, c.caixa[1] + 1.0
    for b in parafusos:
        a, z = b.p, b.p + b.d * b.mm
        if (np.maximum(a, z) >= lo).all() and (np.minimum(a, z) <= hi).all():
            return True
    return False


def _nomes_dos_nos(f: _Folha, cena: mc.Cena, pl: Plano, oc, caixa) -> None:
    """Depois das cotas: o nome de cada nó, fora dos eixos e das linhas dos níveis. `caixa`: (esquerda, pé e topo), em mm."""
    u0, zp, zt = caixa
    pilares = [float((p.ponto(p.s0) - pl.origem) @ pl.direita) for p in pl.pecas if p.elemento == pd.PILAR]
    for u in {round(v) for v in (*(v for v, _n in pl.eixos), *pl.prolongar, *pilares)}:
        oc.reta(f.p((u, -1100)), f.p((u, zt - zp)))
    esq = f.p((u0, 0))[0]
    for z in {zp, *(round(v.topo) for v in pl.pecas if v.elemento == pd.VIGA), *pl.niveis}:
        oc.reta((esq - 8.0 * f.mm, f.p((0, z - zp))[1]), (esq, f.p((0, z - zp))[1]))
    mp.etiquetas(f, oc, cena, [(n, f.p((u, z - zp))) for n, u, z in _nos_do_plano(cena, pl)],
                 raio=0.21)                                  # passa da mesa do pilar e dos parafusos dela


def _nos_do_plano(cena: mc.Cena, pl: Plano) -> list:
    """[(nó, x, z)] em mm: os que têm o apoio no plano, ou que ficam nele e recebem uma viga dele."""
    meus = {id(p) for p in pl.pecas}
    fora = np.cross(pl.direita, mv.Z)
    lidos = [(n, float((n.ponto - pl.origem) @ pl.direita), float(n.ponto[2])) for n in ll.na_vista(cena, pl.pecas)]           # AS.2y
    return lidos + [(n, float((n.lugar - pl.origem) @ pl.direita), float(n.lugar[2])) for n in mc.nos(cena)
            if (id(n.apoio) in meus and (n.tipo not in mc.DAS_BARRAS or any(id(v) in meus for v in n.vigas))) or abs(float((n.ponto - pl.origem) @ fora)) < NO_PLANO_MM and any(id(v) in meus for v in n.vigas)]


def _sob(b, p: mc.Peca) -> bool:
    """O bloco em que a escada nasce."""
    m = (b.caixa[0] + b.caixa[1])[:2] / 2
    return bool((p.caixa[0][:2] < m).all() and (p.caixa[1][:2] > m).all() and abs(b.caixa[1][2] - p.caixa[0][2]) < 150)


def _blocos(cena: mc.Cena, pilares) -> list:
    saida = []
    for b in cena.blocos:
        meus = [p for p in pilares if (b.caixa[0][:2] < p.ponto(p.s0)[:2]).all() and (b.caixa[1][:2] > p.ponto(p.s0)[:2]).all()
                and abs(b.caixa[1][2] - p.ponto(p.s0)[2]) < 400]
        if meus:
            saida.append((b, meus))
    return saida


def _concreto(f: _Folha, cena: mc.Cena, blocos, pl: Plano, zp: float) -> None:
    d, org = pl.direita, pl.origem
    for b, _ps in blocos:
        u = [(v - org) @ d for fa in b.faces for v in fa]
        z0, z1 = float(b.caixa[0][2]) - zp, float(b.caixa[1][2]) - zp
        mv.hachura(f, [(min(u), z0), (max(u), z0), (max(u), z1), (min(u), z1)], "Concreto", 0.5)
        lo, hi = b.caixa[0][:2], b.caixa[1][:2]
        vistos = set()
        for c in cena.chumbadores:
            p = c.eixo
            if not ((p[0][:2] > lo).all() and (p[0][:2] < hi).all() and abs(p[0][2] - b.caixa[1][2]) < 600):
                continue
            pts = [(float((v - org) @ d), float(v[2]) - zp) for v in p]
            if (k := round(pts[0][0] / 15)) in vistos:
                continue
            vistos.add(k)
            for e in (-0.35 * c.d, 0.0, 0.35 * c.d):
                f.prim(N_CHUMBADOR, "Polilinha", [f.p((x + e, z)) for x, z in pts])
        for g in cena.grouts:
            if (g.caixa[0][:2] > lo - 5).all() and (g.caixa[1][:2] < hi + 5).all():
                u = [((v - org) @ d, v[2] - zp) for fa in g.faces for v in fa]
                us = [x for x, _z in u]
                f.anel(N_CONCRETO, [(min(us), u_z(u, 0)), (max(us), u_z(u, 0)), (max(us), u_z(u, 1)), (min(us), u_z(u, 1))])


def u_z(u, k: int) -> float:
    zs = [z for _x, z in u]
    return float(max(zs) if k else min(zs))


DO_PAR = 300.0                           # mm: as duas correntes lado a lado levam uma marca só


def _marcas(f: _Folha, cena: mc.Cena, pl: Plano, vigas, pilares, oc, zp: float, contra: dict) -> float:
    d, org = pl.direita, pl.origem
    lugares, de_pe = set(), []
    for v in vigas:
        us = [float((p - org) @ d) for p in v.pontas]
        comp = abs(us[1] - us[0])
        w = _largura(cena.nome(v.marca), sd.TEXTO_MM) * f.mm * 1000
        z = v.fundo - zp - 2.2 * f.mm * 1000
        if comp < 1.0 * w:                                    # de topo: não é do plano
            continue
        melhor = min((0.5, 0.42, 0.58, 0.35, 0.65, 0.28, 0.72), key=lambda t: _peso_texto(f, oc, us[0] + (us[1] - us[0]) * t, z, w) + abs(t - 0.5))
        x = us[0] + (us[1] - us[0]) * melhor
        k = (round(x / 300), round(z / 100))
        if k in lugares:
            continue
        lugares.add(k)
        f.texto(N_MARCA, cena.nome(v.marca), f.p((x, z)))
        _guardar(f, oc, x, z, w)
    for p in pl.pecas:
        if p.elemento in (pd.PILAR, pd.VIGA) or np.ptp(np.array(p.caixa), 0)[2] < 500:
            continue
        if id(p) in contra:
            a, b = (f.p((float((q - org) @ d), q[2] - zp)) for q in p.pontas)
            mp.marca_ao_longo(f, oc, cena.nome(p.marca), a, b, 0.0, preferir=1.0)
        elif (linha := _da_escada(p, d)) is not None:
            a, b = (f.p((float((q - org) @ d), q[2] - zp)) for q in linha[:2])
            mp.marca_ao_longo(f, oc, cena.nome(p.marca), a, b, linha[2] / 1000, preferir=1.0)
        elif p.nome and len(p.corpos) == 1:                   # AS.2y: a barra de pé entre as longarinas, que o arquivo traz solta
            a, b = (np.array((float((q - org) @ d), q[2] - zp)) for q in p.pontas)
            nome, meio = cena.nome(p.marca), (a + b) / 2
            if abs(b[1] - a[1]) < 1000 * _largura(nome, sd.TEXTO_MM) * f.mm or any(n == nome and np.abs(m - meio).max() < DO_PAR for n, m in de_pe):
                continue
            de_pe.append((nome, meio))
            mp.marca_ao_longo(f, oc, nome, f.p(a), f.p(b), 0.0, preferir=1.0)
    alturas = [v.topo - zp for v in vigas]
    for p in pilares:
        a, b = p.pontas
        x = float((a - org) @ d)
        meia = max(abs(float((p.R[:, k] @ d))) * h for k, h in ((1, ml._meia_largura(p)), (2, _meia_altura(p))))
        z0, h = min(a[2], b[2]) - zp, abs(b[2] - a[2])
        z = z0 + h * max((0.45, 0.40, 0.50, 0.35, 0.55, 0.30, 0.60), key=lambda t: min(min((abs(z0 + h * t - v) for v in alturas), default=1e9), 1100) - 300 * abs(t - 0.45))
        c = f.p((x + meia, z))
        f.texto(N_MARCA, cena.nome(p.marca), (c[0] + 2.0 * f.mm, c[1]), angulo=math.pi / 2)
        r = _largura(cena.nome(p.marca), sd.TEXTO_MM) * f.mm / 2
        oc.caixa(c[0] + 0.8 * f.mm, c[1] - r, c[0] + 3.2 * f.mm, c[1] + r)

    return _locacao_das_escadas(f, cena, pl, vigas, pilares, oc, zp)


def marcas_das_deitadas(f: _Folha, oc, cena: mc.Cena, pecas, direita, centro, zp: float) -> None:
    """As terças, correntes e escoras ao longo da vista, que `vista` deixa sem marca."""
    vistos = set()
    for p in pecas:
        if p.elemento in (pd.PILAR, pd.VIGA) or np.ptp(np.array(p.caixa), 0)[2] >= 500:
            continue
        a, b = (((q - centro) @ direita, q[2] - zp) for q in p.pontas)
        k = (nome := cena.nome(p.marca), round(float(a[0]) / 300), round(float(b[0]) / 300), round(float(a[1]) / 100))
        if abs(float(b[0] - a[0])) / 1000 < _largura(nome, 2.0) * f.mm or k in vistos:
            continue
        vistos.add(k)
        mp.marca_ao_longo(f, oc, nome, f.p(a), f.p(b), _meia_altura(p) / 1000)


def _da_escada(p: mc.Peca, d):
    """A longarina mais comprida: (ponta, ponta, meia altura), se ela não está de topo."""
    achou = None
    for c in sorted(p.corpos, key=lambda c: -float(np.linalg.norm(c.caixa[1] - c.caixa[0]))):
        ps = np.vstack(c.faces)
        m = ps.mean(0)
        e = np.linalg.svd(ps - m, full_matrices=False)[2][0]
        if abs(float(e @ d)) > 0.5:
            achou = c
            break
    if achou is None:
        return None
    s = (ps - m) @ e
    g = np.cross(np.cross(d, mv.Z), e)
    return m + e * s.min(), m + e * s.max(), float(np.abs((ps - m) @ g).max())


def _meia_altura(p: mc.Peca) -> float:
    return max(abs(float(p.local(q)[2])) for c in p.corpos[:1] for fa in c.faces for q in fa)


def _locacao_das_escadas(f: _Folha, cena, pl: Plano, vigas, pilares, oc, zp: float) -> float:
    """Dos pilares às faces das escadas que chegam em cada viga do plano, com o nome delas. Devolve o alto da mais alta (m da folha)."""
    para, d = np.cross(mv.Z, pl.direita), pl.direita
    chegam: dict[int, list] = {}
    for e in pl.escadas:
        q = np.vstack([fa for c in e.corpos for fa in c.faces]) - pl.origem
        s = q @ para
        for v in vigas:
            if min(abs(float((v.pontas[0] - pl.origem) @ para) - k) for k in (s.min(), s.max())) < 700 and \
                    min(abs(v.topo - q[:, 2].max()), abs(v.topo - q[:, 2].min())) < 700:
                chegam.setdefault(round(v.topo, -1), []).append((float((q @ d).min()), float((q @ d).max()), e))
                break
    alto = -math.inf
    pil = sorted(float((p.T - pl.origem) @ d) for p in pilares)
    for z, es in chegam.items():
        if len(pil) < 2:
            continue
        valores = _unicos([pil[0], *(u for a, b, _e in es for u in (a, b)), pil[-1]], 90.0)
        z = max([z, *(float(c.caixa[1][2]) for c in pl.lajes if abs(c.caixa[0][2] - z) < 300)]) - zp
        pe = f.p((0, z))[1]
        y = pe + 9.0 * f.mm
        xs = [round(f.p((v, 0))[0], 5) for v in valores]
        mv.corrente(f, xs, y, pes=dict.fromkeys(xs, pe), oc=oc)
        for a, b, e in es:
            m = f.p(((a + b) / 2, 0))[0]
            texto = f"LOCAÇÃO ESCADA {cena.nome(e.marca)}"
            f.texto(N_MARCA, texto, (m, y - 2.0 * f.mm))
            w = _largura(texto, sd.TEXTO_MM) * f.mm / 2
            oc.caixa(m - w, y - 3.2 * f.mm, m + w, y - 0.8 * f.mm)
        alto = max(alto, y + 1.0 * f.mm)
    return alto


def _peso_texto(f, oc, x, z, w) -> float:
    a, b = f.p((x - w / 2, z)), f.p((x + w / 2, z))
    return oc.peso((a[0], a[1] - 1.2 * f.mm, b[0], b[1] + 1.2 * f.mm))


def _guardar(f, oc, x, z, w) -> None:
    a, b = f.p((x - w / 2, z)), f.p((x + w / 2, z))
    oc.caixa(a[0], a[1] - 1.2 * f.mm, b[0], b[1] + 1.2 * f.mm)


def _parafusos(f: _Folha, cena: mc.Cena, pl: Plano, oc, zp: float) -> None:
    """«05x PARAF. ø5/8"x1.3/4"» em cada ponta de viga ligada a outra peça do plano."""
    d, org = pl.direita, pl.origem
    meus = {id(p) for p in pl.pecas}
    ditos = set()
    itens = []
    for n in mc.nos(cena):
        if id(n.apoio) not in meus:
            continue
        for v in n.vigas if n.tipo != mc.TRAVEJAMENTO else ():
            if id(v) not in meus:
                continue
            bs = n.dos(v)
            if abs(float(v.R[:, 0] @ d)) < 0.5 and n.tipo != mc.NO_POSTE:
                continue
            us = [float((b.meio - org) @ d) for b in bs]
            itens.append((float(np.mean(us)), min(float(b.meio[2]) for b in bs) - zp, max(float(b.meio[2]) for b in bs) - zp, v, bs))
    for u, z0, _z1, v, bs in sorted(itens, key=lambda i: (round(i[1] / 200), i[0])):
        k = (round(u / 60), round(z0 / 60))
        if k in ditos:
            continue
        ditos.add(k)
        meio = float(np.mean([(p - org) @ d for p in v.pontas]))
        s = 1.0 if meio > u else -1.0
        mv.chamada_livre(f, oc, _texto(bs), f.p((u, z0)), nivel=N_MARCA, preferir=(0.9 * s, -1.1), distancias=(4.5, 6.0, 8.0, 10.5, 13.5, 17.0))


def _texto(bs) -> list:
    c = Counter((b.nome, b.comprimento) for b in bs)
    return [t for (nome, comp), n in sorted(c.items()) for t in (f"{n:02d}x PARAF.", f"ø{mc.em_polegadas(nome)}x{mc.em_polegadas(comp)}")]


# --- níveis e cotas ---------------------------------------------------------------------------------------------------------
def _niveis(f: _Folha, pl: Plano, edificio, u0: float, zp: float) -> None:
    """À esquerda: as elevações do nível de cima e do pé, a corrente entre os topos das vigas e o total."""
    x = f.p((u0, 0))[0]
    zs = _unicos([round(v.topo) for v in pl.pecas if v.elemento == pd.VIGA and abs(float(v.R[2, 0])) < 0.05 and abs(float(v.R[:, 0] @ pl.direita)) > 0.5], 150.0)
    if not zs:
        zs = _unicos([round(v.topo) for v in pl.pecas if v.elemento == pd.VIGA], 150.0)
    if not zs:                                              # só tesoura: o topo dos pilares e a cumeeira
        zs = _unicos([*(round(p.topo) for p in pl.pecas if p.elemento == pd.PILAR), round(max(p.topo for p in pl.pecas))], 150.0)
    zs = _unicos([*zs, *(round(v.topo) for v in pl.atravessam), *pl.niveis], 150.0)
    y = {z: f.p((0, z - zp))[1] for z in (zp, *zs)}
    dentro, fora = x - 7.0 * f.mm, x - 14.0 * f.mm
    if len(zs) > 1:
        mv.corrente(f, [y[zp], *(y[z] for z in zs)], dentro, True, {y[z]: x for z in (zp, *zs)})
        mv.corrente(f, [y[zp], y[zs[-1]]], fora, True)
    else:
        fora = dentro
        mv.corrente(f, [y[zp], y[zs[-1]]], fora, True)
    marcados = [zp]
    for z in zs[:-1]:                                       # os do meio com lugar para o nome entre os vizinhos
        if min(y[z] - y[marcados[-1]], y[zs[-1]] - y[z]) > NIVEL_MM * f.mm:
            marcados.append(z)
    for z in (*marcados, zs[-1]):
        pav = min(edificio.pavimentos, key=lambda p: abs(1000 * p.cota - z), default=None)
        nome = pav.nome if pav is not None and (abs(1000 * pav.cota - z) < 700 or z == zp and z < 1000 * pav.cota) else ""
        mv.nivel_el(f, (fora - 3.0 * f.mm, y[z]), z, nome.upper(), -1.0)
        f.chamada_da_cota((x, y[z]), (fora - 3.0 * f.mm, y[z]))


def _cotas_de_cima(f: _Folha, cena, pl: Plano, zt: float, zp: float) -> float:
    """Pilares e pontas das vigas aos eixos, os eixos e o total, com as bolhas. Devolve o alto (m)."""
    def x(u):
        return round(f.p((u, 0))[0], 5)
    y = f.p((0, zt - zp))[1]
    alto = y + 7.0 * f.mm
    pil = _unicos([round(float((p.ponto(p.s0) - pl.origem) @ pl.direita)) for p in pl.pecas if p.elemento == pd.PILAR], 20.0)
    if pl.eixos:
        es = [u for u, _n in pl.eixos]
        soltos = [u for u in _soltas(pl, cena) if min(abs(u - e) for e in es) > 250]
        fora_do_eixo = [u for u in pil if min(abs(u - e) for e in es) > 20]
        extras = _unicos([*soltos, *fora_do_eixo], 20.0)
        if extras:
            for g in _grupos(extras, es):
                mv.corrente(f, [x(u) for u in g], alto, pes={x(u): y for u in extras if u in g})
            alto += 7.0 * f.mm
        if len(es) > 1:
            mv.corrente(f, [x(u) for u in es], alto)
            alto += 7.0 * f.mm
            if len(es) > 2:
                mv.corrente(f, [x(es[0]), x(es[-1])], alto)
                alto += 7.0 * f.mm
        r = mv.BOLHA * f.t
        for u, nome in pl.eixos:
            _tracejar(f, N_EIXO, (x(u), f.p((0, -1100))[1]), (x(u), alto), mv.EIXO_LONGO)
            f.prim(N_EIXO, "Círculo", [(x(u), alto + r)], raio=r)
            f.texto(N_EIXO, nome, (x(u), alto + r), altura_mm=3.0 if len(nome) < 3 else 2.2)
        return alto + 2 * r
    us = _unicos([*pil, *pl.prolongar], 20.0)
    if len(us) > 1:
        mv.corrente(f, [x(u) for u in us], alto, pes={x(u): y for u in us})
        alto += 7.0 * f.mm
        if len(us) > 2:
            mv.corrente(f, [x(us[0]), x(us[-1])], alto)
            alto += 7.0 * f.mm
        for u in us:
            _tracejar(f, N_EIXO, (x(u), f.p((0, -900))[1]), (x(u), f.p((0, 0))[1]), mv.EIXO_LONGO)
    return alto


def _grupos(extras, es) -> list:
    """Cada ponto com os eixos vizinhos; os do mesmo vão numa corrente só."""
    saida: list[list] = []
    for u in extras:
        antes, depois = [e for e in es if e < u][-1:], [e for e in es if e > u][:1]
        g = [*antes, u, *depois]
        if saida and saida[-1][-1] >= g[0]:
            saida[-1] = sorted({*saida[-1], *g})
        else:
            saida.append(g)
    return saida


def _soltas(pl: Plano, cena: mc.Cena) -> list:
    """As pontas de viga em que nada do plano continua (o balanço), no eixo da peça de fora em que chegam."""
    vigas = [v for v in pl.pecas if v.elemento == pd.VIGA and abs(float(v.R[:, 0] @ pl.direita)) > 0.9]
    fins = [(p, v) for v in vigas for p in v.pontas]
    pil = [float((p.ponto(p.s0) - pl.origem) @ pl.direita) for p in pl.pecas if p.elemento == pd.PILAR]
    saida = []
    for p, v in fins:
        u = float((p - pl.origem) @ pl.direita)
        if any(abs(u - float((q - pl.origem) @ pl.direita)) <= 1000 for q, w in fins if w is not v) or any(abs(u - w) <= 1000 for w in pil):
            continue
        cs = [c for b in cena.parafusos if any(v is q for q in b.pecas) and np.linalg.norm(b.p - p) < 1200
              for q in b.pecas if q is not v and not any(q is w for w in pl.pecas) for c in q.corpos if c.tipo == pd.PERFIL]
        us = [w for w in (_cruza(c, pl) for c in {id(c): c for c in cs}.values()) if w is not None and abs(w - u) < 400]
        saida.append(min(us, key=lambda w: abs(w - u)) if us else u)
    return saida


def _cruza(c, pl: Plano) -> float | None:
    """Onde o eixo do perfil atravessado corta o plano."""
    s = mp._eixo(c)
    if s is None:
        return None
    a, b = s[0] - pl.origem, s[1] - pl.origem
    h0, h1 = float(a @ pl.para), float(b @ pl.para)
    if abs(h1 - h0) < 0.7 * float(np.linalg.norm(b - a)) or min(h0, h1) > 500 or max(h0, h1) < -500:
        return None
    return float((a + (b - a) * h0 / (h0 - h1)) @ pl.direita)


# --- elevações dos eixos ----------------------------------------------------------------------------------------------------
def dos_eixos(o, cena: mc.Cena, ordem: int = 100) -> list:
    """Uma por eixo com pilares e vigas ao longo dele; os iguais num desenho só."""
    grupos: list[tuple] = []
    for nome, p, d in o.eixos:
        pl = _do_eixo(o, cena, nome, p, d)
        if pl is None:
            continue
        k = sorted((x.marca, *(round(float((q - pl.origem) @ pl.direita), -1) for q in x.pontas), round(x.topo, -1)) for x in pl.pecas) + \
            sorted((cena.nomes.get(n.chave, ""), round(u, -1), round(z, -1)) for n, u, z in _nos_do_plano(cena, pl))
        achou = next((g for g in grupos if g[0] == k), None)
        if achou:
            achou[1].append(nome)
        else:
            grupos.append((k, [nome], pl))
    return [_elevacao(o, cena, nomes, pl, ordem + i) for i, (_k, nomes, pl) in enumerate(grupos)]


def _do_eixo(o, cena, nome, p, d) -> Plano | None:
    dire = np.array([d[0], d[1], 0.0])
    if dire[0] < -1e-6 or abs(dire[0]) <= 1e-6 and dire[1] > 0:       # de cima para baixo na planta: da esquerda para a direita
        dire = -dire
    org = np.array([p[0], p[1], 0.0]) * 1000
    normal = np.cross(dire, mv.Z)
    perto = 1000 * PERTO_DO_EIXO
    pecas = [q for q in cena.pecas if all(abs(float((x - org) @ normal)) < perto for x in _extremos(q))]
    pilares = [q for q in pecas if q.elemento == pd.PILAR]
    vigas = [q for q in pecas if q.elemento != pd.PILAR and abs(float(q.R[:, 0] @ dire)) > 0.9]
    if len(pilares) < 2 or not vigas:
        return None
    todos = [float((x - org) @ dire) for q in pecas for x in _extremos(q)]
    cobre = _uniao([sorted(float((x - org) @ dire) for x in v.pontas) for v in vigas])
    if cobre < PARTE_DO_EIXO * _comprimento(o, cena, org, dire, todos):
        return None
    cruzam = []
    for outro, q, e in o.eixos:
        den = float(np.dot(np.array([e[0], e[1], 0]), normal))
        if outro == nome or abs(den) < 0.5:
            continue
        t = float((org - np.array([q[0], q[1], 0]) * 1000) @ normal) / den
        u = float((np.array([q[0], q[1], 0]) * 1000 + t * np.array([e[0], e[1], 0]) - org) @ dire)
        if min(todos) - 600 < u < max(todos) + 600:
            cruzam.append((u, outro))
    tesouras = []
    for q in cena.pecas:
        h = sorted(float((x - org) @ normal) for x in q.pontas)
        if q.elemento == fb.TRELICA and h[1] - h[0] > 1000 and h[0] < JUNTO_DO_PLANO and h[1] > -JUNTO_DO_PLANO:
            tesouras.append(q)
    pl = Plano(org, dire, pecas, sorted(cruzam), tesouras=tesouras)
    return _de_fora(o, nome, pl) if cena.lidas else pl


def _de_fora(o, nome: str, pl: Plano) -> Plano:
    """AS.2y: nos eixos das quatro faces, a elevação é a fachada, vista de fora da obra."""
    exs, eys = mv.ortogonais(o.eixos)
    faces = [(eys[:1], mv.X), (exs[-1:], mv.Y), (eys[-1:], -mv.X), (exs[:1], -mv.Y)]
    for k, (ponta, direita) in enumerate(faces, 1):
        if ponta and ponta[0][1] == nome:
            sinal = 1.0 if float(direita @ pl.direita) > 0 else -1.0
            return replace(pl, direita=sinal * pl.direita, eixos=sorted((sinal * u, n) for u, n in pl.eixos), fachada=k)
    return pl


def _extremos(q: mc.Peca) -> tuple:
    """As pontas da peça; a chapa solta não tem comprimento nem origem própria, e vale a caixa dela."""
    return q.pontas if q.s1 > q.s0 else tuple(q.caixa)


def _comprimento(o, cena, org, dire, todos) -> float:
    """Da estrutura toda na direção do eixo, no que ele atravessa."""
    from shapely.geometry import LineString, MultiPoint
    pts = [tuple(p.T[:2]) for p in cena.pilares]
    a, b = org + dire * (min(todos) - 1e6), org + dire * (max(todos) + 1e6)
    return max(max(todos) - min(todos), LineString([a[:2], b[:2]]).intersection(MultiPoint(pts).convex_hull.buffer(1.0)).length)


def _uniao(trechos) -> float:
    total, fim = 0.0, -math.inf
    for a, b in sorted(trechos):
        total += max(0.0, b - max(a, fim))
        fim = max(fim, b)
    return total


def _elevacao(o, cena, nomes, pl: Plano, ordem: int):
    us = [float((p - pl.origem) @ pl.direita) for q in pl.pecas for p in _extremos(q)]
    zs = [float(p[2]) for q in pl.pecas for p in _extremos(q)]
    nome = f"FACHADA {pl.fachada} - ELEVAÇÃO DO EIXO {nomes[0]}" if pl.fachada else f"ELEVAÇÃO DO EIXO {nomes[0]}" if len(nomes) == 1 else f"ELEVAÇÃO DOS EIXOS {', '.join(nomes[:-1])} E {nomes[-1]}"
    do_doc = "Elevação do" + nome.partition("ELEVAÇÃO DO")[2].replace("S EIXOS", "s eixos").replace(" EIXO ", " eixo ")
    f = _Folha(o.escala(do_doc, _escala(ESCALAS_DE_ELEVACAO, (max(us) - min(us), ELEVACAO_MM[0] - 40), (max(zs) - min(zs), ELEVACAO_MM[1] - 60))))
    u0, u1, zp, zt, fundo, oc = vista(f, o, cena, pl, (0.0, 0.0))
    marcas_das_deitadas(f, oc, cena, pl.pecas, pl.direita, pl.origem, zp)
    _cotas_de_cima(f, cena, pl, zt, zp)
    _niveis(f, pl, o.edificio, u0, zp)
    _nomes_dos_nos(f, cena, pl, oc, (u0, zp, zt))
    mv.titulo(f, nome, (f.p((u0, 0))[0], f.p((0, fundo - zp))[1] - 14.0 * f.mm))
    x0, y0, x1, _y1 = f.caixa()
    if cena.prefixo and ordem == 100:
        w = (_largura(f"* = {cena.prefixo}", 2.5) + 8) * f.mm
        mv.legenda(f, cena.prefixo, (x1 - w, y0 + 8.0 * f.mm))
    return _documento(f, do_doc, MONTAGEM, ordem)


# --- torres -----------------------------------------------------------------------------------------------------------------
@dataclass(eq=False)
class Torre:
    """As vigas de níveis intermediários de uma parte da obra (a escada, o elevador) e o que as sustenta."""
    vigas: list                               # as dos níveis intermediários
    pilares: list
    do_nivel: list = field(default_factory=list)          # as vigas do pavimento por cima
    escadas: list = field(default_factory=list)
    lajes: list = field(default_factory=list)
    numero: int = 0
    nome: str = "TORRE"
    contorno: object = None                   # m
    nivel: object = None

    @property
    def pecas(self) -> list:
        return [*self.pilares, *self.vigas, *self.do_nivel, *self.escadas]


def torres(cena: mc.Cena, ns: list) -> list[Torre]:
    """`ns`: os níveis. É de torre o nível com menos de um terço das vigas do pavimento mais cheio."""
    from shapely.geometry import LineString, MultiPoint
    from shapely.ops import unary_union
    if not ns:
        return []
    cheio = max(ns, key=lambda n: len(n.vigas))
    parciais = [v for n in ns if n.z < cheio.z and len(n.vigas) < len(cheio.vigas) / 3 for v in n.vigas]
    if not parciais:
        return []
    grupos: list[list] = []
    linhas = {id(v): LineString([p[:2] / 1000 for p in v.pontas]) for v in cena.vigas}
    for v in parciais:
        juntos = [g for g in grupos if any(linhas[id(v)].distance(linhas[id(w)]) < 3.0 for w in g)]
        novo = [v, *(w for g in juntos for w in g)]
        grupos = [g for g in grupos if g not in juntos] + [novo]
    nos = mc.nos(cena)
    saida = []
    for g in grupos:
        meus = {id(v) for v in g}
        pilares = {id(n.apoio): n.apoio for n in nos if n.apoio.elemento == pd.PILAR and any(id(v) in meus for v in n.vigas)}
        saida.append(Torre(g, list(pilares.values())))
    # os pilares de perfil que só existe nas torres são delas
    de_torre = Counter(p.perfil for t in saida for p in t.pilares)
    todos = Counter(p.perfil for p in cena.pilares)
    proprios = {k for k, n in de_torre.items() if n >= 0.5 * todos[k]}
    ja = {id(p) for t in saida for p in t.pilares}
    for p in cena.pilares:
        if p.perfil in proprios and id(p) not in ja:
            longe, k = min((min((float(np.linalg.norm((q.T - p.T)[:2])) for q in t.pilares), default=math.inf), k) for k, t in enumerate(saida))
            if longe < 6000:
                saida[k].pilares.append(p)
    dela = {id(v) for v in cheio.vigas}
    for t in saida:
        pts = [p.T[:2] / 1000 for p in t.pilares] + [q[:2] / 1000 for v in t.vigas for q in v.pontas]
        casco = MultiPoint(pts).convex_hull.buffer(0.6)
        t.nivel = cheio
        t.do_nivel = [v for v in cena.vigas if id(v) in dela and casco.contains(linhas[id(v)])]
        while True:                                           # fora as que se apoiam no que não é da torre
            fica = [v for v in t.do_nivel if all(_apoiada(p[:2] / 1000, v, t, linhas) for p in v.pontas)]
            if len(fica) == len(t.do_nivel):
                break
            t.do_nivel = fica
        t.escadas = [p for p in cena.pecas if p.elemento not in (pd.PILAR, pd.VIGA) and casco.contains(_meio(p.caixa))]
        t.lajes = [c for c in cena.lajes if casco.contains(_meio(c.caixa))]
        t.escadas = [p for p in t.escadas if abs(p.caixa[1][2] - p.caixa[0][2]) > 500]
        t.nome = "ESTRUTURA DA ESCADA" if t.escadas else "TORRE"
        c = unary_union([linhas[id(v)].buffer(EM_VOLTA) for v in t.do_nivel or t.vigas])
        c = max(c.geoms, key=lambda g: g.area) if hasattr(c, "geoms") else c
        from shapely.geometry import Polygon
        t.contorno = Polygon(c.exterior).buffer(2.0).buffer(-2.0).simplify(0.005)
    saida.sort(key=lambda t: (round(min(v.T[0] for v in t.vigas) / 1000), t.vigas[0].T[1]))
    for n, t in enumerate(saida, 1):
        t.numero = n
    return saida


def _meio(caixa):
    from shapely.geometry import Point
    return Point((caixa[0] + caixa[1])[:2] / 2000)


def _apoiada(p, v, t: Torre, linhas) -> bool:
    from shapely.geometry import Point
    q = Point(p)
    return any(np.linalg.norm(c.T[:2] / 1000 - p) < 1.0 for c in t.pilares) or \
        any(w is not v and linhas[id(w)].distance(q) < 0.6 for w in t.do_nivel)


def fora_das_torres(nos, ts) -> list:
    """Os nós que as vistas das torres não mostram."""
    proprios = {id(p) for t in ts for p in t.pilares if any(id(p) == id(q) for q in t.pilares) and _so_dela(p, ts)}
    dela = {id(v) for t in ts for v in (*t.vigas, *t.do_nivel)}
    return [n for n in nos if id(n.apoio) not in proprios and not (id(n.apoio) in dela and all(id(v) in dela for v in n.vigas))
            and not all(any(id(v) == id(w) for t in ts for w in t.vigas) for v in n.vigas)]


def _so_dela(p, ts) -> bool:
    perfis = {q.perfil for t in ts for q in t.pilares}
    return p.perfil in perfis and p.perfil in {q.perfil for t in ts for q in t.pilares if q.topo < t.nivel.z - 200}


def eixos_da_torre(t: Torre, centro) -> tuple[np.ndarray, np.ndarray]:
    """Para onde se olha nos cortes de través (de fora para o meio da obra) e a direção perpendicular, à esquerda dela."""
    soma = 0j
    for v in (*t.vigas, *t.do_nivel):
        d = v.R[:, 0]
        a = math.atan2(d[1], d[0])
        soma += abs(v.s1 - v.s0) * complex(math.cos(4 * a), math.sin(4 * a))
    a = math.atan2(soma.imag, soma.real) / 4
    meio = np.mean([p.T for p in t.pilares], 0)
    w = np.asarray(centro) - meio
    w[2] = 0.0
    if np.linalg.norm(w) < 1000:
        w = mv.X
    frente = max((np.array([math.cos(a + k * math.pi / 2), math.sin(a + k * math.pi / 2), 0.0]) for k in range(4)), key=lambda e: float(e @ w))
    return frente, np.cross(mv.Z, frente)


@dataclass(eq=False)
class Corte:
    numero: int
    plano: Plano
    olha: np.ndarray                          # para onde
    onde: float                               # mm, ao longo de `olha`


def cortes(t: Torre, centro) -> list[Corte]:
    """Um por quadro de pilares nas duas direções; pelo meio, o que mostra a escada."""
    frente, lado = eixos_da_torre(t, centro)
    saida: list[Corte] = []
    vigas = [*t.vigas, *t.do_nivel]
    for olha in (frente, lado):
        valores = sorted(((float(p.T @ olha), k) for k, p in enumerate(t.pilares)))
        quadros: list[list] = []
        for v, k in valores:
            if not quadros or v - quadros[-1][-1][0] > MESMO_QUADRO:
                quadros.append([])
            quadros[-1].append((v, k))
        quadros = [q for q in quadros if len(q) > 1]
        direita = np.cross(olha, mv.Z)
        planos = []
        for q in quadros:
            a, b = q[0][0] - 500, q[-1][0] + 500
            pil = [t.pilares[k] for _v, k in q]
            us = [float(p.T @ direita) for p in pil]
            fim = 0 if olha is lado else 1e9                  # de través, só o que está entre os pilares
            meus = [v for v in vigas if abs(float(v.R[:, 0] @ direita)) > 0.7 and _do_quadro(v, olha, q, quadros)
                    and (not fim or all(min(us) - 600 < float(p @ direita) < max(us) + 600 for p in v.pontas))]
            if not meus:
                continue
            m = float(np.mean([v for v, _k in q]))
            planos.append((m, Plano(m * olha, direita, [*pil, *meus], ligacoes=True, lajes=[c for c in t.lajes if _toca(c, olha, a, b)], escadas=t.escadas if olha is frente else [],
                                    atravessam=[v for v in t.do_nivel if olha is frente and _atravessa(v, olha, m)])))
        if olha is lado and t.escadas and len(planos) >= 2:
            for m, pl in planos:                              # a escada na metade de cada quadro
                pl.pecas += [e for e in t.escadas if min(planos, key=lambda q: abs(q[0] - float((e.caixa[0] + e.caixa[1]) @ olha) / 2))[0] == m]
            a, b = planos[0][0], planos[-1][0]
            meio = (a + b) / 2
            pil = [p for p in t.pilares if abs(float(p.T @ olha) - meio) < 1000]
            dentro = [v for v in vigas if all(abs(float(p @ olha) - meio) < 1200 for p in v.pontas) and abs(float(v.R[:, 0] @ direita)) > 0.7]
            pl = Plano(meio * olha, direita, [*pil, *dentro, *t.escadas], ligacoes=True, lajes=list(t.lajes))
            pl.prolongar = _unicos([float((p.T - pl.origem) @ direita) for p in t.pilares if abs(float(p.T @ olha) - meio) < 0.6 * (b - a)], 900.0)
            if pil or dentro:
                planos.append((meio, pl))
        planos.sort(key=lambda q: q[0])
        for m, pl in planos:
            pl.niveis = [t.nivel.z] if max(p.caixa[1][2] for p in pl.pecas) > t.nivel.z - 5 else []
            saida.append(Corte(len(saida) + 1, pl, olha, m))
    return saida


def _atravessa(v, olha, m: float) -> bool:
    a, b = sorted(float(p @ olha) for p in v.pontas)
    return a < m - 300 and b > m + 300 and abs(float(v.R[:, 0] @ olha)) > 0.7


def _do_quadro(v, olha, quadro, quadros) -> bool:
    """O quadro mais perto da viga, a até 1 m."""
    m = float(np.mean([p @ olha for p in v.pontas]))
    afasta = lambda q: max(0.0, q[0][0] - m, m - q[-1][0])                             # noqa: E731
    return min(quadros, key=afasta) is quadro and afasta(quadro) < 1000 and all(quadro[0][0] - 1200 < float(p @ olha) < quadro[-1][0] + 1200 for p in v.pontas)


def _toca(c, olha, a: float, b: float) -> bool:
    v = [float(q @ olha) for fa in c.faces for q in fa]
    return min(v) < b and max(v) > a


def da_torre(o, cena: mc.Cena, t: Torre, centro, ordem: int) -> list:
    """A planta com as marcas dos cortes, os cortes e a perspectiva."""
    cs = cortes(t, centro)
    docs = [_planta_da_torre(o, cena, t, cs, ordem)]
    for c in cs:
        docs.append(_corte(o, cena, t, c, ordem + c.numero))
    docs.append(mp.perspectiva(o, _corpos_da_torre(cena, t), f"PERSPECTIVA - DETALHE {t.numero:02d}", ordem + len(cs) + 1, (330.0, 260.0), mp.dos_furos(t.pecas)))
    return docs


def _corpos_da_torre(cena: mc.Cena, t: Torre) -> list:
    """As peças da torre com os parafusos entre elas e, junto dos pilares e das escadas, os blocos, os chumbadores, as porcas, as arruelas e o grout."""
    meus = {id(p) for p in t.pecas}
    caixas = [(p.caixa[0] - 60.0, p.caixa[1] + 60.0) for p in (*t.pilares, *t.escadas)]
    perto = lambda q: any((a < q).all() and (q < b).all() for a, b in caixas)                             # noqa: E731
    junto = lambda corpos: [c for c in corpos if perto((c.caixa[0] + c.caixa[1]) / 2)]                    # noqa: E731
    blocos = [*(b for b, _p in _blocos(cena, t.pilares)), *(b for b in cena.blocos if any(_sob(b, e) for e in t.escadas))]
    return [*(c for p in t.pecas for c in p.corpos), *blocos, *junto(cena.grouts), *junto(cena.arruelas), *junto(cena.porcas), *junto(cena.ancoras),
            *mp.miudos([b for b in cena.parafusos if b.pecas and all(id(p) in meus for p in b.pecas)], [c for c in cena.chumbadores if perto(c.eixo[0])])]


def _planta_da_torre(o, cena, t: Torre, cs, ordem: int):
    x0, y0, x1, y1 = t.contorno.bounds
    nome = f"Detalhe {t.numero:02d} - {t.nome.lower()}"
    f = _Folha(o.escala(nome, _escala(ESCALAS_DA_TORRE, (1000 * (x1 - x0), TORRE_MM[0]), (1000 * (y1 - y0), TORRE_MM[1]))))
    f.em(0.0, 0.0)
    oc = mv.Ocupado()
    perto = [v for v in t.nivel.vigas if t.contorno.intersects(_reta(v))]
    meus = {id(v) for v in perto}
    pilares = [p for p in cena.pilares if mp._dentro(t.contorno, p.T / 1000)]
    parafusos = [b for b in cena.parafusos if any(id(p) in meus for p in b.pecas)]
    mp.vigas_e_pilares(f, perto, pilares, t.nivel.z, parafusos, oc, t.contorno)
    pts = list(t.contorno.exterior.coords)
    mp.tracejar_contorno(f, pts)
    oc.retas += [(*a, *b) for a, b in zip(pts, pts[1:])]
    for v in t.do_nivel:
        a, b = mp.trecho_maior(v)
        mp.marca_ao_longo(f, oc, cena.nome(v.marca), a, b, mp.meia_largura(v))
    _marcas_dos_cortes(f, oc, t, cs)
    for p in t.pilares:
        c = tuple(p.T[:2] / 1000)
        r = 0.16
        mv.chamada_livre(f, oc, [cena.nome(p.marca)], c, r, distancias=(3.5, 5.0, 7.0, 9.0))
    aqui = {id(v) for v in t.do_nivel}
    mp.etiquetas(f, oc, cena, [(n, n.ponto[:2] / 1000) for n in mc.nos(cena) if any(id(v) in aqui for v in n.vigas) and
                               mp._dentro(t.contorno, n.ponto / 1000)])
    x0, y0, x1, _y1 = f.caixa()
    texto = f"DETALHE {t.numero:02d} ({t.nome})"
    mv.titulo(f, texto, ((x0 + x1) / 2 - _largura(texto, 4.0) / 2 * f.mm, y0 - 6.0 * f.mm))
    return _documento(f, nome, MONTAGEM, ordem)


def _reta(v: mc.Peca):
    from shapely.geometry import LineString
    return LineString([p[:2] / 1000 for p in v.pontas])


def _marcas_dos_cortes(f: _Folha, oc, t: Torre, cs) -> None:
    """Nas duas pontas de cada corte, por fora das peças: o traço, a seta para onde se olha e o número."""
    for c in cs:
        dire = c.plano.direita[:2]
        olha = c.olha[:2]
        os = np.array([p[:2] @ dire for q in c.plano.pecas for p in q.pontas]) / 1000
        for s, u in ((-1.0, float(os.min())), (1.0, float(os.max()))):
            m = None
            for fora in (8.0, 6.0, 10.0, 12.0, 4.5):
                for atras in (3.0, 6.0, 0.0, 9.0):
                    p = dire * (u + s * fora * f.mm) + olha * (c.onde / 1000 - atras * f.mm)
                    v = oc.peso((p[0] - 3.2 * f.mm, p[1] - 3.2 * f.mm, p[0] + 3.2 * f.mm, p[1] + 3.2 * f.mm)) + 0.1 * abs(fora - 8) + 0.12 * atras
                    if m is None or v < m[0]:
                        m = (v, p)
            _seta_do_corte(f, m[1], dire, olha, str(c.numero))
            p = m[1]
            oc.caixa(p[0] - 3.2 * f.mm, p[1] - 3.2 * f.mm, p[0] + 3.2 * f.mm, p[1] + 3.2 * f.mm)


def _seta_do_corte(f: _Folha, p, dire, olha, numero: str) -> None:
    from estructo.desenho import documento as dd
    from estructo.modelo.elementos import DesenhoPlanta
    mm = f.mm
    f.prim(N_CORTE, "Linha", [tuple(p - dire * 2.4 * mm), tuple(p + dire * 2.4 * mm)])
    a, b = p, p + olha * 2.6 * mm
    f.prim(N_CORTE, "Linha", [tuple(a), tuple(b)])
    f.objetos.append(dd.ObjetoDesenho(nivel=N_CORTE, anotacao=DesenhoPlanta(
        tipo="Hachura", pontos=[tuple(b - dire * 0.9 * mm), tuple(b + dire * 0.9 * mm), tuple(b + olha * 3.4 * mm)], padrao_hachura="Sólida")))
    f.texto(N_CORTE, numero, tuple(p - dire * 1.5 * mm + olha * 1.7 * mm), altura_mm=2.5)


def _corte(o, cena, t: Torre, c: Corte, ordem: int):
    pl = c.plano
    us = [float((p - pl.origem) @ pl.direita) for q in t.pecas for p in q.pontas]
    zs = [float(p[2]) for q in t.pecas for p in q.pontas]
    nome = f"Detalhe {t.numero:02d} - corte {c.numero}-{c.numero}"
    f = _Folha(o.escala(nome, _escala(ESCALAS_DE_CORTE, (max(us) - min(us), CORTE_MM[0] - 40), (max(zs) - min(zs), CORTE_MM[1] - 30))))
    u0, u1, zp, zt, fundo, oc = vista(f, o, cena, pl, (0.0, 0.0))
    _cotas_de_cima(f, cena, pl, zt, zp)
    _niveis(f, pl, o.edificio, u0, zp)
    _nomes_dos_nos(f, cena, pl, oc, (u0, zp, zt))
    texto = f"CORTE {c.numero}-{c.numero}"
    mv.titulo(f, texto, (f.p(((u0 + u1) / 2, 0))[0] - _largura(texto, 4.0) / 2 * f.mm, f.p((0, fundo - zp))[1] - 8.0 * f.mm))
    return _documento(f, nome, MONTAGEM, ordem)


def centro_da_obra(cena: mc.Cena) -> np.ndarray:
    return np.mean([p.T for p in cena.pilares], 0) if cena.pilares else np.zeros(3)


__all__ = ["Torre", "cortes", "da_torre", "dos_eixos", "fora_das_torres", "torres", "centro_da_obra", "mb"]

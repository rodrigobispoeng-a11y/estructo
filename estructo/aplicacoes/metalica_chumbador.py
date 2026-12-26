"""O desenho de fabricação do chumbador (MET.37): a barra com o gancho ou reta, a rosca, o embutimento, as porcas e o desenvolvimento. Sem Qt."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from estructo.aco import fabricacao as fb
from estructo.aplicacoes import metalica_vistas as mv
from estructo.aplicacoes.metalica_folha import (
    CHAPAS,
    N_CHAPA,
    N_CHUMBADOR,
    N_COTA,
    N_EIXO,
    _dec,
    _documento,
    _Folha,
    _largura,
    _mm,
)
from estructo.aplicacoes.sapata_desenho import TEXTO_MM
from estructo.desenho import folha as fl
from estructo.modelo import pecas_soldadas as ps

ESCALAS, ALTURA_MM = (5, 10, 15, 20, 25), 160.0          # a maior em que a altura cabe
FILA_MM = 7.0
FUNDO_DA_ROSCA = 0.42                                    # do eixo à linha fina da rosca, em diâmetros
MASSA_DO_ACO = 7.85e-6                                   # kg/mm³


@dataclass
class Forma:
    """Um chumbador; mm, com z = 0 na face do concreto e o gancho para o lado de +x."""
    marca: str
    nome: str                                            # o diâmetro nominal
    d: float
    aco: str
    corte: float                                         # a barra reta, antes de dobrar
    eixo: np.ndarray                                     # (n, 2), da ponta de cima ao fim do gancho
    porcas: list = field(default_factory=list)           # [(z0, z1, meia largura)]
    arruelas: list = field(default_factory=list)
    ancoras: list = field(default_factory=list)          # a placa e a porca do fundo
    chapa: tuple = ()                                    # (z0, z1) da chapa de base
    quantidade: int = 0
    pilares: set = field(default_factory=set)

    @property
    def gancho(self) -> bool:
        return bool(np.ptp(self.eixo[:, 0]) > 0.5)

    @property
    def ponta(self) -> float:
        return float(self.eixo[0, 1])

    @property
    def fundo(self) -> float:
        return float(self.eixo[:, 1].min()) - (self.d / 2 if self.gancho else 0.0)

    @property
    def peso(self) -> float:
        return self.corte * math.pi * self.d ** 2 / 4 * MASSA_DO_ACO


def desenvolvimento(eixo: np.ndarray) -> float:
    """mm da barra no eixo, de 10 em 10 para cima: os trechos retos e a volta, medida no arco, e não nas cordas que a desenham."""
    v = np.diff(eixo, axis=0)
    n = np.linalg.norm(v, axis=1)
    if len(v) > 2:
        giro = max(math.acos(max(-1.0, min(1.0, float(a @ b / (na * nb))))) for a, b, na, nb in zip(v[1:-1], v[2:-1], n[1:-1], n[2:-1])) if len(v) > 3 else 0.0
        if 1e-6 < giro < math.pi / 3:
            n[1:-1] *= (giro / 2) / math.sin(giro / 2)
    return 10.0 * math.ceil(float(n.sum()) / 10.0 - 1e-6)


def formas(bases, parafusos) -> list[Forma]:
    """Os chumbadores das bases, os iguais juntos, com o aço e o corte da lista de material. O parabolt e o químico se compram prontos."""
    saida: dict[tuple, Forma] = {}
    da_lista: dict[str, list] = {}
    for (nome, comprimento, aco), n in parafusos.items():
        if n > 0 and "mm" in comprimento:
            da_lista.setdefault(nome, []).append((float(comprimento.split()[0].replace(",", ".")), aco))
    for b in bases:
        if b.do_modelo is not None and b.do_modelo.chumbador in (ps.PARABOLT, ps.QUIMICO):
            continue
        for p, d, nome in b.chumbadores:
            haste = p[1] - p[0]
            if haste[2] > -0.95 * np.linalg.norm(haste):     # o deitado ou inclinado do IFC não é o da base; fica só na lista
                continue
            r = p[:, :2] - p[0, :2]
            fim = r[int(np.argmax(np.linalg.norm(r, axis=1)))]
            lado = fim / (np.linalg.norm(fim) or 1.0)
            eixo = np.column_stack([r @ lado, p[:, 2]])
            corte = desenvolvimento(eixo)
            achados = da_lista.get(nome, [])
            aco = b.do_modelo.classe if b.do_modelo is not None else next((a for c, a in achados if abs(c - corte) < 0.5), achados[0][1] if achados else fb.CHUMBADOR)
            if len(achados) == 1:                            # o comprimento pedido no modelo
                corte = achados[0][0]
            chave = (nome, aco, corte, *(round(float(v)) for v in (eixo[0, 1], eixo[:, 1].min(), np.ptp(eixo[:, 0]), eixo[-1, 1])))
            f = saida.get(chave)
            if f is None:
                def junto(x, y, q=p[0]):
                    return math.hypot(x - q[0], y - q[1]) < 10.0

                def meio(c):
                    return [sum(q[k] for q in c) / len(c) for k in (0, 1)]
                f = saida[chave] = Forma("", nome, d, aco, corte, eixo)
                f.porcas = [(z0, z1, w) for x, y, z0, z1, w in b.porcas if junto(x, y)]
                f.arruelas = [(z0, z1, np.ptp([q[0] for q in c]) / 2) for c, z0, z1, _m in b.arruelas if junto(*meio(c))]
                f.ancoras = [(z0, z1, np.ptp([q[0] for q in c]) / 2) for c, z0, z1 in b.ancoras if junto(*meio(c))]
                if b.chapas:
                    f.chapa = (min(c[1] for c in b.chapas), max(c[2] for c in b.chapas))
            f.quantidade += 1
            f.pilares |= {i for q in b.pilares for i in getattr(q, "elementos", ())}
    achadas = sorted(saida.values(), key=lambda f: (-f.d, -f.corte, f.aco))
    for k, f in enumerate(achadas, 1):
        f.marca = f"CB{k}"
    return achadas


def nome(marca: str) -> str:
    return f"Chumbador {marca}"


def marcas_da_lista(formas_, diametro: str, comprimento: str, aco: str) -> str:
    return ", ".join(f.marca for f in formas_ if f.nome == diametro and f.aco == aco and f"{f.corte:.0f} mm" == comprimento)


def chumbador(o, c: Forma, ordem: int, cabecalho, livre=None):
    """Na maior escala em que ele cabe na altura e num dos espaços `livre` (mm)."""
    escolhida = o.escala(nome(c.marca), 0)
    if escolhida:
        return _na_escala(c, ordem, cabecalho, escolhida)
    for esc in ESCALAS:
        if (c.ponta - c.fundo) / esc > ALTURA_MM and esc != ESCALAS[-1]:
            continue
        doc = _na_escala(c, ordem, cabecalho, esc)
        x0, y0, x1, y1 = fl.caixa_ocupada(doc)
        if not livre or any((x1 - x0) * 1000 / esc <= a and (y1 - y0) * 1000 / esc <= b for a, b in livre):
            return doc
    return doc


def _na_escala(c: Forma, ordem: int, cabecalho, escala: int):
    f, oc = _Folha(escala), mv.Ocupado()
    mm, mmp, d = f.mm, escala, c.d                           # mm de papel em m da folha e em mm da peça
    f.em(0.0, 0.0)
    _barra(f, c)
    for z0, z1, w in (*c.porcas, *c.ancoras):
        w = 1.15 * w if z1 - z0 > 10 else w
        f.anel(N_CHUMBADOR, [(-w, z0), (w, z0), (w, z1), (-w, z1)])
        if z1 - z0 > 10:                                     # as arestas da porca
            for e in (-0.5 * w, 0.5 * w):
                f.reta(N_CHUMBADOR, (e, z0), (e, z1))
    for z0, z1, w in c.arruelas:
        f.anel(N_CHAPA, [(-w, z0), (w, z0), (w, z1), (-w, z1)])
    lado = max([3.5 * d, *(w + 2 * mmp for _a, _b, w in (*c.arruelas, *c.ancoras))])
    if c.chapa:                                              # a chapa de base, só para situar
        for z in c.chapa:
            for s in (-1.0, 1.0):
                mv.reta_tracejada(f, N_CHAPA, (s * d / 2, z), (s * lado, z), mv.TRACO_CURTO)
    direita = max(lado, float(c.eixo[:, 0].max()) + d / 2)
    f.reta(N_CHAPA, (-lado, 0.0), (-d / 2, 0.0))
    f.reta(N_CHAPA, (d / 2, 0.0), (direita, 0.0))
    mv.reta_tracejada(f, N_EIXO, (0.0, c.ponta + 3 * mmp), (0.0, c.fundo - 3 * mmp), mv.EIXO_LONGO)
    X, Y = (lambda x: f.p((x, 0.0))[0]), (lambda z: f.p((0.0, z))[1])
    # à esquerda: a rosca, o embutimento e o total
    esq, total = X(-lado) - FILA_MM * mm, X(-lado) - 2.4 * FILA_MM * mm
    zs = [c.fundo, 0.0, c.ponta]
    pes = {Y(z): X(-lado if z == 0.0 else -d / 2) for z in zs}
    mv.corrente(f, [Y(z) for z in zs], esq, em_pe=True, pes=pes, oc=oc, medidas={Y(z): z for z in zs})
    mv.corrente(f, [Y(c.fundo), Y(c.ponta)], total, em_pe=True, pes=pes, oc=oc, medidas={Y(z): z for z in zs[::2]})
    for texto, a, b in (("ROSCA", 0.0, c.ponta), ("EMBUTIMENTO", c.fundo, 0.0)):
        if _largura(texto, TEXTO_MM) * mm < Y(b) - Y(a) - 1.5 * mm:
            f.texto(N_COTA, texto, (esq + 1.9 * mm, (Y(a) + Y(b)) / 2), angulo=math.pi / 2)
    if c.gancho:
        fim = float(c.eixo[-1, 0])
        fora = [-d / 2, fim + d / 2]
        mv.corrente(f, [X(x) for x in fora], Y(c.fundo) - FILA_MM * mm, pes={X(x): Y(c.eixo[-2, 1]) if k else Y(c.eixo[1, 1]) for k, x in enumerate(fora)},
                    medidas={X(x): x for x in fora})
        do_fim = X(fim + d / 2) + FILA_MM * mm
        alturas = [c.fundo, float(c.eixo[-1, 1])]
        mv.corrente(f, [Y(z) for z in alturas], do_fim, em_pe=True, pes={Y(alturas[0]): X(fim / 2), Y(alturas[1]): X(fim + d / 2)}, medidas={Y(z): z for z in alturas})
        raio = fim / 2 - d / 2
        k = 0.75 * math.pi                                   # por dentro da volta, do lado da haste
        alvo = (fim / 2 + raio * math.cos(k), float(c.eixo[:, 1].min()) + fim / 2 + raio * math.sin(-k))
        mv.chamada(f, [f"R{raio:.0f}"], f.p(alvo), (X(fim + d / 2) + 2.5 * mm, Y(c.eixo[-1, 1]) + 5.0 * mm), 1.0)
    # as chamadas à direita, de cima para baixo
    x = X(lado) + 4.0 * mm
    y = Y(c.ponta) - 4.0 * mm
    em_cima = sorted((q for q in c.porcas if c.chapa and q[0] > c.chapa[0]), key=lambda q: -q[1])
    if em_cima:
        textos = ["PORCA E CONTRAPORCA" if len(em_cima) > 1 else "PORCA", *(["E ARRUELA"] if c.arruelas else [])]
        mv.chamada(f, textos, f.p((1.15 * em_cima[0][2], sum(em_cima[0][:2]) / 2)), (x, y), 1.0)
        y -= 7.0 * mm
    if c.chapa:
        y = min(y, Y(sum(c.chapa) / 2))
        mv.chamada(f, ["CHAPA DE BASE"], f.p((0.85 * lado, sum(c.chapa) / 2)), (x, y), 1.0)
        y -= 5.0 * mm
    if embaixo := [q for q in c.porcas if c.chapa and q[1] <= c.chapa[0] + 1.0]:
        mv.chamada(f, ["PORCA DE NIVELAMENTO"], f.p((1.15 * embaixo[0][2], sum(embaixo[0][:2]) / 2)), (x, y), 1.0)
        y -= 5.0 * mm
    y = min(y, Y(0.0) - 4.0 * mm)
    mv.chamada(f, ["TOPO DO CONCRETO"], f.p((0.8 * lado, 0.0)), (x, y), 1.0)
    mv.chamada(f, [f"BARRA ø{c.nome}"], f.p((d / 2, 0.45 * c.fundo)), (x, Y(0.45 * c.fundo) + 3.0 * mm), 1.0)
    if c.ancoras:
        z = max(c.ancoras, key=lambda q: q[2])
        mv.chamada(f, ["PLACA E PORCA", "NO FUNDO"], f.p((z[2], (z[0] + z[1]) / 2)), (x, Y(z[1]) + 4.0 * mm), 1.0)
    x0, _y0, _x1, y1 = f.caixa()
    cabecalho(f, fb.Marca(c.marca, None, [None] * c.quantidade), f"ø{c.nome} × {_mm(c.corte)}",
              f"Aço {c.aco} / Esc.: 1:{f.escala} / {_dec(c.peso)} kg/pç / Desenvolvimento {_mm(c.corte)} mm", x0, y1 + 10.0 * mm)
    return _documento(f, nome(c.marca), CHAPAS, 3000 + ordem, marca=c.marca, quantidade=c.quantidade, peso=round(c.peso, 3), escala_gerada=f.escala)


def _barra(f: _Folha, c: Forma) -> None:
    """As duas bordas, interrompidas atrás das porcas e das arruelas, e as linhas finas da rosca até a face do concreto."""
    d, q = c.d, c.eixo
    k = 1 if c.gancho else len(q) - 1                        # onde a haste acaba
    base = float(q[k, 1])
    cobertos = sorted((z0, z1) for z0, z1, _w in (*c.porcas, *c.arruelas, *c.ancoras))
    livres, z = [], base
    for z0, z1 in [*cobertos, (c.ponta, c.ponta)]:
        if z0 > z + 0.01:
            livres.append((z, min(z0, c.ponta)))
        z = max(z, z1)
    for a, b in livres:
        for s in (-1.0, 1.0):
            f.reta(N_CHUMBADOR, (s * d / 2, a), (s * d / 2, b))
            if b > 0.0:
                f.reta(N_COTA, (s * FUNDO_DA_ROSCA * d, max(a, 0.0)), (s * FUNDO_DA_ROSCA * d, b))
    f.reta(N_CHUMBADOR, (-d / 2, c.ponta), (d / 2, c.ponta))
    f.reta(N_CHUMBADOR, (-d / 2, 0.0), (d / 2, 0.0))         # o fim da rosca
    if not c.gancho:
        f.reta(N_CHUMBADOR, (-d / 2, base), (d / 2, base))
        return
    volta = q[k:]
    r = float(volta[-2, 0]) / 2
    if abs(volta[-2, 1] - base) < 0.5 and np.abs(np.hypot(volta[:-1, 0] - r, volta[:-1, 1] - base) - r).max() < 0.5:         # a meia volta, sem as cordas do 3D
        a = np.linspace(0.0, math.pi, 37)
        volta = np.vstack([np.column_stack([r * (1 - np.cos(a)), base - r * np.sin(a)]), volta[-1:]])
    t = np.gradient(volta, axis=0)
    t[0], t[-1] = (0.0, -1.0), volta[-1] - volta[-2]
    t /= np.linalg.norm(t, axis=1)[:, None]
    n = np.column_stack([-t[:, 1], t[:, 0]]) * d / 2
    for s in (-1.0, 1.0):
        f.prim(N_CHUMBADOR, "Polilinha", [f.p(tuple(p)) for p in volta + s * n])
    f.reta(N_CHUMBADOR, tuple(volta[-1] - n[-1]), tuple(volta[-1] + n[-1]))

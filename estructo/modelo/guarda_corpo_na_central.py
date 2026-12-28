"""AS.11f: o guarda-corpo da escada de longarina central, com os montantes presos nas pontas dos degraus (D-4444). Sem Qt.

Degrau de aço: o montante, por fora, é soldado numa placa em pé, parafusada na chapa da ponta do degrau. Por dentro, uma placa igual fica atrás da chapa, soldada na nervura que corre
embaixo do piso, de uma ponta à outra, e leva o momento ao suporte. Prancha de madeira: o montante assenta numa placa deitada, embaixo da prancha, com quatro parafusos passantes.
Contas em metros; as chapas, em milímetros."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import macros_escada_central as mc
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.conjuntos_metalicos import ConjuntoInvalido
from estructo.modelo.perfis_metalicos import perfil

T_NERVURA = 9.5                          # mm
T_NUMA_FILA, PERNA_NUMA_FILA = 16.0, 8.0  # mm, no mínimo: a placa de dentro e a solda da nervura nela, onde só cabe uma fila de parafusos (na grade)
NA_MADEIRA = 19.0                        # mm, no mínimo: a placa deitada leva o momento do montante em balanço
FOLGA_NA_PRANCHA = 0.002                 # m, do montante à ponta da prancha
DA_PORCA = 2.0                           # mm, da porca ao que fica em cima dela
SOB_O_PISO = 0.001                       # m, das peças de dentro ao piso do degrau
MEIA_NA_MADEIRA = 85.0                   # mm: metade da largura da placa embaixo da prancha
ENTRE_NA_MADEIRA = 110.0                 # mm, entre as duas filas de parafusos da prancha
Z = np.array([0.0, 0.0, 1.0])


@dataclass
class NaPonta:
    """A escada em que um dos lados do guarda-corpo se prende. `lado`: 1 à esquerda de quem sobe, −1 à direita."""
    escada: object                       # o conjunto
    r: mc.Central
    v: dict                              # os parâmetros dela
    lado: int

    @property
    def madeira(self) -> bool:
        return self.v["degrau"] == cj.DE_MADEIRA


@dataclass(frozen=True)
class Placa:
    """mm: a placa da ponta do degrau de aço, com a origem na borda de baixo do degrau."""
    alto: float                          # da de fora, a mesma altura do degrau
    de_dentro: float                     # da de dentro, até o piso
    meia: float                          # metade da largura
    coluna: float                        # do meio aos parafusos
    filas: tuple[float, ...]             # as alturas dos parafusos: duas ou, onde o piso não deixa, uma no meio
    t_dentro: float                      # espessura da de dentro
    perna: float                         # da solda da nervura nela


def escada_de(ids, conjuntos):
    """A escada de longarina central de que um dos `ids` é a longarina, ou None."""
    return next((x for x in conjuntos if x.tipo == cj.ESCADA_CENTRAL and set(ids).intersection(x.barras.values())), None)


def guarda_corpos_da(escada, conjuntos, este=None) -> list:
    """Os guarda-corpos presos na escada, com `este`, o que se lança agora."""
    outros = [x for x in conjuntos if x.tipo == cj.GUARDA_CORPO and set(x.base).intersection(escada.barras.values()) and (este is None or x.id != este.id)]
    return [*outros, *((este,) if este is not None else ())]


def placa(v: dict, dela: dict) -> Placa:
    """`v`: do guarda-corpo; `dela`: da escada."""
    from estructo.aco.conferencia_modelo import raio_da_chave
    from estructo.aco.fabricacao import PARAFUSOS
    from estructo.aco.ligacoes import borda_minima
    d, _furo, porca = PARAFUSOS[v["diametro"]]
    alto, sob = mc.frente(dela), mc._piso(dela)  # noqa: SLF001
    borda = borda_minima(d) + 1.0
    # a porca, por dentro, abaixo do piso; a chave, por fora, ao lado do montante
    dentro = alto - sob - 1000 * SOB_O_PISO
    cima = min(dentro - borda, dentro - 0.6 * porca - DA_PORCA)
    coluna = 5.0 * math.ceil((perfil(v["montante"]).b / 2 + raio_da_chave(d)) / 5.0 - 1e-9)
    if cima < borda:
        raise ConjuntoInvalido("os parafusos do montante não cabem na ponta do degrau: aumente a altura do degrau ou use parafusos mais finos")
    if cima - borda >= 2.7 * d:
        return Placa(alto, dentro, coluna + borda, coluna, (borda, cima), v["t_placa"], v["perna"])
    return Placa(alto, dentro, coluna + borda, coluna, (min(cima, max(borda, alto / 2)),), max(v["t_placa"], T_NUMA_FILA), max(v["perna"], PERNA_NUMA_FILA))


def apoios(escada, v: dict, edificio) -> list:
    """Os `Apoio` do guarda-corpo, um de cada lado pedido: a linha das bordas dos degraus, no meio dos montantes."""
    from estructo.modelo.macros_guarda_corpo import Apoio
    dela = cj.conferir(cj.ESCADA_CENTRAL, escada.parametros)
    r = mc.resolver(escada, dela, edificio)
    s, poste = r.s, perfil(v["montante"])
    if v["fixacao"] != cj.COM_PLACA or poste.forma != "TR":
        raise ConjuntoInvalido("na escada de longarina central o montante é um tubo quadrado ou retangular, com placa parafusada na ponta do degrau")
    madeira = dela["degrau"] == cj.DE_MADEIRA
    y = s.largura / 2 + poste.h / 2000 + (FOLGA_NA_PRANCHA if madeira else v["t_placa"] / 1000)
    if not madeira:
        placa(v, dela)
    x0, x1 = s.degraus[0].x - s.bocel, r.bordas(s.degraus[-1])[1]
    lados = {cj.DOIS_LADOS: (1, -1), cj.NA_ESQUERDA: (1,), cj.NA_DIREITA: (-1,)}[v["na_central"]]
    # a linha passa nas bordas: na do primeiro degrau ela está na cota dele
    pontas = [(x, s.degraus[0].z + s.rampa * (x - x0)) for x in (x0, x1)]
    return [Apoio(escada.barras["LC1"], *(s.ponto(x, lado * y, z) for x, z in pontas), 0.0, 0.0, dela["longarina"], poste.h / 1000, lado=-lado, chega=float(s.O[2]) + s.H,
                  na_ponta=NaPonta(escada, r, dela, lado)) for lado in lados]


def dos_montantes(r: mc.Central, vao: float) -> list:
    """Os degraus com montante: o primeiro, o último e os do meio, a cada `vao` m do corrimão, no máximo."""
    n, passo = len(r.s.degraus) - 1, math.hypot(r.s.p, r.s.e)
    pular = max(1, math.floor(vao / passo + 1e-6))
    partes = math.ceil(n / pular)
    return [r.s.degraus[round(k * n / partes)] for k in range(partes + 1)] if n else list(r.s.degraus)


def no_pano(q, v: dict) -> list[float]:
    """As posições dos montantes ao longo do pano `q`."""
    p = q.apoios[0].na_ponta
    return [p.r.meio(g) - (p.r.s.degraus[0].x - p.r.s.bocel) for g in dos_montantes(p.r, v["vao_escada"])]


def montante(saida, f, q, v: dict, nome: str, k: int, s: float, alto: float, d_topo: float, barra) -> str:
    """O montante `k` do pano, a `s` m do começo, com as peças da ponta do degrau. Devolve a chave dele."""
    from estructo.aco.fabricacao import PARAFUSOS
    p = q.apoios[0].na_ponta
    r, poste, escada, v_, fora = p.r, perfil(v["montante"]), p.escada, p.v, p.lado * p.r.s.w
    g = dos_montantes(r, v["vao_escada"])[k - 1]
    e, meio, aco = r.s, r.meio(g), v["aco"]
    pe = g.z - (v_["prancha"] if p.madeira else mc.frente(v_)) / 1000
    ch = barra(f"M{k}", q.ponto(s, 0.0, pe), q.ponto(s, 0.0, alto), "montante", q.w)
    _z, m = q.trecho(s)
    fim = alto - d_topo / 2 * math.hypot(1.0, m)
    f.cortar(ch, q.ponto(s, 0.0, fim), q.ponto(s, 0.0, fim + 0.5), (Z - m * q.d) / math.hypot(1.0, m))
    f.de_fora.update(escada.criadas.values())
    d, _furo, _porca = PARAFUSOS[v["diametro"]]
    if p.madeira:
        a = na_prancha(v)
        t = a["t"]
        x0, x1 = -1000 * FOLGA_NA_PRANCHA - poste.h - a["passa"], a["dentro"]                       # da ponta da prancha para dentro
        f.chapa(f"{nome}PL{k}", e.ponto(meio, p.lado * e.largura / 2, pe - t / 2000), e.d, -fora, [(-a["meia"], x0), (a["meia"], x0), (a["meia"], x1), (-a["meia"], x1)], t, aco)
        f.soldar(f"{nome}SM{k}", ch, [f"{nome}PL{k}"], {"perna": v["perna"], "lados": ps.CONTORNO})
        f.parafusar(f"{nome}PM{k}", [e.ponto(meio + i * a["coluna"] / 1000, p.lado * (e.largura / 2 - y / 1000), g.z) for i in (-1, 1) for y in a["filas"]], -Z,
                    {"diametro": v["diametro"], "classe": mc.dg.classe_do_parafuso(v_)})
        return ch
    a, t = placa(v, v_), v["t_placa"]
    na_ponta = e.largura / 2
    f.chapa(f"{nome}PL{k}", e.ponto(meio, p.lado * (na_ponta + t / 2000), pe), e.d, Z, [(-a.meia, 0.0), (a.meia, 0.0), (a.meia, a.alto), (-a.meia, a.alto)], t, aco)
    f.soldar(f"{nome}SM{k}", ch, [f"{nome}PL{k}"], {"perna": v["perna"], "lados": ps.DOIS_LADOS})
    dentro = na_ponta - v_["espessura"] / 1000
    f.chapa(f"{nome}PD{k}", e.ponto(meio, p.lado * (dentro - a.t_dentro / 2000), pe), e.d, Z, [(-a.meia, 0.0), (a.meia, 0.0), (a.meia, a.de_dentro), (-a.meia, a.de_dentro)], a.t_dentro, aco)
    f.parafusar(f"{nome}PM{k}", [e.ponto(meio + i * a.coluna / 1000, p.lado * (na_ponta + t / 1000), pe + z / 1000) for i in (-1, 1) for z in a.filas], -fora,
                {"diametro": v["diametro"], "classe": "ASTM A325"})
    f.soldar(f"{nome}SP{k}", escada.criadas[f"DG{g.k}{'E' if p.lado > 0 else 'D'}"], [f"{nome}PD{k}"], {"perna": 0.0, "lados": ps.UM_LADO})
    return ch


def na_prancha(v: dict) -> dict:
    """mm, da placa deitada embaixo da prancha: filas de parafusos a partir da ponta dela, coluna, metade da largura e o que passa do montante para fora."""
    from estructo.aco.conferencia_modelo import raio_da_chave
    from estructo.aco.fabricacao import PARAFUSOS
    d, poste = PARAFUSOS[v["diametro"]][0], perfil(v["montante"])
    primeira = max(4 * d, raio_da_chave(d) + 5.0)            # NBR 7190-1: borda não carregada; a carga é normal às fibras
    primeira = 5.0 * math.ceil(primeira / 5.0 - 1e-9)
    coluna = 5.0 * math.ceil((poste.b / 2 + 2 * d) / 5.0)
    if coluna > MEIA_NA_MADEIRA - 25.0:
        raise ConjuntoInvalido("o montante é largo demais para a placa embaixo da prancha")
    return {"t": max(v["t_placa"], NA_MADEIRA), "filas": (primeira, primeira + ENTRE_NA_MADEIRA), "coluna": coluna, "meia": MEIA_NA_MADEIRA, "dentro": primeira + ENTRE_NA_MADEIRA + 30.0,
            "passa": 10.0}


def nervuras(saida, panos_de_cada: list, v: dict) -> None:
    """Embaixo do piso de cada degrau de aço com montante, uma nervura só, de placa a placa; sem montante do outro lado, até a outra chapa da ponta."""
    por_degrau: dict[int, list] = {}
    for nome, pano in panos_de_cada:
        p = pano.apoios[0].na_ponta
        if p is None or p.madeira:
            continue
        for k, g in enumerate(dos_montantes(p.r, v["vao_escada"]), 1):
            por_degrau.setdefault(g.k, []).append((nome, k, p, g))
    f = saida.feito
    for lista in por_degrau.values():
        _n, _k, p, g = lista[0]
        r, v_ = p.r, p.v
        s, alto, sob = r.s, mc.frente(v_) / 1000, mc._piso(v_) / 1000 + SOB_O_PISO  # noqa: SLF001
        a = placa(v, v_)
        ate = {x.lado: s.largura / 2 - v_["espessura"] / 1000 - a.t_dentro / 1000 for _n, _k, x, _g in lista}
        yd, ye = -ate.get(-1, s.largura / 2 - v_["espessura"] / 1000), ate.get(1, s.largura / 2 - v_["espessura"] / 1000)
        no_assento = mc.REBAIXO + r.ts                       # o assento do suporte fica entre as frentes, e a nervura assenta nele
        larg, folga, cima, pe = r.larg / 2, 0.005, alto - sob, g.z - alto
        contorno = [(yd, 0.0), (-larg - folga, 0.0), (-larg - folga, no_assento), (larg + folga, no_assento), (larg + folga, 0.0), (ye, 0.0), (ye, cima), (yd, cima)]
        chave = f"NV{g.k}"
        f.chapa(chave, s.ponto(r.meio(g), 0.0, pe), s.w, Z, [(1000 * y, 1000 * z) for y, z in contorno], T_NERVURA, v["aco"])
        das_placas = [f"{nome}PD{k}" for nome, k, _p, _g in lista]
        f.soldar(f"SN{g.k}", chave, das_placas, {"perna": a.perna, "lados": ps.DOIS_LADOS})
        f.soldar(f"SV{g.k}", chave, [p.escada.criadas[f"AS{g.k}"]], {"perna": 0.0, "lados": ps.DOIS_LADOS})

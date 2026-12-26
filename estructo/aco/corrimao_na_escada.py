"""AS.5i: a força no corrimão que passa pela escada metálica até o pé e o topo (D-3723). Sem Qt.

O quadro (`quadro_da_escada`) dá os esforços na longarina, nos degraus e nas travessas. O modelo de cascas de `tools/bench/cascas_do_corrimao.py` diz quanto
falta nele: a alma se deforma entre o montante e o degrau."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import contencao_degraus as cg
from estructo.aco import ligacoes as lg
from estructo.aco import quadro_da_escada as qe
from estructo.aco.barras import Passo
from estructo.aco.ligacoes import Conferencia
from estructo.aco.ligacoes_escada import cordao, eletrodo
from estructo.aco.materiais import GAMA_A1, Aco

DAS_CASCAS = 1.15                                            # tensões e momentos do quadro ficam até 14 % abaixo das cascas junto do montante
NA_ALMA = 0.5                                                # parte do momento do montante que gira, em torno da vertical, os degraus vizinhos
PSI0 = 0.7                                                   # NBR 8681, Tabela 6: a ação variável que não é a principal
PERTO = 0.01                                                 # m: nós mais juntos que isto viram um


@dataclass(frozen=True)
class Montante:
    lado: float                                              # +1: longarina da esquerda de quem sobe
    x: float                                                 # m do pé
    y: float                                                 # m do eixo da escada
    leva: float                                              # m de corrimão
    altura: float                                            # m do pé da escada ao corrimão


@dataclass(frozen=True)
class Esforcos:
    """Os maiores, com a força de cálculo `q` por metro de corrimão, já com `DAS_CASCAS`."""
    tensao: float                                            # MPa, na longarina
    degrau: float                                            # kN·m na ponta de um degrau, em torno do rumo da escada
    de_lado: float                                           # em torno da vertical
    corte: float                                             # kN, vertical, na ponta de um degrau
    travessa: float                                          # kN·m na ponta de uma travessa


def montar(s, sec, d: cg.Degrau, no_meio: float, travessas: dict[float, tuple], montantes: list[Montante], solta: bool) -> tuple[qe.Quadro, list, dict]:
    """`s`: a escada resolvida; `no_meio`: m da face de cima do piso ao meio da ligação do degrau; `travessas`: x → (seção, altura do eixo).
    `solta`: o topo anda ao longo da escada."""
    tw, ho = 1000 * sec.tw, 1000 * (sec.h - sec.tf)
    ao_giro = 1 / (1 / cg.rigidez_da_ligacao(d) + 1 / cg.rigidez_da_alma(ho, tw))
    mola, q, linhas = (ao_giro, cg.mola_de_lado(d, ho, tw)), qe.Quadro(), {}
    lisos = [(g.x + (g.comprimento - s.bocel) / 2, g.z - no_meio) for g in s.degraus if not g.patamar]
    x0, x1 = s.nos[0][0], s.nos[-1][0]
    lisos = [(min(x, x1 - PERTO), z) for x, z in lisos]
    firmes, xs = sorted({x for x, _z in s.nos}), []
    for x in sorted({*(x for x, _z in lisos), *travessas, *(min(max(m.x, x0), x1) for m in montantes)}):
        if min(abs(x - y) for y in (*firmes, *xs)) > PERTO:
            xs.append(x)
    xs = sorted((*firmes, *xs))

    def perto(x: float) -> int:
        return int(np.argmin([abs(x - y) for y in xs]))
    face = s.largura / 2                                     # da alma em que o degrau encosta
    ao_centroide = sec.xg if sec.forma != "I" else sec.tw / 2
    for lado in (1.0, -1.0):
        p = qe.Perfil(sec.area, sec.ix, sec.iy, sec.j, sec.cw, lado * sec.x0 if sec.forma != "I" else 0.0)
        ids = [q.no((x, lado * (face + ao_centroide), s.eixo(x))) for x in xs]
        for a, b in zip(ids, ids[1:]):
            rumo = q.nos[b] - q.nos[a]
            comp = float(np.linalg.norm(rumo))
            c, h = rumo[0] / comp, rumo[2] / comp
            q.trechos.append(qe.Trecho(a, b, p, np.array([[c, 0.0, h], [0.0, 1.0, 0.0], [-h, 0.0, c]]), comp))
        q.prender(ids[0], 0, 1, 2, 3)
        q.prender(ids[-1], *(1, 2, 3) if solta else (0, 1, 2, 3))
        linhas[lado] = ids
    eixos = np.array([[0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])          # da direita (−y) para a esquerda

    def ligar(x, z, area, forte, fraca, molas):
        k = perto(x)
        a, b = linhas[-1.0][k], linhas[1.0][k]
        r = [np.array([0.0, lado * face, z]) - q.nos[n] * (0.0, 1.0, 1.0) for lado, n in ((-1.0, a), (1.0, b))]
        q.travessas.append(qe.Travessa(a, b, *r, area, forte, fraca, molas, eixos, s.largura))
    plana = 6 * qe.E_KN / d.vao                              # EI em torno da vertical, da rigidez 6EI/S do degrau sozinho
    de_lado = cg.rigidez_de_lado(d, ho, tw)
    fraca = 1 / (1 / de_lado - 1 / mola[1]) / plana
    area = 1e-6 * (math.prod(cg.portantes(d)) if d.grade else d.largura * d.piso)
    for x, z in lisos:
        ligar(x, z, area, d.inercia, fraca, mola)
    for x, (t, z) in travessas.items():
        ligar(x, z, t.area, t.ix, t.iy, (cg.rigidez_da_alma(ho, tw), math.inf))
    cargas = [(linhas[m.lado][perto(m.x)], m) for m in montantes]
    return q, cargas, linhas


def esforcos(s, sec, d: cg.Degrau, no_meio: float, travessas: dict, montantes: list[Montante], q: float) -> Esforcos:
    """`q`: kN/m de cálculo no corrimão de um lado por vez; o topo solto ou preso ao longo da escada, o pior."""
    pior, n = np.zeros(5), sum(not g.patamar for g in s.degraus)
    for lado in {m.lado for m in montantes}:
        dele = [m for m in montantes if m.lado == lado]
        for solta in (True, False):
            quadro, cargas, _l = montar(s, sec, d, no_meio, travessas, dele, solta)
            r = quadro.resolver([(no, np.array([0.0, q * m.leva, 0.0]), np.array([0.0, m.y, m.altura]) - quadro.nos[no] * (0.0, 1.0, 1.0)) for no, m in cargas])
            meio = len(r.trechos) // 2
            sigma = max(float(qe.tensao(sec, y, r.trechos[i * meio:(i + 1) * meio]).max()) for i, y in enumerate((1.0, -1.0)))
            dos, das = np.abs(r.travessas[:n]), np.abs(r.travessas[n:])
            pior = np.maximum(pior, (sigma, dos[..., 4].max(), dos[..., 5].max(), dos[..., 2].max(), das[..., 4].max() if len(das) else 0.0))
    # do meio da alma: o binário com que o montante a dobra empurra o degrau vizinho por um canto
    local = NA_ALMA * max(q * m.leva * (m.altura - s.eixo(m.x)) for m in montantes)
    sigma, md, lado_, corte, travessa = (float(DAS_CASCAS * x) for x in pior)
    return Esforcos(sigma, md, lado_ + local, corte, travessa)


def conferir(e: Esforcos, sec, fy_da_longarina: float, no_portico: float, variavel: float, d: cg.Degrau, w: float, w_na_ponta: float, md: float, reacao: tuple[float, float],
             travessa: tuple | None, aco: Aco) -> list[Conferencia]:
    """`no_portico`: aproveitamento da longarina à flexão com axial; `variavel`: a parte da sobrecarga nele. `w` e `w_na_ponta`: m³ do degrau no vão e do
    que chega à ligação; `md`: kN·m das outras cargas no vão; `reacao`: kN (permanente, variável) numa ponta do degrau. `travessa`: (seção, fy, momento no
    pórtico, espessura da alma dela)."""
    fy, saida = fy_da_longarina / GAMA_A1, []
    extra = e.tensao / fy
    saida.append(Conferencia("Longarina com a força no corrimão", "5.5.2.3", max(no_portico + PSI0 * extra, no_portico * (1 - (1 - PSI0) * variavel) + extra), 1.0, "", passos=(
        Passo("aproveitamento no pórtico", no_portico), Passo("parte da sobrecarga", variavel), Passo("σ da força no corrimão", e.tensao, "MPa"), Passo("fy", fy_da_longarina, "MPa"),
        Passo("ψ0", PSI0, "", "NBR 8681"))))
    rd = aco.fy * 1000 / GAMA_A1
    saida.append(max((Conferencia("Flexão do degrau", "5.4.2", m, r * rd, "kN·m", passos=(Passo("M do corrimão na ponta", e.degrau, "kN·m"), Passo("M das outras cargas", md, "kN·m"),
                                                                                        Passo("W", r * 1e6, "cm³")))
                      for m, r in ((e.degrau + md, w), (e.degrau, w_na_ponta))), key=lambda c: c.aproveitamento))
    fora, tw = cg.fora_do_centro(sec), 1000 * sec.tw
    for a, b in ((1.0, PSI0), (PSI0, 1.0)):                  # a principal: o corrimão ou a sobrecarga
        v = reacao[0] + b * reacao[1]
        for c in cg.da_ligacao(d, a * e.degrau + v * fora, a * e.de_lado, aco, tw, fy_da_longarina, v + a * e.corte):
            saida.append(replace(c, passos=(Passo("M do corrimão", e.degrau, "kN·m"), Passo("da reação fora do centro", v * fora, "kN·m"), *c.passos)))
    if travessa is not None:
        t, fy_dela, do_piso = travessa
        m = e.travessa + do_piso
        saida.append(Conferencia("Flexão da travessa", "5.4.2", m, t.wx * fy_dela * 1000 / GAMA_A1, "kN·m", passos=(
            Passo("M do corrimão", e.travessa, "kN·m"), Passo("M do piso", do_piso, "kN·m"), Passo("W", t.wx * 1e6, "cm³"))))
        linha = 1e6 * (t.b * t.h + t.h ** 2 / 6)             # mm²: um filete só, por fora das mesas e da alma
        saida.append(cordao("Solda da travessa", 1e6 * m / linha, lg.perna_minima(1000 * min(t.tw, sec.tw)), eletrodo("E70XX"), Passo("M", m, "kN·m"), Passo("W da linha", linha, "mm²")))
    return saida

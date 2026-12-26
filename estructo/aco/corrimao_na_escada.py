"""AS.5i: a força no corrimão que passa pela escada metálica até o pé e o topo (D-3723). Sem Qt.

O quadro (`quadro_da_escada`) dá os esforços na longarina, nos degraus e nas travessas. O modelo de cascas de `tools/bench/cascas_do_corrimao.py` diz quanto
falta nele: a alma se deforma entre o montante e o degrau."""
from __future__ import annotations

import itertools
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

DAS_CASCAS = 1.20                                            # tensões e momentos do quadro ficam até 17 % abaixo das cascas junto do montante
EM_POUCOS, POUCOS = 1.40, 6                                  # as tensões na escada com menos degraus que isto: até 38 %
CONCENTRA = 0.40                                             # o que falta ao momento do degrau perto do montante com as frentes soldadas nas pontas
NA_ALMA = 0.6                                                # parte do momento do montante que gira, em torno da vertical, os degraus vizinhos
PSI0 = 0.7                                                   # NBR 8681, Tabela 6: a ação variável que não é a principal
FIRME = 1e7                                                  # kN/m e kN·m/rad: solda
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
    """Os maiores, com a força de cálculo `q` por metro de corrimão, já com os fatores das cascas."""
    tensao: float                                            # MPa, na longarina
    degrau: float                                            # kN·m na ponta de um degrau, em torno do rumo da escada
    ultimo: float                                            # o mesmo, no último degrau
    de_lado: float                                           # em torno da vertical
    ultimo_de_lado: float
    local: float                                             # também, só da alma que se dobra junto do montante
    corte: float                                             # kN, vertical, na ponta de um degrau
    travessa: float                                          # kN·m na ponta de uma travessa, na vertical
    travessa_de_lado: float
    travessa_corte: float                                    # kN, vertical
    na_solda: float                                          # kN na ponta dela, de través e ao longo da escada, com o piso do patamar


def montar(s, sec, d: cg.Degrau, no_meio: float, travessas: dict[float, tuple], montantes: list[Montante], solta: bool) -> tuple[qe.Quadro, list, dict]:
    """`s`: a escada resolvida; `no_meio`: m da face de cima do piso ao meio da ligação do degrau; `travessas`: x → (seção, altura do eixo).
    `solta`: o topo anda ao longo da escada."""
    tw, ho = 1000 * sec.tw, 1000 * (sec.h - sec.tf)
    ao_giro = 1 / (1 / cg.rigidez_da_ligacao(d) + 1 / cg.rigidez_da_alma(ho, tw))
    q, linhas, lance, lances = qe.Quadro(), {}, [], []
    for g in s.degraus:
        if g.patamar or not lance:
            lances.append(lance := [])
        if not g.patamar:
            lance.append(g)
    lisos = [(g.x + (g.comprimento - s.bocel) / 2, g.z - no_meio) for lance in lances for g in lance]
    molas = [(ao_giro, cg.mola_de_lado(d, ho, tw, cg.com_os_vizinhos(d.entre or 2 * d.largura / 3, ho, 1000 * math.hypot(s.p, s.e), math.atan2(s.e, s.p), k, len(lance) - 1 - k)))
             for lance in lances for k in range(len(lance))]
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

    def ate(x, lado, z):                                      # o nó da longarina e o braço dele ao ponto da alma
        n = linhas[lado][perto(x)]
        return n, np.array([0.0, lado * face, z]) - q.nos[n] * (0.0, 1.0, 1.0)
    # a inércia em torno da vertical: a do piso ou, na grade, a que dá a rigidez dela, 6EI/S
    fraca = d.vao ** 2 * cg.corte_da_grade(d.grade, d.largura) / 2 / (6 * qe.E_KN) if d.grade else d.piso * d.largura ** 3 / 12 * 1e-12
    area = 1e-6 * (math.prod(cg.portantes(d)) if d.grade else d.largura * d.piso)
    empurra = cg.alma_empurrada(ho, tw, d.entre or d.largura)
    for (x, z), mola in zip(lisos, molas):
        (a, ra), (b, rb) = ate(x, -1.0, z), ate(x, 1.0, z)
        q.travessas.append(qe.Travessa(a, b, ra, rb, area, d.inercia, fraca, mola, eixos, s.largura, empurra))
    na_alma, pontas = cg.rigidez_da_alma(ho, tw), {}
    for x, (t, z) in travessas.items():                      # as pontas são nós: o piso do patamar se prende a elas
        for lado in (-1.0, 1.0):
            n, r = ate(x, lado, z)
            pontas[x, lado] = q.no((xs[perto(x)], lado * face, z))
            q.prender(pontas[x, lado], 6)                    # não tem empenamento
            q.molas.append(qe.Mola(n, pontas[x, lado], r, (FIRME, cg.alma_empurrada(ho, tw), FIRME, na_alma, FIRME, na_alma)))
        q.travessas.append(qe.Travessa(pontas[x, -1.0], pontas[x, 1.0], np.zeros(3), np.zeros(3), t.area, t.ix, t.iy, (math.inf, math.inf), eixos, s.largura))
    corte = cg.corte_da_grade(d.grade, 1000 * s.largura) if d.grade else qe.G_KN * d.t / 1000 * s.largura
    for g in s.degraus:
        dele = sorted(x for x in travessas if g.patamar and g.x <= x <= g.x + g.comprimento)
        for a, b in zip(dele, dele[1:]):
            q.paineis.append(qe.Painel([(pontas[x, lado], np.zeros(3), x, lado * face) for x in (a, b) for lado in (1.0, -1.0)], corte))
    cargas = [(linhas[m.lado][perto(m.x)], m) for m in montantes]
    return q, cargas, linhas


def esforcos(s, sec, d: cg.Degrau, no_meio: float, travessas: dict, montantes: list[Montante], q: float, livres: tuple[bool, bool] = (False, False)) -> Esforcos:
    """`q`: kN/m de cálculo no corrimão de um lado por vez, o pior dos quadros com o topo solto ou preso ao longo da escada e as longarinas presas ao
    giro nas pontas ou não. Presas, dão as tensões; soltas, os degraus levam a torção toda, que é o que as cascas mostram perto das pontas, onde a alma se
    dobra e a longarina não a leva até o apoio. `livres`: o pé e o topo que não têm ligação capaz de prender o giro; são mais um quadro, com as tensões."""
    pior, n = np.zeros(10), sum(not g.patamar for g in s.degraus)
    for lado in {m.lado for m in montantes}:
        dele = [m for m in montantes if m.lado == lado]
        for solta, giram in itertools.product((True, False), dict.fromkeys(((False, False), livres, (True, True)))):
            quadro, cargas, linhas = montar(s, sec, d, no_meio, travessas, dele, solta)
            quadro.soltar_o_giro([ids[i] for ids in linhas.values() for i, gira in zip((0, -1), giram) if gira])
            r = quadro.resolver([(no, np.array([0.0, q * m.leva, 0.0]), np.array([0.0, m.y, m.altura]) - quadro.nos[no] * (0.0, 1.0, 1.0)) for no, m in cargas])
            meio = len(r.trechos) // 2
            sigma = 0.0 if all(giram) and giram != livres else max(float(qe.tensao(sec, y, r.trechos[i * meio:(i + 1) * meio]).max()) for i, y in enumerate((1.0, -1.0)))
            dos, das = np.abs(r.travessas[:n]), np.abs(r.travessas[n:])
            pior = np.maximum(pior, (sigma, dos[..., 4].max(), dos[-1, :, 4].max(), dos[..., 5].max(), dos[-1, :, 5].max(), dos[..., 2].max(), *(
                (das[..., 4].max(), das[..., 5].max(), das[..., 2].max(), np.hypot(r.molas[:, 0], r.molas[:, 1]).max()) if len(das) else (0.0, 0.0, 0.0, 0.0))))
    # do meio da alma: o binário com que o montante a dobra empurra o degrau vizinho por um canto
    local = NA_ALMA * max(q * m.leva * (m.altura - s.eixo(m.x)) for m in montantes)
    pior[1:] *= DAS_CASCAS
    pior[0] *= DAS_CASCAS if n >= POUCOS else EM_POUCOS
    sigma, md, ultimo, de_lado, ultimo_de_lado, corte, travessa, deitada, em_pe, na_solda = map(float, pior)
    return Esforcos(sigma, md, ultimo, de_lado, ultimo_de_lado, local, corte, travessa, deitada, em_pe, na_solda)


def conferir(e: Esforcos, sec, fy_da_longarina: float, no_portico: float, variavel: float, d: cg.Degrau, w: float, w_na_ponta: float, md: float,
             concentrada: tuple[float, float, float], reacao: tuple[float, float],
             travessa: tuple | None, aco: Aco, ultimo: cg.Degrau) -> list[Conferencia]:
    """`no_portico`: aproveitamento da longarina à flexão com axial; `variavel`: a parte da sobrecarga nele. `w` e `w_na_ponta`: m³ do degrau no vão e do
    que chega à ligação; `md`: kN·m das outras cargas no vão; `concentrada`: (kN·m da permanente, da força de 2,5 kN no meio, W da faixa que a leva); `reacao`: kN (permanente, variável) numa ponta do degrau. `travessa`: (seção, fy, momento no
    pórtico). `ultimo`: o último degrau, mais estreito nas pontas por causa da ligação do topo."""
    fy, saida = fy_da_longarina / GAMA_A1, []
    extra = e.tensao / fy
    saida.append(Conferencia("Longarina com a força no corrimão", "5.5.2.3", max(no_portico + PSI0 * extra, no_portico * (1 - (1 - PSI0) * variavel) + extra), 1.0, "", passos=(
        Passo("aproveitamento no pórtico", no_portico), Passo("parte da sobrecarga", variavel), Passo("σ da força no corrimão", e.tensao, "MPa"), Passo("fy", fy_da_longarina, "MPa"),
        Passo("ψ0", PSI0, "", "NBR 8681"))))
    rd = aco.fy * 1000 / GAMA_A1
    # no meio do vão, a metade do momento da ponta, porque na outra ele é quase zero, repartida pela largura toda
    fixa, forca, da_faixa = concentrada
    no_meio = e.degrau / 2 * da_faixa / w
    saida.append(max((Conferencia("Flexão do degrau", "5.4.2", m, r * rd, "kN·m", passos=(Passo("M do corrimão na ponta", e.degrau, "kN·m"), Passo("o que entra dele na seção", m - outras, "kN·m"), Passo("M das outras cargas", outras, "kN·m"),
                                                                                        Passo("W", r * 1e6, "cm³")))
                      for m, outras, r in ((e.degrau + md, md, w), (e.degrau, 0.0, w_na_ponta), (fixa + forca + PSI0 * no_meio, fixa + forca, da_faixa),
                                           (fixa + PSI0 * forca + no_meio, fixa + PSI0 * forca, da_faixa))), key=lambda c: c.aproveitamento))
    fora, tw = cg.fora_do_centro(sec), 1000 * sec.tw
    for (qual, m, de_lado), (a, b) in itertools.product(((d, e.degrau, e.de_lado), (ultimo, e.ultimo, e.ultimo_de_lado)), ((1.0, PSI0), (PSI0, 1.0))):          # a principal: o corrimão ou a sobrecarga
        v, concentra = reacao[0] + b * reacao[1], CONCENTRA * m if d.fechado else 0.0
        for c in cg.da_ligacao(qual, a * m + v * fora, a * de_lado, aco, tw, fy_da_longarina, v + a * e.corte, (a * concentra, a * e.local)):
            saida.append(replace(c, passos=(Passo("M do corrimão", m, "kN·m"), Passo("da reação fora do centro", v * fora, "kN·m"), *c.passos)))
    if travessa is not None:
        t, fy_dela, do_piso = travessa
        m, rd = e.travessa + do_piso, fy_dela * 1000 / GAMA_A1
        saida.append(Conferencia("Flexão da travessa", "5.5.1.2", m / (t.wx * rd) + e.travessa_de_lado / (t.wy * rd), 1.0, "", passos=(
            Passo("M do corrimão", e.travessa, "kN·m"), Passo("M do piso", do_piso, "kN·m"), Passo("W", t.wx * 1e6, "cm³"), Passo("M de lado", e.travessa_de_lado, "kN·m"),
            Passo("W de lado", t.wy * 1e6, "cm³"))))
        # um filete só, por fora das mesas e da alma: a linha em U à flexão nos dois rumos, mais as forças
        linha, comprimento, xc = 1e6 * (t.b * t.h + t.h ** 2 / 6), 1000 * (2 * t.b + t.h), t.b ** 2 / (2 * t.b + t.h)
        deitada = 1e6 * (2 * (t.b ** 3 / 12 + t.b * (t.b / 2 - xc) ** 2) + t.h * xc ** 2) / (t.b - xc)
        corte = e.travessa_corte + 4 * do_piso / d.vao
        # o piso na ponta: a travessa presa à alma, que gira; a mola é dez vezes a da norma, mais firme do que as cascas mostram
        mola = 10 * cg.rigidez_da_alma(1000 * (sec.h - sec.tf), tw)
        m = e.travessa + do_piso * 2 / 3 / (1 + 2 * qe.E_KN * t.ix / (mola * d.vao))
        saida.append(cordao("Solda da travessa", math.hypot(1e6 * m / linha + 1e6 * e.travessa_de_lado / deitada + 1000 * e.na_solda / comprimento, 1000 * corte / comprimento), lg.perna_minima(1000 * min(t.tw, sec.tw)), eletrodo("E70XX"),
                            Passo("M", m, "kN·m"), Passo("W da linha", linha, "mm²"), Passo("M de lado", e.travessa_de_lado, "kN·m"), Passo("W da linha, de lado", deitada, "mm²"), Passo("V", corte, "kN"), Passo("força no plano do piso", e.na_solda, "kN"), Passo("comprimento", comprimento, "mm")))
    return saida

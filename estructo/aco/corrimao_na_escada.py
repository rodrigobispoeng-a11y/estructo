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
APERTOS = (0.1, 0.25, 0.5, 1.0, 2.0, 4.0)                   # vezes a rigidez calculada da ligação com cantoneiras: da folga nos furos ao parafuso que aperta (D-4343)
FRAGEIS = ("Parafuso", "Solda", "Piso puxado", "Arruela", "Flexão da prancha")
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
    ultimo: tuple[float, float]                              # o mesmo, no último degrau: na ponta da direita e na da esquerda de quem sobe
    de_lado: float                                           # em torno da vertical
    ultimo_de_lado: tuple[float, float]
    local: float                                             # também, só da alma que se dobra junto do montante
    corte: float                                             # kN, vertical, na ponta de um degrau
    travessa: float                                          # kN·m na ponta de uma travessa, na vertical
    travessa_de_lado: float
    travessa_corte: float                                    # kN, vertical
    na_solda: float                                          # kN na ponta dela, de través e ao longo da escada, com o piso do patamar
    puxa: float = 0.0                                        # kN ao longo de um degrau


def montar(s, sec, d: cg.Degrau, no_meio: float, travessas: dict[float, tuple], montantes: list[Montante], solta: bool,
           ultimo: tuple[cg.Degrau, cg.Degrau] | None = None) -> tuple[qe.Quadro, list, dict]:
    """`s`: a escada resolvida; `no_meio`: m da face de cima do piso ao meio da ligação do degrau; `travessas`: x → (seção, altura do eixo).
    `solta`: o topo anda ao longo da escada; `ultimo`: as pontas da direita e da esquerda do último degrau, com a mola da largura de cada uma."""
    tw, ho = 1000 * sec.tw, 1000 * (sec.h - sec.tf)

    def mola(de: cg.Degrau, antes: int, depois: int) -> tuple[float, float]:
        return (1 / (1 / cg.rigidez_da_ligacao(de) + 1 / cg.rigidez_da_alma(ho, tw)),
                cg.mola_de_lado(de, ho, tw, cg.com_os_vizinhos(de.entre or 2 * de.largura / 3, ho, 1000 * math.hypot(s.p, s.e), math.atan2(s.e, s.p), antes, depois)))
    q, linhas, lance, lances = qe.Quadro(), {}, [], []
    for g in s.degraus:
        if g.patamar or not lance:
            lances.append(lance := [])
        if not g.patamar:
            lance.append(g)
    lisos = [(g.x + (g.comprimento - s.bocel) / 2, g.z - no_meio) for lance in lances for g in lance]
    molas = [(mola(d, k, len(lance) - 1 - k),) * 2 for lance in lances for k in range(len(lance))]
    if ultimo and lances[-1]:
        molas[-1] = tuple(mola(de, len(lances[-1]) - 1, 0) for de in ultimo)
    x0, x1 = s.nos[0][0], min(s.fim(1), s.fim(-1))
    lisos = [(min(x, x1 - PERTO), z) for x, z in lisos]
    firmes, xs = sorted({x for x, _z in s.nos}), []
    for x in sorted({*(x for x, _z in lisos), *travessas, *(min(max(m.x, x0), s.fim(int(m.lado))) for m in montantes)}):
        if min(abs(x - y) for y in (*firmes, *xs)) > PERTO:
            xs.append(x)
    xs = sorted((*firmes, *xs))
    # na chegada de viés, cada longarina acaba no seu x
    de = {lado: [*(x for x in xs if x < s.fim(int(lado)) - PERTO), s.fim(int(lado))] for lado in (1.0, -1.0)}

    def perto(x: float, lado: float) -> int:
        return int(np.argmin([abs(x - y) for y in de[lado]]))
    face = s.largura / 2                                     # da alma em que o degrau encosta
    ao_centroide = sec.xg if sec.forma != "I" else sec.tw / 2
    for lado in (1.0, -1.0):
        p = qe.Perfil(sec.area, sec.ix, sec.iy, sec.j, sec.cw, lado * sec.x0 if sec.forma != "I" else 0.0)
        ids = [q.no((x, lado * (face + ao_centroide), s.eixo(x))) for x in de[lado]]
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
        n = linhas[lado][perto(x, lado)]
        return n, np.array([0.0, lado * face, z]) - q.nos[n] * (0.0, 1.0, 1.0)
    # a inércia em torno da vertical: a do piso ou, na grade, a que dá a rigidez dela, 6EI/S
    fraca = d.vao ** 2 * cg.corte_da_grade(d.grade, d.largura) / 2 / (6 * qe.E_KN) if d.grade else d.relativa * d.piso * d.largura ** 3 / 12 * 1e-12
    area = 1e-6 * (math.prod(cg.portantes(d)) if d.grade else d.relativa * d.largura * d.piso)
    empurra = cg.alma_empurrada(ho, tw, d.entre or d.largura)
    for (x, z), (da_direita, da_esquerda) in zip(lisos, molas):
        (a, ra), (b, rb) = ate(x, -1.0, z), ate(x, 1.0, z)
        q.travessas.append(qe.Travessa(a, b, ra, rb, area, d.inercia, fraca, da_direita, eixos, s.largura, empurra, da_esquerda))
    na_alma, pontas = cg.rigidez_da_alma(ho, tw), {}
    for x, (t, z) in travessas.items():                      # as pontas são nós: o piso do patamar se prende a elas
        for lado in (-1.0, 1.0):
            n, r = ate(x, lado, z)
            pontas[x, lado] = q.no((de[lado][perto(x, lado)], lado * face, z))
            q.prender(pontas[x, lado], 6)                    # não tem empenamento
            q.molas.append(qe.Mola(n, pontas[x, lado], r, (FIRME, cg.alma_empurrada(ho, tw), FIRME, na_alma, FIRME, na_alma)))
        q.travessas.append(qe.Travessa(pontas[x, -1.0], pontas[x, 1.0], np.zeros(3), np.zeros(3), t.area, t.ix, t.iy, (math.inf, math.inf), eixos, s.largura))
    corte = cg.corte_da_grade(d.grade, 1000 * s.largura) if d.grade else qe.G_KN * d.t / 1000 * s.largura
    for g in s.degraus:
        dele = sorted(x for x in travessas if g.patamar and g.x <= x <= g.x + g.comprimento)
        for a, b in zip(dele, dele[1:]):
            q.paineis.append(qe.Painel([(pontas[x, lado], np.zeros(3), x, lado * face) for x in (a, b) for lado in (1.0, -1.0)], corte))
    cargas = [(linhas[m.lado][perto(m.x, m.lado)], m) for m in montantes]
    return q, cargas, linhas


def esforcos(s, sec, d: cg.Degrau, no_meio: float, travessas: dict, montantes: list[Montante], q: float, livres: tuple[bool, bool] = (False, False),
             ultimo: tuple[cg.Degrau, cg.Degrau] | None = None) -> Esforcos:
    """`q`: kN/m de cálculo no corrimão de um lado por vez, o pior dos quadros com o topo solto ou preso ao longo da escada e as longarinas presas ao
    giro nas pontas ou não. Presas, dão as tensões; soltas, os degraus levam a torção toda, que é o que as cascas mostram perto das pontas, onde a alma se
    dobra e a longarina não a leva até o apoio. `livres`: o pé e o topo que não têm ligação capaz de prender o giro; são mais um quadro, com as tensões."""
    pior, n = np.zeros(13), sum(not g.patamar for g in s.degraus)
    for lado in {m.lado for m in montantes}:
        dele = [m for m in montantes if m.lado == lado]
        for solta, giram in itertools.product((True, False), dict.fromkeys(((False, False), livres, (True, True)))):
            quadro, cargas, linhas = montar(s, sec, d, no_meio, travessas, dele, solta, ultimo)
            quadro.soltar_o_giro([ids[i] for ids in linhas.values() for i, gira in zip((0, -1), giram) if gira])
            r = quadro.resolver([(no, np.array([0.0, q * m.leva, 0.0]), np.array([0.0, m.y, m.altura]) - quadro.nos[no] * (0.0, 1.0, 1.0)) for no, m in cargas])
            meio = len(linhas[1.0]) - 1                      # os trechos da longarina da esquerda vêm antes
            sigma = 0.0 if all(giram) and giram != livres else max(float(qe.tensao(sec, y, dela).max()) for y, dela in ((1.0, r.trechos[:meio]), (-1.0, r.trechos[meio:])))
            dos, das = np.abs(r.travessas[:n]), np.abs(r.travessas[n:])
            pior = np.maximum(pior, (sigma, dos[..., 4].max(), *dos[-1, :, 4], dos[..., 5].max(), *dos[-1, :, 5], dos[..., 2].max(), *(
                (das[..., 4].max(), das[..., 5].max(), das[..., 2].max(), np.hypot(r.molas[:, 0], r.molas[:, 1]).max()) if len(das) else (0.0, 0.0, 0.0, 0.0)), dos[..., 0].max()))
    # do meio da alma: o binário com que o montante a dobra empurra o degrau vizinho por um canto
    local = 0.0 if d.fmd else NA_ALMA * max(q * m.leva * (m.altura - s.eixo(m.x)) for m in montantes)
    pior[1:] *= DAS_CASCAS
    pior[0] *= DAS_CASCAS if n >= POUCOS else EM_POUCOS
    sigma, md, d4, e4, de_lado, d5, e5, corte, travessa, deitada, em_pe, na_solda, puxa = map(float, pior)
    return Esforcos(sigma, md, (d4, e4), de_lado, (d5, e5), local, corte, travessa, deitada, em_pe, na_solda, puxa)


def do_melhor_quadro(quadros: list[list[Conferencia]]) -> list[Conferencia]:
    """As verificações com cada rigidez da ligação do degrau. As chapas, as cantoneiras e as longarinas escoam antes de romper: basta um quadro em equilíbrio em que todas passem
    (teorema estático da análise limite), e fica o menos solicitado. Os parafusos, as soldas, o piso puxado por eles e a madeira têm de passar em todos (D-4343)."""
    def fragil(c: Conferencia) -> bool:
        return c.titulo.startswith(FRAGEIS)
    melhor = min(quadros, key=lambda q: max((c.aproveitamento for c in q if not fragil(c)), default=0.0))
    return [c for c in melhor if not fragil(c)] + [c for q in quadros for c in q if fragil(c)]


def conferir(e: Esforcos, sec, fy_da_longarina: float, no_portico: float, variavel: float, d: cg.Degrau, w: float, w_na_ponta: float, md: float,
             concentrada: tuple[float, float, float], reacao: tuple[float, float],
             travessa: tuple | None, aco: Aco, ultimo: tuple[cg.Degrau, cg.Degrau]) -> list[Conferencia]:
    """`no_portico`: aproveitamento da longarina à flexão com axial; `variavel`: a parte da sobrecarga nele. `w` e `w_na_ponta`: m³ do degrau no vão e do
    que chega à ligação; `md`: kN·m das outras cargas no vão; `concentrada`: (kN·m da permanente, da força de 2,5 kN no meio, W da faixa que a leva); `reacao`: kN (permanente, variável) numa ponta do degrau. `travessa`: (seção, fy, momento no
    pórtico). `ultimo`: as pontas da direita e da esquerda do último degrau, mais
    estreitas por causa da ligação do topo e, na chegada de viés, uma diferente da outra."""
    fy, saida = fy_da_longarina / GAMA_A1, []
    extra = e.tensao / fy
    saida.append(Conferencia("Longarina com a força no corrimão", "5.5.2.3", max(no_portico + PSI0 * extra, no_portico * (1 - (1 - PSI0) * variavel) + extra), 1.0, "", passos=(
        Passo("aproveitamento no pórtico", no_portico), Passo("parte da sobrecarga", variavel), Passo("σ da força no corrimão", e.tensao, "MPa"), Passo("fy", fy_da_longarina, "MPa"),
        Passo("ψ0", PSI0, "", "NBR 8681"))))
    rd = aco.fy * 1000 / GAMA_A1
    # no meio do vão, a metade do momento da ponta, porque na outra ele é quase zero, repartida pela largura toda
    fixa, forca, da_faixa = concentrada
    no_meio = e.degrau / 2 * da_faixa / w
    saida.append(max((Conferencia(*(("Flexão da prancha", "NBR 7190-1, 6.3") if d.fmd else ("Flexão do degrau", "5.4.2")), m, r * rd, "kN·m", passos=(Passo("M do corrimão na ponta", e.degrau, "kN·m"), Passo("o que entra dele na seção", m - outras, "kN·m"), Passo("M das outras cargas", outras, "kN·m"),
                                                                                        Passo("W", r * 1e6, "cm³")))
                      for m, outras, r in ((e.degrau + md, md, w), (e.degrau, 0.0, w_na_ponta), (fixa + forca + PSI0 * no_meio, fixa + forca, da_faixa),
                                           (fixa + PSI0 * forca + no_meio, fixa + PSI0 * forca, da_faixa))), key=lambda c: c.aproveitamento))
    fora, tw = cg.fora_do_centro(sec), 1000 * sec.tw
    for (qual, m, de_lado), (a, b) in itertools.product(((d, e.degrau, e.de_lado), *zip(ultimo, e.ultimo, e.ultimo_de_lado)), ((1.0, PSI0), (PSI0, 1.0))):          # a principal: o corrimão ou a sobrecarga
        v, concentra = reacao[0] + b * reacao[1], CONCENTRA * m if d.fechado else 0.0
        for c in cg.da_ligacao(qual, a * m + v * fora, a * de_lado, aco, tw, fy_da_longarina, v + a * e.corte, (a * concentra, a * e.local), a * e.puxa):
            saida.append(replace(c, passos=(Passo("M do corrimão", m, "kN·m"), Passo("da reação fora do centro", v * fora, "kN·m"), *c.passos)))
    if d.fmd:                                                # a longarina do corrimão puxa a outra pelos degraus
        saida.append(Conferencia("Parafuso na madeira", "EN 1995-1-1, 8.2.3", e.puxa / 2, d.pino, passos=(Passo("força ao longo do degrau", e.puxa, "kN"),)))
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

"""MET.25v: a parede do tubo, redondo ou retangular, com a chapa em pé soldada ao longo dele: a chapa simples da viga ou a de nó, sem as das mesas (D-4392). Sem Qt.
`v`: o `soldas_do_modelo.Verificador`.

As resistências são as da chapa longitudinal da NBR 16239, Tabelas 21 e 22, as mesmas do nó de treliça com tubo (`parede_do_tubo`, D-3522). As tabelas supõem o tubo contínuo e uma chapa só: junto da
ponta dele, ou de outra peça na mesma parede, a flexão diminui na proporção das linhas de plastificação."""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import alma_fora_do_plano as af
from estructo.aco import cordoes as cd
from estructo.aco import ligacoes as lig
from estructo.aco import parede_do_tubo as pt
from estructo.aco.materiais import GAMA_A1, GAMA_A2
from estructo.aplicacoes import misula_na_alma as na
from estructo.aplicacoes import ponta_rasgada as pr
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.geometria import chapa_na_curva as cc
from estructo.geometria.pecas_de_aco import PrismaDeAco
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf

DE_FRENTE = 0.98                 # cosseno: a chapa está em pé ao longo do tubo e de frente para a parede dele
DE_LADO = 0.05                   # do momento plástico de uma faixa da parede: o que passa disso, além da excentricidade da peça ao lado da chapa, deixa a solda sem conta
CHAPA_GROSSA = "Espessura máxima da chapa, para a parede não furar"
DUCTIL = "Solda dos dois lados da chapa, para não romper antes dela ou da parede"
SO_A_CALCULADORA = "os parafusos e a própria chapa se conferem na calculadora de ligações, e não aqui"
SEM_O_TUBO = "a compressão do tubo, que enfraquece a parede dele, não entrou: o pórtico não o tem"
TORCE = "a força fora do plano da chapa a dobra na parede do tubo, e a norma não conta com ela para isso"
INCLINADA = "a chapa não está ao longo do tubo, de frente para a parede dele, e a parede com ela de través ou inclinada não se confere"
SEM_CAMINHO = "a chapa segura uma barra, e o programa não sabe a força que chega a esta solda"
AO_LADO = "outra peça se solda na mesma parede do tubo, na altura da chapa, e a força das duas juntas nela não se confere"


@dataclass(frozen=True)
class _Chapa:
    parede: na.ParedeDoTubo
    face: float                  # m, a de fora da parede, no y dela
    chapa: PrismaDeAco
    s0: float                    # m, o trecho encostado, ao longo do tubo
    s1: float
    passante: bool = False       # atravessa o tubo e se solda nas duas paredes (D-4355)


def _no_y(tubo, Y: np.ndarray) -> na.ParedeDoTubo:
    """A parede do tubo que olha para `Y` ou para o lado contrário."""
    X = tubo.R[:, 0]
    if pf.perfil(tubo.nome).forma == "TC":
        q = np.column_stack([X, Y, np.cross(X, Y)])
        return na.ParedeDoTubo(tubo.id, tubo.origem, q, tubo.secao, tubo.s0, tubo.s1, nome=tubo.nome, real=tubo, redondo=True)
    if abs(Y @ tubo.R[:, 1]) > abs(Y @ tubo.R[:, 2]):
        return na.ParedeDoTubo(tubo.id, tubo.origem, tubo.R, tubo.secao, tubo.s0, tubo.s1, nome=tubo.nome, real=tubo)
    R = np.column_stack([X, tubo.R[:, 2], -tubo.R[:, 1]])
    return na.ParedeDoTubo(tubo.id, tubo.origem, R, tuple((w, -u) for u, w in tubo.secao), tubo.s0, tubo.s1, nome=tubo.nome, real=tubo, virada=True)


def achar(a, b, rs) -> _Chapa | None:
    """A chapa em pé na parede do tubo; None se as duas peças não são isso. `rs`: onde elas se encostam."""
    for tubo, chapa in ((a, b), (b, a)):
        if chapa.nome or not tubo.nome or pf.perfil(tubo.nome).forma not in na.DE_TUBO or not rs or rs[0].quina is not None:
            continue
        X, n = tubo.R[:, 0], rs[0].normal
        if rs[0].rasgada:
            if pr.na_ponta(a, b, rs) is not None:
                return None
            w, trechos = _no_y(tubo, n), [r.poligono.bounds for r in rs]
            return _Chapa(w, na._perfil(w).b / 2000, chapa, min(q[0] for q in trechos), max(q[2] for q in trechos), True)  # noqa: SLF001
        if abs(n @ X) > 0.02 or abs(chapa.R[:, 0] @ np.cross(X, n)) < DE_FRENTE:
            continue
        redondo = pf.perfil(tubo.nome).forma == "TC"
        if redondo and cc.no_plano(a, b, False) is None:
            continue
        cantos = np.array([r.ponto(q) for r in rs for q in r.poligono.exterior.coords])
        w = _no_y(tubo, n)
        s, y, _z = w.local(cantos).T
        face = math.copysign(na._perfil(w).b / 2000, float(y.mean()))  # noqa: SLF001
        if redondo or abs(abs(float(y.mean())) - abs(face)) < na.JUNTO_DA_FACE:
            return _Chapa(w, face, chapa, float(s.min()), float(s.max()))
    return None


def pela_borda(a, b, rs) -> bool:
    """Se a chapa se solda na parede do tubo pela borda dela, em qualquer posição."""
    return any(not chapa.nome and tubo.nome and pf.perfil(tubo.nome).forma in na.DE_TUBO and any(abs(r.normal @ tubo.R[:, 0]) < 0.7 and abs(r.normal @ chapa.R[:, 0]) < 0.7 for r in rs)
               for tubo, chapa in ((a, b), (b, a)))


def leva_barra(v, a, b, rs) -> bool:
    """Se alguma barra se prende na chapa que se solda no tubo pela borda, direto ou por outras chapas, mesmo que a solda lançada não encoste: a nervura da placa de base não tem,
    porque a placa entrega a força ao concreto."""
    if not pela_borda(a, b, rs):
        return False
    tubo, chapa = (a, b) if a.nome else (b, a)
    com, no_concreto = defaultdict(set), {x[0] for x, us in v.de.items() for u in us if len(x) == 2 and (sm.CONCRETO,) in (u.a, u.b)}
    for s in v.e.soldas_metalicas:
        for i in s.secundarias:
            com[s.principal].add(i)
            com[i].add(s.principal)
    for i, furos in v.parafusos_da.items():
        com[i] |= {j for ids, _lugar, _d in furos for j in ids}
    chapas = {c.id for c in v.e.chapas_metalicas}
    visto, fila = {tubo.id, chapa.id}, [chapa.id]
    while fila:
        for i in com[fila.pop()] - visto:
            if i not in chapas:
                return True
            visto.add(i)
            if i not in no_concreto:
                fila.append(i)
    return False


def _livre(v, x: _Chapa) -> float:
    """m, da chapa à ponta do tubo ou ao meio do caminho até a peça mais perto na mesma parede: cada uma fica com a parte dela. `cd.SemConta` se há outra na altura da chapa."""
    if x.passante:                                               # a parede em que sobra menos
        return min(_livre(v, replace(x, passante=False, face=f)) for f in (x.face, -x.face))
    w, lado = x.parede, math.copysign(1.0, x.face)
    pe, topo = v.extremos(w.real)
    longe = [x.s0 - pe, topo - x.s1]
    trechos = []
    linha, mesmos = v.linhas
    for i in mesmos.get(linha.get(w.id), set()) | {w.id}:
        for outra, pontos, normal in v.nas_faces.get(i, ()):
            s, y, z = w.local(pontos).T
            de_frente = abs(float(normal @ w.R[:, 1])) > 0.7 if normal is not None else abs(y.mean()) > abs(z.mean())
            if outra != x.chapa.id and de_frente and lado * y.mean() > 0:
                trechos.append((float(s.min()), float(s.max())))
    for s0, s1 in trechos:
        if s1 < pe or s0 > topo:
            continue
        if (vao := max(s0 - x.s1, x.s0 - s1)) <= 0:
            raise cd.SemConta(AO_LADO)
        longe.append(vao / 2)
    return max(min(longe), 0.0)


def conferir(v, s, a, b, rs, pontas: list[tuple], grupos: list[cd.Grupo], perna: float) -> tuple[list[tuple], str] | None:
    """([(conferência, combinação)], aviso) da parede do tubo com a força das `pontas` de barra que passa pela chapa; None se a solda não é a de uma chapa em pé num tubo ou se nada
    chega a ela."""
    if not pontas:
        return None
    if (x := achar(a, b, rs)) is None:
        if not rs[0].rasgada and pela_borda(a, b, rs) and (lida := v._somar(pontas, rs[0].ponto(rs[0].poligono.centroid.coords[0]))) and max(np.abs(q).max() for q in lida[1:]) >= sm.MIUDO:  # noqa: SLF001
            raise cd.SemConta(INCLINADA)
        return None
    w, p, h = x.parede, na._perfil(x.parede), x.s1 - x.s0  # noqa: SLF001
    centro = w.origem + w.R @ np.array([(x.s0 + x.s1) / 2, 0.0 if x.passante else x.face, float(sm.meio_da_chapa(w, x.chapa)[2])])
    if (lida := v._somar(pontas, centro)) is None:  # noqa: SLF001
        return None                                              # quem chama diz que a barra não está no pórtico
    nomes, F, M = lida
    if max(np.abs(F).max(), np.abs(M).max() / h) < sm.MIUDO:
        return None
    aco, da_chapa, t0, t = v.aco(w.real), v.aco(x.chapa), p.tw / 1000, x.chapa.s1 - x.chapa.s0
    onde = {float(np.clip(s_, w.s0, w.s1)) for s_ in (x.s0, (x.s0 + x.s1) / 2, x.s1, *_nos(v, w, pontas))}
    normal = na.compressao_em(v, w, sorted(onde))
    if normal:
        nomes, ((F, M, _o), (n, *_)) = v.alinhar([(nomes, F, M, centro), (*normal, normal[1], None)])
    else:
        n = np.zeros(len(nomes))
    (V, N, H), (Mt, Mop, Mip) = (F @ w.R).T, (M @ w.R[:, [1, 0, 2]]).T
    referencia = h * aco.fy * t0 ** 2 / 2 / GAMA_A1 * af.KN      # a faixa de altura h, engastada dos dois lados, com um momento no meio: 2·mp por metro
    de_lado = np.abs(Mop) / referencia
    if (de_lado - 1.05 * np.abs(N) * t / 2 / referencia).max() > DE_LADO:
        raise cd.SemConta(TORCE)

    barra = v.prismas[pontas[0][0]][pontas[0][1]]
    ao_lado, em_x = na._em_volta(v, w, barra, (x.s0 + x.s1) / 2) if w.redondo else (False, False)  # noqa: SLF001
    vao, livre = p.h / 1000 - 2 * t0, _livre(v, x)
    ponta = ((af.PONTA, livre),)
    perto = min(af.flexao_da_alma(vao, t0, t, h, aco.fy, ponta, ponta, True) / af.flexao_da_alma(vao, t0, t, h, aco.fy, engastada=True), 1.0)
    fator = perto * (af.AO_LADO if ao_lado else 1.0)

    base = pt.Parede(w.redondo, p.h, p.b, p.tw, aco.fy, aco.fu, 1000 * t, 1000 * h, passante=x.passante)
    solicita = np.array([pt.forca_equivalente(base, float(q), float(m)) for q, m in zip(N, Mip)])
    kp = np.array([pt.fator_da_compressao(w.redondo, GAMA_A1 * float(q)) for q in n])
    k = int((solicita / kp + de_lado * pt.forca_resistente(base)).argmax())
    [flexao, _corte] = pt.verificar(replace(base, uso=GAMA_A1 * float(n[k])), float(N[k]), float(V[k]), float(Mip[k]))
    extra = tuple(lig.Passo(nome, q, "") for nome, q in (("Compressão do tubo, sobre fy", max(float(n[k]), 0.0)), ("Ponta do tubo ou outra peça perto", perto),
                                                        ("Barras da outra direção", af.AO_LADO if ao_lado else 1.0)) if q not in (0.0, 1.0))
    flexao = replace(flexao, sd=flexao.sd + float(de_lado[k]) * flexao.rd, rd=flexao.rd * fator, passos=(*flexao.passos, *extra))
    ao_longo = np.hypot(V, np.abs(H) + 6 * np.abs(Mt) / h)       # a força de lado e a torção também correm na parede, junto da solda
    j = int(np.hypot(np.abs(N) + 6 * np.abs(Mip) / h, ao_longo).argmax())
    paredes = 2 if x.passante else 1                             # cada uma leva a metade
    corte = pt.verificar(base, *(float(q[j]) / paredes for q in (N, ao_longo, Mip)))[1]

    tabela = pt.TAB_REDONDO if w.redondo else pt.TAB_RETANGULAR
    limites = pt.disposicoes(base)
    if em_x:                                                     # NBR 16239, 6.2.1 c
        limites = [replace(c, rd=max(c.rd, p.h / 40)) if c.titulo == pt.ESBELTEZ else c for c in limites]
    if not x.passante:                                           # a que atravessa não fura uma parede só
        limites.append(lig.Conferencia(CHAPA_GROSSA, tabela, 1000 * t, aco.fu / da_chapa.fy * p.tw, "mm", passos=(
            lig.Passo("t do tubo", p.tw, "mm"), lig.Passo("fu do tubo", aco.fu, "MPa"), lig.Passo("fy da chapa", da_chapa.fy, "MPa"))))
    if s.tipo == ps.FILETE:
        limites.append(_ductil(grupos, paredes * h, perna, s.eletrodo, aco, da_chapa, p.tw, 1000 * t))
    avisos = [*([] if normal else [SEM_O_TUBO]), SO_A_CALCULADORA]
    return [(flexao, nomes[k]), (corte, nomes[j]), *((c, nomes[k]) for c in limites)], "; ".join(avisos)


def _nos(v, w, pontas) -> list[float]:
    """As alturas em que as barras cruzam o eixo do tubo: é nelas que os esforços dele saltam no pórtico."""
    saida = []
    for no in pontas:
        q = v.prismas[no[0]][no[1]]
        o, u = w.local(q.origem), w.R.T @ q.R[:, 0]
        if (de_traves := float(u[1:] @ u[1:])) > 0.01:
            saida.append(float(o[0] - o[1:] @ u[1:] / de_traves * u[0]))
    return saida


def _ductil(grupos, h: float, perna: float, eletrodo: str, aco, da_chapa, t0: float, t: float) -> lig.Conferencia:
    """NBR 16239, 6.1.5.6: a solda, por metro, resiste pelo menos ao que resiste a parede do tubo no corte ou a chapa, a menor. É a alternativa que sobra: o comprimento que conta na chapa
    ao longo do tubo, que a 6.1.5.5 pede, o Anexo A não dá."""
    solda = min(cd.resistencia_do_metal_da_solda(g, perna, eletrodo) for g in grupos) / h
    parede = 2 * t0 * 0.6 * min(aco.fy / GAMA_A1, aco.fu / GAMA_A2) / af.gama_n(aco.fy)
    return lig.Conferencia(DUCTIL, "NBR 16239, 6.1.5.6", solda, min(parede, t * da_chapa.fy / GAMA_A1), "kN/m", False, passos=(
        lig.Passo("Parede do tubo, no corte", parede, "kN/m"), lig.Passo("Chapa", t * da_chapa.fy / GAMA_A1, "kN/m"), lig.Passo("Perna", perna, "mm")))

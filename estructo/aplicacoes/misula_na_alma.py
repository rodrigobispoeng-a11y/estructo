"""MET.25n: a viga com mísula na alma do pilar, no eixo de menor inércia dele (D-4002). Sem Qt. `v`: o `soldas_do_modelo.Verificador`.

As duas mesas de fora, a da mísula e a oposta, empurram e puxam a alma do pilar para fora do plano dela. Cada uma se confere com o enrijecedor que houver por trás, na mesma
altura, e as soldas dele no pilar; sem ele, ou se ele não basta, com a flexão e a punção da alma. A viga do outro lado da alma entra com a força dela."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import alma_fora_do_plano as af
from estructo.aco import cordoes as cd
from estructo.aco import ligacoes as lig
from estructo.aco.materiais import GAMA_A1, GAMA_A2
from estructo.aplicacoes import solda_da_misula as dm
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.modelo import perfis_metalicos as pf

DE_FRENTE = 0.70                 # cosseno: a viga chega à alma, e não à mesa do pilar
DE_MESA_A_MESA = 0.010           # m, a folga do enrijecedor por trás em cada mesa do pilar
JUNTO_DA_FACE = 0.005            # m, do cordão à face da alma ou da mesa em que ele está
ALEM_DA_FACE = 0.15              # m, da alma à ponta da viga do outro lado: a chapa de ligação cabe no meio
ENRIJECEDOR = "o enrijecedor atrás da alma do pilar leva sozinho a força da mesa {} às mesas dele"
MESAS = "da mísula", "oposta"
ESBELTO = "o enrijecedor atrás da alma é esbelto demais para levar a força da mesa às mesas do pilar"
SEM_A_NORMAL = "a flexão da alma do pilar não desconta a força normal dele"
SO_A_EFETIVA = "sem enrijecedor que baste atrás da mesa da mísula, só {:.0f} % da largura da mesa conta na solda e na chapa"
NA_MISULA = "a força da mesa da viga na alma do pilar se confere na solda da mesa da mísula"


@dataclass(frozen=True)
class _Faixa:
    """Uma mesa de fora de uma viga na alma do pilar."""
    s: float                     # m, a altura dela no pilar
    b: float                     # m, na largura da alma
    c: float                     # m, na altura do pilar
    forca: np.ndarray            # kN por combinação, para o lado +y do pilar


def chega_a_alma(pilar, m: dm.Mesa) -> bool:
    return bool(pilar.nome) and pf.perfil(pilar.nome).forma in ("I", "U") and abs(pilar.R[2, 0]) > dm.DEITADA and abs(m.sai @ pilar.R[:, 1]) > DE_FRENTE


def _altura(pilar, viga, s: float, alto: float) -> float:
    """m, no pilar, de onde a linha da viga a `alto` do eixo dela chega à face da alma. `s`: uma abscissa da viga junto do apoio."""
    da_viga = pilar.local(viga.origem + (viga.s0 + viga.s1) / 2 * viga.R[:, 0])[1]
    face = math.copysign(pf.perfil(pilar.nome).tw / 2000, da_viga)
    aqui, X = pilar.local(viga.origem + viga.R @ np.array([s, 0.0, alto])), pilar.R.T @ viga.R[:, 0]
    return float(aqui[0] + (face - aqui[1]) / X[1] * X[0])


def _com_misula(v, pilar, m: dm.Mesa):
    """(combinações, as duas faixas de fora da viga da mesa `m`); None se o pórtico não a tem."""
    if (barra := dm.da_barra(v, m, m.fundo)) is None or (lida := dm.no_apoio(v, barra)) is None:
        return None
    nomes, no_eixo = lida
    s = float(barra.viga.local(barra.fundo)[0])
    F, X, Y, viga = dm.na_secao(v, barra, s)[1], barra.viga.R[:, 0], pilar.R[:, 1], pf.perfil(barra.viga.nome)
    faixas, lados = [], [(barra, no_eixo)]
    if (outras := dm.do_outro_lado(v, barra)):
        lados.append((outras[0], F @ X - no_eixo))
    for x, forca in lados:
        u, chapa = x.ao_longo, x.chapa
        faixas.append(_Faixa(float(pilar.local(x.fundo)[0]), float(np.ptp(chapa.faces[0] @ barra.viga.R[:, 1])), (chapa.s1 - chapa.s0) / abs(float(u @ X)),
                             forca * float(u @ Y) / float(u @ X)))
    if not outras:
        alto = dm._oposta(v, barra, s)  # noqa: SLF001
        faixas.append(_Faixa(_altura(pilar, barra.viga, s, alto), viga.b / 1000, viga.tf / 1000 / abs(float(X @ Y)), (F @ X - no_eixo) * float(X @ Y)))
    return nomes, faixas


def _das_outras(v, pilar, viga) -> list[tuple]:
    """[(combinações, as duas faixas)] das vigas que chegam à alma do pilar além de `viga`. `cd.SemConta` se o pórtico não tem uma delas."""
    saida, p = [], pf.perfil(pilar.nome)
    for no in sorted((no for no in v.de if len(no) == 3 and no[2] != sm.MEIO and no[0] != pilar.id), key=str):
        q = v.prismas[no[0]][no[1]]
        ponta = q.origem + (q.s0 if no[2] == 0 else q.s1) * q.R[:, 0]
        s, y, z = pilar.local(ponta)
        if q is viga or pf.perfil(q.nome).forma not in ("I", "U") or abs(q.R[:, 0] @ pilar.R[:, 1]) < DE_FRENTE or abs(q.R[:, 1] @ pilar.R[:, 0]) > 0.3 or \
                abs(z) > p.h / 2000 or abs(y) > ALEM_DA_FACE or not pilar.s0 - 0.5 < s < pilar.s1 + 0.5:
            continue
        com = next((m for m in dm.mesas(v, q) if np.linalg.norm(m.fundo - ponta) < 2 * abs(float((m.fundo - ponta) @ q.R[:, 2])) + ALEM_DA_FACE), None)
        lida = _com_misula(v, pilar, com) if com is not None else _sem_misula(v, pilar, no, q)
        if lida is None:
            raise cd.SemConta("a viga do outro lado da alma do pilar não está no pórtico, e a força das duas na alma não se conhece")
        saida.append(lida)
    return saida


def _sem_misula(v, pilar, no, q):
    if (lida := v._da_ponta(no)) is None:  # noqa: SLF001
        return None
    nomes, F, M, o = lida
    p, s = pf.perfil(q.nome), q.s0 if no[2] == 0 else q.s1
    v0, v1 = sm.alturas(q, s)
    d = v1 - v0 - p.tf / 1000
    centro, X = q.origem + q.R @ np.array([s, 0.0, (v0 + v1) / 2]), q.R[:, 0]
    faixas = []
    for qual in (1, -1):
        mesa = sm._Mesa(no, q, 1, qual, 0.0, centro, 0.5, qual / d, p.tf / 1000, p.b / 1000, True, True)  # noqa: SLF001
        onde = _altura(pilar, q, s, (v0 + v1) / 2 + qual * d / 2)
        faixas.append(_Faixa(onde, p.b / 1000, p.tf / 1000 / abs(float(X @ pilar.R[:, 1])), (0.5 * (F @ X) + mesa.do_momento(F, M, o)) * float(X @ pilar.R[:, 1])))
    return nomes, faixas


def _encostadas(x: _Faixa, y: _Faixa) -> bool:
    """As duas mesas na mesma altura: uma passa a força à outra pela alma, sem dobrá-la."""
    return abs(x.s - y.s) <= min(x.c, y.c) / 2


def _somadas(faixas: list[_Faixa], outras: list[_Faixa], vao: float) -> list[_Faixa]:
    """Cada faixa com o que as vigas do outro lado põem ali: na mesma altura, com o sinal; perto, só quando soma."""
    saida = []
    for x in faixas:
        forca = x.forca + sum((o.forca for o in outras if _encostadas(x, o)), 0.0 * x.forca)
        perto = [o.forca for o in outras if not _encostadas(x, o) and abs(o.s - x.s) < vao]
        saida.append(replace(x, forca=forca + sum((np.where(o * forca > 0, o, 0.0) for o in perto), 0.0 * forca)))
    return saida


def _da_alma(v, pilar, vao: float, x: _Faixa, dela: _Faixa, outras: list[_Faixa]) -> tuple[list[lig.Conferencia], int] | None:
    """As conferências da alma e a combinação que a governa. `dela`: a outra mesa da mesma viga, com a força já somada; `outras`: as das vigas do outro lado."""
    p, (pe, topo), pior = pf.perfil(pilar.nome), v.extremos(pilar), None
    for k, f in enumerate(x.forca):
        if abs(f) < sm.MIUDO:
            continue
        lados: dict[bool, list] = {True: [(af.PONTA, max(topo - x.s - x.c / 2, 0.0))], False: [(af.PONTA, max(x.s - pe - x.c / 2, 0.0))]}
        if abs(g := dela.forca[k]) >= sm.MIUDO:
            lados[dela.s > x.s].append((af.OPOSTA if f * g < 0 else af.IGUAL, abs(dela.s - x.s)))
        for o in outras:                             # as que somam já estão em `x`
            if f * o.forca[k] < 0 and abs(o.forca[k]) >= sm.MIUDO and not _encostadas(x, o):
                lados[o.s > x.s].append((af.OPOSTA, abs(o.s - x.s)))
        feitas = af.conferir_a_alma(float(f), vao, p.tw / 1000, x.b, x.c, v.aco(pilar), tuple(lados[True]), tuple(lados[False]))
        if pior is None or _pior(feitas) > _pior(pior[0]):
            pior = feitas, k
    return pior


def _pior(feitas) -> float:
    return max(c.aproveitamento for c in feitas)


def por_tras(v, pilar, x: _Faixa) -> list:
    """Os enrijecedores de través de um lado e do outro da alma, de mesa a mesa do pilar e soldados nele, na altura da mesa `x`: mais longe, a alma se dobra antes."""
    v0, v1 = sm.alturas(pilar, x.s)
    vao = v1 - v0 - 2 * pf.perfil(pilar.nome).tf / 1000
    saida = []
    for i in sorted(v.juntas[pilar.id]):
        for q in v.prismas.get(i, ()):
            if q.nome or abs(q.R[:, 0] @ pilar.R[:, 0]) < 0.95 or not sm.entre_as_mesas(pilar, q) or abs(float(sm.meio_da_chapa(pilar, q)[0]) - x.s) > min(x.c, q.s1 - q.s0) / 2:
                continue
            if np.ptp(pilar.local(q.faces[0])[:, 2]) >= vao - 2 * DE_MESA_A_MESA:
                saida.append(q)
    return saida


def _do_enrijecedor(v, pilar, q, x: _Faixa, vao: float) -> list[lig.Conferencia]:
    """A chapa por trás da alma e as soldas dela, com a força da pior combinação."""
    k = int(np.abs(x.forca).argmax())
    P, t, aco = abs(float(x.forca[k])), q.s1 - q.s0, v.aco(q)
    largura = v.largura_livre(q, pilar.R[:, 2])                          # sem furo nem recorte
    if af.esbelto(largura, t, aco):
        raise cd.SemConta(ESBELTO)
    na_alma, nas_mesas = 0.0, {1: 0.0, -1: 0.0}                          # kN que os cordões resistem
    encosto = {1: 0.0, -1: 0.0}                                          # m
    p, (v0, v1) = pf.perfil(pilar.nome), sm.alturas(pilar, x.s)
    metal = 0.6 * min(aco.fy / GAMA_A1, aco.fu / GAMA_A2)                # MPa; no cordão da alma, que puxa, também a favor da segurança
    for grupos, perna, eletrodo in v.cordoes_no(pilar, q):
        g = min(grupos, key=lambda g: g.comprimento)
        por: dict[int, list] = {0: [], 1: [], -1: []}
        for c in g.cordoes:
            a, b = pilar.local(c.a), pilar.local(c.b)
            rd = metal * c.parede
            if perna is not None:
                rd = min(rd, 0.6 * cd.FW[eletrodo] * max(c.garganta(perna), 0.0) / lig.GAMA_W2)
            if max(abs(a[1]), abs(b[1])) < p.tw / 2000 + JUNTO_DA_FACE:
                # só o que está na frente da mesa que chega
                util = max(min(max(a[2], b[2]), x.b / 2) - max(min(a[2], b[2]), -x.b / 2), 0.0)
                na_alma += rd * util
            elif abs(a[2] - b[2]) < JUNTO_DA_FACE:                      # ao longo da mesa do pilar
                lado = 1 if a[2] > (v0 + v1) / 2 else -1
                nas_mesas[lado] += rd * c.comprimento
                por[lado].append((a[1], b[1]))
        for lado, ys in por.items():
            if lado and ys:
                encosto[lado] = max(encosto[lado], float(np.ptp(np.array(ys))))
    if min(na_alma, *nas_mesas.values()) <= 0:
        raise cd.SemConta("falta a solda do enrijecedor atrás da alma na alma ou numa das mesas do pilar")
    passo = lig.Passo("Força da mesa na alma", P, "kN")
    return [*af.conferir_o_enrijecedor(P, vao, x.b, largura, min(largura, *encosto.values()), t, aco),
            lig.Conferencia("Solda do enrijecedor na alma do pilar", "6.2.5", P, na_alma, "kN", passos=(passo,)),
            lig.Conferencia("Solda do enrijecedor nas mesas do pilar", "6.2.5", P / 2, min(nas_mesas.values()), "kN", passos=(passo,))]


def conferir(v, a, b, onde: np.ndarray) -> tuple[list[tuple], str, float] | None:
    """([(conferência, combinação)], aviso, largura efetiva sobre a largura) do pilar na solda da mesa da mísula na alma dele; None se não é essa solda."""
    if (achada := dm._da_solda(v, a, b, onde)) is None or achada[1]:  # noqa: SLF001
        return None
    m, pilar = achada[0], a if a.nome else b
    if not pilar.nome or not chega_a_alma(pilar, m) or (lida := _com_misula(v, pilar, m)) is None:
        return None
    todas = [lida, *_das_outras(v, pilar, dm.da_barra(v, m, m.fundo).viga)]
    # as mesmas combinações em todas as vigas: as duas faixas de cada uma viajam como «força» e «momento»
    nomes, valores = v.alinhar([(n, *(f.forca for f in faixas), k) for k, (n, faixas) in enumerate(todas)])
    alinhadas = [[replace(f, forca=x) for f, x in zip(todas[k][1], par)] for *par, k in valores]
    p = pf.perfil(pilar.nome)
    v0, v1 = sm.alturas(pilar, alinhadas[0][0].s)
    vao, outras = v1 - v0 - 2 * p.tf / 1000, [f for fs in alinhadas[1:] for f in fs]
    faixas = _somadas(alinhadas[0], outras, vao)
    piores: dict[str, tuple] = {}                    # as duas mesas têm as mesmas verificações: fica a pior de cada
    avisos, efetiva = [], 1.0
    for qual, (x, y) in enumerate(((faixas[0], faixas[1]), (faixas[1], faixas[0]))):
        if (feita := _da_alma(v, pilar, vao, x, y, outras)) is None:
            continue
        so_a_alma, k = feita
        escolhidas, aviso, erro = [(c, nomes[k]) for c in so_a_alma], SEM_A_NORMAL, None
        com = []
        for q in por_tras(v, pilar, x):
            try:
                com.append(_do_enrijecedor(v, pilar, q, x, vao))
            except cd.SemConta as e:
                erro = e
        if com and (_pior(pelo := min(com, key=_pior)) <= max(1.0, _pior(so_a_alma))):
            escolhidas, aviso = [(c, nomes[int(np.abs(x.forca).argmax())]) for c in pelo], ENRIJECEDOR.format(MESAS[qual])
        elif erro is not None and not com and _pior(so_a_alma) > 1.0:
            raise erro
        elif qual == 0:
            chapa = m.chapa
            efetiva = af.largura_efetiva(vao, p.tw / 1000, x.b, v.aco(pilar).fy, chapa.s1 - chapa.s0, v.aco(chapa).fy) / x.b
        if aviso not in avisos:
            avisos.append(aviso)
        for c, caso in escolhidas:
            if c.titulo not in piores or c.aproveitamento > piores[c.titulo][0].aproveitamento:
                piores[c.titulo] = c, caso
    if efetiva < 1.0:
        avisos.append(SO_A_EFETIVA.format(100 * efetiva))
    return list(piores.values()), "; ".join(avisos), efetiva


def serve_a_misula(v, a, b) -> bool:
    """Se a chapa é um enrijecedor da alma do pilar na altura de uma das mesas de fora de uma viga com mísula que chega a ela."""
    pilar, chapa = (a, b) if a.nome else (b, a)
    if not pilar.nome or chapa.nome or pf.perfil(pilar.nome).forma not in ("I", "U"):
        return False
    for i in sorted(v.juntas[pilar.id]):
        for q in v.prismas.get(i, ()):
            if not q.nome:
                continue
            for m in dm.mesas(v, q):
                if pilar.id in v.juntas[m.chapa.id] and chega_a_alma(pilar, m) and (lida := _com_misula(v, pilar, m)) is not None and \
                        any(any(x is chapa for x in por_tras(v, pilar, f)) for f in lida[1]):
                    return True
    return False

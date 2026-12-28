"""MET.25k: a força que a mesa da mísula leva à solda dela no pilar, na chapa de ligação e na mesa da viga (D-3929). Sem Qt. `v`: o `soldas_do_modelo.Verificador`.

Junto do apoio, a mesa leva o binário inteiro com a mesa oposta, M/d + N/2, como na força no pilar (D-3925). Na ponta, a maior entre essa força, que é a que chega
se a alma não ajuda, e a que a lamela de comprimento parcial tem de desenvolver onde começa, M·Q/I (ANSI/AISC 360-16, F13.3). A solda leva a força ao longo da
mesa inclinada, 1/cos θ vezes a do eixo da viga."""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.modelo import perfis_metalicos as pf

PARALELA = 0.014                 # seno: a menos de 0,8° do eixo da viga a chapa não é mesa de mísula
INCLINADA = 0.71                 # até 45°
DEITADA = 0.71                   # a barra a mais de 45° da horizontal é pilar, e a mísula é da viga
NO_LUGAR = 0.05                  # m, da solda à ponta da mesa em que ela está
NA_BARRA = 0.05                  # m, o que a seção pode passar da ponta da barra: a chapa de ligação
DO_CORTE = 0.40                  # e a tangente do corte inclinado da ponta, vezes a distância ao eixo
FORA_DA_BARRA = "a viga emendada não chega à seção da mísula no eixo dela, e a força da mesa não se conhece"
MESMO_APOIO = 0.15               # m, ao longo da viga, entre os fundos das mísulas de cima e de baixo
DA_MISULA = "leva a força inteira da mesa da mísula, sem a ajuda da alma"


@dataclass(frozen=True)
class Mesa:
    """A mesa de uma mísula, vista da viga em que ela está."""
    viga: object                 # os prismas
    chapa: object
    sai: np.ndarray              # o eixo da viga, do apoio para o vão
    qual: int                    # 1 em cima da viga, −1 embaixo
    fundo: np.ndarray            # o meio da borda junto do apoio
    ponta: np.ndarray            # o da outra, junto da viga
    almas: tuple = ()            # as da mísula, também prismas

    @property
    def ao_longo(self) -> np.ndarray:
        """O eixo da mesa, no sentido do da viga."""
        u = self.ponta - self.fundo
        return u / np.linalg.norm(u) * (1 if u @ self.viga.R[:, 0] > 0 else -1)


def _mesa(viga, chapa) -> Mesa | None:
    perfil = pf.perfil(viga.nome)
    if chapa.nome or perfil.forma not in ("I", "U") or abs(viga.R[2, 0]) > DEITADA or abs(chapa.R[:, 0] @ viga.R[:, 1]) > 0.05 or not PARALELA < abs(chapa.R[:, 0] @ viga.R[:, 0]) <= INCLINADA:
        return None
    cantos = (chapa.faces[0] + chapa.faces[1]) / 2
    alto = viga.local(cantos)[:, 2]
    meio = np.array([sum(sm.alturas(viga, float(s))) / 2 for s in viga.local(cantos)[:, 0]])
    qual = 1 if (alto - meio).mean() > 0 else -1
    longe = qual * (alto - meio)
    fundo, ponta = cantos[longe > longe.max() - 0.001].mean(0), cantos[longe < longe.min() + 0.001].mean(0)
    s = float(viga.local(fundo)[0])
    v0, v1 = sm.alturas(viga, s)
    if longe.max() - (v1 - v0) / 2 < sm.JUNTO_DA_MESA:
        return None
    return Mesa(viga, chapa, viga.R[:, 0] * (1 if s < float(viga.local(ponta)[0]) else -1), qual, fundo, ponta)


def mesas(v, viga) -> list[Mesa]:
    """As das mísulas da viga: a chapa inclinada presa numa alma, que por sua vez está presa na viga. Numa solda só podem vir as
    peças das duas vigas do nó: valem os pares (`pares`)."""
    saida: dict[str, Mesa] = {}
    for i in sorted(v.pares[viga.id]):
        for alma in v.prismas.get(i, ()):
            if alma.nome or abs(alma.R[:, 0] @ viga.R[:, 1]) < 0.95:
                continue
            for m in (m for j in sorted(v.pares[i] - {viga.id}) for c in v.prismas.get(j, ()) if (m := _mesa(viga, c)) is not None):
                saida[m.chapa.id] = replace(m, almas=(*(saida[m.chapa.id].almas if m.chapa.id in saida else ()), alma))
    return list(saida.values())


def _da_solda(v, a, b, onde: np.ndarray) -> tuple[Mesa, bool] | None:
    """(a mesa da mísula, se a solda é a da ponta dela na viga); None se a solda não é uma das duas."""
    for chapa, outra in ((a, b), (b, a)):
        if chapa.nome or not outra.nome and _em_pe(outra, chapa) and outra.id in v.juntas[chapa.id] and _na_viga(v, outra.id):
            continue                                                         # a solda com a alma da mísula
        for i in sorted({x for j in v.pares[chapa.id] for x in v.pares[j]}):
            for viga in v.prismas.get(i, ()):
                if not viga.nome or (m := next((m for m in mesas(v, viga) if m.chapa is chapa), None)) is None:
                    continue
                lugar = m.ponta if outra is viga else m.fundo
                if abs(float((onde - lugar) @ m.sai)) <= NO_LUGAR:
                    return m, outra is viga
    return None


def _em_pe(alma, mesa) -> bool:
    """Se a chapa `alma` está no plano da alma da mísula de `mesa`: de pé e ao longo dela."""
    return abs(alma.R[:, 0] @ mesa.R[:, 0]) < 0.05 and abs(alma.R[2, 0]) < 0.05


def _na_viga(v, alma: str) -> bool:
    return any(q.nome and abs(q.R[2, 0]) <= DEITADA for i in v.juntas[alma] for q in v.prismas.get(i, ()))


def _apoios(v, m: Mesa) -> set:
    """As peças em que a mesa da mísula e a alma dela estão soldadas, as duas, fora a própria viga e as barras alinhadas com ela: o pilar ou a chapa de ligação."""
    def da_viga(i) -> bool:
        return i == m.viga.id or any(q.nome and abs(q.R[:, 0] @ m.viga.R[:, 0]) > 0.99 for q in v.prismas.get(i, ()))
    almas = [i for i in v.juntas[m.chapa.id] for c in v.prismas.get(i, ()) if not c.nome and abs(c.R[:, 0] @ m.viga.R[:, 1]) >= 0.95 and any(da_viga(j) for j in v.juntas[i])]
    return {i for a in almas for i in v.juntas[m.chapa.id] & v.juntas[a] if not da_viga(i)}


def do_outro_lado(v, m: Mesa) -> list[Mesa]:
    """As mesas das mísulas do outro lado da viga, soldadas, com a alma, na peça de apoio em que esta está."""
    def longe(x) -> float:                           # na viga inclinada, os fundos ficam um em cima do outro, e não na mesma seção dela (D-4009)
        d = x.fundo - m.fundo
        return min(abs(float(d @ m.sai)), abs(float(d[:2] @ m.sai[:2])))
    return [x for x in mesas(v, m.viga) if x.qual != m.qual and x.sai @ m.sai > 0 and longe(x) < MESMO_APOIO
            and _apoios(v, x) & v.juntas[m.chapa.id]]


def _oposta(v, m: Mesa, s: float) -> float:
    """m, a altura do meio da mesa do outro lado, na viga ou na mísula dela, na abscissa `s` do apoio. A mísula de lá só entra se está soldada, com a alma, na peça de
    apoio em que esta está: solta, não leva a força, e o braço maior a diminuiria."""
    v0, v1 = sm.alturas(m.viga, s)
    tf = pf.perfil(m.viga.nome).tf / 2000
    outras = [float(m.viga.local(x.fundo)[2]) for x in do_outro_lado(v, m)]
    return max([v1 - tf, *outras]) if m.qual < 0 else min([v0 + tf, *outras])


def _parcela(m: Mesa, F, M, o, centro, parte_n: float, parte_m: float) -> np.ndarray:
    """kN ao longo do eixo da viga, por combinação."""
    mesa = sm._Mesa((), m.viga, 1, m.qual, 0.0, centro, parte_n, parte_m, 0.0, 0.0, True, True, True)  # noqa: SLF001
    return parte_n * (F @ m.viga.R[:, 0]) + mesa.do_momento(F, M, o)


def da_barra(v, m: Mesa, onde: np.ndarray) -> Mesa | None:
    """A mesma mesa, vista da barra da viga que passa pelo ponto `onde`: a emenda pode cair dentro da mísula. None se nenhuma, alinhada com ela, chega lá."""
    def passa(q) -> float:                           # m, do ponto à ponta da barra; zero, dentro dela
        s = float(q.local(onde)[0])
        return max(q.s0 - s, s - q.s1, 0.0)

    def alinhada(q) -> bool:
        return bool(q.nome) and pf.perfil(q.nome).forma in ("I", "U") and abs(q.R[:, 0] @ m.viga.R[:, 0]) > 0.9999 and abs(q.R[:, 1] @ m.viga.R[:, 1]) > 0.999 and \
            float(np.abs(m.viga.local(q.origem)[1:]).max()) < sm.CENTRADA

    if passa(m.viga) == 0.0:
        return m
    perto = min((q for i in sorted(v.prismas) for q in v.prismas[i] if alinhada(q)), key=passa)       # entre elas, a própria `m.viga`
    q = perto if passa(perto) < passa(m.viga) - 1e-6 else m.viga
    if passa(q) > NA_BARRA + DO_CORTE * abs(float(m.viga.local(onde)[2])):
        return None
    return replace(m, viga=q, qual=m.qual if q.R[:, 2] @ m.viga.R[:, 2] > 0 else -m.qual)


def na_secao(v, m: Mesa, s: float):
    """(combinações, F, M, o ponto, o fundo e o topo da seção) da ação do resto da viga na seção `s` dela; None se o pórtico não a tem. Lida ali mesmo, e não na ponta da
    barra: a viga pode passar pelo apoio."""
    X, Y = m.sai, m.viga.R[:, 1]
    v0, v1 = sm.alturas(m.viga, s)
    o = m.viga.origem + m.viga.R @ np.array([s, 0.0, (v0 + v1) / 2])
    eixos = np.array([X, Y, np.cross(X, Y)])
    lida = v.esforcos._na_ponta(lp.Ponta(m.viga.id, *(tuple(x) for x in (o, *eixos))))  # noqa: SLF001
    if lida is None:
        return None
    nomes, valores, _rotulada = lida
    return nomes, valores[:, :3] @ eixos, valores[:, 3:] @ eixos, o, v0, v1


def secao_do_apoio(v, m: Mesa) -> float:
    """m, na viga: a do fundo da mesa ou, na viga inclinada com mísula dos dois lados, a do fundo mais perto do apoio, onde o momento é maior (D-4009)."""
    todos = [float(m.viga.local(x.fundo)[0]) for x in (m, *do_outro_lado(v, m))]
    return min(todos) if m.sai @ m.viga.R[:, 0] > 0 else max(todos)


def no_apoio(v, m: Mesa):
    """(combinações, a força na mesa junto do apoio); None se o pórtico não tem a viga."""
    alto, s = float(m.viga.local(m.fundo)[2]), secao_do_apoio(v, m)
    if (lida := na_secao(v, m, s)) is None:
        return None
    nomes, F, M, o, _v0, _v1 = lida
    outro = _oposta(v, m, s)
    centro = m.viga.origem + m.viga.R @ np.array([s, 0.0, (alto + outro) / 2])
    return nomes, _parcela(m, F, M, o, centro, 0.5, 1 / (alto - outro))


def _na_ponta(v, m: Mesa):
    """O mesmo onde a mesa encontra a viga: σ·A dela na seção da viga com ela, que é o M·Q/I mais a parte da normal."""
    s = float(m.viga.local(m.ponta)[0])
    if (lida := na_secao(v, m, s)) is None:
        return None
    nomes, F, M, o, v0, v1 = lida
    secao, t = v.secao(m.viga, s), m.chapa.s1 - m.chapa.s0
    area = t * float(np.ptp(m.chapa.faces[0] @ m.viga.R[:, 1]))
    alto = m.qual * ((v1 - v0) / 2 + t / 2)                                  # da mesa ao centro da viga
    cg = area * alto / (secao.area + area)
    inercia = secao.ix + secao.area * cg ** 2 + area * (alto - cg) ** 2
    return nomes, _parcela(m, F, M, o, o + cg * m.viga.R[:, 2], area / (secao.area + area), area * (alto - cg) / inercia)


def forca(v, a, b, onde: np.ndarray):
    """(combinações, os vetores da força na solda, a força no eixo da viga, o cosseno entre os dois) quando a solda entre `a` e `b` é a de uma ponta da
    mesa da mísula; None se não é, e só o motivo se a força não se conhece."""
    if (achada := _da_solda(v, a, b, onde)) is None:
        return None
    m, na_viga = achada
    no_fundo, junto = da_barra(v, m, m.fundo), da_barra(v, m, m.ponta)
    if no_fundo is None or na_viga and junto is None:
        return FORA_DA_BARRA
    lidas = [no_apoio(v, no_fundo), *([_na_ponta(v, junto)] if na_viga else [])]
    if any(x is None for x in lidas):
        return sm.FORA_DO_PORTICO
    u = m.ao_longo
    cosseno = float(u @ m.viga.R[:, 0])
    if na_viga and junto.viga.R[:, 0] @ m.viga.R[:, 0] < 0:          # cada parcela sai no eixo da barra em que foi lida
        lidas[1] = lidas[1][0], -lidas[1][1]
    if no_fundo.viga.R[:, 0] @ m.viga.R[:, 0] < 0:
        lidas[0] = lidas[0][0], -lidas[0][1]
    nomes = [n for x in lidas for n in x[0]]
    no_eixo = np.concatenate([x[1] for x in lidas])
    return nomes, np.outer(no_eixo / cosseno, u), no_eixo, cosseno


def passos(no_eixo: np.ndarray, cosseno: float) -> tuple:
    """((nome, kN por combinação), …) para a memória."""
    return ("Força da mesa no eixo da viga", no_eixo), ("Força ao longo da mesa", no_eixo / cosseno)

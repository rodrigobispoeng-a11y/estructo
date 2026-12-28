"""MET.25l: a força nas soldas da alma da mísula, na mesa dela, na viga e no apoio (D-4000). Sem Qt. `v`: o `soldas_do_modelo.Verificador`.

A alma leva sozinha à viga a força que a mesa tem junto do apoio, sem a ajuda da solda da ponta: a mísula, tirada da viga, fica em equilíbrio com o que entra
nela pelo apoio, e o cordão da viga recebe também o momento disso. No apoio, a alma leva o que a seção plana da viga com a mísula dá a ela e a parte dela no
cortante. O cordão da viga se verifica com a mesa a levar o binário inteiro e com a mesa e a alma a dividirem a seção plana, e vale o pior."""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from estructo.aplicacoes import solda_da_misula as dm
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import perfis_metalicos as pf

JUNTO_DO_APOIO = 0.05            # m, do fim da mesa à peça em que a mísula acaba
DE_FRENTE = 0.70                 # cosseno: a chapa de ligação, mesmo inclinada, corta o eixo da viga
SEM_A_MESA = "a mesa da mísula não está soldada no apoio, e não se sabe quanto vai pela alma"
DA_MESA_INTEIRA = "leva a força inteira da mesa da mísula, sem a ajuda da solda da ponta dela"
DA_MISULA_INTEIRA = "leva toda a força que entra na mísula pelo apoio, sem a ajuda da solda da ponta da mesa"
NA_SECAO = "leva a parte da alma da mísula na seção plana da viga com ela e no cortante"


@dataclass(frozen=True)
class NaAlma:
    """A ação numa solda da alma, por combinação."""
    nomes: list
    F: np.ndarray                                    # kN
    M: np.ndarray                                    # kN·m, no `ponto`
    ponto: np.ndarray
    passos: tuple                                    # ((nome, valores), …)
    aviso: str
    alma: object                                     # o prisma
    junto: tuple = ()                                # os cordões da mesma alma na outra barra da viga emendada

    def em(self, centro: np.ndarray) -> np.ndarray:
        return self.M + np.cross(self.ponto - centro, self.F)


def _das_vigas(v, alma) -> list[dm.Mesa]:
    """As mesas de mísula que a chapa `alma` liga a uma viga; na viga emendada, a mesma mesa vista de cada barra."""
    return [m for i in sorted(v.pares[alma.id]) for viga in v.prismas.get(i, ()) if viga.nome for m in dm.mesas(v, viga) if any(x is alma for x in m.almas)]


def _no_apoio(v, m: dm.Mesa, q) -> bool:
    """Se a mísula acaba na peça `q`: o pilar ou a chapa de ligação."""
    if q is m.chapa or any(q is x for x in m.almas) or abs(q.R[:, 0] @ m.sai) > 0.999 and q.nome or not q.nome and abs(q.R[:, 0] @ m.sai) < DE_FRENTE:
        return False
    return min(float(pa._do_poligono(m.fundo[None], f)[0]) for f in q.faces) < JUNTO_DO_APOIO  # noqa: SLF001


def _presa(v, m: dm.Mesa, ident: str) -> bool:
    return any(_no_apoio(v, m, q) for i in v.pares[ident] for q in v.prismas.get(i, ()))


def _na_outra_barra(v, alma, viga) -> tuple:
    """Os cordões da alma nas outras barras da mesma viga: a força se divide pelo comprimento deles todos."""
    saida, vistas = [], [viga]
    for achados in v.das_soldas.values():
        for _u, a, b, _rs, feito in achados:
            q = b if a is alma else a if b is alma else None
            if q is None or not q.nome or isinstance(feito, str) or any(q is x for x in vistas) or abs(q.R[:, 0] @ viga.R[:, 0]) < 0.9999:
                continue
            vistas.append(q)
            saida += [replace(c, fundos=(0.0, 0.0)) for c in feito[0].cordoes]                 # a mesa daquela barra se confere na solda dela
    return tuple(saida)


def forca(v, a, b) -> NaAlma | str | None:
    """A ação na solda entre `a` e `b`, se uma delas é a alma de uma mísula; só o motivo, se não se conhece; None se não é."""
    for alma, outra in ((a, b), (b, a)):
        if alma.nome or not (vistas := _das_vigas(v, alma)):
            continue
        m = next((m for m in vistas if m.viga is outra), vistas[0])
        na_viga, na_mesa = m.viga is outra, any(x.chapa is outra for x in vistas)
        m = next((x for x in vistas if x.chapa is outra), m)
        if not (na_viga or na_mesa or _no_apoio(v, m, outra)):
            continue
        if not _presa(v, m, m.chapa.id):
            if _presa(v, m, alma.id):
                return SEM_A_MESA
            continue                                 # o suporte de outra coisa, longe do apoio
        if (barra := dm.da_barra(v, m, m.fundo)) is None:
            return dm.FORA_DA_BARRA
        if (lida := dm.no_apoio(v, barra)) is None:
            return sm.FORA_DO_PORTICO
        nomes, no_eixo = lida
        if not (na_viga or na_mesa):
            return _na_secao_plana(v, barra, alma, no_eixo)[0]
        u = barra.ao_longo
        cosseno = float(u @ barra.viga.R[:, 0])
        F = np.outer(no_eixo / cosseno, u)
        inteira = NaAlma(nomes, F, 0.0 * F, m.fundo, dm.passos(no_eixo, cosseno), DA_MESA_INTEIRA, alma)
        if na_mesa:
            return inteira
        inteira = replace(inteira, junto=_na_outra_barra(v, alma, outra))
        return _com_a_do_apoio(inteira, _na_secao_plana(v, barra, alma, no_eixo)[1], cosseno) if _presa(v, m, alma.id) else inteira
    return None


def _com_a_do_apoio(inteira: NaAlma, plana: tuple, cosseno: float) -> NaAlma:
    """As combinações duas vezes: com a mesa a levar o binário inteiro e com o que entra na mísula pela mesa e pela alma na seção plana."""
    na_mesa, dela, u = plana
    F = np.outer(na_mesa / cosseno, u)
    zero = 0.0 * na_mesa
    passos = [(nome, np.concatenate(x)) for nome, *x in (*((n, a, b) for (n, a), (_n, b) in zip(inteira.passos, dm.passos(na_mesa, cosseno))),
                                                        *((n, zero, a) for n, a in dela.passos))]
    return replace(inteira, nomes=[*inteira.nomes, *dela.nomes], F=np.concatenate([inteira.F, F + dela.F]),
                   M=np.concatenate([inteira.M, dela.em(inteira.ponto)]), passos=tuple(passos), aviso=DA_MISULA_INTEIRA)


def _na_secao_plana(v, m: dm.Mesa, alma, no_eixo: np.ndarray) -> tuple[NaAlma, tuple]:
    """A parte da alma na seção da viga com as mísulas, junto do apoio, para a solda dela ali; e (a força da mesa na mesma seção, no eixo da viga, a da
    alma em equilíbrio com ela, o eixo da mesa), para a solda na viga. `no_eixo`: a força da mesa com o binário inteiro."""
    viga = m.viga
    X, Y, Z = viga.R.T
    s = float(viga.local(m.fundo)[0])
    nomes, F, M, o, v0, v1 = dm.na_secao(v, m, s)                                            # já lida: não é None
    secao = v.secao(viga, s)
    partes = [(secao.area, (v0 + v1) / 2, secao.ix)]                                         # área, altura, inércia própria; m
    ao_corte = pf.perfil(viga.nome).tw / 1000 * (v1 - v0)
    dela, das_mesas = None, []
    todas = [m, *dm.do_outro_lado(v, m)]
    for x in todas:
        cosseno, t = float(x.ao_longo @ X), x.chapa.s1 - x.chapa.s0
        z = float(viga.local(x.fundo)[2])
        # a mesa inclinada alonga cos² do que a viga alonga, e só cos da força dela vai no eixo
        partes.append((t * float(np.ptp(x.chapa.faces[0] @ Y)) * cosseno ** 3, z, 0.0))
        das_mesas.append((partes[-1], float(x.ao_longo @ Z) / cosseno))
        ate, face = z - x.qual * t / 2 / cosseno, v1 if x.qual > 0 else v0
        for q in x.almas:
            tw, h = q.s1 - q.s0, max(x.qual * (ate - face), 0.0)
            partes.append((tw * h, (ate + face) / 2, tw * h ** 3 / 12))
            ao_corte += tw * h
            dela = partes[-1] if q is alma else dela
    area = sum(p[0] for p in partes)
    cg = sum(p[0] * p[1] for p in partes) / area
    inercia = sum(i + a * (z - cg) ** 2 for a, z, i in partes)
    no_cg = viga.origem + viga.R @ np.array([s, 0.0, cg])
    direto = float(np.cross(X, Y) @ Z)
    momento = direto * ((M + np.cross(o - no_cg, F)) @ Y)
    a, z, i = dela
    normal = a * (F @ X / area + momento * (z - cg) / inercia)
    # a mesa inclinada tira ou põe cortante na alma, conforme o sinal: vale o maior dos dois
    V = F @ Z
    pelas_mesas = no_eixo * float(m.ao_longo @ Z) / float(m.ao_longo @ X)
    if len(todas) > 1:                                                                       # as duas mesas de fora fazem o binário e a normal inteiros
        u = todas[1].ao_longo
        pelas_mesas = pelas_mesas + (F @ X - no_eixo) * float(u @ Z) / float(u @ X)
    parte = a / ao_corte
    cortante = parte * np.where(np.abs(V - pelas_mesas) > np.abs(V), V - pelas_mesas, V)
    na_plana = [am * (F @ X / area + momento * (zm - cg) / inercia) for (am, zm, _i), _inclina in das_mesas]
    com_elas = parte * (V - sum(f * inclina for f, (_p, inclina) in zip(na_plana, das_mesas)))

    def na_alma(corte: np.ndarray) -> NaAlma:
        return NaAlma(nomes, np.outer(normal, X) + np.outer(corte, Z), np.outer(direto * momento * i / inercia, Y), viga.origem + viga.R @ np.array([s, 0.0, z]),
                      (("Normal na alma da mísula", normal), ("Cortante na alma da mísula", corte)), NA_SECAO, alma)
    return na_alma(cortante), (na_plana[0], na_alma(com_elas), m.ao_longo)

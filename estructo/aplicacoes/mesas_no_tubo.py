"""MET.25u e MET.25w: as soldas das chapas das mesas da viga no pilar de tubo redondo, recortadas na curva dele (D-4390), ou retangular (D-4393). Sem Qt. `v`: o `soldas_do_modelo.Verificador`.

O momento e a força normal da viga, na face do tubo, vão pelas duas chapas das mesas, e a cortante pela da alma. Cada chapa de mesa se confere na parede do tubo pela NBR 16239, Tabela 21 ou 22, na
solda dela com ele e, se é soldada na viga, na de obra. As vigas em volta, a ponta do pilar e a compressão dele entram como na viga soldada direto (D-4006 e D-4008)."""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import alma_fora_do_plano as af
from estructo.aco import cordoes as cd
from estructo.aco import ligacoes as lig
from estructo.aco.materiais import GAMA_A1
from estructo.aplicacoes import misula_na_alma as na
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.geometria import chapa_na_curva as cc
from estructo.modelo import perfis_metalicos as pf

NA_PONTA = 0.002                 # m
NO_EIXO = 0.0005                 # m, do meio da chapa ao eixo da viga: até aí ela está centrada
TABELA_21 = "NBR 16239, Tabela 21"
JUNTO_DA_FACE = 0.003            # m, da borda da chapa à face do tubo retangular
SO_A_CALCULADORA = "os parafusos, a seção líquida e a compressão da chapa se conferem na calculadora de ligações, e não aqui"
SO_A_CORTANTE = "a chapa da alma leva só a cortante: o momento e a força normal vão pelas chapas das mesas"
SO_UMA = "a viga só tem uma chapa de mesa soldada neste tubo, e a força dela não se separa da que vai pela alma"
SEM_A_DA_ALMA = "falta a chapa da alma soldada no tubo, que leva a cortante da viga"
NA_CHAPA = {x: x.replace("da mesa", "da chapa") for x in (af.MESA_ESTREITA, af.MESA_LARGA)}
EFETIVA = "a parede do tubo cede no meio da chapa: só {:.0f} % da largura dela conta na solda e na chapa"


@dataclass(frozen=True)
class _No:
    """A ponta de uma viga presa ao tubo pelas chapas das mesas."""
    pilar: object                # `misula_na_alma.ParedeDoTubo`
    no: tuple                    # a ponta da viga
    viga: object
    mesas: dict                  # {1: a chapa de cima, −1: a de baixo}
    alma: object | None


def _na_face(pilar, chapa) -> np.ndarray | None:
    """m, os cantos da borda da chapa de través na parede, ao longo dela; None se não é uma chapa assim."""
    if pilar.redondo:
        return pilar.local(cc.quinas(chapa, pilar.real))[:, 2] if cc.sai(chapa, pilar.real) is not None else None
    if chapa.nome or abs(float(chapa.R[:, 0] @ pilar.R[:, 0])) < 0.9999:
        return None
    uv = np.array(chapa.secao, float)
    q = pilar.local(chapa.origem + np.column_stack([np.full(len(uv), (chapa.s0 + chapa.s1) / 2), uv]) @ chapa.R.T)
    y = np.abs(q[:, 1])
    face = max(na.faces_da_alma(pilar))
    z = q[y < face + JUNTO_DA_FACE, 2]
    return z if y.min() > face - JUNTO_DA_FACE and np.ptp(q[:, 1]) < y.max() and len(z) > 1 and np.ptp(z) > cc.MENOR_BORDA else None


def _de(v, chapa) -> _No | str | None:
    """O nó da chapa; o motivo, se falta uma das de mesa; None se ela não é de uma ligação destas."""
    for tubo in (q for i in sorted(v.juntas[chapa.id]) for q in v.prismas.get(i, ()) if q.nome and pf.perfil(q.nome).forma in na.DE_TUBO):
        nos = {n for x in v.de if x[0] == chapa.id for u in v.de[x] for n in (u.a, u.b) if len(n) == 3 and n[2] != sm.MEIO and n[0] != tubo.id}
        for no in sorted(nos, key=str):
            viga = v.prismas[no[0]][no[1]]
            pilar = na._apoio(tubo, viga.R[:, 0])  # noqa: SLF001
            if pilar is None or pf.perfil(viga.nome).forma != "I" or not na._direta(pilar, viga):  # noqa: SLF001
                continue
            v0, v1 = sm.alturas(viga, viga.s0 if no[2] == 0 else viga.s1)
            mesas, alma = {}, None
            for q in (q for i in sorted({n[0] for u in v.de[no] for n in (u.a, u.b) if len(n) == 2}) if tubo.id in v.juntas[i] for q in v.prismas[i]):
                alto = float(viga.local(q.faces[0].mean(axis=0) / 2 + q.faces[1].mean(axis=0) / 2)[2])
                if _na_face(pilar, q) is not None and not v0 < alto < v1:
                    mesas[1 if alto > v1 else -1] = q
                elif abs(float(q.R[:, 0] @ tubo.R[:, 0])) < 0.02:
                    alma = q
            if mesas and chapa in (*mesas.values(), alma):
                return _No(pilar, no, viga, mesas, alma) if len(mesas) == 2 else SO_UMA
    return None


@dataclass(frozen=True)
class _Forcas:
    nomes: list[str]
    onde: dict                   # {1 ou −1: o ponto da face do tubo em que a chapa a recebe}
    F: dict                      # {1 ou −1: kN por combinação, no edifício}
    de_lado: np.ndarray          # kN·m por combinação: o momento no plano de cada chapa
    cortante: np.ndarray         # kN por combinação, no edifício


def _forcas(v, x: _No) -> _Forcas | None:
    """O equilíbrio da viga na face do tubo: com as chapas a `a` e `b` do eixo dela, f_a + f_b = F e a·f_a + b·f_b = M × e, com `e` o eixo do pilar. None se o pórtico não a tem."""
    p, e = x.pilar, x.pilar.R[:, 0]
    q = p.local(x.viga.origem + (x.viga.s0 if x.no[2] == 0 else x.viga.s1) * x.viga.R[:, 0])
    u = p.R.T @ x.viga.R[:, 0]
    face = na._na_face(p, float(p.local(x.viga.origem + (x.viga.s0 + x.viga.s1) / 2 * x.viga.R[:, 0])[1]))  # noqa: SLF001
    q = q + (face - q[1]) / u[1] * u
    centro = p.origem + p.R @ q
    lida = v._somar(na.na_ponta(v, p, x.no)[0], centro)  # noqa: SLF001
    if lida is None:
        return None
    nomes, F, M = lida
    alto = {k: float(sm.meio_da_chapa(p, c)[0] - q[0]) for k, c in x.mesas.items()}
    V = np.outer(F @ e, e)
    H, g = F - V, np.cross(M, e)
    f = {k: (g - alto[-k] * H) / (alto[k] - alto[-k]) for k in (1, -1)}
    return _Forcas(nomes, {k: centro + a * e for k, a in alto.items()}, f, M @ e / 2, V)


def _na_parede(v, x: _No, qual: int, f: _Forcas) -> tuple[list[tuple], list[str], float]:
    """([(conferência, combinação)], avisos, a parte da largura que conta) da chapa `qual` na parede do tubo."""
    p, faixas, medidas, de_lado = x.pilar, [], {}, {}
    for k in (1, -1):
        c = x.mesas[k]
        na_face = _na_face(p, c)
        b, t = float(np.ptp(na_face)), c.s1 - c.s0
        medidas[k] = b, t
        P = f.F[k] @ p.R[:, 1]
        fora = abs(float(na_face.min() + na_face.max()) / 2 - float(p.local(f.onde[k])[2]))               # a chapa mexida à mão, fora do eixo da viga: mais N·e
        de_lado[k] = np.abs(f.de_lado) + (np.abs(P) * fora if fora > NO_EIXO else 0.0)
        # Tabela 21: Mop,Rd = 0,5·b·N,Rd; somado por igual à força, e não ao quadrado, a favor da segurança. A 22 não dá Mop: a tensão na borda, N/A + M/W, na largura toda
        faixas.append(na._Faixa(float(sm.meio_da_chapa(p, c)[0]), b, t, np.where(P < 0, -1.0, 1.0) * (np.abs(P) + (2 if p.redondo else 6) * de_lado[k] / b),  # noqa: SLF001
                                abs(float(na_face.min() + na_face.max())) / 2))
    b, t = medidas[qual]
    aco, tubo, perfil = v.aco(x.mesas[qual]), v.aco(p.real), na._perfil(p)  # noqa: SLF001
    i = 0 if qual > 0 else 1
    _nomes, _faixas, feitas, avisos, _e = na._no_pilar(v, p, x.viga, (f.nomes, faixas), (na.DE_CIMA, na.DE_BAIXO), (), False, so=i)  # noqa: SLF001
    feitas = [(replace(c, titulo=NA_CHAPA.get(c.titulo, c.titulo), item=TABELA_21 if c.item == af.TABELA_3 else c.item), caso) for c, caso in feitas
              if not p.redondo or c.titulo != af.PUNCAO_DA_MESA]
    gn, normal = max(af.gama_n(a.fy) for a in (aco, tubo)), np.abs(f.F[qual] @ p.R[:, 1])
    com_momento = normal + 6 * de_lado[qual] / b                         # b·(N/A + M/W)·t
    j, k = int(com_momento.argmax()), int(np.abs(faixas[i].forca).argmax())
    t0 = perfil.tw / 1000
    conta = af.largura_efetiva(perfil.h / 1000 - 2 * t0, t0, b, tubo.fy, t, aco.fy)          # a favor da segurança, como na D-4008
    if p.redondo:
        feitas.append((lig.Conferencia(af.PUNCAO_DA_MESA, TABELA_21, float(com_momento[j]), 2.2 * t0 * 0.6 * tubo.fy / GAMA_A1 / af.gama_n(tubo.fy) * b * af.KN, "kN", passos=(
            lig.Passo("Força da chapa na parede", float(normal[j]), "kN"), lig.Passo("Momento no plano da chapa", float(de_lado[qual][j]), "kN·m"), lig.Passo("t", 1000 * t0, "mm"),
            lig.Passo("Largura da chapa", 1000 * b, "mm"), lig.Passo("fy", tubo.fy, "MPa"))), f.nomes[j]))
    feitas.append((lig.Conferencia("Chapa da mesa, na largura efetiva", "5.2.2", abs(float(faixas[i].forca[k])), conta * t * aco.fy * af.KN / GAMA_A1 / gn, "kN", passos=(
        lig.Passo("Largura da chapa", 1000 * b, "mm"), lig.Passo("Largura efetiva", 1000 * conta, "mm"), lig.Passo("t", 1000 * t, "mm"), lig.Passo("fy", aco.fy, "MPa"),
        lig.Passo("γn", gn, ""))), f.nomes[k]))
    return feitas, [*avisos, *([EFETIVA.format(100 * conta / b)] if conta < b else [])], conta / b


def da_solda(v, s, a, b, grupos: list[cd.Grupo], perna: float):
    """(conferências, caso, aviso) da solda de uma chapa destas com o tubo ou com a viga, ou (situação, motivo); None se não é uma delas."""
    for chapa, outra in ((a, b), (b, a)):
        if chapa.nome or not outra.nome or (x := _de(v, chapa)) is None:
            continue
        no_tubo = pf.perfil(outra.nome).forma in na.DE_TUBO
        if isinstance(x, str):
            return (sm.SEM_CONTA, x) if no_tubo else None
        if not no_tubo and (outra is not x.viga or chapa is x.alma):
            return None
        meio = x.viga.origem + (x.viga.s0 if x.no[2] == 0 else x.viga.s1) * x.viga.R[:, 0]
        if x.pilar.redondo and abs(float(x.pilar.local(meio)[2])) > na.CENTRADA * pf.perfil(x.pilar.nome).h / 1000:
            return sm.SEM_CONTA, na.FORA_DO_EIXO
        if x.alma is None:
            return sm.SEM_CONTA, SEM_A_DA_ALMA
        if (f := _forcas(v, x)) is None:
            return sm.SEM_CONTA, sm.FORA_DO_PORTICO
        try:
            return _conferir(v, s, x, f, chapa, no_tubo, grupos, perna, (v.aco(a), v.aco(b)))
        except cd.SemConta as erro:
            return sm.SEM_CONTA, str(erro)
    return None


def _conferir(v, s, x: _No, f: _Forcas, chapa, no_tubo: bool, grupos, perna: float, acos: tuple):
    qual = next((k for k, c in x.mesas.items() if c is chapa), 0)
    feitas, avisos, efetiva = [], [SO_A_CORTANTE], 1.0
    if qual and no_tubo:
        feitas, avisos, efetiva = _na_parede(v, x, qual, f)
        avisos.append(SO_A_CALCULADORA)
    elif qual:
        avisos = [SO_A_CALCULADORA]
    e = x.pilar.R[:, 0]
    F = f.F[qual] if qual else f.cortante
    if max(np.abs(F).max(), np.abs(f.de_lado).max() if qual else 0.0) < sm.MIUDO:
        return sm.SEM_ESFORCO, sm.SEM_FORCA
    melhor = None
    for g in grupos:
        M = 0.0 * F
        if qual:                                     # a força, no plano dos cordões: a excentricidade da meia espessura é da chapa
            braco = f.onde[qual] - g.centro
            M = np.outer(f.de_lado, e) + np.cross(braco - (braco @ e) * e, F)
        lista = cd.com_as_combinacoes(g, s.tipo, perna, s.eletrodo, acos, F, M)
        if lista and (melhor is None or lista[0][0].aproveitamento > melhor[0][0].aproveitamento):
            melhor = lista
    # a chapa não passa a força por igual à parede, que cede no meio: o esforço por metro sobe na largura que conta
    feitas += [(replace(c, sd=c.sd / efetiva) if c.unidade == "kN/m" else c, f.nomes[k]) for c, k in melhor or ()]
    if not feitas:
        return sm.ATENDE, "penetração total: vale o metal-base"
    feitas.sort(key=lambda y: (y[0].disposicao, -y[0].aproveitamento))
    return [c for c, _caso in feitas], feitas[0][1], "; ".join(avisos)


def sem_o_da_folga(v, a, b, grupos):
    """Os grupos da solda da chapa na viga sem o cordão da ponta dela, que fica na folga até o tubo, sem lugar para soldar. Em «dois lados», os cordões são os que correm ao longo da viga."""
    chapa, viga = (b, a) if a.nome else (a, b)
    if isinstance(grupos, str) or chapa.nome or not viga.nome or not isinstance(x := _de(v, chapa), _No) or viga is not x.viga or chapa is x.alma:
        return grupos
    ponta = viga.s0 if x.no[2] == 0 else viga.s1
    saida = [cd.Grupo([c for c in g.cordoes if max(abs(float(viga.local(q)[0]) - ponta) for q in (c.a, c.b)) > NA_PONTA], g.da_chapa, g.aviso) for g in grupos]
    return [g for g in saida if any(abs(float((c.b - c.a) @ viga.R[:, 0])) > 0.7 * c.comprimento for c in g.cordoes)] or grupos

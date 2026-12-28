"""MET.9y: a terça de perfil I em cima da viga, pela mesa de baixo, na macro «Viga sobre o apoio». Sem Qt.

A ligação é a de `ligacoes_assento`, montada no plano da terça, que acompanha a água. A terça sobe do eixo até a mesa de baixo encostar na viga mais alta das que a
recebem, como no suporte de chapa (`ligacoes_metalicas._sobe`); nas outras, o vão que fica é o calço.
"""
from __future__ import annotations

import math

import numpy as np

from estructo.aco import ligacao_tipos as lt
from estructo.geometria import ligacoes_assento as la
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.ligacoes_modelo import LigacaoInvalida

ASSENTA = math.cos(math.radians(0.5))                       # entre a mesa da terça e a da viga
EM_CIMA_DE_OUTRA = 0.7                                      # até este cosseno com a vertical quem recebe é viga ou banzo, e não pilar


def e_terca_em_i(tipo: str, objeto) -> bool:
    return tipo == ps.BARRA and getattr(objeto, "funcao", "") == "Terça" and objeto.perfil in pf.catalogo() and pf.perfil(objeto.perfil).forma == "I"


def cuida(obra, terca: str, apoio: str) -> bool:
    """Se a macro é a da terça de perfil I sobre viga ou banzo; em cima do pilar vale a de sempre."""
    return e_terca_em_i(*obra.todas[terca]) and all(abs(float(w.R[2, 0])) < EM_CIMA_DE_OUTRA for w in obra.de[apoio])


def apoiar(obra, v: dict, f) -> None:
    ident, apoio, *resto = obra.x.pecas[:3]
    if pf.perfil(obra.de[apoio][0].nome).forma != "I":
        raise LigacaoInvalida(f"{obra.nome(apoio)} não é perfil I: a terça se parafusa na mesa de cima dele")
    lidas = [_ler(obra, i, apoio) for i in (ident, *resto)]
    (a, w), b = lidas[0], lidas[-1][0]
    if resto:
        if not e_terca_em_i(*obra.todas[resto[0]]):
            raise LigacaoInvalida(f"{obra.nome(resto[0])} não é terça de perfil I")
        if a.ponta is None or b.ponta is None or math.dist(a.O, b.O) > gl.NA_PONTA:
            raise LigacaoInvalida("duas terças só dividem o apoio em que as duas acabam")
        if abs(float(a.X @ b.X)) < gl.MESMO_LADO or float(a.Y @ b.Y) < gl.MESMO_LADO:
            raise LigacaoInvalida("as duas terças do apoio têm de estar alinhadas")
    sobem = [gl._sobe(obra, t) for t, _w in lidas]  # noqa: SLF001
    vaos = [sobe + t.fundo - gl._em_baixo_da_terca(t, w) for (t, _w), sobe in zip(lidas, sobem, strict=True)]  # noqa: SLF001
    if max(vaos) - min(vaos) > 1000 * la.ENCAIXE:
        raise LigacaoInvalida("as duas terças chegam ao apoio em alturas diferentes: a mais baixa também tem de encostar nas outras vigas dela")
    vao = vaos[0]
    if vao > ps.ESPESSURA_MAXIMA:
        raise LigacaoInvalida(f"{a.barra.nome} passa {vao:.0f} mm acima de {obra.nome(apoio)}: outro apoio dela é mais alto")
    vao = round(vao, 2) if vao > 1000 * la.ENCAIXE else 0.0
    if v["espessura"] is not None:                          # é o mínimo do calço: quem o levanta mais é o apoio mais alto
        if vao > v["espessura"] + 1.0:
            f.avisar(f"O calço de {a.barra.nome} em {obra.nome(apoio)} fica com {vao:.1f} mm, mais que os {v['espessura']:.1f} mm pedidos: outro apoio dela é mais alto.".replace(".", ",", 2))
        v = {**v, "espessura": None}
    # X vai para o lado em que a terça segue
    depois, antes = a.barra.comprimento - a.s + a.barra.ponta_fim, a.s + a.barra.ponta_inicio
    X = a.X if depois >= antes else -a.X
    alem = min(depois, antes)
    e = la.Encontro(a.perfis[0].nome, w.nome, lt.NA_MESA_DA_VIGA, 0.0, bool(resto) or alem > la.SEGUE, bool(resto),
                    b.perfis[0].nome if resto and b.perfis[0].nome != a.perfis[0].nome else "", vao=vao)
    if not e.segue and v["sobra"] is None:
        v = {**v, "sobra": max(la.medidas_ou_erro(v, e).assento.sobra, round(1000 * alem, 1))}
    p, g = la.montar(lm.SOBRE, v, e, f.auto)
    f.auto.update(espessura=vao, **({} if e.segue else {"sobra": p.assento.sobra}))
    O = a.O + (sobem[0] + a.fundo + 500 * p.viga.secao.h) / 1000 * a.Y
    lugar = la._Lugar(np.column_stack([X, np.cross(a.Y, X), a.Y]), np.zeros(3), O)  # noqa: SLF001
    la._levar(obra, f, v, p, g, lugar, {la.VIGA: ident, la.PILAR: apoio, **({la.VIGA + lt.OUTRO: resto[0]} if resto else {})}, "")  # noqa: SLF001
    for (t, _w), sobe in zip(lidas, sobem, strict=True):
        if sobe:
            f.desvios.append((t.ident, lm.INTEIRA, gl._t(sobe / 1000 * t.Y)))  # noqa: SLF001
        if resto or not e.segue:                            # acaba junto da vizinha ou na sobra
            no_comeco = t.s < t.barra.comprimento / 2
            passa = 1000 * (t.s + t.barra.ponta_inicio if no_comeco else t.barra.comprimento - t.s + t.barra.ponta_fim)
            avanca = -p.assento.entre_vigas / 2 - passa if resto else max(0.0, p.assento.sobra - passa)
            f.desvios.append((t.ident, 0 if no_comeco else 1, gl._t(avanca / 1000 * (-t.X if no_comeco else t.X))))  # noqa: SLF001
    la._vista(f, p, e)  # noqa: SLF001


def _ler(obra, ident: str, apoio: str):
    """(a terça no apoio, o trecho dele): recusa a mesa que não assenta e a que cai além da ponta da viga."""
    barra = obra.todas[ident][1]
    achado = gl._quem_apoia(barra, obra.de[apoio])  # noqa: SLF001
    if achado is None:
        raise LigacaoInvalida(f"{obra.nome(ident)} {la.FORA_DO_EIXO} de {obra.nome(apoio)}")
    s, w = achado
    t = gl._ler_no_suporte(obra.nome(ident), barra, obra.de[ident], s)  # noqa: SLF001
    t.ident = ident
    if abs(float(t.X @ w.R[:, 0])) > gl.ESQUADRO:
        raise LigacaoInvalida(f"{obra.nome(ident)} não cruza {obra.nome(apoio)} em esquadro")
    if abs(float(t.Y @ w.R[:, 2])) < ASSENTA:
        raise LigacaoInvalida(f"a mesa de baixo de {obra.nome(ident)} não assenta em {obra.nome(apoio)}: gire a terça com a inclinação da água")
    meia, onde = pf.perfil(t.perfis[0].nome).b / 2000, float(w.local(t.O)[0])
    if not w.s0 - 1e-3 <= onde - meia or not onde + meia <= w.s1 + 1e-3:
        raise LigacaoInvalida(f"a mesa de {obra.nome(ident)} cai além da ponta de {obra.nome(apoio)}: prolongue-a, afaste a terça da ponta ou, na cumeeira, use uma terça de cada lado")
    return t, w


def pares(edificio, todas, ids) -> list[list[str]]:
    """[terça, viga] ou [terça, viga, a outra terça] de cada apoio ainda sem ligação das terças de perfil I escolhidas."""
    return [[tercas[0], apoio, *tercas[1:]] for apoio, *tercas in gl._suportes_a_criar(edificio, todas, ids, em_i=True)]  # noqa: SLF001

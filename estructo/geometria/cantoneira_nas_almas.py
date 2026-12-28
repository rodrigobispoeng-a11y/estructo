"""AS.9u4: a macro «Cantoneira nas almas»: a chapa dobrada que liga a ponta de um perfil U ou Ue dobrado à alma de outro, como no contorno dos vãos da
cobertura (D-4040). Sem Qt.

As medidas vazias são as que o cálculo usa (`aco.ligacao_requadro`). X sai da alma do apoio para dentro da peça e Z sobe na altura dos perfis.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from estructo.geometria.ligacoes_metalicas import (
    ALEM,
    ESQUADRO,
    PARA_FORA,
    TOCO,
    LigacaoInvalida,
    Vista,
    _alma,
    _conferir_furos,
    _d,
    _numero,
    _pontas,
    _retangulo,
    _secao_mm,
    _t,
    _uni,
)
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import perfis_metalicos as pf

PERTO_DA_PONTA = 0.40            # m, na alma do apoio: daí para menos as duas cantoneiras dividem o lugar
SOBRE_A_ALMA = 0.5               # mm


@dataclass
class _NaAlma:
    q: object                    # o prisma da peça
    w: object                    # o do apoio
    o: np.ndarray                # onde o eixo da peça encontra a face da alma do apoio
    X: np.ndarray
    Z: np.ndarray
    fim: np.ndarray              # a ponta da peça inteira
    em_pe: bool = False          # como em `ligacoes_metalicas._Encontro`: a escolha entre a face e o topo do pilar não se aplica aqui

    def altura(self) -> float:
        """mm, do meio da altura do apoio ao da peça."""
        return 1000 * float((self.o - self.w.origem) @ self.Z)


def _dobrado(obra, i: str, q) -> None:
    if pf.perfil(q.nome).familia not in (pf.U_DOBRADO, pf.UE_DOBRADO):
        raise LigacaoInvalida(f"{obra.nome(i)}: a cantoneira nas almas é dos perfis U e Ue dobrados")


def encontros(obra, peca: str, apoio: str) -> list[_NaAlma]:
    """Cada ponta da peça que chega, no esquadro, à alma do apoio."""
    saida, torta = [], False
    for q in obra.de[peca]:
        if q.s1 - q.s0 < TOCO:
            continue
        for ponta, fora in _pontas(q):
            for w in obra.de[apoio]:
                _dobrado(obra, peca, q)
                _dobrado(obra, apoio, w)
                n = w.R[:, 1]
                passo = float(fora @ n)
                if abs(passo) < 0.5:
                    continue
                X = -n if passo > 0 else n
                face = (_alma(w)[0] if passo > 0 else _alma(w)[1]) / 1000.0
                anda = (face - float((ponta - w.origem) @ n)) / passo          # da ponta à alma, para fora
                o = ponta + anda * fora
                no_apoio = w.local(o)
                altura = max(b for _a, b in w.secao)
                if not (-min(PARA_FORA, (q.s1 - q.s0) / 2) <= anda <= ALEM and w.s0 - 1e-6 <= no_apoio[0] <= w.s1 + 1e-6 and abs(no_apoio[2]) < altura):
                    continue
                Z = w.R[:, 2]
                if abs(passo) < 1 - ESQUADRO or abs(float(q.R[:, 2] @ Z)) < 1 - ESQUADRO:
                    torta = True
                    continue
                saida.append(_NaAlma(q, w, o, X, Z if Z[2] >= 0 else -Z, ponta + 0.005 * fora))
    if not saida:
        raise LigacaoInvalida(f"{obra.nome(peca)} chega fora do esquadro a {obra.nome(apoio)}" if torta else
                              f"nenhuma ponta de {obra.nome(peca)} chega à alma de {obra.nome(apoio)}")
    return sorted(saida, key=lambda e: (round(float(e.o[2]), 3), *np.round(e.o[:2], 3).tolist()))


def _para_o_lado(e: _NaAlma, lado: str) -> np.ndarray:
    """Para onde a cantoneira se dobra, na largura da peça: as costas da alma, a não ser que ali fique a ponta do apoio."""
    a, b = _alma(e.q)
    us = [u for u, _v in _secao_mm(e.q)]
    costas = (-1.0 if a - min(us) < max(us) - b else 1.0) * e.q.R[:, 1]
    if lado == lm.AUTOMATICO:
        s, eixo = e.w.local(e.o)[0], e.w.R[:, 0]
        ate, ponta = min((s - e.w.s0, -eixo), (e.w.s1 - s, eixo), key=lambda x: x[0])
        return costas if ate > PERTO_DA_PONTA else -np.sign(float(ponta @ costas)) * costas
    return costas if lado == lm.PELAS_COSTAS else -costas


def fazer(obra, v: dict, f) -> None:
    from estructo.aco import ligacao_requadro as lr
    from estructo.aco.barras import NaoPrevisto
    from estructo.aco.materiais import aco
    from estructo.aco.secoes import secao
    peca, apoio = obra.x.pecas[:2]
    d, furo = _d(v)
    for k, e in enumerate(encontros(obra, peca, apoio)):
        s, t = _numero(k), v["espessura"]
        mesas = max(1000 * float((e.w.origem - e.o) @ e.X + u * float(e.w.R[:, 1] @ e.X)) for u, _v in e.w.secao)        # da face da alma à ponta delas
        aberto = mesas > 1.0
        secoes, desnivel = (secao(e.q.nome), secao(e.w.nome)), e.altura()
        try:
            c = lr.cantoneira(*secoes, aberto, d / 1000, v["borda_peca"] / 1000, aco(v["aco"]), t / 1000, desnivel / 1000)
        except (NaoPrevisto, ValueError) as motivo:
            raise LigacaoInvalida(str(motivo).rstrip(".")) from None
        baixo, alto = (1000 * z - desnivel for z in lr.faixa_comum(*secoes, aberto, desnivel / 1000))                    # do meio da peça
        recuo = max(mesas, 0.0) + v["folga"]
        ate = recuo + v["borda_peca"]
        f.auto.update(altura=1000 * c.altura, entre=1000 * c.entre, sobe=(baixo + alto) / 2, aba_peca=ate + 1000 * c.borda, aba_apoio=v["gramil"] + 1000 * c.borda)
        m = {q: f.auto[q] if v[q] is None else v[q] for q in ("altura", "entre", "sobe", "aba_peca", "aba_apoio")}
        fundo, topo = m["sobe"] - m["altura"] / 2, m["sobe"] + m["altura"] / 2
        if fundo < baixo - SOBRE_A_ALMA or topo > alto + SOBRE_A_ALMA:
            raise LigacaoInvalida(f"a cantoneira de {m['altura']:.0f} mm não cabe na altura que as duas almas têm em comum, de {alto - baixo:.0f} mm")
        zs = [m["sobe"] + m["entre"] / 2, m["sobe"] - m["entre"] / 2]
        na_peca, no_apoio = ([(x, z, furo) for z in zs] for x in (ate, v["gramil"]))
        contornos = [_retangulo(0.0, m[q], fundo, topo) for q in ("aba_peca", "aba_apoio")]
        for contorno, furos in zip(contornos, (na_peca, no_apoio), strict=True):
            _conferir_furos(f, contorno, furos, d)
        # a dobra fica no canto entre a alma do apoio e a face da alma da peça em que a aba encosta
        N = _para_o_lado(e, v["lado"])
        face = max(float(a * (e.q.R[:, 1] @ N)) for a in _alma(e.q))
        canto = e.o + face / 1000.0 * N
        V = _uni(np.cross(N, e.X))
        sobe = 1.0 if V @ e.Z > 0 else -1.0
        f.chapa(f"CD{s}", canto, _uni(e.X), V, [(x, sobe * z) for x, z in contornos[0]][::int(sobe)], t, v["aco"], aba=m["aba_apoio"])

        def ponto(x, y, z, canto=canto, e=e, N=N):
            return canto + (x * e.X + y * N + z * e.Z) / 1000.0
        f.parafusar(f"PF{s}", [ponto(x, t, z) for x, z, _d0 in na_peca], -N, v)
        f.parafusar(f"PA{s}", [ponto(t, y, z) for y, z, _d0 in no_apoio], -e.X, v)
        f.cortar(peca, e.o + recuo / 1000.0 * e.X, e.fim, _t(-e.X))
        if f.vista is None:
            h, h_apoio, fim = 500 * secoes[0].h, 500 * secoes[1].h, m["aba_peca"] + 60.0
            f.vista = Vista(contornos[0], na_peca, [_retangulo(recuo, fim, -h, h), _retangulo(-secoes[1].tw * 1000, 0.0, -h_apoio - desnivel, h_apoio - desnivel)],
                            "Aba da cantoneira na peça, vista de lado")

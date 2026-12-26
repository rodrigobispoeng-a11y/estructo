"""L.7c2 (29/11/2026, D-495): punção da laje lisa maciça com ρ e d pelas barras reais do negativo sobre o pilar
(L.7c1, D-1031) e o colapso progressivo pelas barras de baixo que atravessam o pilar.

Oráculos à mão, sem o código do Estructo (NBR 6118:2023):

1. Camada de baixo que atravessa o pilar (19.5.4: As,ccp = barras inferiores que cruzam as faces do pilar). Pilar de
   x = 4,85 a 5,15 m e y = 4,85 a 5,15 m (30 × 30 cm):
   - ø 8 c/10 em x, trecho reto de 0 a 10 m, distribuída de y = 0,05 a 9,95 m: atravessa; camada (8 mm, 10 cm);
   - outra em x, ø 10 c/20, distribuída de y = 0,05 a 9,95: As/m = 0,785398/0,20 = 3,927 cm²/m < 0,502655/0,10 =
     5,027 cm²/m do ø 8 c/10: vale a de menor As/m, a ø 10 c/20 (conservador);
   - barra que termina em x = 5,00 (antes da face direita do pilar) ou distribuída de y = 5,00 a 9,95 (não cobre a
     face) não atravessa; barra de cima não conta.
2. As,ccp de um pilar interno 30 × 30 com ø 8 c/10 nas duas direções (regra do CalcPunc, mínimo de 2 por face,
   20.3.1): n = ⌊30/10⌋ = 3 por face, 4 faces: 12 × π·0,8²/4 = 12 × 0,502655 = 6,03186 cm². Necessária (19.5.4):
   As,ccp ≥ 1,5·FSd/fyd com FSd = 1,2·Fk e fyd = 50/1,15 = 43,478 kN/cm².
3. Faixa de referência do ρ (19.5.3.2): pilar de 30 cm + 3d de cada lado, d = (dx + dy)/2. No Piso 1 do edifício de
   teste do TQS (laje lisa de 20 cm), P8 com dx = 15,9 e dy = 14,1 cm: d = 15,0 cm → 0,30 + 6 × 0,15 = 1,20 m; P7 com
   dx = 15,7 e dy = 13,7: d = 14,7 cm → 0,30 + 0,882 = 1,182 m.
4. Altura útil pelas bitolas reais (regra do CalcPunc, `alturas_uteis`: estribo entre a face e as barras, camada
   externa em x): dx = h − c − φt − φx/2, dy = h − c − φt − φx − φy/2.
"""
from __future__ import annotations

import dataclasses
import math

import pytest

pytestmark = pytest.mark.usefixtures("lajes_materiais_classe_antes_d2430", "fundacoes_materiais_classe_antes_d2430", "faixas_d444",
                                      "puncao_altura_util_camadas")   # D-3020: d da camada real; D-1396: oráculo da laje lisa com %M1 0,90 e %M2 0,05

from estructo.lajes import armacao as am
from estructo.lajes import dimensionamento as ldm
from estructo.modelo import Criterio
from estructo.puncao import do_modelo as pdm
from estructo.puncao.calcpunc import calculo as calc

A8 = math.pi * 0.8 ** 2 / 4.0
CAIXA = (4.85, 5.15, 4.85, 5.15)


def _pos_x(phi, s, u0=0.0, u1=10.0, t0=0.05, t1=9.95, face=ldm.INFERIOR):
    n = round((t1 - t0) / s) + 1
    f = am.Faixa([(u0, 5.3), (u1, 5.3)], (3.0, t0), (3.0, t1), n, "", "x", "x")
    return am.PosicaoLaje(0, ldm.POSITIVA_2D, face, "x", phi, s,
                          [0, round((u1 - u0) * 100), 0], [f])


@pytest.mark.norma("NBR 6118", "19.5.4")
def test_camada_de_baixo_que_atravessa_o_pilar_a_mao():
    assert pdm.positivo_sobre([_pos_x(8.0, 0.10)], "x", CAIXA) == calc.Barras(8.0, 10.0)
    # duas: vale a de menor As/m (3,927 < 5,027 cm²/m)
    assert pdm.positivo_sobre([_pos_x(8.0, 0.10), _pos_x(10.0, 0.20)], "x", CAIXA) == calc.Barras(10.0, 20.0)
    # não atravessam: termina antes da face, não cobre a face na transversal, barra de cima, outra direção
    for pos in ([_pos_x(8.0, 0.10, u1=5.0)], [_pos_x(8.0, 0.10, t0=5.0)], [_pos_x(8.0, 0.10, face=ldm.SUPERIOR)]):
        assert pdm.positivo_sobre(pos, "x", CAIXA) is None
    assert pdm.positivo_sobre([_pos_x(8.0, 0.10)], "y", CAIXA) is None


# --- no modelo: Piso 1 do edifício de teste do TQS (laje lisa maciça de 20 cm, P7, P8 e P9 internos) ---------------
@pytest.fixture(scope="module")
def piso1():
    from estructo.lajes import processamento as lpr
    from tools.edificio_teste_tqs import projeto_teste
    proj = projeto_teste(horizontais=False)
    ed = proj.edificios[0]
    proj.criterios.append(Criterio("puncao_rho_aco_necessario", False, "edifício", ed.id))       # o módulo é a regra das barras; o padrão é a D-3945
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 1")
    res, avisos = pdm.processar_pavimento(proj, ed, pav.id)
    lp = next(iter(lpr.processar_pavimento(proj, ed, pav.id).lajes.values()))
    return {r.nome: r for r in res}, avisos, lp, (ed, pav)


@pytest.mark.norma("NBR 6118", "19.5.3.2")
def test_rho_e_d_pelas_barras_do_negativo_sobre_o_pilar(piso1):
    res, avisos, _lp, _m = piso1
    assert not avisos and sorted(res) == ["P7", "P8", "P9"]
    rho_min = 0.0015                                                   # Tabela 17.3, fck 30
    for nome, pp in res.items():
        assert pp.taxas is not None and pp.origem_taxas == "negativo sobre o pilar", nome
        tx, ty = pp.taxas
        lj = pp.entrada.laje
        # oráculo 4: d pela bitola real das barras contadas
        ct = 20.0 - lj.cobrimento - pp.entrada.armadura.phi / 10.0
        assert lj.dx == pytest.approx(ct - tx.bitola / 20.0), nome
        assert lj.dy == pytest.approx(ct - tx.bitola / 10.0 - ty.bitola / 20.0), nome
        # oráculo 3: faixa = pilar + 3d de cada lado
        d = (lj.dx + lj.dy) / 200.0
        assert tx.largura == pytest.approx(0.30 + 6.0 * d) and ty.largura == pytest.approx(0.30 + 6.0 * d)
        # ρ = ΣAs/(largura·d) e o resultado usa essas taxas
        assert tx.rho == pytest.approx(tx.area / (tx.largura * 100.0 * lj.dx))
        assert ty.rho == pytest.approx(ty.area / (ty.largura * 100.0 * lj.dy))
        assert tx.rho > rho_min and ty.rho > rho_min
        r = pp.resultado
        assert r.rho_x == pytest.approx(tx.rho) and r.rho_y == pytest.approx(ty.rho)
        assert any("negativo sobre o pilar" in a and "D-495" in a for a in pp.avisos)
        assert not any("mínima da Tabela 17.3" in a for a in pp.avisos)
    # caso do oráculo 3 na grelha como o TQS (K.3d5b2, D-1071, ok do Eng. Rodrigo em 30/11/2026): negativo dos P7 e
    # P8 em ϕ 16 nas duas direções (antes ϕ 20 pela grelha antiga). À mão: ct = 20 − 2,5 − 0,8 = 16,7;
    # dx = 16,7 − 1,6/2 = 15,9; dy = 16,7 − 1,6 − 1,6/2 = 14,3; d = 15,1 cm → 0,30 + 6 · 0,151 = 1,206 m
    assert (res["P8"].entrada.laje.dx, res["P8"].entrada.laje.dy) == pytest.approx((15.9, 14.3))
    assert res["P8"].taxas[0].largura == pytest.approx(1.206)
    assert res["P7"].taxas[0].largura == pytest.approx(1.206)


def test_as_barras_contadas_sao_as_do_negativo_sobre_o_pilar(piso1):
    """Toda barra contada é de cima e passa sobre o pilar: só com as posições do negativo sobre o pilar (L.7c1) a
    contagem sai igual (nenhuma outra barra de cima cobre a face do pilar mais 3d na laje lisa do Piso 1)."""
    res, _av, lp, (ed, pav) = piso1
    so_pilar = [p for p in lp.armacao.posicoes if p.papel == ldm.NEGATIVA_PILAR]
    for pp in res.values():
        laje = next(la for la in pav.lajes if la.id == pp.laje_id)
        xs, ys = zip(*laje.contorno)
        pil = next(p for p in ed.pilares if p.id == pp.pilar_id)
        caixa = pdm._caixa(pdm.secao_do_pilar(ed, pav, pil)[0])
        d = (pp.entrada.laje.dx + pp.entrada.laje.dy) / 200.0
        for t in pp.taxas:
            so = pdm.taxa_na_direcao(so_pilar, t.direcao, caixa, d, (min(xs), max(xs), min(ys), max(ys)),
                                     lambda f, t=t: t.d, 0.0015)
            assert (so.barras, so.area) == pytest.approx((t.barras, t.area)), (pp.nome, t.direcao)


@pytest.mark.norma("NBR 6118", "19.5.4")
def test_colapso_progressivo_pelas_barras_de_baixo(piso1):
    res, _av, _lp, _m = piso1
    for nome, pp in res.items():
        lj = pp.entrada.laje
        assert lj.pos_x is not None and lj.pos_y is not None, nome
        col = pp.resultado.colapso
        assert col.verificado
        # oráculo 2 (camadas reais das duas direções)
        n_x = max(2, math.floor(30.0 / lj.pos_x.s + 1e-9))
        n_y = max(2, math.floor(30.0 / lj.pos_y.s + 1e-9))
        a_x = math.pi * (lj.pos_x.phi / 10.0) ** 2 / 4.0
        a_y = math.pi * (lj.pos_y.phi / 10.0) ** 2 / 4.0
        # (L.7c3: as barras adicionais contra colapso aparecem à parte, «…, adicional»; aqui só a positiva)
        as_pos = sum(n * math.pi * (phi / 10.0) ** 2 / 4.0 for face, n, phi in col.barras if "adicional" not in face)
        assert as_pos == pytest.approx(2 * n_x * a_x + 2 * n_y * a_y)
        fk = 10.0 * max(c.fk for c in pp.entrada.carregamentos)              # tf → kN (KN_POR_TF)
        assert col.as_nec == pytest.approx(1.5 * 1.2 * fk / (50.0 / 1.15))
        assert pp.ok == (col.ok and pp.ok)
    # no Piso 1, na grelha como o TQS (K.3d5b2, D-1071, ok do Eng. Rodrigo em 30/11/2026; antes ø 8 c/10 nas duas),
    # a positiva sobre o P8 é ø 10 c/12 em x (2 por face: ⌊30/12⌋ = 2) e ø 8 c/10 em y (3 por face): 4 ø 10 + 6 ø 8 =
    # 4 · 0,78540 + 6 · 0,50265 = 6,1575 cm² (oráculo 2), abaixo da necessária: só ela não atende; a L.7c3 completa
    # com as barras adicionais (tests/test_lajes_colapso_l7c3.py). D-1083 (ok do Eng. Rodrigo em 06/12/2026): com a
    # ponta plastificada da laje no pilar de borda, como no .GRE do TQS deste Piso 1, o positivo em x passa a ser armado
    # pelas faixas e a faixa sobre o P8 sai c/12 (antes c/15); o número de barras por face e a conta não mudam
    p8 = res["P8"]
    assert (p8.entrada.laje.pos_x, p8.entrada.laje.pos_y) == (calc.Barras(10.0, 12.0), calc.Barras(8.0, 10.0))
    col = p8.resultado.colapso
    as_pos = sum(n * math.pi * (phi / 10.0) ** 2 / 4.0 for face, n, phi in col.barras if "adicional" not in face)
    assert as_pos == pytest.approx(6.1575, abs=1e-4) and as_pos < col.as_nec


def test_memoria_mostra_as_barras_e_o_colapso(piso1):
    from estructo.puncao import memoria_puncao as mp
    m = mp.memoria(piso1[0]["P8"])
    dados = dict(next(s for s in m.secoes if s.titulo == "Dados").blocos[0].pares)
    assert "negativo sobre o pilar" in dados["Taxa de flexão"] and "D-495" in dados["Taxa de flexão"]
    col = next(s for s in m.secoes if s.titulo == "Colapso progressivo")
    assert any("ø 10 (esquerda)" in f for b in col.blocos for f, _n in getattr(b, "linhas", ()))   # K.3d5b2
    assert not any("colapso progressivo: conferir" in p for p in m.pendencias)


def test_laje_com_vigas_segue_os_criterios():
    """No Tipo (lajes apoiadas em vigas) nenhum pilar tem negativo da L.7c1: nada muda (critérios, D-490)."""
    from tools.edificio_teste_tqs import projeto_teste
    proj = projeto_teste(horizontais=False)
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == "Tipo")
    res, _ = pdm.processar_pavimento(proj, ed, pav.id)
    assert all(r.taxas is None and r.entrada.laje.pos_x is None for r in res)


def test_criterio_nao_volta_a_minima(monkeypatch):
    from estructo import criterios as cr
    from tools.edificio_teste_tqs import projeto_teste
    original = cr.valor_efetivo

    def valor_efetivo(chave, *args, **kwargs):
        v = original(chave, *args, **kwargs)
        return dataclasses.replace(v, valor=False) if chave == "puncao_rho_pelas_barras" else v
    monkeypatch.setattr(cr, "valor_efetivo", valor_efetivo)
    proj = projeto_teste(horizontais=False)
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 1")
    res, _ = pdm.processar_pavimento(proj, ed, pav.id)
    assert res and all(r.taxas is None and r.entrada.laje.pos_x is None for r in res)
    assert all(any("mínima da Tabela 17.3" in a for a in r.avisos) for r in res)

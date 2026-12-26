"""Q.9g2 (D-254): o detalhe da estaca é exatamente o que sai do FundaCalc; a tabela é a geral da folha.

Oráculos: o próprio FundaCalc trazido sem mudar o cálculo (os testes dele estão em `tests/fundacalc`) e uma conta à
mão das posições (quantidade = barras × estacas; total da posição variável = soma das peças).
"""
from __future__ import annotations

import collections
import io

import ezdxf
import pytest

from estructo.desenho import documento as dd
from estructo.desenho import dxf_documento as dxd
from estructo.desenho import relacao_ferros as rf
from estructo.fundacoes.estacas import detalhe as de
from estructo.fundacoes.estacas.fundacalc import dxf_armadura as dx

EST = de.Estaca(0.40, 12.0)


def _fundacalc(qtd):
    res, ra, par = de.dimensionar(EST)
    dados = dx.gerar_dxf(res, ra, par, qtd, "", com_tabelas=False)
    return res, ra, ezdxf.read(io.StringIO(dados.decode("utf-8")))


def test_armadura_e_a_do_fundacalc_e_atende():
    res, ra, _par = de.dimensionar(EST)
    assert ra.aplicavel and all(v.ok for v in ra.verificacoes)
    # hélice Ø40 sem carga: a carga é a Padm estrutural do FundaCalc
    assert ra.cargas.fz is None and res.padm_final == pytest.approx(res.estrutural.padm)
    assert (ra.armadura.n_barras, ra.armadura.phi_l_mm) == (6, 12.5)


def test_posicoes_iguais_as_do_fundacalc_conta_a_mao():
    res, ra, _ = _fundacalc(3)
    doc, _r, _a = de.documento(EST, 3)
    pos = {p.pos: p for p in dx.posicoes(res, ra, 3)}
    linhas = {l.pos: l for l in rf.tabela(doc, doc.nome)}
    assert set(linhas) == {int(k) for k in pos}
    for k, p in pos.items():
        l = linhas[int(k)]
        assert float(l.bitola) == p.phi_mm and l.quantidade == p.quant
        if not p.variavel:
            assert l.comprimento_unit_cm == p.unit_cm
    # à mão: N2 = 6 barras × 3 estacas; N1 = 21 estribos × 3
    assert linhas[2].quantidade == 6 * 3 and linhas[1].quantidade == 21 * 3
    # a posição variável (N5): o resumo soma peça a peça o mesmo total do FundaCalc
    n5 = pos["5"]
    pecas = [c * q for m, _phi, q, c in de.pecas(res, ra, 3) if m == 5]
    assert sum(pecas) == n5.soma_cm
    total_63 = sum(p.total_cm for p in pos.values() if p.phi_mm == 6.3) / 100
    r = rf.resumo(doc, doc.nome)
    assert next(l.comprimento_m for l in r.linhas if l.bitola == "6.3") == pytest.approx(total_63)


def test_desenho_e_o_dxf_do_fundacalc_camada_a_camada():
    _res, _ra, fonte = _fundacalc(9)
    por_camada = collections.Counter(e.dxf.layer for e in fonte.modelspace())
    doc, _r, _a = de.documento(EST, 9)
    por_nivel = collections.Counter(o.nivel for o in doc.objetos if o.ferro is None)
    for camada, n in por_camada.items():
        assert por_nivel[de.NIVEL_DA_CAMADA[camada][0]] == n, camada      # nada fica de fora (círculos cheios inclusive)
    textos = {a.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.texto for a in [o.anotacao]}
    assert {"ESTACAS Ø40", "x9", "ARMAÇÃO DAS ESTACAS TIPO HÉLICE CONTÍNUA"} <= textos
    assert dd.validar(doc) == []


def test_ferros_so_na_relacao_nao_se_desenham_e_o_solo_e_terra():
    doc, _r, _a = de.documento(EST, 1)
    oculto = doc.nivel(de.N_RELACAO)
    assert oculto is not None and not oculto.visivel
    ids = {o.id for o in doc.objetos if o.ferro is not None}
    assert ids and all(o.ferro.so_relacao for o in doc.objetos if o.ferro is not None)
    dxf, _rel = dxd.exportar(doc)
    marcados = [e for e in dxf.modelspace() if e.has_xdata(dxd.APLICACAO)
                and e.get_xdata(dxd.APLICACAO)[-1].value in ids]
    assert marcados == []
    terra = [h for h in dxf.modelspace().query("HATCH") if h.dxf.pattern_name == "EARTH"]
    assert len(terra) == 5


def test_estacas_do_modelo_um_detalhe_por_grupo_com_os_criterios():
    from estructo.aplicacoes import estacas_do_modelo as em
    from tools.exemplo_3d import projeto_exemplo
    p = projeto_exemplo()
    e = p.edificios[0]
    pav = next(x for x in e.pavimentos if getattr(x, "blocos", None))
    n = sum(len(b.estacas) for b in pav.blocos)
    docs, avisos = em.documentos(e, pav, p.criterios)
    assert avisos == [] and [d.nome for d in docs] == ["Estacas Ø40"]
    textos = {o.anotacao.texto for o in docs[0].objetos if o.anotacao is not None}
    assert f"x{n}" in textos and "-12,00m" in textos            # D-255: 12 m sem comprimento na estaca
    assert docs[0].pavimento_id == pav.id
    assert docs[0].escala == 25            # Eng. Rodrigo, 10/12/2026: o detalhe das estacas em 1:25


def test_estribo_de_5_mm_vai_como_ca60():
    """Estaca ø30 do Mod-Padrão importado do TQS (24/11/2026): o estribo helicoidal ø5 só existe em CA-60 (NBR 7480);
    com o aço da estaca (50A) o detalhe era recusado na validação («ø 5.0 não é bitola nominal do 50A»)."""
    from estructo.desenho import ferros
    doc, _r, _a = de.documento(de.Estaca(0.30, 12.0), 1)
    fs = [o.ferro for o in doc.objetos if o.ferro is not None]
    assert any(abs(f.bitola - 5.0) < 1e-9 for f in fs)
    assert all(any(abs(f.bitola - b) < 1e-6 for b in ferros.BITOLAS[f.aco]) for f in fs)
    assert {f.aco for f in fs if abs(f.bitola - 5.0) < 1e-9} == {"60A"}


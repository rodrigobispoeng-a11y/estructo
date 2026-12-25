"""SE.3f2: vigas de rigidez da sapata: geometria e comando, a malha (viga finita em base elástica, Hetényi, 1946), os esforços e a armadura (contas à mão)."""
import json
import math
from dataclasses import asdict, replace

import numpy as np
import pytest

from estructo.analitico import molas_blocos as mbl
from estructo.analitico import molas_sapatas as msa
from estructo.fundacoes.interacao import modelo_conjunto as mc
from estructo.fundacoes.interacao import sapata_malha as sma
from estructo.modelo import arquivo, comandos, pavimento_tipo
from estructo.modelo import comandos_modelador as cmd
from estructo.modelo import elementos as el
from estructo.modelo import sapatas as sm
from tests.test_modelo_conjunto_se7 import resolver as com_forcas
from tests.test_portico_molas_reacoes_se3e import carregado
from tests.test_sapata_malha_se3f import E, KV, quadrado, resolver, retangulo
from tests.test_sapata_portico_se3f import FORCAS, modelo

X, Y = el.VigaRigidez("VR1", "x", 0.10, 0.20, 1.00), el.VigaRigidez("VR2", "y", -0.30, 0.30, 0.80)
FLEXIVEL = ((msa.CRITERIO, msa.FLEXIVEL),)


def test_viga_em_base_elastica():
    """Faixa 6,0 × 0,6 × 0,3 m com viga 20 × 80 no eixo e P no meio: EI = E·(0,2·0,8³ + 0,4·0,3³)/12, λ⁴ = k·B/(4·EI); M no centro =
    P/(4λ)·(cosh λl − cos λl)/(senh λl + sen λl) e a viga leva a parte dela na inércia. Junto do pilar o cortante dela fica entre essa parte de P/2 e P/2."""
    lx, ly, p, kv = 6.0, 0.6, 400.0, 60.0e3
    m = sma.malha(retangulo(lx, ly), 0.30, E, [(3.0, 0.3, 0.0)], [quadrado(3.0, 0.3, 0.02)], -0.30, kv, numero=(96, 4),
                  vigas=[((0.0, 0.3), (lx, 0.3), 0.20, 0.80)])
    e = m.esforcos_da_viga(0, resolver(m, [(0, 0, -p, 0, 0, 0)]))
    da_viga, da_base = 0.2 * 0.8 ** 3 / 12.0, 0.4 * 0.3 ** 3 / 12.0
    lam = (kv * ly / (4.0 * E * (da_viga + da_base))) ** 0.25
    q = lam * lx
    momento = p / (4.0 * lam) * (math.cosh(q) - math.cos(q)) / (math.sinh(q) + math.sin(q))
    parte = da_viga / (da_viga + da_base)
    assert e.m.max() == pytest.approx(momento * parte, rel=0.02)
    assert e.s[np.unravel_index(int(np.argmax(e.m)), e.m.shape)] == pytest.approx(lx / 2, abs=0.07)
    assert p / 2 * parte < np.abs(e.v).max() < p / 2                       # a carga entra pela viga e só depois passa à base
    assert np.allclose(e.m[[0, -1], [0, 1]], 0.0, atol=0.02 * momento)


def test_linha_da_malha_na_viga():
    """A linha passa no eixo da viga, a faixa da base perde a largura coberta e a área da seção fecha: B·H + Σb·(h − H)."""
    m = sma.malha(retangulo(3.0, 2.0), 0.40, E, [(1.5, 1.0, 0.0)], [quadrado(1.5, 1.0)], -0.40, KV,
                  vigas=[((0.0, 0.73), (3.0, 0.73), 0.25, 0.90), ((1.5, 0.0), (1.5, 2.0), 0.30, 0.70)])
    assert np.isclose(m.locais[:, 1], 0.73).any() and np.isclose(m.locais[:, 0], 1.5).any()
    corte = [b for b in m.barras if not b.rigida and np.isclose(m.nos[b.i, 0], 0.0) and m.nos[b.j, 0] > 0.0]
    secao = 2.0 * 0.40 + 0.25 * 0.50                                           # e até um décimo da faixa da base, que fica debaixo da viga
    assert secao <= sum(b.largura * b.altura for b in corte) <= secao + 0.10 * 0.25 * 0.40
    a_mais = 0.25 * 0.50 * 3.0 + 0.30 * 0.30 * 2.0 - 0.25 * 0.30 * 0.30
    assert m.volumes.sum() == pytest.approx(3.0 * 2.0 * 0.40 + a_mais, rel=1e-6)
    assert m.areas.sum() == pytest.approx(6.0)


def test_contorno_por_outro_canto():
    """O eixo da viga vem no edifício: o mesmo resultado com o contorno a partir de qualquer canto."""
    c, vigas, saida = retangulo(3.0, 2.0), [((0.0, 0.8), (3.0, 0.8), 0.20, 0.90)], []
    for k in range(4):
        m = sma.malha(c[k:] + c[:k], 0.30, E, [(1.0, 0.8, 0.0)], [quadrado(1.0, 0.8)], -0.30, KV, numero=(20, 20), vigas=vigas)
        saida.append(m.esforcos_da_viga(0, resolver(m, [(0, 0, -300.0, 0, 50.0, 0)])).m.max())
    assert saida == pytest.approx([saida[0]] * 4, rel=1e-6)


def test_geometria_e_peso():
    """Base 2,4 × 1,6 × 0,6: a viga em x sobe 0,40 e a em y 0,20; o cruzamento conta uma vez, na altura da mais alta."""
    ed, _p = modelo(vigas_rigidez=[X, Y])
    fund = ed.pavimentos[0]
    [s] = fund.sapatas
    acima_x, acima_y = 2.4 * 0.20 * 0.40, (1.6 - 0.20) * 0.30 * 0.20
    v = 2.4 * 1.6 * 0.6
    assert sm.volume_da_sapata(ed, fund.id, s) == pytest.approx(v + acima_x + acima_y)
    gx, gy = sm.centroide_da_sapata(ed, fund.id, s)
    assert gx == pytest.approx(acima_y * -0.30 / (v + acima_x + acima_y))
    y_da_curta = (0.8 * 0.8 / 2 - 0.2 * 0.1 - 0.8 * 0.4) / 1.4                # Σ y·comprimento dos dois pedaços sobre o total
    assert gy == pytest.approx((acima_x * 0.10 + acima_y * y_da_curta) / (v + acima_x + acima_y))
    enterrada = replace(s, profundidade=0.80, pilares=[])                      # o que passa do terreno não tira solo
    assert sm.volume_do_reaterro(ed, fund.id, enterrada) == pytest.approx(2.4 * 1.6 * 0.20 - 2.4 * 0.20 * 0.20 - acima_y)


def test_cruzamento_com_a_mais_alta_em_y():
    alta = replace(Y, h=1.20)
    ed, _p = modelo(vigas_rigidez=[X, alta])
    [s] = ed.pavimentos[0].sapatas
    uniao = 2.4 * 0.20 * 0.40 + 1.6 * 0.30 * 0.60 - 0.20 * 0.30 * 0.40
    assert sm.volume_da_sapata(ed, ed.pavimentos[0].id, s) == pytest.approx(2.4 * 1.6 * 0.6 + uniao)


@pytest.mark.parametrize("vigas, motivo", [
    ([replace(X, h=0.60)], "maior que a da sapata"), ([replace(X, posicao=0.75)], "sai da base"), ([X, replace(X, nome="VR9", posicao=0.25)], "uma por cima"),
    ([X, replace(Y, nome="VR1")], "mais de uma viga"), ([replace(X, nome=" ")], "sem nome"), ([replace(X, b=0.0)], "inválida")])
def test_comando_recusa(vigas, motivo):
    ed, _p = modelo()
    with pytest.raises(comandos.ComandoRecusado, match=motivo):
        cmd.definir_vigas_rigidez(ed, ed.pavimentos[0].sapatas[0].id, vigas)


def test_comando_e_arquivo(tmp_path):
    ed, projeto = modelo()
    s = ed.pavimentos[0].sapatas[0]
    dif = cmd.definir_vigas_rigidez(ed, s.id, [asdict(X), Y])
    [e] = dif.alterados
    assert e.depois.vigas_rigidez == [X, Y] and not s.vigas_rigidez
    ed.pavimentos[0].sapatas[0] = e.depois
    lido = arquivo.abrir(arquivo.salvar(projeto, tmp_path / "p.estr"))
    assert lido.edificios[0].pavimentos[0].sapatas[0].vigas_rigidez == [X, Y]
    construida = el.construir_sapata(json.loads(json.dumps(asdict(e.depois))), lambda classe, bruto, _c: classe(**bruto))
    assert construida == e.depois


def test_chanfrada_recusa():
    ed, _p = modelo(altura_borda=0.30)
    with pytest.raises(comandos.ComandoRecusado, match="sapata reta"):
        cmd.definir_vigas_rigidez(ed, ed.pavimentos[0].sapatas[0].id, [X])


def test_espelhar_leva_a_viga():
    ed, _p = modelo(vigas_rigidez=[X, Y])
    [s] = ed.pavimentos[0].sapatas
    antes = [sm.para_planta(s, q) for q in ((0.0, X.posicao), (Y.posicao, 0.0))]
    comandos._espelhar_objeto(s, (0.0, 0.0), (0.0, 1.0))                       # pelo eixo y
    depois = [sm.para_planta(s, q) for q in ((0.0, s.vigas_rigidez[0].posicao), (s.vigas_rigidez[1].posicao, 0.0))]
    assert depois == [pytest.approx((-x, y), abs=1e-12) for x, y in antes]


def _calculado(criterios=FLEXIVEL, altura=0.30, vigas=None):
    ed, projeto = modelo(3.0, 2.0, altura=altura, criterios=criterios, vigas_rigidez=vigas or [el.VigaRigidez("VR1", "x", 0.0, 0.20, 0.80)])
    return ed, projeto, mc.calcular(projeto, ed, com_forcas(FORCAS), sapatas=True)


def test_armadura_da_viga():
    """As pelo equilíbrio da seção retangular (bloco 0,8x), d = h − cobrimento − 2 cm; Asw pelo modelo I com Vc0 = 0,6·fctd·bw·d."""
    ed, _p, m = _calculado()
    [e] = m.sapatas_no_solo
    [v] = e.vigas
    dados = m.dados_da_sapata(e.id)
    d, fcd, fyd = 0.80 - dados.cobrimento - 0.02, dados.fck * 1000.0 / 1.4, 500.0e3 / 1.15
    md = v.inferior.valor
    x = (d - math.sqrt(d * d - 2.0 * md / (0.85 * fcd * 0.20))) / 0.8
    pedida = md / (fyd * (d - 0.4 * x)) * 1e4
    assert md > 20.0 and v.inferior.s == pytest.approx(1.5, abs=0.25) and v.inferior.combinacao
    fctm = 0.3 * dados.fck ** (2.0 / 3.0)
    assert v.inferior.armadura == pytest.approx(max(pedida, 0.0015 * 0.20 * 0.80 * 1e4), rel=0.002)
    vc = 0.6 * 0.7 * fctm / 1.4 * 1000.0 * 0.20 * d
    pedido = max((v.v - vc) / (0.9 * d * min(fyd, 435.0e3)) * 1e4, 0.2 * fctm / 500.0 * 0.20 * 1e4)
    assert v.asw == pytest.approx(pedido, rel=0.02)
    assert (v.m_max.max(), v.situacao) == (pytest.approx(md), "Atende")
    assert np.abs(v.m_max[[0, -1]]).max() < 0.03 * md


def test_tensao_mais_uniforme_e_equilibrio():
    """Com a viga, a tensão no solo varia menos; a soma das reações do solo segue a carga com o peso."""
    _e, _p, com = _calculado()
    ed, projeto = modelo(3.0, 2.0, altura=0.30, criterios=FLEXIVEL)
    sem = mc.calcular(projeto, ed, com_forcas(FORCAS), sapatas=True)
    [a], [b] = com.sapatas_no_solo, sem.sapatas_no_solo
    assert a.peso - b.peso == pytest.approx(3.0 * 0.20 * 0.50 * 25.0, rel=1e-6)
    amplitude = [max(c.maxima - c.minima for c in x.casos) for x in (a, b)]
    assert amplitude[0] < amplitude[1]                                           # a tensão fica mais uniforme
    assert a.casos[0].n - a.peso == pytest.approx(b.casos[0].n - b.peso, rel=1e-6)


@pytest.mark.parametrize("vigas", [
    [el.VigaRigidez("A", "x", -0.90, 0.20, 0.80), el.VigaRigidez("B", "y", -1.40, 0.20, 0.80)],
    [el.VigaRigidez("A", "x", -0.90, 0.20, 0.80), el.VigaRigidez("B", "x", 0.90, 0.20, 0.80), el.VigaRigidez("C", "y", -1.40, 0.20, 0.80),
     el.VigaRigidez("D", "y", 1.40, 0.20, 0.80)],
    [el.VigaRigidez("A", "x", 0.50, 0.60, 0.80), el.VigaRigidez("B", "y", 0.80, 0.60, 0.80)]])
def test_vigas_que_cobrem_nos_nas_duas_direcoes(vigas):
    """Na borda e no cruzamento largo o solo recebe a carga inteira e o peso; os valores ficam na ordem dos de sempre."""
    ed, projeto, m = _calculado(vigas=vigas)
    [e] = m.sapatas_no_solo
    comb = next(c for c in m.combinacoes if c.nome == e.casos[0].combinacao)
    carga = sum(g * sum(n for _h, n in FORCAS[k]) for k, g in comb.parcelas if k in FORCAS)
    assert e.casos[0].n == pytest.approx(carga + e.peso, rel=1e-3) and all(v.situacao == "Atende" for v in e.vigas)
    assert carregado(projeto, ed, FORCAS).vinculos[0].molas


def test_alterar_a_sapata_nao_deixa_a_viga_de_fora():
    ed, projeto = modelo(3.0, 2.0, altura=0.30, criterios=FLEXIVEL, vigas_rigidez=[el.VigaRigidez("VR1", "x", 0.80, 0.20, 0.80)])
    s = ed.pavimentos[0].sapatas[0]
    menor = [(-1.5, -0.6), (1.5, -0.6), (1.5, 0.6), (-1.5, 0.6)]
    for campos, motivo in (({"contorno": menor}, "sai da base"), ({"altura": 0.9, "altura_borda": 0.9}, "maior que a da sapata"), ({"altura_borda": 0.2}, "sapata reta")):
        with pytest.raises(comandos.ComandoRecusado, match=motivo):
            comandos.alterar(ed, s.id, **campos)
    s.contorno = menor                                                         # arquivo inválido: base dos critérios, com o motivo
    [aviso] = [d.mensagem for d in carregado(projeto, ed, FORCAS).diagnosticos if d.codigo == mbl.CODIGO]
    assert "sai da base" in aviso


def test_peso_no_motor_da_sapata():
    from estructo.fundacoes.sapatas import cargas, motor
    ed, _p = modelo(3.0, 2.0, altura=0.40, vigas_rigidez=[el.VigaRigidez("VR1", "x", 0.0, 0.30, 1.20)])
    [s] = ed.pavimentos[0].sapatas
    comb = cargas.CombinacaoSapata("C1", "característica", {}, 1.0, False)
    finalidade = next(k for k, v in cargas.NATUREZA.items() if v == "característica")
    p, _n = motor.projeto(ed, ed.pavimentos[0].id, s, [replace(comb, finalidade=finalidade)], 25.0, 18.0, 12.5)
    f = p["footing"]
    assert f["B"] * f["L"] * f["h"] * f["concrete_weight"] == pytest.approx(25.0 * (3.0 * 2.0 * 0.40 + 3.0 * 0.30 * 0.80))


def test_posicao_conta_do_comeco_da_viga():
    """O contorno a partir de outro canto inverte a malha: posição, momentos e cortantes seguem contados do começo da viga."""
    c, saida = [(-1.5, -1.0), (1.5, -1.0), (1.5, 1.0), (-1.5, 1.0)], []
    for contorno in (c, c[2:] + c[:2]):
        ed, projeto = modelo(3.0, 2.0, altura=0.30, criterios=FLEXIVEL, vigas_rigidez=[el.VigaRigidez("VR1", "x", 0.2, 0.20, 0.80)], contorno=contorno)
        [e] = mc.calcular(projeto, ed, com_forcas(FORCAS), sapatas=True).sapatas_no_solo
        saida.append(e.vigas[0])
    a, b = saida
    assert np.allclose(a.m_max, b.m_max, atol=1e-3) and np.allclose(a.v_max, b.v_max, atol=1e-2) and np.allclose(a.s, b.s)
    assert not np.allclose(a.m_max, a.m_max[::-1], atol=0.5)


def test_rigida_so_o_peso():
    _e, _p, m = _calculado(criterios=())
    [e] = m.sapatas_no_solo
    assert e.vigas[0].situacao == "Sem esforço" and e.vigas[0].asw == 0.0 and e.situacao.count("viga") == 0
    assert any("vigas de rigidez só entram com o peso" in a for a in e.avisos)


def test_no_portico():
    ed, projeto = modelo(3.0, 2.0, altura=0.30, criterios=FLEXIVEL, vigas_rigidez=[X])
    s = carregado(projeto, ed, FORCAS)
    [aviso] = [d.mensagem for d in s.diagnosticos if d.codigo == mbl.CODIGO]
    assert "com 1 viga de rigidez" in aviso


def test_excecao_do_pavimento_tipo():
    ed, _p = modelo()
    s = ed.pavimentos[0].sapatas[0]
    s.excecoes = {pavimento_tipo.chave(ed.pavimentos[0].id, 0): {"vigas_rigidez": [asdict(X)]}}
    construida = el.construir_sapata(json.loads(json.dumps(asdict(s))), lambda classe, bruto, _c: classe(**bruto))
    assert next(iter(construida.excecoes.values()))["vigas_rigidez"] == [X]
    assert pavimento_tipo.resolver(s, ed.pavimentos[0].id, 0).vigas_rigidez == [X]

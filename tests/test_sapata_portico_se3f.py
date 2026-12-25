"""SE.3f: a sapata em malha na base do pórtico, no modelo conjunto e no pórtico com a fundação. Contas de equilíbrio e de mola feitas aqui, e o pórtico
resolvido de uma vez com todas as barras e molas."""
import copy
from dataclasses import replace

import numpy as np
import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import molas_blocos as mbl
from estructo.analitico import molas_sapatas as msa
from estructo.analitico.combinacoes import acoes_na_fundacao, resolver_casos
from estructo.analitico.solver import snapshot as ss
from estructo.fundacoes.interacao import bases, perfis
from estructo.fundacoes.interacao import modelo_conjunto as mc
from estructo.fundacoes.interacao import portico_com_fundacao as pf
from estructo.modelo import Criterio, Sapata, VigaAlavanca
from estructo.modelo import elementos as el
from tests.test_modelo_conjunto_se7 import COMBS, resolver
from tests.test_portico_bloco_no_unico_d1964 import _pilar
from tests.test_portico_blocos_vizinhos_se3d import edificio, furo
from tests.test_portico_molas_dos_blocos_p12e6 import _avisos
from tests.test_portico_molas_reacoes_se3e import carregado

H = 0.60
FORCAS = {"PP": [(0.0, 600.0)], "Variável": [(20.0, 150.0)]}


def modelo(lx=2.4, ly=1.6, pilares=(0.0,), *, dono=None, criterios=(), viga=True, altura=H, **sapata):
    """Uma sapata lx × ly na origem com um pilar em cada x de `pilares`; `dono`: o índice da sapata de cada pilar (padrão, todos na primeira)."""
    ed, projeto = edificio([furo("SP-01", 3.0, 10)])
    sapata = copy.deepcopy(sapata)                                             # quem espelha ou move não mexe nas vigas do módulo de teste
    fund = ed.pavimentos[0]
    fund.blocos.clear()
    if pilares != (0.0,):
        ed.pilares.clear()
    ps = ed.pilares[:1] or [_pilar(ed, f"P{i + 1}", x, fund) for i, x in enumerate(pilares)]
    if len(ps) > 1 and viga:
        ed.pavimentos[1].vigas.append(el.Viga("V1", b=0.15, h=0.50, pontos=[(pilares[0], 0.0), (pilares[-1], 0.0)]))
    dono = dono or [0] * len(ps)
    for k in sorted(set(dono)):
        suas = [p for p, d in zip(ps, dono) if d == k]
        x = sum(pilares[ps.index(p)] for p in suas) / len(suas) if len(set(dono)) > 1 else 0.0
        fund.sapatas.append(Sapata(f"S{k + 1}", **{"tipo": "Associada" if len(suas) > 1 else "Isolada", "origem": (x, 0.0), "altura": altura, "altura_borda": altura,
                                                 "pilares": [p.id for p in suas],
                                                 "contorno": [(-lx / 2, -ly / 2), (lx / 2, -ly / 2), (lx / 2, ly / 2), (-lx / 2, ly / 2)], **sapata}))
    projeto.criterios += [Criterio(k, v, "edifício", ed.id) for k, v in criterios]
    return ed, projeto


def crv(ed, lx=2.4, ly=1.6, h=H):
    return bases.solo(bases.Base("S", 0.0, 0.0, -h, lx, ly), perfis.do_edificio(ed)).kv


def test_isolada_rigida_nas_molas():
    """UZ = CRV·A, UX = CRH·A com o giro no meio, RY = CRV·I + CRH·A·h² no nó do topo, à mão."""
    ed, projeto = modelo()
    s = carregado(projeto, ed, FORCAS)
    [v], k, a = s.vinculos, crv(ed), 2.4 * 1.6
    m = dict(v.molas)
    assert v.restricoes == (False,) * 6 and not v.entre_nos
    assert m["UZ"] == pytest.approx(k * a, rel=2e-3) and m["UX"] == pytest.approx(k * a, rel=2e-3)
    assert m["RY"] == pytest.approx(k * (1.6 * 2.4 ** 3 / 12.0 + a * H * H), rel=0.02)
    assert dict((x[:2], x[2]) for x in v.acopladas)["UX", "RY"] == pytest.approx(-k * a * H, rel=2e-3)
    [texto] = _avisos(s)
    assert "sapata S1: rígida, em malha de" in texto and "SP-01" in texto
    r = resolver_casos(s)["PP"]
    assert -r.deslocamentos[v.no][2] == pytest.approx(600.0 / (k * a), rel=2e-3)


def _direto(projeto, ed, forcas, caso):
    """(o de `montar`, o pórtico resolvido com todas as barras e molas, com barras de módulo mil vezes maior no lugar dos braços)."""
    snap, res, _c, _a = pf.montar(projeto, ed, resolver(forcas)(projeto, ed))
    r, e30 = res[caso], ss.modulos(30.0)[0]
    materiais = [ct.MaterialAnalitico(m, 30.0, "", e / e30) for m, (e, _g) in r.modulos.items() if m.startswith("SM-")]
    rigida = replace(next(s for s in snap.secoes if s.id.startswith("SM-")), id="RIG-S", area=4.0, iy=4 / 3, iz=4 / 3, j=2.25)
    da_malha, nos, barras = next(b for b in snap.barras if b.tipo == pf.MALHA), {x.id: x for x in snap.nos}, []
    for b in snap.barras:
        if b.tipo == "elo_rigido" and b.id.startswith("SM-"):
            i, j = nos[b.no_i], nos[b.no_j]
            em_pe = np.hypot(i.x - j.x, i.y - j.y) < 1e-9
            b = replace(da_malha, id=b.id, no_i=b.no_i, no_j=b.no_j, secao_id="RIG-S", material_id="RIG", **({"v_ref": (1.0, 0.0, 0.0)} if em_pe else {}))
        barras.append(replace(b, tipo="portico") if b.tipo == pf.MALHA else b)
    return r, ss.resolver_snapshot(ct.com_hash(replace(snap, barras=tuple(barras), secoes=(*snap.secoes, rigida), materiais=(
        *snap.materiais, *materiais, ct.MaterialAnalitico("RIG", 30.0, "", 1e3)))), caso)


@pytest.mark.parametrize("escolha", ["rígida", "flexível"])
@pytest.mark.parametrize("opcoes, forcas", [({}, FORCAS), ({"angulo": 0.5, "origem": (0.2, 0.1)}, FORCAS),
                                            ({"lx": 4.4, "pilares": (-1.2, 1.2)}, {"PP": [(0.0, 700.0), (0.0, 400.0)], "Variável": [(25.0, 300.0), (0.0, 80.0)]})])
def test_igual_ao_portico_com_todas_as_barras(escolha, opcoes, forcas):
    ed, projeto = modelo(altura=0.40, criterios=[(msa.CRITERIO, escolha)], **opcoes)
    r, direto = _direto(projeto, ed, forcas, "Variável")
    for grupo in (slice(0, 3), slice(3, 6)):
        a, d = (np.array([x.deslocamentos[k][grupo] for k in sorted(r.deslocamentos)]) for x in (r, direto))
        assert np.abs(a - d).max() <= 3e-3 * np.abs(d).max()
    do_edificio = [b for b in r.esforcos if b in direto.esforcos and not b.startswith("SM-")]
    for grupo in (slice(0, 3), slice(3, 6), slice(6, 9), slice(9, 12)):
        a, d = (np.array([x.esforcos[b][grupo] for b in do_edificio]) for x in (r, direto))
        assert np.abs(a - d).max() <= 5e-3 * max(np.abs(d).max(), 1.0)


def test_dois_pilares_na_mesma_sapata():
    """Os termos entre os dois nós: a reação de cada pilar é a carga dele com a viga, a soma é a total, e a base rígida leva os dois nós juntos."""
    ed, projeto = modelo(lx=4.4, pilares=(-1.2, 1.2), viga=False)
    forcas = {"PP": [(0.0, 700.0), (0.0, 300.0)], "Variável": [(0.0, 0.0)] * 2}
    s = carregado(projeto, ed, forcas)
    assert len(s.vinculos) == 2 and sum(bool(v.entre_nos) for v in s.vinculos) == 1
    r = resolver_casos(s)["PP"]
    esquerda, direita = sorted(s.vinculos, key=lambda v: s.no(v.no).x)
    assert (r.reacoes[esquerda.no][2], r.reacoes[direita.no][2]) == pytest.approx((700.0, 300.0), rel=1e-6)
    k, a, inercia = crv(ed, 4.4), 4.4 * 1.6, 1.6 * 4.4 ** 3 / 12.0
    giro = 400.0 * 1.2 / (k * inercia)
    for v, sinal in ((esquerda, 1.0), (direita, -1.0)):
        assert -r.deslocamentos[v.no][2] == pytest.approx(1000.0 / (k * a) + sinal * giro * 1.2, rel=0.01)
        assert r.deslocamentos[v.no][4] == pytest.approx(-giro, rel=0.02)
    acoes = acoes_na_fundacao(s, resolver_casos(s), COMBS[-1:])["CAR1"]
    assert sorted(x.N for x in acoes.values()) == pytest.approx([300.0, 700.0], rel=1e-6)


def test_modelo_conjunto_tensoes_e_recalque():
    """N = 600 + 150 + peso; M no fundo = H·(3,0 + 0,6), com o pilar livre no topo; σ = N/A ± M/W, contra N/5 da sondagem; recalque N/(A·CRV)."""
    ed, projeto = modelo(profundidade=0.6)
    projeto.criterios = [c for c in projeto.criterios if c.chave != mc.BASE_DO_PORTICO]
    m = mc.calcular(projeto, ed, resolver(FORCAS), sapatas=True)
    [e], a = m.sapatas_no_solo, 2.4 * 1.6
    assert m.sapatas == 0 and not m.fora and m.completo and not m.elementos and e.pilares == ("P1",)
    peso = 25.0 * a * H
    assert e.peso == pytest.approx(peso) and e.reaterro == pytest.approx(0.0, abs=1e-9)
    [c] = e.casos
    n, mom, w = 750.0 + peso, 20.0 * 3.6, 1.6 * 2.4 ** 2 / 6.0
    assert (c.n, c.mx, c.my) == pytest.approx((n, mom, 0.0), rel=1e-3, abs=1e-3)
    assert c.verificacao.tensoes.maxima == pytest.approx(n / a + mom / w, rel=1e-3) and c.maxima == pytest.approx(n / a + mom / w, rel=0.01)
    assert c.tensao >= c.maxima and c.tracionada == 0.0
    assert c.verificacao.admissivel == pytest.approx(e.solo.tensao)
    assert e.recalque == pytest.approx(n / (a * crv(ed)), rel=1e-3)
    assert e.situacao == (mc.ATENDE if c.tensao <= e.solo.tensao and e.recalque <= 0.025 else e.situacao)
    ruim, _p = modelo(profundidade=0.6, tensao_admissivel=100.0)
    [e] = mc.calcular(_p, ruim, resolver(FORCAS), sapatas=True).sapatas_no_solo
    assert "tensão no solo" in e.situacao


def test_base_que_levanta_usa_o_solo_que_so_comprime():
    """Momento grande: a malha traciona parte da base e a tensão da borda é a do contato, maior que a da malha."""
    ed, projeto = modelo(profundidade=0.6)
    forcas = {"PP": [(0.0, 200.0)], "Variável": [(40.0, 0.0)]}
    [e] = mc.calcular(projeto, ed, resolver(forcas), sapatas=True).sapatas_no_solo
    c = e.pior
    assert c.tracionada > 0.0 and c.minima < 0.0
    assert c.tensao == c.verificacao.tensoes.maxima > 1.02 * c.maxima
    assert e.comprimida < 1.0


def test_so_a_janela_tira_as_sapatas_da_base_dos_criterios():
    """Sem bloco nem tubulão: a bacia do global fica no pórtico dele; a janela pede as sapatas; agregada, elas estão nos dois."""
    ed, projeto = modelo()
    projeto.criterios = [c for c in projeto.criterios if c.chave != mc.BASE_DO_PORTICO]
    m = mc.calcular(projeto, ed, resolver(FORCAS))
    assert not m.sapatas_no_solo and m.sapatas == 1 and not m.completo
    assert mc.com_fundacao_discretizada(projeto, ed) is projeto and mc.com_fundacao_discretizada(projeto, ed, True) is not projeto
    projeto.criterios.append(Criterio(mc.BASE_DO_PORTICO, 3.0, "edifício", ed.id))
    m = mc.calcular(projeto, ed, resolver(FORCAS))
    assert len(m.sapatas_no_solo) == 1 and m.completo


def test_fatores_dos_dois_modelos():
    """Molas pela metade e em dobro: o recalque do nó na proporção, sem mudar as reações do pilar livre no topo."""
    fatores = [("portico_molas_vertical_minimo", 0.5), ("portico_molas_vertical_maximo", 2.0)]
    ed, projeto = modelo(criterios=fatores)
    m = mc.calcular(projeto, ed, resolver(FORCAS), sapatas=True)
    [e] = m.sapatas_no_solo
    assert m.modelos == (mbl.MINIMO, mbl.MAXIMO) and len(e.casos) == 2
    a, b = (-m._sapatas[k][e.id][1]["PP"][0, 2] for k in m.modelos)
    assert a == pytest.approx(4.0 * b, rel=2e-3)
    assert e.casos[0].n == pytest.approx(e.casos[1].n, rel=1e-6) and m.malha_da_sapata(e.id, mbl.MAXIMO).crv == pytest.approx(2.0 * crv(ed))


def _prender(ed, projeto, caso):
    s = ed.pavimentos[0].sapatas[0]
    if caso == "contorno":
        s.contorno = [(-1.2, -0.8), (1.2, -0.8), (0.9, 0.8), (-0.9, 0.8)]
    elif caso == "mola":
        ed.pilares[0].mola_base_vertical = 1e5
    elif caso == "sondagem":
        ed.pavimentos[0].sondagens.clear()
    elif caso == "criterio":
        projeto.criterios.append(Criterio(msa.CRITERIO, msa.DOS_CRITERIOS, "elemento", s.id))
    else:
        s.tipo = "Divisa"
        ed.pavimentos[0].vigas_alavanca.append(VigaAlavanca(sapata_divisa=s.id, equilibrio=ed.pilares[0].id))


@pytest.mark.parametrize("caso, motivo", [("contorno", "não é retangular"), ("mola", "informada no pilar"), ("sondagem", "sem sondagem"),
                                          ("criterio", "pelo critério"), ("alavanca", "viga alavanca")])
def test_ficam_com_a_base_dos_criterios(caso, motivo):
    ed, projeto = modelo()
    _prender(ed, projeto, caso)
    s = carregado(projeto, ed, FORCAS)
    [texto] = _avisos(s)
    assert motivo in texto and not s.vinculos[0].acopladas
    assert msa.tem_molas(ed) == (caso not in ("contorno", "alavanca"))


def test_escolha_pela_altura():
    """22.6.1: balanço de 1,1 m na direção x; rígida com 2/3 dele, 0,733 m, ou mais."""
    for altura, rigida in ((0.60, False), (0.74, True)):
        ed, projeto = modelo(altura=altura, criterios=[(msa.CRITERIO, msa.PELA_ALTURA)])
        d = msa.dados_da_sapata(projeto, ed, ed.pavimentos[0], ed.pavimentos[0].sapatas[0])
        assert d.rigida == rigida, altura


def test_chanfrada():
    """A altura cai da plataforma (h1) à borda (h0), e o peso é o do volume dela."""
    ed, projeto = modelo(altura=0.60, altura_borda=0.20, folga=0.05)
    pav = ed.pavimentos[0]
    s = pav.sapatas[0]
    h = msa.altura_no_ponto(ed, pav.id, s)
    assert (h(0.0, 0.0), h(0.14, 0.0), h(1.2, 0.0), h(0.0, -0.8)) == pytest.approx((0.60, 0.60, 0.20, 0.20))
    assert h(0.675, 0.0) == pytest.approx(0.40)                # no meio entre a plataforma, 0,15 m, e a borda
    d = msa.dados_da_sapata(projeto, ed, pav, s)
    m = msa.malha(d, [(0.0, 0.0, 0.0)])
    assert float(m.tensoes(m.do_peso(d.peso)) @ m.areas) == pytest.approx(d.peso, rel=1e-6)


def test_hash_dos_outros_modelos_nao_muda():
    """O campo novo do vínculo, vazio, não entra no texto do hash."""
    v = ct.Vinculo("V", "N", (True,) * 6, (), "kN/m", False, ())
    assert "entre_nos" not in ct._canonico_direto(v)
    assert "entre_nos" in ct._canonico_direto(replace(v, entre_nos=(("UX", "M", "UX", 1.0),)))


def test_reacoes_do_solo_no_portico_com_a_fundacao():
    ed, projeto = modelo(lx=4.4, pilares=(-1.2, 1.2))
    forcas = {"PP": [(0.0, 700.0), (0.0, 400.0)], "Variável": [(25.0, 0.0), (0.0, 0.0)]}
    snap, res, _c, _a = pf.montar(projeto, ed, resolver(forcas)(projeto, ed))
    pesos = 25.0 * 4.4 * 1.6 * H
    assert np.array(list(res["PP"].reacoes.values()))[:, :3].sum(axis=0) == pytest.approx((0.0, 0.0, 1100.0 + pesos), abs=0.01)
    assert np.array(list(res["Variável"].reacoes.values()))[:, :3].sum(axis=0) == pytest.approx((-25.0, 0.0, 0.0), abs=0.01)
    s = ed.pavimentos[0].sapatas[0]
    assert pf.nomes(ed)[s.id] == "S1" and {v.no for v in snap.vinculos} == set(res["PP"].reacoes)


@pytest.mark.parametrize("inicio, sentido", [(1, 1), (2, 1), (0, -1), (3, -1)])
def test_contorno_por_qualquer_canto(inicio, sentido):
    """A base e a tensão são as mesmas com o contorno começando em outro canto ou no sentido horário."""
    cantos = [(-1.2, -0.8), (1.2, -0.8), (1.2, 0.8), (-1.2, 0.8)][::sentido]
    casos = []
    for contorno in ([(-1.2, -0.8), (1.2, -0.8), (1.2, 0.8), (-1.2, 0.8)], cantos[inicio:] + cantos[:inicio]):
        ed, projeto = modelo(profundidade=0.6, contorno=contorno)
        [e] = mc.calcular(projeto, ed, resolver(FORCAS), sapatas=True).sapatas_no_solo
        casos.append(e.casos[0])
    a, b = casos
    assert (b.n, b.mx, b.my, b.tensao) == pytest.approx((a.n, a.mx, a.my, a.tensao), rel=1e-6, abs=1e-4)      # My é zero, a menos do arredondamento


@pytest.mark.parametrize("fator, sobe", [(1.0, 1.15), (0.6, 1.0)])
def test_admissivel_so_sobe_com_o_vento_principal(monkeypatch, fator, sobe):
    """NBR 6122:2022, 6.3.2: 15 % só com o vento como ação variável principal (fator 1); com ψ0 = 0,6 ele é secundário."""
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    ed, projeto = modelo(profundidade=0.6, tensao_admissivel=400.0)

    def com_vento(p, e):
        s, r, _c, a = resolver(FORCAS)(p, e)
        s = replace(s, casos=type(s.casos)(replace(c, tipo=cb.VENTO) if c.id == "Variável" else c for c in s.casos))
        return s, r, [cm.CombinacaoAnalise("CAR2", cb.CARACTERISTICA, (("PP", 1.0), ("Variável", fator)))], a
    [e] = mc.calcular(projeto, ed, com_vento, sapatas=True).sapatas_no_solo
    assert e.casos[0].verificacao.admissivel == pytest.approx(400.0 * sobe)


def test_modelo_guardado_sem_as_sapatas_nao_serve_a_fundacao_agregada():
    ed, projeto = modelo(profundidade=0.6)
    agregada = projeto.criterios
    projeto.criterios = [c for c in agregada if c.chave != mc.BASE_DO_PORTICO]
    do_global, da_janela = (mc.calcular(projeto, ed, resolver(FORCAS), sapatas=s) for s in (False, True))
    assert not do_global.completo and mc.serve(projeto, ed, do_global)
    projeto.criterios = agregada
    assert not mc.serve(projeto, ed, do_global) and mc.serve(projeto, ed, da_janela)


def test_furo_escolhido_na_sapata():
    """SE.7b: com um segundo furo, mais longe, escolhido na sapata, o CRV é o do edifício que só tem esse furo; apagado, base dos critérios com aviso."""
    ed, projeto = modelo()
    outro = furo("SP-02", 8.0, 25)
    fund, comum = ed.pavimentos[0], crv(ed)
    fund.sondagens.append(outro)
    fund.sapatas[0].sondagem = outro.id
    d = msa.dados_da_sapata(projeto, ed, fund, fund.sapatas[0])
    so_ele, projeto_1 = modelo()
    so_ele.pavimentos[0].sondagens[:] = [furo("SP-02", 8.0, 25)]
    d1 = msa.dados_da_sapata(projeto_1, so_ele, so_ele.pavimentos[0], so_ele.pavimentos[0].sapatas[0])
    assert d.sondagem == "SP-02" and d.solo.kv > 1.5 * comum
    assert (d.solo.kv, d.solo.tensao) == pytest.approx((d1.solo.kv, d1.solo.tensao))
    fund.sondagens.remove(outro)
    with pytest.raises(ValueError, match="não existe mais"):
        msa.dados_da_sapata(projeto, ed, fund, fund.sapatas[0])

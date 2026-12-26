"""MET.20c2: a barra de aço em qualquer posição no pórtico, no peso próprio e com carga própria.

Oráculos de estática à mão, que não dependem da rigidez: barra biarticulada com carga uniforme (V = q·L/2, momento nulo nas pontas) e
arco de três rótulas simétrico (empuxo H = W·(vão/4)/flecha, com W a carga de cada metade).
"""
import math

import pytest

from estructo.analitico import barras_soltas, cargas, portico
from estructo.analitico.solver import snapshot as ss
from estructo.cargas import somatorios as som
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import elementos as el
from tests.test_vistas_de_trabalho_met20c import HP, W, _galpao


def _barra(e, a, b, **k):
    x = bm.BarraMetalica(bm.proximo_nome(e), inicio=a, fim=b, perfil=k.pop("perfil", W), **k)
    e.barras_metalicas.append(x)
    return x


def _snap(p, e):
    s = portico.gerar(p, e)
    assert not [d for d in s.diagnosticos if d.gravidade == "erro"], s.diagnosticos
    return cargas.carregar_portico(p, e, s)


def _da(s, ident, motivo=barras_soltas.MOTIVO):
    return sorted((b for b in s.barras if b.origem[0].elemento_id == ident and b.origem[0].motivo == motivo),
                  key=lambda b: b.origem[0].intervalo)


def test_travessa_biarticulada_entre_pilares_no_meio_do_lance():
    p, e = _galpao()
    t = _barra(e, (0.0, 0.0, 2.0), (6.0, 0.0, 2.0), articulada_inicio=True, articulada_fim=True, carga_permanente=2.0)
    s = _snap(p, e)
    b, = _da(s, t.id)
    f = ss.resolver_snapshot(s, "Permanente").esforcos[b.id]
    assert abs(f[2]) == pytest.approx(6.0) and abs(f[8]) == pytest.approx(6.0)               # 2 × 6 / 2
    assert max(abs(f[k]) for k in (4, 5, 10, 11)) < 1e-6
    # o pilar ganhou nó a 2 m, no centro dele, e a travessa chega lá sem braço
    assert b.offset_i is None and {n.z for n in s.nos if n.id in (b.no_i, b.no_j)} == {2.0}
    assert sorted(len(_da(s, q.id, "lance_pilar")) for q in e.pilares) == [2, 2, 2, 2, 3, 3]


def test_arco_de_tres_rotulas():
    """Meio vão 3 m, flecha 1,5 m, 2 kN por metro de barra: W = 2·√11,25; H = W·1,5/1,5 = W e V = W na base."""
    p, e = _galpao()
    f, _m, c = e.pavimentos
    q = el.Pilar(nome="P7", x=3.0, y=5.0, nasce_pavimento_id=f.id, morre_pavimento_id=c.id)
    q.lances = [el.LancePilar(z.id, perfil=HP) for z in e.pavimentos[1:]]
    e.pilares.append(q)
    rot = {"articulada_inicio": True, "articulada_fim": True}
    a = _barra(e, (0.0, 0.0, 4.0), (3.0, 0.0, 5.5), carga_permanente=2.0, **rot)
    _barra(e, (3.0, 0.0, 5.5), (6.0, 0.0, 4.0), carga_permanente=2.0, **rot)
    _barra(e, (3.0, 0.0, 5.5), (3.0, 5.0, 5.5), **rot)                                         # só trava o topo fora do plano
    s = _snap(p, e)
    b, = _da(s, a.id)
    r = ss.resolver_snapshot(s, "Permanente").esforcos[b.id]
    peso, seno, cosseno = 2.0 * math.sqrt(11.25), 1.5 / math.sqrt(11.25), 3.0 / math.sqrt(11.25)
    assert abs(r[0]) == pytest.approx(peso * cosseno + peso * seno, rel=1e-3)                # normal na base
    assert abs(r[6]) == pytest.approx(peso * cosseno, rel=1e-3)                              # no topo só o empuxo
    assert abs(r[2]) == pytest.approx(peso * cosseno - peso * seno, rel=1e-3) and abs(r[4]) < 1e-3 and abs(r[10]) < 1e-3


def test_montante_no_meio_da_viga_parte_a_viga_e_leva_a_carga():
    p, e = _galpao()
    antes = _snap(p, e)
    m = _barra(e, (3.0, 0.0, 4.0), (3.0, 0.0, 5.5), carga_variavel=10.0)
    s = _snap(p, e)
    v1 = e.pavimentos[1].vigas[0]
    assert [b.origem[0].intervalo for b in _da(s, v1.id, "trecho_viga")] == [(0.0, 3.0), (3.0, 6.0), (6.0, 12.0)]
    def peso(x):
        geo = cargas._Geometria(x)
        return sum(-c.q[2] * geo.trecho(c.barra_id)[2] for c in x.cargas if c.caso == "PP" and c.origem[0].elemento_id == v1.id)
    assert peso(s) == pytest.approx(peso(antes))                                               # o peso da viga não muda
    r = ss.resolver_snapshot(s, "Variável")
    esq, dir_, _outro = _da(s, v1.id, "trecho_viga")
    assert r.esforcos[esq.id][8] + r.esforcos[dir_.id][2] == pytest.approx(-15.0, rel=1e-6) \
        or abs(r.esforcos[esq.id][8] + r.esforcos[dir_.id][2]) == pytest.approx(15.0, rel=1e-6)
    assert sum(x[2] for x in r.reacoes.values()) == pytest.approx(15.0, rel=1e-6)
    b, = _da(s, m.id)
    assert abs(r.esforcos[b.id][0]) == pytest.approx(15.0, rel=1e-6)


def test_quem_se_liga_e_quem_so_se_cruza():
    p, e = _galpao()
    x1 = _barra(e, (0.0, 0.0, 0.0), (6.0, 0.0, 4.0), funcao="Contraventamento", articulada_inicio=True, articulada_fim=True)
    x2 = _barra(e, (6.0, 0.0, 0.0), (0.0, 0.0, 4.0), funcao="Contraventamento", articulada_inicio=True, articulada_fim=True)
    caibros = [_barra(e, (x, 0.0, 7.0), (x, 2.5, 8.0), funcao="Viga de cobertura") for x in (0.0, 6.0, 12.0)]
    terca = _barra(e, (0.0, 1.25, 7.5), (12.0, 1.25, 7.5), funcao="Terça")
    s = _snap(p, e)
    assert len(_da(s, x1.id)) == len(_da(s, x2.id)) == 1
    assert [len(_da(s, c.id)) for c in caibros] == [2, 2, 2] and len(_da(s, terca.id)) == 2
    meio = _da(s, terca.id)[0].no_j
    assert meio in {n for b in _da(s, caibros[1].id) for n in (b.no_i, b.no_j)}
    for caso in ("PP", "Permanente"):
        ss.resolver_snapshot(s, caso)


def test_somatorio_e_reacoes_com_o_peso_da_barra():
    p, e = _galpao()
    antes = som.somar(p, e, e.pavimentos[1].id).por_caso()["PP"]
    _barra(e, (0.0, 0.0, 0.0), (6.0, 0.0, 4.0), carga_variavel=1.5)
    t = som.somar(p, e, e.pavimentos[1].id).por_caso()
    assert t["PP"] - antes == pytest.approx(77.0 * 49.7e-4 * math.sqrt(52.0), rel=1e-3)        # W 310 × 38,7: 49,7 cm²
    assert t["Variável"] == pytest.approx(1.5 * math.sqrt(52.0))
    s = _snap(p, e)
    total = sum(som.somar(p, e, q.id).por_caso().get("PP", 0.0) for q in e.pavimentos)
    assert sum(x[2] for x in ss.resolver_snapshot(s, "PP").reacoes.values()) == pytest.approx(total, rel=2e-3)


def test_barra_solta_no_ar_e_acusada():
    p, e = _galpao()
    _barra(e, (20.0, 0.0, 2.0), (22.0, 0.0, 2.0))
    s = portico.gerar(p, e)
    assert any(d.codigo == "K2-SEM-APOIO" and "B1" in d.mensagem for d in s.diagnosticos)


def test_global_do_galpao_com_cobertura():
    from estructo import execucao_global as eg
    from estructo import processamento as prc
    p, e = _galpao()
    for x in (0.0, 6.0, 12.0):
        _barra(e, (x, 0.0, 7.0), (x, 2.5, 8.0), funcao="Viga de cobertura")
        _barra(e, (x, 2.5, 8.0), (x, 5.0, 7.0), funcao="Viga de cobertura")
    _barra(e, (0.0, 2.5, 8.0), (12.0, 2.5, 8.0), funcao="Terça", carga_variavel=1.0)
    r = eg.executar(p, e, prc.CHAVES, processos=1, detalhar=True)
    assert not r.erros and not r.erros_vigas and not r.tipos_com_falha
    _snap_, casos, *_ = r.pilares.portico
    assert sum(v[2] for v in casos["Variável"].reacoes.values()) == pytest.approx(12.0, rel=1e-3)


@pytest.mark.parametrize("folga, funcao, liga", [(0.0, "Barra", True), (0.015, "Barra", True), (0.04, "Barra", False), (0.0, "Contraventamento", False)])
def test_a_barra_apoiada_em_cima_da_outra(folga, funcao, liga):
    """D-4164. A de cima, de 3 m e 2 kN/m, fica com o meio sobre o meio da de baixo, com as faces encostadas: os 6 kN dela descem ali, em equilíbrio, e cada
    ponta da biapoiada de 6 m com 2 kN/m corta 2 × 6 / 2 + 6 / 2 = 9 kN. Sem contato não há ligação, e a de cima fica solta."""
    from estructo.modelo.perfis_metalicos import perfil
    p, e = _galpao()
    baixo = _barra(e, (0.0, 0.0, 2.0), (6.0, 0.0, 2.0), articulada_inicio=True, articulada_fim=True, carga_permanente=2.0)
    z = 2.0 + perfil(W).h / 1000 + folga
    cima = _barra(e, (3.0, -1.5, z), (3.0, 1.5, z), funcao=funcao, carga_permanente=2.0)
    if not liga:
        assert [d.codigo for d in portico.gerar(p, e).diagnosticos if d.gravidade == "erro"] == ["K2-SEM-APOIO"]
        return
    s = _snap(p, e)
    nos = [{n for b in _da(s, x.id) for n in (b.no_i, b.no_j)} for x in (baixo, cima)]
    assert len(nos[0] & nos[1]) == 1
    assert {n.id for n in s.nos} >= nos[0] | nos[1] and [len(x) for x in nos] == [3, 3]
    r = ss.resolver_snapshot(s, "Permanente").esforcos
    primeira, ultima = _da(s, baixo.id)
    assert abs(r[primeira.id][2]) == pytest.approx(9.0, rel=1e-6) and abs(r[ultima.id][8]) == pytest.approx(9.0, rel=1e-6)


def test_a_posicao_do_perfil_decide_o_contato():
    """A linha é a mesma do teste de cima, mas o perfil subiu 10 cm: as faces não se tocam."""
    from estructo.modelo.perfis_metalicos import perfil
    p, e = _galpao()
    _barra(e, (0.0, 0.0, 2.0), (6.0, 0.0, 2.0))
    z = 2.0 + perfil(W).h / 1000
    _barra(e, (3.0, -1.5, z), (3.0, 1.5, z), desloc_altura=0.10)
    assert [d.codigo for d in portico.gerar(p, e).diagnosticos if d.gravidade == "erro"] == ["K2-SEM-APOIO"]


def test_o_calco_entre_as_duas_barras_segue_com_a_carga():
    """Os mesmos 6 kN do teste do contato, com um calço lançado de eixo a eixo: descem por ele, e o contato não o tira da conta."""
    from estructo.modelo.perfis_metalicos import perfil
    p, e = _galpao()
    _barra(e, (0.0, 0.0, 2.0), (6.0, 0.0, 2.0), articulada_inicio=True, articulada_fim=True, carga_permanente=2.0)
    z = 2.0 + perfil(W).h / 1000
    _barra(e, (3.0, -1.5, z), (3.0, 1.5, z), carga_permanente=2.0)
    calco = _barra(e, (3.0, 0.0, 2.0), (3.0, 0.0, z))
    s = _snap(p, e)
    b, = _da(s, calco.id)
    assert b.no_i != b.no_j and abs(ss.resolver_snapshot(s, "Permanente").esforcos[b.id][0]) == pytest.approx(6.0, rel=1e-6)


@pytest.mark.parametrize("vao, liga", [(0.0, 1), (0.015, 1), (0.05, 0)])
def test_tubos_encostados_fora_do_plano(vao, liga):
    """Dois tubos redondos de 219,1 mm, um deles 20° fora do prumo do outro: encostam com os eixos a um diâmetro, em qualquer direção."""
    p, e = _galpao()
    tubo, t, d = "TC 219,10 × 3,75", math.radians(20), 0.2191 + vao
    _barra(e, (0.0, 0.0, 2.0), (6.0, 0.0, 2.0), perfil=tubo)
    y, z = d * math.sin(t), 2.0 + d * math.cos(t)
    u = (0.0, math.cos(t), -math.sin(t))
    _barra(e, tuple(c - 1.5 * k for c, k in zip((3.0, y, z), u)), tuple(c + 1.5 * k for c, k in zip((3.0, y, z), u)), perfil=tubo)
    assert len([x for x in portico.gerar(p, e).diagnosticos if x.codigo == "K2-ENCOSTADAS"]) == liga

"""PRE.5a (24/12/2026, D-2830): a cota da viga pré-moldada no apoio e as correções da consistência.

Oráculo à mão, no pórtico da PRE.4a (pilares 40 × 40 em x = 0 e 8 m, viga 20 × 60 no nível da planta, folga de 2 cm, aparelho de
1 cm). Medidas para baixo do nível da planta: fundo da viga em 60 cm; o topo do pilar que termina ali deve ficar em 60 + 1 = 61 cm.
"""
import pytest

from estructo import avisos as av
from estructo.modelo import Criterio, Pavimento
from estructo.modelo import apoios_pre_moldados as ap
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.modelo import pre_moldado as pm
from estructo.modelo.comandos import Historico
from tests.test_peca_pre_moldada_pre4 import portico
from tests.test_secoes_pecas_pre4b import viga


def vao(topo=0.0, **k):
    p, e = portico(pontos=((0.0, 0.0), (8.0, 0.0)), xs=(0.0, 8.0), **k)
    for q in e.pilares:
        q.desnivel_topo = topo
    return p, e, e.pavimentos[1].vigas[0]


def nomes(e, k=0):
    c = ap.Conferencia(e)
    return {x.nome: dict(x.campos) for x in c.correcoes(c.assentos[k])}


def aplicar(p, e, nome):
    c = ap.Conferencia(e)
    primeira = next(x for a in c.pendencias for x in c.correcoes(a) if x.nome == nome)
    Historico(p).executar(c.corrigir(primeira, em_todos=True))


def test_topo_do_pilar_na_cota():
    _p, e, _v = vao(0.61)
    a, b = ap.assentos(e)
    assert (a.fundo, a.topo, a.desvio, a.ponta, b.ponta) == (pytest.approx(0.60), 0.61, pytest.approx(0.0), "inicio", "fim")
    assert not ap.pendencias(e) and not ap.avisos(e)
    assert ap.Conferencia(e).correcoes(a) == []


@pytest.mark.parametrize("topo,desvio", ((0.60, -0.01), (0.0, -0.61), (0.66, 0.05)))
def test_fora_da_cota(topo, desvio):
    _p, e, _v = vao(topo)
    a, b = ap.pendencias(e)
    assert a.desvio == pytest.approx(desvio) and b.desvio == pytest.approx(desvio)
    codigo, texto, _a = ap.mensagens([a])[0]
    assert codigo == "PRE-14" and ("acima" in texto) == (desvio > 0) and ("consolo" in texto) == (desvio < 0)


def test_altura_do_aparelho_pelo_criterio():
    _p, e, _v = vao(0.61)
    a, _b = ap.pendencias(e, [Criterio("pre_moldados_altura_aparelho", 0.02, "edifício", e.id)])
    assert a.desvio == pytest.approx(-0.01)


def test_capa_secao_e_desnivel_entram_no_fundo():
    """DFS de 10 cm, capa de 5 cm e altura de 60 cm: fundo em 75 cm."""
    _p, e, v = viga("T", 0.60, 0.60, dfs=0.10, capa_h=0.05, capa_b=1.0)
    a, _b = ap.assentos(e)
    assert a.fundo == pytest.approx(0.75) and a.face == pytest.approx(0.15)


def test_acertar_o_topo_do_pilar():
    p, e, _v = vao()
    assert nomes(e)[ap.TOPO] == {"desnivel_topo": pytest.approx(0.61)}
    aplicar(p, e, ap.TOPO)
    assert [q.desnivel_topo for q in e.pilares] == pytest.approx([0.61, 0.61]) and not ap.pendencias(e)
    x, = [x for x in pc.pecas(e) if x.elemento == pc.VIGA]
    assert x.comprimento == pytest.approx(8.40)              # passa sobre o pilar, de face externa a face externa


def test_mover_a_viga():
    """Topo do pilar em 40 cm: aparelho em 39; o fundo sobe de 60 para 39, a viga sobe 21 cm. Com DFS inclinado, as duas pontas."""
    p, e, _v = vao(0.40)
    assert nomes(e)[ap.MOVER] == {"dfs": pytest.approx(-0.21)}
    aplicar(p, e, ap.MOVER)
    assert e.pavimentos[1].vigas[0].dfs == pytest.approx(-0.21)
    assert not ap.pendencias(e)


def test_dente_gerber():
    """Topo do pilar em 40 cm: dente de 40 − 1 = 39 cm de altura e 40 + 2 = 42 cm de comprimento. A peça vai a 8,40 m e pesa
    25 × 0,20 × (8,40 × 0,60 − 2 × 0,42 × 0,21) = 24,318 kN."""
    p, e, _v = vao(0.40)
    assert nomes(e)[ap.DENTE] == {"dente_inicio_c": pytest.approx(0.42), "dente_inicio_h": pytest.approx(0.39),
                                  "dente_so_nas_pontas": True}
    aplicar(p, e, ap.DENTE)
    v = e.pavimentos[1].vigas[0]
    assert (v.dente_fim_c, v.dente_fim_h) == pytest.approx((0.42, 0.39))
    assert not ap.pendencias(e)
    x, = [x for x in pc.pecas(e) if x.elemento == pc.VIGA]
    assert x.comprimento == pytest.approx(8.40) and x.peso == pytest.approx(24.318)


def test_dente_mais_curto_que_o_pilar_continua_cortado_na_face():
    _p, e, v = vao(0.40)
    v.dente_inicio_c = v.dente_fim_c = 0.20
    v.dente_inicio_h = v.dente_fim_h = 0.39
    x, = [x for x in pc.pecas(e) if x.elemento == pc.VIGA]
    assert x.comprimento == pytest.approx(7.56)


def test_sem_dente_no_apoio_intermediario_nem_com_o_topo_acima_da_viga():
    _p, e = portico()
    for q in e.pilares:
        q.desnivel_topo = 0.40
    assert [ap.DENTE in nomes(e, k) for k in range(3)] == [True, False, True]
    _p, e, _v = vao(0.0)
    assert ap.DENTE not in nomes(e)


def test_correcao_nao_estraga_o_apoio_que_esta_certo():
    """P1 certo e P2 com o topo 10 cm alto: mover a viga desfaria o P1; sobra acertar o P2, o dente nele ou um consolo."""
    _p, e, _v = vao(0.61)
    e.pilares[1].desnivel_topo = 0.51
    assert set(nomes(e, 1)) == {ap.CONSOLO, ap.TOPO, ap.DENTE}


def test_pilar_que_continua_pede_consolo():
    """Com mais um piso, o pilar passa pela planta da viga: consolo com o topo do aparelho 60 cm abaixo do nível."""
    _p, e, _v = vao()
    e.pavimentos.append(Pavimento("Ático", 8.0, 4.0, "Ático"))
    for q in e.pilares:
        q.morre_pavimento_id = e.pavimentos[-1].id
        el.sincronizar_lances(e, q)
    a, b = ap.pendencias(e)
    assert a.topo is None and b.topo is None and set(nomes(e)) == {ap.CONSOLO}
    (codigo, texto, juntos), = ap.mensagens([a, b])
    assert codigo == "PRE-13" and len(juntos) == 2 and "P1, P2" in texto and "60,0 cm abaixo do nível da planta" in texto


def test_viga_na_lateral_de_outra_pede_consolo():
    _p, e = portico(pontos=((0.0, 0.0), (8.0, 0.0)), xs=(0.0, 8.0))
    e.pavimentos[1].vigas.append(el.Viga("V2", b=0.20, h=0.40, pontos=[(4.0, 0.0), (4.0, 5.0)]))
    da_v2 = [a for a in ap.assentos(e) if a.viga == "V2"]
    assert [(a.apoio, a.topo, round(a.fundo, 6)) for a in da_v2] == [("V1", None, 0.40)]


def test_repeticoes_e_o_pilar_que_termina_so_na_ultima():
    """Planta com 3 repetições: nas duas de baixo o pilar continua; na última, termina."""
    _p, e, _v = vao(0.61, repeticoes=3)
    todos = ap.assentos(e)
    assert sorted((len(a.indices), a.topo) for a in todos if a.apoio == "P1" and a.topo is None) == [(2, None)]
    assert [a.certo for a in todos if a.topo is not None] == [True, True]


def test_moldado_no_local_fica_de_fora():
    _p, e, v = vao()
    v.moldada_no_local = True
    assert ap.assentos(e) == []
    _p, e, _v = vao(tipo=pm.MOLDADA_NO_LOCAL)
    assert ap.assentos(e) == [] and ap.avisos(e) == []


def test_central_e_desfazer():
    p, e, _v = vao()
    c = av.montar_central(p, e, None)
    assert [a.codigo for a in c.avisos() if a.codigo in ("PRE-13", "PRE-14")] == ["PRE-14"]
    h = Historico(p)
    conf = ap.Conferencia(e)
    h.executar(conf.corrigir(conf.correcoes(conf.assentos[0])[0], em_todos=True))
    assert not ap.pendencias(e)
    h.desfazer()
    assert len(ap.pendencias(e)) == 2


# --- achados da revisão ---------------------------------------------------------------------------------
def test_dente_que_nao_cobre_o_pilar_nao_esta_certo():
    """Na cota, mas a peça para na face: pendência. O dente de 42 cm a resolve."""
    p, e, v = vao(0.40)
    v.dente_inicio_c = v.dente_fim_c = 0.20
    v.dente_inicio_h = v.dente_fim_h = 0.39
    a, b = ap.assentos(e)
    assert a.na_cota and b.na_cota and not a.certo and not b.certo
    assert "não assenta no topo do P1" in ap.mensagens([a])[0][1]
    aplicar(p, e, ap.DENTE)
    assert not ap.pendencias(e) and e.pavimentos[1].vigas[0].dente_fim_c == pytest.approx(0.42)


def test_dente_no_apoio_intermediario_nao_esta_certo():
    _p, e = portico()
    v = e.pavimentos[1].vigas[0]
    v.dente_inicio_c = v.dente_fim_c = 0.42
    v.dente_inicio_h = v.dente_fim_h = 0.39
    for q in e.pilares:
        q.desnivel_topo = 0.40
    assert [a.certo for a in ap.assentos(e)] == [True, False, True]


def test_vaos_de_alturas_diferentes_no_mesmo_pilar():
    """Vãos de 60 e 80 cm com o nó no P2. A seção de 80 começa na face do P2 e a de 60 corre sobre ele: o topo que serve às duas
    peças é 61 cm, não os 81 do fundo do vão de 80. Em todos: P1 e P2 em 61, P3 em 81."""
    p, e = portico(pontos=((0.0, 0.0), (8.0, 0.0), (16.0, 0.0)))
    e.pavimentos[1].vigas[0].secoes_trecho = [{"trecho": 1, "b": 0.20, "h": 0.80}]
    c = ap.Conferencia(e)
    chega, sai = [a for a in c.assentos if a.apoio == "P2"]
    assert (chega.lado, round(chega.fundo, 6), sai.lado, round(sai.fundo, 6)) == ("antes", 0.60, "depois", 0.80)
    for a in (chega, sai):
        assert dict(next(x for x in c.correcoes(a) if x.nome == ap.TOPO).campos) == {"desnivel_topo": pytest.approx(0.61)}
    aplicar(p, e, ap.TOPO)
    assert [q.desnivel_topo for q in e.pilares] == pytest.approx([0.61, 0.61, 0.81]) and not ap.pendencias(e)


def test_dente_que_nao_cabe_nao_entra_no_pilar():
    """Seção de 35 cm depois de x = 0,20: o dente de 39 não cabe e a peça para na face do P1 (x = 0,22)."""
    _p, e, v = vao(0.40)
    v.pontos = [(0.0, 0.0), (0.2, 0.0), (8.0, 0.0)]
    v.secoes_trecho = [{"trecho": 1, "b": 0.20, "h": 0.35}]
    v.dente_inicio_c, v.dente_inicio_h, v.dente_so_nas_pontas = 0.42, 0.39, True
    entrada, pilares, aux = next((x, y, z) for _v, x, y, z in pc.entradas_da_planta(
        e, e.pavimentos[1], frozenset(q.id for q in e.pilares)))
    (_p0, _q0, x0, _x1, dentes, _fora), = pc.vaos_da_viga(v, entrada, pilares, 0.02, aux)
    assert x0 == pytest.approx(0.22) and dentes[0] is None


def test_nao_oferece_o_que_a_validacao_recusa():
    """h da viga 40 cm e 70 no 1º trecho: um dente de 65 é recusado por ser mais alto que a viga."""
    _p, e, v = vao(0.66, h=0.40)
    v.pontos = [(0.0, 0.0), (3.0, 0.0), (8.0, 0.0)]
    v.secoes_trecho = [{"trecho": 0, "b": 0.20, "h": 0.70}]
    assert ap.DENTE not in nomes(e) and ap.TOPO in nomes(e)


def test_correcao_antiga_e_recusada():
    _p, e, _v = vao(0.40)
    c = ap.Conferencia(e)
    mover = next(x for x in c.correcoes(c.assentos[0]) if x.nome == ap.MOVER)
    for q in e.pilares:
        q.desnivel_topo = 0.61
    with pytest.raises(cmd.ComandoRecusado):
        ap.Conferencia(e).corrigir(mover)


def test_topo_do_pilar_que_recebe_viga_moldada_no_local():
    _p, e, _v = vao(0.40)
    e.pavimentos[1].vigas.append(el.Viga("V2", b=0.20, h=0.40, pontos=[(0.0, 0.0), (0.0, 5.0)], moldada_no_local=True))
    assert ap.TOPO not in nomes(e) and ap.TOPO in nomes(e, 1)


@pytest.mark.parametrize("topo,no_pilar,excecao,fora", (
    (0.61, True, {"desnivel_topo": 0.40}, ap.TOPO), (0.61, False, {"dfs": 0.10}, ap.MOVER),
    (0.40, False, {"dente_inicio_c": 0.42, "dente_inicio_h": 0.30}, ap.DENTE)))
def test_nao_oferece_o_que_a_excecao_da_repeticao_anula(topo, no_pilar, excecao, fora):
    """Na última repetição, em que o pilar termina, a medida vem da exceção: mudar a do elemento não corrige o apoio."""
    from estructo.modelo import pavimento_tipo as pt
    _p, e, v = vao(topo, repeticoes=3)
    pav = e.pavimentos[1]
    (e.pilares[0] if no_pilar else v).excecoes = {pt.chave(pav.id, max(i.indice for i in e.instancias_de(pav.id))): excecao}
    c = ap.Conferencia(e)
    a = next(a for a in c.pendencias if a.apoio == "P1" and a.topo is not None)
    nomes_ = {x.nome for x in c.correcoes(a)}
    assert fora not in nomes_ and nomes_


def test_sorteio_a_correcao_oferecida_corrige():
    """300 pórticos sorteados: cada correção oferecida acerta o apoio dela e não desfaz os certos; em todos, idem."""
    import random
    r = random.Random(5)
    aplicadas = 0
    for _ in range(300):
        com_no = r.random() < 0.5
        p, e = portico(repeticoes=r.choice((1, 3)), pontos=((0.0, 0.0), (8.0, 0.0), (16.0, 0.0)) if com_no else ((0.0, 0.0), (16.0, 0.0)))
        v = e.pavimentos[1].vigas[0]
        v.dfs, v.capa_h = r.choice((0.0, 0.10)), r.choice((0.0, 0.05))
        if com_no and r.random() < 0.5:
            v.secoes_trecho = [{"trecho": 1, "b": 0.20, "h": 0.80}]
        if r.random() < 0.3:
            v.dente_inicio_c, v.dente_inicio_h = r.choice((0.20, 0.42)), 0.39
            v.dente_so_nas_pontas = r.random() < 0.5
        if r.random() < 0.5:
            e.pavimentos[1].vigas.append(el.Viga("V2", b=0.20, h=0.40, pontos=[(8.0, 0.0), (8.0, 5.0)]))
        for q in e.pilares:
            q.desnivel_topo = r.choice((0.0, 0.40, 0.61, 0.76))
        if r.random() < 0.4:
            from estructo.modelo import pavimento_tipo as pt
            indice = r.choice([i.indice for i in e.instancias_de(e.pavimentos[1].id)])
            campo, dono = r.choice((("desnivel_topo", e.pilares[1]), ("dfs", v), ("capa_h", v)))
            dono.excecoes = {pt.chave(e.pavimentos[1].id, indice): {campo: 0.05}}
        c = ap.Conferencia(e)
        certos = [a for a in c.assentos if a.certo]
        todas = [(a, x) for a in c.pendencias for x in c.correcoes(a)]
        if not todas:
            continue
        a, x = r.choice(todas)
        em_todos = r.random() < 0.5
        Historico(p).executar(ap.Conferencia(e).corrigir(x, em_todos))
        depois = ap.assentos(e)
        for b in (a, *certos):
            assert all(d.certo for d in depois if b.mesmo(d)) and any(b.mesmo(d) for d in depois)
        aplicadas += 1
    assert aplicadas > 200

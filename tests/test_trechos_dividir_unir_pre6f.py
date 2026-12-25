"""PRE.6f (D-2927): seção por trecho, desnível da ponta e carga em trecho ao dividir, unir e espelhar vigas.

Oráculo à mão, pela geometria. V1 de (0; 0) a (10; 0), com vértice em x = 4: trecho 0 de 0 a 4 m, trecho 1 de 4 a 10 m. A viga
inclinada desce de 0 a 1 m em 10 m, 0,10 m por metro: a 3 m do início o topo está em 0,30 m. O invariante de cada comando é o que
existe em cada ponto da planta: seção, desnível, lugar das faces e carga não mudam.
"""
import copy

import pytest

from estructo.modelo import ERRO, Edificio, Pavimento, comandos
from estructo.modelo import elementos as el
from estructo.modelo.comandos import ComandoRecusado
from estructo.modelo.elementos import CargaAplicada

PT = [(0.0, 0.0), (4.0, 0.0), (10.0, 0.0)]


def _edificio(*vigas):
    ed = Edificio("E", "Residencial", pavimentos=[Pavimento("Tipo", 3.0, 3.0, "Tipo", repeticoes=3)])
    ed.pavimentos[0].vigas.extend(vigas)
    return ed


def _v(nome="V1", pontos=PT, **k):
    return el.Viga(nome, **({"b": 0.14, "h": 0.40} | k), pontos=list(pontos))


def _dividir(ed, corte, nome="V9"):
    comandos.aplicar(ed, comandos.dividir_viga(ed, ed.pavimentos[0].vigas[0].id, corte, nome))
    return ed.pavimentos[0].vigas


def _unir(ed):
    a, b = ed.pavimentos[0].vigas
    comandos.aplicar(ed, comandos.unir_vigas(ed, a.id, b.id))
    (v,) = ed.pavimentos[0].vigas
    assert not [p for p in el.validar_viga(v, "v") if p.severidade == ERRO]
    return v


def _no_ponto(vigas, x, y=0.0):
    """(b, h, desnível, faixa em y ou x, carga linear) da viga que passa em (x; y), com o eixo paralelo aos eixos da planta."""
    from estructo.geometria.solidos import faixa_viga
    for v in vigas:
        s = 0.0
        for i, (p, q) in enumerate(zip(v.pontos, v.pontos[1:])):
            comp = abs(q[0] - p[0]) + abs(q[1] - p[1])
            t = (abs(x - p[0]) + abs(y - p[1]))
            if min(p[0], q[0]) - 1e-9 <= x <= max(p[0], q[0]) + 1e-9 and min(p[1], q[1]) - 1e-9 <= y <= max(p[1], q[1]) + 1e-9:
                b, h, d = el.trecho_em(el.trechos_ao_longo(v), s + t)
                if v.dfs_fim is not None:
                    d = v.dfs + (v.dfs_fim - v.dfs) * (s + t) / sum(abs(c[0] - a[0]) + abs(c[1] - a[1]) for a, c in zip(v.pontos, v.pontos[1:]))
                faixa = faixa_viga(p, q, b, v.alinhamento, el.excentricidade_do_trecho(v, i))
                k = 1 if p[1] == q[1] else 0
                carga = sum(c.valor for c in v.cargas if c.trecho is None or c.trecho[0] <= s + t <= c.trecho[1])
                return pytest.approx((b, h, d, min(f[k] for f in faixa), max(f[k] for f in faixa), carga))
            s += comp
    raise AssertionError((x, y))


def _iguais(antes, vigas, pontos):
    for p in pontos:
        assert _no_ponto(vigas, *p).expected == antes[p], p


def _fotografar(vigas, pontos):
    return {p: _no_ponto(vigas, *p) for p in pontos}


VARIAVEL = dict(secoes_trecho=[{"trecho": 1, "b": 0.20, "h": 0.60, "dfs": 0.05, "exc": 0.03, "inercia": {"a": 1}}],
                cargas=[CargaAplicada(valor=2.0), CargaAplicada(valor=5.0, trecho=(1.0, 6.0))])
AO_LONGO = [(x, 0.0) for x in (0.5, 2.0, 3.5, 5.0, 6.5, 9.0)]


@pytest.mark.parametrize("corte", [2.5, 4.0, 5.5])
def test_dividir_e_unir_secao_variavel(corte):
    ed = _edificio(_v(**VARIAVEL))
    original = copy.deepcopy(ed.pavimentos[0].vigas[0])
    antes = _fotografar([original], AO_LONGO)
    v1, v9 = _dividir(ed, corte)
    _iguais(antes, [v1, v9], AO_LONGO)
    assert {t["trecho"] for t in v1.secoes_trecho} == (set() if corte <= 4.0 else {1})
    assert {t["trecho"] for t in v9.secoes_trecho} == ({1} if corte < 4.0 else {0})
    v = _unir(ed)
    assert v.pontos == original.pontos and v.secoes_trecho == original.secoes_trecho
    assert [(c.valor, c.trecho) for c in v.cargas] == [(2.0, None), (5.0, pytest.approx((1.0, 6.0)))]


def test_dividir_e_unir_viga_inclinada():
    ed = _edificio(_v(dfs=0.0, dfs_fim=1.0))
    v1, v9 = _dividir(ed, 3.0)
    assert (v1.dfs, v1.dfs_fim, v9.dfs, v9.dfs_fim) == (0.0, pytest.approx(0.3), pytest.approx(0.3), 1.0)
    v = _unir(ed)
    assert (v.dfs, v.dfs_fim, v.pontos) == (0.0, 1.0, PT)


@pytest.mark.parametrize("invertida", [False, True])
@pytest.mark.parametrize("nomes", [("V1", "V2"), ("V2", "V1")])
def test_unir_vigas_diferentes_mantem_cada_trecho(nomes, invertida):
    """Duas vigas alinhadas de seção, desnível, alinhamento e carga diferentes: em cada ponto fica o que havia."""
    a = _v(nomes[0], [(0.0, 0.0), (4.0, 0.0)], alinhamento="Face superior", cargas=[CargaAplicada(valor=2.0)])
    pontos_b = [(4.0, 0.0), (7.0, 0.0), (10.0, 0.0)]
    b = _v(nomes[1], pontos_b[::-1] if invertida else pontos_b, b=0.20, h=0.60, dfs=0.05, alinhamento="Face inferior", excentricidade=0.02,
           secoes_trecho=[{"trecho": 0, "b": 0.30, "h": 0.60}], cargas=[CargaAplicada(valor=3.0, trecho=(0.5, 2.0))])
    ed = _edificio(a, b)
    onde = [(x, 0.0) for x in (1.0, 3.9, 4.2, 5.0, 6.8, 8.5, 9.7)]
    antes = _fotografar([a, b], onde)
    v = _unir(ed)
    _iguais(antes, [v], onde)
    assert sorted(p[0] for p in v.pontos) == [0.0, 4.0, 7.0, 10.0]           # a seção muda no encontro: o vértice fica


def test_unir_inclinadas_em_sentidos_contrarios():
    """V1 de 0 a 4 m, de 0 a 0,40; V2 desenhada de 10 a 4 m, de 1,00 a 0,40: a mesma reta de 0 a 1,00 em 10 m."""
    ed = _edificio(_v("V1", [(0.0, 0.0), (4.0, 0.0)], dfs_fim=0.4), _v("V2", [(10.0, 0.0), (4.0, 0.0)], dfs=1.0, dfs_fim=0.4))
    v = _unir(ed)
    assert (v.dfs, v.dfs_fim, v.secoes_trecho) == (0.0, 1.0, [])


@pytest.mark.parametrize("segunda", [dict(dfs=0.4, dfs_fim=0.4), dict(dfs=0.4), dict(dfs=0.5, dfs_fim=1.1), dict()])
def test_unir_fora_da_mesma_reta_recusa(segunda):
    ed = _edificio(_v("V1", [(0.0, 0.0), (4.0, 0.0)], dfs_fim=0.4), _v("V2", [(4.0, 0.0), (10.0, 0.0)], **segunda))
    with pytest.raises(ComandoRecusado, match="reta inclinada"):
        _unir(ed)


def test_unir_recusa_niveis_e_pecas_diferentes():
    for campos, texto in ((dict(nivel_auxiliar=1), "níveis"), (dict(secao_peca="I"), "seções de peça")):
        ed = _edificio(_v("V1", PT[:2]), _v("V2", PT[1:], **campos))
        with pytest.raises(ComandoRecusado, match=texto):
            _unir(ed)
    # o L com o sentido trocado tem a aba do outro lado do eixo: a mesma peça em planta
    ed = _edificio(_v("V1", PT[:2], secao_peca="L"), _v("V2", PT[:0:-1], secao_peca="L", peca_lado="Esquerda"))
    assert _unir(ed).secao_peca == "L"


def test_espelhar_mantem_cada_ponto():
    """Espelho por x = 5: o que estava em x passa a 10 − x; as faces em y são as mesmas."""
    ed = _edificio(_v(alinhamento="Face superior", **VARIAVEL), _v("V2", [(0.0, 3.0), (10.0, 3.0)], dfs=0.0, dfs_fim=1.0))
    onde = [*AO_LONGO, *((x, 3.0) for x, _y in AO_LONGO)]
    antes = _fotografar(ed.pavimentos[0].vigas, onde)
    v1, v2 = ed.pavimentos[0].vigas
    comandos.aplicar(ed, comandos.espelhar(ed, [v1.id, v2.id], (5.0, 0.0), (5.0, 1.0), apagar_originais=True))
    for (x, y), valor in antes.items():
        assert _no_ponto(ed.pavimentos[0].vigas, 10.0 - x, y).expected == valor, (x, y)
    assert [t["trecho"] for t in ed.pavimentos[0].vigas[0].secoes_trecho] == [0]
    assert (ed.pavimentos[0].vigas[1].dfs, ed.pavimentos[0].vigas[1].dfs_fim) == (1.0, 0.0)


def test_espelhar_troca_as_excecoes():
    """Ocorrência 2: de 0,2 a 1,0. Ocorrência 3: a viga inclinada fica plana em 0."""
    from estructo.modelo.pavimento_tipo import resolver
    v = _v(dfs=0.0, dfs_fim=1.0)
    ed = _edificio(v)
    pav = ed.pavimentos[0].id
    v.excecoes = {f"{pav}#2": {"dfs": 0.2, "secoes_trecho": [{"trecho": 0, "b": 0.2, "h": 0.5}]}, f"{pav}#3": {"dfs_fim": None}}
    comandos.aplicar(ed, comandos.espelhar(ed, [v.id], (5.0, 0.0), (5.0, 1.0), apagar_originais=True))
    (v,) = ed.pavimentos[0].vigas
    lidas = [resolver(v, pav, n) for n in (1, 2, 3)]
    assert [(x.dfs, x.dfs_fim) for x in lidas] == [(1.0, 0.0), (1.0, 0.2), (0.0, None)]
    assert [t["trecho"] for t in lidas[1].secoes_trecho] == [1] and lidas[0].secoes_trecho == []


@pytest.mark.parametrize("campos", [{"dfs": 0.2}, {"secoes_trecho": []}, {"cargas": [CargaAplicada(valor=1.0, trecho=(1.0, 2.0))]}])
def test_excecao_que_nao_sabe_em_que_parte_ficar_recusa(campos):
    ed = _edificio(_v(dfs_fim=1.0))
    ed.pavimentos[0].vigas[0].excecoes = {f"{ed.pavimentos[0].id}#2": campos}
    with pytest.raises(ComandoRecusado, match="por trecho na ocorrência"):
        _dividir(ed, 3.0)


def test_excecao_de_secao_volta_ao_unir_so_se_igual():
    ed = _edificio(_v())
    chave = f"{ed.pavimentos[0].id}#2"
    ed.pavimentos[0].vigas[0].excecoes = {chave: {"h": 0.5}}
    _dividir(ed, 3.0)
    assert _unir(ed).excecoes == {chave: {"h": 0.5}}
    v1, v9 = _dividir(ed, 3.0)
    v9.excecoes = {}
    with pytest.raises(ComandoRecusado, match="exceções de seção"):
        _unir(ed)


@pytest.mark.parametrize("base, excecao, passa", [
    (dict(alinhamento="Face superior"), {"h": 0.5}, False), (dict(alinhamento="Face superior"), {"b": 0.3}, False),
    ({}, {"excentricidade": 0.05}, False), ({}, {"alinhamento": "Face superior"}, False), ({}, {"h": 0.5}, True), ({}, {"b": 0.3}, True)])
def test_unir_sentidos_contrarios_com_excecao_igual(base, excecao, passa):
    """A V2 vem desenhada ao contrário: o lado dela troca, e a mesma exceção não daria a mesma faixa em planta."""
    from estructo.modelo.pavimento_tipo import resolver
    ed = _edificio(_v("V1", PT[:2], **base), _v("V2", PT[:0:-1], **base))
    pav = ed.pavimentos[0].id
    for v in ed.pavimentos[0].vigas:
        v.excecoes = {f"{pav}#2": dict(excecao)}
    if not passa:
        with pytest.raises(ComandoRecusado, match="sentidos contrários"):
            _unir(ed)
        return
    antes = _fotografar([resolver(v, pav, 2) for v in ed.pavimentos[0].vigas], AO_LONGO)
    _iguais(antes, [resolver(_unir(ed), pav, 2)], AO_LONGO)


@pytest.mark.parametrize("ordem", [("V1", "V2"), ("V2", "V1")])
def test_unir_inclinada_com_desnivel_por_trecho_recusa(ordem):
    ed = _edificio(_v(ordem[0], PT[:2], dfs_fim=0.0), _v(ordem[1], PT[1:], secoes_trecho=[{"trecho": 0, "b": 0.14, "h": 0.4, "dfs": 0.1}]))
    with pytest.raises(ComandoRecusado, match="desnível por trecho"):
        _unir(ed)


def test_unir_excecao_de_nivel_so_numa_recusa():
    ed = _edificio(_v("V1", PT[:2]), _v("V2", PT[1:]))
    ed.pavimentos[0].vigas[1].excecoes = {f"{ed.pavimentos[0].id}#2": {"nivel_auxiliar": 1}}
    with pytest.raises(ComandoRecusado, match="exceções de peça, capa ou nível"):
        _unir(ed)


def test_eixo_com_canto_e_desfazer():
    """Eixo em L, de (0; 0) a (4; 0) e a (4; 6): corte a 6 m do início, 2 m depois do canto. Desfazer devolve o modelo."""
    ed = _edificio(_v(pontos=[(0.0, 0.0), (4.0, 0.0), (4.0, 6.0)], **VARIAVEL))
    original = copy.deepcopy(ed.pavimentos[0].vigas[0])
    onde = [(1.5, 0.0), (3.0, 0.0), (4.0, 1.0), (4.0, 3.0), (4.0, 5.0)]
    antes = _fotografar([original], onde)
    dif = comandos.dividir_viga(ed, original.id, 6.0, "V9")
    assert ed.pavimentos[0].vigas == [original]
    comandos.aplicar(ed, dif)
    _iguais(antes, ed.pavimentos[0].vigas, onde)
    comandos.reverter(ed, dif)
    assert ed.pavimentos[0].vigas == [original]


def test_inclinada_com_desnivel_repetido_no_trecho():
    """A entrada do trecho que repete o desnível do início não vale na outra parte nem na viga espelhada."""
    ed = _edificio(_v(dfs_fim=1.0, secoes_trecho=[{"trecho": 1, "b": 0.2, "h": 0.6, "dfs": 0.0}]))
    v = _dividir(ed, 3.0)[1]
    assert v.secoes_trecho == [{"trecho": 1, "b": 0.2, "h": 0.6}]
    assert not [p for p in el.validar_viga(v, "v") if p.severidade == ERRO]

"""PRE.4b (24/12/2026, D-2787): seções I, T, L e calha e o dente na ponta da viga pré-moldada.

Oráculo à mão. Peça de 8 − 2 × 0,20 − 2 × 0,02 = 7,56 m (pórtico da PRE.4a, um vão). Áreas:
- I 40 × 80, alma 12, mesas de 10 e mísulas de 5: 2 × 0,40 × 0,10 + 2 × (0,40 + 0,12)/2 × 0,05 + 0,12 × 0,50 = 0,166 m²;
- T 60 × 60: 0,60 × 0,10 + (0,60 + 0,12)/2 × 0,05 + 0,12 × 0,45 = 0,132 m²; invertido: 0,06 + 0,12 × 0,50 = 0,12 m²;
- L 50 × 60: 0,05 + (0,50 + 0,12)/2 × 0,05 + 0,12 × 0,45 = 0,1195 m²; invertido: 0,05 + 0,12 × 0,50 = 0,11 m²;
- calha 50 × 60: 2 × 0,12 × 0,60 + 0,26 × 0,10 = 0,17 m².
"""
import dataclasses

import pytest

from estructo import processamento as prc
from estructo.aplicacoes import peca_pre_moldada_desenho as pd
from estructo.geometria import arestas_peca as ap
from estructo.geometria import secoes_pecas as sp
from estructo.geometria.secoes import propriedades_poligono
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.modelo import pre_moldado as pm
from tests.test_peca_pre_moldada_pre4 import portico

CASOS = [("I", 0.40, 0.80, 0.166), ("T", 0.60, 0.60, 0.132), ("T invertido", 0.60, 0.60, 0.12), ("L", 0.50, 0.60, 0.1195),
         ("L invertido", 0.50, 0.60, 0.11), ("Calha", 0.50, 0.60, 0.17)]
DENTES = {"dente_inicio_c": 0.20, "dente_inicio_h": 0.40, "dente_fim_c": 0.20, "dente_fim_h": 0.40}


def viga(forma="Retangular", b=0.30, h=0.60, vaos=1, tipo=pm.PRE_MOLDADA, **campos):
    p, e = portico(tipo, pontos=((0.0, 0.0), (8.0 * vaos, 0.0)), xs=tuple(8.0 * k for k in range(vaos + 1)), b=b, h=h)
    v = e.pavimentos[1].vigas[0]
    v.secao_peca = forma
    for campo, valor in campos.items():
        setattr(v, campo, valor)
    assert not [x for x in el.validar_viga(v, "v") if "peca" in x.caminho or "dente" in x.caminho]
    return p, e, v


def _vigas(e):
    return [x for x in pc.pecas(e) if x.elemento == pc.VIGA]


@pytest.mark.parametrize("forma,b,h,area", CASOS)
def test_area_volume_e_peso(forma, b, h, area):
    _p, e, _v = viga(forma, b, h)
    x, = _vigas(e)
    t, = x.trechos
    assert (t.area, t.b, t.h, t.secao) == (pytest.approx(area), pytest.approx(b), pytest.approx(h), forma)
    assert x.volume == pytest.approx(area * 7.56)
    assert x.peso == pytest.approx(25.0 * area * 7.56)


def test_inercia_do_i():
    """Pela alma cheia, mesas e triângulos das mísulas: alma 0,12 × 0,60³/12 = 0,00216; mesas 2 × (0,40 × 0,10³/12 + 0,04 ×
    0,35²) = 0,00986667; quatro triângulos 0,14 × 0,05 a 0,283333 do centro: 4 × (0,14 × 0,05³/36 + 0,0035 × 0,0802778) =
    0,00112583. Soma 0,0131525 m⁴; centroide a 0,40 m."""
    p = propriedades_poligono(sp.contorno(sp.SecaoPeca("I"), 0.40, 0.80))
    assert p.iy == pytest.approx(0.0131525, rel=1e-5)
    assert (p.yc, p.zc) == pytest.approx((0.20, 0.40))


def test_i_com_mesas_diferentes():
    """Mesa de cima 60 × 10, de baixo 30 × 15, alma 12, mísulas de 5, h = 100: 0,06 + 0,36 × 0,05 + 0,045 + 0,21 × 0,05 +
    0,12 × 0,65 = 0,2115 m². Na ponta a alma tem 30: 0,06 + 0,45 × 0,05 + 0,30 × 0,85 = 0,3375 m²."""
    sec = sp.SecaoPeca("I", bi=0.30, hi=0.15)
    assert sp.area(sp.contorno(sec, 0.60, 1.00)) == pytest.approx(0.2115)
    assert sp.area(sp.contorno(sec, 0.60, 1.00, ponta=True)) == pytest.approx(0.3375)


def test_lado_da_aba():
    """À direita de quem anda do início para o fim: u menor (u cresce para a esquerda); a alma encosta na esquerda."""
    direita = sp.contorno(sp.SecaoPeca("L invertido"), 0.50, 0.60)
    assert max(u for u, v in direita if v > 0.3) == pytest.approx(0.50)
    assert min(u for u, v in direita if v > 0.3) == pytest.approx(0.38)
    esquerda = sp.contorno(sp.SecaoPeca("L invertido", lado=sp.ESQUERDA), 0.50, 0.60)
    assert {round(u, 6) for u, v in esquerda if v > 0.3} == {0.0, 0.12}


def test_dente_no_retangulo():
    """30 × 60 com dente 20 × 40: 0,18 × 7,16 + 2 × 0,12 × 0,20 = 1,3368 m³; o dente fica no alto da peça."""
    _p, e, _v = viga(**DENTES)
    x, = _vigas(e)
    assert x.volume == pytest.approx(1.3368)
    assert x.dentes == ((0.20, 0.40), (0.20, 0.40))
    assert [(round(t.s0, 4), round(t.s1, 4), round(t.v0, 4), round(t.v1, 4)) for t in x.trechos] == [
        (0.0, 0.2, 0.2, 0.6), (0.2, 7.36, 0.0, 0.6), (7.36, 7.56, 0.2, 0.6)]


def test_i_com_alma_engrossada_e_dente():
    """Ponta cheia 40 × 80 em 0,60 m, dente 20 × 40: 2 × 0,20 × 0,16 + 2 × 0,40 × 0,32 + 6,36 × 0,166 = 1,37576 m³."""
    _p, e, _v = viga("I", 0.40, 0.80, peca_macico=0.60, **DENTES)
    assert _vigas(e)[0].volume == pytest.approx(1.37576)


def test_calha_e_macica_no_dente():
    """2 × 0,20 × 0,50 × 0,40 + 7,16 × 0,17 = 1,2972 m³."""
    _p, e, _v = viga("Calha", 0.50, 0.60, **DENTES)
    assert _vigas(e)[0].volume == pytest.approx(1.2972)


def test_dente_em_todas_as_pecas_ou_so_nas_pontas():
    _p, e, v = viga(vaos=2, **DENTES)
    assert [x.dentes for x in _vigas(e)] == [((0.2, 0.4), (0.2, 0.4))] * 2
    v.dente_so_nas_pontas = True
    assert [x.dentes for x in _vigas(e)] == [((0.2, 0.4), None), (None, (0.2, 0.4))]
    g, = pc.grupos(_vigas(e))                               # PRE.15d: girada 180°, a segunda é a primeira
    assert g.quantidade == 2


def test_dente_que_nao_cabe_avisa_e_fica_de_fora():
    _p, e, v = viga(**dict(DENTES, dente_inicio_c=4.0, dente_fim_c=4.0))
    x, = _vigas(e)
    assert x.dentes == (None, None) and x.volume == pytest.approx(0.18 * 7.56)
    assert "PRE-12" in dict(pc.avisos(e))


def test_trecho_com_largura_propria_e_retangular():
    """Trecho de 4,00 m em diante com 60 × 80: 3,78 × 0,166 + 3,78 × 0,48 = 2,44188 m³."""
    _p, e, v = viga("I", 0.40, 0.80)
    v.pontos = [(0.0, 0.0), (4.0, 0.0), (8.0, 0.0)]
    v.secoes_trecho = [{"trecho": 1, "b": 0.60, "h": 0.80}]
    x, = _vigas(e)
    assert [t.secao for t in x.trechos] == ["I", ""]
    assert x.volume == pytest.approx(2.44188)


@pytest.mark.parametrize("campos,trecho", [
    ({"secao_peca": "I", "peca_alma": 0.40}, "mais estreita"), ({"secao_peca": "I", "peca_bs": 0.3, "peca_bi": 0.3}, "largura da viga"),
    ({"secao_peca": "T", "peca_hs": 0.78}, "não cabem"), ({"secao_peca": "Calha", "peca_alma": 0.20}, "não cabem"),
    ({"secao_peca": "X"}, "desconhecida"), ({"dente_fim_c": 0.2}, "pede o comprimento"),
    ({"dente_fim_c": 0.2, "dente_fim_h": 0.8}, "mais baixo"), ({"dente_fim_h": float("nan")}, "inválida")])
def test_medida_que_nao_cabe_e_erro(campos, trecho):
    v = dataclasses.replace(el.Viga("V1", b=0.40, h=0.80, pontos=[(0.0, 0.0), (8.0, 0.0)]), **campos)
    assert any(trecho in x.mensagem for x in el.validar_viga(v, "v"))


def test_no_padrao_nao_muda_o_que_ja_estava_gravado():
    _p, e, v = viga(tipo=pm.MOLDADA_NO_LOCAL)
    assert not set(el.VIGA_PECA) & set(prc._sem(v))
    v.secao_peca, v.peca_alma = "I", 0.15
    assert {"secao_peca", "peca_alma"} == set(el.VIGA_PECA) & set(prc._sem(v))


def test_espelhar_troca_o_dente_de_ponta_e_mantem_o_lado():
    """Espelhada pela reta y = 0, a viga anda ao contrário. A aba, à direita (y negativo), vai para y positivo, que é a
    direita de quem anda no sentido −x."""
    _p, _e, v = viga("L invertido", 0.50, 0.60, dente_inicio_c=0.20, dente_inicio_h=0.40)
    v.excecoes = {"x": {"dente_inicio_c": 0.25}}
    cmd._espelhar_objeto(v, (0.0, 0.0), (1.0, 0.0))
    assert (v.dente_inicio_c, v.dente_inicio_h, v.dente_fim_c, v.dente_fim_h) == (0.0, 0.0, 0.20, 0.40)
    assert v.excecoes["x"] == {"dente_inicio_c": 0.0, "dente_fim_c": 0.25}
    assert v.peca_lado == sp.DIREITA and v.pontos[0][0] > v.pontos[-1][0]


def test_dividir_com_dente_so_nas_pontas_nao_cria_dente_no_corte():
    _p, e, v = viga(vaos=2, dente_so_nas_pontas=True, **DENTES)
    antes = [x.dentes for x in _vigas(e)]
    cmd.aplicar(e, cmd.dividir_viga(e, v.id, 8.0, "V2"))
    assert [x.dentes for x in _vigas(e)] == antes == [((0.2, 0.4), None), (None, (0.2, 0.4))]


@pytest.mark.parametrize("invertida", [False, True])
def test_unir_leva_os_dentes_das_pontas_livres(invertida):
    _p, e, v = viga(vaos=2, dente_inicio_c=0.20, dente_inicio_h=0.40)
    v.pontos = [(0.0, 0.0), (8.0, 0.0)]
    outra = el.Viga("V2", b=0.30, h=0.60, pontos=[(8.0, 0.0), (16.0, 0.0)], dente_fim_c=0.30, dente_fim_h=0.50)
    if invertida:
        outra = el.Viga("V2", b=0.30, h=0.60, pontos=[(16.0, 0.0), (8.0, 0.0)], dente_inicio_c=0.30, dente_inicio_h=0.50)
    e.pavimentos[1].vigas.append(outra)
    cmd.aplicar(e, cmd.unir_vigas(e, v.id, outra.id))
    assert [x.dentes for x in _vigas(e)] == [((0.2, 0.4), None), (None, (0.3, 0.5))]


def test_unir_com_dentes_diferentes_no_encontro_e_recusado():
    _p, e, v = viga(vaos=2, **DENTES)
    v.pontos = [(0.0, 0.0), (8.0, 0.0)]
    outra = el.Viga("V2", b=0.30, h=0.60, pontos=[(8.0, 0.0), (16.0, 0.0)], dente_inicio_c=0.30, dente_inicio_h=0.50)
    e.pavimentos[1].vigas.append(outra)
    with pytest.raises(cmd.ComandoRecusado, match="dentes diferentes"):
        cmd.unir_vigas(e, v.id, outra.id)
    for campo, valor in DENTES.items():
        setattr(outra, campo, valor)
    cmd.aplicar(e, cmd.unir_vigas(e, v.id, outra.id))
    assert [x.dentes for x in _vigas(e)] == [((0.2, 0.4), (0.2, 0.4))] * 2


def test_unir_nao_apaga_dente_do_meio_nem_do_encontro():
    """V1 de dois vãos com dente só no início de cada peça: unida à V2 sem dente, a segunda peça perderia o dela."""
    _p, e, v = viga(vaos=3, dente_inicio_c=0.20, dente_inicio_h=0.40)
    v.pontos = [(0.0, 0.0), (16.0, 0.0)]
    outra = el.Viga("V2", b=0.30, h=0.60, pontos=[(16.0, 0.0), (24.0, 0.0)])
    e.pavimentos[1].vigas.append(outra)
    assert [x.dentes for x in _vigas(e)] == [((0.2, 0.4), None)] * 2 + [(None, None)]
    with pytest.raises(cmd.ComandoRecusado, match="dentes diferentes"):
        cmd.unir_vigas(e, v.id, outra.id)
    # as duas «só nas pontas», com dentes diferentes no encontro
    v.dente_so_nas_pontas = outra.dente_so_nas_pontas = True
    v.dente_fim_c, v.dente_fim_h, outra.dente_inicio_c, outra.dente_inicio_h = 0.20, 0.40, 0.30, 0.50
    with pytest.raises(cmd.ComandoRecusado, match="dentes diferentes"):
        cmd.unir_vigas(e, v.id, outra.id)


def test_unir_com_a_eliminada_antes_e_desfazer():
    _p, e, v = viga(vaos=2, dente_fim_c=0.30, dente_fim_h=0.50)
    v.pontos = [(8.0, 0.0), (16.0, 0.0)]
    outra = el.Viga("V2", b=0.30, h=0.60, pontos=[(0.0, 0.0), (8.0, 0.0)], dente_inicio_c=0.20, dente_inicio_h=0.40)
    e.pavimentos[1].vigas.append(outra)
    antes = [x.dentes for x in _vigas(e)]
    dif = cmd.unir_vigas(e, v.id, outra.id)
    cmd.aplicar(e, dif)
    assert [x.dentes for x in _vigas(e)] == [((0.2, 0.4), None), (None, (0.3, 0.5))]
    cmd.reverter(e, dif)
    assert [x.dentes for x in _vigas(e)] == antes


def test_dente_mais_alto_que_o_trecho_seguinte_fica_de_fora():
    """Dente 150 × 50; a 1,00 m do eixo a viga passa a 40 cm de altura."""
    _p, e, v = viga(dente_inicio_c=1.50, dente_inicio_h=0.50)
    v.pontos = [(0.0, 0.0), (1.0, 0.0), (8.0, 0.0)]
    v.secoes_trecho = [{"trecho": 1, "b": 0.30, "h": 0.40}]
    assert _vigas(e)[0].dentes == (None, None) and "PRE-12" in dict(pc.avisos(e))


def test_secao_so_numa_repeticao_tambem_leva_a_tarja():
    _p, e, v = viga(b=0.40, h=0.80)
    assert not pc.detalhe_nao_executivo(e, v)
    v.excecoes = {"x": {"secao_peca": "I"}}
    assert pc.detalhe_nao_executivo(e, v)


# --- desenho ------------------------------------------------------------------------------------------
def test_arestas_visiveis_e_encobertas():
    i = sp.contorno(sp.SecaoPeca("I"), 0.40, 0.80)
    assert {round(c, 3): v for c, v in ap.niveis(i, "v").items()} == {0.10: True, 0.15: True, 0.65: True, 0.70: True}
    assert {round(c, 3): v for c, v in ap.niveis(i, "u").items()} == {0.14: False, 0.26: False}    # a alma, sob a mesa
    calha = sp.contorno(sp.SecaoPeca("Calha"), 0.50, 0.60)
    assert {round(c, 3): v for c, v in ap.niveis(calha, "v").items()} == {0.10: False}
    assert {round(c, 3): v for c, v in ap.niveis(calha, "u").items()} == {0.12: True, 0.38: True}
    ret = sp.contorno(sp.SecaoPeca(), 0.30, 0.60)
    assert ap.degraus(sp.acima_de(ret, 0.20), ret, "u") == [(0.0, 0.30, False)]                    # o dente, por baixo


def _doc(e):
    return next(d for d in pd.documentos(e) if d.nome.startswith("V1"))


def _cotas(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo.startswith("Cota")]


@pytest.mark.parametrize("forma,b,h,_area", CASOS)
def test_prancha_cota_a_secao(forma, b, h, _area):
    _p, e, _v = viga(forma, b, h, **DENTES)
    doc = _doc(e)
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert f"{forma} {b * 100:g} × {h * 100:g}" in textos                    # o nome da seção embaixo dela
    assert {f"{b * 100:g}", f"{h * 100:g}", "12", "10", "20", "716", "756"} <= set(_cotas(doc))
    assert not any(x.startswith("CORTE") for x in textos)      # uma seção só: o dente já sai cotado na elevação


def test_corte_da_viga_visto_do_inicio_para_o_fim():
    """A seta do corte aponta para o início da viga, como no TQS: a aba da direita sai à esquerda."""
    _p, e, _v = viga("L invertido", 0.50, 0.60)
    corte = max((o.primitiva for o in _doc(e).objetos if o.nivel == pd.N_SECAO and o.primitiva is not None
                 and o.primitiva.fechada), key=lambda q: -min(y for _x, y in q.pontos))
    x0 = min(x for x, _y in corte.pontos)
    assert {round(x - x0, 4) for x, y in corte.pontos if y > max(q for _p, q in corte.pontos) - 0.1} == {0.76, 1.0}      # 1:25: o dobro


def test_relatorio_e_aviso_dizem_a_secao():
    from estructo import relatorios_resultados as rr
    p, e, v = viga("I", 0.40, 0.80, **DENTES)
    html = rr.pagina("pecas", rr.Contexto(e, None, projeto=p))
    assert "I 40 × 80" in html and "PRE-11" not in html
    assert pc.detalhe_nao_executivo(e, v)
    v.moldada_no_local = True
    assert not pc.detalhe_nao_executivo(e, v)


def test_detalhe_de_armadura_leva_a_tarja():
    from estructo.aplicacoes import vigas_do_modelo as vm
    from estructo.desenho import tarja_igualado as tj
    for forma, tarja in (("Calha", True), ("I", False), ("Retangular", False)):      # I: armada por peça na PRE.16c
        p, e, _v = viga(forma, 0.40, 0.80)
        docs, avisos = vm.documentos(p, e)
        assert [d.nivel(tj.N_TARJA_SECAO) is not None for d in docs if d.nome == "V1"] == [tarja], avisos


# --- painel -------------------------------------------------------------------------------------------
def test_painel_mostra_so_as_medidas_da_secao():
    pytest.importorskip("PySide6")
    from estructo_ui.janelas import elementos as jel
    _p, e, v = viga("I", 0.40, 0.80)
    chaves = {x.chave for x in jel.descricao_viga(e).propriedades}
    assert set(el.VIGA_PECA) <= chaves
    e.tipo_estrutura = pm.MOLDADA_NO_LOCAL
    assert not set(el.VIGA_PECA) & {x.chave for x in jel.descricao_viga(e).propriedades}
    ocultos = jel.AtributosViga(v).ocultos_para
    assert ocultos({"secao_peca": "I"}) == {"peca_lado"}
    assert "peca_alma" in ocultos({"secao_peca": "Retangular"}) and "dente_fim_c" not in ocultos({"secao_peca": "Retangular"})
    assert ocultos({"secao_peca": "I", "moldada_no_local": True}) == set(el.VIGA_PECA)


def test_painel_aplica_e_a_figura_acompanha(qtbot):
    from estructo_ui.inspector import Inspector
    from estructo_ui.janelas import elementos as jel
    _p, e, v = viga(b=0.40, h=0.80)
    i = Inspector()
    qtbot.addWidget(i)
    i.mostrar(jel.descricao_viga(e), [jel.AtributosViga(v)], "V1")
    assert "peca_alma" in i.ocultos and len(i.figura._secao_da_viga(40.0, 80.0)) == 4
    i.campos["secao_peca"].definir_valor("I")
    i._reavaliar_ocultos()
    i._atualizar_figura()
    assert "peca_alma" not in i.ocultos and len(i.figura._secao_da_viga(40.0, 80.0)) == 12
    assert i.alteracoes() == {"secao_peca": "I"}

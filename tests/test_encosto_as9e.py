"""AS.9e: longarina por fora do pilar (D-3585).

Oráculos à mão, no galpão de `test_macros_metalicas_met20d`: pilares HP 250 × 62,0 (256 mm na direção X, 246 mm na Y), longarinas Ue de 200 mm e
montante W 200 × 35,9 (201 mm). Na lateral x = 0, a face do pilar está em −0,128 m; no oitão y = 0, em −0,123 m."""
import copy
import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import elementos as el
from estructo.modelo import fechamentos as fc
from estructo.modelo import posicao_perfis as pp
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from tests.test_aberturas_met20h import JANELA, PORTAO
from tests.test_macros_metalicas_met20d import H, VAO, _das, _galpao, _por
from tests.test_macros_metalicas_met20e import LATERAL, OITAO, _com_tercas

FACE_X, FACE_Y = 0.128, 0.123


def _eixos(e, c) -> dict:
    """Chave → as duas pontas do perfil montado."""
    return {k: bm.eixo_montado(b) for k, b in _das(e, c).items()}


def test_longarina_encosta_na_face_e_vai_ate_a_ponta_do_pilar():
    """Eixo a 0,128 + 0,100 da linha. No canto a longarina passa até a face do pilar, 0,123 m; no pilar do meio, não. A linha do cálculo fica."""
    _p, e = _galpao()
    f = _por(e, cj.FECHAMENTO, **LATERAL)
    barras, eixos = _das(e, f), _eixos(e, f)
    for k, (p, q) in eixos.items():
        if barras[k].funcao == bm.LONGARINA:
            assert (p[0], q[0]) == pytest.approx((-0.228, -0.228)) and barras[k].inicio[0] == barras[k].fim[0] == 0.0
    assert [eixos["L1.1"][0][1], eixos["L1.1"][1][1]] == pytest.approx([-FACE_Y, 5.0])
    assert [eixos["L1.3"][0][1], eixos["L1.3"][1][1]] == pytest.approx([10.0, 15.0 + FACE_Y])
    correntes = [k for k, b in barras.items() if b.funcao == bm.CORRENTE]
    assert correntes and all(p[0] == pytest.approx(-0.228) for k in correntes for p in eixos[k])


def test_montante_alinha_a_face_de_fora_com_a_do_pilar():
    """Montante de 201 mm no oitão: eixo em −(0,123 − 0,1005) = −0,0225 m, e a longarina passa por fora dele."""
    _p, e, *_ = _com_tercas()
    f = _por(e, cj.FECHAMENTO, **OITAO)
    barras, eixos = _das(e, f), _eixos(e, f)
    montante = next(k for k, b in barras.items() if b.funcao == bm.MONTANTE)
    assert [p[1] for p in eixos[montante]] == pytest.approx([-0.0225] * 2)
    assert {round(p[1], 6) for k, b in barras.items() if b.funcao == bm.LONGARINA for p in eixos[k]} == {-0.223}


def test_as_paredes_opostas_vao_cada_uma_para_o_seu_lado():
    _p, e = _galpao()
    f = _por(e, cj.FECHAMENTO, **LATERAL, quantidade=2, afastamento=12.0)
    x = {k.split("|")[0]: round(p[0], 6) for k, (p, _q) in _eixos(e, f).items() if "|L" in k}
    assert x == {"1": -0.228, "2": 12.228}


def test_verga_peitoril_e_ombreiras_acompanham():
    """Verga e peitoril encostam no pilar como a longarina; a ombreira entre longarinas fica no eixo delas; a do pé ao alto, como o montante."""
    _p, e = _galpao()
    _por(e, cj.FECHAMENTO, **LATERAL)
    janela, portao = _por(e, cj.ABERTURA, **JANELA), _por(e, cj.ABERTURA, **PORTAO, ombreiras=cj.INTEIRAS)
    for k, (p, q) in _eixos(e, janela).items():
        assert (p[0], q[0]) == pytest.approx((-0.228, -0.228)), k
    assert _eixos(e, portao)["V"][0][0] == pytest.approx(-0.228)
    f = next(c for c in e.conjuntos_metalicos if c.tipo == cj.FECHAMENTO)
    barras = _das(e, f)
    inteiras = [b for k, b in barras.items() if k.startswith("O")]
    from estructo.modelo.perfis_metalicos import perfil
    assert len(inteiras) == 2 and all(bm.eixo_montado(b)[0][0] == pytest.approx(-(FACE_X - perfil(b.perfil).h / 2000)) for b in inteiras)


def test_telha_segue_a_longarina_e_fecha_o_canto():
    """Telha da lateral em x = −0,328. No canto com o oitão, vai até a face das longarinas dele, y = −0,323; no outro, sem parede, até 0,10 m além da
    face do pilar. A chapa não atravessa o pilar."""
    _p, e, *_ = _com_tercas()
    a, b = _por(e, cj.FECHAMENTO, **LATERAL), _por(e, cj.FECHAMENTO, **OITAO)
    lateral, oitao = (_por(e, cj.REVESTIR, base=list(x.barras.values())[:1]) for x in (a, b))
    f, g = (fc.paginar(e, x).faces[0] for x in (lateral, oitao))
    assert f.no_espaco(0.0, 1.0, 0.0)[0] == pytest.approx(-0.328) and g.no_espaco(0.0, 1.0, 0.0)[1] == pytest.approx(-0.323)
    assert (f.regiao.bounds[0], f.regiao.bounds[2]) == pytest.approx((-0.323, 15.0 + FACE_Y + 0.10))
    assert (g.regiao.bounds[0], g.regiao.bounds[2]) == pytest.approx((-0.328, 12.0 + FACE_X + 0.10))
    canto = min((x for x in fc.paginar(e, lateral).pecas if x.tipo == "Cantos"), key=lambda x: min(q[1] for q in x.abas[0]))
    onda = fc.paginar(e, lateral).produto.alto(fc.paginar(e, lateral).variante) + 0.002
    assert min(q[1] for q in canto.abas[0]) == pytest.approx(-0.323 - onda) and min(q[0] for q in canto.abas[0]) == pytest.approx(-0.328 - onda)


def test_oitao_acompanha_a_inclinacao_ate_a_ponta():
    """Banzo superior a 6,50 m sobre o pilar, com 10 %: a telha do oitão, que vai 0,328 m além, termina a 6,50 − 0,0328 + 0,10 m."""
    _p, e, *_ = _com_tercas()
    a, b = _por(e, cj.FECHAMENTO, **LATERAL), _por(e, cj.FECHAMENTO, **OITAO)
    assert a and max(x.fim[2] for x in e.barras_metalicas if x.funcao == "Banzo" and x.inicio[:2] == (0.0, 0.0)) >= 6.5
    face = fc.paginar(e, _por(e, cj.REVESTIR, base=list(b.barras.values())[:1])).faces[0]
    pontos = [q for q in face.regiao.exterior.coords if q[0] == pytest.approx(-0.328)]
    assert max(q[1] for q in pontos) == pytest.approx(6.50 - 0.0328 + 0.10)


def test_por_dentro_a_telha_fica_na_face_do_pilar():
    _p, e = _galpao()
    f = _por(e, cj.FECHAMENTO, **LATERAL)
    telha = _por(e, cj.REVESTIR, base=list(f.barras.values())[:1], lado=cj.POR_DENTRO)
    assert fc.paginar(e, telha).faces[0].no_espaco(0.0, 1.0, 0.0)[0] == pytest.approx(-FACE_X)


def test_telha_da_cobertura_passa_da_parede():
    """Terça do beiral a x₀ da linha: a telha anda (x₀ + 0,328)·√1,01 na inclinação de 10 %, mais 0,10 m. No oitão, 0,323 + 0,10 m."""
    _p, e, _t, tercas = _com_tercas()
    telha = _por(e, cj.COBRIR, base=list(tercas.barras.values())[:1])
    antes = [f.regiao.bounds for f in fc.paginar(e, telha).faces]
    _por(e, cj.FECHAMENTO, **LATERAL)
    _por(e, cj.FECHAMENTO, **OITAO)
    depois = [f.regiao.bounds for f in fc.paginar(e, telha).faces]
    x0 = min(b.inicio[0] for b in _das(e, tercas).values())
    esquerda = min(range(2), key=lambda k: fc.paginar(e, telha).faces[k].pontos[0][0])
    assert depois[esquerda] == pytest.approx((antes[esquerda][0] - 0.323, antes[esquerda][1] - (x0 + 0.328) * math.sqrt(1.01), *antes[esquerda][2:]))
    assert depois[1 - esquerda] == pytest.approx((antes[1 - esquerda][0] - 0.323, *antes[1 - esquerda][1:]))


def test_trocar_o_pilar_ou_a_longarina_encosta_de_novo_e_desfaz():
    """HP 310 × 79,0: b = 306 mm. Eixo da longarina em −(0,153 + 0,100) m."""
    p, e = _galpao()
    f = _por(e, cj.FECHAMENTO, **LATERAL)
    h = cm.Historico(p)
    pilar = next(x for x in e.pilares if (x.x, x.y) == (0.0, 5.0))
    antes = copy.deepcopy(e.barras_metalicas)
    lances = copy.deepcopy(pilar.lances)
    lances[0].perfil = "HP 310 × 79,0"
    el.sincronizar_perfil(lances[0])
    h.executar(cm.alterar(e, pilar.id, lances=lances))
    assert _eixos(e, f)["L1.1"][0][0] == pytest.approx(-0.253)
    longarina = _das(e, f)["L1.1"]
    h.executar(cm.alterar(e, longarina.id, perfil="Ue 150 × 60 × 20 × 2,00"))
    eixos = _eixos(e, f)
    assert eixos["L1.1"][0][0] == pytest.approx(-(0.153 + 0.075)) and eixos["L1.2"][0][0] == pytest.approx(-0.253)
    h.desfazer()
    h.desfazer()
    assert [replace(b, revisao=0) for b in e.barras_metalicas] == [replace(b, revisao=0) for b in antes]


def test_comando_recusado_devolve_a_posicao(monkeypatch):
    p, e = _galpao()
    _por(e, cj.FECHAMENTO, **LATERAL)
    antes = copy.deepcopy(e.barras_metalicas)
    lances = copy.deepcopy(e.pilares[0].lances)
    lances[0].perfil = "HP 310 × 79,0"
    el.sincronizar_perfil(lances[0])
    dif, h = cm.alterar(e, e.pilares[0].id, lances=lances), cm.Historico(p)
    erros, chamadas = cm._erros, []

    def quebra(*a):
        chamadas.append(1)
        if len(chamadas) > 1:
            raise ValueError("quebrou")
        return erros(*a)
    monkeypatch.setattr(cm, "_erros", quebra)
    with pytest.raises(cm.ComandoRecusado):
        h.executar(dif)
    assert len(chamadas) == 2 and e.barras_metalicas == antes


def test_parede_gravada_antes_fica_no_eixo_e_volta_ao_eixo_limpa():
    p, e = _galpao()
    f = _por(e, cj.FECHAMENTO, **LATERAL, encosto=cj.NO_EIXO)
    del f.parametros["encosto"]                              # como a macro gravada antes da AS.9e
    lido = de_dicionario(para_dicionario(p)).edificios[0]
    macro = next(c for c in lido.conjuntos_metalicos if c.tipo == cj.FECHAMENTO)
    assert macro.parametros["encosto"] == cj.NO_EIXO and all(bm.posicao_de(b) == () for b in lido.barras_metalicas)
    cm.aplicar(lido, cj.lancar(lido, replace(macro, parametros={**macro.parametros, "encosto": cj.POR_FORA_DO_PILAR})))
    assert all(bm.posicao_de(b) for b in lido.barras_metalicas)
    macro = next(c for c in lido.conjuntos_metalicos if c.tipo == cj.FECHAMENTO)
    cm.aplicar(lido, cj.lancar(lido, replace(macro, parametros={**macro.parametros, "encosto": cj.NO_EIXO})))
    assert all(bm.posicao_de(b) == () for b in lido.barras_metalicas)


def test_a_macro_manda_na_posicao():
    _p, e = _galpao()
    f = _por(e, cj.FECHAMENTO, **LATERAL)
    with pytest.raises(cm.ComandoRecusado, match="macro"):
        pp.posicionar(e, [f.barras["L1.1"]], altura=0.1)


def test_pilares_lancados_como_barras():
    """«Pilar» de prumo HP 250 × 62,0: a seção tem a largura em X e a altura em Y, como a do pilar da planta."""
    _p, e = _galpao()
    for q in e.pilares:
        e.barras_metalicas.append(bm.BarraMetalica(f"C{q.nome}", inicio=(q.x, q.y, 0.0), fim=(q.x, q.y, 6.0), perfil="HP 250 × 62,0", funcao=bm.PILAR))
    e.pilares.clear()
    f = _por(e, cj.FECHAMENTO, **LATERAL)
    assert _eixos(e, f)["L1.1"][0][:2] == pytest.approx((-0.228, -FACE_Y))


def test_o_peso_da_parede_chega_ao_pilar_com_a_excentricidade():
    """As forças nas bases são as mesmas; o momento do conjunto em volta de y muda de W × 0,228 m,
    com W = 0,06 kN/m² × 15 × 6 = 5,4 kN de telha no caso permanente."""
    def bases(encosto):
        p, e = _galpao()
        _por(e, cj.FECHAMENTO, **LATERAL, linhas=0, encosto=encosto)
        s, resultados = pdm.portico_resolvido(p, e)[:2]
        nos = {n.id: n for n in s.nos}
        total, momento = np.zeros(3), 0.0
        for no, r in resultados["Permanente"].reacoes.items():
            total += r[:3]
            momento += r[4] - nos[no].x * r[2]
        return total, momento, [d.mensagem for d in s.diagnosticos if "por fora dos pilares" in d.mensagem]
    total, m0, sem = bases(cj.NO_EIXO)
    fora, m1, com = bases(cj.POR_FORA_DO_PILAR)
    assert np.allclose(fora, total, atol=1e-6) and abs(m1 - m0) == pytest.approx(5.4 * 0.228)
    assert not sem and len(com) == 1 and "23 cm" in com[0]


# --- achados da revisão ---------------------------------------------------------------------------------------------
def _x(e, c, funcao=bm.LONGARINA) -> set:
    return {round(p[0], 4) for k, b in _das(e, c).items() if b.funcao == funcao for p in bm.eixo_montado(b)}


def test_o_edificio_que_cresce_nao_vira_a_parede():
    """Parede em x = 12 com o lado de fora em +x. Copiados os pilares 20 m para lá, ela fica; a cópia da parede vai para o lado de fora da cópia."""
    p, e = _galpao()
    f = _por(e, cj.FECHAMENTO, **{**LATERAL, "pontos": [(VAO, *q[1:]) for q in LATERAL["pontos"]]})
    h = cm.Historico(p)
    h.executar(cm.copiar(e, [*(q.id for q in e.pilares), *(v.id for v in e.pavimentos[1].vigas)], 20.0, 0.0))
    assert _x(e, f) == {12.228}
    macro = next(c for c in e.conjuntos_metalicos if c.id == f.id)
    h.executar(cj.lancar(e, replace(macro, parametros={**macro.parametros, "espacamento": 1.5})))
    assert _x(e, next(c for c in e.conjuntos_metalicos if c.id == f.id)) == {12.228}


@pytest.mark.parametrize("copia", [False, True])
def test_copiar_ou_espelhar_o_galpao_leva_o_lado(copia):
    p, e = _galpao()
    f = _por(e, cj.FECHAMENTO, **LATERAL)
    ids = [*(q.id for q in e.pilares), *(v.id for v in e.pavimentos[1].vigas), f.id, *f.barras.values()]
    h = cm.Historico(p)
    h.executar(cm.copiar(e, ids, 30.0, 0.0) if copia else cm.espelhar(e, ids, (-10.0, 0.0), (-10.0, 1.0)))
    nova = next(c for c in e.conjuntos_metalicos if c.id != f.id)
    assert _x(e, f) == {-0.228} and _x(e, nova) == ({29.772} if copia else {-19.772})


def test_planta_em_l_e_a_troca_de_lado():
    """Perna de 5 m de largura: atrás da parede x = 5 só há os pilares de x = 0, embora o centro de todos esteja para lá dela."""
    _p, e = _galpao()
    modelo, e.pilares = e.pilares[0], []
    e.pavimentos[1].vigas.clear()
    for x, y in [(x, y) for x in range(0, 31, 5) for y in (0, 5)] + [(x, y) for x in (0, 5) for y in range(10, 31, 5)]:
        q = copy.deepcopy(modelo)
        q.id, q.nome, q.x, q.y = f"L{x}-{y}", f"L{x}-{y}", float(x), float(y)
        e.pilares.append(q)
    e.pilares = [q for q in e.pilares if q.y != 5.0 or q.x <= 5.0]
    f = _por(e, cj.FECHAMENTO, [(5.0, 10.0, 0.0), (5.0, 30.0, 0.0), (5.0, 30.0, H), (5.0, 10.0, H)], u=(0.0, 1.0, 0.0), normal=(1.0, 0.0, 0.0))
    assert _x(e, f) == {5.228}
    cm.aplicar(e, cj.lancar(e, replace(f, parametros={**f.parametros, "inverter": True})))
    assert _x(e, next(c for c in e.conjuntos_metalicos if c.id == f.id)) == {4.772}


def test_janela_em_paredes_uma_em_cima_da_outra():
    """HP 310 (306 mm) embaixo e W 200 × 35,9 (165 mm) em cima: a verga da janela de cima fica com as longarinas de cima, a 0,0825 + 0,100 m."""
    _p, e = _galpao()
    alto = e.pavimentos[1]
    meio = copy.deepcopy(alto)
    meio.id, meio.nome, meio.cota, meio.vigas = "meio", "Meio", 3.0, []
    e.pavimentos.insert(1, meio)
    for q in e.pilares:
        q.lances = [el.LancePilar(meio.id, perfil="HP 310 × 79,0"), el.LancePilar(alto.id, perfil="W 200 × 35,9")]
        for lance in q.lances:
            el.sincronizar_perfil(lance)
    meio.vigas = [el.Viga(nome=f"VM{k}", pontos=[(k * VAO, j * 5.0) for j in range(4)], perfil="W 200 × 15,0", apoios=[q.id for q in e.pilares[k::2]])
                  for k in (0, 1)]

    def parede(z0, z1):
        return _por(e, cj.FECHAMENTO, [(0.0, 0.0, z0), (0.0, 15.0, z0), (0.0, 15.0, z1), (0.0, 0.0, z1)], u=(0.0, 1.0, 0.0), normal=(1.0, 0.0, 0.0),
                    oitao=False, primeira=0.6, espacamento=1.0, topo=True)
    baixo, cima = parede(0.0, 3.0), parede(3.0, 6.0)
    janela = _por(e, cj.ABERTURA, [(0.0, 1.5, 3.9), (0.0, 3.5, 3.9), (0.0, 3.5, 4.7), (0.0, 1.5, 4.7)], u=(0.0, 1.0, 0.0), normal=(1.0, 0.0, 0.0))
    assert _x(e, baixo) == {-0.253} and _x(e, cima) == {-0.1825} == _x(e, janela)

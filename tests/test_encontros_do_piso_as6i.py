"""AS.6i (D-4430 a D-4432): os encontros que faltavam no piso metálico. As contas de referência estão feitas à mão em cada teste."""
from __future__ import annotations

import copy
import math

import pytest

from estructo.aco import conferencia_modelo as cf
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import macros_piso as mp
from tests.test_abertura_poligonal_as6e import _com, _de_cima
from tests.test_encontros_antigos_do_piso_as6h import XADREZ, _atual, _encontros, _ret, _verticais, _vigas_em_trechos
from tests.test_macros_metalicas_met20d import _por
from tests.test_piso_metalico_as6 import CANTOS, COTA, PERFIL, _mezanino

U = "U 200 × 50 × 3,00"


# --- D-4431: a chave do parafuso do montante na mesa de 50 mm ----------------------------------------------------------------------------
@pytest.mark.parametrize("lado", ["À esquerda", "À direita"])
@pytest.mark.parametrize("d, afasta", [('1/2"', 0.0), ('5/8"', 2.0)])
def test_o_parafuso_do_montante_no_u_de_50(d, afasta, lado):
    """Montante TQ 50 no meio da mesa e o rodapé na face dele, a 25 mm do meio. A chave pede 1,5 · 12,7 + 3 = 22,05 mm no parafuso de 1/2", que cabe, e
    1,5 · 15,9 + 3 = 26,85 mm no de 5/8": faltam 1,85 mm, e o parafuso sai 2 mm do meio, para longe do rodapé."""
    e = _vigas_em_trechos(U, U)
    c = _por(e, cj.PISO, CANTOS)
    g = _atual(e, _por(e, cj.GUARDA_CORPO, base=[c.id], onde=cj.SO_BORDAS, diametro=d, lado=lado))
    ids = set(g.barras.values())
    postes = [b.inicio for b in e.barras_metalicas if b.id in ids and abs(b.fim[2] - b.inicio[2]) > 0.5]
    dele = set(g.criadas.values())
    furos = [q for x in e.parafusos_metalicos if x.id in dele and abs(x.direcao[2]) > 0.5 for q in x.lugares]
    # na borda de y = 0, longe dos cantos, o afastamento é o de y
    y0 = min(p[1] for p in postes)
    na_borda = [q for q in furos if abs(q[1] - y0) < 0.012 and 0.6 < q[0] < 5.4]
    assert len(na_borda) >= 4
    assert {round(1000 * abs(q[1] - y0), 3) for q in na_borda} == {afasta}
    na_viga = {b.id for b in e.barras_metalicas if b.nome.startswith(("BB", "M"))}
    assert _encontros(e, c, g, mais=na_viga) == []


def test_a_dobra_do_perfil_nao_e_borda_do_furo():
    """U 200 × 50 × 3 dobrado e parafuso de 5/8", que pede 22 mm do centro do furo à borda (NBR 8800, 6.3.11). A 23 mm da face de fora da alma a chapa segue pela dobra,
    sem borda, e do outro lado sobram 50 − 23 = 27 mm. A 27 mm da alma sobram 23 mm, que bastam; a 29 mm, 21 mm, e a borda livre é acusada."""
    from estructo.modelo.pecas_soldadas import ChapaMetalica, ParafusosMetalicos

    def casos(da_alma: float) -> list:
        e = _mezanino()[1]
        b = bm.BarraMetalica("VU", inicio=(0.0, 6.0, COTA - 0.1), fim=(3.0, 6.0, COTA - 0.1), perfil=U, funcao="Barra")
        e.barras_metalicas.append(b)
        y = 6.0 - 0.025 + da_alma / 1000                             # a face de fora da alma está 25 mm atrás do eixo
        ch = ChapaMetalica("CH", origem=(1.5, y, COTA + 0.003), u=(1.0, 0.0, 0.0), v=(0.0, 1.0, 0.0), contorno=[(-60.0, -60.0), (60.0, -60.0), (60.0, 60.0), (-60.0, 60.0)], espessura=6.0)
        p = ParafusosMetalicos("PB", lugares=[(1.5, y, COTA)], direcao=(0.0, 0.0, -1.0), diametro='5/8"', pecas=[ch.id, b.id])
        e.chapas_metalicas.append(ch)
        e.parafusos_metalicos.append(p)
        return [x.texto for x in cf.conferir(e) if x.tipo == cf.BORDA]
    assert casos(23.0) == casos(27.0) == []
    assert len(casos(29.0)) == 1


@pytest.mark.parametrize("nome, tf", [("W 310 × 97,0", 15.4), (U, 3.0)])
@pytest.mark.parametrize("dist, acusa", [(18.0, True), (24.0, False)])
def test_a_ponta_cortada_em_angulo_continua_sendo_borda(nome, tf, dist, acusa):
    """Ponta cortada a 45° no plano vertical e parafuso de 5/8" na mesa, a `dist` mm do corte na meia espessura: 18 mm faltam para os 22 mm e 24 bastam. A face mais comprida
    da mesa passa do corte tf/2 (7,7 mm no W 310 × 97,0), e esse pedaço não conta."""
    from estructo.modelo.pecas_soldadas import ChapaMetalica, ParafusosMetalicos
    from estructo.modelo.perfis_metalicos import perfil
    e, h = _mezanino()[1], perfil(nome).h / 1000
    b = bm.BarraMetalica("VU", inicio=(0.0, 6.0, COTA - h / 2), fim=(3.0, 6.0, COTA - h / 2), perfil=nome, funcao="Barra")
    vizinha = bm.BarraMetalica("VV", inicio=(0.0, 9.0, COTA - h / 2), fim=(3.0, 9.0, COTA - h / 2), perfil=nome, funcao="Barra")
    e.barras_metalicas += [b, vizinha]
    y = 6.0 + (0.08 if perfil(nome).forma == "I" else 0.0)
    zm = COTA - tf / 2000                                             # a meia espessura da mesa
    x, n = 1.5, (math.sqrt(0.5), 0.0, math.sqrt(0.5))
    corte = x + dist / 1000                                          # em x, nessa cota; o plano passa por (corte, zm)
    no_eixo = (corte + (zm - (COTA - h / 2)), 6.0, COTA - h / 2)
    e.ligacoes_metalicas.append(lm.LigacaoMetalica(tipo=lm.SIMPLES, pecas=[b.id, vizinha.id], cortes=[(b.id, no_eixo, (3.2, 6.0, COTA - h / 2), n)]))
    ch = ChapaMetalica("CH", origem=(x, y, COTA + 0.003), u=(1.0, 0.0, 0.0), v=(0.0, 1.0, 0.0), contorno=[(-60.0, -60.0), (60.0, -60.0), (60.0, 60.0), (-60.0, 60.0)],
                       espessura=6.0)
    e.chapas_metalicas.append(ch)
    e.parafusos_metalicos.append(ParafusosMetalicos("PB", lugares=[(x, y, COTA)], direcao=(0.0, 0.0, -1.0), diametro='5/8"', pecas=[ch.id, b.id]))
    assert [q.texto for q in cf.conferir(e) if q.tipo == cf.BORDA] == (["furo a 18 mm da borda; mínimo 22 mm"] if acusa else [])


def test_a_peca_que_nao_fecha_nao_para_a_conferencia(monkeypatch):
    """Uma peça da grade de pescoço muito fino não vira sólido. A conferência segue sem ela e diz o mesmo das outras."""
    e = _mezanino()[1]
    c = _atual(e, _com(e, _por(e, cj.PISO, CANTOS), _ret(1.8, 1.1, 2.5, 2.0)))
    aberta, real = c.criadas["PL2.1"], cf._Conferencia._corpos  # noqa: SLF001
    monkeypatch.setattr(cf._Conferencia, "_corpos", lambda s: [x for x in real(s) if x.id != aberta])  # noqa: SLF001
    assert _encontros(e, c) == []


# --- D-4432: a viga lançada depois do piso -----------------------------------------------------------------------------------------------
def _viga(nome, a, b):
    return bm.BarraMetalica(nome, inicio=(*a, COTA - 0.10), fim=(*b, COTA - 0.10), perfil=PERFIL, funcao="Barra")


def _criar(e, *novas):
    n = len(e.barras_metalicas)
    dif = lm.ajustar_ligacoes(e, cm.Diferenca("Criar", e.id, tuple(cm.Entrada(b.id, "BarraMetalica", "", n + k, b) for k, b in enumerate(novas)), (), ()))
    cm.aplicar(e, dif)
    return dif


def _nervuras(e, c):
    """[(x0, y0, x1, y1)] das nervuras de barra chata em planta."""
    por_id = {x.id: x for x in e.chapas_metalicas}
    return sorted(tuple(round(float(t), 5) for t in _de_cima(por_id[i]).bounds) for k, i in _atual(e, c).criadas.items()
                  if i in por_id and abs(por_id[i].normal[2]) < 0.1 and min(por_id[i].ponto(*q)[2] for q in por_id[i].contorno) < COTA - 0.03)


def _tudo(e):
    return sorted(repr((tuple(x.origem), x.contorno)) for x in e.chapas_metalicas) + sorted(repr(x.lugares) for x in e.parafusos_metalicos)


def test_a_viga_atravessada_lancada_depois_corta_as_nervuras():
    """Vigas em x = 0, 3 e 6 m e chapa xadrez com nervuras de uma à outra. A viga nova, em x = 1,5 m com 4,3 mm de alma e 100 mm de mesa, atravessa as do primeiro vão: nenhuma
    passa pela mesa, de 1,45 a 1,55 m, e as do outro vão ficam como estavam. Desfazer volta tudo de uma vez."""
    e = _mezanino((0.0, 3.0, 6.0))[1]
    c = _por(e, cj.PISO, CANTOS, **XADREZ)
    antes, tudo = _nervuras(e, c), _tudo(e)
    assert any(x0 < 1.45 and x1 > 1.55 for x0, _y0, x1, _y1 in antes)
    b = _viga("VS", (1.5, 0.0), (1.5, 4.0))
    dif = _criar(e, b)
    depois = _nervuras(e, c)
    assert not any(x0 < 1.55 - 1e-6 and x1 > 1.45 + 1e-6 for x0, _y0, x1, _y1 in depois)
    assert [q for q in depois if q[0] > 3.0] == [q for q in antes if q[0] > 3.0]
    assert _encontros(e, c, mais=[b.id]) == []
    cm.aplicar(e, dif.inversa())
    assert _tudo(e) == tudo


def test_a_ordem_do_piso_e_da_viga_nao_muda_as_nervuras():
    feitos = []
    for quando in ("antes", "depois"):
        e = _mezanino((0.0, 3.0, 6.0))[1]
        if quando == "antes":
            _criar(e, _viga("VS", (1.5, 0.0), (1.5, 4.0)))
        c = _por(e, cj.PISO, CANTOS, **XADREZ)
        if quando == "depois":
            _criar(e, _viga("VS", (1.5, 0.0), (1.5, 4.0)))
        feitos.append((_nervuras(e, c), _tudo(e)))
    assert feitos[0] == feitos[1]


@pytest.mark.parametrize("como", ["apagar", "baixar", "afastar"])
def test_a_viga_que_sai_do_lugar_devolve_as_nervuras(como):
    """Com a viga de x = 1,5 m as nervuras do primeiro vão são duas, uma de cada lado dela. Sem ela, ou com ela 0,9 m mais baixa ou fora do piso, voltam a ir de uma viga à outra."""
    e = _mezanino((0.0, 3.0, 6.0))[1]
    c = _por(e, cj.PISO, CANTOS, **XADREZ)
    antes = _tudo(e)
    b = _viga("VS", (1.5, 0.0), (1.5, 4.0))
    _criar(e, b)
    com, k = _tudo(e), len(e.barras_metalicas) - 1
    while e.barras_metalicas[k].id != b.id:
        k -= 1
    if como == "apagar":
        dif = cm.Diferenca("Apagar", e.id, (), (), (cm.Entrada(b.id, "BarraMetalica", "", k, b),))
    else:
        n, (dy, dz) = copy.deepcopy(b), ((0.0, -0.9) if como == "baixar" else (8.0, 0.0))
        n.inicio, n.fim = ((x, y + dy, z + dz) for x, y, z in (n.inicio, n.fim))
        dif = cm.Diferenca("Mover", e.id, (), (cm.Entrada(b.id, "BarraMetalica", "", k, antes=copy.deepcopy(b), depois=n),), ())
    dif = lm.ajustar_ligacoes(e, dif)
    cm.aplicar(e, dif)
    assert _tudo(e) == antes and _encontros(e, c) == []
    cm.aplicar(e, dif.inversa())
    assert _tudo(e) == com


def test_o_apoio_de_mesa_mais_estreita_refaz_o_piso():
    """O apoio de x = 3 m passa do W 310 × 97,0, de mesa de 305 mm, para o W 200 × 15,0, de 100: as nervuras paravam a 152,5 + 10 = 162,5 mm do eixo e passam a parar a 60 mm."""
    e = _mezanino((0.0, 3.0, 6.0))[1]
    for v in e.pavimentos[1].vigas:
        v.perfil, v.h = "W 310 × 97,0", 0.308
    c = _por(e, cj.PISO, CANTOS, **XADREZ)
    ponta = lambda: max(x1 for _x0, _y0, x1, _y1 in _nervuras(e, c) if x1 < 3.0)
    assert ponta() == pytest.approx(3.0 - 0.1625, abs=1e-4)
    v = next(q for q in e.pavimentos[1].vigas if abs(q.pontos[0][0] - 3.0) < 1e-6)
    n = copy.deepcopy(v)
    n.perfil, n.h = PERFIL, 0.200
    k = e.pavimentos[1].vigas.index(v)
    cm.aplicar(e, lm.ajustar_ligacoes(e, cm.Diferenca("Trocar", e.id, (), (cm.Entrada(v.id, "Viga", e.pavimentos[1].id, k, antes=copy.deepcopy(v), depois=n),), ())))
    assert ponta() == pytest.approx(3.0 - 0.060, abs=1e-4)


@pytest.mark.parametrize("nome, longe", [(U, 30.0), ("TQ 90 × 3,75", 40.0), ("W 200 × 15,0", 15.0)])
def test_o_parafuso_sai_de_cima_da_viga_nova(nome, longe):
    """Parafuso de 1/2": a chave pede 22,05 mm. Do eixo do U de mesa de 50 ao parafuso, 25 + 22,05 = 47,05 mm; do TQ 90, 45 + 22,05 = 67,05; da alma de 4,3 mm do W 200 × 15,0,
    2,15 + 22,05 = 24,2. A viga entra a `longe` mm do eixo de um parafuso, menos que isso, e ele sai dali."""
    from estructo.modelo.perfis_metalicos import perfil
    pede = {"I": perfil(nome).tw / 2}.get(perfil(nome).forma, perfil(nome).b / 2) + 22.05
    e = _mezanino((0.0, 3.0, 6.0))[1]
    c = _por(e, cj.PISO, CANTOS, diametro='1/2"')
    alvo = min((q for q in _verticais(e, c) if q[0] < 0.1), key=lambda q: abs(q[1] - 2.0))
    y, z = alvo[1] + longe / 1000, COTA - perfil(nome).h / 2000
    b = bm.BarraMetalica("VS", inicio=(0.0, y, z), fim=(3.0, y, z), perfil=nome, funcao="Barra")
    _criar(e, b)
    assert min(abs(q[1] - y) for q in _verticais(e, c) if q[0] < 0.1) * 1000 >= pede - 0.01
    # sem ligação, a mesa do I ainda entra na da viga de apoio e o parafuso cai na borda dela; quem recorta essa mesa é a ligação
    assert [x for x in _encontros(e, c, mais=[b.id]) if perfil(nome).forma != "I" or x[0] != cf.BORDA] == []


def test_viga_longe_do_piso_nao_o_refaz():
    e = _mezanino((0.0, 3.0, 6.0))[1]
    _por(e, cj.PISO, CANTOS, **XADREZ)
    dif = _criar(e, _viga("VS", (1.5, 4.3), (3.0, 4.3)))
    assert not dif.alterados and len(dif.criados) == 1


# --- D-4430: o requadro na viga de concreto ----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("d", ['1/2"', '3/4"'])
def test_a_travessa_longe_dos_chumbadores(d):
    """Viga de concreto de 200 mm, de face em x = 1,60 m. A travessa que corre ao lado dela não atravessa os chumbadores das placas das outras barras."""
    _p, e = _mezanino()
    for v in e.pavimentos[1].vigas:
        v.perfil, v.b, v.h = "", 0.20, 0.50
    for x0 in (1.72, 1.80, 1.90):
        n = copy.deepcopy(e)
        c = _atual(n, _com(n, _por(n, cj.PISO, CANTOS, requadro=cj.SEMPRE, parafuso_requadro=d), _ret(x0, 1.1, 2.4, 2.0)))
        assert any(b.funcao == bm.REQUADRO for b in n.barras_metalicas)
        ids = {*c.criadas.values(), *c.barras.values()}
        assert [(x.tipo, x.texto) for x in cf.conferir(n) if x.tipo in (cf.CHOQUE, cf.CHAVE, cf.BORDA) and ids & set(x.pecas)] == []


def test_a_borda_perto_da_viga_de_concreto_diz_a_que_distancia_ficar():
    """Mesa de 100 mm do W 150 × 13,0 e os 82,7 mm de baixo: a borda precisa de 182,7 mm da face, que está em x = 1,60 m. Em 1,78 m a travessa não cabe; em 1,785 m cabe."""
    for x0, cabe in ((1.78, False), (1.785, True)):
        _p, e = _mezanino()
        for v in e.pavimentos[1].vigas:
            v.perfil, v.b, v.h = "", 0.20, 0.50
        c = _atual(e, _com(e, _por(e, cj.PISO, CANTOS, requadro=cj.SEMPRE), _ret(x0, 1.1, 2.4, 2.0)))
        eixos = {round(b.inicio[0], 3) for b in e.barras_metalicas if b.id in c.barras.values() and abs(b.inicio[0] - b.fim[0]) < 1e-6}
        assert eixos == ({1.735, 2.45} if cabe else {2.45})
        avisos = " ".join(mp.piso(c, cj.conferir(c.tipo, c.parametros), e).avisos)
        assert ("183 mm da face dela" in avisos) != cabe


def test_sem_chumbador_do_requadro_vale_a_distancia_de_sempre():
    """As laterais são vigas do pavimento, em y = 1,05 e 2,05 m, que já existem: o requadro só tem a travessa, sem placa na viga de concreto, e ela entra."""
    _p, e = _mezanino()
    v = min(e.pavimentos[1].vigas, key=lambda q: abs(q.pontos[0][0] - 1.5))
    v.perfil, v.b, v.h = "", 0.20, 0.50
    e.barras_metalicas += [_viga(f"VL{k}", (1.5, y), (3.0, y)) for k, y in enumerate((1.05, 2.05))]
    c = _atual(e, _com(e, _por(e, cj.PISO, CANTOS, requadro=cj.SEMPRE), _ret(1.72, 1.1, 2.4, 2.0)))
    assert "A1T1" in c.barras and not any("da face dela" in t for t in mp.piso(c, cj.conferir(c.tipo, c.parametros), e).avisos)


@pytest.mark.parametrize("d, t, livre", [('1/2"', 8.0, 82.7), ('3/4"', 6.35, 109.1)])
def test_a_distancia_da_travessa_aos_chumbadores(d, t, livre):
    """Do concreto à ponta do chumbador: chapa, arruela de 9,5 mm, três diâmetros de porca e contraporca e 10 mm de folga, de 10 em 10 mm; e mais um diâmetro para a chave
    entrar. Com 1/2" na chapa de 8 mm, 8 + 9,5 + 38,1 + 10 = 65,6, que dá 70, e 12,7: 82,7 mm. Com 3/4" (19,1 mm) na de 6,35, 83,15, que dá 90, e 19,1: 109,1 mm."""
    from estructo.modelo import requadro_piso as rq
    assert 1000 * rq.livre_do_chumbador({"parafuso_requadro": d, "t_requadro": t}) == pytest.approx(livre, abs=0.06)


# --- o tempo de refazer ------------------------------------------------------------------------------------------------------------------
def test_as_arestas_de_uma_vez_dao_o_mesmo_que_uma_a_uma():
    """Aresta que sobe de 0 a 1 m, com a espessura de 0,2 a 0,5 m: x = 2 · 0,2 = 0,4 e 2 · 0,5 = 1,0. A deitada fica inteira dentro da espessura e some fora dela."""
    import numpy as np
    a = np.array([(0.0, 0.0, 0.0), (0.0, 0.0, 0.3), (0.0, 0.0, 0.8), (0.0, 0.0, 0.6)])
    b = np.array([(2.0, 0.0, 1.0), (1.0, 0.0, 0.3), (1.0, 0.0, 0.8), (1.0, 0.0, 0.9)])
    feito = mp._das_arestas(a, b, 0.2, 0.5)  # noqa: SLF001
    assert feito == pytest.approx(np.array([(0.4, 0.0, 0.2), (1.0, 0.0, 0.5), (0.0, 0.0, 0.3), (1.0, 0.0, 0.3)]))


def test_o_requadro_le_os_perfis_uma_vez_so(monkeypatch):
    """Com quatro aberturas o requadro tem dezenas de ligações; os perfis delas são lidos numa vez só, e não uma vez por ligação. Refazer o piso o gera mais de uma vez
    (a D-4242 compara com o de antes), e a conta é por geração."""
    from estructo.geometria import pecas_de_aco
    from estructo.modelo import requadro_piso as rq
    e = _mezanino()[1]
    c = _por(e, cj.PISO, CANTOS, requadro=cj.SEMPRE)
    leituras, geracoes, ler, criar = [], [], pecas_de_aco.prismas, rq.criar
    monkeypatch.setattr(pecas_de_aco, "prismas", lambda *a, **k: (leituras.append(1) if k.get("inteiras") else None, ler(*a, **k))[1])
    monkeypatch.setattr(rq, "criar", lambda s, *a: (geracoes.append(len(s.requadro)) if s.requadro else None, criar(s, *a))[1])
    for n in (1, 4):
        leituras.clear(), geracoes.clear()
        _com(e, _atual(e, c), *[_ret(1.5 * k + 0.35, 1.1, 1.5 * k + 1.15, 2.0) for k in range(n)])
        assert geracoes and max(geracoes) >= 3 * n
        assert len(leituras) == len(geracoes)

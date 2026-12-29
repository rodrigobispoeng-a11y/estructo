"""AS.5: a escada metálica reta e o guarda-corpo. As contas de referência estão feitas à mão em cada teste."""
from __future__ import annotations

import copy
import math

import numpy as np
from types import SimpleNamespace

import pytest

from estructo.aco import fabricacao as fb
from estructo.aco.conjuntos_soldados import sem_contato
from estructo.cargas import guarda_corpos as gcs
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import arquivo_provisorio as arq
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import elementos as el
from estructo.modelo import macros_escada as me
from estructo.modelo import macros_guarda_corpo as mg
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import validar
from tests.test_barras_no_portico_met20c2 import _snap
from tests.test_macros_metalicas_met20d import _das, _galpao, _por

VIGA = "W 310 × 38,7"                                    # h 310, b 165, tw 5,8, tf 9,7


def _com_viga(perfil: str = VIGA):
    """O galpão de um vão com a viga do topo em y = 0, na cota 6 m."""
    p, e = _galpao(2)
    e.pavimentos[-1].vigas.append(el.Viga(nome="V9", pontos=[(0.0, 0.0), (12.0, 0.0)], perfil=perfil, apoios=[e.pilares[0].id, e.pilares[1].id]))
    return p, e


def _escada(e, pe=(6.0, -8.0, 0.0), **v):
    return _por(e, cj.ESCADA, [pe, (6.0, 0.0, 6.0)], **v)


def _resolvida(e, c):
    return me.resolver(c, cj.conferir(c.tipo, c.parametros), e)


def _solta(**v):
    """Só a geometria, sem viga: 4,00 m em planta e 3,00 m de altura."""
    c = cj.ConjuntoMetalico("ES1", cj.ESCADA, [(0.0, 0.0, 0.0), (4.0, 0.0, 3.0)], (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), [], v)
    return me.resolver(c, cj.conferir(c.tipo, v), None)


def test_dezesseis_espelhos_em_tres_metros():
    # 3000/16 = 187,5; com o último degrau no nível do piso, 4000/16 = 250; 2 × 187,5 + 250 = 625
    s = _solta(ultimo=True, patamares=cj.SEM_PATAMAR)
    assert (s.n, len(s.degraus)) == (16, 16)
    assert (1000 * s.e, 1000 * s.p) == (pytest.approx(187.5), pytest.approx(250.0))
    assert 1000 * (2 * s.e + s.p) == pytest.approx(625.0)
    # sem ele há um piso a menos que espelhos: 17 espelhos de 176,5 e 16 pisos de 250 → 2e + p = 603; com 16, 4000/15 = 266,7 → 641,7
    s = _solta(patamares=cj.SEM_PATAMAR)
    assert len(s.degraus) == s.n - 1
    assert s.p == pytest.approx(4.0 / (s.n - 1)) and s.e == pytest.approx(3.0 / s.n)


def test_pelo_piso_o_pe_anda_e_o_topo_fica():
    s = _solta(medida=cj.PELO_PISO, piso=0.28, espelhos=17, patamares=cj.SEM_PATAMAR)
    # 16 pisos de 28 cm = 4,48 m: o pé sai de x = 0 para 4 − 4,48 = −0,48
    assert s.L == pytest.approx(4.48)
    assert s.O[0] == pytest.approx(-0.48)


def test_patamar_quebra_a_longarina_e_o_lance_nao_passa_do_limite():
    _p, e = _com_viga()
    c = _escada(e)
    s = _resolvida(e, c)
    assert len(s.lances) == 2 and sum(s.lances) == s.n and max(s.lances) * s.e <= 3.20 + 1e-9
    b = _das(e, c)
    assert {k for k in b if k[0] == "L"} == {"LE1", "LE2", "LE3", "LD1", "LD2", "LD3"}
    # a longarina passa pelo meio de cada degrau; no patamar vai em nível, meia frente abaixo do piso
    piso = s.lances[0] * s.e
    assert b["LE2"].inicio[2] == pytest.approx(piso - s.alt / 2) and b["LE2"].fim[2] == pytest.approx(piso - s.alt / 2)
    for g in s.degraus:
        if not g.patamar:
            assert s.eixo(g.x + (g.comprimento - s.bocel) / 2) == pytest.approx(g.z - s.alt / 2, abs=1e-6)
    # os trechos seguidos se tocam, e a escada tem a largura livre pedida entre as costas dos U
    assert b["LE1"].fim == pytest.approx(b["LE2"].inicio)
    from estructo.modelo.perfis_metalicos import perfil
    assert abs(b["LE1"].inicio[0] - b["LD1"].inicio[0]) == pytest.approx(1.0 + perfil(b["LE1"].perfil).b / 1000)


@pytest.mark.parametrize("escada, corpo", [
    ({}, {}),
    ({"degrau": cj.DE_GRADE, "ultimo": True}, {"fixacao": cj.COM_PLACA, "fechar": cj.BALAUSTRES}),
    ({"prender": cj.SOLDADO, "patamares": cj.SEM_PATAMAR, "longarina": VIGA}, {"fechar": cj.ABERTO, "rodape": 0.0}),
])
def test_tudo_encosta_e_todo_parafuso_aperta(escada, corpo):
    p, e = _com_viga()
    c = _escada(e, **escada)
    _por(e, cj.GUARDA_CORPO, base=[c.barras["LE1"], c.barras["LD1"]], **corpo)
    _por(e, cj.GUARDA_CORPO, base=[v.id for v in e.pavimentos[-1].vigas], **corpo)
    assert not [x for x in validar(p) if x.severidade == "erro"]
    assert sem_contato(e) == []
    with pa.lendo(e):
        for g in e.parafusos_metalicos:
            for q in pa.pegas(e, g):
                assert len(q.ids) >= (1 if g.chumbador else 2), g.nome
        assert [x.nome for x in e.chapas_metalicas if pa.furos_na_borda(e, x)] == []
    if escada.get("degrau"):                             # o parafuso não atravessa a grade nem o rodapé
        avisos = " ".join(fb.fabricacao(e).avisos)
        assert "fora do esquadro" not in avisos


def test_topo_na_viga_de_aco_e_na_de_concreto():
    _p, e = _com_viga()
    c = _escada(e)
    chapa = next(x for x in e.chapas_metalicas if x.nome.endswith("CTE"))
    ys = [chapa.ponto(*q)[1] for q in chapa.contorno]
    # soldada na alma da W 310 (5,8/2 = 2,9 mm do eixo); a longarina para a 10 mm da mesa (165/2 = 82,5 mm)
    assert max(ys) == pytest.approx(-0.0029, abs=2e-4)
    fim = pa.prismas(e, {c.barras["LE3"]})
    assert max(x.caixa[1][1] for x in fim) == pytest.approx(-0.0825 - 0.010, abs=2e-4)
    _p, e = _galpao(2)
    e.pavimentos[-1].vigas.append(el.Viga(nome="V9", pontos=[(0.0, 0.0), (12.0, 0.0)], b=0.20, h=0.50, apoios=[e.pilares[0].id, e.pilares[1].id]))
    _escada(e)
    grupo = next(g for g in e.parafusos_metalicos if g.nome.endswith("CCE"))
    assert grupo.chumbador and grupo.direcao == pytest.approx((0.0, 1.0, 0.0))


def test_peso_da_grade():
    # 25 × 5 / 30 × 100: portantes 25 · 5/30 = 4,167 mm; ligação 6 · 6/100 = 0,36 mm, menos o cruzamento 5/30 · 0,36 = 0,06 → 4,467 mm de aço
    t = ps.altura_da_grade("25 × 5 / 30 × 100")
    assert 7850 * t / 1000 * ps.cheio_da_grade("25 × 5 / 30 × 100") == pytest.approx(7850 * 0.004467, rel=0.02)


def _reacao(p, e, caso) -> float:
    from estructo.analitico.solver.snapshot import resolver_snapshot
    return sum(x[2] for x in resolver_snapshot(_snap(p, e), caso).reacoes.values())


def test_carga_dos_degraus_chega_ao_portico():
    p, e = _com_viga()
    antes = {k: _reacao(p, e, k) for k in ("Variável", "Permanente")}
    _escada(e, permanente=0.5, variavel=3.0)
    s = _resolvida(e, e.conjuntos_metalicos[-1])
    variavel, permanente = (_reacao(p, e, k) - antes[k] for k in ("Variável", "Permanente"))
    assert variavel == pytest.approx(3.0 * s.L * 1.0, rel=1e-3)           # a área em planta × 3,0
    chapas = [x for x in e.chapas_metalicas if x.nome.split(".")[1][:2] in ("DG", "PT")]
    aco = sum(ps.massa(e, ps.CHAPA, x) for x in chapas) * 77.0 / 7850.0
    assert permanente == pytest.approx(0.5 * s.L + aco, rel=2e-3)


def test_guarda_corpo_pesa_no_apoio_e_nao_entra_no_portico():
    p, e = _com_viga()
    viga = e.pavimentos[-1].vigas[-1]
    c = _por(e, cj.GUARDA_CORPO, base=[viga.id], fechar=cj.ABERTO, rodape=0.0, fixacao=cj.EM_CIMA)
    pesos = gcs.pesos(e)
    assert set(pesos) == {viga.id}
    # corrimão de 12 − 0,30 + 0,05 e 11 montantes (11,70/1,20 → 10 vãos)
    b = _das(e, c)
    assert sum(k.startswith("M") for k in b) == 11
    from estructo.aco.secoes import secao
    assert pesos[viga.id] == pytest.approx(77.0 * sum(secao(x.perfil).area * x.comprimento for x in b.values()))
    assert _reacao(p, e, "Permanente") == pytest.approx(pesos[viga.id], rel=1e-3)
    assert not [x for x in _snap(p, e).barras if x.origem and x.origem[0].elemento_id in c.barras.values()]


def test_altura_do_guarda_corpo():
    _p, e = _com_viga()
    c = _escada(e)
    s = _resolvida(e, c)
    g = _por(e, cj.GUARDA_CORPO, base=[c.barras["LE1"]], altura=1.10)
    topo = max((x for x in pa.prismas(e, {i for k, i in g.barras.items() if "CM" in k})), key=lambda x: x.caixa[1][2])
    # no alto da escada, o topo do corrimão a 1,10 m da linha das bordas; no patamar, a 1,10 m do piso
    b = _das(e, g)
    no_patamar = next(x for k, x in b.items() if "CM" in k and abs(x.fim[2] - x.inicio[2]) < 1e-6)
    piso = s.lances[0] * s.e
    assert no_patamar.inicio[2] + 0.0422 / 2 == pytest.approx(piso + 1.10, abs=1e-6)
    inclinado = next(x for k, x in b.items() if "CM" in k and x.fim[2] - x.inicio[2] > 1.0)
    a, q = np.array(inclinado.inicio), np.array(inclinado.fim)
    y = s.O[1] + s.degraus[3].x - s.bocel                             # a borda do 4º degrau
    z = a[2] + (y - a[1]) * (q[2] - a[2]) / (q[1] - a[1])
    assert min(a[1], q[1]) <= y <= max(a[1], q[1])
    assert z + 0.0422 / 2 == pytest.approx(s.degraus[3].z + 1.10, abs=0.002)
    assert topo is not None


def test_guarda_corpo_dobra_no_canto_em_esquadria():
    _p, e = _com_viga()
    lados = [((2.0, -5.0, 6.0), (6.0, -5.0, 6.0)), ((6.0, -5.0, 6.0), (6.0, -2.0, 6.0))]
    barras = [bm.BarraMetalica(f"B{k}", inicio=a, fim=b, perfil=VIGA, funcao="Viga de cobertura") for k, (a, b) in enumerate(lados)]
    e.barras_metalicas.extend(barras)
    g = _por(e, cj.GUARDA_CORPO, base=[b.id for b in barras])
    cantos = [s for s in e.soldas_metalicas if s.id in g.criadas.values() and "SX" in s.nome]
    assert cantos and all(s.uniao == ps.OBRA for s in cantos)
    assert sem_contato(e) == []
    # no canto de 90°, cada tubo do corrimão acaba no plano a 45° pelo canto: a face de fora vai a 42,2/2 além do eixo
    tubo = next(x for x in pa.prismas(e, {i for k, i in g.barras.items() if k.endswith("1.CM")}))
    assert tubo.caixa[1][0] == pytest.approx(6.0 + 0.0211, abs=2e-4)


def test_guarda_corpo_segue_a_escada_que_muda():
    _p, e = _com_viga()
    c = _escada(e)
    g = _por(e, cj.GUARDA_CORPO, base=[c.barras["LE1"]])
    antes, x0 = max(b.fim[2] for b in _das(e, g).values()), next(iter(_das(e, g).values())).inicio[0]
    novo = copy.deepcopy(c)
    novo.parametros["largura"] = 1.40
    cm.aplicar(e, cj.lancar(e, novo))
    assert len(e.conjuntos_metalicos) == 2
    depois = _das(e, next(x for x in e.conjuntos_metalicos if x.id == g.id))
    assert max(b.fim[2] for b in depois.values()) == pytest.approx(antes)
    # 1,40 no lugar de 1,00 leva a longarina, e o guarda-corpo com ela, 0,20 m para a esquerda de quem sobe (−x)
    assert next(iter(depois.values())).inicio[0] == pytest.approx(x0 - 0.20)


def test_vai_e_volta_do_arquivo(tmp_path):
    p, e = _com_viga()
    c = _escada(e)
    _por(e, cj.GUARDA_CORPO, base=[c.barras["LE1"]])
    arq.salvar(p, tmp_path / "x.json")
    q = arq.abrir(tmp_path / "x.json")
    assert q.edificios[0].conjuntos_metalicos == e.conjuntos_metalicos


def test_recusas():
    _p, e = _com_viga()
    with pytest.raises(cm.ComandoRecusado, match="perfil mais alto"):
        _escada(e, longarina="U 100 × 50 × 3,00")
    assert not e.conjuntos_metalicos and not e.barras_metalicas


# --- verificações locais ----------------------------------------------------------------------------------------------
def test_degrau_de_chapa_a_mao():
    from estructo.aco import escadas as ed
    from estructo.aco.materiais import aco
    # piso de 295 × 4,75 com duas frentes de 50 mm, A36. Entre frentes: 295 − 9,5 = 285,5; b/t = 60,1 > 1,49√(200000/250) = 42,14
    # raiz = 1,31 · 42,14/60,1 = 0,9185; bef = 285,5 (1 − 0,18 · 0,9185) 0,9185 = 218,9 mm
    esbeltez = 285.5 / 4.75
    raiz = 1.31 * 1.49 * math.sqrt(800.0) / esbeltez
    bef = 285.5 * (1 - 0.18 * raiz) * raiz
    assert bef == pytest.approx(218.9, abs=0.3)
    # mesa 228,4 × 4,75 = 1084,9 mm² a 2,375; duas almas de 45,25 × 4,75 = 429,9 mm² a 27,375 → y = 9,470 mm
    mesa, alma = (bef + 9.5) * 4.75, 2 * 45.25 * 4.75
    y = (mesa * 2.375 + alma * 27.375) / (mesa + alma)
    inercia = (bef + 9.5) * 4.75 ** 3 / 12 + mesa * (y - 2.375) ** 2 + 2 * 4.75 * 45.25 ** 3 / 12 + alma * (27.375 - y) ** 2
    i, w, _p = ed.degrau_de_chapa(0.295, 0.00475, 0.050, aco("ASTM A36"))
    assert y == pytest.approx(9.47, abs=0.02) and inercia == pytest.approx(2.677e5, rel=3e-3)
    assert 1e12 * i == pytest.approx(inercia, rel=1e-6) and 1e9 * w == pytest.approx(inercia / (50 - y), rel=1e-6)


def test_degrau_de_grade_a_mao():
    from estructo.aco import escadas as ed
    # com a força na borda: uma frente 4,75 × 70 → 135 771 mm⁴ e 125/30 = 4 portantes 5 × 25 → 4 · 6 510 = 26 042 mm⁴
    i, w, _p = ed.degrau_de_grade(0.125, 0.00475, 0.070, "25 × 5 / 30 × 100")
    assert 1e12 * i == pytest.approx(4.75 * 70 ** 3 / 12 + 4 * 5 * 25 ** 3 / 12) == pytest.approx(161_813, rel=1e-4)
    assert 1e9 * w == pytest.approx(161_813 / 35, rel=1e-4)


def test_degrau_montante_e_corrimao_no_resultado():
    from estructo.aco import escadas as ed
    from estructo.aco.materiais import aco
    from estructo.aco.secoes import secao
    _p, e = _com_viga()
    c = _escada(e, largura=1.0)
    g = _por(e, cj.GUARDA_CORPO, base=[e.pavimentos[-1].vigas[-1].id], horizontal=1.0, fixacao=cj.EM_CIMA)
    r = ed.verificar(e, lambda _n: aco("ASTM A500 Gr. B"))
    degrau, montante, corrimao = r
    v = degrau.verificacoes[0]
    s = _resolvida(e, c)
    larg = s.p + s.bocel
    _i, w, _ = ed.degrau_de_chapa(larg, 0.00475, 0.075, aco("ASTM A36"))
    # 1,5 · 2,5 · 1,0/4 = 0,9375 kN·m, mais o peso do degrau, perto de 0,2 kN/m: 1,25 · 0,22/8 = 0,035
    assert v.combinacao == "Concentrada de 2,5 kN"
    assert v.solicitante == pytest.approx(0.9375 + 0.035, rel=0.02)
    assert v.resistente == pytest.approx(w * 250e3 / 1.10)
    # montante: a força no eixo do corrimão, a 1,10 − 0,0211 m da mesa; vãos iguais a L; corrimão com 1,5 · 1 · L²/8
    b = _das(e, g)
    vao = abs(b["M2"].inicio[0] - b["M1"].inicio[0])
    assert next(v for v in montante.verificacoes if v.nome == "Flexão no pé do montante").solicitante == pytest.approx(1.5 * 1.0 * vao * (1.10 - 0.0211), rel=1e-3)
    assert corrimao.verificacoes[0].solicitante == pytest.approx(1.5 * 1.0 * vao ** 2 / 8, rel=1e-6)
    # tubo 42,2 × 3,0: Z = (42,2³ − 36,2³)/6 = 4619 mm³
    tubo = secao("TC 42,20 × 3,00")
    assert corrimao.verificacoes[0].resistente == pytest.approx((42.2 ** 3 - 36.2 ** 3) / 6 * 1e-9 * aco("ASTM A500 Gr. B").fy * 1000 / 1.10, rel=2e-3)
    assert tubo.h == pytest.approx(0.0422) and [x.ok for x in r]


def test_processamento_traz_as_longarinas_e_as_pecas_locais():
    from estructo.aco import verificacao_edificio as ve
    from estructo.aplicacoes import pilares_do_modelo as pdm
    p, e = _com_viga()
    c = _escada(e, longarina=VIGA, travam=False)
    _por(e, cj.GUARDA_CORPO, base=[c.barras["LE1"]])
    r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
    tipos = {x.tipo for x in r.perfis}
    assert {"Longarina de escada", "Travessa de escada", "Degrau de escada", "Guarda-corpo"} <= tipos
    for x in r.perfis:
        if x.tipo == "Longarina de escada":
            assert x.destravado == pytest.approx(x.comprimento)
    # travada pelos degraus, que é a partida: Lb é o passo deles na inclinação, com o vão inteiro repartido por igual
    m = copy.deepcopy(c)
    cm.aplicar(e, cj.lancar(e, m))
    assert next(x for x in e.conjuntos_metalicos if x.id == c.id).parametros["travam"] is False      # a lançada guarda a escolha
    m = copy.deepcopy(next(x for x in e.conjuntos_metalicos if x.id == c.id))
    del m.parametros["travam"]
    cm.aplicar(e, cj.lancar(e, m))
    s, lance = _resolvida(e, m), next(x for x in ve.verificar(p, e, pdm.portico_resolvido(p, e)).perfis if x.elemento_id == m.barras["LE1"])
    passo = math.hypot(s.p, s.e)
    assert passo - 1e-9 <= lance.destravado < passo * 1.1 and lance.flambagem[0] == pytest.approx(lance.comprimento)
    guarda = [x for x in r.perfis if x.tipo == "Guarda-corpo"]
    assert len(guarda) == 2 and all(x.verificado for x in guarda)          # só o pior montante e o corrimão


def test_grade_nas_listas_e_fora_do_corte():
    from estructo.aplicacoes import exportar_cnc as cnc
    _p, e = _com_viga()
    _escada(e, degrau=cj.DE_GRADE, patamares=cj.SEM_PATAMAR)
    f = fb.fabricacao(e)
    grades = [c for c in f.chapas if c.grade]
    assert grades and all(c.rotulo == "Grade 25 × 5 / 30 × 100, " and c.prefixo == "GR" for c in grades)
    # o piso comum: (1,00 − 2 · 7,35 mm) × (piso + bocel − 2 · 4,75 mm) × 4,467 mm de aço
    s = _resolvida(e, e.conjuntos_metalicos[-1])
    comum = max(grades, key=lambda c: f.quantas[c])
    assert comum.peso == pytest.approx(7850 * 0.9853 * (s.p + s.bocel - 0.0095) * 0.004467, rel=0.01)
    nomes = [x.descricao for x in cnc.linhas(e, f=f)]
    assert nomes and not any("Grade" in x for x in nomes)


def test_painel_monta_todas_as_macros(qtbot):
    from estructo_ui.vista_trabalho.macros import NO_TITULO, SEM_SOLTAR, PainelMacro
    painel = PainelMacro()
    qtbot.addWidget(painel)
    for tipo in cj.TIPOS:
        painel.abrir(tipo)
        assert painel.valido() and painel.titulo.text() == NO_TITULO.get(tipo, tipo)
        assert cj.conferir(tipo, painel.valores()) == cj.conferir(tipo, cj.padroes(tipo))
    assert SEM_SOLTAR == (cj.ESCADA, cj.ESCADA_LU, cj.ESCADA_CENTRAL, cj.GUARDA_CORPO, cj.MARINHEIRO, cj.HELICOIDAL, cj.PISO)


def _todas(e) -> dict:
    return {x.id: x for x in (*e.barras_metalicas, *e.chapas_metalicas, *e.parafusos_metalicos, *e.soldas_metalicas,
                              *(v for q in e.pavimentos for v in q.vigas))}


def test_duplicar_o_edificio_religa_a_macro():
    _p, e = _com_viga()
    c = _escada(e)
    _por(e, cj.GUARDA_CORPO, base=[e.pavimentos[-1].vigas[-1].id])
    novo = copy.deepcopy(e)
    el.religar_elementos(novo, {q.id: q.id for q in novo.pavimentos})
    ids, velhos = _todas(novo), set(_todas(e))
    assert not velhos & set(ids)
    for m in novo.conjuntos_metalicos:
        assert set(m.barras.values()) | set(m.criadas.values()) | set(m.base) | {i for i, *_r in m.cortes} | {i for i, *_r in m.desvios} <= set(ids)
    assert novo.conjuntos_metalicos[1].base == [novo.pavimentos[-1].vigas[-1].id]
    assert len(novo.conjuntos_metalicos[0].cortes) == len(c.cortes) > 0


def test_copiar_mover_apagar_e_desfazer():
    _p, e = _com_viga()
    c = _escada(e)
    quantas = len(_todas(e))
    cm.aplicar(e, cm.copiar(e, [c.id, *c.barras.values()], 3.0, 0.0))
    assert len(_todas(e)) - quantas == len(c.barras) + len(c.criadas)
    outra = e.conjuntos_metalicos[1]
    a, b = (max(x.caixa[1][0] for x in pa.prismas(e, set(m.barras.values()))) for m in (c, outra))
    assert b - a == pytest.approx(3.0)
    assert sem_contato(e) == []
    # as pontas cortadas foram junto: a longarina copiada para no mesmo lugar em y
    fim = [max(x.caixa[1][1] for x in pa.prismas(e, {m.barras["LE3"]})) for m in (c, outra)]
    assert fim[0] == pytest.approx(fim[1])
    antes = copy.deepcopy(e)
    dif = cm.apagar(e, [outra.id, *outra.barras.values()], propagar=True)
    cm.aplicar(e, dif)
    assert len(_todas(e)) == quantas and len(e.conjuntos_metalicos) == 1
    cm.reverter(e, dif)
    assert set(_todas(e)) == set(_todas(antes)) and e.conjuntos_metalicos == antes.conjuntos_metalicos


def _leva(m) -> float:
    pe = next(v for v in m.verificacoes if v.nome == "Flexão no pé do montante")
    return next(p.valor for p in pe.passos if "leva" in p.simbolo)


def _do_montante(e, g) -> tuple[float, float]:
    """(m de corrimão no pior montante, vão do corrimão), do relatório."""
    from estructo.aco import escadas as ed
    from estructo.aco.materiais import aco
    m, c = [x for x in ed.verificar(e, lambda _n: aco("ASTM A500 Gr. B")) if x.tipo == "Guarda-corpo"]
    assert m.elemento_id in {i for k, i in g.barras.items() if mg.e_montante(k)}
    assert c.elemento_id in {i for k, i in g.barras.items() if mg.e_corrimao(k)}
    return _leva(m), c.comprimento


def test_as_tres_linhas_do_guarda_corpo_sao_verificadas():
    _p, e = _com_viga()
    comps = (2.7, 2.7, 5.1)                                   # menos 0,15 em cada ponta: 1 vão de 2,40 m; na terceira, 2 de 2,40 m
    barras = [bm.BarraMetalica(f"B{k}", inicio=(0.0, -5.0 - 3 * k, 6.0), fim=(c, -5.0 - 3 * k, 6.0), perfil=VIGA, funcao="Viga de cobertura") for k, c in enumerate(comps)]
    e.barras_metalicas.extend(barras)
    g = _por(e, cj.GUARDA_CORPO, base=[b.id for b in barras], vao_poste=2.4, ponta=0.15)
    assert sum(map(mg.e_montante, g.barras)) == 2 + 2 + 3
    assert _do_montante(e, g) == (pytest.approx(2.4), pytest.approx(2.4))
    # só a terceira com vão grande: é ela que governa
    for b in barras[:2]:
        b.fim = (1.3, b.fim[1], b.fim[2])                      # 1 vão de 1,00 m
    cm.aplicar(e, cj.lancar(e, copy.deepcopy(g)))
    assert _do_montante(e, e.conjuntos_metalicos[-1]) == (pytest.approx(2.4), pytest.approx(2.4))


def test_montante_da_escada_leva_o_vao_inclinado():
    _p, e = _com_viga()
    c = _escada(e, patamares=cj.SEM_PATAMAR)
    s = _resolvida(e, c)
    g = _por(e, cj.GUARDA_CORPO, base=[c.barras["LE1"]], alem=0.0)
    y = sorted(x.inicio[1] for k, x in _das(e, g).items() if mg.e_montante(k))
    # o maior vão em planta, levado à inclinação da escada: e/p
    inclinado = max(b - a for a, b in zip(y, y[1:])) * math.hypot(s.p, s.e) / s.p
    assert _do_montante(e, g) == (pytest.approx(inclinado, rel=1e-3), pytest.approx(inclinado, rel=1e-3))


def test_montante_da_ponta_leva_o_vao_dele():
    from estructo.aco import escadas as ed
    from estructo.aco.materiais import aco
    _p, e = _com_viga()
    g = _por(e, cj.GUARDA_CORPO, base=[e.pavimentos[-1].vigas[-1].id])
    m = sorted((x for k, x in _das(e, g).items() if mg.e_montante(k)), key=lambda x: x.inicio[0])
    # tira o penúltimo: sobra na ponta um vão dobrado, e o montante do fim leva um vão inteiro, como o de antes dele leva 1,5/2
    chave = next(k for k, i in g.barras.items() if i == m[-2].id)
    vao = m[1].inicio[0] - m[0].inicio[0]
    del g.barras[chave]
    pior = next(x for x in ed.verificar(e, lambda _n: aco("ASTM A500 Gr. B")) if x.tipo == "Guarda-corpo")
    assert pior.elemento_id == m[-1].id
    assert _leva(pior) == pytest.approx(2 * vao)


def test_mudar_a_macro_desatualiza_o_calculo():
    from estructo import memoria_global as mgl
    from estructo import processamento as prc
    from estructo.modelo import revisoes as rv
    p, e = _com_viga()

    def marcas():
        return prc.assinatura_edificio(e), prc.assinaturas_da_analise(e)[prc.EDIFICIO], mgl.conteudo_do_modelo(p, e), rv.calcular_hash(p, e)
    # sem escada nem guarda-corpo a macro continua fora, como nas assinaturas já gravadas
    vazio = marcas()
    e.conjuntos_metalicos.append(cj.ConjuntoMetalico("T1", cj.TESOURA))
    assert marcas() == vazio
    e.conjuntos_metalicos.clear()
    c = _escada(e)
    g = _por(e, cj.GUARDA_CORPO, base=[e.pavimentos[-1].vigas[-1].id])
    rodape = next(x for x in e.chapas_metalicas if x.id == g.criadas["RD1"])
    antes = marcas()
    assert None not in antes and marcas() == antes
    for alvo, chave, valor in ((c.parametros, "travam", False), (g.parametros, "horizontal", 3.0), (rodape.__dict__, "espessura", 12.5)):
        velho = dict(alvo)
        alvo[chave] = valor
        assert all(a != b for a, b in zip(antes, marcas())), chave
        alvo.clear()
        alvo.update(velho)
        assert marcas() == antes


def test_guarda_corpo_sem_o_apoio_e_avisado():

    _p, e = _com_viga()
    b = bm.BarraMetalica("B1", inicio=(0.0, -5.0, 6.0), fim=(3.0, -5.0, 6.0), perfil=VIGA, funcao="Viga de cobertura")
    e.barras_metalicas.append(b)
    g = _por(e, cj.GUARDA_CORPO, base=[b.id])
    assert gcs.pesos(e) and not gcs.soltos(e)
    e.barras_metalicas.remove(b)
    assert not gcs.pesos(e) and {x.id for x in gcs.soltos(e)} == set(g.barras.values())


# --- AS.5b: as ligações -----------------------------------------------------------------------------------------------
def test_ligacao_do_degrau_a_mao():
    from estructo.aco import ligacoes_escada as le
    from estructo.aco.materiais import aco
    v = {**cj.padroes(cj.ESCADA)}
    # 3,75 kN na borda de um piso de 300 mm, parafusos a 45 mm de cada lado: 210 entre eles, 150 da borda ao meio
    solda, corte, lateral, alma = le.do_degrau(v, 3.75, 0.40, 300.0, 4.75, [45.0, 255.0], 25.0, (5.59, 400.0), aco("ASTM A36"))
    assert corte.sd == pytest.approx(3.75 * (0.5 + 150 / 210) + 0.20)
    assert corte.rd == pytest.approx(0.4 * math.pi * 12.7 ** 2 / 4 * 825 / 1.35 / 1000)
    # chapa lateral de 8: lf = 25 − 14/2 = 18; 1,2 · 18 · 8 · 400/1,35 = 51,20 kN, menor que 2,4 · 12,7 · 8 · 400/1,35 = 72,25
    assert lateral.rd == pytest.approx(51.20, abs=0.01) and alma.rd == pytest.approx(min(1.2 * 25.4, 2.4 * 12.7) * 5.59 * 400 / 1350)
    # filete de 3 mm, 300 de comprimento e a força na ponta: V/L + 6 · V · 150/L² = 4 V/L
    assert solda.sd == pytest.approx(4 * 3750 / 300 + 400 / 300) and solda.rd == pytest.approx(0.6 * 485 * 3 * 0.70711 / 1.35, rel=1e-4)


@pytest.mark.parametrize("prender", [cj.PARAFUSADO, cj.SOLDADO])
@pytest.mark.parametrize("tras", [False, True])
def test_frentes_da_grade_soldadas_nas_pontas(prender, tras):
    """AS.5h: cada frente chega à lateral ou à longarina com solda dos dois lados; a escada sem essa solda não se verifica e avisa."""
    from estructo.aco import verificacao_edificio as ve
    from estructo.aplicacoes import pilares_do_modelo as pdm
    p, e = _com_viga()
    c = _escada(e, prender=prender, degrau=cj.DE_GRADE)
    chapas, soldas = {x.id: x for x in e.chapas_metalicas}, {x.id: x for x in e.soldas_metalicas}
    nome = {i: k for k, i in c.criadas.items()}
    s = _resolvida(e, c)
    lisos = [g for g in s.degraus if not g.patamar]
    for g in lisos:
        inteiro = len(chapas[c.criadas[f"DG{g.k}"]].contorno) == 4
        for lado in "ED":
            presas = {nome[i] for k, i in c.criadas.items() if i in soldas and k.startswith((f"SL{g.k}{lado}", f"SD{lado}")) for i in soldas[i].secundarias}
            assert (f"DG{g.k}F" in presas) and (f"DG{g.k}T" in presas) == inteiro, (g.k, lado)

    def solda():
        r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
        return ["Solda do degrau" in {v.nome for v in x.verificacoes} for x in r.perfis if x.tipo == "Degrau de escada"], [a for a in r.avisos if "frentes da grade" in a]
    assert sem_contato(e) == []
    assert solda() == ([True], [])
    alvo = c.criadas["DG2T" if tras else "DG2F"]
    for x in soldas.values():
        if x.principal != c.criadas["DG2"] and alvo in x.secundarias:
            x.secundarias.remove(alvo)
    tem, avisos = solda()
    assert tem == [False] and avisos


@pytest.mark.parametrize("topo", ["aço", "concreto", "livre"])
@pytest.mark.parametrize("ultimo", [False, True])
@pytest.mark.parametrize("prender", [cj.PARAFUSADO, cj.SOLDADO])
@pytest.mark.parametrize("pe", [(6.0, -8.0, 0.0), (6.0, -1.0, 5.4)])
def test_solda_das_frentes_so_onde_encostam(topo, ultimo, prender, pe):
    """No último degrau, a traseira recua para a ligação do topo na viga de aço e encosta na longarina no concreto e sem apoio. A outra escada tem três espelhos."""
    from estructo.aco import verificacao_edificio as ve
    from estructo.aplicacoes import pilares_do_modelo as pdm
    p, e = _com_viga() if topo == "aço" else _galpao(2)
    if topo == "concreto":
        e.pavimentos[-1].vigas.append(el.Viga(nome="V9", pontos=[(0.0, 0.0), (12.0, 0.0)], b=0.20, h=0.50, apoios=[e.pilares[0].id, e.pilares[1].id]))
    c = _escada(e, pe=pe, prender=prender, degrau=cj.DE_GRADE, ultimo=ultimo, longarina='U 12" × 30,80', patamares=cj.SEM_PATAMAR if pe[2] else cj.padroes(cj.ESCADA)["patamares"])
    assert sem_contato(e) == []
    nome = {i: k for k, i in c.criadas.items()}
    presas = [nome[i] for x in e.soldas_metalicas if nome[x.id].startswith(("SDE", "SL")) for i in x.secundarias if nome[i][-1] in "FT"]
    vezes = 1 if prender == cj.SOLDADO else 2                 # nas laterais, a da esquerda e a da direita
    lisos = [g.k for g in _resolvida(e, c).degraus if not g.patamar]
    todas = {f"DG{k}{x}" for k in lisos for x in "FT"}
    ultima = f"DG{lisos[-1]}T"
    assert all(presas.count(x) == vezes for x in todas - {ultima})
    # no aço, a traseira recua com o canto recortado do piso; no concreto, o degrau para na chapa do topo, como a longarina (D-3727)
    piso = next(x for x in e.chapas_metalicas if x.id == c.criadas[ultima[:-1]])
    solta = len(piso.contorno) > 4
    assert presas.count(ultima) == (0 if solta else vezes)
    if topo != "livre" and not pe[2]:                         # a curta não tem piso no pé: só a geometria
        assert not [a for a in ve.verificar(p, e, pdm.portico_resolvido(p, e)).avisos if "frentes da grade" in a]


def test_base_do_montante_em_mesa_de_i_a_mao():
    from estructo.aco import ligacoes_escada as le
    from estructo.aco.materiais import aco
    from estructo.aco.secoes import secao
    poste, viga = secao("TQ 50 × 3,00"), secao(VIGA)
    a36, a572 = aco("ASTM A36"), aco("ASTM A572 Gr. 50")
    # M = 2,0 kN·m; parafusos a 40 mm da alma, do lado de quem usa: z = 40 + 25 = 65 → 15,385 kN em cada
    furos = [(-50.0, -40.0), (50.0, -40.0)]
    itens = {c.titulo: c for c in le.placa_no_aco(2.0, 1.8, furos, (75.0, 80.0), 12.5, '1/2"', poste, a36, viga, a572)}
    ft = 2000 / 65 / 2
    ab = math.pi * 12.7 ** 2 / 4
    assert itens["Parafusos do montante"].sd == pytest.approx((ft / (0.75 * ab * 825 / 1350)) ** 2 + (0.9 / (0.4 * ab * 825 / 1350)) ** 2)
    # placa: do furo ao canto do tubo, (25, 15) → b = 29,155; largura: 1,75·b = 51,02 de cada lado, mas a borda corta. No rumo perpendicular
    # (−0,5145; 0,8575), a borda x = 75 fica a 25/0,5145 = 48,6 e a y = −80, a 40/0,8575 = 46,65; as outras, mais longe
    b = math.hypot(25, 15)
    p = 25 * b / 15 + 40 * b / 25
    assert p == pytest.approx(48.59 + 46.65, abs=0.01) and max(25 * b / 15, 40 * b / 25) < 1.75 * b
    assert itens["Flexão da placa do montante"].sd == pytest.approx(ft)
    assert itens["Flexão da placa do montante"].rd == pytest.approx(12.5 ** 2 * p * 400 / (4 * (b - 6.35) * 1.10) / 1000)
    # mesa de 9,7 com a alma de 5,8, 30,77 kN em cada aba. Tração: 37,1 − 6,35 = 30,75 mm em 100 + 3,5 · 37,1 = 229,9 de mesa → 4,116 N·m/mm.
    # Compressão: 25 − 2,9 = 22,1 mm em 75 + 3,5 · 22,1 = 152,4 → 4,463: é a que governa
    assert 30.75 / (100 + 3.5 * 37.1) < 22.1 / (75 + 3.5 * 22.1)
    mesa = itens["Flexão da mesa do apoio"]
    assert mesa.sd == pytest.approx(2 * ft * 22.1 / 1000)
    assert mesa.rd == pytest.approx(9.7 ** 2 * (75 + 3.5 * 22.1) * 450 / (4 * 1.10) / 1e6)


def test_solda_e_mesa_do_montante_soldado_a_mao():
    from estructo.aco import ligacoes_escada as le
    from estructo.aco.materiais import aco
    from estructo.aco.secoes import secao
    # contorno de 50 × 50: W = b·h + h²/3 = 3333 mm²; 2,0 kN·m → 600 N/mm; 1,8 kN em 2 · 50 mm → 18
    c = le.solda_do_montante(2.0, 1.8, secao("TQ 50 × 3,00"), 5.0, 485.0)
    assert c.sd == pytest.approx(math.hypot(600.0, 18.0)) and c.rd == pytest.approx(0.6 * 485 * 5 * 0.70711 / 1.35, rel=1e-4)
    # tubo redondo: W = π·d²/4; o cortante máximo na linha é o dobro do médio
    c = le.solda_do_montante(1.0, 1.0, secao("TC 42,20 × 3,00"), 3.0, 485.0)
    assert c.sd == pytest.approx(math.hypot(4e6 / math.pi / 42.2 ** 2, 2000 / math.pi / 42.2))
    # U 8": a parede de fora do tubo fica a 28,7 + 25 − 5,59 = 48,11 mm da alma: F = 40 kN em 50 + 3,5 · 48,11 de mesa de 9,5
    u = secao('U 8" × 17,10')
    c = le.mesa(2.0, (-25.0, 50.0), (25.0, 50.0), 0.0, u, 0.0, True, aco("ASTM A36"))
    a = 28.7 + 25 - 5.59
    assert c.sd == pytest.approx(0.040 * a, rel=1e-3) and c.rd == pytest.approx(9.5 ** 2 * (50 + 3.5 * a) * 400 / (4 * 1.10) / 1e6, rel=2e-3)
    assert not c.ok


def test_chumbadores_do_montante_na_viga_de_concreto():
    from estructo.aco import ligacoes_escada as le
    from estructo.aco.materiais import aco
    from estructo.aco.secoes import secao
    furos = [(x, y) for x in (-50.0, 50.0) for y in (-50.0, 50.0)]
    lista = sorted(le.placa_no_concreto(2.0, 1.8, furos, (75.0, 75.0), 12.5, '1/2"', secao("TQ 50 × 3,00"), aco("ASTM A36"),
                                                       (300.0, 6000.0, 600.0), 25.0, 80.0), key=lambda c: c.aproveitamento)
    itens = {c.titulo: c for c in lista}                        # de cada nome, o chumbador mais solicitado
    # z = 50 + 25 = 75 → 26,67 kN no par; aço do parabolt M12: 40,4/1,5
    aco_ = itens["Chumbadores: tração no chumbador"]
    assert aco_.sd == pytest.approx(2000 / 75 / 2) and aco_.rd == pytest.approx(40.4 / 1.5)
    # cone do par: hef 70, ccr 105; as bordas ficam a 100 e a 200 da fila: Ac = (105 + 100) · (210 + 100); N0 = 7,7 · √25 · 70^1,5
    cone = itens["Chumbadores: cone de concreto"]
    n0 = 7.7 * 5 * 70 ** 1.5 / 1000
    assert cone.sd == pytest.approx(2000 / 75)
    assert cone.rd == pytest.approx(n0 * (205 * 310) / 210 ** 2 * (0.7 + 0.3 * 100 / 105) * (0.5 + 70 / 200) / 1.5)


def test_guarda_corpo_sobre_viga_de_concreto_confere_os_chumbadores():
    from estructo.aco import escadas as ed
    from estructo.aco.materiais import aco
    p, e = _com_viga(perfil="")
    viga = e.pavimentos[-1].vigas[-1]
    viga.b = 0.30
    g = _por(e, cj.GUARDA_CORPO, base=[viga.id])
    montante = ed.verificar(e, lambda _n: aco("ASTM A500 Gr. B"))[0]
    nomes = {v.nome for v in montante.verificacoes}
    assert {"Chumbadores: tração no chumbador", "Chumbadores: cone de concreto", "Flexão da placa do montante", "Solda do montante"} <= nomes
    m = copy.deepcopy(g)
    m.parametros["diametro"] = '3/8"'
    cm.aplicar(e, cj.lancar(e, m))
    avisos = []
    ed.verificar(e, lambda _n: aco("ASTM A500 Gr. B"), avisos=avisos)
    assert any('3/8"' in x and g.nome in x for x in avisos)


def test_ligacoes_na_verificacao_e_na_central():
    from estructo.aco import relatorio
    from estructo.aco import verificacao_edificio as ve
    from estructo.aplicacoes import pilares_do_modelo as pdm
    p, e = _com_viga()
    c = _escada(e, longarina='U 8" × 17,10')
    g = _por(e, cj.GUARDA_CORPO, base=[c.barras["LE1"]], fixacao=cj.EM_CIMA, vao_escada=1.3)
    r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
    degrau = next(x for x in r.perfis if x.tipo == "Degrau de escada")
    assert {"Parafuso do degrau", "Solda do degrau", "Pressão no furo do degrau"} <= {v.nome for v in degrau.verificacoes}
    montante = next(x for x in r.perfis if x.tipo == "Guarda-corpo")
    # soldado direto no U 8", a mesa e a alma não atendem: vai à Central como erro
    piores = {v.nome for v in montante.verificacoes if v.aproveitamento > 1.0}
    assert {"Flexão da mesa do apoio", "Flexão da alma do apoio"} <= piores and not montante.ok
    textos = [a.mensagem for a in relatorio.avisos_dos_perfis(p, e, r)]
    assert any(f"{g.nome}-M" in x and " %" in x for x in textos)
    # o pé e o topo saem do pórtico, e a força do corrimão dentro da escada, do quadro dela: nada fica sem verificação
    assert not [x for x in textos if "sem verificação" in x]
    pontas = {x.nome: x for x in r.perfis if x.tipo == "Pé e topo de escada"}
    assert set(pontas) == {f"{c.nome}-pé", f"{c.nome}-topo"}
    # a chapa não tem comprimento de barra: um traço no quadro e nada na página dela
    ctx = SimpleNamespace(projeto=p, edificio=e, resultado=SimpleNamespace(metalicas=r))
    assert f"{c.nome}-topo" in relatorio.pagina(ctx) and "0,00 m" not in relatorio.pagina_do_elemento(ctx, pontas[f"{c.nome}-topo"].elemento_id)
    # nesta escada de 10 m a força do corrimão de lado passa da chapa do topo; o resto do pé e do topo atende
    assert [(n, v.nome) for n, x in pontas.items() for v in x.verificacoes if v.aproveitamento > 1.0] == [(f"{c.nome}-topo", "Flexão da chapa do topo")]
    # com placa e a 1,30 m ainda não; com o vão de partida, de 0,80 m na inclinação, atende; com o montante da ponta a 15 cm
    # dela, em vez dos 10 de partida, passa 3 %, pelo corrimão além do pé da escada
    m = copy.deepcopy(g)
    m.parametros["fixacao"] = cj.COM_PLACA
    cm.aplicar(e, cj.lancar(e, m))
    r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
    mesa = next(v for x in r.perfis if x.tipo == "Guarda-corpo" for v in x.verificacoes if v.nome == "Flexão da mesa do apoio")
    assert mesa.aproveitamento > 1.2
    m = copy.deepcopy(m)
    m.parametros["vao_escada"] = cj.padroes(cj.GUARDA_CORPO)["vao_escada"]
    m.parametros["ponta"] = 0.15
    cm.aplicar(e, cj.lancar(e, m))
    r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
    mesa = next(v for x in r.perfis if x.tipo == "Guarda-corpo" for v in x.verificacoes if v.nome == "Flexão da mesa do apoio")
    assert 1.0 < mesa.aproveitamento < 1.05
    m = copy.deepcopy(next(x for x in e.conjuntos_metalicos if x.id == g.id))
    m.parametros["ponta"] = cj.padroes(cj.GUARDA_CORPO)["ponta"]
    cm.aplicar(e, cj.lancar(e, m))
    r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
    assert next(x for x in r.perfis if x.tipo == "Guarda-corpo").ok


def test_corrimao_alem_da_escada_com_a_linha_nos_dois_sentidos_e_lance_curto():
    from estructo.modelo import barras_metalicas as bm
    # viga antes da escada, do lado do pé: a linha sobe ou desce conforme a ordem, e o corrimão é o mesmo
    def pontas(antes):
        _p, e = _com_viga()
        c = _escada(e)
        dela = _das(e, c)["LE1"]
        x, y, z = dela.inicio
        viga = bm.BarraMetalica(nome="VX", inicio=(x, y - 2.0, z), fim=(x, y, z), perfil='U 8" × 17,10')
        e.barras_metalicas.insert(0 if antes else len(e.barras_metalicas), viga)
        base = [viga.id, dela.id] if antes else [dela.id, viga.id]
        b = _das(e, _por(e, cj.GUARDA_CORPO, base=base))
        assert sem_contato(e) == []
        return sorted(tuple(round(v, 4) for v in p) for k, q in b.items() if k.startswith("CI") for p in (q.inicio, q.fim))
    assert pontas(True) == pontas(False)
    # montante a 1 m da ponta e lance curto: cada tubo segue no sentido da linha, sem voltar sobre si
    for ponta in (0.15, 1.0):
        _p, e = _com_viga()
        c = _escada(e)
        b = _das(e, _por(e, cj.GUARDA_CORPO, base=[c.barras["LE1"]], ponta=ponta))
        tubos = [q for k, q in b.items() if k.startswith("CI")]
        assert all(q.fim[1] > q.inicio[1] for q in tubos)
        assert all(math.dist(a.fim, d.inicio) < 1e-6 for a, d in zip(tubos, tubos[1:]))
        assert tubos[0].inicio[1] == pytest.approx(_das(e, c)["LE1"].inicio[1] - 0.30)


def test_corrimao_a_92_cm_na_escada():
    _p, e = _com_viga()
    c = _escada(e)
    s = _resolvida(e, c)
    g = _por(e, cj.GUARDA_CORPO, base=[c.barras["LE1"]])
    b = _das(e, g)
    baixos = {k: x for k, x in b.items() if k.startswith("CI")}
    pe, lance, patamar, _lance, topo = baixos.values()
    assert patamar.inicio[2] + 0.0211 == pytest.approx(s.lances[0] * s.e + 0.92, abs=1e-6)
    # 40 mm livres entre o montante e o tubo, do lado de dentro
    assert abs(patamar.inicio[0] - b["M1"].inicio[0]) == pytest.approx(0.025 + 0.040 + 0.0211)
    assert abs(patamar.inicio[0] - s.O[0]) < abs(b["M1"].inicio[0] - s.O[0])
    postes = [k for k in b if mg.e_montante(k)]
    assert {f"CS{k[1:]}" for k in postes} <= set(g.criadas)
    assert sem_contato(e) == []
    # 30 cm em nível além do pé da longarina e do piso de cima, este à altura dele
    dela = next(x for x in e.barras_metalicas if x.id == c.barras["LE1"])
    assert pe.inicio[1] == pytest.approx(dela.inicio[1] - 0.30) and pe.inicio[2] == pe.fim[2] == pytest.approx(lance.inicio[2])
    assert topo.inicio[2] == topo.fim[2] == pytest.approx(6.0 + 0.92 - 0.0211, abs=1e-4) and topo.fim[1] - topo.inicio[1] == pytest.approx(0.30)
    # a 70 cm, outro igual, com os suportes dele
    for k, x in baixos.items():
        outro = b[k.replace("CI", "CJ")]
        assert [round(z, 6) for z in outro.inicio] == [round(z, 6) for z in (*x.inicio[:2], x.inicio[2] - 0.22)]
    assert {f"CU{k[1:]}" for k in postes} <= set(g.criadas)
    # sobre viga de piso não há
    outro = _por(e, cj.GUARDA_CORPO, base=[e.pavimentos[-1].vigas[-1].id])
    assert not any(k.startswith("CI") for k in outro.barras)


def test_corrimao_em_balanco_na_ponta_da_escada():
    from estructo.aplicacoes import pilares_do_modelo as pdm
    from estructo.aco import verificacao_edificio as ve
    from estructo.cargas import forca_no_corrimao as fc
    p, e = _com_viga()
    c = _escada(e, patamares=cj.SEM_PATAMAR)
    g = _por(e, cj.GUARDA_CORPO, base=[c.barras["LE1"]], alem=0.60)
    b = _das(e, g)
    # no pé: do montante ao pé da longarina, na inclinação, e 60 cm em nível
    dela = next(x for x in e.barras_metalicas if x.id == c.barras["LE1"])
    recuo = b["M1"].inicio[1] - dela.inicio[1]
    sobe = (dela.fim[2] - dela.inicio[2]) / (dela.fim[1] - dela.inicio[1])
    balanco = recuo * math.hypot(1.0, sobe) + 0.60
    assert fc._balanco(fc.corrimaos_baixos(b)[""], b["M1"], b["M2"]) == pytest.approx(balanco, abs=1e-4)
    n = max(int(k[1:]) for k in b if mg.e_montante(k))
    no_topo = fc._balanco(fc.corrimaos_baixos(b)[""], b[f"M{n}"], b[f"M{n - 1}"])
    s = math.dist(b["M1"].fim, b["M2"].fim)
    r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
    casos = {v.nome: v for x in r.perfis if x.tipo == "Guarda-corpo" for v in x.verificacoes}
    maior = max(balanco, no_topo)
    # viga com balanço: M = q·c²/2 no último apoio, e a reação dele, q·(s/2 + c + c²/2s)
    assert casos["Flexão do corrimão"].solicitante == pytest.approx(1.5 * maior ** 2 / 2, rel=1e-3)
    assert next(q.valor for q in casos["Suporte do corrimão"].passos if q.simbolo == "F") == pytest.approx(1.5 * (s / 2 + maior + maior ** 2 / 2 / s), rel=0.01)


def test_montante_longe_da_dobra_dos_tubos_ate_com_o_menor_vao_do_painel():
    for vao in (0.30, 0.38, 0.80):
        _p, e = _com_viga()
        c = _escada(e)
        g = _por(e, cj.GUARDA_CORPO, base=[c.barras["LE1"]], vao_escada=vao)
        b = _das(e, g)
        dobras = [x.fim[1] for k, x in b.items() if k.startswith("CM.")][:-1]
        onde = sorted(x.inicio[1] for k, x in b.items() if mg.e_montante(k))
        assert len(dobras) == 2 and min(abs(y - d) for y in onde for d in dobras) >= 0.06 - 1e-6
        # 7,77 m em planta a cada 30 cm na inclinação: perto de 34, e nunca um em cima do outro
        assert min(q - a for a, q in zip(onde, onde[1:])) > 0.12 and len(onde) < 45


def test_corrimao_preso_num_montante_so():
    from estructo.aco import escadas as ed
    from estructo.aco.materiais import aco
    _p, e = _com_viga()
    c = _escada(e, patamares=cj.SEM_PATAMAR)
    g = _por(e, cj.GUARDA_CORPO, base=[c.barras["LE1"]])
    for k in [k for k in g.barras if mg.e_montante(k) and k != "M1"]:
        i = g.barras.pop(k)
        e.barras_metalicas[:] = [b for b in e.barras_metalicas if b.id != i]
    avisos = []
    r = ed.verificar(e, lambda _n: aco("ASTM A572 Gr. 50"), avisos=avisos)
    assert any("preso num montante só" in x and g.nome in x for x in avisos)
    # ele leva o tubo mais baixo inteiro, a 1 kN/m com 1,5
    inteiro = sum(x.comprimento for k, x in _das(e, g).items() if k.startswith("CI"))
    leva = next(q.valor for x in r for v in x.verificacoes if v.nome == "Flexão no pé do montante" for q in v.passos if q.simbolo == "comprimento que o montante leva")
    assert leva == pytest.approx(inteiro)


def test_montantes_da_escada_a_ate_tantos_metros_na_inclinacao():
    _p, e = _com_viga()
    c = _escada(e, patamares=cj.SEM_PATAMAR)
    g = _por(e, cj.GUARDA_CORPO, base=[c.barras["LE1"]], vao_escada=1.2)
    topos = [x.fim for k, x in sorted(_das(e, g).items(), key=lambda t: t[1].inicio[1]) if mg.e_montante(k)]
    vaos = [math.dist(a, b) for a, b in zip(topos, topos[1:])]
    assert max(vaos) <= 1.2 + 1e-6 and max(vaos) > 0.9
    # com patamar o montante foge do joelho, e ainda assim nenhum vão passa do pedido
    for limite in (0.7, 0.85, 1.0, 1.2):
        _p, e = _com_viga()
        c = _escada(e)
        g = _por(e, cj.GUARDA_CORPO, base=[c.barras["LE1"]], vao_escada=limite)
        topos = [x.fim for k, x in sorted(_das(e, g).items(), key=lambda t: t[1].inicio[1]) if mg.e_montante(k)]
        assert max(math.dist(a, b) for a, b in zip(topos, topos[1:])) <= limite + 1e-6


def test_mesa_do_u_com_placa_leva_o_momento_inteiro():
    from estructo.aco import ligacoes_escada as le
    from estructo.aco.materiais import aco
    from estructo.aco.secoes import secao
    # tração no meio da mesa e compressão na ponta, as duas do mesmo lado da alma: por equilíbrio, o momento é de 1,85 kN·m
    # da linha dos parafusos até a raiz
    itens = {c.titulo: c for c in le.placa_no_aco(1.85, 1.7, [(-50.0, 0.0), (50.0, 0.0)], (75.0, 27.5), 12.5, '1/2"', secao("TQ 50 × 3,00"), aco("ASTM A36"),
                                                  secao('U 8" × 17,10'), aco("ASTM A36"), 0.0, True)}
    c = itens["Flexão da mesa do apoio"]
    assert c.sd == pytest.approx(1.85)
    # governa a linha dos parafusos: a compressão, de 50 + 2 · 12,5 = 75 mm pela placa, só se espalhou nos 25 mm até ela
    assert c.rd == pytest.approx(9.5 ** 2 * (75 + 3.5 * 25) * 400 / (4 * 1.10) / 1e6, rel=2e-3)
    assert not c.ok
    # afastar o montante da alma não melhora a mesa
    longe = {c.titulo: c for c in le.placa_no_aco(1.85, 1.7, [(-50.0, 0.0), (50.0, 0.0)], (75.0, 27.5), 12.5, '1/2"', secao("TQ 50 × 3,00"), aco("ASTM A36"),
                                                  secao('U 8" × 17,10'), aco("ASTM A36"), 4.0, True)}["Flexão da mesa do apoio"]
    assert longe.aproveitamento >= c.aproveitamento - 1e-9


def test_montante_afastado_do_eixo_da_viga():
    from estructo.aco import escadas as ed
    from estructo.aco.materiais import aco

    def mesa_com(desvio, **v):
        _p, e = _com_viga()
        _por(e, cj.GUARDA_CORPO, base=[e.pavimentos[-1].vigas[-1].id], desvio=desvio, ponta=0.15, **v)
        r = ed.verificar(e, lambda _n: aco("ASTM A572 Gr. 50"))[0]
        return next(x for x in r.verificacoes if x.nome == "Flexão da mesa do apoio")
    # soldado: a 40 mm do eixo as duas paredes ficam na mesma aba (15 e 65 mm; alma de 5,8), que leva o momento inteiro
    m = mesa_com(0.040, fixacao=cj.EM_CIMA)
    pe = 1.5 * 1.0 * (1.10 - 0.0211) * 11.70 / 10
    assert m.solicitante == pytest.approx(pe, rel=1e-3)
    # a parede de fora, de 50 mm, espalha-se nos 50 mm até a de dentro
    assert m.resistente == pytest.approx(9.7 ** 2 * (50 + 3.5 * 50) * 450 / (4 * 1.10) / 1e6, rel=2e-3)
    assert mesa_com(0.0, fixacao=cj.EM_CIMA).solicitante < 0.6 * pe
    assert mesa_com(-0.040, fixacao=cj.EM_CIMA).solicitante == pytest.approx(pe, rel=1e-3)
    # parafuso sobre a alma, e montante fora da mesa: a macro recusa
    for desvio in (0.040, -0.040, 0.30):
        with pytest.raises(cm.ComandoRecusado):
            mesa_com(desvio)


@pytest.mark.parametrize("livre", [0, 1])
def test_a_ponta_livre_da_viga_de_concreto_e_borda_dos_dois_lados(livre):
    from estructo.aco import escadas as ed
    from estructo.aco.materiais import aco
    _p, e = _com_viga(perfil="")
    e.pavimentos[-1].vigas.clear()
    # em y = −5, longe dos pilares: uma ponta em cima de um pilar posto ali, a outra livre
    xs = (0.0, 12.0)
    pilar = copy.deepcopy(e.pilares[0])
    pilar.id, pilar.nome, pilar.x, pilar.y = "px", "PX", xs[1 - livre], -5.0
    e.pilares.append(pilar)
    viga = el.Viga(nome="V9", pontos=[(xs[0], -5.0), (xs[1], -5.0)], apoios=[pilar.id], b=0.30)
    e.pavimentos[-1].vigas.append(viga)
    _por(e, cj.GUARDA_CORPO, base=[viga.id], ponta=0.10, horizontal=0.4)
    r = ed.verificar(e, lambda _n: aco("ASTM A500 Gr. B"))[0]
    # o furo da ponta fica a menos de 55 mm, o mínimo do catálogo do M12
    assert any("distância à face" in v.nome and not v.ok for v in r.verificacoes)


def test_suporte_do_corrimao_a_mao():
    from estructo.aco import ligacoes_escada as le
    from estructo.aco.materiais import aco
    # 1,8 kN no eixo do tubo, a 21,1 + 45 − 12,5 = 53,6 mm do eixo do trecho deitado; chapa de 25 × 6,35: Z = 992 mm³
    solda, chapa = le.suporte_do_corrimao(1.8, 53.6, 25.0, 6.35, aco("ASTM A36"), 3.0, 485.0)
    assert chapa.sd == pytest.approx(0.09648) and chapa.rd == pytest.approx(992.2 * 250 / 1.10 / 1e6, rel=1e-3)
    assert solda.sd == pytest.approx(1800 * 53.6 / (6.35 * 25 + 25 ** 2 / 3) + 1800 / 62.7)


def test_o_que_falta_no_modelo_e_avisado():
    from estructo.aco import escadas as ed
    from estructo.aco.materiais import aco
    _p, e = _com_viga()
    c = _escada(e)
    g = _por(e, cj.GUARDA_CORPO, base=[c.barras["LE1"]])

    def avisos():
        saida = []
        ed.verificar(e, lambda _n: aco("ASTM A500 Gr. B"), avisos=saida)
        return [x for x in saida if "sem verificação" in x]
    assert avisos() == []
    presos = {g.criadas[k] for k in g.criadas if k.startswith("PM")} | {c.criadas["PE2"]}
    e.parafusos_metalicos = [x for x in e.parafusos_metalicos if x.id not in presos]
    assert len(avisos()) == 2
    soldas = {g.criadas[k] for k in g.criadas if k.startswith("SM")}
    e.soldas_metalicas = [x for x in e.soldas_metalicas if x.id not in soldas]
    assert any("solda do montante" in x for x in avisos())
    suportes = {g.criadas[k] for k in g.criadas if k.startswith("CS")}
    e.chapas_metalicas = [x for x in e.chapas_metalicas if x.id not in suportes]
    assert any("suporte do corrimão" in x for x in avisos())
    longarinas = {i for k, i in c.barras.items() if k[0] == "L"}
    e.barras_metalicas = [x for x in e.barras_metalicas if x.id not in longarinas]
    assert any("a longarina não está" in x for x in avisos())


def test_montante_em_cantoneira_avisa_a_solda():
    from estructo.aco import escadas as ed
    from estructo.aco.materiais import aco
    from estructo.modelo.perfis_metalicos import catalogo, perfil
    _p, e = _com_viga()
    cantoneira = next(n for n in catalogo() if perfil(n).forma == "L" and 45 <= perfil(n).h <= 55)
    _por(e, cj.GUARDA_CORPO, base=[e.pavimentos[-1].vigas[-1].id], montante=cantoneira)
    saida = []
    ed.verificar(e, lambda _n: aco("ASTM A500 Gr. B"), avisos=saida)
    assert any("solda do montante em " + cantoneira in x for x in saida)


def test_braco_do_suporte_acompanha_a_inclinacao():
    from estructo.aco import escadas as ed
    from estructo.aco.materiais import aco
    _p, e = _com_viga()
    c = _escada(e, patamares=cj.SEM_PATAMAR)
    _por(e, cj.GUARDA_CORPO, base=[c.barras["LE1"]], alem=0.0)
    s = _resolvida(e, c)
    r = next(x for x in ed.verificar(e, lambda _n: aco("ASTM A500 Gr. B")) if x.tipo == "Guarda-corpo")
    v = next(v for v in r.verificacoes if v.nome == "Suporte do corrimão")
    # o L fica a d/2 · √(1 + (e/p)²) do eixo do tubo, na vertical; 45 mm de altura até o eixo da haste de 25
    braco = 21.1 * math.hypot(s.p, s.e) / s.p + 45 - 12.5
    assert v.solicitante == pytest.approx(1.5 * _leva(r) * braco / 1000, rel=2e-3)


def test_fabricacao_da_escada_com_chumbador_no_pe():
    """O chumbador do pé traz o comprimento em mm, e não em polegadas: a cena da fabricação lê os dois."""
    from estructo.aplicacoes import metalica_cena as mc
    from estructo.aplicacoes import metalica_desenho as md
    assert fb.polegadas("180 mm") == 180.0 and fb.polegadas('3 1/2"') == pytest.approx(88.9)
    assert mc.em_polegadas("180 mm") == "180 mm" and mc.em_polegadas('3 1/2"') == '3.1/2"'
    _p, e = _com_viga()
    _escada(e, degrau=cj.DE_GRADE)
    cena = md.montar(e).cena
    # os quatro de cada placa entram como chumbadores, e não como parafusos em polegadas
    lugares = [p for g in e.parafusos_metalicos if g.chumbador for p in g.lugares]
    achados = [c for c in cena.chumbadores if any(math.dist(c.eixo[0][:2] / 1000, p[:2]) < 0.001 for p in lugares)]
    assert len(achados) == len(lugares) == 8 and not any("mm" in b.comprimento for b in cena.parafusos)

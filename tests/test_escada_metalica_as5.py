"""AS.5: a escada metálica reta e o guarda-corpo. As contas de referência estão feitas à mão em cada teste."""
from __future__ import annotations

import copy
import math

import numpy as np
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
    c = _por(e, cj.GUARDA_CORPO, base=[viga.id], fechar=cj.ABERTO, rodape=0.0)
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
    g = _por(e, cj.GUARDA_CORPO, base=[e.pavimentos[-1].vigas[-1].id], horizontal=1.0)
    r = ed.verificar(e, lambda _n: aco("ASTM A500 Gr. B"))
    degrau, montante, corrimao = r
    v = degrau.verificacoes[0]
    s = _resolvida(e, c)
    larg = s.p + s.bocel
    _i, w, _ = ed.degrau_de_chapa(larg, 0.00475, 0.050, aco("ASTM A36"))
    # 1,5 · 2,5 · 1,0/4 = 0,9375 kN·m, mais o peso do degrau, perto de 0,2 kN/m: 1,25 · 0,22/8 = 0,035
    assert v.combinacao == "Concentrada de 2,5 kN"
    assert v.solicitante == pytest.approx(0.9375 + 0.035, rel=0.02)
    assert v.resistente == pytest.approx(w * 250e3 / 1.10)
    # montante: a força no eixo do corrimão, a 1,10 − 0,0211 m da mesa; vãos iguais a L; corrimão com 1,5 · 1 · L²/8
    b = _das(e, g)
    vao = abs(b["M2"].inicio[0] - b["M1"].inicio[0])
    assert montante.verificacoes[0].solicitante == pytest.approx(1.5 * 1.0 * vao * (1.10 - 0.0211), rel=1e-3)
    assert corrimao.verificacoes[0].solicitante == pytest.approx(1.5 * 1.0 * vao ** 2 / 8, rel=1e-6)
    # tubo 42,2 × 3,0: Z = (42,2³ − 36,2³)/6 = 4619 mm³
    tubo = secao("TC 42,20 × 3,00")
    assert corrimao.verificacoes[0].resistente == pytest.approx((42.2 ** 3 - 36.2 ** 3) / 6 * 1e-9 * aco("ASTM A500 Gr. B").fy * 1000 / 1.10, rel=2e-3)
    assert tubo.h == pytest.approx(0.0422) and [x.ok for x in r]


def test_processamento_traz_as_longarinas_e_as_pecas_locais():
    from estructo.aco import verificacao_edificio as ve
    from estructo.aplicacoes import pilares_do_modelo as pdm
    p, e = _com_viga()
    c = _escada(e, longarina=VIGA)
    _por(e, cj.GUARDA_CORPO, base=[c.barras["LE1"]])
    r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
    tipos = {x.tipo for x in r.perfis}
    assert {"Longarina de escada", "Travessa de escada", "Degrau de escada", "Guarda-corpo"} <= tipos
    for x in r.perfis:
        if x.tipo == "Longarina de escada":
            assert x.destravado == pytest.approx(x.comprimento)
    # travada pelos degraus: Lb é o passo deles na inclinação, com o vão inteiro repartido por igual
    m = copy.deepcopy(c)
    m.parametros["travam"] = True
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
    from estructo_ui.vista_trabalho.macros import SEM_SOLTAR, PainelMacro
    painel = PainelMacro()
    qtbot.addWidget(painel)
    for tipo in cj.TIPOS:
        painel.abrir(tipo)
        assert painel.valido() and painel.titulo.text() == tipo
        assert cj.conferir(tipo, painel.valores()) == cj.conferir(tipo, cj.padroes(tipo))
    assert SEM_SOLTAR == (cj.ESCADA, cj.GUARDA_CORPO, cj.PISO)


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


def _do_montante(e, g) -> tuple[float, float]:
    """(m de corrimão no pior montante, vão do corrimão), do relatório."""
    from estructo.aco import escadas as ed
    from estructo.aco.materiais import aco
    m, c = [x for x in ed.verificar(e, lambda _n: aco("ASTM A500 Gr. B")) if x.tipo == "Guarda-corpo"]
    assert m.elemento_id in {i for k, i in g.barras.items() if mg.e_montante(k)}
    assert c.elemento_id in {i for k, i in g.barras.items() if mg.e_corrimao(k)}
    return next(p.valor for p in m.verificacoes[0].passos if "leva" in p.simbolo), c.comprimento


def test_as_tres_linhas_do_guarda_corpo_sao_verificadas():
    _p, e = _com_viga()
    comps = (2.7, 2.7, 5.1)                                   # menos 0,15 em cada ponta: 1 vão de 2,40 m; na terceira, 2 de 2,40 m
    barras = [bm.BarraMetalica(f"B{k}", inicio=(0.0, -5.0 - 3 * k, 6.0), fim=(c, -5.0 - 3 * k, 6.0), perfil=VIGA, funcao="Viga de cobertura") for k, c in enumerate(comps)]
    e.barras_metalicas.extend(barras)
    g = _por(e, cj.GUARDA_CORPO, base=[b.id for b in barras], vao_poste=2.4)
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
    g = _por(e, cj.GUARDA_CORPO, base=[c.barras["LE1"]])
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
    assert next(p.valor for p in pior.verificacoes[0].passos if "leva" in p.simbolo) == pytest.approx(2 * vao)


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
    for alvo, chave, valor in ((c.parametros, "travam", True), (g.parametros, "horizontal", 3.0), (rodape.__dict__, "espessura", 12.5)):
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

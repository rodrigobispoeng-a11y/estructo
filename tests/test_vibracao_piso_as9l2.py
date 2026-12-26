"""AS.9l2 (D-4124): vibração do piso de steel deck, NBR 8800:2024, Anexo I. Contas à mão, com os números das seções digitados aqui."""
import math

import pytest

from estructo.aco import laje_mista as lm
from estructo.aco import vibracao_piso as vp
from tests.test_viga_mista_as9g import _piso as _galpao_com_laje

E = 2.0e8                                     # kN/m²
IB, IP, IS = 3.0e-4, 1.2e-3, 1.0e-5           # m⁴, m⁴ e m⁴/m
SEC = vp.Secundaria(9.0, 3.0, IB)
ESCRITORIO = "Escritório com divisórias baixas"


def test_modo_a_a_mao():
    """5 kN/m², b = 3 m, Lb = 9 m. δ = 15/(384E)·(5·6561/3e-4 + 27/1e-5) = 15/7,68e10·(1,0935e8 + 2,7e6) = 21,885 mm; f = 18/√21,885 = 3,848 Hz.
    Bb = 2·9·(1e-5·3/3e-4)^0,25 = 10,122 m; M = 0,5·(5000/9,81)·9·10,122 = 23 215 kg. β = 2 %."""
    r = vp.modo_a(SEC, IS, 5.0, 24.0, 0.02)
    assert r.frequencia == pytest.approx(3.848, abs=1e-3) and r.massa == pytest.approx(23_215, rel=1e-3)
    assert r.aceleracao == pytest.approx(0.55 * 750 * math.exp(-0.35 * 3.848) / (2 * 23_215 * 0.02), rel=1e-3) and r.aceleracao == pytest.approx(0.1155, abs=2e-4)


@pytest.mark.parametrize("ne, vao, flecha, da_principal", (
    # Tabela I.1: b³Lb/Ip = 27·9/1,2e-3 = 202 500 vezes 8·8 = 64, 368·27/27 = 368 e 5·256 = 1280; mais Lb⁴/Ib = 2,187e7 e b³/Is = 2,7e6; tudo ·15/7,68e10
    (2, 6.0, 1000 * (64 * 202_500 + 2.457e7) * 15 / 7.68e10, 5 * 3 * 9 * 6 ** 3 / (48 * E * IP)),
    (3, 9.0, 1000 * (368 * 202_500 + 2.457e7) * 15 / 7.68e10, 23 * 5 * 3 * 9 * 9 ** 3 / (648 * E * IP)),
    (4, 12.0, 1000 * (1280 * 202_500 + 2.457e7) * 15 / 7.68e10, 5 * 5 * 9 * 12 ** 4 / (384 * E * IP))))
def test_modo_b_a_mao(ne, vao, flecha, da_principal):
    """A massa é a média das duas, pesada pelas flechas. Bb = 10,122 m; Bp = 1,8·Lp·(Ib·Lb/(Ip·b))^0,25 = 1,8·Lp·0,75^0,25, até 2/3 de 27 m."""
    r = vp.modo_b(vp.Principal(vao, ne, IP), SEC, IS, 5.0, (24.0, 27.0), 0.02)
    assert r.frequencia == pytest.approx(18 / math.sqrt(flecha), rel=1e-6)
    kappa = {6.0: 0.5928, 9.0: 0.8892, 12.0: 1.0}[vao]
    db, dp = 15 * 6561 / (384 * E * IB), kappa * da_principal
    bp = min(1.8 * vao * 0.75 ** 0.25, 18.0)
    mb, mp = 0.5 * 5000 / 9.81 * 9 * 10.122, 0.5 * 5000 / 9.81 * vao * bp
    assert r.massa == pytest.approx((db * mb + dp * mp) / (db + dp), rel=1e-3)


def test_larguras_da_borda_e_do_limite():
    """I.2.3: na borda livre kb = 1 e Bp = 2/3·Lb; no meio, até 2/3 do piso."""
    assert vp.largura_da_secundaria(vp.Secundaria(9.0, 3.0, IB, True), IS, 24.0) == pytest.approx(5.061, abs=1e-3)
    assert vp.largura_da_secundaria(SEC, IS, 12.0) == pytest.approx(8.0)
    assert vp.largura_da_principal(vp.Principal(12.0, 4, IP, True), SEC, 27.0) == pytest.approx(6.0)
    assert vp.largura_da_principal(vp.Principal(12.0, 4, IP), SEC, 27.0) == pytest.approx(18.0)


def test_acima_de_9_hz_fica_na_de_9():
    assert vp.pico(12.0, 1e4, 0.02) == vp.pico(9.0, 1e4, 0.02) == pytest.approx(0.55 * 750 * math.exp(-3.15) / 400)


def test_inercia_da_viga_com_a_laje_a_mao():
    """W 360 × 32,9 (42,1 cm², 8358 cm⁴, 349 mm), laje de 7,5 cm sobre a fôrma de 7,5 cm, b = 2,25 m, n = 200/38 = 5,263: Ac/n = 320,63 cm².
    Do topo da laje: y = (320,63·3,75 + 42,1·32,45)/362,73 = 7,081 cm; I = 320,63·(7,5²/12 + 3,331²) + 8358 + 42,1·25,369² = 40 514 cm⁴."""
    assert vp.viga_com_laje(42.1e-4, 8358e-8, 0.349, 2.25, 0.075, 0.075) * 1e8 == pytest.approx(40_514, rel=1e-3)


def test_inercia_da_laje_sem_a_chapa_a_mao():
    """MF-75 com 15 cm: sem os dados da chapa sobra o concreto, com as nervuras pela largura média."""
    from estructo.modelo import produtos_fechamento as pr
    from estructo.modelo.catalogo_steel_deck import DadosDeck
    p = pr.PRODUTOS["MF-75"]
    bm = (lm.nervura(p, 0.15)[0] + p.rampa) / p.passo
    a1, a2 = 0.075, bm * 0.075
    y = (a1 * 0.0375 + a2 * 0.1125) / (a1 + a2)
    i = (a1 + a2) * 0.075 ** 2 / 12 + a1 * (y - 0.0375) ** 2 + a2 * (0.1125 - y) ** 2
    assert lm.inercia_sem_fissura(p, DadosDeck(), 0.15, 5.0) == pytest.approx(i / 5, rel=1e-9)


def _mezanino(**v):
    """12 × 18 m, principais a cada 9 m, secundárias de 9 m a cada 3 m."""
    from tools.bench.capturar_as9l import piso
    return piso(**v)[1]


def _da_area(e):
    (r,) = lm.do_edificio(e)
    return r, {x.nome: x for x in r.itens if x.fase == vp.FASE}


def test_so_verifica_com_o_uso_escolhido():
    r, itens = _da_area(_mezanino())
    assert not itens and not any("ibração" in t for t in (*r.notas, *r.sem_verificar))


def test_mezanino_a_mao():
    """Borda presa à fachada: ficam as secundárias de dentro e a principal do meio, V4, com ne = 4. Pesos à mão: MF-75 de 15 cm pelo volume do produto,
    revestimento de 1,0 e 10 % de 2,5 kN/m²."""
    from estructo.modelo import produtos_fechamento as pr
    e = _mezanino(vibracao=ESCRITORIO, vibracao_fachada=True)
    r, itens = _da_area(e)
    v = e.conjuntos_metalicos[-1].parametros
    p, variante = pr.do_painel({**__import__("estructo.modelo.conjuntos_metalicos", fromlist=["x"]).padroes("Steel deck e painéis"), **v})
    w = 25 * (0.15 - p.concreto) + variante.peso * pr.KN + 1.0 + 0.25
    ib = vp.viga_com_laje(42.1e-4, 8358e-8, 0.349, 2 * 9.0 / 8, 0.075, 0.075)
    from estructo.modelo import catalogo_steel_deck as ct
    laje = lm.inercia_sem_fissura(p, ct.dados(e, p.nome, "1,25 mm"), 0.15, 200 / 38)
    f_a = 18 / math.sqrt(1000 * (w + 77 * 42.1e-4 / 3) * 3 / (384 * E) * (5 * 9 ** 4 / ib + 27 / laje))
    assert itens["Frequência mínima, vigas secundárias"].limite == pytest.approx(f_a, rel=3e-3)
    assert itens["Frequência mínima, vigas secundárias"].solicitante == 3.0
    from estructo.aco.secoes import secao
    s = secao("W 610 × 140,0")
    ip = vp.viga_com_laje(s.area, s.ix, s.h, 2 * 12.0 / 8, 0.075, 0.075)
    f_b = 18 / math.sqrt(1000 * (w + 77 * (42.1e-4 / 3 + s.area / 9)) * 3 / (384 * E) * (5 * 256 * 27 * 9 / ip + 9 ** 4 / ib + 27 / laje))
    assert itens["Frequência mínima, vigas principais"].limite == pytest.approx(f_b, rel=3e-3)
    assert itens["Aceleração, vigas principais"].limite == 0.05 and [("V4" in t, "V3" in t) for t in r.notas if "das vigas principais" in t] == [(True, False)]


def test_uso_amortecimento_e_sobrecarga():
    """Tabelas I.2 e I.3: a garagem tem 1,5 %, 0,15 m/s² e nenhuma sobrecarga; forro e divisórias somam ao amortecimento."""
    def acel(**v):
        return _da_area(_mezanino(vibracao_fachada=True, **v))[1]["Aceleração, vigas secundárias"]
    a, com_forro = acel(vibracao=ESCRITORIO), acel(vibracao=ESCRITORIO, vibracao_forro=True, vibracao_divisorias="Poucas")
    assert com_forro.solicitante == pytest.approx(a.solicitante * 0.02 / 0.05)
    g, g2 = acel(vibracao="Garagem"), acel(vibracao="Garagem", sobrecarga=5.0)
    assert g.limite == 0.15 and g.solicitante == pytest.approx(g2.solicitante)
    assert acel(vibracao=ESCRITORIO, sobrecarga=5.0).solicitante != pytest.approx(a.solicitante, rel=1e-3)


def test_borda_livre_governa_sem_a_fachada():
    livre, presa = (_da_area(_mezanino(vibracao=ESCRITORIO, vibracao_fachada=f))[1] for f in (False, True))
    for nome in ("Frequência mínima, vigas secundárias", "Aceleração, vigas principais"):
        assert livre[nome].aproveitamento > presa[nome].aproveitamento


def test_frequencia_baixa_nao_ganha_aceleracao():
    """Abaixo de 3 Hz o método não vale: a área não atende pela frequência e a aceleração daquele modo não sai."""
    _p, e, _a = _galpao_com_laje(vibracao=ESCRITORIO)
    r, itens = _da_area(e)
    assert not itens["Frequência mínima, vigas principais"].ok and "Aceleração, vigas principais" not in itens and r.situacao == "Não atende"


def test_viga_principal_que_se_apoia_em_viga_nao_se_verifica():
    """Uma viga ao longo das nervuras entre V6 e V8 segura duas secundárias curtas e não chega a pilar."""
    from estructo.modelo import elementos as el
    e = _mezanino(vibracao=ESCRITORIO)
    c = e.pavimentos[-1]
    c.vigas = [v for v in c.vigas if not (v.pontos[0] == (6.0, 0.0) and v.pontos[1] == (6.0, 9.0))]
    c.vigas.append(el.Viga(nome="V20", pontos=[(3.0, 4.5), (9.0, 4.5)], perfil="W 360 × 32,9"))
    c.vigas.append(el.Viga(nome="V21", pontos=[(6.0, 0.0), (6.0, 4.5)], perfil="W 360 × 32,9"))
    r, _i = _da_area(e)
    assert any("V20" in t and "não em pilares" in t for t in r.sem_verificar)


def test_viga_de_concreto_e_espaco_irregular_saem_sem_verificar():
    e = _mezanino(vibracao=ESCRITORIO)
    vigas = {v.nome: v for v in e.pavimentos[-1].vigas}
    vigas["V7"].perfil = ""
    vigas["V9"].pontos = [(2.0, 9.0), (2.0, 18.0)]
    r, _i = _da_area(e)
    assert any("V7, que é de concreto" in t for t in r.sem_verificar) and any("espaços diferentes" in t for t in r.sem_verificar)


def test_janela_mostra_a_frequencia_do_piso_e_o_minimo():
    from estructo_ui.janelas.laje_mista import _valores
    assert _valores(lm.Item(vp.FASE, "f", 3.0, 4.853, "Hz", "")) == ("4,85 Hz", "≥ 3,00 Hz")
    assert _valores(lm.Item(vp.FASE, "a", 0.0462, 0.05, "m/s²", "")) == ("0,046 m/s²", "0,050 m/s²")


def _principal(e, pontos=((0.0, 9.0), (12.0, 9.0)), perfil="W 460 × 52,0"):
    v = next(x for x in e.pavimentos[-1].vigas if x.nome == "V4")
    v.pontos, v.perfil, v.articulacoes = [tuple(p) for p in pontos], perfil, []
    return v


COM_TUDO = dict(vibracao=ESCRITORIO, vibracao_fachada=True, vibracao_forro=True, vibracao_divisorias="Muitas, perto do meio do piso")
PRINCIPAIS = "Frequência mínima, vigas principais"


@pytest.mark.parametrize("como", ("vértice", "vigas", "barras"))
def test_principal_em_pedacos_e_uma_viga_so(como):
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import elementos as el
    from tests.test_macros_metalicas_met20d import H
    inteira, e = _mezanino(**COM_TUDO), _mezanino(**COM_TUDO)
    _principal(inteira)
    v = _principal(e)
    if como == "vértice":
        v.pontos = [(0.0, 9.0), (6.0, 9.0), (12.0, 9.0)]
    else:
        e.pavimentos[-1].vigas.remove(v)
        for k in range(4):
            a, b = (3.0 * k, 9.0), (3.0 * k + 3, 9.0)
            if como == "vigas":
                e.pavimentos[-1].vigas.append(el.Viga(nome=f"V4{k}", pontos=[a, b], perfil=v.perfil))
            else:
                e.barras_metalicas.append(bm.BarraMetalica(nome=f"B{k}", inicio=(*a, H), fim=(*b, H), perfil=v.perfil))
    certo = _da_area(inteira)[1][PRINCIPAIS]
    assert not certo.ok and _da_area(e)[1][PRINCIPAIS].limite == pytest.approx(certo.limite)


def _sem_aviso_nem_conta(e, nome="V4") -> bool:
    r, _i = _da_area(e)
    return not any("vibração" in t and nome in t for t in r.sem_verificar)


def test_principal_que_a_conta_nao_alcanca_sai_sem_verificar():
    """A área que para antes do pilar, sem um dos pilares, o pilar fora da ponta, as secundárias da mesma altura e o balanço."""
    e = _mezanino(**COM_TUDO)
    _principal(e)
    e.conjuntos_metalicos[-1].pontos = [(min(x, 11.0), y, z) for x, y, z in e.conjuntos_metalicos[-1].pontos]
    assert not _sem_aviso_nem_conta(e)
    for mudar in ("tirar", "afastar", "balanço"):
        e = _mezanino(**COM_TUDO)
        _principal(e)
        q = next(p for p in e.pilares if (round(p.x), round(p.y)) == (12, 9))
        if mudar == "tirar":
            e.pilares.remove(q)
        else:
            q.x += {"afastar": 0.35, "balanço": -3.0}[mudar]
        assert not _sem_aviso_nem_conta(e), mudar
    e = _mezanino(**COM_TUDO)
    v = _principal(e)
    e.pavimentos[-1].vigas = [x for x in e.pavimentos[-1].vigas if x.nome not in ("V9", "V10", "V11")]
    for x in e.pavimentos[-1].vigas:
        if x.nome in ("V6", "V7", "V8"):
            x.pontos, x.perfil, x.articulacoes = [x.pontos[0], (x.pontos[0][0], 18.0)], v.perfil, []
    assert not _sem_aviso_nem_conta(e, "V7")


def test_a_fachada_so_dispensa_a_viga_de_fora():
    """Duas áreas que se encontram em V4: ela não é de fachada em nenhuma das duas. As dispensadas saem com o nome."""
    import copy
    e = _mezanino(**COM_TUDO)
    _principal(e)
    a = e.conjuntos_metalicos[-1]
    b = copy.deepcopy(a)
    b.id, b.nome = a.id + "b", "PN2"
    a.pontos = [(x, min(y, 9.0), z) for x, y, z in a.pontos]
    b.pontos = [(x, max(y, 9.0), z) for x, y, z in b.pontos]
    e.conjuntos_metalicos.append(b)
    for r in lm.do_edificio(e):
        f = next(x for x in r.itens if x.nome == PRINCIPAIS)
        assert not f.ok and any(t.startswith("Presas à fachada") and "V1" in t and "V4" not in t for t in r.notas)


def test_barra_girada_sai_sem_verificar():
    from estructo.modelo import barras_metalicas as bm
    from tests.test_macros_metalicas_met20d import H
    e = _mezanino(**COM_TUDO)
    e.pavimentos[-1].vigas.remove(_principal(e))
    e.barras_metalicas.append(bm.BarraMetalica(nome="B9", inicio=(0.0, 9.0, H), fim=(12.0, 9.0, H), perfil="W 610 × 140,0", angulo=math.pi / 2))
    r, _i = _da_area(e)
    assert any("B9, que está girada" in t for t in r.sem_verificar)


def test_secundarias_que_acabam_onde_nada_se_reconhece():
    """Com V4 oblíqua, V6 e V9 acabam em cima dela, que não entra na conta: não viram uma viga de 18 m."""
    e = _mezanino(**COM_TUDO)
    _principal(e, ((0.0, 8.0), (12.0, 10.0)))
    for x in e.pavimentos[-1].vigas:
        if x.nome in ("V6", "V7", "V8"):
            x.pontos = [x.pontos[0], (x.pontos[0][0], 9.0)]
    r, itens = _da_area(e)
    assert any("V6 e V9" in t for t in r.sem_verificar) and not any("V6" in t for t in r.notas)


def test_a_laje_que_passa_da_viga_afasta_a_fachada():
    """A área que segue 1 m além de V2, e a outra área que só pega parte do vão de V4: nenhuma das duas se dispensa."""
    import copy

    def presas(e):
        return [t for r in lm.do_edificio(e) for t in r.notas if t.startswith("Presas à fachada")]
    e = _mezanino(**COM_TUDO)
    a = e.conjuntos_metalicos[-1]
    assert "V2" in presas(e)[0]
    a.pontos = [(13.2 if x > 6 else x, y, z) for x, y, z in a.pontos]
    assert "V2" not in presas(e)[0] and "V1" in presas(e)[0]
    e = _mezanino(**COM_TUDO)
    a = e.conjuntos_metalicos[-1]
    b = copy.deepcopy(a)
    b.id, b.nome = a.id + "b", "PN2"
    a.pontos, b.pontos = [(x, min(y, 9.0), z) for x, y, z in a.pontos], [(min(x, 5.0), max(y, 9.0), z) for x, y, z in b.pontos]
    e.conjuntos_metalicos.append(b)
    assert "V4" not in presas(e)[0]


def test_secundaria_em_pedacos_mais_alta_que_a_principal_em_pedacos():
    from estructo.modelo import elementos as el
    e = _mezanino(**COM_TUDO)
    e.pavimentos[-1].vigas.remove(_principal(e))
    e.pavimentos[-1].vigas += [el.Viga(nome=f"V4{k}", pontos=[(3.0 * k, 9.0), (3.0 * k + 3, 9.0)], perfil="W 200 × 15,0") for k in range(4)]
    r, _i = _da_area(e)
    assert any("V6 e V9" in t for t in r.sem_verificar) and not any("V6 e V9" in t for t in r.notas)

"""PRE.8: painéis alveolares na laje. As medidas esperadas são contas à mão sobre uma laje de 7 × 5 m entre eixos, com vigas de
30 cm e pilares de 40 × 40 cm nos cantos: entre as faces sobram 6,70 × 4,70 m."""
import copy
import math
import struct

import pytest

from estructo.modelo import alveolares as al
from estructo.modelo import comandos as cm
from estructo.modelo.elementos import Abertura, Laje, Viga
from estructo.modelo.pre_moldado import PRE_MOLDADA

LAJE = [(0.0, 0.0), (7.0, 0.0), (7.0, 5.0), (0.0, 5.0)]
VIGAS = [[(-0.15, -0.15), (7.15, -0.15), (7.15, 0.15), (-0.15, 0.15)], [(-0.15, 4.85), (7.15, 4.85), (7.15, 5.15), (-0.15, 5.15)],
         [(-0.15, -0.15), (0.15, -0.15), (0.15, 5.15), (-0.15, 5.15)], [(6.85, -0.15), (7.15, -0.15), (7.15, 5.15), (6.85, 5.15)]]
PILARES = [[(x - 0.2, y - 0.2), (x + 0.2, y - 0.2), (x + 0.2, y + 0.2), (x - 0.2, y + 0.2)] for x in (0.0, 7.0) for y in (0.0, 5.0)]

FIXA = al.CriteriosPaineis(ate=al.ENTRADA)         # 10 cm em cada viga; o padrão, até o eixo, está em test_apoio_e_ajustes_pre8d


def secao(largura=1.20, altura=0.20):
    return al.secao_por_medidas("Teste 20", largura, altura, 6, 0.15, 0.14)


def caixa(p):
    xs, ys = [q[0] for q in p.contorno], [q[1] for q in p.contorno]
    return tuple(round(v, 6) for v in (min(xs), min(ys), max(xs), max(ys)))


def test_propriedades_da_secao_vazada():
    """Retângulo de 100 × 20 com um furo de 40 × 10 a meia altura e capa de 5: A = 2000 − 400 + 500 = 2100 cm²;
    y = (1600·10 + 500·22,5)/2100 = 12,97619; I = 100·20³/12 − 40·10³/12 + 100·5³/12 + 1600·2,97619² + 500·9,52381²."""
    s = al.SecaoPainel("r", "", [(0, 0), (1.0, 0), (1.0, 0.2), (0, 0.2)], [[(0.3, 0.05), (0.7, 0.05), (0.7, 0.15), (0.3, 0.15)]])
    a, y, i = al.propriedades(s, 0.05)
    assert a == pytest.approx(0.21) and y == pytest.approx(27250 / 2100 / 100)
    na_mao = 100 * 20 ** 3 / 12 - 40 * 10 ** 3 / 12 + 100 * 5 ** 3 / 12 + 1600 * (27250 / 2100 - 10) ** 2 + 500 * (22.5 - 27250 / 2100) ** 2
    assert i == pytest.approx(na_mao * 1e-8)
    assert al.peso_do_painel(s, 25.0) == pytest.approx(4.0)         # 0,16 m² × 25 / 1 m
    f = al.forma_equivalente(s)
    assert (f.intereixo_x - f.vazio_inferior_x) * f.altura == pytest.approx(0.16)


def test_larguras_da_sobra():
    c = al.CriteriosPaineis()
    assert al.larguras(6.0, 1.2, c) == [(1.2, 1)] * 5
    assert [(round(b, 6), t) for b, t in al.larguras(6.2, 1.2, c)] == [(1.2, 1)] * 5 + [(0.2, 0)]         # faixa no local
    assert [(round(b, 6), t) for b, t in al.larguras(6.7, 1.2, c)] == [(1.2, 1)] * 5 + [(0.7, 1)]         # um cortado
    assert [(round(b, 6), t) for b, t in al.larguras(6.3, 1.2, c)] == [(1.2, 1)] * 4 + [(0.75, 1)] * 2    # 30 cm: dois de 75
    inicio = al.CriteriosPaineis(lado=al.INICIO)
    assert [round(b, 6) for b, _t in al.larguras(6.7, 1.2, inicio)] == [0.7] + [1.2] * 5


def test_paineis_no_menor_vao():
    """6,70 m de largura: cinco painéis de 1,20 e um de 0,70; cada um com 4,70 + 2 × 0,10 = 4,90 m."""
    assert al.angulo_do_menor_vao(LAJE, VIGAS) == 90.0
    paineis, faixas = al.distribuir(LAJE, 1.20, 90.0, FIXA, vigas=VIGAS, pilares=PILARES)
    assert len(paineis) == 6 and not faixas
    # a 90° o eixo y dos painéis aponta para −x: o primeiro encosta na viga da direita
    assert caixa(paineis[0]) == (5.65, 0.05, 6.85, 4.95)
    assert caixa(paineis[-1]) == (0.15, 0.05, 0.85, 4.95)
    assert (paineis[-1].corte_0, paineis[-1].corte_1) == (0.0, 0.7)
    m = al.medidas(paineis[1], 90.0, al._uniao(VIGAS))
    assert m.comprimento == pytest.approx(4.90) and m.largura == pytest.approx(1.20) and m.apoios == pytest.approx((0.10, 0.10))
    # canto: o pilar entra 5 cm além da face da viga, mais 1 cm de folga; o recorte vai de y = 0,05 a 0,21
    dois_recortes = 2 * 0.06 * 0.16
    assert al.medidas(paineis[0], 90.0).area == pytest.approx(1.20 * 4.90 - dois_recortes, abs=1e-5)
    assert al.medidas(paineis[2], 90.0).area == pytest.approx(1.20 * 4.90, abs=1e-5)


def test_faixa_concretada_no_local():
    """Painel de 1,25 na laje de 6,45 m livres: cinco (6,25) e 20 cm de concreto no local entre as faces das vigas."""
    laje = [(0, 0), (6.75, 0), (6.75, 5.0), (0, 5.0)]
    vigas = [VIGAS[0], VIGAS[1], VIGAS[2], [(6.60, -0.15), (6.90, -0.15), (6.90, 5.15), (6.60, 5.15)]]
    paineis, faixas = al.distribuir(laje, 1.25, 90.0, FIXA, vigas=vigas)
    assert len(paineis) == 5 and len(faixas) == 1
    from shapely.geometry import Polygon
    assert Polygon(faixas[0]).area == pytest.approx(0.20 * 4.70, abs=1e-5)


def test_abertura_recorta_o_painel():
    """Abertura de 60 × 100 cm na borda de um painel recorta; a que atravessa a largura parte o painel e deixa pontas soltas."""
    paineis, _f = al.distribuir(LAJE, 1.20, 0.0, FIXA, vazios=[[(3.0, 0.15), (4.0, 0.15), (4.0, 0.75), (3.0, 0.75)]], vigas=VIGAS)
    assert al.medidas(paineis[0], 0.0).area == pytest.approx(1.20 * 6.90 - 0.60, abs=1e-5)
    paineis, _f = al.distribuir(LAJE, 1.20, 0.0, FIXA, vazios=[[(3.0, 0.15), (4.0, 0.15), (4.0, 1.35), (3.0, 1.35)]], vigas=VIGAS)
    uniao = al._uniao(VIGAS)
    assert [al.medidas(p, 0.0, uniao).apoios for p in paineis[:2]] == [pytest.approx((0.10, 0.0)), pytest.approx((0.0, 0.10))]


def edificio_com_laje():
    from tests.test_peca_pre_moldada_pre4 import portico
    projeto, e = portico(xs=(0.0, 7.0))
    pav = e.pavimentos[1]
    assert e.tipo_estrutura == PRE_MOLDADA
    pav.vigas = [Viga(nome, pontos=pts, b=0.30, h=0.50) for nome, pts in
                 (("V1", [(0, 0), (7, 0)]), ("V2", [(0, 5), (7, 5)]), ("V3", [(0, 0), (0, 5)]), ("V4", [(7, 0), (7, 5)]))]
    pav.lajes = [Laje("L1", contorno=list(LAJE), espessura=0.12)]
    return projeto, e, pav


def test_comando_distribui_grava_e_desfaz(tmp_path):
    from estructo.modelo import arquivo
    projeto, e, pav = edificio_com_laje()
    h = cm.Historico(projeto)
    laje = pav.lajes[0]
    h.executar(al.distribuir_nas_lajes(e, [laje.id], secao(), 0.05, criterios=FIXA))
    laje = pav.lajes[0]
    assert laje.tipo == "Alveolar" and laje.espessura == pytest.approx(0.25) and len(laje.nervura.paineis) == 6
    arquivo.salvar(projeto, tmp_path / "x.estructo")
    assert arquivo.abrir(tmp_path / "x.estructo").edificios[0].pavimentos[1].lajes[0].nervura == laje.nervura
    h.desfazer()
    assert pav.lajes[0].tipo == "Maciça" and pav.lajes[0].nervura is None


def test_abertura_nova_redistribui_na_mesma_acao():
    projeto, e, pav = edificio_com_laje()
    h = cm.Historico(projeto)
    h.executar(al.distribuir_nas_lajes(e, [pav.lajes[0].id], secao(), 0.05, criterios=FIXA))
    antes = copy.deepcopy(pav.lajes[0].nervura.paineis)
    furo = Abertura("S1", laje_id=pav.lajes[0].id, contorno=[(3.0, 2.0), (3.6, 2.0), (3.6, 2.6), (3.0, 2.6)])
    h.executar(cm.criar(e, furo, pav.id))
    area = sum(al.medidas(p, 90.0).area for p in antes) - sum(al.medidas(p, 90.0).area for p in pav.lajes[0].nervura.paineis)
    assert area == pytest.approx(0.36, abs=1e-5)
    h.desfazer()
    assert pav.lajes[0].nervura.paineis == antes


def test_so_no_edificio_pre_moldado():
    _p, e, pav = edificio_com_laje()
    e.tipo_estrutura = "Moldada no local"
    with pytest.raises(cm.ComandoRecusado, match="pré-moldado"):
        al.distribuir_nas_lajes(e, [pav.lajes[0].id], secao(), 0.05, criterios=FIXA)


def test_espelhar_e_girar_levam_os_paineis():
    projeto, e, pav = edificio_com_laje()
    cm.Historico(projeto).executar(al.distribuir_nas_lajes(e, [pav.lajes[0].id], secao(), 0.05, criterios=FIXA))
    laje = copy.deepcopy(pav.lajes[0])
    cm._espelhar_objeto(laje, (0.0, 0.0), (0.0, 1.0))                   # x → −x: 90° continua 90°, com o y dos painéis trocado
    assert math.cos(math.radians(laje.nervura.angulo)) == pytest.approx(0.0, abs=1e-9)
    assert caixa(laje.nervura.paineis[-1]) == (-0.85, 0.05, -0.15, 4.95)
    assert laje.nervura.paineis[-1].corte_0 == pytest.approx(0.5)
    cm._girar_objeto(laje, (0.0, 0.0), math.pi / 2)
    assert laje.nervura.angulo % 180 == pytest.approx(0.0, abs=1e-6)


@pytest.mark.parametrize("medidas", [(1.2, 0.2, 6, 0.15, 0.18), (1.2, 0.2, 9, 0.15, 0.14), (0.0, 0.2, 6, 0.15, 0.14)])
def test_secao_impossivel_e_recusada(medidas):
    with pytest.raises(ValueError):
        al.secao_por_medidas("x", *medidas)


def _dwg(pontos) -> bytes:
    """DWG R10 mínimo, só com os vértices (tipo 20) da poligonal no nível 0."""
    ents = b"".join(struct.pack("<BBHHH2d", 20, 0, 24, 0, 0, x, y) for x, y in pontos)
    return (b"AC1006".ljust(0x14, b"\0") + struct.pack("<2i", 0x40, 0x40 + len(ents))).ljust(0x40, b"\0") + ents


def test_secao_do_desenho_fecha_a_fresta_do_alveolo(tmp_path):
    """Seção de 100 × 20 com um alvéolo de 40 × 10 ligado ao fundo por uma fresta de 1 mm; a origem do desenho não importa."""
    from estructo.tqs import secoes_lajes as sl
    volta = [(0, 0), (49.95, 0), (49.95, 5), (30, 5), (30, 15), (70, 15), (70, 5), (50.05, 5), (50.05, 0), (100, 0), (100, 20), (0, 20)]
    pasta = tmp_path / "SECOES" / "LAJES" / "FABRICA"
    pasta.mkdir(parents=True)
    (pasta / "LX200.DWG").write_bytes(_dwg([(x + 500, y - 300) for x, y in volta]))
    (pasta / "PI.DWG").write_bytes(_dwg([(0, 0), (100, 0), (100, 20), (0, 20)]))               # sem alvéolo: não é alveolar
    (pasta / "RUIM.DWG").write_bytes(b"nada")
    secoes, avisos = sl.catalogo(tmp_path)
    assert [(s.fabricante, s.nome, s.largura, s.altura, len(s.alveolos)) for s in secoes] == [("FABRICA", "LX200", 1.0, 0.2, 1)]
    assert secoes[0].area == pytest.approx(0.16, abs=1e-5) and len(avisos) == 1


# --- 3D, peso, grelha, posições, desenho e tela --------------------------------------------------------------------------
def com_paineis(b_h=(0.30, 0.50)):
    from estructo.modelo.elementos import CargaAplicada
    projeto, e, pav = edificio_com_laje()
    pav.lajes[0].cargas = [CargaAplicada("Permanente", 1.0), CargaAplicada("Variável", 3.0)]
    cm.Historico(projeto).executar(al.distribuir_nas_lajes(e, [pav.lajes[0].id], secao(), 0.05, criterios=FIXA))
    return projeto, e, pav


def area_da_secao_na_mao():
    """120 × 20 com os lados chanfrados 2 cm na metade de cima, menos 6 alvéolos de 15 × 14: polígono de 24 lados inscrito num círculo de
    7 cm mais o miolo de 1 × 14·cos(7,5°)."""
    corpo = 1.20 * 0.20 - 2 * (0.02 * 0.10 - 0.02 * 0.02 / 2)
    circulo = 24 / 2 * 0.07 ** 2 * math.sin(2 * math.pi / 24)
    return corpo - 6 * (circulo + 0.01 * 0.14 * math.cos(math.radians(7.5)))


def test_volume_do_painel_no_3d():
    from estructo.geometria import solidos as so
    _p, e, pav = com_paineis()
    solidos = so.solidos_da_laje_na_vista(e, pav.lajes[0], pav.id)
    capa, = [s for s in solidos if s.tipo == "Laje"]
    paineis = [s for s in solidos if s.tipo == "Painel"]
    assert len(paineis) == 6 and all((s.z0, s.z1) == pytest.approx((3.75, 3.95)) for s in paineis)
    assert capa.volume == pytest.approx(35.0 * 0.05) and capa.z1 == pytest.approx(4.0)
    assert paineis[1].volume == pytest.approx(area_da_secao_na_mao() * 4.90, rel=1e-6)


def test_peso_proprio_da_laje():
    """Entre as faces, 6,70 × 4,70 m menos os cantos de 5 × 5 cm dos dois pilares do pórtico; painel de área conhecida mais 5 cm de capa."""
    from estructo.cargas import somatorios as sm
    projeto, e, pav = com_paineis()
    livre = 6.70 * 4.70 - 2 * 0.05 ** 2
    esperado = 25.0 * livre * (area_da_secao_na_mao() / 1.20 + 0.05)
    peso = sum(p.total for p in sm.somar(projeto, e, pav.id).parcelas if p.caso == "PP" and p.elemento_id == pav.lajes[0].id)
    assert peso == pytest.approx(esperado, rel=1e-4)


def test_grelha_so_leva_carga_as_vigas_em_que_o_painel_apoia():
    from estructo.vigas import processamento as vp
    projeto, e, pav = com_paineis()
    s = vp.resolver_grelha(projeto, e, pav.id).snapshot
    nos = {n.id: n for n in s.nos}
    barras = [b for b in s.barras if b.tipo == "grelha_laje"]
    pontas = [(nos[b.no_i], nos[b.no_j]) for b in barras]
    assert barras and all(abs(a.x - b.x) < 1e-6 for a, b in pontas)                   # só na direção dos painéis
    assert all(0.15 < a.x < 6.85 for a, _b in pontas)                                 # nenhuma encosta nas vigas paralelas
    assert min(min(a.y, b.y) for a, b in pontas) == pytest.approx(0.0, abs=0.16)
    linhas = {round(a.x, 3) for a, _b in pontas}
    assert len(linhas) == 6                                                           # uma por painel


def test_laje_sai_nao_verificada():
    from estructo.lajes import processamento as lpr
    projeto, e, pav = com_paineis()
    res, = lpr.processar_pavimento(projeto, e, pav.id).lajes.values()
    assert "NÃO VERIFICADA" in res.erro and "tabela do fabricante" in res.erro


def test_posicoes_dos_paineis():
    """Seis painéis: o de canto direito tem dois recortes de pilar, quatro são iguais e o último tem 70 cm."""
    from estructo.modelo import pecas_alveolares as pal
    _p, e, pav = com_paineis()
    a, b, c = pal.posicoes(e)
    assert [(p.nome, p.quantidade, round(p.largura, 3), p.inteiro) for p in (a, b, c)] == \
        [("LA1", 1, 1.2, False), ("LA2", 4, 1.2, True), ("LA3", 1, 0.7, False)]
    assert pal.nomes(e, pav.id)[pav.lajes[0].id] == ["LA1", "LA2", "LA2", "LA2", "LA2", "LA3"]
    assert b.peso == pytest.approx(25.0 * area_da_secao_na_mao() * 4.90, rel=1e-6)
    assert a.volume < b.volume and sum(p.area for p in c.secao_cortada()) < c.secao.area


def test_avisos_do_painel():
    from estructo.modelo import pecas_alveolares as pal
    projeto, e, pav = com_paineis()
    codigos = dict(pal.avisos(e, projeto.criterios))
    assert "PRE-35" in codigos and "PRE-33" not in codigos and "PRE-31" not in codigos
    assert "LA2 na L1" in codigos["PRE-34"]                                   # viga retangular, sem aba nem capa: entra na peça
    pav.vigas = [v for v in pav.vigas if v.nome != "V1"]                      # sem a viga da ponta
    assert "LA2 na L1" in dict(pal.avisos(e, projeto.criterios))["PRE-33"]


def test_desenho_do_painel():
    from estructo.aplicacoes import detalhar
    projeto, e, _pav = com_paineis()
    docs, avisos = detalhar._pecas(projeto, e)
    docs = [d for d in docs if d.aplicacao["tipo"] == "painel_alveolar"]
    assert [d.nome for d in docs] == ["LA1", "LA2", "LA3"] and not avisos
    textos = [[o.anotacao.texto for o in d.objetos if o.anotacao is not None] for d in docs]
    assert {"PAINEL Teste 20", "490", "120", "4X", "L1 (4×)"} <= set(textos[1])
    # recorte do canto (os pilares do pórtico ficam só em y = 0): 5 cm do pilar além da face mais 1 de folga; no comprimento, 10 de apoio mais 5 e 1
    assert {"6", "114", "474", "16"} <= set(textos[0])
    assert any("NÃO VERIFICADO" in x for x in textos[0]) and any("70 cm dos 120 cm" in x for x in textos[2])
    titulo, = [o.anotacao for o in docs[0].objetos if o.anotacao is not None and o.anotacao.texto == "LA1"]
    assert titulo.altura_texto == 4.0


def test_botao_janela_e_planta(qtbot, monkeypatch):
    from estructo.tqs import secoes_lajes
    from estructo_ui import paineis_planta as pap
    from estructo_ui.janelas import paineis_alveolares as jpa
    from tests.test_peca_pre_moldada_tela_pre4 import _janela_com
    projeto, _e, pav = edificio_com_laje()
    j = _janela_com(qtbot, projeto)
    monkeypatch.setattr(secoes_lajes, "catalogo", lambda pasta: ([secao()], []))
    monkeypatch.setattr(pap, "gravar_secoes", lambda secoes: None)
    monkeypatch.setattr(pap, "secoes_do_usuario", lambda: [])

    def distribuir(janela):
        janela.tabela.selectRow(0)
        janela._sair()
        return janela.result()
    monkeypatch.setattr(jpa.JanelaPaineis, "exec", distribuir)
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    j.barra_topo.pavimento.setCurrentIndex(j.barra_topo.pavimento.findData(pav.id))
    assert pap.abrir(j)
    planta = j._planta_de_trabalho()
    planta.lajes_enchimento = [pav.lajes[0].id]
    planta.concluir_enchimento()
    assert pav.lajes[0].tipo == "Alveolar" and len(pav.lajes[0].nervura.paineis) == 6
    j._selecionar_do_3d([pav.lajes[0].id])
    j._aplicar_propriedades({"nervura_angulo": 0.0})
    assert pav.lajes[0].nervura.angulo == 0.0 and len(pav.lajes[0].nervura.paineis) == 4        # 4,70 m: três e um de 1,10


# --- casos da revisão ----------------------------------------------------------------------------------------------------
def test_abertura_na_junta_dos_paineis_nao_deixa_tira():
    """A borda da abertura coincide com a junta: o painel some naquele trecho, sem contorno que se cruza."""
    import random

    from estructo.geometria import poligonos as pg
    sorteio = random.Random(8)
    casos = [(3.25, 0.15, 4.45, 1.00), (3.45, 0.05, 4.45, 4.95), (0.85, 0.15, 2.54, 2.06)]
    for _k in range(300):
        x, y = sorteio.randrange(15, 600) / 100, sorteio.randrange(15, 400) / 100
        casos.append((x, y, x + sorteio.randrange(10, 200) / 100, y + sorteio.randrange(10, 200) / 100))
    for x0, y0, x1, y1 in casos:
        paineis, _f = al.distribuir(LAJE, 1.20, 90.0, FIXA, vazios=[[(x0, y0), (x1, y0), (x1, y1), (x0, y1)]], vigas=VIGAS, pilares=PILARES)
        assert not [p for p in paineis if pg.problemas_poligono(p.contorno)], (x0, y0, x1, y1)


def _linhas_da_laje(projeto, e, pav):
    from estructo.vigas import processamento as vp
    pr = vp.resolver_grelha(projeto, e, pav.id)
    nos = {n.id: n for n in pr.snapshot.nos}
    linhas = {}
    for b in pr.snapshot.barras:
        if b.tipo == "grelha_laje":
            linhas.setdefault(round(nos[b.no_i].x, 3), []).append((b, sorted((nos[b.no_i].y, nos[b.no_j].y))))
    return pr, linhas


def test_furo_no_eixo_nao_corta_a_linha_do_painel_inteiro():
    """Furo de 30 × 60 cm no meio do segundo painel (4,45 a 5,65): a linha passa ao lado, de viga a viga."""
    projeto, e, pav = com_paineis()
    furo = Abertura("S1", laje_id=pav.lajes[0].id, contorno=[(4.90, 2.0), (5.20, 2.0), (5.20, 2.6), (4.90, 2.6)])
    cm.Historico(projeto).executar(cm.criar(e, furo, pav.id))
    _pr, linhas = _linhas_da_laje(projeto, e, pav)
    assert len(linhas) == 6
    do_painel, = [x for x in linhas if 4.45 < x < 5.65]
    assert not 4.90 < do_painel < 5.20
    trechos = sorted(t for _b, t in linhas[do_painel])
    assert all(a[1] == pytest.approx(b[0], abs=1e-6) for a, b in zip(trechos, trechos[1:]))


def test_cada_linha_leva_a_largura_do_painel():
    projeto, e, pav = com_paineis()
    pr, linhas = _linhas_da_laje(projeto, e, pav)
    assert "K4-CORRECAO" not in {d.codigo for d in pr.snapshot.diagnosticos}
    larguras = [round(max(b.largura_tributaria for b, _t in linhas[x]), 3) for x in sorted(linhas)]
    assert larguras == [0.70] + [1.20] * 5


def test_corte_do_painel_ao_lado_de_viga_interna():
    """Viga interna de 30 em x = 3,00: o painel entre 2,05 e 2,85 tem 80 cm e perde 40 de um lado."""
    interna = [(2.85, -0.15), (3.15, -0.15), (3.15, 5.15), (2.85, 5.15)]
    paineis, _f = al.distribuir(LAJE, 1.20, 90.0, FIXA, vigas=[*VIGAS, interna])
    for p in paineis:
        x0, _y0, x1, _y1 = caixa(p)
        assert p.corte_1 - p.corte_0 == pytest.approx(x1 - x0, abs=1e-5)
    p, = [p for p in paineis if caixa(p)[2] == 2.85]
    assert (p.corte_0, p.corte_1) == pytest.approx((0.4, 1.2))


def test_espelhar_pelo_comando_leva_o_painel_cortado():
    projeto, e, pav = com_paineis()
    h = cm.Historico(projeto)
    ids = [pav.lajes[0].id, *(v.id for v in pav.vigas)]
    h.executar(cm.espelhar(e, ids, (3.5, 0.0), (3.5, 1.0), apagar_originais=True))
    cortado, = [p for p in pav.lajes[0].nervura.paineis if p.corte_1 - p.corte_0 < 1.0]
    assert caixa(cortado) == (6.15, 0.05, 6.85, 4.95)


def test_repeticao_com_capa_propria_tambem_e_recortada():
    from estructo.modelo import pavimento_tipo as pt
    from estructo.modelo import pecas_alveolares as pal
    projeto, e, pav = com_paineis()
    pav.repeticoes = 2
    laje = pav.lajes[0]
    nervura = copy.deepcopy(laje.nervura)
    nervura.capa = 0.10
    h = cm.Historico(projeto)
    h.executar(pt.alterar_ocorrencia(e, laje.id, pav.id, 2, nervura=nervura, espessura=0.30))
    h.executar(cm.criar(e, Abertura("S1", laje_id=laje.id, contorno=[(3.0, 2.0), (3.6, 2.0), (3.6, 2.6), (3.0, 2.6)]), pav.id))
    laje = pav.lajes[0]
    areas = [sum(al.medidas(p, 90.0).area for p in pt.ler(laje, pav.id, k).nervura.paineis) for k in (1, 2)]
    assert areas[0] == pytest.approx(areas[1]) and pt.ler(laje, pav.id, 2).nervura.capa == 0.10
    posicoes = pal.posicoes(e)
    assert sum(p.quantidade for p in posicoes) == 12 and posicoes[0].capas == {0.05, 0.10}


def test_recusas_de_capa_fina_e_de_nervurada_misturada():
    from estructo.modelo import comandos_modelador as cmod
    from estructo.modelo import enchimentos as en
    _p, e, pav = com_paineis()
    ident = pav.lajes[0].id
    with pytest.raises(cm.ComandoRecusado, match="3 cm"):
        al.distribuir_nas_lajes(e, [ident], secao(), 0.029)
    with pytest.raises(cm.ComandoRecusado, match="alveolar"):
        en.alterar_nervura(e, [ident], angulo=0.0)
    with pytest.raises(cm.ComandoRecusado, match="alveolar"):
        cmod.copiar_forma_nervura(e, ident, [ident])

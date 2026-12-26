"""K.9b5 (D-116): modelo da escada (lisa, plissada, espinha de peixe, em balanço).

Volumes à mão no lance do K.9b1 (L = 1,96, b = 1,20, h = 0,10, e = 0,175, p = 0,28, 1/cos α = 1,179247642):
- Plissada: dobra h × (e + p) = 0,1 × 0,455 = 0,0455 m² por degrau; 7 degraus × 0,0455 × 1,20 = 0,3822 m³ (igual a
  h (e + p)/p × L × b = 0,1625 × 2,352).
- Viga 20 × 40 (espinha e balanço): 0,2 × 0,4 × 1,96 × 1,179247642 = 0,1568 × 1,179247642 = 0,184906030 m³.
- Balanço: placas 0,1 × 1,96 × 1,20 = 0,2352; soma 0,420106030 m³.
- Espinha de peixe, degraus maciços (decisão do Eng. Rodrigo em 12/11/2026 14h58): 7 blocos de 0,175 × 0,28 × 1,20 =
  0,0588 m³ = 0,4116 m³ (= e × L × b); soma 0,596506030 m³.
Cargas no caso do K.9b2 (E1 de (0; 1,50) a (4; 1,50), u = (1; 0), largura 1,20, 1/cos α = 1,045843708), balanço com a
viga 20 × 40 à esquerda (faixa de y = 2,10 a 2,30; braço do meio da largura ao eixo da viga t = 0,70):
- PP: placas 0,1 × 4 × 1,2 = 0,48; viga 0,2 × 0,4 × 4 × 1,045843708 = 0,334669987; 0,814669987 m³ × 25 = 20,36674968 kN;
  metade 10,18337484 kN em cada ponta, na linha da viga; momento t × metade = 7,128362388 kN·m em torno de u.
- Revestimento 1,0 × 4,80 = 4,80 kN; metade 2,40; momento 1,68 kN·m.
"""
import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import escadas as ae
from estructo.analitico import grelha
from estructo.geometria import solidos
from estructo.modelo import ERRO, validar
from estructo.modelo import elementos as el
from estructo.modelo import escadas as esc

from test_escada_k9b1 import _com_escada
from test_escada_k9b2 import _caso as caso_k9b2
from test_escada_k9b2 import _da_escada

pytestmark = pytest.mark.usefixtures("escada_em_projecao")   # D-1676: oráculos na projeção horizontal


@pytest.mark.parametrize("tipo, volume", [("Lisa", 0.483159045), ("Plissada", 0.3822),
                                          ("Espinha de peixe", 0.596506030), ("Balanço", 0.420106030)])
def test_volume_por_tipo(tipo, volume):
    proj, _ed, _tipo, e1 = _com_escada()
    e1.tipo = tipo
    e1.degraus_com_espelho = True if tipo == "Espinha de peixe" else None   # K.10g: maciço = com espelho
    assert esc.volume(e1) == pytest.approx(volume, rel=1e-8)
    # o lance de 10 cm fica abaixo do mínimo da plissada (12 cm, decisão de 12/11/2026 14h58): o volume é só geometria
    erros = [p for p in validar(proj) if p.severidade == ERRO and "escadas" in p.caminho
             and ".consistencia." not in p.caminho]   # K.10f: os apoios por tipo (C-09/C-10) são de outro teste
    assert [p.mensagem for p in erros] == (["E1: a escada plissada precisa de pelo menos 12 cm de espessura."]
                                           if tipo == "Plissada" else [])


def test_validacao_do_tipo():
    proj, _ed, _tipo, e1 = _com_escada()
    e1.tipo = "Caracol"                     # K.9d4: a helicoidal passou a existir no modelo
    assert any("tipo de escada" in p.mensagem for p in validar(proj) if p.severidade == ERRO)
    e1.tipo, e1.viga_b = "Balanço", 0.0
    assert any("b e h positivos" in p.mensagem for p in validar(proj) if p.severidade == ERRO)


def test_linha_das_pontas_na_viga():
    _proj, ed, _tipo, e1 = caso_k9b2()
    e1.tipo = "Espinha de peixe"
    pe = next(p for p in ae.pontas(ed) if p.ponta == "pé")
    assert sorted(pe.pontos) == [pytest.approx((0.0, 1.4)), pytest.approx((0.0, 1.6))] and pe.braco_torcao == 0.0
    e1.tipo = "Balanço"
    pe = next(p for p in ae.pontas(ed) if p.ponta == "pé")
    assert sorted(pe.pontos) == [pytest.approx((0.0, 2.1)), pytest.approx((0.0, 2.3))]
    assert pe.braco_torcao == pytest.approx(0.70)


def test_balanco_forca_e_momento_nas_pontas():
    proj, ed, tipo, e1 = caso_k9b2()
    e1.tipo = "Balanço"
    for g, viga in ((cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, tipo.id, nivel=1), tipo.id), "VE1"),
                    (cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, tipo.id), tipo.id), "V3")):
        soma, alvos = _da_escada(g)
        assert soma == pytest.approx({"PP": 10.18337484, "Permanente": 2.40}, rel=1e-6) and alvos == {viga}
        momentos = {c.caso: c.momento for c in g.cargas_concentradas if c.origem[0].elemento_id == "E1"}
        assert momentos["PP"] == pytest.approx((7.128362388, 0.0, 0.0), rel=1e-6)
        assert momentos["Permanente"] == pytest.approx((1.68, 0.0, 0.0), rel=1e-6)
        assert "K9-ESCADA-TORCAO" in {d.codigo for d in g.diagnosticos}


def test_lisa_sem_momento_e_solidos_por_tipo():
    proj, ed, tipo, e1 = caso_k9b2()
    g = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, tipo.id), tipo.id)
    assert not [c for c in g.cargas_concentradas if c.origem[0].elemento_id == "E1"]
    n = {}
    for t in ("Lisa", "Plissada", "Espinha de peixe", "Balanço"):
        e1.tipo = t
        n[t] = len(solidos.solidos_da_escada(ed, e1, tipo.id))
    # K.9b8: degraus + 1 viga; K.10k: a espinha sem espelho (padrão) tem mais 7 triângulos de ligação
    assert n == {"Lisa": 1, "Plissada": 14, "Espinha de peixe": 15, "Balanço": 8}
    assert len(esc.linhas_da_planta(e1)) == 6 + 3 + 4          # degraus, seta, faces e pontas da viga do balanço


@pytest.mark.parametrize("h, erro", [(0.10, True), (0.119, True), (0.12, False), (0.15, False)])
def test_espessura_minima_da_plissada(h, erro):
    """Decisão do Eng. Rodrigo em 12/11/2026 14h58: plissada com pelo menos 12 cm; a lisa de 10 cm continua válida."""
    e = el.Escada("E1", pontos=[(0.0, 0.0), (1.96, 0.0)], espessura=h, espelho=0.175, piso=0.28, desnivel_inicio=1.40,
                  tipo="Plissada")
    msgs = [p.mensagem for p in el.validar_escada(e, "e") if p.severidade == ERRO]
    assert any("pelo menos 12 cm" in m for m in msgs) is erro
    e.tipo = "Lisa"
    assert not any("pelo menos 12 cm" in p.mensagem for p in el.validar_escada(e, "e"))


def test_espinha_de_peixe_degrau_macico_no_3d():
    """Cada degrau é um bloco cheio de altura e (0,175). K.9b8 (pedido de 13/11/2026): a viga é inclinada, de fundo
    reto, um sólido só: topo na reta z = pé + s·e/p (o fundo de cada degrau no começo dele), altura vertical
    h_v/cos α = 0,40 × 1,179247642 = 0,4716991; volume b·h_v·L/cos α = 0,20 × 0,40 × 1,96 × 1,179247642 = 0,1849060 m³
    (`escadas.volume_da_viga`)."""
    proj, ed, tipo, e1 = _com_escada()
    e1.tipo = "Espinha de peixe"
    e1.degraus_com_espelho = True      # K.10g: o maciço é o «com espelho» (o padrão passou a ser sem espelho)
    prismas = {p.id.split(":")[-1]: p for p in solidos.solidos_do_elemento(ed, e1.id)}
    assert prismas["0"].altura == pytest.approx(0.175)
    viga = prismas["viga"]
    assert viga.volume == pytest.approx(0.20 * 0.40 * 1.96 * 1.179247642, rel=1e-8)
    assert viga.volume == pytest.approx(esc.volume_da_viga(e1), rel=1e-12)
    pe = prismas["0"].z0                                         # fundo do primeiro degrau = topo da viga em s = 0
    for x, _y, z in viga.vertices:
        s_ = x - 5.0
        assert z == pytest.approx(pe + s_ * 0.175 / 0.28) or z == pytest.approx(pe + s_ * 0.175 / 0.28 - 0.4716991)
    assert viga.z0 == pytest.approx(pe - 0.4716991)


@pytest.mark.parametrize("espelho, piso, aviso", [(0.175, 0.28, False),   # 63,0 cm
                                                  (0.175, 0.30, False),   # 65,0 cm
                                                  (0.18, 0.30, True),     # 66,0 cm
                                                  (0.17, 0.28, True)])    # 62,0 cm
def test_conforto_blondel(espelho, piso, aviso):
    """Decisão do Eng. Rodrigo (12/11/2026 14h59 e cartão de 15h01): 2e + p entre 63 e 65 cm (NBR 9050), só aviso."""
    e = el.Escada("E1", pontos=[(0.0, 0.0), (1.0, 0.0)], espelho=espelho, piso=piso, desnivel_inicio=espelho * 8)
    avisos = [p.mensagem for p in el.validar_escada(e, "e") if p.severidade == "aviso" and "Blondel" in p.mensagem]
    assert bool(avisos) is aviso

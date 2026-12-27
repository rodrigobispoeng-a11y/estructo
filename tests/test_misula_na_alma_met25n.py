"""MET.25n: a viga com mísula na alma do pilar, no eixo de menor inércia dele (D-4002): a macro, a flexão da alma e o enrijecedor por trás dela, com as contas à mão.

Pilar HP 250 × 62,0: d 246, bf 256, tw 10,5, tf 10,7 mm: 224,6 mm de alma entre as mesas. Viga W 310 × 38,7: d 310, bf 165, tf 9,7 mm. Perfis de 345 e 450 MPa.
Mísula: mesa 165 × 9,5 a descer 200 mm em 700. Chapas de A36, 250 e 400 MPa.
"""
from __future__ import annotations

import math

import numpy as np
import pytest
from test_alma_do_pilar_met25f import HP, W
from test_joelho_e_cumeeira_as4h import portico
from test_reforco_da_alma_met25g import FILETE
from test_soldas_do_modelo_met25b import _verificador_falso
from test_topo_e_misula_met25i import _conta

from estructo.aco import alma_fora_do_plano as af
from estructo.aco import conjuntos_soldados as cs
from estructo.aco.materiais import aco
from estructo.aplicacoes import misula_na_alma as na
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps

VAO, TW, FY = 224.6, 10.5, 345.0                                          # mm e MPa
MP = FY * TW ** 2 / 4 / 1000                                              # 9,51 kN·mm/mm
NO_EIXO, NA_MESA = (0.0, 1.0, 0.0), (1.0, 0.0, 0.0)                       # para onde vai a largura das mesas do pilar
ALMA, PUNCAO, FLEXAO, CORTE = "Alma do pilar, à flexão entre as mesas dele", "Alma do pilar, à punção da mesa", "Enrijecedor atrás da alma, à flexão", "Enrijecedor atrás da alma, ao corte"
NA_ALMA, NAS_MESAS = "Solda do enrijecedor na alma do pilar", "Solda do enrijecedor nas mesas do pilar"


# --- a conta da placa ---------------------------------------------------------------------------------------------------
def _placa(b=165.0, c=10.0, **k) -> float:
    return af.flexao_da_alma(VAO / 1000, TW / 1000, b / 1000, c / 1000, FY, **k)


@pytest.mark.parametrize("beta, eta", [(0.3, 0.1), (0.5, 0.0), (0.7, 0.4), (0.85, 0.05)])
def test_com_os_lados_engastados_e_a_formula_da_parede_do_tubo(beta, eta):
    """N = 2·fy·t²/(1 − β)·(η + 2·√(1 − β)): a da chapa de través na parede do tubo retangular (CIDECT, guia 3, plastificação da face da corda)."""
    n = 2 * FY * TW ** 2 / (1 - beta) * (eta + 2 * math.sqrt(1 - beta)) / 1.1 / 1000
    assert _placa(beta * VAO, eta * VAO, engastada=True) == pytest.approx(n, rel=1e-9)


def test_lados_apoiados_a_mao():
    """a = 29,8 mm, x = √(224,6·29,8) = 81,81 mm: 2·10/29,8 + 4·81,81/29,8 + 4·224,6/81,81 = 22,63 vezes mp, sobre 1,10."""
    a = (VAO - 165) / 2
    x = math.sqrt(VAO * a)
    assert (a, x) == (pytest.approx(29.8), pytest.approx(81.81, abs=0.01))
    assert _placa() == pytest.approx((20 / a + 4 * x / a + 4 * VAO / x) * MP / 1.1) == pytest.approx(195.7, abs=0.1)
    # o valor do menor mecanismo, achado por tentativas
    assert _placa() == pytest.approx(min((20 / a + 4 * z / a + 4 * VAO / z) * MP / 1.1 for z in np.linspace(40, 160, 2401)), rel=1e-5)


def test_a_outra_mesa_perto_diminui_a_resistencia():
    """A 100 mm, menos que 2·x: as opostas giram a placa entre elas em volta do meio; as iguais descem juntas."""
    a, x = 29.8, math.sqrt(VAO * 29.8)
    fora = 2 * x / a + 2 * VAO / x
    assert _placa(acima=((af.OPOSTA, 0.1),)) == pytest.approx((20 / a + fora + 100 / a + 2 * VAO / 100) * MP / 1.1)
    assert _placa(acima=((af.IGUAL, 0.1),)) == pytest.approx((20 / a + fora + 100 / a) * MP / 1.1)
    assert _placa(acima=((af.IGUAL, 0.1),)) < _placa(acima=((af.OPOSTA, 0.1),)) < _placa()
    assert _placa(acima=((af.IGUAL, 2.0),)) == _placa(acima=((af.OPOSTA, 2.0),)) == _placa()


def test_na_ponta_do_pilar_a_alma_acaba_solta():
    a, x = 29.8, math.sqrt(VAO * 29.8)
    assert _placa(abaixo=((af.PONTA, 0.03),)) == pytest.approx((20 / a + 2 * 30 / a + 2 * x / a + 2 * VAO / x) * MP / 1.1)
    assert _placa(abaixo=((af.PONTA, 1.0),)) == _placa()


def test_de_mesa_a_mesa_vale_a_puncao():
    """Não há placa para dobrar; o contorno que corta: 2·c e duas vezes 10·tw/b0·b, com b0 = 224,6 + 2·10,5 = 245,6 mm (CIDECT, guia 3)."""
    assert _placa(b=VAO) == math.inf
    [c] = af.conferir_a_alma(300.0, VAO / 1000, TW / 1000, 0.3, 0.01, aco("ASTM A572 Gr. 50"), (), ())
    efetiva = 10 * TW / 245.6 * VAO
    assert efetiva == pytest.approx(96.0, abs=0.1)
    assert c.titulo == PUNCAO and c.rd == pytest.approx(0.6 * FY / 1.1 * TW * (2 * 10 + 2 * efetiva) / 1000) == pytest.approx(418.9, abs=0.3)


def test_largura_efetiva_da_mesa_na_solda():
    """10·tw/b0·fy·tw/(fy·t)·b = 10·10,5/245,6·(345·10,5)/(250·12,5)·165 = 81,8 mm; na alma grossa conta inteira."""
    assert 1000 * af.largura_efetiva(VAO / 1000, TW / 1000, 0.165, 345.0, 0.0125, 250.0) == pytest.approx(81.77, abs=0.02)
    assert af.largura_efetiva(0.2, 0.025, 0.165, 345.0, 0.0125, 250.0) == 0.165


def test_enrijecedor_como_viga_entre_as_mesas():
    """200 kN espalhados em 165 mm do vão de 224,6: M = P·(2·L − b)/8 = 7,105 kN·m. Chapa de 122 × 12,5."""
    flexao, corte = af.conferir_o_enrijecedor(-200.0, VAO / 1000, 0.165, 0.122, 0.110, 0.0125, aco("ASTM A36"))
    assert flexao.sd == pytest.approx(200 * (2 * 0.2246 - 0.165) / 8) == pytest.approx(7.105, abs=1e-3)
    assert flexao.rd == pytest.approx(12.5 * 122 ** 2 / 6 * 250 / 1.1 / 1e6)
    assert (corte.sd, corte.rd) == (pytest.approx(100.0), pytest.approx(0.6 * 250 / 1.1 * 12.5 * 110 / 1000))


# --- a macro no 3D ------------------------------------------------------------------------------------------------------
def _no(giro=NO_EIXO, sobe: float = 0.0, topo: float = 6.0, outra: bool = False, pilar: str = HP, y0: float = 50.0, **v):
    """O nó a 3,50 m, com a viga para +x e a macro com a mísula embaixo. `outra`: uma viga igual para −x, soldada, sem mísula."""
    g = portico()
    for nome in ("barras_metalicas", "chapas_metalicas", "soldas_metalicas", "parafusos_metalicos", "ligacoes_metalicas"):
        getattr(g.e, nome).clear()
    p = bm.BarraMetalica("P", inicio=(0.0, y0, 0.0), fim=(0.0, y0, topo), perfil=pilar, funcao=bm.PILAR)
    p.angulo = bm.giro_para(p.inicio, p.fim, giro)
    vigas = [bm.BarraMetalica(f"V{k}", inicio=(0.0, y0, 3.5), fim=(4.0 * s, y0, 3.5 + sobe), perfil=W, funcao="Viga") for k, s in enumerate((1, -1)[:1 + outra])]
    g.e.barras_metalicas += [p, *vigas]
    h = cm.Historico(g.projeto)
    dado = {"misula": lgm.MISULA_EMBAIXO, "misula_h": 200.0, "misula_l": 700.0, "perna_misula": 8.0, **v}
    novas = gl.candidatas(g.e, lgm.VIGA_SOLDADA, [p.id, vigas[0].id], dado)
    h.executar(lgm.lancar(g.e, novas))
    if outra:
        h.executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.VIGA_SOLDADA, [p.id, vigas[1].id], {"enrijecer": False})))
    return g, p, vigas


def _chapas(g) -> dict:
    return {c.nome.rsplit(".", 1)[-1]: c for c in g.e.chapas_metalicas}


def _solda(v, g, *nomes):
    """A verificação da solda entre duas peças, pelo fim do nome delas."""
    de = {x.id: x.nome.rsplit(".", 1)[-1] for x in (*g.e.barras_metalicas, *g.e.chapas_metalicas)}
    return next(x for x in v.todas_as_soldas() if {de[i] for i in x.pecas} == set(nomes))


@pytest.mark.parametrize("giro, face", [(NO_EIXO, 5.25), (NA_MESA, 123.0)])
@pytest.mark.parametrize("sobe", [0.0, 0.5, -0.5])
@pytest.mark.parametrize("onde", [lgm.MISULA_EMBAIXO, lgm.MISULA_EM_CIMA, lgm.MISULA_DOIS])
@pytest.mark.parametrize("bisel", [False, True])
def test_as_chapas_encostam_no_pilar_e_na_viga(giro, face, sobe, onde, bisel):
    g, *_ = _no(giro, sobe, misula=onde, misula_bisel=bisel, atras=True)
    assert cs.sem_contato(g.e) == []
    chapas = _chapas(g)
    mesas = [c for n, c in chapas.items() if n.startswith("MM")]
    assert len(mesas) == (2 if onde == lgm.MISULA_DOIS else 1)
    for c in mesas:
        faces = [np.array([c.ponto(x, y, z) for (x, y), z in zip(f, [k * c.espessura / 2000] * 4)]) for f, k in zip(c.nas_faces, (-1, 1))]
        encosta = [1000 * f[:, 0].min() for f in faces]
        assert min(encosta) == pytest.approx(face, abs=0.02)                         # nenhuma face entra no pilar
        assert (abs(encosta[0] - encosta[1]) < 0.02) == (bisel or abs(c.normal[0]) < 0.02)
        # 200 mm da mesa da viga à face de fora, junto do pilar
        inclinada = abs(c.normal[0] / c.normal[2])
        fundo = min(faces[0], faces[1], key=lambda f: f[:, 0].min())
        assert np.ptp(fundo[:, 1]) == pytest.approx(0.165) and inclinada < 1.0


def test_medidas_da_misula():
    """A face de fora a 200 mm da mesa da viga, junto do pilar, e o eixo da mesa dela na da viga a 700 mm da face dele."""
    g, *_ = _no(misula_bisel=True)
    c, alma = _chapas(g)["MM1"], _chapas(g)["MA1"]
    pontos = np.array([c.ponto(x, y, k * 0.00475) for f, k in zip(c.nas_faces, (-1, 1)) for x, y in f])
    no_pilar = pontos[np.abs(pontos[:, 0] - 0.00525) < 1e-5]
    assert 1000 * (3.5 - 0.155 - no_pilar[:, 2].min()) == pytest.approx(200.0, abs=0.01)
    # a face de cima dela chega à mesa da viga t/2·cotg α antes do eixo, com α = 15,57°
    alfa = math.atan((200 - 4.75 / math.cos(math.radians(15.57))) / 700)
    assert 1000 * (pontos[:, 0].max() - 0.00525) == pytest.approx(700 - 4.75 * (math.cos(alfa) ** 2 / math.sin(alfa) - math.sin(alfa)), abs=0.05)
    assert pontos[:, 2].max() <= 3.5 - 0.155 + 1e-6                                  # não entra na mesa da viga
    # a alma: triângulo que acaba onde a mísula tem 20 mm de altura
    assert max(alma.ponto(*p)[0] for p in alma.contorno) == pytest.approx(0.00525 + 0.7 * (1 - 20 / 200))


def test_o_enrijecedor_vai_para_a_altura_da_mesa_da_misula():
    g, *_ = _no(atras=True, misula_bisel=True)
    chapas = _chapas(g)
    enrijecedores = sorted((n, c.origem[2]) for n, c in chapas.items() if n.startswith("EN"))
    assert len(enrijecedores) == 2
    d = math.atan2(200 - 4.75 / math.cos(math.atan(195 / 700)), 700)
    baixo = 3.5 - 0.155 - 0.200 + 0.00475 / math.cos(d)
    assert [z for _n, z in enrijecedores] == [pytest.approx(baixo, abs=2e-4), pytest.approx(3.5 + 0.155 - 0.0097 / 2, abs=2e-4)]


@pytest.mark.parametrize("v, motivo", [
    ({"misula_b": 230.0}, "não cabe entre as mesas do pilar"), ({"misula_l": 150.0}, "curta demais"), ({"misula_h": 55.0}, "baixa demais"),
    ({"misula_l": 5000.0, "misula_h": 400.0}, "mais comprida que a viga"), ({"misula_l": 200.0, "sobe": 1.0}, "45°"), ({"topo": 3.84, "misula": lgm.MISULA_EM_CIMA}, "o pilar acaba antes")])
def test_o_que_nao_cabe_diz_por_que(v, motivo):
    with pytest.raises((gl.LigacaoInvalida, ValueError), match=motivo):
        _no(**v)


def test_o_topo_do_pilar_perto_da_viga_nao_vira_ponta_de_viga():
    """O pilar que acaba 0,50 m acima da viga recebe a ligação; antes, a macro tentava também ligar o topo dele na viga e parava com erro."""
    g, p, (b,) = _no(topo=4.0)
    assert [x.pecas for x in g.e.ligacoes_metalicas] == [[b.id, p.id]]


def test_sem_misula_a_ligacao_fica_como_era():
    g, *_ = _no(misula=lgm.SEM_MISULA)
    assert not g.e.chapas_metalicas and len(g.e.soldas_metalicas) == 1


# --- a verificação ------------------------------------------------------------------------------------------------------
def _alto_da_mesa() -> float:
    """m, entre as mesas de fora, na vertical: 310 − 9,7/2 + 200 − 4,75/cos α."""
    alfa = math.atan(195 / 700)
    return (310 - 4.85 + 200 - 4.75 / math.cos(alfa)) / 1000


def test_a_alma_do_pilar_na_solda_da_mesa():
    """60 kN·m na face: 120 kN em cada mesa de fora. A da viga, de 9,7 mm em pé, governa: 195,6 kN."""
    g, _p, (b,) = _no()
    x = _solda(_verificador_falso(g, {b.id: ([0.0, 0.0, 0.0], [0.0, 60.0, 0.0])}), g, "P", "MM1")
    alma = _conta(x, ALMA)
    a, q = 29.8, math.sqrt(VAO * 29.8)
    assert alma.sd == pytest.approx(60 / _alto_da_mesa(), rel=2e-3) == pytest.approx(120.0, abs=0.3)
    assert alma.rd == pytest.approx((2 * 9.7 / a + 4 * q / a + 4 * VAO / q) * MP / 1.1, rel=2e-3)
    assert x.situacao == sm.ATENDE and x.conferencias[0].aproveitamento == max(c.aproveitamento for c in x.conferencias) and alma.item == af.PLASTIFICACAO
    # a solda da mesa continua como na MET.25k, com a força ao longo dela
    solda = _conta(x, "Metal da solda")
    assert solda.passos[0].valor == pytest.approx(60 / _alto_da_mesa(), rel=2e-3)


def test_na_mesa_do_pilar_a_alma_nao_entra():
    g, _p, (b,) = _no(NA_MESA)
    x = _solda(_verificador_falso(g, {b.id: ([0.0, 0.0, 0.0], [0.0, 60.0, 0.0])}), g, "P", "MM1")
    assert ALMA not in [c.titulo for c in x.conferencias] and x.situacao == sm.ATENDE


def test_alma_fraca_sem_enrijecedor_nao_atende():
    g, _p, (b,) = _no()
    x = _solda(_verificador_falso(g, {b.id: ([0.0, 0.0, 0.0], [0.0, 120.0, 0.0])}), g, "P", "MM1")
    assert _conta(x, ALMA).aproveitamento == pytest.approx(2 * 120 / 195.6, rel=5e-3) and x.situacao == sm.NAO_ATENDE


def test_com_enrijecedor_por_tras_a_forca_vai_as_mesas_do_pilar():
    """240 kN: a alma não basta, e a chapa de trás a leva às mesas. Ela vai da alma à ponta das mesas do pilar, com os cantos cortados no raio."""
    g, _p, (b,) = _no(atras=True, t_enrijecedor=12.5, perna_enrijecedor=8.0)
    v = _verificador_falso(g, {b.id: ([0.0, 0.0, 0.0], [0.0, 120.0, 0.0])})
    x = _solda(v, g, "P", "MM1")
    P = 120 / _alto_da_mesa()
    c = _chapas(g)["ENB2"]
    pontos = np.array([c.ponto(*p) for p in c.contorno])
    largura = 1000 * np.ptp(pontos[:, 0])
    assert ALMA not in [q.titulo for q in x.conferencias] and na.ENRIJECEDOR.format("da mísula") in "; ".join(x.avisos)
    flexao = _conta(x, FLEXAO)
    assert flexao.sd == pytest.approx(P * (2 * 0.2246 - 0.165) / 8, rel=2e-3)
    assert flexao.rd == pytest.approx(12.5 * largura ** 2 / 6 * 250 / 1.1 / 1e6, rel=2e-3)
    assert _conta(x, CORTE).sd == _conta(x, NAS_MESAS).sd == pytest.approx(P / 2, rel=2e-3)
    # dois filetes de 8 mm nos 165 mm em frente da mesa que chega
    assert (_conta(x, NA_ALMA).sd, _conta(x, NA_ALMA).rd) == (pytest.approx(P, rel=2e-3), pytest.approx(min(2 * 8 * FILETE, 12.5 * 0.6 * 250 / 1.1) * 165 / 1000, rel=5e-3))
    do_enrijecedor = _solda(v, g, "P", "ENB2")
    assert (do_enrijecedor.situacao, do_enrijecedor.motivo) == (sm.SEM_ESFORCO, na.NA_MISULA)


def test_enrijecedor_esbelto_fica_nao_verificado():
    """122 mm de borda livre em 5 mm: 24,5 > 0,56·√(200000/250) = 15,8."""
    g, _p, (b,) = _no(atras=True, t_enrijecedor=5.0)
    x = _solda(_verificador_falso(g, {b.id: ([0.0, 0.0, 0.0], [0.0, 120.0, 0.0])}), g, "P", "MM1")
    assert (x.situacao, x.motivo) == (sm.SEM_CONTA, na.ESBELTO)


@pytest.mark.parametrize("sinal, soma", [(1, True), (-1, False)])
def test_a_viga_do_outro_lado_da_alma(sinal, soma):
    """A de −x com o momento que equilibra o da outra põe na mesa de cima a força contrária: 120 − 60/0,3003 = −80 kN. Com o que gira no mesmo sentido, 120 + 200 = 320."""
    g, _p, (b, c) = _no(outra=True)
    x = _solda(_verificador_falso(g, {b.id: ([0.0, 0.0, 0.0], [0.0, 60.0, 0.0]), c.id: ([0.0, 0.0, 0.0], [0.0, sinal * 60.0, 0.0])}), g, "P", "MM1")
    da_misula, da_outra = 60 / _alto_da_mesa(), 60 / 0.3003
    if soma:
        assert _conta(x, ALMA).sd == pytest.approx(da_misula + da_outra, rel=3e-3)
    else:
        # a mesa de baixo fica com a força da mísula, e a de cima com a diferença
        assert _conta(x, ALMA).sd == pytest.approx(da_misula, rel=3e-3)


def test_sem_a_outra_viga_no_portico_nao_verifica():
    g, _p, (b, _c) = _no(outra=True)
    x = _solda(_verificador_falso(g, {b.id: ([0.0, 0.0, 0.0], [0.0, 60.0, 0.0])}), g, "P", "MM1")
    assert x.situacao == sm.SEM_CONTA and "outro lado da alma" in x.motivo


def test_a_ordem_das_pecas_na_solda_nao_muda_a_conta():
    g, p, (b,) = _no()
    forcas = {b.id: ([20.0, 0.0, -30.0], [0.0, 60.0, 0.0])}
    antes = _solda(_verificador_falso(g, forcas), g, "P", "MM1")
    s = next(s for s in g.e.soldas_metalicas if s.principal == p.id and _chapas(g)["MM1"].id in s.secundarias)
    s.secundarias.remove(_chapas(g)["MM1"].id)
    g.e.soldas_metalicas.append(ps.SoldaMetalica(principal=_chapas(g)["MM1"].id, secundarias=[p.id], tipo=s.tipo, perna=s.perna, lados=s.lados))
    depois = _solda(_verificador_falso(g, forcas), g, "P", "MM1")
    assert [(c.titulo, c.sd, c.rd) for c in depois.conferencias] == [(c.titulo, pytest.approx(c.sd), pytest.approx(c.rd)) for c in antes.conferencias]


def test_puxar_a_misula_muda_a_macro():
    from estructo.aplicacoes import puxar_ligacao as pl
    g, *_ = _no()
    x = g.e.ligacoes_metalicas[0]
    for peca in ("MM1", "MA1"):
        ed = pl.abrir(g.e, x, x.parametros, peca)
        assert {(a.chave, a.valor) for a in ed.alcas} == {("misula_h", 200.0), ("misula_l", 700.0)}


def test_o_desenho_do_painel_mostra_a_misula_inteira():
    from estructo_ui.janelas.pecas_soldadas import _medida
    g, *_ = _no()
    vista = gl.gerar(g.e, g.e.ligacoes_metalicas[0]).vista
    assert vista.inteira and min(y for c in vista.perfis for _x, y in c) == pytest.approx(-155 - 200)
    assert _medida(9.80665, "kN·m") == "1,00 tf·m"


# --- os casos da revisão ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("giro, quantos", [(NO_EIXO, 2), (NA_MESA, 4)])
def test_misula_rasa_nao_passa_por_enrijecedor(giro, quantos):
    """A mesa a menos de 8° da perpendicular ao pilar corre quase como o enrijecedor, e a macro deixava de pôr o de baixo."""
    g, *_ = _no(giro, misula_l=1500.0, atras=True)
    assert len([n for n in _chapas(g) if n.startswith("EN")]) == quantos


def test_mesa_mais_larga_que_a_alma():
    """O U 150 × 50 × 2 pelas costas: 146 mm de alma e mesa de 165. Só a punção: 0,6·fy/1,10·2·(2·9,5 + 2·20/150·146)."""
    g, _p, (b,) = _no((0.0, -1.0, 0.0), pilar="U 150 × 50 × 2,00")
    x = _solda(_verificador_falso(g, {b.id: ([0.0, 0.0, 0.0], [0.0, 60.0, 0.0])}), g, "P", "MM1")
    puncao = _conta(x, PUNCAO)
    assert x.situacao == sm.NAO_ATENDE and math.isfinite(puncao.rd) and puncao.aproveitamento > 3.0


def _dois_lados(desnivel: float, Mb: float, Mc: float, misula: bool = True):
    """Duas vigas, uma de cada lado da alma, a segunda `desnivel` abaixo."""
    g, p, (b,) = _no()
    c = bm.BarraMetalica("V1", inicio=(0.0, 50.0, 3.5 - desnivel), fim=(-4.0, 50.0, 3.5 - desnivel), perfil=W, funcao="Viga")
    g.e.barras_metalicas.append(c)
    v = {"misula": lgm.MISULA_EMBAIXO, "misula_h": 200.0, "misula_l": 700.0, "perna_misula": 8.0} if misula else {"enrijecer": False}
    cm.Historico(g.projeto).executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.VIGA_SOLDADA, [p.id, c.id], v)))
    ver = _verificador_falso(g, {b.id: ([0.0, 0.0, 0.0], [0.0, Mb, 0.0]), c.id: ([0.0, 0.0, 0.0], [0.0, Mc, 0.0])})
    return next(x for x in ver.todas_as_soldas() if {p.id, next(i for i in g.e.ligacoes_metalicas[0].criadas.items() if i[0] == "MM1")[1]} == set(x.pecas))


def test_forcas_opostas_so_se_anulam_na_mesma_altura():
    alinhadas, fora = _dois_lados(0.0, 120.0, -120.0), _dois_lados(0.045, 120.0, -120.0)
    assert ALMA not in [c.titulo for c in alinhadas.conferencias]
    assert _conta(fora, ALMA).sd == pytest.approx(120 / _alto_da_mesa(), rel=3e-3) and fora.situacao == sm.NAO_ATENDE


def test_forca_oposta_da_outra_viga_perto_diminui_a_resistencia():
    """A mesa de baixo da viga sem mísula fica 200,1 mm acima da da mísula, com a força contrária: 2·c/a + 2·x/a + 2·L/x + d/a + 2·L/d."""
    x = _dois_lados(0.0, 60.0, -57.0, misula=False)
    a, q, c = 29.8, math.sqrt(VAO * 29.8), 9.5 / math.cos(math.atan(195 / 700))
    d = 1000 * _alto_da_mesa() - 300.3
    rd = (2 * c / a + 2 * q / a + 2 * VAO / q + min(2 * q / a + 2 * VAO / q, d / a + 2 * VAO / d)) * MP / 1.1
    assert d == pytest.approx(200, abs=1) and _conta(x, ALMA).rd == pytest.approx(rd, rel=3e-3) and rd < 0.98 * 195.6


def test_enrijecedor_fora_da_altura_da_mesa_nao_conta():
    g, _p, (b,) = _no(atras=True, t_enrijecedor=16.0)
    c = _chapas(g)["ENB2"]
    forcas = {b.id: ([0.0, 0.0, 0.0], [0.0, 120.0, 0.0])}
    assert FLEXAO in [q.titulo for q in _solda(_verificador_falso(g, forcas), g, "P", "MM1").conferencias]
    c.origem = (c.origem[0], c.origem[1], c.origem[2] + 0.030)
    x = _solda(_verificador_falso(g, forcas), g, "P", "MM1")
    assert ALMA in [q.titulo for q in x.conferencias] and x.situacao == sm.NAO_ATENDE


def test_sem_enrijecedor_a_solda_conta_a_largura_efetiva():
    """Com ele, 385 kN/m como na MET.25k; sem ele, 10·10,5/245,6·(345·10,5)/(250·9,5) = 65,2 % da mesa."""
    forcas = [0.0, 0.0, 0.0], [0.0, 60.0, 0.0]
    com, sem = (_conta(_solda(_verificador_falso(g, {b.id: forcas}), g, "P", "MM1"), "Metal da solda").sd for g, _p, (b,) in (_no(atras=True), _no()))
    assert com / sem == pytest.approx(10 * TW / 245.6 * (345 * 10.5) / (250 * 9.5), rel=1e-3)


def test_pilar_de_tubo_retangular_sem_conta_antes_da_met25r():
    """A mesa inclinada na parede do tubo saía «Não verificada»: a chapa só a toca por uma quina. Desde a MET.25r a solda e a parede se conferem (D-4006)."""
    g, _p, (b,) = _no(pilar="TQ 250 × 8,00")
    x = _solda(_verificador_falso(g, {b.id: ([0.0, 0.0, 0.0], [0.0, 60.0, 0.0])}), g, "P", "MM1")
    assert x.situacao == sm.NAO_ATENDE and next(c for c in x.conferencias if c.titulo == "Parede do pilar, à flexão").aproveitamento > 1.0


def test_mesa_a_mais_de_45_graus_da_viga():
    with pytest.raises((gl.LigacaoInvalida, ValueError), match="45° com a viga"):
        _no(sobe=-1.5, misula_h=290.0, misula_l=300.0)


@pytest.mark.parametrize("sobe", [0.8, -0.8, 1.1])
def test_na_viga_inclinada_a_altura_das_mesas_e_a_da_face_da_alma(sobe):
    """O eixo da mesa oposta, a 150,15 mm do da viga, fura a face da alma em z = 3,5 + (5,25·sen θ + 150,15)/cos θ. O enrijecedor da macro fica ali."""
    g, p, (b,) = _no(sobe=sobe, atras=True, t_enrijecedor=16.0, misula_bisel=True)
    v = _verificador_falso(g, {b.id: ([0.0, 0.0, 0.0], [0.0, 120.0, 0.0])})
    teta = math.atan(sobe / 4)
    pilar = v.prismas[p.id][0]
    m = next(m for q in v.prismas[b.id] for m in na.dm.mesas(v, q))
    oposta = na._com_misula(v, pilar, m)[1][1]
    assert pilar.origem[2] + oposta.s * pilar.R[2, 0] == pytest.approx(3.5 + (0.00525 * math.sin(teta) + 0.15015) / math.cos(teta), abs=2e-4)
    assert oposta.c == pytest.approx(0.0097 / math.cos(teta))
    assert len(na.por_tras(v, pilar, oposta)) == 1
    x = _solda(v, g, "P", "MM1")
    assert ALMA not in [c.titulo for c in x.conferencias] and "oposta" in "; ".join(x.avisos)


def test_a_altura_da_mesa_da_viga_inclinada_sem_misula():
    g, p, (_b, c) = _no(outra=True)
    c.fim = (-4.0, 50.0, 4.3)
    v = _verificador_falso(g, {c.id: ([0.0, 0.0, 0.0], [0.0, 60.0, 0.0])})
    no = next(n for n in v.de if n[0] == c.id and n[2] == 0)
    teta = math.atan(0.2)
    _nomes, faixas = na._sem_misula(v, v.prismas[p.id][0], no, v.prismas[c.id][0])
    z = sorted(v.prismas[p.id][0].origem[2] + f.s * v.prismas[p.id][0].R[2, 0] for f in faixas)
    assert z == pytest.approx([3.5 + (0.00525 * math.sin(teta) + k * 0.15015) / math.cos(teta) for k in (-1, 1)], abs=2e-4)


def test_chapas_grossas_com_desvio_nao_contam_como_alinhadas():
    x, y = na._Faixa(3.0, 0.165, 0.025, np.zeros(1)), na._Faixa(3.024, 0.165, 0.025, np.zeros(1))
    assert not na._encostadas(x, y) and na._encostadas(x, na._Faixa(3.012, 0.165, 0.025, np.zeros(1)))

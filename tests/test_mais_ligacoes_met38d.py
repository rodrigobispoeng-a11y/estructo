"""MET.38d: mais ligações do Advance Steel e do Tekla na biblioteca. As medidas esperadas se calculam aqui, pelas dos perfis no catálogo Gerdau:
W 200 × 46,1 (h 203, b 203, tw 7,2, tf 11), W 250 × 73,0 (b 254, tw 8,6, tf 14,2), W 410 × 38,8 (h 399, b 140, tw 6,4, tf 8,8), W 310 × 38,7 (h 310)."""
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import conferencia_modelo as cf
from estructo.aplicacoes import catalogo_ligacoes as ct
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo_ui.vista_trabalho import figura_da_ligacao as fg

COM_MACRO = [m for m in ct.MODELOS if not m.da_estrutura]          # as escadas e o guarda-corpo: test_escadas_na_biblioteca_as11b.py; o rodapé dele na placa, AS.11n


def ligar(ident, perfil=None, monkeypatch=None, **valores):
    if perfil:
        monkeypatch.setattr(fg, "H", perfil)
    m = ct.POR_ID[ident]
    e, ids = fg.ligar(replace(m, valores={**m.valores, **valores}))
    return e, e.ligacoes_metalicas[0], ids


def chapa(e, x, chave):
    return next(c for c in e.chapas_metalicas if c.id == x.criadas[chave])


def cantos(c) -> np.ndarray:
    """mm, os cantos dela no modelo, no plano do meio da espessura."""
    return 1000 * np.array([c.ponto(*q) for q in c.contorno])


def caixa(c):
    q = cantos(c)
    return q.min(axis=0), q.max(axis=0)


@pytest.mark.parametrize("m", COM_MACRO, ids=lambda m: m.id)
def test_nenhum_modelo_sai_com_choque_ou_peca_solta(m):
    e, _ids = fg.ligar(m)
    achados = cf.conferir(e)
    if m.id == "contorno":                                                             # as duas vigas chegam ao pilar com a ligação delas, que é outra macro
        assert [(c.tipo, c.nomes) for c in achados] == [(cf.SEM_LIGACAO, ("B1", "B2", "B3"))]
        return
    casos = {c.tipo for c in achados}
    assert casos <= ({cf.CHAVE} if m.id == "joelho-diagonal" else set())               # o aperto dele junto do canto já se conhecia


def test_nervuras_da_base():
    """O pilar do exemplo tem a altura do perfil em X e a largura em Y."""
    e, x, _ = ligar("base-nervuras")
    a, b = caixa(chapa(e, x, "CH"))
    assert all(231.5 <= m <= 245.0 for m in (*b[:2], *-a[:2]))                        # 203/2 + 130 de cada lado, e o que os furos pedem
    topo = lm.completos(x)["graute"] + 25.0
    # na mesa, da face dela (x = 101,5) a 10 mm da borda, sem a fração; na alma, da face dela (y = 3,6)
    for chave, eixo, comeco in (("NVC", 0, 101.5), ("NVB", 1, 3.6)):
        c, d = caixa(chapa(e, x, chave))
        assert c[eixo] == pytest.approx(comeco) and 10.0 <= b[eixo] - d[eixo] < 11.0
        assert c[2] == pytest.approx(topo) and c[1 - eixo] == d[1 - eixo] == pytest.approx(0.0)
    assert caixa(chapa(e, x, "NVD"))[1][0] == pytest.approx(-101.5) and caixa(chapa(e, x, "NVA"))[1][1] == pytest.approx(-3.6)
    assert next(iter(x.criadas)) == "CH"                                              # as alças de puxar ficam na placa
    assert {"SN", "SP"} <= set(x.criadas)                                             # soldadas no pilar e na placa
    assert not any("cálculo" in a for a in gl.gerar(e, x).avisos)                      # a calculadora as dimensiona (MET.38e)


def test_espessura_da_nervura_segue_a_esbeltez():
    """NBR 8800, Tabela F.1: b/t ≤ 0,56 √(200000/250) = 15,84. Na alma a nervura tem 226 mm e pede 14,3 → 16 mm."""
    e, x, _ = ligar("base-nervuras")
    assert chapa(e, x, "NVA").espessura == pytest.approx(16.0)
    e, x, _ = ligar("base-nervuras-mesas")                                            # ~125 mm pedem 7,9; o mínimo é 9,5
    assert chapa(e, x, "NVC").espessura == pytest.approx(9.5)


def test_travessas_encostam_nas_mesas():
    e, x, _ = ligar("base-travessas")
    t = chapa(e, x, "TVA").espessura
    a, b = caixa(chapa(e, x, "TVA"))
    assert a[1] == b[1] == pytest.approx(-101.5 - t / 2)
    assert caixa(chapa(e, x, "TVB"))[0][1] == pytest.approx(101.5 + t / 2)
    assert a[0] == pytest.approx(-b[0]) and caixa(chapa(e, x, "CH"))[1][0] - b[0] == pytest.approx(10.0, abs=1.0)


@pytest.mark.parametrize("graute", [0.0, 30.0, 50.0])
def test_barra_de_cisalhamento_entra_75_mm_no_concreto(graute):
    e, x, _ = ligar("base-cisalhamento", graute=graute)
    a, b = caixa(chapa(e, x, "BC"))
    assert a[2] == pytest.approx(-75.0) and b[2] == pytest.approx(graute)              # da face de baixo da placa a 75 mm dentro do concreto
    assert b[1] - a[1] == pytest.approx(120.0)                                        # 0,6 × 203, para baixo em múltiplos de 10
    e, x, _ = ligar("base-cisalhamento-cruz", graute=graute)
    bracos = [caixa(chapa(e, x, k)) for k in ("BCA", "BCB")]
    assert bracos[0][0][0] == pytest.approx(12.5) and bracos[0][1][0] == pytest.approx(60.0) and bracos[1][0][0] == pytest.approx(-60.0)


def test_o_furo_de_graute_desvia_das_nervuras():
    from shapely.geometry import Point, box
    e, x, _ = ligar("base-nervuras", furos_graute="4")
    placa, nervuras = chapa(e, x, "CH"), [caixa(chapa(e, x, k)) for k in ("NVA", "NVB", "NVC", "NVD")]
    assert len(placa.furos) == 4
    for fx, fy, d in placa.furos:
        p = Point(*(1000 * np.array(placa.ponto(fx, fy)))[:2])
        assert all(box(a[0] - 8, a[1] - 8, b[0] + 8, b[1] + 8).distance(p) >= d / 2 for a, b in nervuras)


def test_o_chumbador_em_cima_da_nervura_se_recusa():
    with pytest.raises(cm.ComandoRecusado, match="chumbador em cima da nervura"):
        ligar("base-nervuras", na_largura=3, no_comprimento=3)


@pytest.mark.parametrize("perfil", ["W 150 × 13,0", "W 310 × 97,0", "W 530 × 85,0", "TR 200 × 100 × 6,30", 'U 6" × 12,20'])
@pytest.mark.parametrize("ident", [m.id for m in ct.MODELOS if m.categoria == ct.BASES])
def test_a_placa_automatica_acompanha_o_pilar(monkeypatch, perfil, ident):
    if ident == "base-travessas" and perfil.startswith("U"):
        with pytest.raises(cm.ComandoRecusado, match="travessas pedem perfil I ou tubo"):
            ligar(ident, perfil, monkeypatch)
        return
    if ident == "base-graute" and perfil.startswith("U"):
        with pytest.raises(cm.ComandoRecusado, match="não há lugar na placa para os furos de graute"):
            ligar(ident, perfil, monkeypatch)
        return
    e, _x, _ = ligar(ident, perfil, monkeypatch)
    assert not cf.conferir(e)


def test_a_base_deslocada_continua_com_o_pilar_dentro():
    e, x, _ = ligar("base-deslocada")
    a, b = caixa(chapa(e, x, "CH"))
    assert (a[0] + b[0]) / 2 == pytest.approx(80.0) and a[0] <= -101.5 - 15.0


def test_chapa_de_mesa_a_mesa():
    """Na alma do W 410: 399 − 2 × 8,8 = 381,4 mm de altura, a viga para antes da mesa, a (140 − 6,4)/2 = 66,8 mm, e não se recorta."""
    e, x, (_apoio, viga) = ligar("simples-viga-mesas")
    a, b = caixa(chapa(e, x, "CH"))
    assert b[2] - a[2] == pytest.approx(381.4) and a[2] == pytest.approx(1200.0 - 190.7)
    dela = lm.dos_perfis(e)[viga]
    folga = lm.completos(x)["folga"]
    assert not dela.recortes and 1000 * dela.cortes[0][0][0] == pytest.approx(3.2 + 66.8 + folga)


def test_enrijecedor_atras_fica_do_outro_lado_na_linha_da_chapa():
    e, x, _ = ligar("simples-viga-atras")
    frente, atras = caixa(chapa(e, x, "CH")), caixa(chapa(e, x, "EA"))
    assert atras[1][0] == pytest.approx(-3.2) and atras[0][0] >= -70.0                 # da alma até a borda da mesa
    assert atras[0][1] == pytest.approx(frente[0][1]) and atras[1][2] - atras[0][2] == pytest.approx(381.4)


def test_travas_vao_de_mesa_a_mesa_do_pilar():
    """No W 250 × 73,0 girado: 253 − 2 × 14,2 = 224,6 mm entre as mesas e (254 − 8,6)/2 = 122,7 mm da alma à borda."""
    e, x, _ = ligar("simples-pilar-travas")
    ch, t = caixa(chapa(e, x, "CH")), chapa(e, x, "TRC").espessura
    for chave, z in (("TRC", ch[1][2] + t / 2), ("TRB", ch[0][2] - t / 2)):            # encostam em cima e embaixo da chapa
        a, b = caixa(chapa(e, x, chave))
        assert b[1] - a[1] == pytest.approx(224.6) and a[0] == pytest.approx(4.3) and b[0] - a[0] == pytest.approx(122.0)
        assert a[2] == b[2] == pytest.approx(z)


@pytest.mark.parametrize("ident, valores, motivo", [
    ("simples-pilar", {"de_mesa_a_mesa": True}, "alma de outra viga"), ("simples-pilar-travas", {"dentro": True}, "para antes das mesas"),
    ("simples-viga", {"travas": True}, "alma do pilar"), ("base-cisalhamento", {"h_barra": 40.0, "graute": 30.0}, "quase não passa do graute"),
    ("base-nervuras-mesas", {"comprimento": 260.0}, "não cabem|em cima")])
def test_o_que_nao_cabe_se_recusa(ident, valores, motivo):
    with pytest.raises(cm.ComandoRecusado, match=motivo):
        ligar(ident, **valores)


def test_a_ligacao_antiga_abre_sem_os_parametros_novos():
    """A que foi gravada antes desta versão não os tem: vale o padrão, que não muda nada."""
    e, x, _ = ligar("base-reto")
    antes = [(c.contorno, c.origem) for c in e.chapas_metalicas]
    for c in ("nervuras", "h_nervura", "t_nervura", "barra", "b_barra", "h_barra", "t_barra"):
        x.parametros.pop(c)
    v = lm.completos(x)
    assert v["nervuras"] == lm.SEM_NERVURAS and v["barra"] == lm.SEM_BARRA
    e2, _y, _ = ligar("base-reto", **v)
    assert [(c.contorno, c.origem) for c in e2.chapas_metalicas] == antes
    assert ps.COM_PLACA == v["chumbador"]

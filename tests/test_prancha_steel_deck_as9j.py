"""AS.9j: tela e barras sobre os apoios da laje de steel deck e a prancha dela. Oráculos: contas à mão com a NBR 8800:2024, N.3.2.1 e L.5.2."""
import math

import pytest

from estructo.aco import armadura_laje_mista as al
from tests.test_viga_mista_as9g import _em_areas


def test_tela_de_retracao():
    """0,1 % do concreto acima da fôrma: 75 mm pedem 0,75 cm²/m; a Q75 tem π·0,38²/4/0,15 = 0,756 e a Q61 0,605."""
    assert al.tela_minima(0.075) == pytest.approx(0.75)
    assert al.escolher_tela(0.075) == "Q75" and al.escolher_tela(0.080) == "Q92"


def test_barras_sobre_o_apoio_a_mao():
    """hef de 11,25 cm, fct,ef de 3 MPa, kc de 0,55 e wk de 0,3 mm: As = 0,55·3·(112,5/2·1000)/σ, com σ = 416·0,3^0,6·√(fck/ø)."""
    sigma = 416 * 0.3 ** 0.6 * math.sqrt(25 / 6.3)
    a = al.sobre_apoio(0.1125, 25, 0.3, 6.3)
    assert a == pytest.approx(0.55 * 3 * 56250 / sigma / 100) and a == pytest.approx(2.306, abs=2e-3)
    # a tela Q75 já está em cima: faltam 1,55 cm²/m, que ø6,3 a cada 20 cm dá (1,559)
    assert al.escolher_barras(0.1125, 25, 0.3, 0.756) == (6.3, 0.20)
    # C50 com ø5: fctm = 0,3·50^(2/3) = 4,072 MPa e σ para em 500 MPa (a fórmula daria 759)
    assert al.sobre_apoio(0.1125, 50, 0.4, 5.0) == pytest.approx(0.55 * 4.0716 * 56250 / 500 / 100, rel=1e-4)


def test_armadura_da_area():
    _p, e = _em_areas((-0.2, 12.2, {}))
    x, = al.do_edificio(e)
    # apoios em 0, 3, 6, 9 e 12 m: barras nos três de dentro, com 3/4 m para cada lado, em 5 m
    assert [a.nome for a in x.apoios] == ["V5", "V6", "V7"] and x.tela == "Q75" and (x.phi, x.passo) == (6.3, 0.20)
    assert all(a.comprimento == pytest.approx(1.50) and a.quantos == 26 for a in x.apoios)
    assert x.massa_barras == pytest.approx(3 * 26 * 1.5 * math.pi / 4 * 0.0063 ** 2 * 7850)
    assert x.area == pytest.approx(12.4 * 5) and x.massa_tela == pytest.approx(62 * 1.21)
    assert x.concreto == pytest.approx(62 * 0.1125) and x.borda == pytest.approx(2 * (12.4 + 5))


def test_areas_vizinhas_armam_o_apoio_comum_uma_vez_e_nao_tem_arremate_entre_elas():
    _p, e = _em_areas((0.0, 6.0, {}), (6.0, 12.0, {}))
    a, b = al.do_edificio(e)
    assert [x.nome for x in a.apoios] == ["V5", "V6"] and [x.nome for x in b.apoios] == ["V7"]
    assert a.borda == pytest.approx(6 + 6 + 5, abs=0.05) and b.borda == pytest.approx(17, abs=0.05)


def test_escolha_na_macro():
    _p, e = _em_areas((0.0, 12.0, {"tela": "Q61", "barras_apoio": "Nenhuma"}))
    x, = al.do_edificio(e)
    assert x.tela == "Q61" and x.apoios == [] and any("0,75 cm²/m" in a for a in x.avisos)
    from estructo.modelo import fechamentos as fc
    assert any("Q61" in a for a in fc.lista(e)[2])


def _doc(e, p, nome):
    from estructo.aplicacoes import metalica_desenho as md
    return next(d for d in md.documentos(e, p.criterios)[0] if d.nome == nome)


def _textos(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.texto]


def test_planta_da_laje():
    p, e = _em_areas((-0.2, 12.2, {}))
    doc = _doc(e, p, "Laje de steel deck - PN1")
    t = _textos(doc)
    assert t.count("PN1-1") >= 6 and "N1 ø6,3 c/20 C=150" in t and "820" in t and "3000" in t
    assert any(x.startswith("V6") and "18 PINOS" in x for x in t)
    juntos = " ".join(t)
    assert "TELA Q75" in juntos and "6,97 m³" in juntos and "34,8 m" in juntos
    assert {"A", "B", "C"} <= set(t)


def test_cortes_da_laje():
    p, e = _em_areas((-0.2, 12.2, {}))
    t = _textos(_doc(e, p, "Cortes da laje de steel deck"))
    assert {"CORTE A - APOIO INTERNO", "CORTE B - BORDA NA PONTA DAS CHAPAS", "CORTE C - BORDA AO LONGO DAS CHAPAS"} <= set(t)
    assert "200" in t and any("ARREMATE" in x for x in t)


def test_bordas_entre_areas_vizinhas_nao_tem_corte():
    """Duas áreas emendadas em x = 6: a ponta livre da primeira é a do início das chapas, a da segunda é a do fim."""
    from estructo.aplicacoes import metalica_steel_deck as dk
    p, e = _em_areas((0.0, 6.0, {}), (6.0, 12.0, {}))
    a, b = al.do_edificio(e)
    assert {dk.ponta_livre(a), dk.ponta_livre(b)} == {"inicio", "fim"} and dk.lado_livre(a) and dk.lado_livre(b)
    t = _textos(_doc(e, p, "Laje de steel deck - PN1"))
    # cada planta conta só o que é dela: 6 m de chapa em 5 m de largura, 820 mm úteis, dão 6 inteiras e uma cortada
    k = t.index("PN1-1", t.index("CHAPAS E PINOS"))
    assert t[k + 1] == "6" and "N1 ø6,3 c/20 C=150" in t


def test_apoio_comum_arma_quem_pede_mais():
    """A primeira área não arma V6, porque não tem barras, tem mais tela ou corre em y: a segunda arma."""
    for x in ({"barras_apoio": "Nenhuma"}, {"tela": "Q283"}, {"sentido": "Na vertical da vista"}):
        _p, e = _em_areas((0.0, 6.0, x), (6.0, 12.0, {}))
        assert "V6" in [a.nome for a in al.do_edificio(e)[1].apoios], x


def test_apoio_comum_vai_a_um_quarto_de_cada_vao():
    """Sem V5 e V6, um vão de 9 m encontra um de 3 m em V7: 2,25 m para um lado e 0,75 m para o outro."""
    for areas in (((0.0, 9.0, {}), (9.0, 12.0, {})), ((9.0, 12.0, {}), (0.0, 9.0, {}))):
        _p, e = _em_areas(*areas)
        for q in e.pavimentos:
            q.vigas = [v for v in q.vigas if v.nome not in ("V5", "V6")]
        (a,), = [x.apoios for x in al.do_edificio(e) if x.apoios]
        assert a.nome == "V7" and sorted((a.antes, a.depois)) == pytest.approx([0.75, 2.25])


def test_viga_de_concreto_no_apoio():
    p, e = _em_areas((0.0, 12.0, {}))
    for v in e.pavimentos[-1].vigas:
        if v.nome in ("V2", "V6"):
            v.perfil, v.b, v.h = "", 0.20, 0.50
    t = _textos(_doc(e, p, "Cortes da laje de steel deck"))
    assert "V2  20×50" in t and "V6  20×50" in t


def test_pavimentos_com_perfis_diferentes_nao_se_juntam():
    """A área repetida em outro piso só divide a planta quando os perfis dos apoios são os mesmos."""
    from dataclasses import replace

    from estructo.aplicacoes import metalica_steel_deck as dk
    _p, e = _em_areas((0.0, 12.0, {}))
    x, = al.do_edificio(e)
    y, = al.do_edificio(e)

    class Outro:
        """O mesmo apoio com outra viga."""
        def __init__(self, a):
            self.a = a

        def __getattr__(self, n):
            return getattr(self.a, n)

        def peca(self, edificio):
            viga, eixo = self.a.peca(edificio)
            return replace(viga, perfil="W 460 × 52,0"), eixo
    assert dk._forma(e, x) == dk._forma(e, y)
    y.face = replace(y.face, donos=tuple(Outro(a) for a in y.face.donos))
    assert dk._forma(e, x) != dk._forma(e, y)


def test_balanco_sai_na_nota():
    p, e = _em_areas((0.0, 3.6, {"barras_apoio": "Nenhuma"}))
    juntos = " ".join(_textos(_doc(e, p, "Laje de steel deck - PN1")))
    assert "balanço de 0,60 m" in juntos and "sem armadura negativa" in juntos


def test_area_girada_cota_a_medida_de_verdade():
    """Tudo girado 30° em planta: as cotas continuam 820, 3000 e 5000."""
    from estructo.modelo import conjuntos_metalicos as cj
    from tests.test_macros_metalicas_met20d import H, _por
    p, e = _em_areas()
    c, s = math.cos(math.radians(30)), math.sin(math.radians(30))

    def gira(q):
        return (c * q[0] - s * q[1], s * q[0] + c * q[1], *q[2:])
    for v in e.pavimentos[-1].vigas:
        v.pontos = [gira(q) for q in v.pontos]
    _por(e, cj.AREA, [gira(q) for q in ((0, 0, H), (12, 0, H), (12, 5, H), (0, 5, H))], normal=(0.0, 0.0, 1.0))
    t = _textos(_doc(e, p, "Laje de steel deck - PN1"))
    assert "820" in t and "3000" in t and "5000" in t and "410" not in t and "12000" in t
    assert any("girada 30° para" in x or "girada 30,0° para" in x for x in t)


def test_sem_steel_deck_nao_ha_prancha():
    from estructo.aplicacoes import metalica_desenho as md
    p, e = _em_areas()
    assert not [d for d in md.documentos(e, p.criterios)[0] if "steel deck" in d.nome]

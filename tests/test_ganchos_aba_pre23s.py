"""PRE.23s (28/12/2026, D-3624): vigas pré-moldadas em L e T invertidos. A segunda camada fica na alma, por cima do estribo da aba, e os ganchos cabem no
concreto e não passam por outra barra. Oráculos: contas à mão e o verificador de colisões."""
import math
from collections import Counter

import pytest
from test_viga_capa_negativa_pre11b import _engastada
from test_viga_peca_armadura_pre16c import DENTES, _edificio, _sem_forma

from estructo.aplicacoes import detalhar
from estructo.colisao import colocacao as co
from estructo.colisao import propostas as pr
from estructo.vigas import gancho_na_secao as gs


def _pecas(p, e):
    _sem_forma(p)
    docs, avisos = detalhar.gerar(p, e, ("vigas",))
    return [(d.aplicacao["modelo_3d"], co.do_documento(d)) for d in docs if d.aplicacao["tipo"] == "viga_peca"], avisos


def _com_capa(forma, b, h, vao, q, **campos):
    p, e = _engastada(q=q, f=0.0, xs=(0.0, vao, 2 * vao), secao_peca=forma)
    for v in e.pavimentos[1].vigas:
        v.b, v.h = b, h
        for campo, valor in campos.items():
            setattr(v, campo, valor)
    return _pecas(p, e)


def _confere(d, c):
    itens = [i[0] if isinstance(i, tuple) else i.ocorrencia for i in pr.SessaoColisao(list(c.barras), list(c.hospedeiros), tuple(c.contatos)).itens]
    assert not [i.mensagem for i in itens if i.severidade == "grave"]
    assert Counter(b.marca for b in c.barras if not b.id.startswith("ALÇA")) == dict(d["quantidades"])


def _de_baixo(d):
    return [(g["phi"], u, z) for g in d["barras"] if g["em_cima"] is False for u, z in g["lugares"]]


def test_camadas_de_cima_so_na_alma_e_sobre_o_estribo_da_aba():
    """L de 40 × 60, aba de 10 cm e alma de 28 a 40. O estribo da aba ø8 tem 10 − 2·2,5 = 5 cm e a face de cima a 7,5 do fundo: a segunda camada ø12,5
    assenta nele, a 7,5 + 1,25/2 = 8,125 cm, e a terceira sobe 1,25 + 2,0 de vão (18.3.2.2: ao menos 2 cm; 1,2 · 19 mm só vale na horizontal), 11,375.
    A primeira segue com 9 barras a 2,5 + 1,0 + 0,625 = 4,125 cm (o estribo ø10 da ponta recua as barras). São 13 ø12,5, como quando ocupavam a aba."""
    pecas, _avisos = _com_capa("L invertido", 0.40, 0.60, 9.0, 30.0)
    assert pecas
    for d, c in pecas:
        barras = _de_baixo(d)
        assert {phi for phi, _u, _z in barras} == {12.5}
        assert Counter(round(z, 5) for _phi, _u, z in barras) == {0.04125: 9, 0.08125: 2, 0.11375: 2}
        assert all(0.28 + 0.025 < u < 0.40 - 0.025 for _phi, u, z in barras if z > 0.05)
        _confere(d, c)


@pytest.mark.parametrize("forma,b,h,vao,q", [("L invertido", 0.30, 0.60, 7.5, 30.0), ("L invertido", 0.40, 0.60, 9.0, 10.0), ("L invertido", 0.40, 0.80, 7.5, 30.0),
                                             ("T invertido", 0.50, 0.70, 7.5, 30.0), ("T invertido", 0.50, 0.70, 9.0, 30.0)])
def test_ferros_da_ponta_sem_choque(forma, b, h, vao, q):
    """Casos que tinham gancho fora do concreto, cobrimento a menos ou estribo cruzando gancho."""
    pecas, _avisos = _com_capa(forma, b, h, vao, q)
    assert pecas
    for d, c in pecas:
        _confere(d, c)


@pytest.mark.parametrize("forma,b,h,campos", [
    ("T invertido", 0.40, 0.60, {}), ("L invertido", 0.40, 0.60, {"peca_alma": 0.20}), ("T invertido", 0.30, 0.60, {"peca_hi": 0.12}),
    ("L invertido", 0.60, 0.80, {"peca_hi": 0.15}), ("L invertido", 0.45, 0.60, {}), ("T invertido", 0.50, 0.60, {"peca_alma": 0.20}),
    ("I", 0.35, 0.70, {})])
def test_ponta_carregada_com_outras_abas_e_almas(forma, b, h, campos):
    """Vão de 9 m e 30 kN/m: o laço da ponta sobe acima do ramo do estribo da aba, o primeiro estribo dela passa dos ganchos, a barra junto da perna do
    estribo da alma não desce para a face de baixo e a alça passa sob o estribo da aba de 15 cm. Na I, os dois estribos que cruzavam um gancho."""
    pecas, _avisos = _com_capa(forma, b, h, 9.0, 30.0, **campos)
    assert pecas
    for d, c in pecas:
        _confere(d, c)


@pytest.mark.parametrize("forma,b,campos,largas", [("L invertido", 0.50, {"peca_alma": 0.15, "peca_hi": 0.15}, {13, 8}),
                                                   ("T invertido", 0.35, {"peca_alma": 0.20, "peca_hi": 0.20}, {8, 6})])
def test_na_aba_grossa_a_segunda_camada_e_larga(forma, b, campos, largas):
    """Aba de 15 cm: o estribo ø6,3 tem 10 cm por fora e a face de baixo do ramo de cima a 12,5 − 0,63 = 11,87 cm do fundo. A segunda camada ø10, a
    4,25 + 1,0 + 2,0 = 7,25 cm, tem a face de cima a 7,75 e cabe dentro dele, na largura toda. Na de 20 cm sobra mais 5 cm."""
    pecas, _avisos = _com_capa(forma, b, 0.60, 9.0, 30.0, **campos)
    assert pecas
    for d, c in pecas:
        por_z = Counter(round(z, 5) for _phi, _u, z in _de_baixo(d))
        assert set(por_z.values()) == largas and max(por_z) < campos["peca_hi"] - 0.025 - 0.0063 - 0.005
        assert any(abs(u - (b if forma == "T invertido" else 0.0)) < 0.05 for _phi, u, z in _de_baixo(d) if z > 0.05)
        _confere(d, c)


@pytest.mark.parametrize("dentes", [DENTES, {k: 0.0 for k in DENTES}])
def test_barra_do_meio_da_aba_vira_para_a_alma(dentes):
    """L de 30 × 60 com 14 m, sem capa: a barra ø12,5 do meio fica a 15 cm, embaixo da aba de 18 cm. Em pé, o gancho de 15 cm sairia 8 cm acima da
    aba. Ele deita para a alma, passa sob o canto (18; 10) e acaba dentro dela, com os 2,5 cm de cobrimento."""
    pecas, _avisos = _pecas(*_edificio((0.0, 14.0), 0.30, 0.60, secao_peca="L invertido", **dentes))
    (d, c), = pecas
    _confere(d, c)
    pontas = [(b.pontos[0], b.pontos[1]) if b.pontos[0][0] == b.pontos[1][0] else (b.pontos[-1], b.pontos[-2]) for b in c.barras
              if b.papel == "longitudinal" and b.bitola == 12.5 and not b.id.startswith("ALÇA") and abs(b.pontos[1][1] - 0.15) < 0.01]
    assert len(pontas) == 2                                             # a emendada: um gancho em cada pedaço
    for (_x, u, z), (_xb, ub, zb) in pontas:
        assert 0.18 + 0.025 < u < 0.30 - 0.025 and z > 0.10
        n = math.dist((u, z), (ub, zb))
        do_canto = abs((u - ub) * (0.10 - zb) - (z - zb) * (0.18 - ub)) / n
        assert do_canto >= 0.025 + 0.00625 - 1e-5


def test_barras_que_so_cabem_na_aba_deixam_a_viga_sem_dimensionar():
    """L de 30 × 60, 9 m e 30 kN/m: pede 16 cm². A alma de 12 leva 2 barras por camada; na aba, o gancho da ø16 (19 cm) da segunda barra acabaria a menos
    do cobrimento da face, o da ø20 (26 cm) também, e o da ø25 (33 cm) é maior que a peça. Antes saíam 6 barras na aba fora do estribo; agora a mensagem diz o que aumentar."""
    pecas, avisos = _com_capa("L invertido", 0.30, 0.60, 9.0, 30.0)
    assert not pecas and any("as barras de baixo, com os ganchos, não cabem na aba" in a for a in avisos)


def test_motivo_e_o_do_arranjo_que_chegou_mais_longe():
    """T de 60 × 70, mesa de 15 cm sem mísula, 9 m e 20 kN/m: os arranjos que cabem passam na flexão e abrem fissuras demais. Os ganchos das barras de cima mais
    grossas não cabem na mesa, mas não é por isso que a viga não passa."""
    pecas, avisos = _com_capa("T", 0.60, 0.70, 9.0, 20.0, peca_ms=0.0, peca_hs=0.15)
    assert not pecas and any("abertura de fissuras" in a for a in avisos) and not any("ganchos" in a for a in avisos)


# --- a conta das direções, à mão -------------------------------------------------------------------------------------------------
L_INVERTIDO = ((0.0, 0.0), (0.40, 0.0), (0.40, 0.60), (0.28, 0.60), (0.28, 0.10), (0.0, 0.10))


def test_direcoes_na_aba():
    """Barra a (4; 4) cm, gancho reto de 14 e 3 cm entre o eixo e as faces: na aba sobram 10 − 3 − 4 = 3 cm de subida, asen(3/14) = 12,4°. Do lado de
    fora não há lugar. Na ordem: 10, 0, e depois 12, 8, 6, 4 e 2 graus."""
    fins = gs.direcoes(L_INVERTIDO, 0.04, 0.04, 0.14, 0.03, 1.0, 1.0)
    graus = [round(math.degrees(math.asin((z - 0.04) / 0.14))) for _u, z in fins]
    assert graus == [10, 0, 12, 8, 6, 4, 2] and all(u > 0.04 for u, _z in fins)


def test_direcoes_na_alma():
    """No eixo da alma (34 cm), em pé e sem deitar: até a face sobram 3 cm, e a direção preferida é a de 90°. Para baixo, sai da peça."""
    assert gs.direcoes(L_INVERTIDO, 0.34, 0.04, 0.14, 0.03, 1.0, 1.0)[0] == pytest.approx((0.34, 0.18))
    assert not [f for f in gs.direcoes(L_INVERTIDO, 0.34, 0.04, 0.14, 0.03, 1.0, -1.0) if f[1] < 0.03 - 1e-6]


def test_ordem_dos_ganchos():
    """Três barras em fila. O gancho da 2 só vai por cima das outras duas; o da 0 também passa pela 1; a 1 vira em pé. A 2 tem de entrar antes da 0 e da 1, e a
    0 antes da 1. Se a 0 também só passar pela 2, uma impede a outra."""
    barras = [(0.0, 0.0), (0.05, 0.0), (0.10, 0.0)]
    fins = [[[(0.07, 0.0)]], [[(0.05, 0.1)]], [[(-0.05, 0.0)]]]
    assert gs.ordem(barras, fins, 0.01) == ([2, 0, 1], True)
    assert not gs.ordem(barras, [[[(0.15, 0.0)]], *fins[1:]], 0.01)[1]

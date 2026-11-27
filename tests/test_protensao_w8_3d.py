"""W.8 (23/11/2026): cordoalhas e ancoragens da viga protendida em 3D («Ferros em 3D» do editor de armaduras).

Oráculos à mão: cada cordoalha vai de face a face da viga (x = 0 e x = L; na passiva ela acaba na cunha, a 2,2 cm
da face para dentro, perfil do bloco PROT-ANC-PASSIVA do app; a ponta da ativa para o macaco fica fora do 3D), sai da face na placa dela (z da placa,
y da camada na face, como o corte das ancoragens) e corre dentro do prisma bw × h × L; há uma cordoalha por
cordoalha do dimensionamento e uma ancoragem por cordoalha em cada ponta com placa (ativa ou passiva). Na
verificação de colisão do Estructo, as cordoalhas não saem do concreto (C5) nem se chocam (C1: feixe encostado é
contato esperado)."""
from __future__ import annotations

import pytest

from estructo.colisao import colocacao as co
from estructo.colisao import ocorrencias as oc
from estructo.protensao import desenho as pdes

from test_protensao_secoes_eixos import _processa


@pytest.fixture(scope="module")
def caso():
    v, vp = _processa()
    doc = pdes.documento(vp, v)
    return vp, doc, doc.aplicacao["protensao"]["modelo_3d"]


def test_uma_cordoalha_por_cordoalha_e_de_face_a_face(caso):
    vp, _doc, m = caso
    n = int(vp.protensao.dimensionamento.n)
    assert len(m["cordoalhas"]) == n
    for c in m["cordoalhas"]:
        recuo = {"A": 0.0, "P": 2.2, "": 0.0}
        assert c["pontos"][0][0] == pytest.approx(recuo[c["tipo_ini"]], abs=1e-6)
        assert c["pontos"][-1][0] == pytest.approx(m["L"] - recuo[c["tipo_fim"]], abs=1e-6)
        for x, y, z in c["pontos"]:
            assert 0.0 < y < m["h"] and 0.0 < z < m["bw"]
    com_placa = sum(1 for c in m["cordoalhas"] for t in (c["tipo_ini"], c["tipo_fim"]) if t in ("A", "P"))
    assert len(m["ancoragens"]) == com_placa


def test_cordoalha_sai_na_placa_da_face(caso):
    _vp, _doc, m = caso
    zs_placas = sorted(round(a["z"], 2) for a in m["ancoragens"] if a["x"] == 0.0)
    zs_cordoalhas = sorted(round(c["pontos"][0][2], 2) for c in m["cordoalhas"] if c["tipo_ini"])
    assert zs_cordoalhas == zs_placas


def test_colocacao_3d_sem_colisao_grave(caso):
    _vp, doc, m = caso
    c = co.do_documento(doc)
    assert c.origem == "viga protendida" and not c.editavel
    # a passiva entra junto (frente «Detalhe de armadura em 3D», 23/11/2026; P.4e3d2), com o mesmo zero em X
    cordoalhas = [b for b in c.barras if b.papel == "cordoalha"]
    assert len(cordoalhas) == len(m["cordoalhas"]) and len({p.elemento_id for p in c.pecas}) == len(m["ancoragens"])
    assert len(c.barras) > len(cordoalhas)
    assert c.hospedeiros[0].comprimento == pytest.approx(m["L"] / 100)
    # as cordoalhas entre si e com o concreto: nada grave (a pele × cordoalha junto das ancoragens é conflito real do
    # detalhe, que a verificação tem de acusar)
    ocorr = oc.verificar(cordoalhas, c.hospedeiros, c.contatos)
    graves = [o for o in ocorr if getattr(o, "severidade", "") == "grave"]
    assert graves == [], [type(o).__name__ for o in graves]


def test_bloco_realista_da_ancoragem_do_vigacalc(caso):
    """A placa: 13 × 5,6 cm (D50), apoiada no concreto em u = 5,62 cm da face (PLACA do app) e maciça com 7 mm
    (`ancoragem_3d.PLACA_ESPESSURA`, forma da foto do catálogo, 23/11); em pé, os 13 cm na vertical. Na ancoragem
    da face x = 0 (sentido +x), em m: x de 0,0492 a 0,0562,
    Z (para cima) em y ± 0,065 e Y (largura) em z ± 0,028. As cores são as do app (ferro 0x8d949a, cap 0xf2c230)."""
    from estructo.protensao import ancoragem_3d as a3
    _vp, _doc, m = caso
    an = next(a for a in m["ancoragens"] if a["x"] == 0.0 and not a["deitada"])
    pecas = a3.malhas_da_ancoragem(an)
    placa = pecas[0][1]                                   # 1ª peça: a placa de apoio
    assert pecas[0][0] == "ferro"
    assert placa[:, 0].min() == pytest.approx(0.0492) and placa[:, 0].max() == pytest.approx(0.0562)
    assert placa[:, 2].min() == pytest.approx(an["y"] / 100 - 0.065)
    assert placa[:, 2].max() == pytest.approx(an["y"] / 100 + 0.065)
    assert placa[:, 1].max() - placa[:, 1].min() == pytest.approx(0.056)
    assert {mat for mat, _v, _t in pecas} == {"ferro", "cunha", "cap", "tubo", "pocket"}     # ativa: com o pocket
    assert a3.CORES["ferro"] == pytest.approx((0x8D / 255, 0x94 / 255, 0x9A / 255))
    assert a3.CORES["cap"] == pytest.approx((0xF2 / 255, 0xC2 / 255, 0x30 / 255))


# --- 27/11/2026: a «Elevação» da janela «Ferros em 3D» corta as ancoragens --------------------------------------
def _arestas_abertas(t) -> int:
    from collections import Counter
    c = Counter(tuple(sorted(par)) for a, b, k in t for par in ((a, b), (b, k), (k, a)))
    return sum(1 for n in c.values() if n != 2)


@pytest.mark.parametrize("tipo", ["A", "P"])
def test_pecas_da_ancoragem_sao_malhas_fechadas(tipo):
    """Oráculo topológico: num sólido fechado cada aresta é de exatamente dois triângulos. A metade da cunha (arco de
    π − 2·fenda) tem as tampas planas presas aos vértices do perfil nas pontas do arco."""
    from estructo.protensao import ancoragem_3d as a3
    for mat, _v, t in a3.pecas_locais(tipo):
        assert _arestas_abertas(t) == 0, mat


def test_perfil_da_cunha_e_poligono_simples():
    """A parede da ponta fina da cunha é r(c1) − 0,66 ≈ 0,07 cm: a ponta de fora não pode entrar no furo (raio
    FURO_CUNHA), senão o perfil se cruza. Oráculo: polígono simples de n vértices triangula em n − 2 triângulos, e o
    último ponto de fora (logo antes do 1º dente, no furo) tem r > FURO_CUNHA."""
    from estructo.protensao import ancoragem_3d as a3
    perfil = a3.perfil_da_cunha()
    _pts, tris = a3.triangular(perfil)
    assert len(tris) == len(perfil) - 2
    i_furo = next(i for i, (r, _u) in enumerate(perfil) if r == a3.FURO_CUNHA)
    assert perfil[i_furo - 1][0] > a3.FURO_CUNHA


def test_corte_da_vista_3d_passa_pelas_ancoragens(caso):
    """Planos em toda a ancoragem (as três direções, 19 posições cada): a seção do corte da vista 3D sempre sai
    (antes a cunha aberta e cruzada fazia a «Elevação» falhar com «polígono não triangulável»)."""
    import numpy as np
    from estructo.geometria import secao_corte as sc
    from estructo.protensao import ancoragem_3d as a3
    _vp, _doc, m = caso
    for an in m["ancoragens"][:2]:
        for _mat, v, t in a3.malhas_da_ancoragem(an):
            for eixo in range(3):
                n = np.zeros(3)
                n[eixo] = 1.0
                for f in np.linspace(0.05, 0.95, 19):
                    p = np.zeros(3)
                    p[eixo] = v[:, eixo].min() + f * np.ptp(v[:, eixo])
                    sc.secoes_da_malha(v, t, np.zeros(len(t), dtype=np.int64), p, n)

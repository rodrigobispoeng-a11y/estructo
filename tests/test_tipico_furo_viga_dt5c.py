"""DT.5c: típico de reforço de furo em viga preenchido com os dados da viga e do furo lançado (D-1381; cartão do Eng.
Rodrigo de 08/12/2026: «Folha de vigas, área de típicos»).

Caso (o do V.6c4b2, `test_vigas_v6c4b2_furos_pecas`): biapoiada de 5 m entre P1 (faces −0,10 e 0,10) e P2, 20 × 50, c =
2,5 cm; abertura de 30 × 15 cm com centro em s = 1,50 m e topo a 17,5 cm do topo. Peças do reforço calculadas à mão
naquele teste: embaixo 3 φ10, ℓb = 38, C = 106; em cima 2 φ8, ℓb = 44 (má aderência), C = 118; estribos dos banzos 3 φ5
15 × 12 em cima e embaixo; suspensão 4 φ5 (2 de cada lado) 15 × 45, faixa 17,5.

Oráculo à mão do típico preenchido:
- distância do P1 à borda do furo: 1,50 − 0,15 − 0,10 = 1,25 m = 125 cm ≤ 3h = 150: em verdadeira grandeza;
- corte A-A: a de cima = 17,5, hf = 15, a de baixo = 50 − 17,5 − 15 = 17,5; h = 50; b = 20;
- cadeias: «38 | 30 | 38» embaixo e, com ℓb diferente em cima, «44 | 30 | 44»;
- estribos de suspensão a 2 e 2 + mín(5; (17,5 − 2)/1) = 7 cm de cada borda do furo;
- estribos curtos a L/3 = 10 cm, o 1º a 5 cm da borda esquerda do furo (as abscissas relativas 5, 15, 25).
"""
from __future__ import annotations

import itertools

import pytest

from estructo.aplicacoes import tipico_furo_vigas as tfv
from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import padrao_tipicos as pt
from estructo.desenho import tipico_furo_viga as tf
from estructo.vigas.entrada import ApoioViga, FuroNaViga
from tests.test_tipico_furo_viga import (
    test_nenhum_texto_sobre_linha_nem_sobre_outro_texto as _sem_sobreposicao,
)
from tests.test_vigas_v6c4b2_furos_pecas import _caso


@pytest.fixture(scope="module")
def caso():
    res, arm = _caso()
    (fa,) = arm.furos
    return res, arm, fa


@pytest.fixture(scope="module")
def m(caso):
    return tf.medidas_do_furo(*caso)


@pytest.fixture(scope="module")
def det(m):
    return tf.detalhe(m.v, m)


def _textos(det, nivel=None):
    saida = []
    for i, a in enumerate(det.anotacoes):
        if a.tipo == "Texto" and (nivel is None or det.nivel_objetos[len(det.primitivas) + i] == nivel):
            saida.append(a.texto)
    return saida


def test_medidas_vem_da_viga_e_da_armacao(caso, m):
    _res, arm, fa = caso
    assert (m.b, m.h, m.c) == (pytest.approx(20.0), pytest.approx(50.0), pytest.approx(2.5))
    assert m.v.retangular and (m.v.comprimento, m.v.altura) == (pytest.approx(30.0), pytest.approx(15.0))
    assert m.topo == pytest.approx(17.5) and m.y_furo == pytest.approx(50 - 17.5 - 7.5)
    assert m.dist_apoio == pytest.approx(125.0) and m.apoio == "P1"
    assert (m.lb_inf, m.lb_sup) == (38, 44)
    assert (m.n1_inf.qtd, m.n1_inf.phi, m.n1_inf.comprimento) == (3, 10.0, 106)
    assert (m.n1_sup.qtd, m.n1_sup.phi, m.n1_sup.comprimento) == (2, 8.0, 118)
    for p in (m.n3, m.n4):
        assert (p.qtd, p.phi, p.b, p.h) == (3, 5.0, 15.0, 12)
    assert (m.n2.qtd, m.n2.phi) == (4, 5.0)
    # sem a numeração das posições (cartão do Eng. Rodrigo de 08/12/2026)
    assert {p.marca for p in (m.n1_inf, m.n1_sup, m.n2, m.n3, m.n4)} == {""}
    assert m.dispensa is False                              # 30 > 12 cm (13.2.5.1 b)
    assert m.borda_desenho == pytest.approx(125.0)          # ≤ 3h: verdadeira grandeza


def test_cotas_com_os_numeros_da_viga(det):
    cotas = sorted(_textos(det, pt.CAMADAS_FORMA["COTAS"]))
    assert cotas == sorted(["125", "38", "30", "38", "44", "30", "44", "17.5", "15", "17.5", "50", "20",
                            "15", "12", "15", "12"])


def test_chamadas_com_as_pecas_da_viga(caso, det):
    chamadas = [a.texto for a in det.anotacoes if a.tipo == "Chamada"]
    assert "3 ø10 C=106" in chamadas and "2 ø8 C=118" in chamadas
    assert any(c.startswith("2+2 ø5 C=") for c in chamadas)
    assert "2 ø8 + 3 ø10" in chamadas and chamadas.count("ESTRIBO ø5") == 2
    assert not any(" N" in c for c in chamadas)              # nenhuma posição
    assert "FURO F1 30 x 15" in chamadas
    assert "DET. REFORÇO DE FURO V1 F1 (20/50)" in _textos(det, pt.NIVEL_TITULO)
    soltos = _textos(det)
    assert soltos.count("3 ø5 C=67") == 2                                   # croquis: ⌈2·(15 + 12) + 2·6,25⌉ = 67
    assert "P1" in soltos
    notas = " ".join(soltos)
    assert "NÃO ATENDE" in notas and "13.2.5.1" in notas and "PRANCHA DE CADA VIGA" in notas


def test_estribos_na_elevacao_em_verdadeira_grandeza(det, m):
    """Verticais de ferro na elevação (as do corte e dos croquis ficam à direita de x_corte): suspensão a 2 e 7 cm das
    bordas, curtos a 5, 15 e 25 cm da borda esquerda (relativos à borda esquerda do furo)."""
    verticais = [p for i, p in enumerate(det.primitivas) if det.nivel_objetos[i] == pt.NIVEL_FERRO
                 and p.tipo == "Linha" and abs(p.pontos[0][0] - p.pontos[1][0]) < 1e-9]
    xs = sorted({round(p.pontos[0][0] * 100, 3) for p in verticais})
    elevacao = [x for x in xs if x < xs[0] + 100]
    passos = [round(b - a, 3) for a, b in itertools.pairwise(elevacao)]
    # 7−2 | 2+5 | 10 | 10 | 5+2 | 7−2
    assert passos == pytest.approx([5.0, 7.0, 10.0, 10.0, 7.0, 5.0])


def test_nenhum_texto_sobre_linha(det):
    _sem_sobreposicao(det)


def test_padrao_dos_tipicos(det):
    assert det.categoria == "Vigas" and det.escala == 25 and dt.validar_detalhe(det) == []
    assert all(nome == pt.nome_do_nivel(n) for n, nome in det.niveis)


def test_generico_continua_igual_ao_aprovado():
    """Sem viga, o desenho é o típico aprovado (DT.5/DT.5b), com as letras."""
    for v in tf.VARIANTES:
        a, b = tf.detalhe(v), tf.detalhe(v, tf.Medidas(v))
        assert [(p.tipo, p.pontos) for p in a.primitivas] == [(p.tipo, p.pontos) for p in b.primitivas]
        assert [(x.tipo, x.texto, x.pontos) for x in a.anotacoes] == [(x.tipo, x.texto, x.pontos) for x in b.anotacoes]
    assert "FURO Ø" in [a.texto for a in tf.detalhe().anotacoes]


def test_furo_circular_que_dispensa():
    """Ø10 no meio da altura (topo a 20 cm), centro a 2,50 m: borda a 2,50 − 0,05 − 0,10 = 2,35 m do P1 (> 3h = 1,5 m:
    o desenho para em 2h e a cota diz 235); b) 10 ≤ 12,5 e ≤ h/3; a) zona tracionada embaixo, no meio do vão;
    reforço construtivo (D-416). O Ø10 tem 4 mm no papel (1:25), menos que o texto «Ø10» com a folga: sai das
    cadeias (lb | Ø | lb e a | Ø | a) e fica só na chamada do furo; a = (50 − 10)/2 = 20 em cima e embaixo."""
    res, arm = _caso(FuroNaViga("F2", 2.5, 0.10, 0.10, 0.20, circular=True))
    (fa,) = arm.furos
    m = tf.medidas_do_furo(res, arm, fa)
    assert not m.v.retangular and m.v.comprimento == pytest.approx(10.0)
    assert m.dist_apoio == pytest.approx(235.0) and m.borda_desenho == pytest.approx(100.0)
    assert m.dispensa is True
    det = tf.detalhe(m.v, m)
    cotas = _textos(det, pt.CAMADAS_FORMA["COTAS"])
    assert "235" in cotas and "Ø10" not in cotas and cotas.count("20") == 3                    # a, a e b = 20
    assert "FURO F2 Ø10" in [a.texto for a in det.anotacoes if a.tipo == "Chamada"]
    assert "ATENDE ÀS CONDIÇÕES" in " ".join(_textos(det))
    _sem_sobreposicao(det)


def test_distancia_ao_apoio_a_mao():
    """Como o Det. Fk (V5: do pilar à esquerda): P1 0..0,2, P2 4,8..5,0; furo de 30 cm com centro em 1,0 → borda em
    0,85: 65 cm do P1. Antes do 1º pilar (centro em −0,5 num balanço): até o P1 à direita, 0,0 − (−0,35) = 35 cm."""
    aps = (ApoioViga("P1", "pilar", 0.0, 0.2), ApoioViga("P2", "pilar", 4.8, 5.0), ApoioViga("V9", "viga", 2.0, 2.2))
    assert tf.distancia_ao_apoio(aps, 1.0, 30.0) == (pytest.approx(65.0), "P1")
    assert tf.distancia_ao_apoio(aps, 3.0, 30.0) == (pytest.approx(265.0), "P1")
    assert tf.distancia_ao_apoio(aps, -0.5, 30.0) == (pytest.approx(35.0), "P1")
    assert tf.distancia_ao_apoio(aps[2:], 1.0, 30.0) == (None, "")


def test_furos_iguais_num_tipico_so(m):
    import dataclasses
    outro = dataclasses.replace(m, viga="V3", furo="F2", dist_apoio=140.0, apoio="P7")   # outra viga: junta
    diferente = dataclasses.replace(m, viga="V4", furo="F1", lb_inf=40)
    grupos = tf.agrupar([outro, m, diferente])
    assert len(grupos) == 2
    g = grupos[0]
    assert (g.viga, g.furo, g.iguais) == ("V3", "F2", (("V1", "F1"),))
    assert g.dist_apoio == pytest.approx(125.0) and g.rotulo_dist() == "125 (MÍN.)"
    assert g.titulo() == "DET. REFORÇO DE FURO V3 F2 = V1 F1 (20/50)"
    assert tfv.nome_do_documento(g) == "V3-F2=V1-F1"


def test_documento_da_pasta_vigas(caso):
    res, arm, _fa = caso
    docs, avisos = tfv.documentos("pav1", [(res, arm)])
    assert avisos == []
    (d,) = docs
    assert (d.tipo, d.pasta, d.pavimento_id, d.nome, d.escala) == ("detalhe_tipico", "vigas", "pav1", "V1-F1", 25)
    assert d.aplicacao["tipo"] == tfv.APLICACAO and d.aplicacao["furos"] == [["V1", "F1"]]
    assert not any(o.ferro is not None for o in d.objetos)        # o aço do reforço já está na relação da viga
    from estructo.aplicacoes import detalhar as dtl
    assert (d.tipo, d.aplicacao["tipo"]) in dtl.DETALHES_DO_TIPO["vigas"]


def test_gerar_detalhamento_poe_o_tipico_na_folha_da_viga(caso):
    """O «Gerar detalhamento» das vigas põe o típico na folha de vigas do pavimento, dentro do papel."""
    from test_fatia_laje_trelicada import _duas

    from estructo.aplicacoes import viga_desenho as vd
    from estructo.desenho import folha as fl
    from estructo.desenho import gerar_folhas as gf
    from estructo.modelo import comandos as cm
    from estructo.modelo.pranchas import CriteriosPranchas
    res, arm, _fa = caso
    _proj, ed, tipo = _duas()
    viga = vd.documento(res, arm, "V1")
    viga.pavimento_id = tipo.id
    (tipico,), _ = tfv.documentos(tipo.id, [(res, arm)])
    ed.documentos.extend([viga, tipico])
    criterios = CriteriosPranchas()
    r = gf.gerar(ed, {"vigas"}, [tipo.id], criterios, escritorio=True)
    assert any("típico(s) de furo" in linha for linha in r.resumo)
    for f in r.novas:
        ed.folhas.append(f)
    cm.aplicar(ed, r.diferenca)
    folha_de = {v.documento_id: v.folha_id for v in ed.vistas_folha}
    assert folha_de[tipico.id] == folha_de[viga.id]
    folha = next(f for f in ed.folhas if f.id == folha_de[tipico.id])
    assert fl.fora_do_papel(ed, folha, criterios) == []


def test_furos_iguais_de_vigas_diferentes_num_documento(caso):
    """Cartão do Eng. Rodrigo (08/12/2026): o mesmo furo em duas vigas (V1 e V3, numerações próprias) sai num típico só,
    «V1-F1=V3-F1», sem posições."""
    import dataclasses
    res, arm, _fa = caso
    res3 = dataclasses.replace(res, entrada=dataclasses.replace(res.entrada, nome="V3"))
    docs, avisos = tfv.documentos("pav1", [(res, arm), (res3, arm)])
    assert avisos == [] and [d.nome for d in docs] == ["V1-F1=V3-F1"]
    assert docs[0].aplicacao["furos"] == [["V1", "F1"], ["V3", "F1"]]
    titulos = [o.anotacao.texto for o in docs[0].objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert "DET. REFORÇO DE FURO V1 F1 = V3 F1 (20/50)" in titulos

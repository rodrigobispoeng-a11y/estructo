"""PRE.11b (24/12/2026, D-2928): a armadura negativa da capa, na viga pré-moldada com engaste na ligação.

Oráculos à mão. Peça 30 × 50 com capa de 15 cm (10 na largura dela e mesa de 90 × 5): 65 cm no total.
"""
import math

import pytest
from test_viga_etapas_pre11a import CAPA, DO_MODELO, FYD, _com_capa, _fctd
from test_viga_peca_armadura_pre16c import _edificio, _ferros, _textos
from test_viga_peca_unica_pre16c import _uniforme

from estructo.aplicacoes import detalhar
from estructo.aplicacoes import vigas_do_modelo as vm
from estructo.desenho import arvore_detalhes as ad
from estructo.modelo import elementos as el
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.vigas import capa_negativa as cn
from estructo.vigas import peca_etapas as pe
from estructo.vigas import peca_unica as pv

SEM_DENTE = dict(dente_inicio_c=0.0, dente_fim_c=0.0, dente_inicio_h=0.0, dente_fim_h=0.0)


# --- contas soltas ------------------------------------------------------------------------------------
def test_flexao_na_face_do_pilar():
    """187 kN·m em 30 × 60 (útil), fck 30: 0,85·fcd = 18214,3 kPa e 4371,4·x·(0,6 − 0,4·x) = 187, x = 0,07505 m;
    As = 4371,4 × 0,07505/43,478 = 7,546 cm² e z = 0,6 − 0,03002."""
    r = cn.flexao(187.0, 0.30, 0.60, 30.0)
    assert (r.area, r.x, r.z) == (pytest.approx(7.546, abs=0.003), pytest.approx(0.07505, abs=2e-5), pytest.approx(0.56998, abs=2e-5))


def test_flexao_sem_armadura_dupla():
    """Em x = 0,45·d: 18214,3 × 0,3 × 0,8 × 0,27 × (0,6 − 0,108) = 580,7 kN·m. A peça não tem aço comprimido atravessando a junta."""
    assert cn.flexao(580.0, 0.30, 0.60, 30.0).x == pytest.approx(0.27, abs=1e-3)
    assert cn.flexao(581.5, 0.30, 0.60, 30.0) is None


def test_distancia_ao_momento_nulo_na_viga_continua():
    """48 kN/m em 8 m com −187 nas pontas: M = −187 + 192·x − 24·x², nulo em 1,135 m. Do meio até lá, 2,865 m."""
    (xs, ms, _vs), = pv.do_portico([_uniforme(48.0, 8.0, -187.0, -187.0, n=800)], 0.0, 0.0, 8.0)
    assert ms[0] == -187.0
    m, av = pe.distancia_ao_momento_nulo(xs, ms, 8.0)
    assert m == pytest.approx(197.0) and av == pytest.approx(2.865, abs=0.002)


def test_tracao_da_capa_na_ponta():
    """Os 187 kN·m da ponta, com z = 0,56998: 328,1 kN, em 1,135 m."""
    (xs, ms, _vs), = pv.do_portico([_uniforme(48.0, 8.0, -187.0, -187.0, n=800)], 0.0, 0.0, 8.0)
    for final in (False, True):
        forca, av = cn.tracao_na_ponta(xs, ms, 8.0, final, 0.30, 0.60, 30.0)
        assert forca == pytest.approx(328.1, abs=0.2) and av == pytest.approx(1.135, abs=0.002)


def test_tracao_da_capa_sem_momento_negativo():
    (xs, ms, _vs), = pv.do_portico([_uniforme(48.0, 8.0)], 0.0, 0.0, 8.0)
    assert cn.tracao_na_ponta(xs, ms, 8.0, False, 0.30, 0.60, 30.0) is None


def test_tracao_da_capa_com_momento_negativo_no_vao_inteiro():
    """De −300 a −200 kN·m em 2 m, sem anular: pela junta passa só a diferença. x = 0,12475 e z = 0,5501 m com 300 kN·m;
    (300 − 200)/0,5501 = 181,8 kN em 2 m. Na outra ponta, a menor, a junta não é pedida."""
    xs, ms = [0.0, 1.0, 2.0], [-300.0, -250.0, -200.0]
    assert cn.tracao_na_ponta(xs, ms, 2.0, False, 0.30, 0.60, 30.0) == (pytest.approx(181.8, abs=0.1), pytest.approx(2.0))
    assert cn.tracao_na_ponta(xs, ms, 2.0, True, 0.30, 0.60, 30.0) is None


@pytest.mark.parametrize("xs, ms", [([-0.2, 1.0, 2.5], [-310.0, -250.0, -175.0]), ([-0.2, 1.0, 7.0], [-310.0, -250.0, 50.0])])
def test_tracao_da_capa_para_na_ponta_da_peca(xs, ms):
    """O diagrama do pórtico entra no pilar, mas a junta acaba na ponta da peça de 2 m: −300 a −200 kN·m, os mesmos 181,8 kN em 2 m,
    ainda que o menor momento, ou o nulo, esteja além dela."""
    assert cn.tracao_na_ponta(xs, ms, 2.0, False, 0.30, 0.60, 30.0) == (pytest.approx(181.8, abs=0.1), pytest.approx(2.0))


def test_junta_no_trecho_negativo_manda_no_estribo():
    """τSd = 328,1/(1,135 × 0,30) = 0,9636 MPa, acima do trecho positivo. fck 25: com ρ = 0,002 + 0,003·k,
    0,9·k·434,78·ρ + (0,3 + 0,3·k)·1,2825 = 0,9636, ou 1,1739·k² + 1,1674·k − 0,5789 = 0, k = 0,3632, ρ = 0,0030896 e
    As/s = 9,27 cm²/m."""
    elu = pv.do_portico([_uniforme(48.0, 8.0, -187.0, -187.0, n=800)], 0.0, 0.0, 8.0)
    r = pv.armar(_com_capa(elu=elu, negativas=((0.30, 0.60, 30.0), (0.30, 0.60, 30.0))))
    assert r.ligacao.tau_sd == pytest.approx(0.9636, rel=1e-3)
    assert 0.9 * FYD * 0.3632 * 0.0030896 + (0.3 + 0.3 * 0.3632) * _fctd(25) == pytest.approx(0.9636, rel=1e-3)
    assert r.ligacao.asw == pytest.approx(9.27, abs=0.01)
    assert r.msd == pytest.approx(197.0)                 # o positivo é o do pórtico, não o rebatido (384)
    assert all(f.asw >= 9.25 for f in r.faixas)


def test_junta_do_trecho_negativo_que_nao_resiste():
    elu = pv.do_portico([_uniforme(48.0, 8.0, -500.0, -500.0, n=800)], 0.0, 0.0, 8.0)
    fraca = pe.Capa(CAPA.faixas, 8.0)
    with pytest.raises(pv.PecaNaoAtende, match="ligação com a capa"):
        pv.armar(_com_capa(elu=elu, capa=fraca, q=20.0, negativas=((0.30, 0.60, 8.0), (0.30, 0.60, 8.0))))


# --- no edifício --------------------------------------------------------------------------------------
def _engastada(q=30.0, f=1.0, xs=(0.0, 6.0, 12.0), **campos):
    p, e = _edificio(xs, 0.30, 0.50, **{**DO_MODELO, **SEM_DENTE, **campos})
    next(c for c in p.criterios if c.chave == "pre_moldados_engaste_vigas").valor = f
    e.pavimentos[1].vigas[0].cargas.append(el.CargaAplicada("Permanente", q))
    return p, e


def _capas(docs):
    return [d for d in docs if d.aplicacao["tipo"] == "viga_capa"]


@pytest.fixture(scope="module")
def engastada():
    p, e = _engastada()
    grelhas = {}
    docs, avisos = detalhar.gerar(p, e, ("vigas",), grelhas=grelhas)
    return p, e, grelhas, docs, avisos


def test_viga_engastada_sai_por_peca_e_sem_a_tarja(engastada):
    _p, e, _g, docs, avisos = engastada
    assert {d.aplicacao["tipo"] for d in docs} == {"viga_peca", "viga_capa"}
    assert not any("NÃO EXECUTIVO" in t for d in docs for t in _textos(d))
    assert not any("negativa da capa ainda" in a or "biapoiadas" in a or "não sai no desenho" in a for a in avisos)
    assert "NÃO EXECUTIVO" not in dict(pc.avisos(e))["PRE-11"]


def test_barras_da_capa_sao_as_do_calculo_da_viga(engastada):
    _p, e, grelhas, docs, _a = engastada
    doc, = _capas(docs)
    viga = e.pavimentos[1].vigas[0]
    vp = grelhas[e.pavimentos[1].id].vigas[viga.id]
    de_cima = sorted((b.phi, b.qtd, b.comprimento) for b in vp.armacao.barras if b.face == "superior")
    assert sorted((f.bitola, f.quantidade, f.comprimento_cm) for f in _ferros(doc)) == de_cima
    assert doc.pavimento_id == e.pavimentos[1].id and doc.aplicacao["viga_id"] == viga.id


def test_area_no_apoio_do_meio_cobre_a_conta_a_mao(engastada):
    """d até o centro das barras (uma camada): 65 − 3 − estribo − φ/2, com o fck 30 do graute da junta."""
    _p, _e, _g, docs, _a = engastada
    meio = next(a for a in _capas(docs)[0].aplicacao["apoios"] if a["nome"] == "P2")
    d, m = meio["d"], meio["msd"]
    assert 0.58 < d < 0.62 and m > 100.0
    fcd = 0.85 * 30 / 1.4 * 1000 * 0.30 * 0.8
    x = (d - math.sqrt(d * d - 4 * 0.4 * m / fcd)) / 0.8
    assert meio["necessaria"] == pytest.approx(fcd * x / (FYD / 10), rel=1e-3)
    assert meio["adotada"] >= meio["necessaria"]


def test_peca_com_o_momento_do_portico(engastada):
    """O positivo da peça é menor que o da biapoiada, 1,4 × 30 × 6²/8 + peso ≈ 210 kN·m."""
    _p, _e, _g, docs, _a = engastada
    for d in docs:
        if d.aplicacao["tipo"] == "viga_peca":
            assert 60.0 < d.aplicacao["flexao"]["msd"] < 170.0


def test_dente_reduz_a_altura_da_ligacao():
    """Dente de 35 cm em peça de 50: a altura na ponta cai 15 cm, e a armadura cresce até a conta com ela fechar."""
    def meio(p, e):
        docs, _avisos = detalhar.gerar(p, e, ("vigas",))
        doc, = _capas(docs)
        return next(a for a in doc.aplicacao["apoios"] if a["nome"] == "P2")
    dentes = dict(dente_inicio_c=0.25, dente_fim_c=0.25, dente_inicio_h=0.35, dente_fim_h=0.35)
    com = meio(*_engastada(q=20.0, xs=(0.0, 6.0, 12.0), **dentes))
    sem = meio(*_engastada(q=20.0, xs=(0.0, 6.0, 12.0)))
    assert com["d"] == pytest.approx(sem["d"] - 0.15, abs=0.01)
    assert com["adotada"] >= com["necessaria"] > sem["necessaria"]


@pytest.mark.parametrize("q", [14.0, 14.5])
def test_dente_com_a_armadura_minima_governando(q):
    """Dente de 25 cm: a mínima da viga quase basta na ligação, e a majoração tem de passar dela para mudar a armadura."""
    dentes = dict(dente_inicio_c=0.25, dente_fim_c=0.25, dente_inicio_h=0.25, dente_fim_h=0.25)
    docs, _avisos = detalhar.gerar(*_engastada(q=q, **dentes), ("vigas",))
    doc, = _capas(docs)
    assert all(a["adotada"] >= a["necessaria"] for a in doc.aplicacao["apoios"])


def test_vao_curto_entre_longos():
    """No vão de 2 m o momento é negativo de ponta a ponta."""
    docs, avisos = detalhar.gerar(*_engastada(q=35.0, xs=(0.0, 9.0, 11.0, 18.0)), ("vigas",))
    assert _capas(docs) and not any("ligação com a capa" in a for a in avisos)


def test_ponta_articulada_nao_pede_para_articular():
    p, e = _engastada(q=40.0, xs=(0.0, 6.0))
    e.pavimentos[1].vigas[0].articulacoes = [{"s": 0.0, "lado": "inicio", "flexao": 0.0}]
    docs, avisos = detalhar.gerar(p, e, ("vigas",))
    assert _capas(docs) and not any("momento positivo" in a for a in avisos)


def test_capa_fina_nao_recebe_as_barras():
    """Capa de 5 cm: cobrimento de 2,5 a 3, estribo de 0,5 e barras de 20 mm ou mais passam dela."""
    p, e = _engastada(q=40.0, capa_alma_h=0.0, capa_h=0.05)
    docs, avisos = detalhar.gerar(p, e, ("vigas",))
    assert not _capas(docs) and {d.aplicacao["tipo"] for d in docs} == {"impossivel_dimensionar"}
    assert any("não cabem na capa" in a for a in avisos)


def test_metade_das_barras_atravessa_o_pilar():
    """Alma de 30 cm com barras em x = 5, 10, 20 e 25 cm: pilar de 30 recebe as quatro; de 12 cm, no eixo, as duas do meio;
    de 8 cm, nenhuma; deslocado para a borda, uma."""
    xs = (0.05, 0.10, 0.20, 0.25)
    assert cn.fracao_no_pilar(xs, 0.30, (-0.15, 0.15)) == 1.0
    assert cn.fracao_no_pilar(xs, 0.30, (-0.06, 0.06)) == 0.5
    assert cn.fracao_no_pilar(xs, 0.30, (-0.04, 0.04)) == 0.0
    assert cn.fracao_no_pilar(xs, 0.30, (0.06, 0.20)) == 0.25


def test_desenho_da_capa(engastada):
    _p, _e, _g, docs, _a = engastada
    doc, = _capas(docs)
    textos = " ".join(_textos(doc))
    assert "CAPA" in textos and "graute" in textos.lower() and "Junta" in textos
    assert not [f for f in _ferros(doc) if f.tipo == "estribo"]          # os estribos são da peça
    assert doc.escala == 50
    assert ad.pasta_efetiva(doc) == "vigas"                              # é da obra: não vai para a pasta das peças


def test_detalhar_grava_os_dois_desenhos():
    p, e = _engastada()
    r = detalhar.detalhar(p, e, ("vigas",))
    tipos = {x.objeto.aplicacao["tipo"] for x in r.diferenca.criados if x.tipo == "DocumentoDesenho"}
    assert tipos == {"viga_peca", "viga_capa"}


def test_solidarizada_na_montagem_avisa():
    p, e = _engastada(capa_ligacao=el.NA_MONTAGEM)
    docs, avisos = detalhar.gerar(p, e, ("vigas",))
    assert _capas(docs) and any("solidarizada na montagem" in a for a in avisos)


def test_viga_articulada_nao_tem_desenho_da_capa():
    p, e = _edificio((0.0, 8.0), 0.30, 0.50, **DO_MODELO)
    docs, _avisos = vm.documentos(p, e)
    assert not _capas(docs)

"""MET.37d a MET.37f: as obras gravadas antes ficam como estavam, e as chapas nas abas só saem onde ficam mesmo no alinhamento delas."""
import pytest

from estructo.aco import fabricacao as fb
from estructo.aplicacoes import metalica_desenho as md
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import perfis_metalicos as pf
from tests.test_chapa_de_no_no_banzo_u_met37e import BASE, D2, _so_uma
from tests.test_chapas_nas_abas_do_banzo_u_met37f import ABAS
from tests.test_macros_metalicas_met20d import _completo

W = "W 150 × 22,5"


def _criar(e, b, *chaves, **v):
    x = lgm.LigacaoMetalica(tipo=lgm.NO, pecas=[b[k].id for k in chaves], parametros=lgm.conferir(lgm.NO, v))
    cm.aplicar(e, lgm.lancar(e, [x]))
    return e.ligacoes_metalicas[-1]


def test_a_tesoura_lida_de_antes_guarda_o_montante_do_apoio_no_painel(qtbot):
    from estructo_ui.vista_trabalho.macros import PainelMacro
    from tests.test_macros_metalicas_met20d import _galpao, _tesoura
    _p, e = _galpao()
    c = _tesoura(e, quantidade=1, montante_do_apoio=W, perfil_apoio=cj.OUTRO_PERFIL)
    gravada = {k: x for k, x in c.parametros.items() if k not in ("perfil_apoio", "chapa_de_no", "chapa_nas_abas")}
    lida = cj.construir_conjunto({"tipo": cj.TESOURA, "parametros": gravada}, lambda _classe, dados, _nome: dados)
    c.parametros = lida["parametros"]
    painel = PainelMacro()
    qtbot.addWidget(painel)
    painel.abrir(cj.TESOURA, c)
    assert painel.valores()["perfil_apoio"] == cj.OUTRO_PERFIL and painel.valores()["montante_do_apoio"] == W


def test_a_ligacao_lida_de_antes_faz_uma_chapa_por_perfil():
    dados = lgm.construir_ligacao({"tipo": lgm.NO, "parametros": {"prender": lgm.SOLDADA}}, lambda _classe, d, _nome: d)
    assert dados["parametros"]["no_banzo"] == lgm.UMA_POR_PERFIL
    nova = lgm.construir_ligacao({"tipo": lgm.NO, "parametros": {"no_banzo": lgm.NO_MEIO}}, lambda _classe, d, _nome: d)
    assert nova["parametros"]["no_banzo"] == lgm.NO_MEIO


@pytest.mark.parametrize("v", [{"prender": lgm.PARAFUSADA}, {"prender": lgm.SOLDADA, "forma": lgm.RETANGULAR}, {"prender": lgm.SOLDADA, "no_banzo": lgm.UMA_POR_PERFIL}])
def test_as_de_antes_com_dois_perfis_u_no_no_ainda_se_refazem(v):
    _p, e, b = _so_uma(cantoneiras=cj.UMA_CANTONEIRA, montante=D2, diagonal=D2)
    x = _criar(e, b, "BS1", "D1", "M1", **v)
    antes = len(e.chapas_metalicas)
    assert antes and not x.problema
    cm.aplicar(e, lgm.lancar(e, [x]))
    assert len(e.chapas_metalicas) == antes and not e.ligacoes_metalicas[-1].problema


def test_o_u_laminado_de_aba_inclinada_e_recusado():
    """Na ponta a aba do U 6" é mais fina que na raiz: a face de dentro dela não fica no plano da cantoneira."""
    u = 'U 6" × 12,20'
    assert pf.aba_inclinada(pf.perfil(u)) and not pf.aba_inclinada(pf.perfil(BASE["banzo_superior"]))
    _p, e, b = _so_uma(banzo_superior=u, banzo_inferior=u)
    with pytest.raises(cm.ComandoRecusado, match="mais finas na ponta"):
        _criar(e, b, "BS1", "M2", "D2", **ABAS)
    with pytest.raises((cm.ComandoRecusado, cj.ConjuntoInvalido), match="espessura constante"):
        _so_uma(banzo_superior=u, banzo_inferior=u, cantoneiras=cj.DUAS_NAS_ABAS)


@pytest.mark.parametrize("chaves", [("BI1", "M2", "D1"), ("BS1", "M2"), ("BS1", "M2", "D2"), ("BI1", "M2")])
def test_o_banzo_de_pe_e_recusado(chaves):
    par = pf.em_u('L 2" × 1/4"', 190.5)
    _p, e, b = _so_uma(alma="De pé", montante=par, diagonal=par)
    with pytest.raises(cm.ComandoRecusado, match="em U deitado, aberto para"):
        _criar(e, b, *chaves, **ABAS)


def test_banzos_de_larguras_diferentes_dizem_por_que():
    with pytest.raises((cm.ComandoRecusado, cj.ConjuntoInvalido), match="da mesma largura"):
        _so_uma(banzo_inferior="U 150 × 60 × 3,00", cantoneiras=cj.DUAS_NAS_ABAS)


def test_a_chapa_mais_fina_que_a_aba_avisa():
    _p, e, b = _so_uma()
    x = lgm.LigacaoMetalica(tipo=lgm.NO, pecas=[b[k].id for k in ("BS1", "M2", "D2")], parametros=lgm.conferir(lgm.NO, {**ABAS, "espessura": 3.0}))
    assert any("mais fina que a aba" in a for a in gl.gerar(e, x).avisos)
    x.parametros["espessura"] = 4.75
    assert not any("mais fina" in a for a in gl.gerar(e, x).avisos)


def test_a_folha_sem_chapas_de_no_nao_fala_delas():
    p, e = _completo(**BASE, cantoneiras=cj.UMA_CANTONEIRA, montante=D2, diagonal=D2)[:2]
    assert fb.fabricacao(e, p.criterios).trelicas
    for d in (d for d in md.documentos(e, p.criterios)[0] if str(d.aplicacao.get("marca", "")).startswith("TS")):
        t = [x.texto for o in d.objetos for x in (o.anotacao, o.primitiva) if x is not None and getattr(x, "texto", "")]
        assert not any("com a chapa de nó entre elas" in q for q in t)


def test_uma_chapa_por_perfil_nao_puxa_o_outro_perfil_sozinha():
    _p, e, b = _so_uma()
    for opcao, pecas in ((lgm.UMA_POR_PERFIL, {"BS1", "D1"}), (lgm.NO_MEIO, {"BS1", "D1", "M1"})):
        [x] = gl.candidatas(e, lgm.NO, [b[k].id for k in ("BS1", "D1")], {"prender": lgm.SOLDADA, "no_banzo": opcao})
        assert set(x.pecas) == {b[k].id for k in pecas}

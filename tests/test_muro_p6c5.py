"""P.6c5a/b: o muro do modelo no editor (Armaduras › Muro), com o arranjo do cálculo (D-270), e a reconciliação quando
o muro ou o cálculo mudam: o detalhe gravado guarda os dados com que foi desenhado (`aplicacao["dados"]`), e fica
desatualizado quando os dados de hoje (muro + arranjo + materiais do cálculo refeito) diferem deles.

Oráculo: o T1 do `test_muro_p6c8a` com drenagem eficaz (o arranjo é o do `test_muro_p6c8d2`, Ø12,5 c/15 no fuste);
reconciliar refaz só os objetos gerados, o que foi desenhado à mão fica (D-153, `muro_desenho.refazer`).
"""
import copy
import math

import pytest

from estructo.aplicacoes import do_modelo as dmo
from estructo.aplicacoes import muro as am
from estructo.aplicacoes import muro_desenho as md
from estructo.fundacoes.muros import central as mc
from tests.test_muro_p6c8a import _caso


def _dados(**kw):
    ed, m = _caso(drenagem_eficaz=True, **kw)
    return ed, m, dmo.dados_do_muro(m, mc.calcular_muro(None, ed, m))


def test_detalhe_em_dia_e_desatualizado():
    ed, m, d = _dados()
    doc = md.novo(d)
    assert not md.desatualizado(doc, d)
    d2 = copy.deepcopy(d)
    d2.arranjo.fuste_aterro.espacamento = 0.10                          # o cálculo mudou o arranjo
    assert md.desatualizado(doc, d2)
    d3 = copy.deepcopy(d)
    d3.muro.altura = 3.2                                                # o muro mudou
    assert md.desatualizado(doc, d3)
    assert md.diferencas(doc, d3) == ["muro"] and md.diferencas(doc, d2) == ["arranjo"]


def test_documentos_do_muro_no_edificio():
    ed, m, d = _dados()
    _ed2, outro, d_outro = _dados()
    docs = [md.novo(d_outro), md.novo(d)]
    ed.documentos.extend(docs)
    assert md.documentos_do_muro(ed, m.id) == [docs[1]]
    assert md.documentos_do_muro(ed, outro.id) == [docs[0]]
    assert md.documentos_do_muro(ed, "nenhum") == []


def test_reconciliar_mantem_o_desenhado_a_mao():
    from estructo.desenho import documento as dd
    from estructo.desenho import detalhes_tipicos as dt
    from estructo.desenho.comandos_documento import aplicar
    ed, m, d = _dados()
    doc = md.novo(d)
    a_mao = dd.ObjetoDesenho(nivel=doc.niveis[0].numero, primitiva=dt.Primitiva("Linha", [(0.0, 0.0), (1.0, 0.0)]))
    doc.objetos.append(a_mao)
    d2 = copy.deepcopy(d)
    d2.arranjo.fuste_aterro.espacamento = 0.10
    aplicar(doc, md.refazer(doc, d2, doc.aplicacao["trecho"], doc.aplicacao["escala"], doc.aplicacao["perdas"]))
    assert not md.desatualizado(doc, d2) and a_mao in doc.objetos
    assert am.de_dict(doc.aplicacao["dados"]).arranjo.fuste_aterro.espacamento == pytest.approx(0.10)


def test_angulo_do_painel_nao_quebra_os_dados():
    """φ' em radianos no muro gravado: a ida e volta do documento compara igual (sem ruído de float)."""
    _ed, _m, d = _dados(inclinacao_aterro=math.radians(10.0))
    assert not md.desatualizado(md.novo(d), d)


def test_detalhe_lido_do_arquivo_continua_em_dia():
    """O detalhe gravado no projeto passa por JSON (as tuplas dos pontos viram listas): não fica desatualizado."""
    import json

    from estructo.desenho import documento as dd
    _ed, _m, d = _dados()
    doc = md.novo(d)
    lido = dd.DocumentoDesenho(**{**doc.__dict__, "aplicacao": json.loads(json.dumps(doc.aplicacao))})
    assert not md.desatualizado(lido, d)


pytest.importorskip("PySide6")
from tests.test_lancamento import janela_planta  # noqa: E402,F401  (fixture: Tipo do exemplo)


def _muro_no_modelo(janela, ed, tipo):
    from estructo.modelo import comandos as cmd
    from estructo.modelo import muros as mu
    m1 = mu.Muro(nome="M1", pontos=[(30.0, 40.0), (40.0, 40.0)], tensao_admissivel=200.0,
                 atrito_base=math.radians(30.0), integrado=False,
                 sobrecarga=10.0)       # o isolado; q = 10 kPa do caso original (o padrão passou a 20, D-450) (o integrado: P.6c9b)
    assert janela._executar_dominio(cmd.criar(ed, m1, tipo.id))
    m = tipo.muros[0]
    janela._ao_clicar_no_3d(m.id, False)
    return m


def test_armaduras_muro_abre_com_o_arranjo_do_calculo(janela_planta):
    janela, _planta, ed, tipo = janela_planta
    assert not janela.abrir_muro()                                           # nada selecionado
    m = _muro_no_modelo(janela, ed, tipo)
    assert janela.registro.obter("armaduras.muro").rotulo == "Muro" and janela.registro.implementado("armaduras.muro")
    assert janela.abrir_muro()                                               # calcula na hora (sem cálculo guardado)
    w = janela._janela_muro
    r = janela._calculos_muro[m.id][1]
    assert w.dados().arranjo == r.dimensionamento.arranjo and w.dados().muro == m
    assert not w.desatualizado() and not w.atualizar_bt.isEnabled()
    assert w.arranjo.text().startswith("fuste, face do aterro Ø")
    assert "em dia" in w.estado.text()
    # o muro do teste não atende ao deslizamento (o T1): a janela diz isso no título e no painel
    assert r.estado == mc.es.NAO_ATENDE and "(cálculo: não atende)" in w.windowTitle()
    assert w.situacao_rotulo.text().startswith("Cálculo do muro: NÃO ATENDE. MUR-02: FS ao deslizamento")
    w.close()


def test_detalhe_gravado_fica_desatualizado_e_atualiza(janela_planta):
    janela, _planta, ed, tipo = janela_planta
    m = _muro_no_modelo(janela, ed, tipo)
    assert janela.abrir_muro()
    w = janela._janela_muro
    assert w.gravar_no_projeto()
    (gravado,) = md.documentos_do_muro(ed, m.id)
    w.close()
    janela._ao_clicar_no_3d(m.id, False)                                     # gravar o detalhe muda a seleção
    janela._aplicar_propriedades({"altura": 3.2})                            # o muro mudou no painel
    assert m.altura == pytest.approx(3.2)
    janela._ao_clicar_no_3d(m.id, False)
    assert janela.abrir_muro()
    w = janela._janela_muro
    assert w.vista.doc.id == gravado.id and w.desatualizado() and "muro" in w.diferencas()
    assert "DESATUALIZADO" in w.estado.text() and w.atualizar_bt.isEnabled()
    assert w.atualizar() and not w.desatualizado() and w.dados().muro.altura == pytest.approx(3.2)
    assert w.vista.desfazer() is not False and w.desatualizado()             # o desfazer volta o detalhe de antes
    w.close()


def test_trecho_e_escala_refazem_o_desenho(janela_planta):
    janela, _planta, ed, tipo = janela_planta
    _muro_no_modelo(janela, ed, tipo)
    assert janela.abrir_muro()
    w = janela._janela_muro
    w.escala.setCurrentIndex(w.escala.findData(50))
    assert w.vista.doc.aplicacao["escala"] == 50 and w.vista.doc.escala == 50 and not w.desatualizado()
    w.close()


def test_situacao_do_muro():
    ed, m, _d = _dados()
    estado, texto = mc.situacao_do_muro(m, mc.calcular_muro(None, ed, m))
    assert estado == mc.es.NAO_ATENDE and texto.startswith("MUR-02: FS ao deslizamento 1,00 < 1,50")
    ed, m = _caso(drenagem_eficaz=True, tensao_admissivel=None)
    estado, texto = mc.situacao_do_muro(m, mc.calcular_muro(None, ed, m))
    assert estado == mc.es.NAO_VERIFICADO and texto.startswith("MUR-08")

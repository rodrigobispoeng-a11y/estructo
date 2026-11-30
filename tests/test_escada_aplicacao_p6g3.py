"""P.6g3: aplicação Escada no editor, com o arranjo editável e a reconciliação com a escada do modelo.

Oráculo do arranjo trocado (conta à mão, como na P.6g1, com a E1 do exemplo: vão em projeção, largura 1,20 m,
c = 2,5 cm): N1 c/12,5 em vez de c/15 → na largura 1,20 − 2 × 0,025 = 1,15 m: ⌊1,15 / 0,125⌋ + 1 = 9 + 1 = 10 barras
(c/15 dava ⌊7,67⌋ + 1 = 8, o oráculo da P.6g1).
"""
import json
from dataclasses import replace

import pytest

from estructo.aplicacoes import escada_aplicacao as ea
from estructo.aplicacoes import escada_lisa as el
from estructo.desenho import documento as dd


def _modelo():
    from tools.exemplo_3d import projeto_exemplo
    e = projeto_exemplo().edificios[0]
    pav = next(p for p in e.pavimentos if p.escadas)
    return e, pav, pav.escadas[0]


def test_dados_gravados_e_lidos_do_arquivo_continuam_em_dia():
    e, pav, esc = _modelo()
    d = ea.dados_da_escada(e, pav, esc)
    doc = ea.novo(d)
    assert doc.multiplicador == pav.repeticoes and ea.diferencas(doc, d) == []
    lido = dd.DocumentoDesenho(**{**doc.__dict__, "aplicacao": json.loads(json.dumps(doc.aplicacao))})
    assert ea.diferencas(lido, d) == [] and ea.dados(lido).escada == esc
    assert ea.documentos_da_escada(type("E", (), {"documentos": [doc]})(), esc.id) == [doc]


def test_escada_mudada_fica_desatualizada_e_o_arranjo_e_do_detalhe():
    e, pav, esc = _modelo()
    par = replace(el.ParametrosEscada(), espacamento_principal=0.125)
    doc = ea.novo(ea.dados_da_escada(e, pav, esc, par))
    # com os apoios do modelo vale a rotina de escadas (D-541, 23/11/2026): q = 1 + ⌈(1,20 − 2·0,025)/0,125⌉ =
    # 1 + ⌈9,2⌉ = 11 (antes, ⌊9,2⌋ + 1 = 10)
    assert next(p for p in doc.aplicacao["pecas"] if p["marca"] == 1)["quantidade"] == 11
    esc.espessura = 0.14
    hoje = ea.dados_da_escada(e, pav, esc)                       # arranjo de partida: não conta como diferença
    assert ea.diferencas(doc, hoje) == ["escada"]


def test_arranjo_fora_da_faixa_e_recusado():
    e, pav, esc = _modelo()
    with pytest.raises(ValueError):
        ea.novo(ea.dados_da_escada(e, pav, esc, replace(el.ParametrosEscada(), bitola_principal=7.0)))
    from estructo.desenho import comandos_documento as cd
    doc = ea.novo(ea.dados_da_escada(e, pav, esc))
    with pytest.raises(cd.ComandoRecusado):
        ea.refazer(doc, ea.dados_da_escada(e, pav, esc, replace(el.ParametrosEscada(), fracao_negativa=0.9)))


def test_a_prancha_sai_pela_aplicacao():
    """Os detalhes da prancha de escadas (P.6g2) levam os dados: reabrir pela aplicação reconcilia."""
    e, pav, _esc = _modelo()
    (doc,), _avisos = el.documentos(e, pav)
    assert doc.aplicacao["tipo"] == "escada" and isinstance(doc.aplicacao["dados"], dict)


pytest.importorskip("PySide6")
from tests.test_lancamento import janela_planta  # noqa: E402,F401  (fixture: Tipo do exemplo)


def test_armaduras_escada_abre_edita_grava_e_reconcilia(janela_planta):
    janela, _planta, ed, tipo = janela_planta
    assert not janela.abrir_escada()                              # nada selecionado
    import copy

    from estructo.modelo import comandos as cmd
    _e, _p, e1 = _modelo()
    assert janela._executar_dominio(cmd.criar(ed, replace(copy.deepcopy(e1), id="E1-teste", apoios=[]), tipo.id))
    esc = tipo.escadas[0]
    janela._ao_clicar_no_3d(esc.id, False)
    assert janela.registro.obter("armaduras.escada").rotulo == "Escada"
    assert janela.registro.implementado("armaduras.escada")
    assert janela.abrir_escada()
    w = janela._janela_escada
    assert not w.desatualizado() and not w.atualizar_bt.isEnabled() and "em dia" in w.estado.text()
    # P.12c-escada4: o detalhe novo da lisa sai pelo cálculo; ajuste manual do arranjo refaz com desfazer
    inicial = w.dados().parametros
    assert inicial.calculado
    manual = 0.125 if inicial.espacamento_principal != pytest.approx(0.125) else 0.15
    w.campos["espacamento_principal"].setValue(100 * manual)
    assert w.dados().parametros.espacamento_principal == pytest.approx(manual), w.mensagem.text()
    assert not w.dados().parametros.calculado                    # ajustado à mão: fica no detalhe
    assert w.vista.desfazer() is not False
    assert w.dados().parametros == inicial
    w.campos["espacamento_principal"].setValue(100 * manual)
    assert w.gravar_no_projeto()
    (gravado,) = ea.documentos_da_escada(ed, esc.id)
    w.close()
    esc.espessura = 0.15                                         # a escada mudou no modelo
    janela._ao_clicar_no_3d(esc.id, False)
    assert janela.abrir_escada()
    w = janela._janela_escada
    assert w.vista.doc.id == gravado.id and w.diferencas() == ["escada"] and "DESATUALIZADO" in w.estado.text()
    assert w.atualizar() and not w.desatualizado()
    assert w.dados().escada.espessura == pytest.approx(0.15)
    assert w.dados().parametros.espacamento_principal == pytest.approx(manual)    # o arranjo do detalhe ficou
    w.close()
    # P.12c-escada4 (revisão): detalhe com arranjo calculado é refeito pelo cálculo da escada de hoje
    calc = ea.dados_da_escada(ed, tipo, esc)
    doc = ea.novo(calc)
    esc.espessura = 0.17
    from estructo_ui.janelas.escada import JanelaEscada
    w2 = JanelaEscada(doc, ea.dados_da_escada(ed, tipo, esc, calc.parametros))
    assert w2.desatualizado() and w2.atualizar()
    assert w2.dados().parametros == ea.dados_da_escada(ed, tipo, esc).parametros != calc.parametros
    w2.close()

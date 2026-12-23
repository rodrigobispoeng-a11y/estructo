"""EM.25 (23/12/2026): o corte esquemático e as notas de fôrmas do «Gerar detalhamento» também guardam a marca da
emissão, e a 1ª emissão depois dele não os refaz se a estrutura não mudou.

Oráculos: a marca gravada é a que a emissão calcula depois de o gerar terminar (com as cotas dos outros pavimentos já
lançadas); muda com a estrutura e com o arquivo do template; o corte desenhado sem a escala não a leva.
"""
from __future__ import annotations

import pytest

from estructo.desenho import emitir as emt
from estructo.desenho import gerar_folhas as gf
from estructo.desenho import locacao_estacas as le
from estructo.desenho import planta_folha as plf
from estructo.desenho import template_escritorio as te
from estructo.modelo import DesenhoPlanta
from estructo.modelo import comandos as cm
from estructo.modelo.pranchas import CriteriosPranchas
from tests.test_emitir_p7l import _montado
from tests.test_planta_corte_na_folha_27_11 import _retangulo


@pytest.fixture
def notas(monkeypatch, tmp_path):
    """Um template de mentira: as notas são um retângulo."""
    arquivo = tmp_path / "template.dxf"
    arquivo.write_text("x", encoding="utf-8")
    monkeypatch.setattr(te, "caminho", lambda: arquivo)
    monkeypatch.setattr(te, "leva_notas", lambda *a: True)
    monkeypatch.setattr(te, "simbologia", lambda n=1.0: None)
    monkeypatch.setattr(te, "notas", lambda e, n=1.0: _retangulo(100 * n, 50 * n))
    return arquivo


def _gerar(corte):
    projeto, e, _s1 = _montado()
    pav = next(p for p in e.pavimentos if p.nome == "Tipo")

    def planta(pid, escala=None, locacao=""):
        return _retangulo(10000, 6000), escala or 50
    planta.marca = lambda: plf.entrada_do_modelo(projeto, e)
    planta.marca_da_estrutura = lambda: plf.entrada_da_estrutura(projeto, e)
    r = gf.gerar(e, {"formas"}, [pav.id], CriteriosPranchas(), planta=planta, corte=corte)
    e.folhas.extend(r.novas)
    cm.aplicar(e, r.diferenca)
    return projeto, e


def _com_escala(pid, escala=None):
    return _retangulo(30000, 40000, "CORTE")


def _os(e, *tipos):
    docs = {d.id: d for d in e.documentos if d.tipo in tipos}
    folhas = {f.id: f for f in e.folhas}
    return [(docs[v.documento_id], v, folhas[v.folha_id]) for v in e.vistas_folha if v.documento_id in docs]


def test_marca_da_estrutura_e_a_da_emissao():
    projeto, e, _s1 = _montado()
    assert plf.entrada_da_estrutura(projeto, e, "c") == plf.entrada_do_modelo(projeto, e, "c").estrutura
    assert plf.entrada_da_estrutura(projeto, e, "c") != plf.entrada_da_estrutura(projeto, e, "d")


def test_emissao_depois_do_gerar_nao_refaz_o_corte(monkeypatch):
    projeto, e = _gerar(_com_escala)
    (doc, v, folha), = _os(e, plf.TIPO_CORTE)
    # as cotas de outro pavimento, lançadas depois do corte, mudam a marca do modelo e não a dele
    antes = plf.entrada_do_modelo(projeto, e)
    outro = next(p for p in e.pavimentos if p.nome != "Tipo")
    outro.desenhos.append(DesenhoPlanta(tipo="Cota linear", pontos=[(0, 0), (1000, 0), (1000, 500)]))
    assert plf.entrada_do_modelo(projeto, e) != antes
    assert plf.entrada_do_modelo(projeto, e).estrutura == antes.estrutura
    chamadas = []
    monkeypatch.setattr(emt, "_DESENHO_DO_PROCESSO", lambda *a: chamadas.append(a) or _retangulo(1, 1))
    assert emt._refazer_aqui(projeto, e, folha, [doc.id], plf.entrada_do_modelo(projeto, e)) == []
    assert chamadas == []
    e.pavimentos[0].nome += " novo"                          # o corte escreve o nome dos pavimentos
    assert len(emt._refazer_aqui(projeto, e, folha, [doc.id], plf.entrada_do_modelo(projeto, e))) == 1
    assert len(chamadas) == 1


def test_corte_sem_escala_nao_leva_a_marca():
    _projeto, e = _gerar(lambda pid: _retangulo(30000, 40000, "CORTE"))
    (doc, _v, _f), = _os(e, plf.TIPO_CORTE)
    assert "entrada" not in doc.aplicacao


def test_notas_com_a_marca_do_template(notas):
    projeto, e, _s1 = _montado()
    folha = next(f for f in e.folhas)
    feitos = []

    def planta():
        return None
    planta.marca_da_estrutura = lambda: plf.entrada_da_estrutura(projeto, e)
    gf._notas_do_template(e, folha, e.pavimentos[0].id, 100.0, CriteriosPranchas(),
                          lambda doc, posicoes: feitos.append((doc, posicoes)), planta)
    (doc, ((n, _pos),)), = feitos

    class Vista:
        escala = n

    def chave():
        return plf.chave_de_entrada(plf.entrada_do_modelo(projeto, e), doc, Vista, folha)
    assert doc.tipo == plf.TIPO_NOTAS and plf.refeito_com_a_marca(doc, chave())
    notas.write_text("outro template", encoding="utf-8")
    assert not plf.refeito_com_a_marca(doc, chave())


def test_planta_das_estacas_com_a_marca_da_folha_dela():
    projeto, e, _s1 = _montado()

    def planta(pid, escala=None, locacao=""):
        return None
    planta.marca = lambda: plf.entrada_do_modelo(projeto, e)

    class Folha:
        locacao = le.LOCACAO_ESTACAS

    class Vista:
        escala = 50
    doc = plf.documento(plf.TIPO_PLANTA, "P", _retangulo(1000, 1000), 50, e.pavimentos[0].id)
    gf._marcar_entrada(doc, planta, Folha(), 50)                   # desenhada sem a locação: sem marca
    assert "entrada" not in doc.aplicacao
    gf._marcar_entrada(doc, gf._planta_das_estacas(planta), Folha(), 50)
    assert plf.refeito_com_a_marca(doc, plf.chave_de_entrada(plf.entrada_do_modelo(projeto, e), doc, Vista, Folha()))


def test_conferir_uma_folha_monta_so_os_desenhos_dela(monkeypatch):
    """A emissão pergunta folha a folha pela fôrma alterada e pelos textos rápidos: os desenhos das outras ficam por
    montar (na OBRA-7, os 517 custavam 2 s)."""
    from dataclasses import asdict

    from estructo.modelo.documentos_sob_demanda import ListaDocumentos
    from estructo.tqs.forma_importada import detalhes_alterados_nas_folhas
    _projeto, e = _gerar(_com_escala)
    folha = next(f for f in e.folhas if any(v.folha_id == f.id for v in e.vistas_folha))
    dela = {v.documento_id for v in e.vistas_folha if v.folha_id == folha.id}
    e.documentos = ListaDocumentos.lidos([asdict(d) for d in e.documentos], "documentos")
    antes = e.documentos.pendentes()
    assert antes > len(dela)
    assert detalhes_alterados_nas_folhas(e, [folha.id]) == []
    assert emt.plantas_de_lajes_rapidas_na_folha(e, folha.id) == []
    assert antes - e.documentos.pendentes() <= len(dela)


def test_a_fonte_do_aplicativo_entra_na_marca_e_vai_ao_processo():
    """O corte mede os textos com a fonte do aplicativo (Configurações › Tamanho do texto): outra fonte, outra marca, e o
    processo da emissão refaz com a da janela."""
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication

    from estructo_ui.principal import desenhos_da_folha as ddf
    app = QApplication.instance() or QApplication([])
    projeto, e = _gerar(_com_escala)
    (doc, v, folha), = _os(e, plf.TIPO_CORTE)
    antes = QFont(app.font())
    grande = QFont(antes)
    grande.setPointSizeF(antes.pointSizeF() * 1.5)
    try:
        do_gerar = ddf.do_gerar(projeto, e, None, "", antes.toString())[0]
        marca = plf.entrada_da_estrutura(projeto, e, ddf.extra_da_marca(None))
        assert do_gerar.marca_da_estrutura() == marca == do_gerar.marca().estrutura
        com_a_media = ddf.refeito(projeto, e, folha, v, doc)
        com_a_grande = ddf.refeito(projeto, e, folha, v, doc, fonte=grande.toString())
        assert app.font().toString() == grande.toString()
        assert plf.entrada_da_estrutura(projeto, e, ddf.extra_da_marca(None)) != marca
        assert com_a_media is not None and com_a_grande is not None
    finally:
        app.setFont(antes)

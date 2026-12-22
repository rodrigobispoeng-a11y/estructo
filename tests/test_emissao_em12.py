"""EM.12 (13/12/2026, Eng. Rodrigo: «Pode fazer», a emissão mais rápida; 3º ranking de desempenho, item 10).

O carimbo do template do escritório era montado de novo a cada folha emitida (recorte do template, logotipo em
degradê, aperto dos textos e QR da localização): 11,3 s de 52 s na OBRA-3 (36 folhas). Agora uma vez por template e
link da localização. E a preparação das folhas em segundo plano (EM.9) para durante a emissão, que disputava o
interpretador com ela.

Oráculos: o bloco do carimbo em cada folha igual, entidade por entidade, ao montado do zero pelo `carimbo()`; o
`carimbo()` chamado uma vez para várias folhas e de novo quando o link muda; a linha de fundo parada no começo da
emissão e pedida de novo no fim.
"""
from __future__ import annotations

from estructo.desenho import template_escritorio as te
from tests.test_template_escritorio_07_12 import com_template  # noqa: F401 (fixture)


def _entidades(layout):
    return [(e.dxftype(), repr(sorted((k, v) for k, v in e.dxfattribs().items() if k not in ("handle", "owner"))))
            for e in layout]


def _folha():
    from estructo.modelo.pranchas import CriteriosPranchas
    from tests.test_planta_corte_na_folha_27_11 import _edificio
    from tests.test_tabela_consumo_sobre_carimbo_07_12 import _gerar
    projeto, ed, pav, hist = _edificio()
    c = CriteriosPranchas()
    return projeto, ed, _gerar(ed, hist, pav, c), c


def test_carimbo_montado_uma_vez_e_igual_ao_do_zero(com_template, tmp_path, monkeypatch):  # noqa: F811
    from estructo.desenho import saida_folha as sf
    projeto, ed, folha, c = _folha()
    montagens = []
    original = te.carimbo

    def contar(*a, **k):
        montagens.append(1)
        return original(*a, **k)

    monkeypatch.setattr(te, "carimbo", contar)
    te._CACHE.clear()
    blocos = [sf.dxf_da_folha(projeto, ed, folha, c).blocks[te.NOME_BLOCO_CARIMBO] for _ in range(3)]
    assert len(montagens) == 1
    do_zero = original()
    for b in blocos:
        assert _entidades(b) == _entidades(do_zero.modelspace())
    # o link da localização muda: o QR muda, o carimbo é montado de novo
    link = tmp_path / te.ARQUIVO_LOCALIZACAO
    link.write_text("https://exemplo.invalido/mapa\n", encoding="utf-8")
    monkeypatch.setenv(te.VARIAVEL_LOCALIZACAO, str(link))
    b = sf.dxf_da_folha(projeto, ed, folha, c).blocks[te.NOME_BLOCO_CARIMBO]
    assert len(montagens) == 2 and any(e.dxftype() == "SOLID" for e in b)
    assert _entidades(b) == _entidades(original().modelspace())


def test_emissao_para_o_preparo_das_folhas_e_pede_de_novo_no_fim(qtbot, tmp_path, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    from tests.test_emitir_p7l import _montado
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    projeto, e, _ = _montado()
    j.definir_projeto(projeto)
    eventos = []

    class Preparo:
        def ocupado(self):
            return True

        def parar(self):
            eventos.append("parar")

    j._preparo_folhas = Preparo()
    monkeypatch.setattr(j, "_gravar_planta", lambda ed, pav, caminho: open(caminho, "w").close())
    from estructo.desenho import emitir as emt
    original = emt.emitir

    def emitir(*a, **k):
        eventos.append("emitir")
        j._preparar_folhas_agora()                # um pedido no meio (as plantas refeitas) não recomeça a linha
        return original(*a, **k)

    monkeypatch.setattr(emt, "emitir", emitir)
    monkeypatch.setattr(j, "pedir_preparo_das_folhas", lambda: eventos.append("pedir"))
    monkeypatch.setattr(j, "preparo_das_folhas", lambda: eventos.append("começou no meio"))
    r = j.emitir_folhas(str(tmp_path), [e.folhas[0].id], ["dxf"], False, "14/11/2026")
    assert r is not None and len(r.arquivos) == 1
    assert eventos == ["parar", "emitir", "pedir"]
    assert not j._emitindo

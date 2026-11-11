"""J.14d: configuração do DWG (layer, cor, tipo de linha e espessura), iniciada pelas layers da fôrma."""
from __future__ import annotations

import pytest

from estructo.desenho import config_dwg as cd
from estructo.desenho import esquema_plotagem as ep


def test_padrao_vem_das_layers_da_forma():
    """Oráculo: a parte "contorno" do Pilar no estado fôrmas do esquema padrão tem nível N, estilo E e a pena do nível
    N tem espessura W (lidos do esquema, que é a fonte); a layer padrão é PILAR-CONTORNO com cor N, o tipo de linha do
    acad.lin de E e W mm. "Furo de viga › quadro" vira FURO_DE_VIGA-QUADRO; "Nível › símbolo", NIVEL-SIMBOLO."""
    esq = ep.padrao()
    cfg = cd.padrao(esq)
    p = esq.propriedades("Pilar", "contorno", "formas")
    c = cfg.layer("Pilar", "contorno")
    assert (c.layer, c.cor, c.tipo_linha, c.espessura_mm) == (
        "PILAR-CONTORNO", p.nivel, cd.TIPOS_LINHA_DWG[p.estilo_linha], esq.pena_impressa(p.nivel).espessura_mm)
    assert cd.nome_padrao("Furo de viga", "quadro") == "FURO_DE_VIGA-QUADRO"
    assert cd.nome_padrao("Nível", "simbolo") == "NIVEL-SIMBOLO"
    assert cd.lineweight(0.17) == 0.18 and cd.lineweight(0.14) == 0.13   # empate 0,13/0,15 → o mais fino
    assert all(len(v) == len(ep.PARTES[o]) for o, v in cfg.partes.items())


def test_sobreposicao_exportar_importar_e_erros(tmp_path):
    base = cd.padrao()
    cfg = cd.aplicar_sobre(base, {"partes": {"Viga": {"face": {"layer": "FORMA-VIGA", "cor": 256}}}})
    assert cd.diferencas(base, cfg) == {"partes": {"Viga": {"face": {"layer": "FORMA-VIGA", "cor": 256}}}}
    assert "FORMA-VIGA" in cfg.layers()
    caminho = cd.exportar(cfg, tmp_path / f"x{cd.EXTENSAO}")
    assert cd.importar(caminho) == {"partes": {"Viga": {"face": {"layer": "FORMA-VIGA", "cor": 256}}}}
    for ruim in ({"partes": {"Viga": {"face": {"layer": "COM ESPAÇO"}}}},
                 {"partes": {"Viga": {"face": {"cor": 0}}}},
                 {"partes": {"Viga": {"face": {"tipo_linha": "ZIGZAG"}}}},
                 {"partes": {"Viga": {"face": {"espessura_mm": 3.0}}}},
                 {"partes": {"Viga": {"telhado": {}}}}, {"outro": 1}):
        with pytest.raises(cd.ConfigDwgInvalida):
            cd.aplicar_sobre(base, ruim)
    assert cd.validar_sobreposicao({"partes": {"Viga": {"face": {"cor": 0}}}})
    assert cd.validar_sobreposicao({}) == []


def test_edificio_valida_a_configuracao_do_dwg():
    from estructo.modelo import Obra, Projeto, validar
    from tests.test_cortes_edicao import edificio_exemplo
    ed = edificio_exemplo()
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[ed])
    assert not [p for p in validar(projeto) if "config_dwg" in p.caminho]
    ed.config_dwg = {"partes": {"Viga": {"face": {"cor": 0}}}}
    assert [p for p in validar(projeto) if "config_dwg" in p.caminho]


def test_janela_da_configuracao_do_dwg(qtbot, tmp_path):
    """A janela grava só a diferença; layer inválida é recusada; ida e volta pelo arquivo; aplicada no edifício pela
    pilha das configurações (Ctrl+Z das configurações volta)."""
    from estructo_ui.janelas.config_dwg import JanelaConfigDwg
    janela = JanelaConfigDwg({})
    qtbot.addWidget(janela)
    assert janela.sobreposicao() == {}
    i = janela.linha_da_parte("Pilar", "contorno")
    janela.tabela.item(i, 2).setText("EST-PILAR")
    janela.tabela.cellWidget(i, 5).setValue(0.70)
    assert janela.sobreposicao() == {"partes": {"Pilar": {"contorno": {"layer": "EST-PILAR", "espessura_mm": 0.7}}}}
    caminho = janela.exportar(tmp_path / f"a{cd.EXTENSAO}")
    outra = JanelaConfigDwg({})
    qtbot.addWidget(outra)
    assert outra.importar(caminho) and outra.sobreposicao() == janela.sobreposicao()
    avisos = []
    outra._avisar = lambda t, x: avisos.append(x)
    outra.tabela.item(i, 2).setText("tem espaço")
    outra._aceitar()
    assert avisos and outra.result() == 0
    from tests.test_cortes_edicao import _janela
    jp, planta, ed, tipo = _janela(qtbot)

    def editar(j):
        j.tabela.item(j.linha_da_parte("Viga", "face"), 2).setText("FORMA-VIGA")
        return True
    jp.executar_janela_esquema = editar
    assert jp.registro.implementado("projeto.config_dwg") and jp.editar_config_dwg()
    assert ed.config_dwg == {"partes": {"Viga": {"face": {"layer": "FORMA-VIGA"}}}}
    jp.pilha_configuracoes.undo()
    assert ed.config_dwg == {}

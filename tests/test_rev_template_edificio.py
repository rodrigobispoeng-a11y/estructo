"""Revisão das telas (26/12/2026): o edifício criado com base num template sai com a configuração que o template guarda. Oráculo: o próprio
edifício salvo como template."""
from __future__ import annotations

from estructo.modelo import Edificio
from estructo.modelo.vento import CasoVento
from estructo_ui.janelas.edificio import JanelaEdificio
from tests.test_dados_edificio import _projeto, _torre


def test_template_leva_o_vento_e_o_desenho(qtbot, tmp_path):
    p = _projeto()
    origem = _torre()
    v = origem.vento
    v.v0, v.origem_v0 = 40.0, "informado pelo usuário"
    v.s1, v.s3, v.categoria, v.classe, v.turbulencia = 1.1, 0.95, "II", "C", "alta"
    v.excentricidade, v.casos_nas_plantas, v.observacao = 7.5, False, "encosta"
    v.casos = [CasoVento(0.0, 1.2, 3.0), CasoVento(1.0)]
    v.cobertura, v.cpi_max, v.cpi_min, v.paredes = False, 0.8, -0.5, False
    origem.estilos_plotagem = {"escritorio": {"cor": 1}}
    origem.planta_cargas = {"casas": 2}
    origem.hachuras = {"macica": {"padrao": "ANSI31"}}
    caminho = str(tmp_path / "t.estedf")
    j = JanelaEdificio(origem, projeto=p)
    qtbot.addWidget(j)
    assert j.salvar_template(caminho)
    novo = Edificio("Novo")
    novo.vento.v0, novo.vento.origem_v0 = 30.0, "mapa"
    k = JanelaEdificio(novo, projeto=p)
    qtbot.addWidget(k)
    assert k.carregar_template(caminho)
    e = k.edificio()
    # o V0 é do local da obra: o template não o traz e o que já estava na janela fica
    assert (e.vento.v0, e.vento.origem_v0) == (30.0, "mapa")
    v.v0, v.origem_v0 = 30.0, "mapa"
    assert e.vento == v
    assert (e.estilos_plotagem, e.planta_cargas, e.hachuras) == (origem.estilos_plotagem, origem.planta_cargas, origem.hachuras)

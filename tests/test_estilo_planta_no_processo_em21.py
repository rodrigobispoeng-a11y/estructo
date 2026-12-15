"""EM.21 (14/12/2026): a planta refeita fora da janela (no processo de trabalho da emissão, `desenhos_da_folha.planta`)
sai com o estilo da planta do PROJETO. Defeito achado ao medir a OBRA-7: lá a classe `VistaPlanta` ficava no estilo
padrão (a janela é quem a atualiza), e a planta refeita no processo saía com o nome dos eixos em 4 mm em vez dos 3,2 mm
do projeto.

Oráculo: o estilo com que a vista carrega é o do projeto (valor escolhido diferente do padrão), e a classe não muda.
"""
from __future__ import annotations

import pytest

from estructo.estilo_planta import EstiloPlanta
from estructo_ui.planta.vista import VistaPlanta
from estructo_ui.principal import desenhos_da_folha as ddf
from tests.test_emitir_p7l import _montado


def test_planta_fora_da_janela_com_o_estilo_do_projeto(monkeypatch, qapp):
    projeto, e, _s1 = _montado()
    projeto.estilo_planta.eixo_texto_mm = 3.2
    assert EstiloPlanta().eixo_texto_mm != 3.2
    vistos = []

    def carregar(self, edificio, pavimento_id):
        vistos.append(self.estilo_projeto.eixo_texto_mm)
        raise KeyError("para aqui")
    monkeypatch.setattr(VistaPlanta, "carregar", carregar)
    with pytest.raises(KeyError):
        ddf.planta(projeto, e, e.pavimentos[0].id, 100)
    assert vistos == [3.2]
    assert VistaPlanta.estilo_projeto.eixo_texto_mm == EstiloPlanta().eixo_texto_mm

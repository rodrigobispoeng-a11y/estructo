"""IU.F137 (19/12/2026, referências do snap vencidas depois de um comando): o filtro dos tipos ocultos pelo modelo de
vista sai por tipo, não por figura. Oráculo: a conta de antes, `referencias_de_snap` das figuras filtradas uma a uma
por `visivel_no_modelo`, com tudo visível e escondendo cada categoria; as referências (pontos, segmentos, eixos,
polígonos e inserções) iguais, na mesma ordem."""
from __future__ import annotations

from pathlib import Path

import pytest

EXEMPLO = Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"


def test_referencias_iguais_a_conta_por_figura(qtbot, monkeypatch):
    if not EXEMPLO.exists():
        pytest.skip("edifício-modelo ausente")
    from estructo import planta as pl
    from estructo.modelo import arquivo
    from estructo.vistas import ELEMENTOS_VISIVEIS, ModeloVista
    from estructo_ui.planta import VistaPlanta
    ed = arquivo.abrir(str(EXEMPLO)).edificios[0]
    pav = max(ed.pavimentos, key=lambda p: len(p.vigas) + len(p.lajes))
    v = VistaPlanta(None)
    qtbot.addWidget(v)
    v.carregar(ed, pav.id)
    modelos = [None, ModeloVista("tudo")] + [ModeloVista(f"sem {c}", elementos=[e for e in ELEMENTOS_VISIVEIS if e != c])
                                              for c in sorted(set(v.CATEGORIA_DO_TIPO.values())) if c in ELEMENTOS_VISIVEIS]
    assert len(modelos) > 4
    passadas = []
    original = pl.referencias_de_snap
    monkeypatch.setattr(pl, "referencias_de_snap", lambda figuras: passadas.append(list(figuras)) or original(figuras))
    for modelo in modelos:
        v.modelo_vista = modelo
        passadas.clear()
        agora = v._referencias_com_linhas()
        esperadas = [f for f in v.figuras if v.visivel_no_modelo(f.tipo)]      # a conta de antes, figura a figura
        assert len(passadas) == 1
        assert [f for f in passadas[0] if f.camada == "ativo"] == [f for f in esperadas if f.camada == "ativo"], \
            modelo and modelo.nome
        antes = original(esperadas)
        for campo in ("pontos", "segmentos", "eixos", "poligonos", "insercoes"):
            assert set(getattr(antes, campo)) <= set(getattr(agora, campo)), (modelo and modelo.nome, campo)

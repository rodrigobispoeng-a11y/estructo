"""D-1767 (OBRA-15, 24/12/2026): o PRO####E.DXF exportado antes da última gravação do PRO####E.DWG traz os cabos de uma
revisão anterior; os cabos vêm do DWG e a importação avisa. Oráculo: o desenho mais novo diz 5 cabos, o velho, 6."""
import os
from types import SimpleNamespace as NS

import pytest

from estructo.modelo.elementos import Viga
from estructo.protensao.vigacalc import protensao_tqs as ptqs
from estructo.tqs import cabos_vigas as cv

ANTES, DEPOIS = 1_700_000_000, 1_700_100_000


def _cabo(quantidade):
    return ptqs.CaboTQS("C4", quantidade, [(0.0, 20.0), (300.0, 5.0), (600.0, 20.0)], [(0.0, 20.0)], 40.0,
                        [[(0.0, y), (600.0, y)] for y in (0.0, 40.0)], "P", "A", "LONGITUDINAIS")


@pytest.mark.parametrize("data_dxf, data_dwg, cabos, arquivo", [
    (ANTES, DEPOIS, 5, "PRO0007E.DWG"),       # DXF de uma revisão anterior
    (DEPOIS, ANTES, 6, "PRO0007E.DXF"),       # DXF exportado depois da última edição
    (ANTES, ANTES, 6, "PRO0007E.DXF"),        # mesma data (cópia da pasta): vale o DXF, como antes
])
def test_vale_o_desenho_mais_novo(tmp_path, monkeypatch, data_dxf, data_dwg, cabos, arquivo):
    for nome, data in (("PRO0007E.DXF", data_dxf), ("PRO0007E.DWG", data_dwg)):
        (tmp_path / nome).write_text("")
        os.utime(tmp_path / nome, (data, data))
    # o conversor grava o DXF do DWG numa pasta temporária; o leitor devolve 5 cabos dali e 6 do DXF da pasta do TQS
    monkeypatch.setattr(cv, "_dxf_do_dwg", lambda dwg, pasta: pasta / (dwg.stem + ".DXF"))
    monkeypatch.setattr(ptqs, "ler_cabos", lambda c: [_cabo(6 if c.parent == tmp_path else 5)])
    v = Viga("V904", b=0.3, h=0.4, pontos=[(0.0, 0.0), (5.9, 0.0)], protensao="Viga protendida")
    avisos = cv.importar_cabos_das_vigas(NS(pavimentos=[NS(id="c", nome="Cobertura", vigas=[v])]), {"c": tmp_path})
    assert v.protensao_tqs["cabo"]["quantidade"] == cabos
    assert v.protensao_tqs["arquivo"] == arquivo
    assert any("mais antigo" in a for a in avisos) == (cabos == 5)

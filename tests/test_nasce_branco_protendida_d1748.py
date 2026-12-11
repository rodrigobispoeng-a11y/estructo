"""D-1748 (Eng. Rodrigo, 11/12/2026, Cobertura da OBRA-2): «pilar que nasce sempre fica com hachura branca» e «no caso
da viga protendida com desnível: deixe apenas a hachura da protendida, sem o cinza do desnível»."""
import dataclasses
from types import SimpleNamespace

from PySide6.QtGui import QFont

from estructo import planta as pl
from estructo.desenho import planta_dxf as pd
from estructo_ui.planta import exportar_dxf as ex
from tests.test_vista_planta import planta  # noqa: F401  (fixture)


def _ret(x0, y0, x1, y1):
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def test_todo_pilar_que_nasce_leva_o_branco():
    nasce = pl.Figura("p1", "Pilar", "P106", (_ret(0, 0, 0.19, 0.3),), situacao="nasce")
    passa = pl.Figura("p2", "Pilar", "P1", (_ret(5, 0, 5.19, 0.3),))
    eu = SimpleNamespace(figuras={"p1": nasce, "p2": passa}, _sobre_cinza={})
    assert ex._Leitor._nasce_sobre_cinza(eu, "p1")         # sozinho, sem pilar que morre nem desnível embaixo
    assert not ex._Leitor._nasce_sobre_cinza(eu, "p2")


def test_branco_do_pilar_que_nasce_por_cima_das_listras_da_protendida():
    viga = _ret(0, 0, 2, 0.3)
    tracos = [pd.Traco("Pilar", pd.PARTE_FUNDO_NASCE, "hachura", (_ret(0.5, 0, 0.69, 0.3),), padrao="SOLID"),
              pd.Traco("Viga", "protendida_listras", "hachura", (viga,), padrao="ANSI31"),
              pd.Traco("Viga", "protendida", "hachura", (viga,), padrao="SOLID")]
    dxf, _ = pd.gravar(tracos, escala=50.0)
    hachuras = [e for e in dxf.modelspace() if e.dxftype() == "HATCH"]
    assert hachuras[-1].rgb == (255, 255, 255)                # o branco é a última hachura


def test_viga_protendida_com_desnivel_sem_o_cinza(planta):  # noqa: F811
    v, _ed = planta
    f = next(x for x in v.figuras if x.camada == "ativo" and x.tipo == "Viga")
    papeis = lambda: {c.data(1) for c in v.itens[f.elemento_id][0].childItems()}  # noqa: E731
    com_desnivel = dataclasses.replace(f, desnivel=-0.5)
    v._desenhar_figura(com_desnivel, QFont())
    assert "hachura_clara" in papeis()                         # viga comum com desnível: o cinza
    v._desenhar_figura(dataclasses.replace(com_desnivel, protendida=True), QFont())
    assert "hachura_clara" not in papeis() and "protendida" in papeis()


def test_secao_do_corte_rebatido_por_cima_das_listras():
    """11/12/2026 01h59 UTC (VPROT101 × corte da V122): a seção do corte rebatido tapa as listras da protendida."""
    viga = _ret(0, 0, 0.3, 2)
    tracos = [pd.Traco("Corte", "secao", "hachura", (_ret(0, 0.5, 0.3, 1.0),), padrao="SOLID"),
              pd.Traco("Viga", "protendida_listras", "hachura", (viga,), padrao="ANSI31")]
    dxf, _ = pd.gravar(tracos, escala=50.0)
    camadas = [e.dxf.layer for e in dxf.modelspace() if e.dxftype() == "HATCH"]
    assert "SECAO" in camadas[-1].upper()

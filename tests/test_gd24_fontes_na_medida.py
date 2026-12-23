"""GD.24 (22/12/2026, Eng. Rodrigo: carregar as fontes do programa sempre): a largura dos textos de um desenho não
depende do que a sessão já desenhou. Oráculo: a caixa medida numa sessão que acabou de abrir."""
from __future__ import annotations

import multiprocessing
import re
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def _dxf():
    import ezdxf
    dxf = ezdxf.new("R2018")
    for k, fonte in enumerate(("romans.shx", "txt", "arial.ttf", "arialbd.ttf", "swissc.ttf", "simplex.shx")):
        dxf.styles.add(f"E{k}", font=fonte)
        dxf.modelspace().add_text(f"TEXTO WWW {fonte}", height=100, dxfattribs={"style": f"E{k}", "insert": (0, 300 * k)})
    return dxf


def _caixas(como: str) -> list:
    """As caixas dos textos, num processo do zero; `como`: o que a sessão fez antes de medir."""
    from ezdxf import bbox

    from estructo.desenho import fonte_romans as fr
    from estructo.desenho import planta_folha as plf
    dxf = _dxf()
    antes = [tuple(bbox.extents([e], fast=True).extmax) for e in dxf.modelspace()] if como == "ja lidas" else []
    if como == "folha na tela":
        fr.registrar_no_ezdxf()
    caixa = plf._caixa_mm(dxf)
    return [caixa, [tuple(bbox.extents([e], fast=True).extmax) for e in dxf.modelspace()], antes]


def test_a_medida_nao_depende_da_sessao():
    def sessao(como):
        with ProcessPoolExecutor(1, mp_context=multiprocessing.get_context("spawn")) as executor:
            return executor.submit(_caixas, como).result()
    nova, ja_lidas = sessao("nova"), sessao("ja lidas")
    assert nova[:2] == ja_lidas[:2] == sessao("folha na tela")[:2]
    assert ja_lidas[2] != ja_lidas[1]                   # sem as fontes do programa a medida é outra


def test_toda_medida_do_programa_passa_pelas_fontes_registradas():
    direto = re.compile(r"from ezdxf import [^\n]*\bbbox\b|import ezdxf\.bbox|ezdxf\.bbox\.")
    achados = [str(a.relative_to(RAIZ)) for pasta in ("estructo", "estructo_ui") for a in (RAIZ / pasta).rglob("*.py")
               if a.name != "caixa_ezdxf.py" and direto.search(a.read_text(encoding="utf-8"))]
    assert not achados, "use `from estructo.desenho.caixa_ezdxf import bbox`"

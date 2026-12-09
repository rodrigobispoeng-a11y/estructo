"""EO.1 folha 002 (08/12/2026): `tools/emitir_obra.py --arquitetura` liga a planta da arquitetura ao pavimento mais
baixo, como o engenheiro faz no programa, para a locação geral dos eixos achar o limite do terreno (D-1325)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import ezdxf

from estructo.desenho import formas_entrega as fe
from estructo.desenho import referencia_externa as rx
from estructo.modelo import Edificio, Pavimento


def _emitir_obra():
    caminho = Path(__file__).resolve().parents[1] / "tools" / "emitir_obra.py"
    spec = importlib.util.spec_from_file_location("emitir_obra", caminho)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _lote(caminho):
    """Lote de 12 × 30 m em linhas soltas (como o Revit exporta), em m."""
    doc = ezdxf.new()
    doc.header["$INSUNITS"] = 6
    msp = doc.modelspace()
    q = [(0, 0), (12, 0), (12, 30), (0, 30)]
    for a, b in zip(q, q[1:] + q[:1]):
        msp.add_line(a, b)
    doc.saveas(caminho)


def test_arquitetura_no_pavimento_mais_baixo_uma_vez_so(tmp_path):
    ed = Edificio(nome="t")
    ed.pavimentos = [Pavimento(nome="Térreo", cota=1.0), Pavimento(nome="Fundação", cota=0.0)]
    arquivo = tmp_path / "planta.dxf"
    _lote(arquivo)
    mod = _emitir_obra()
    mod.ligar_arquitetura(ed, str(arquivo))
    mod.ligar_arquitetura(ed, str(arquivo))          # a 2ª rodada sobre o .estr não repete a referência
    fund, terreo = ed.pavimentos[1], ed.pavimentos[0]
    assert len(rx.referencias_do_pavimento(fund)) == 1
    assert rx.referencias_do_pavimento(terreo) == []
    assert rx.config(rx.referencias_do_pavimento(fund)[0])["visivel"] is False   # fora da planta de locação
    lote, _ref = fe.terreno_do_edificio(ed)
    # oráculo: o retângulo do DXF, nas coordenadas do DXF (inserção na origem)
    assert sorted((round(x, 6), round(y, 6)) for x, y in lote) == [(0, 0), (0, 30), (12, 0), (12, 30)]


def test_fundacao_do_edificio_pelo_que_veio_do_tqs():
    """A OBRA-3 vinha com «Não definido» e o corte esquemático saía sem sapatas e sem solo."""
    from types import SimpleNamespace

    from estructo.tqs.edificio_pasta import tipo_de_fundacao
    ed = Edificio(nome="t")
    ed.pavimentos = [Pavimento(nome="Fundação", cota=0.0)]
    assert tipo_de_fundacao(ed) == "Não definido"
    ed.pavimentos[0].sapatas = [SimpleNamespace()] * 3
    assert tipo_de_fundacao(ed) == "Sapatas"
    ed.pavimentos[0].blocos = [SimpleNamespace()] * 4
    assert tipo_de_fundacao(ed) == "Blocos sobre estacas"


def test_branco_nao_e_reticula_cinza_no_pdf():
    """A hachura do solo do corte esquemático (cor 7, branca no fundo claro) sumia do PDF das plantas: passava como
    retícula cinza e saía na cor dela, branca."""
    from estructo.desenho.saida_folha import _e_cinza
    assert _e_cinza("#808080") and _e_cinza("#000000")
    assert not _e_cinza("#ffffff") and not _e_cinza("#FFFFFF")


def test_limite_do_terreno_tracejado():
    """Lado de 10 m com traço 3 e vão 1,5: n = round((10 + 1,5) / 4,5) = 3 traços de (10 − 2 × 1,5) / 3 = 2,333 m,
    o primeiro começando no canto e o último terminando no outro."""
    tr = fe._tracejado([(0.0, 0.0), (10.0, 0.0), (10.0, 4.5)], 3.0, 1.5)
    lado = [t for t in tr if t[0][1] == 0.0 and t[1][1] == 0.0]
    assert len(lado) == 3
    assert lado[0][0] == (0.0, 0.0) and abs(lado[-1][1][0] - 10.0) < 1e-9
    assert abs((lado[0][1][0] - lado[0][0][0]) - 7.0 / 3.0) < 1e-9

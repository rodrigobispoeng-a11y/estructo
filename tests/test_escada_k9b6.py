"""K.9b6 (resto do pedido de 12/11/2026 09h38): desenho esquemático de cada tipo de escada no painel e campos da viga
só ativos onde há viga.

Casos montados à mão (sem cálculo novo):
- a ajuda do «Modelo» traz a figura `escada_tipos.svg` (lisa e plissada em corte longitudinal, espinha de peixe e
  balanço em corte transversal), no tamanho do próprio SVG (360 × 430, não achatada em 360 × 170);
- lisa e plissada: viga_b, viga_h, os desníveis da viga e «Degraus» (com/sem espelho, que o domínio ignora fora da
  espinha e do balanço) desligados, e lado da viga e posição dos degraus também;
- espinha de peixe: os da viga ligados; lado da viga e posição dos degraus (só do balanço) desligados;
- balanço: todos ligados.
"""
import pytest

from estructo.modelo import Edificio, Pavimento
from estructo.modelo import elementos as el

VIGA = {"viga_b", "viga_h", "viga_desnivel_inicio", "viga_desnivel_fim", "degraus_com_espelho"}
SO_BALANCO = {"lado_viga", "posicao_degraus"}


def _escada(tipo):
    ed = Edificio("E", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo", id="TER")])
    ter = ed.pavimentos[0]
    e = el.Escada("E1", id="E1", pontos=[(0.0, 0.0), (2.24, 0.0)], tipo=tipo)
    ter.escadas.append(e)
    return ed, ter, e


@pytest.mark.parametrize("tipo, desligados, ligados", [
    ("Lisa", VIGA | SO_BALANCO, set()),
    ("Plissada", VIGA | SO_BALANCO, set()),
    ("Espinha de peixe", SO_BALANCO, VIGA),
    ("Balanço", set(), VIGA | SO_BALANCO),
])
def test_campos_da_viga_por_tipo(qtbot, tipo, desligados, ligados):
    from estructo_ui.inspector import Inspector
    from estructo_ui.janelas import elementos as jel
    ed, ter, e = _escada(tipo)
    a = jel.AtributosEscada(e, ter, ed)
    bloq = a.bloqueados()
    assert desligados <= set(bloq) and not (ligados & set(bloq))
    insp = Inspector()
    qtbot.addWidget(insp)
    insp.mostrar(jel.DESCRICAO_ESCADA, [a], "E1")
    for chave in desligados:
        assert not insp.campos[chave].isEnabled(), chave
        assert "Só n" in insp.campos[chave].toolTip()
    for chave in ligados:
        assert insp.campos[chave].isEnabled(), chave


def test_figura_dos_tipos_na_ajuda_do_modelo(qtbot):
    from PySide6.QtGui import QImage
    from estructo_ui.inspector import figura_ajuda, tamanho_figura, texto_ajuda
    from estructo_ui.janelas import elementos as jel
    p = next(x for x in jel.DESCRICAO_ESCADA.propriedades if x.chave == "tipo")
    assert p.figura == "escada_tipos"
    assert not QImage(str(figura_ajuda("escada_tipos"))).isNull()
    assert tamanho_figura("escada_tipos") == (360, 430)          # K.9d4: a terceira fila, com as plantas em L, em U e helicoidal
    dica = texto_ajuda(p)
    assert "escada_tipos.svg" in dica and "width='360' height='430'" in dica
    texto = figura_ajuda("escada_tipos").read_text(encoding="utf-8")
    for nome in ("Lisa", "Plissada", "Espinha de peixe", "Balanço", "Em L", "Em U", "Helicoidal"):
        assert f">{nome}</text>" in texto
    # as figuras antigas também saem no tamanho delas (a do muro é 360 × 230)
    assert tamanho_figura("muro_secao") == (360, 230) and tamanho_figura("desnivel")[0] > 0

"""D-1499 (10/12/2026, OBRA-7 Térreo): os painéis sem laje que são PISO SOBRE O SOLO, pela fôrma editada do escritório.

O TQS desenha o X de vazio em todo painel fechado por vigas e sem laje (Térreo da OBRA-7: 37 X na `FOR0004.DWG`). O
escritório apaga à mão os X dos pisos sobre o solo e mantém os da rampa, dos poços e dos shafts (a `FOR0004-EDITADO.DWG`
e a prancha da entrega têm 16). Na importação, quando a pasta da planta tem a fôrma editada, o painel do Estructo sem
nenhuma linha de X dela dentro vira piso sobre o solo (`Pavimento.pisos_sobre_solo`): fica sem o X na planta de fôrmas.
Sem fôrma editada, nada muda (o X do TQS em todo painel sem laje).

Só lê a pasta do TQS.
"""
from __future__ import annotations

import re
from pathlib import Path

PADRAO_EDITADA = re.compile(r"FOR\d+-EDITADO\.(DWG|DXF)", re.IGNORECASE)
# a prancha da entrega gravada na pasta da planta com o código do escritório (D-1471): «…-PLA-FOR-<pav>-R00.DXF»
PADRAO_PRANCHA = re.compile(r".*-PLA-FOR-(?!LOC).*\.(DXF|DWG)", re.IGNORECASE)


def forma_editada(pasta_planta: Path) -> Path | None:
    """A fôrma editada pelo escritório na pasta da planta: `FOR<nnnn>-EDITADO` (DXF antes do DWG), senão a prancha de
    fôrmas da entrega (`…-PLA-FOR-…`, não a de locação). None sem nenhuma."""
    arquivos = sorted(f for f in Path(pasta_planta).iterdir() if f.is_file())
    for padrao in (PADRAO_EDITADA, PADRAO_PRANCHA):
        achados = [f for f in arquivos if padrao.fullmatch(f.name)]
        if achados:
            return min(achados, key=lambda f: (f.suffix.upper() != ".DXF", f.name.upper()))
    return None


def pontos_de_piso_sobre_solo(contornos_sem_laje, linhas_x) -> list[tuple[float, float]]:
    """Um ponto interno de cada painel sem laje (`planta.vazios`) que não tem o meio de nenhuma linha do X da fôrma
    editada dentro. `linhas_x`: segmentos em m, nas coordenadas do edifício."""
    from estructo import planta as pl
    from shapely.geometry import Polygon
    meios = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in linhas_x]
    saida = []
    for contorno in contornos_sem_laje:
        if any(pl._dentro(m, contorno) for m in meios):
            continue
        q = Polygon(contorno).buffer(0).representative_point()
        saida.append((round(float(q.x), 4), round(float(q.y), 4)))
    return saida


def importar_pisos_sobre_solo(edificio, pastas: dict[str, Path]) -> list[str]:
    """Na importação pela pasta do TQS: marca os pisos sobre o solo de cada planta que tem a fôrma editada."""
    from estructo import planta as pl
    from estructo.tqs.formas_dxf import ler_formas
    avisos: list[str] = []
    for pav in edificio.pavimentos:
        pasta = pastas.get(pav.id)
        if pasta is None or not Path(pasta).is_dir():
            continue
        arq = forma_editada(Path(pasta))
        if arq is None:
            continue
        try:
            linhas = ler_formas(arq).vazios
        except Exception as erro:  # noqa: BLE001 - fôrma ilegível: a planta fica com o X em todo painel sem laje
            avisos.append(f"{pav.nome}: X dos vazios da fôrma editada não lidos ({arq.name}: {type(erro).__name__})")
            continue
        figuras = pl.figuras_da_planta(edificio, pav.id, vizinhos="Nenhum")
        pontos = pontos_de_piso_sobre_solo(pl.vazios(figuras), linhas)
        if pontos:
            pav.pisos_sobre_solo = pontos
            avisos.append(f"{pav.nome}: {len(pontos)} painel(is) sem laje sem X, como piso sobre o solo (a fôrma "
                          f"editada {arq.name} não tem X neles)")
    return avisos

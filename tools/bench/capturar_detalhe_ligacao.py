"""MET.13b: o detalhe da ligação metálica de cada tipo, com medidas sugeridas, em DXF e em PNG com as cores da folha. Não calcula: serve para ver o desenho.

Uso: python tools/bench/capturar_detalhe_ligacao.py <pasta de saída> [tipo ...] (precisa do pdftoppm). Tipos: os de `ligacao_tipos.TIPOS` e «base_gancho»,
«base_parabolt», «base_quimico», «trelica_l» e «trelica_u» (banzo de cantoneiras e de U), «<tipo>_alma» e «<tipo>_viga», «trelica_1l», «trelica_1u» e «trelica_2u» (MET.14f), «trelica_tc» e «trelica_tr» (MET.29l), «trelica_no_tq» e «trelica_no_tc» (MET.29m);
com «_dois» no fim, a mesma viga dos dois lados do apoio, e com «_duas», uma menor do outro lado (MET.14g).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools" / "bench")]

import numpy as np
from capturar_pre11d import png
from PySide6.QtWidgets import QApplication

from estructo.aco import ancoragem as anc
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se
from estructo.aplicacoes import ligacao_metalica_desenho as de
from estructo.desenho import dxf_documento, saida_folha

ACO = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0)
VIGA, PILAR = lt.Barra("Viga", se.secao("W 310 × 38,7"), ACO), lt.Barra("Pilar", se.secao("W 250 × 73,0"), ACO)
BANZOS = {lt.TRELICA: "W 250 × 73,0", "trelica_l": 'L 3" × 5/16"', "trelica_u": 'U 8" × 17,10'}
ANCORAGENS = {f"base_{k}": k for k in (anc.GANCHO, anc.PARABOLT, anc.QUIMICO)}


APOIOS = {f"{t}_{a}": (t, a) for t, onde in lt.APOIOS_DO_TIPO.items() for a in onde if a != lt.MESA and t != lt.TRELICA}       # MET.14f
UMA_PECA = {"trelica_1l": ('L 2.1/2" × 1/4"', 1, lt.MESA), "trelica_1u": ('U 6" × 12,20', 1, lt.MESA), "trelica_2u": ('U 4" × 8,04', 2, lt.ALMA),
            "trelica_tc": ("TC 73,00 × 3,75", 1, lt.MESA), "trelica_tr": ("TR 100 × 50 × 3,00", 1, lt.MESA),              # MET.29l
            "trelica_no_tq": ("TC 48,30 × 3,00", 1, lt.MESA), "trelica_no_tc": ('L 2" × 3/16"', 2, lt.MESA)}
EM_TUBO = {"trelica_no_tq": "TQ 100 × 4,75", "trelica_no_tc": "TC 114,30 × 6,30"}                                 # MET.29m


def parametros(tipo: str) -> lt.Parametros:
    if tipo.endswith(("_dois", "_duas")):                   # MET.14g: a mesma viga dos dois lados, ou uma menor do outro
        p = parametros(tipo[:-5])
        p = lt.sugerir_outra(p, None if tipo.endswith("_dois") else lt.Barra("Viga", se.secao("W 250 × 32,7"), ACO))
        p.outra.casos = {"ELU 1": (0.0, 0.0, -45.0, 0.0, 5.0, 0.0)}
        return p
    if tipo in APOIOS:
        t, apoio = APOIOS[tipo]
        p = lt.sugerir(t, VIGA, lt.Barra("Viga de apoio", se.secao("W 410 × 60,0"), ACO) if apoio == lt.VIGA else PILAR, apoio=apoio)
        p.casos = {"ELU 1": (0.0, 0.0, -60.0, 0.0, 5.0, 0.0)}
        return p
    if tipo == "simples_u":                                 # MET.29i: viga U na alma de outra viga
        p = lt.sugerir(lt.CHAPA_SIMPLES, lt.Barra("Viga", se.secao('U 8" × 17,10'), ACO), lt.Barra("Viga de apoio", se.secao("W 310 × 38,7"), ACO), apoio=lt.VIGA)
        p.casos = {"ELU 1": (0.0, 0.0, -15.0, 0.0, 0.0, 0.0)}
        return p
    if tipo in UMA_PECA:
        perfil, pecas, apoio = UMA_PECA[tipo]
        p = lt.sugerir(lt.TRELICA, None, lt.Barra("Pilar", se.secao(EM_TUBO[tipo]), ACO) if tipo in EM_TUBO else PILAR, apoio=apoio, diagonais=[lt.Diagonal(lt.Barra(n, se.secao(perfil), ACO), a, pecas=pecas) for n, a in (("Diagonal", 45), ("Diagonal de baixo", -45))])
        p.casos = {"ELU 1": (30.0, -30.0)}
        return p
    if tipo.startswith(lt.TRELICA):
        banzo = lt.Barra("Pilar" if tipo == lt.TRELICA else "Banzo", se.secao(BANZOS[tipo]), ACO)
        cantoneira = se.secao('L 2.1/2" × 1/4"')
        p = lt.sugerir(lt.TRELICA, None, banzo, diagonais=[lt.Diagonal(lt.Barra(n, cantoneira, ACO), a, 3) for n, a in (("Diagonal", 45), ("Montante", 0), ("Diagonal de baixo", -45))])
        p.casos = {"ELU 1": (60.0, 60.0, -60.0)}
        return p
    p = lt.sugerir(lt.BASE if tipo in ANCORAGENS else tipo, VIGA, PILAR)
    if tipo in ANCORAGENS:
        lt.ancorar(p, ANCORAGENS[tipo])
    p.casos = {"ELU 1": (0.0, 0.0, -60.0, 0.0, 5.0, 0.0)}
    return p


def main(pasta: Path, tipos: list[str]) -> None:
    _app = QApplication.instance() or QApplication([])
    pasta.mkdir(parents=True, exist_ok=True)
    for tipo in tipos or [*lt.TIPOS, *ANCORAGENS, "trelica_l", "trelica_u", *APOIOS, *UMA_PECA, "simples_u"]:
        p = parametros(tipo)
        vazio = np.zeros(0)
        r = lm.Resultado(lt.montar(p), vazio, vazio, vazio, [], [])
        doc = de.documento(r, "LM1", de.perfis_dos(p))
        dxf_documento.exportar(doc, str(pasta / f"met-13b-{tipo}.dxf"))
        saida_folha.exportar_pdf_documento(doc, pasta / f"met-13b-{tipo}.pdf")
        png(pasta / f"met-13b-{tipo}.pdf", pasta / f"met-13b-{tipo}.png", 130)


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2:])

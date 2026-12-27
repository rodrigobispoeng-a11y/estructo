"""MET.13b: o detalhe da ligação metálica de cada tipo, com medidas sugeridas, em DXF e em PNG com as cores da folha. Não calcula: serve para ver o desenho.

Uso: python tools/bench/capturar_detalhe_ligacao.py <pasta de saída> [tipo ...] (precisa do pdftoppm). Tipos: os de `ligacao_tipos.TIPOS` e «base_gancho»,
«base_parabolt», «base_quimico», «trelica_l» e «trelica_u» (banzo de cantoneiras e de U), «<tipo>_alma» e «<tipo>_viga», «trelica_1l», «trelica_1u» e «trelica_2u» (MET.14f), «trelica_tc» e «trelica_tr» (MET.29l), «trelica_no_tq» e «trelica_no_tc» (MET.29m), «trelica_tc_2l» e «trelica_tr_2u» (MET.29t);
«trelica_quebra_l», «trelica_quebra_tc» e «trelica_quebra_u», com o banzo que acaba no nó (MET.29w); «trelica_apoio_l» e «trelica_apoio_tc», no montante do apoio (MET.29x);
os de `PORTICOS` (MET.14h); «variavel_» com os de `VARIAVEIS`, em I de altura variável (AS.4e e AS.4j);
com «_dois» no fim, a mesma viga dos dois lados do apoio, e com «_duas», uma menor do outro lado (MET.14g);
com «_soldadas» depois de tudo, as cantoneiras soldadas em vez de parafusadas (MET.28e).
"""
from __future__ import annotations

import os
import sys
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools" / "bench")]

import numpy as np
from capturar_pre11d import png
from PySide6.QtWidgets import QApplication

from estructo.aco import ancoragem as anc
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_portico as po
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
            "trelica_no_tq": ("TC 48,30 × 3,00", 1, lt.MESA), "trelica_no_tc": ('L 2" × 3/16"', 2, lt.MESA),
            "trelica_tc_2l": ("TC 73,00 × 3,75", 1, lt.MESA), "trelica_tr_2u": ("TR 100 × 50 × 3,00", 1, lt.MESA)}              # MET.29t
EM_TUBO = {"trelica_no_tq": "TQ 100 × 4,75", "trelica_no_tc": "TC 114,30 × 6,30", "trelica_tc_2l": BANZOS["trelica_l"], "trelica_tr_2u": BANZOS["trelica_u"]}                                 # MET.29m
QUEBRA = {"trelica_quebra_l": ('L 3" × 1/4"', 'L 2" × 3/16"', 2), "trelica_quebra_tc": ('L 3" × 1/4"', "TC 48,30 × 3,00", 1), "trelica_quebra_u": ('U 6" × 12,20', 'U 3" × 6,10', 2)}     # MET.29w
NO_APOIO = {"trelica_apoio_l": ('L 2" × 3/16"', 2), "trelica_apoio_tc": ("TC 48,30 × 3,00", 1)}     # MET.29x
PORTICOS = {"joelho": (lt.JOELHO, {}), "joelho_inclinado": (lt.JOELHO, {"fim": po.INCLINADO, "misula": po.SOLDADA, "diagonal": 9.5, "enrijecedor_viga": 8.0}),
            "joelho_nervura": (lt.JOELHO, {"nervura": 8.0}), "joelho_deitada": (lt.JOELHO, {"chapa": po.HORIZONTAL}),
            "joelho_diagonal": (lt.JOELHO, {"chapa": po.DIAGONAL, "misula": po.NENHUMA}), "joelho_soldado": (lt.JOELHO, {"parafusada": False, "misula": po.NENHUMA}),
            "cumeeira": (lt.CUMEEIRA, {}), "cumeeira_soldada": (lt.CUMEEIRA, {"parafusada": False}),
            "cumeeira_quebrada": (lt.CUMEEIRA, {"angulo": 20.0, "angulo_outro": 0.0, "misula": po.NENHUMA})}

VARIAVEIS = {"joelho": {}, "deitada": {"chapa": po.HORIZONTAL}, "diagonal": {"chapa": po.DIAGONAL}, "misula": {"misula": po.SOLDADA}, "cumeeira": None, "base": None}     # AS.4e
FORA_DO_PORTICO = {"topo": (lt.TOPO, lt.ALMA, None), "simples": (lt.CHAPA_SIMPLES, lt.ALMA, None), "viga": (lt.CHAPA_SIMPLES, lt.VIGA, None),
                   "emenda": (lt.EMENDA_TOPO, "", None), "pico": (lt.EMENDA_TOPO, "", -0.05), "talas": (lt.EMENDA_TALAS, "", None)}     # AS.4j: (tipo, apoio, abertura do outro lado)
VARIAVEIS |= dict.fromkeys(FORA_DO_PORTICO)


def variavel(qual: str) -> lt.Parametros:
    barra = lambda nome, perfil, ponta=1: lt.barra_do_perfil(nome, perfil, ACO, ponta, 6.0)  # noqa: E731
    pilar = "IV 300/800 × 200 × 8 × 12,5"
    if qual in FORA_DO_PORTICO:
        t, apoio, cone_outro = FORA_DO_PORTICO[qual]
        onde = barra("Viga de apoio", "IV 700/900 × 250 × 8 × 12,5") if apoio == lt.VIGA else lt.Barra("Pilar", se.secao("W 610 × 174,0"), ACO)
        p = lt.sugerir(t, lt.barra_do_perfil("Viga", "IV 400/800 × 200 × 8 × 12,5", ACO, 1, 8.0), onde if apoio else None, apoio=apoio or lt.MESA, cone_outro=cone_outro)
        return replace(p, casos={"ELU 1": (0.0, 0.0, -60.0, 0.0, 0.0 if t == lt.CHAPA_SIMPLES else 60.0, 0.0)})
    if qual == "base":
        p = lt.sugerir(lt.BASE, None, barra("Pilar", pilar, 0))
    elif qual == "cumeeira":
        p = po.sugerir(lt.CUMEEIRA, barra("Viga", "IV 400/600 × 200 × 8 × 12,5"))
    else:
        p = po.sugerir(lt.JOELHO, barra("Viga", "IV 400/800 × 200 × 8 × 12,5"), barra("Pilar", pilar), po.Portico(**VARIAVEIS[qual]))
    p.casos = {"ELU 1": (-60.0, 0.0, 20.0, 0.0, 0.0, 0.0) if qual == "base" else (-40.0, 0.0, -90.0, 0.0, 300.0, 0.0)}
    return p


def parametros(tipo: str) -> lt.Parametros:
    if tipo.endswith("_soldadas"):                          # MET.28e: cantoneiras soldadas nas duas abas
        p = parametros(tipo[:-9])
        for q in filter(None, (p, p.outra)):
            q.solda_na_viga = q.solda_no_apoio = True
        return p
    if tipo.startswith("variavel_"):
        return variavel(tipo.removeprefix("variavel_"))
    if tipo.endswith(("_dois", "_duas")):                   # MET.14g: a mesma viga dos dois lados, ou uma menor do outro
        p = parametros(tipo[:-5])
        p = lt.sugerir_outra(p, None if tipo.endswith("_dois") else lt.Barra("Viga", se.secao("W 250 × 32,7"), ACO))
        p.outra.casos = {"ELU 1": (0.0, 0.0, -45.0, 0.0, 5.0, 0.0)}
        return p
    if tipo in PORTICOS:
        t, opcoes = PORTICOS[tipo]
        usual = po.Portico() if t == lt.JOELHO else po.Portico(angulo=-po.INCLINACAO_USUAL, chapa=po.DIAGONAL)
        p = po.sugerir(t, replace(VIGA, secao=se.secao("W 360 × 44,6")), replace(PILAR, secao=se.secao("W 360 × 64,0")), replace(usual, **opcoes))
        p.casos = {"ELU 1": (0.0, 0.0, -60.0, 0.0, 60.0, 0.0)}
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
    if tipo in QUEBRA:
        perfil, alma, pecas = QUEBRA[tipo]
        banzo = se.secao(perfil)
        barras = [lt.Diagonal(lt.Barra("Banzo 2", banzo, ACO), 78.6), *(lt.Diagonal(lt.Barra(n, se.secao(alma), ACO), a, pecas=pecas) for n, a in (("Diagonal", 40.0), ("Montante", -5.7), ("Diagonal 2", -51.4)))]
        p = lt.sugerir(lt.TRELICA, None, lt.Barra("Banzo", banzo, ACO), diagonais=barras, banzo_acaba=True)
        p.casos = {"ELU 1": (-60.0, 10.0, 8.0, 10.0, 0.0, 0.0)}
        return p
    if tipo in NO_APOIO:
        alma, pecas = NO_APOIO[tipo]
        p = lt.sugerir(lt.TRELICA, None, lt.Barra("Montante", se.secao("W 150 × 22,5"), ACO), apoio=lt.ALMA,
                       diagonais=[lt.Diagonal(lt.Barra("Banzo", se.secao('L 3" × 1/4"'), ACO), 5.7), lt.Diagonal(lt.Barra("Diagonal", se.secao(alma), ACO), -18.4, pecas=pecas)])
        p.fim_do_pilar, p.casos = 10.0, {"ELU 1": (-60.0, 40.0)}
        return p
    if tipo in UMA_PECA:
        perfil, pecas, apoio = UMA_PECA[tipo]
        p = lt.sugerir(lt.TRELICA, None, lt.Barra("Banzo" if tipo[-3:-1] == "_2" else "Pilar", se.secao(EM_TUBO[tipo]), ACO) if tipo in EM_TUBO else PILAR, apoio=apoio, diagonais=[lt.Diagonal(lt.Barra(n, se.secao(perfil), ACO), a, pecas=pecas) for n, a in (("Diagonal", 45), ("Diagonal de baixo", -45))])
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
    for tipo in tipos or [*(t for t in lt.TIPOS if t not in lt.DE_PORTICO), *PORTICOS, *(f"variavel_{v}" for v in VARIAVEIS), *ANCORAGENS, "trelica_l", "trelica_u", *APOIOS, *UMA_PECA, *QUEBRA, *NO_APOIO, "simples_u"]:
        p = parametros(tipo)
        vazio = np.zeros(0)
        r = lm.Resultado(lt.montar(p), vazio, vazio, vazio, [], [])
        doc = de.documento(r, "LM1", de.perfis_dos(p))
        dxf_documento.exportar(doc, str(pasta / f"met-13b-{tipo}.dxf"))
        saida_folha.exportar_pdf_documento(doc, pasta / f"met-13b-{tipo}.pdf")
        png(pasta / f"met-13b-{tipo}.pdf", pasta / f"met-13b-{tipo}.png", 130)


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2:])

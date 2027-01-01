"""MET.13b: o detalhe da ligação metálica de cada tipo, com medidas sugeridas, em DXF e em PNG com as cores da folha. Não calcula: serve para ver o desenho.

Uso: python tools/bench/capturar_detalhe_ligacao.py <pasta de saída> [tipo ...] (precisa do pdftoppm). Tipos: os de `ligacao_tipos.TIPOS` e «base_gancho»,
«base_parabolt», «base_quimico», «base_u», «base_l», «trelica_l» e «trelica_u» (banzo de cantoneiras e de U), «<tipo>_alma» e «<tipo>_viga», «trelica_1l», «trelica_1u» e «trelica_2u» (MET.14f), «trelica_tc» e «trelica_tr» (MET.29l), «trelica_no_tq» e «trelica_no_tc» (MET.29m), «trelica_tc_2l» e «trelica_tr_2u» (MET.29t);
«trelica_quebra_l», «trelica_quebra_tc» e «trelica_quebra_u», com o banzo que acaba no nó (MET.29w); «trelica_apoio_l» e «trelica_apoio_tc», no montante do apoio (MET.29x);
os de `PORTICOS` (MET.14h); «variavel_» com os de `VARIAVEIS`, em I de altura variável (AS.4e e AS.4j); «livres_<tipo>», com enrijecedores e cortes livres (MET.13d); os de `MESAS` (MET.14i), os de
`CONTRAVENTOS` (MET.14j), os de `ASSENTOS` (MET.14k e MET.14k2), os de `EMENDAS` (MET.14l), os de `NA_VIGA` (MET.14i2) e os de `CANTOS` (AS.4s);
com «_dois» no fim, a mesma viga dos dois lados do apoio, e com «_duas», uma menor do outro lado (MET.14g);
os de `TRAVESSAS` (MET.14l2g);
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
from estructo.aco import ligacao_assento as ass
from estructo.aco import ligacao_contravento as cv
from estructo.aco import ligacao_emenda_chapa as emc
from estructo.aco import ligacao_emenda_tubo as emt
from estructo.aco import ligacao_emendas as emd
from estructo.aco import ligacao_livres as ll
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_mesas as ms
from estructo.aco import ligacao_portico as po
from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacao_topo_viga as tv
from estructo.aco import secoes as se
from estructo.aco import travessas as tr
from estructo.aplicacoes import ligacao_metalica_desenho as de
from estructo.aplicacoes import travessas_desenho as td
from estructo.desenho import dxf_documento, saida_folha

ACO = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0)
VIGA, PILAR = lt.Barra("Viga", se.secao("W 310 × 38,7"), ACO), lt.Barra("Pilar", se.secao("W 250 × 73,0"), ACO)
BANZOS = {lt.TRELICA: "W 250 × 73,0", "trelica_l": 'L 3" × 5/16"', "trelica_u": 'U 8" × 17,10'}
PES = {"base_u": 'U 6" × 12,20', "base_l": 'L 4" × 1/4"'}                   # MET.20o
ANCORAGENS = {f"base_{k}": k for k in (anc.GANCHO, anc.PARABOLT, anc.QUIMICO)}


APOIOS = {f"{t}_{a}": (t, a) for t, onde in lt.APOIOS_DO_TIPO.items() for a in onde if a != lt.MESA and t not in (lt.TRELICA, lt.ASSENTO, lt.SOBRE)}       # MET.14f
UMA_PECA = {"trelica_1l": ('L 2.1/2" × 1/4"', 1, lt.MESA), "trelica_1u": ('U 6" × 12,20', 1, lt.MESA), "trelica_2u": ('U 4" × 8,04', 2, lt.ALMA),
            "trelica_tc": ("TC 73,00 × 3,75", 1, lt.MESA), "trelica_tr": ("TR 100 × 50 × 3,00", 1, lt.MESA),              # MET.29l
            "trelica_no_tq": ("TC 48,30 × 3,00", 1, lt.MESA), "trelica_no_tc": ('L 2" × 3/16"', 2, lt.MESA),
            "trelica_tc_2l": ("TC 73,00 × 3,75", 1, lt.MESA), "trelica_tr_2u": ("TR 100 × 50 × 3,00", 1, lt.MESA)}              # MET.29t
EM_TUBO = {"trelica_no_tq": "TQ 100 × 4,75", "trelica_no_tc": "TC 114,30 × 6,30", "trelica_tc_2l": BANZOS["trelica_l"], "trelica_tr_2u": BANZOS["trelica_u"]}                                 # MET.29m
QUEBRA = {"trelica_quebra_l": ('L 3" × 1/4"', 'L 2" × 3/16"', 2), "trelica_quebra_tc": ('L 3" × 1/4"', "TC 48,30 × 3,00", 1), "trelica_quebra_u": ('U 6" × 12,20', 'U 3" × 6,10', 2)}     # MET.29w
NO_APOIO = {"trelica_apoio_l": ('L 2" × 3/16"', 2), "trelica_apoio_tc": ("TC 48,30 × 3,00", 1)}     # MET.29x
CANTOS = {lt.CANTO: ('L 2" × 1/4"', 2), "canto_tc": ("TC 60,30 × 3,00", 1)}                                       # AS.4s
PORTICOS = {"joelho": (lt.JOELHO, {}), "joelho_inclinado": (lt.JOELHO, {"fim": po.INCLINADO, "misula": po.SOLDADA, "diagonal": 9.5, "enrijecedor_viga": 8.0}),
            "joelho_nervura": (lt.JOELHO, {"nervura": 8.0}), "joelho_deitada": (lt.JOELHO, {"chapa": po.HORIZONTAL}),
            "joelho_diagonal": (lt.JOELHO, {"chapa": po.DIAGONAL, "misula": po.NENHUMA}), "joelho_soldado": (lt.JOELHO, {"parafusada": False, "misula": po.NENHUMA}),
            "cumeeira": (lt.CUMEEIRA, {}), "cumeeira_soldada": (lt.CUMEEIRA, {"parafusada": False}),
            "cumeeira_quebrada": (lt.CUMEEIRA, {"angulo": 20.0, "angulo_outro": 0.0, "misula": po.NENHUMA})}

VARIAVEIS = {"joelho": {}, "deitada": {"chapa": po.HORIZONTAL}, "diagonal": {"chapa": po.DIAGONAL}, "misula": {"misula": po.SOLDADA}, "cumeeira": None, "base": None}     # AS.4e
FORA_DO_PORTICO = {"topo": (lt.TOPO, lt.ALMA, None), "simples": (lt.CHAPA_SIMPLES, lt.ALMA, None), "viga": (lt.CHAPA_SIMPLES, lt.VIGA, None),
                   "emenda": (lt.EMENDA_TOPO, "", None), "pico": (lt.EMENDA_TOPO, "", -0.05), "talas": (lt.EMENDA_TALAS, "", None)}     # AS.4j: (tipo, apoio, abertura do outro lado)
VARIAVEIS |= dict.fromkeys(FORA_DO_PORTICO)


MESAS = {"mesas_parafusadas": (ms.PARAFUSADAS, False, 0), "mesas_soldadas": (ms.SOLDADAS, False, 2), "mesas_diretas": (ms.DIRETAS, False, 1), "mesas_tampa": (ms.SOLDADAS, True, 1),
         "mesas_tampa_parafusadas": (ms.PARAFUSADAS, True, 0)}       # MET.14i: como, com a tampa do pilar e quantos reforços da alma

CONTRAVENTOS = {"contra_simples": (lt.CHAPA_SIMPLES, lt.MESA), "contra_topo": (lt.TOPO, lt.MESA), "contra_redonda": (lt.CHAPA_SIMPLES, lt.MESA), "contra_alma": (lt.CHAPA_SIMPLES, lt.ALMA),
                "contra_base": (lt.BASE, lt.MESA), "contra_base_alma": (lt.BASE, lt.ALMA), "cruzamento": (lt.CRUZAMENTO, cv.POR_CHAPA), "cruzamento_parafuso": (lt.CRUZAMENTO, cv.POR_PARAFUSO),
                "contorno": (lt.CONTORNO, lt.MESA), "contorno_alma": (lt.CONTORNO, lt.ALMA), "contra_base_dois": (lt.BASE, lt.MESA), "contra_simples_dois": (lt.CHAPA_SIMPLES, lt.MESA),
                "contra_alma_dois": (lt.CHAPA_SIMPLES, lt.ALMA), "contra_topo_duas": (lt.TOPO, lt.MESA)}       # MET.14j e MET.14j2


ASSENTOS = {"assento_cantoneira": (lt.MESA, {}), "assento_soldada": (lt.MESA, {"soldada": True, "trava": ass.SOLDADA}), "assento_alma": (lt.ALMA, {}),
            "assento_console": (lt.MESA, {"como": ass.CONSOLE, "enrijecedor": 1.0}), "assento_console_i": (lt.MESA, {"como": ass.CONSOLE, "mesa_baixo": 1.0, "nervuras": 2}),
            "assento_chapa": (lt.ALMA, {"como": ass.CHAPA, "nas_mesas": True}), "sobre_topo": (lt.NO_TOPO, {"enrijecedor": 1.0}),
            "sobre_topo_girado": (lt.NO_TOPO, {"girado": True, "segue": False, "enrijecedor": 1.0}), "sobre_viga": (lt.NA_MESA_DA_VIGA, {"calco": True}),        # MET.14k
            "assento_inclinado": (lt.MESA, {"como": ass.CONSOLE, "enrijecedor": 1.0, "inclinacao": 12.0}), "assento_chapa_desce": (lt.MESA, {"como": ass.CHAPA, "inclinacao": -10.0}),
            "sobre_topo_inclinado": (lt.NO_TOPO, {"enrijecedor": 1.0, "inclinacao": 10.0}), "sobre_topo_duas": (lt.NO_TOPO, {"duas": True, "enrijecedor": 1.0}),
            "sobre_topo_duas_outra": (lt.NO_TOPO, {"duas": True, "outra": "W 250 × 32,7"}), "sobre_viga_duas": (lt.NA_MESA_DA_VIGA, {"duas": True}),
            "sobre_topo_duas_inclinadas": (lt.NO_TOPO, {"duas": True, "enrijecedor": 1.0, "inclinacao": 10.0}),        # MET.14k2
            "sobre_topo_chapas": (lt.NO_TOPO, {"duas": True, "chapas": True}),
            "sobre_topo_chapas_cumeeira": (lt.NO_TOPO, {"duas": True, "chapas": True, "inclinacao": -5.7, "inclinacao_outra": -5.7})}        # MET.14i2

NA_VIGA = {"topo_viga_compensada": tv.COMPENSADA, "topo_viga_frontal": tv.FRONTAL}        # MET.14i2, também com «_dois» e «_duas»


EMENDAS = {"emenda_pilar_fora": ("W 250 × 73,0", "W 250 × 73,0", {}), "emenda_pilar_calcos": ("W 310 × 38,7", "W 310 × 52,0", {}),
           "emenda_pilar_dentro": ("W 310 × 97,0", "W 310 × 97,0", {"mesas": emd.DENTRO}), "emenda_pilar_duplas": ("W 310 × 97,0", "W 310 × 97,0", {"mesas": emd.DUPLAS, "encostadas": False}),
           "emenda_pilar_chapas": ("W 250 × 73,0", "W 310 × 97,0", {"como": emd.CHAPAS}), "emenda_pilar_chapas_face": ("W 250 × 73,0", "W 310 × 97,0", {"como": emd.CHAPAS, "alinhado": emd.DIREITA}),
           **{f"emenda_{k}": ('L 3" × 5/16"', "", {"barra": k}) for k in emd.DA_CANTONEIRA},         # MET.14l: pilar de cima, de baixo e escolhas
           "emenda_pilar_divisoria": ("W 250 × 73,0", "W 250 × 73,0", {"divisoria": 19.0}), "emenda_pilar_divisoria_degrau": ("W 250 × 73,0", "W 250 × 89,0", {"divisoria": 25.0}),
           "emenda_tubo_caixa": ("TQ 200 × 9,50", "TQ 200 × 9,50", {"como": emt.CAIXA}), "emenda_tubo_montagem": ("TQ 200 × 9,50", "TQ 200 × 9,50", {"como": emt.OBRA, "etapa": emt.MONTAGEM}),
           "emenda_tubo_montagem_4": ("TR 300 × 200 × 9,50", "TR 300 × 200 × 9,50", {"como": emt.OBRA, "etapa": emt.MONTAGEM, "faces": 4}),
           "emenda_tubo_pronta": ("TQ 200 × 8,00", "TQ 200 × 9,50", {"como": emt.OBRA}), "emenda_tubo_chapas": ("TQ 150 × 8,00", "TQ 200 × 9,50", {"como": emd.CHAPAS}),
           "emenda_l_meio": ('L 3" × 5/16"', "", {"barra": emc.L_MEIO}), "emenda_l_meio_livre": ('L 4" × 3/8"', "", {"barra": emc.L_MEIO, "na_livre": True})}        # MET.14l2d


def emenda(qual: str) -> lt.Parametros:
    cima, baixo, escolhas = EMENDAS[qual]
    if not baixo:
        p = lt.sugerir(lt.EMENDA_L, lt.Barra("Barra", se.secao(cima), lm.Aco("ASTM A36", 250.0, 400.0)), emenda=emd.Emenda(**escolhas))
        p.casos = {"ELU 1": (100.0,)}
        return p
    p = lt.sugerir(lt.EMENDA_PILAR, lt.Barra("Pilar de cima", se.secao(cima), ACO), lt.Barra("Pilar de baixo", se.secao(baixo), ACO), emenda=emd.Emenda(**escolhas))
    p.casos = {"ELU 1": (-300.0, 0.0, 20.0, 0.0, 30.0, 0.0)}
    return p


def assento(qual: str) -> lt.Parametros:
    apoio, escolhas = ASSENTOS[qual]
    tipo = lt.SOBRE if qual.startswith("sobre") else lt.ASSENTO
    p = lt.sugerir(tipo, VIGA, lt.Barra("Viga de apoio", se.secao("W 410 × 60,0"), ACO) if apoio == lt.NA_MESA_DA_VIGA else PILAR, apoio=apoio, assento=ass.Assento(**escolhas))
    p.casos = {"ELU 1": (0.0, 0.0, -60.0, 0.0, 0.0, 0.0) + ((0.0, -60.0, 0.0) if tipo == lt.SOBRE and p.assento.segue else ())}
    return p


def contravento(qual: str) -> lt.Parametros:
    tipo, onde = CONTRAVENTOS[qual]
    a36 = lm.Aco("ASTM A36", 250.0, 400.0)
    um = onde in (lt.ALMA, cv.POR_PARAFUSO) and tipo != lt.BASE
    barra = lambda nome, graus, n=3: lt.Diagonal(cv.barra(nome, 'L 2.1/2" × 1/4"', a36), graus, 1 if onde == cv.POR_PARAFUSO else n, pecas=1 if um else 2)  # noqa: E731
    redonda = lambda nome, graus: lt.Diagonal(cv.barra(nome, 'Ø 3/4"', a36), graus, 2, pecas=1, redonda=cv.ponta_usual(19.05))  # noqa: E731
    if tipo == lt.CRUZAMENTO:
        p = cv.sugerir(lt.Parametros(tipo=tipo), [barra("D1", 45), barra("D2", -45)], onde)
        p.casos = {"ELU 1": (80.0, -60.0)}
        return p
    if tipo == lt.CONTORNO:
        segunda = lt.Barra("Segunda viga", se.secao("W 250 × 32,7" if onde == lt.ALMA else VIGA.secao.nome), ACO)
        p = cv.sugerir(lt.Parametros(tipo=tipo, viga=VIGA, pilar=PILAR, contra=cv.Contravento(segunda=segunda)), [redonda("D1", 45) if onde == lt.ALMA else barra("D1", 40)], onde=onde)
        p.casos = {"ELU 1": (30.0 if onde == lt.ALMA else 80.0,)}
        return p
    if qual.endswith(("_dois", "_duas")) and tipo != lt.BASE:                                       # do outro lado, uma diagonal só
        p = contravento(qual[:-5])
        d, antes = p.diagonais, p
        p = lt.sugerir_outra(p, None if qual.endswith("_dois") else lt.Barra("Viga", se.secao("W 250 × 32,7"), ACO))
        p.contra, p.diagonais = antes.contra, d
        p.outra = cv.sugerir(p.outra, [barra("D1", 40 if tipo == lt.TOPO else 50)], onde=onde)
        p.outra.casos = {"ELU 1": (0.0, 0.0, -45.0, 0.0, 0.0, 0.0, 70.0)}
        return p
    p = lt.sugerir(tipo, None if tipo == lt.BASE else VIGA, PILAR, **({"apoio": onde} if tipo != lt.BASE else {}))
    p = cv.sugerir(p, [redonda("D1", 40), redonda("D2", -40)] if qual == "contra_redonda" else [barra("D1", 50), barra("D2", 125)] if qual == "contra_base_dois" else [barra("D1", 50)] if tipo == lt.BASE or um else [barra("D1", 45), barra("D2", -40)], onde=onde)
    p.casos = {"ELU 1": ((-300.0, 0.0, 0.0, 0.0, 0.0, 0.0) if tipo == lt.BASE else (0.0, 0.0, -60.0, 0.0, 0.0, 0.0)) + ((30.0, 25.0) if qual == "contra_redonda" else (80.0, -60.0))[:len(p.diagonais)]}
    return p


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
    if tipo in CONTRAVENTOS:
        return contravento(tipo)
    if tipo in NA_VIGA:
        p = lt.sugerir(lt.TOPO, VIGA, lt.Barra("Viga de apoio", se.secao("W 410 × 60,0"), ACO), apoio=lt.VIGA, na_viga=tv.NaViga(NA_VIGA[tipo]))
        p.casos = {"ELU 1": (0.0, 0.0, -60.0, 0.0, 30.0, 0.0)}
        return p
    if tipo in EMENDAS:
        return emenda(tipo)
    if tipo in ASSENTOS:
        return assento(tipo)
    if tipo.endswith("_soldadas") and tipo not in MESAS:                      # MET.28e: cantoneiras soldadas nas duas abas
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
    if tipo.startswith("livres_"):                          # MET.13d: com um enrijecedor reto na viga, um Morris no pilar, uma abertura na alma e um corte na chapa
        p = parametros(tipo.removeprefix("livres_"))
        p.casos, p.chanfro, p.enrijecedores = {"ELU 1": (0.0, 0.0, -60.0, 0.0, 20.0, 0.0)}, 25.0, 0.0
        p.livres.append(ll.enrijecedor_de_partida(p, lt.montar(p), morris=True))
        p.livres.append(ll.Enrijecedor(p.viga.nome, 180.0, 180.0))
        p.cortes += [ll.Corte(f"{p.viga.nome} alma", 90.0, 0.0, ll.REDONDA, 100.0, 100.0), ll.Corte(p.livres[0].barra + " alma", -60.0, 0.0, ll.RETANGULAR, 80.0, 60.0)]
        return p
    if tipo in MESAS:
        como, tampa, lados = MESAS[tipo]
        p = ms.sugerir(VIGA, PILAR, como=como, tampa=tampa)
        p.casos, p.reforco_pilar, p.reforco_pilar_lados = {"ELU 1": (0.0, 0.0, -60.0, 0.0, 60.0, 0.0)}, 9.5 if lados else 0.0, max(lados, 1)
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
    if tipo in CANTOS:                                      # AS.4s
        from estructo.aco import ligacao_canto as ct
        perfil, pecas = CANTOS[tipo]
        w = se.secao("W 150 × 22,5")
        p = ct.sugerir(lt.Barra("Banzo", w, ACO), lt.Barra("Pilar", w, ACO), [lt.Diagonal(lt.Barra("D1", se.secao(perfil), ACO), -30.0, pecas=pecas)], 28.07)
        p.casos = {"ELU 1": (-60.0, 0.0, -5.0, 0.0, 3.0, 0.0, 40.0)}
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
    p = lt.sugerir(lt.BASE if tipo in ANCORAGENS or tipo in PES else tipo, VIGA, lt.Barra("Pilar", se.secao(PES[tipo]), ACO) if tipo in PES else PILAR)
    if tipo in ANCORAGENS:
        lt.ancorar(p, ANCORAGENS[tipo])
    p.casos = {"ELU 1": (0.0, 0.0, -60.0, 0.0, 5.0, 0.0)}
    return p


A36 = lm.Aco("ASTM A36", 250.0, 400.0)
U8 = 'U 8" × 17,10'
TRAVESSAS = {"travessas_u_soldadas": (U8, tr.SOLDADA, True), "travessas_u": (U8, tr.PARAFUSADA, True), "travessas_u_costas": (U8, tr.PARAFUSADA, False),
             "travessas_i": ("W 200 × 46,1", tr.PARAFUSADA, True), "travessas_i_soldadas": ("W 200 × 46,1", tr.SOLDADA, True),
             "espacadoras_l": ('2L 3" × 5/16" (6,3 mm)', tr.SOLDADA, True), "espacadoras_u": ('2U 4" × 8,04 (6,3 mm)', tr.PARAFUSADA, True)}         # MET.14l2g


def das_travessas(tipo: str):
    perfil, presa, por_fora = TRAVESSAS[tipo]
    if tipo.startswith("espacadoras"):
        return td.documento_espacadoras(tr.Espacadoras(se.secao(perfil), A36, 3.0, 0.6, 12.7 if presa == tr.PARAFUSADA else 0.0), "TR1")
    return td.documento(tr.sugerir(se.secao(perfil), A36, 300.0 if perfil == U8 else 600.0, 6.0, presa, por_fora, {"ELU 1": tr.Forcas(400.0)}), "TR1")


def main(pasta: Path, tipos: list[str]) -> None:
    _app = QApplication.instance() or QApplication([])
    pasta.mkdir(parents=True, exist_ok=True)
    for tipo in tipos or [*(t for t in lt.TIPOS if t not in (*lt.DE_PORTICO, lt.CHAPAS_DE_MESA, lt.CRUZAMENTO, lt.CONTORNO, lt.ASSENTO, lt.SOBRE, lt.EMENDA_PILAR, lt.EMENDA_L)), *ASSENTOS, *EMENDAS, *NA_VIGA, *CONTRAVENTOS, *MESAS, *PORTICOS, *(f"variavel_{v}" for v in VARIAVEIS), *ANCORAGENS, "trelica_l", "trelica_u", *APOIOS, *UMA_PECA, *QUEBRA, *NO_APOIO, *TRAVESSAS, "simples_u", "canto_tc"]:
        if tipo in TRAVESSAS:
            doc = das_travessas(tipo)
        else:
            p = parametros(tipo)
            vazio = np.zeros(0)
            r = lm.Resultado(lt.montar(p), vazio, vazio, vazio, [], [])
            doc = de.documento(r, "LM1", de.perfis_dos(p))
        dxf_documento.exportar(doc, str(pasta / f"met-13b-{tipo}.dxf"))
        saida_folha.exportar_pdf_documento(doc, pasta / f"met-13b-{tipo}.pdf")
        png(pasta / f"met-13b-{tipo}.pdf", pasta / f"met-13b-{tipo}.png", 130)


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2:])

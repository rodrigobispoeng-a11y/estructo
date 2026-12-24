"""VI.11e: modelo-padrão de LAJES ESPECIAIS da validação Estructo × TQS (frente aberta pelo Eng. Rodrigo em
21/12/2026: «lajes contra o TQS: um modelo com nervurada, treliçada e maciça com capitel e furos»). Complementa a
obra-padrão (`tools/obra_padrao_tqs.py`, uma treliçada e uma nervurada no Piso 2) e o modelo de geometria
(`tools/obra_padrao_geo_tqs.py`, nervurada lisa com capitéis) com uma planta inteira de cada sistema de laje:

- Malha 3 × 2 vãos de 5 m (x 0–15, y 0–10); Fundação (0,00), Piso 1 (3,00), Piso 2 (6,00), Tipo com 2 repetições
  (9,00 e 12,00) e Cobertura (15,00), pé-direito de 3,00 m. Pilares de canto 30 × 30, de borda 25 × 50 (lado maior
  na direção da viga) e internos (P6, P7) 40 × 40.
- Piso 1: NERVURADAS bidirecionais com as vigas da malha (15 × 50), na fôrma Atex 610 N125 H 25 do catálogo de
  fábrica (capa 5); um furo de 1,00 × 1,00 na L5, com as fôrmas que caem nele fora. A nervurada
  UNIDIRECIONAL fica num modelo próprio (`--uni`, EST-OP-LAJES-UNI: Piso 1 e Cobertura), com a peça de 60 cm.
  Com `--uni-furo` (VI.11e3h, EST-OP-LAJES-UNF), o Piso 1 é a unidirecional com furos na L2 (nervuras em y) e na L5
  (em x) e um capitel no canto do P7 em L3 (x) e L6 (y); L1 e L4 ficam lisas, para comparar com o `--uni`. O Piso 2 é a
  treliçada com furos que cortam a vigota com bloco cortado de um lado só (o caso que a D-2553 não mediu).
  Com `--uni-bi` (VI.11e3r, EST-OP-LAJES-UNB), as unidirecionais L1 (x), L3 (y) e L5 (x) alternam com as bidirecionais
  L2, L4 e L6, todas de 30 cm: sete apoios entre uma e outra, com a unidirecional antes e depois na ordem dos nomes. O
  Piso 2 repete a planta com 1,00 tf/m² de uso, para o negativo passar da mínima.
  Com `--justapostas` (VI.11e5, EST-OP-LAJES-JUS), o Piso 1 é a treliçada do Piso 2 sem furo, com vãos maciços de 26 e
  35 cm entre fileiras de blocos (2 e 3 vigotas justapostas) em cinco lajes, com 0,20 tf/m² de revestimento e 0,30 de uso; a L5 fica corrente, para referência.
  Com `--furo-borda` (VI.11e3t, EST-OP-LAJES-FBO), furos encostados na viga ou a 20 cm dela: Piso 1 bidirecional, Piso 2
  unidirecional, Piso 3 treliçada e Cobertura maciça (`FUROS_BORDA`). A L6 dos Pisos 2 e 3 fica sem furo, para referência.
- Piso 2: TRELIÇADAS com as vigas da malha (TR12 com blocos de EPS de 1,20 m, capa 4, h 16, a mesma da rodada S.5d da
  ponte), vigotas alternando em x e em y; um furo de 0,60 × 0,60 na L5.
- Tipo: MACIÇA LISA de 16 cm só com as vigas de borda, apoiada direto nos pilares internos, com CAPITÉIS de
  1,60 × 1,60 e 26 cm em torno do P6 e do P7 (`Laje.capiteis_macica`) e dois FUROS: um shaft de 1,00 × 1,50 no meio
  do painel central de cima e um furo de 0,40 × 0,40 no painel do canto.
- Cobertura: maciças de 10 cm com as vigas da malha; um furo de 0,60 × 0,60 na L2.
- Alvenaria de 0,50 tf/m nas vigas de borda do Piso 1, do Piso 2 e do Tipo. Cargas 0,10 tf/m² de revestimento e
  0,15 tf/m² de uso nos pisos; 0,10 / 0,10 tf/m² na Cobertura.
- Fundações: sapatas isoladas (aba 60, h 60) sob todos os pilares. Vento da obra-padrão.

Valores redondos em tf. Nada aqui é projeto: são dados de entrada de validação, iguais nos dois programas.

Uso: python -m tools.obra_padrao_lajes_tqs [--uni | --uni-furo | --uni-bi | --furo-borda | --justapostas | --justapostas-sonda] [destino.estr]
"""
from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

from estructo.geometria.solidos import contorno_do_pilar, faixa_viga
from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto, arquivo
from estructo.modelo.elementos import CargaAplicada, Laje, NervuraLaje, Pilar, Viga, VigotasJustapostas, sincronizar_lances
from estructo.modelo.enchimentos import CriteriosDistribuicao, distribuir
from estructo.modelo.formas_nervura import FormaNervura
from tools.edificio_teste_tqs import CAPA_TRELICADA, FORMA_TRELICADA, _blocos_como_ponte, _retangulo
from tools.obra_padrao_comum import TF, vento_padrao
from tools.obra_padrao_tqs import CAPA_ATEX, FORMA_ATEX, FormaNervura_trelicada

DESTINO = Path(__file__).resolve().parents[1] / "exemplos" / ("Obra-padrao-lajes-TQS" + arquivo.EXTENSAO)
NOME = "OP Lajes"                             # no TQS: EST-OP-LAJES
XS = (0.0, 5.0, 10.0, 15.0)                   # m
YS = (0.0, 5.0, 10.0)
ALVENARIA = 0.50                              # tf/m nas vigas de borda
CARGAS = {"Piso 1": (0.10, 0.15), "Piso 2": (0.10, 0.15), "Tipo": (0.10, 0.15), "Cobertura": (0.10, 0.10),
          "Justapostas": (0.20, 0.30)}          # tf/m²; mais que no Piso 2: com 0,10/0,15 as justapostas mal passam do Mr
FURO_NERVURADA = ((5.0, 5.0), _retangulo(7.0, 7.0, 8.0, 8.0))      # painel x 5–10, y 5–10 (L5)
# painel (canto inferior esquerdo) → ângulo das vigotas (graus)
TRELICADAS = {(0.0, 0.0): 0.0, (5.0, 0.0): 90.0, (10.0, 0.0): 0.0, (0.0, 5.0): 90.0, (5.0, 5.0): 0.0,
              (10.0, 5.0): 90.0}
FURO_TRELICADA = ((5.0, 5.0), _retangulo(7.2, 7.2, 7.8, 7.8))       # painel x 5–10, y 5–10 (L5)
ESPESSURA_LISA, ESPESSURA_CAPITEL, CAPITEL = 0.16, 0.26, 1.60       # m
COM_CAPITEL = ("P6", "P7")
FUROS_LISA = (_retangulo(7.0, 7.0, 8.0, 8.5),                       # shaft 1,00 × 1,50 no painel central de cima
              _retangulo(2.3, 2.3, 2.7, 2.7))                       # furo 0,40 × 0,40 no painel do canto
FURO_COBERTURA = ((5.0, 0.0), _retangulo(7.2, 2.2, 7.8, 2.8))       # L2 (x 5–10, y 0–5)
ESPESSURA_COBERTURA = 0.10
# VI.11e3e: nervuras numa direção só, de faces verticais (12 cm a cada 60), peça de 60 cm; capa 5 e altura 25, as da
# Atex 800U, a unidirecional do FABNER.DAT de fábrica que a ponte carrega no TQS
NOME_UNI = "OP Lajes UNI"                     # no TQS: EST-OP-LAJES-UNI
DESTINO_UNI = DESTINO.with_name("Obra-padrao-lajes-uni-TQS" + arquivo.EXTENSAO)
FORMA_UNI = FormaNervura("EPS 48 x 60 H 25", "EPS", "unidirecional", 0.25, 0.60, 0.48, 0.48, comprimento=0.60)
CAPA_UNI = 0.05
# VI.11e3h: a unidirecional com furo e com capitel, e a treliçada com o furo entre o eixo da vigota e uma fileira só
NOME_UNF = "OP Lajes UNF"                     # no TQS: EST-OP-LAJES-UNF
DESTINO_UNF = DESTINO.with_name("Obra-padrao-lajes-uni-furo-TQS" + arquivo.EXTENSAO)
FUROS_UNI = {(5.0, 0.0): _retangulo(7.2, 2.2, 7.8, 2.8), (5.0, 5.0): _retangulo(7.0, 7.0, 8.0, 8.0)}      # L2 e L5
CAPITEIS_UNI = {(10.0, 0.0): _retangulo(10.0, 3.8, 11.2, 5.0), (10.0, 5.0): _retangulo(10.0, 5.0, 11.2, 6.2)}  # L3, L6
# vigota no eixo 7,71 (alma de 7,665 a 7,755); fileira de 7,335 a 7,665 inteira e a de 7,755 a 8,085 cortada
FUROS_TRELICADA_UM_LADO = {(5.0, 0.0): _retangulo(7.68, 2.2, 8.08, 2.8), (5.0, 5.0): _retangulo(7.2, 7.68, 7.8, 8.08)}

# VI.11e3r: apoio de unidirecional com bidirecional de mesma altura; painel → ângulo das nervuras das unidirecionais
NOME_UNB = "OP Lajes UNB"                     # no TQS: EST-OP-LAJES-UNB
DESTINO_UNB = DESTINO.with_name("Obra-padrao-lajes-uni-bi-TQS" + arquivo.EXTENSAO)
UNIDIRECIONAIS_UNB = {(0.0, 0.0): 0.0, (10.0, 0.0): 90.0, (5.0, 5.0): 0.0}
CARGAS["Piso 2 pesado"] = (0.10, 1.00)

# VI.11e3t: furo na borda da laje. Medidas a partir do canto do painel (eixos das vigas); a face da viga fica a 7,5 cm do eixo.
# As bordas que cortam nervura cortam a largura inteira dela (nervura cortada pela metade não é o que se mede aqui)
NOME_FBO = "OP Lajes FBO"                     # no TQS: EST-OP-LAJES-FBO
DESTINO_FBO = DESTINO.with_name("Obra-padrao-lajes-furo-borda-TQS" + arquivo.EXTENSAO)
_NA_VIGA, _NA_VIGA_FIM = 0.075, 4.925
FUROS_BORDA_LOCAIS = {
    "Piso 1": {(0.0, 0.0): _retangulo(2.0, _NA_VIGA, 3.0, 1.075),               # L1: na V1, de borda
               (5.0, 0.0): _retangulo(_NA_VIGA, 2.0, 1.075, 3.0),               # L2: na V6, interna
               # L3: no canto da V1 com a V4, com o recorte do P4 (30 × 30)
               (10.0, 0.0): [(3.925, _NA_VIGA), (4.85, _NA_VIGA), (4.85, 0.15), (_NA_VIGA_FIM, 0.15), (_NA_VIGA_FIM, 1.075), (3.925, 1.075)],
               (0.0, 5.0): _retangulo(2.0, 3.725, 3.0, 4.725),                  # L4: a 20 cm da V2, sem nervura inteira entre os dois
               (5.0, 5.0): _retangulo(1.25, _NA_VIGA, 3.75, 1.075),             # L5: 2,50 × 1,00 na V5
               (10.0, 5.0): _retangulo(2.3, 4.525, 2.7, _NA_VIGA_FIM)},         # L6: na V2, sem cortar nervura (uma cubeta a menos)
    "Piso 2": {(0.0, 0.0): _retangulo(_NA_VIGA, 2.2, 0.775, 2.8),               # L1 (x): na ponta das nervuras, V3
               (5.0, 0.0): _retangulo(_NA_VIGA, 2.0, 0.875, 3.0),               # L2 (y): ao lado da V6
               (10.0, 0.0): _retangulo(2.0, _NA_VIGA, 3.0, 0.875),              # L3 (x): ao lado da V1
               (0.0, 5.0): _retangulo(0.275, 2.0, 1.075, 3.0),                  # L4 (y): a 20 cm da V3
               (5.0, 5.0): _retangulo(3.925, 2.0, _NA_VIGA_FIM, 3.0)},          # L5 (x): na ponta, V7
    "Piso 3": {(0.0, 0.0): _retangulo(_NA_VIGA, 2.2, 0.675, 2.8),               # L1 (x): na ponta das vigotas, V3
               (5.0, 0.0): _retangulo(_NA_VIGA, 2.2, 0.675, 2.8),               # L2 (y): ao lado da V6
               (10.0, 0.0): _retangulo(2.0, _NA_VIGA, 3.0, 0.675),              # L3 (x): ao lado da V1
               (0.0, 5.0): _retangulo(2.0, 4.325, 3.0, _NA_VIGA_FIM),           # L4 (y): na ponta, V2
               (5.0, 5.0): _retangulo(2.2, 0.275, 2.8, 0.875)},                 # L5 (x): a 20 cm da V5
    "Cobertura": {(0.0, 0.0): _retangulo(2.0, _NA_VIGA, 3.0, 1.075),            # L1: na V1
                  (5.0, 5.0): _retangulo(2.0, _NA_VIGA, 3.0, 1.075),            # L5: na V5
                  (10.0, 0.0): _retangulo(3.725, 2.0, 4.725, 3.0)}}             # L3: a 20 cm da V4
FUROS_BORDA = {piso: {(x0, y0): [(round(x0 + x, 6), round(y0 + y, 6)) for x, y in c] for (x0, y0), c in furos.items()}
               for piso, furos in FUROS_BORDA_LOCAIS.items()}

# VI.11e5: vigotas justapostas. Painel → {fileira de blocos (a partir de 0): vão maciço depois dela, m}; 26 cm dão 2 vigotas de
# 13 cm e 35 cm dão 3 de 11,67 (D-1395). No meio do vão, junto da borda e dois grupos na mesma laje
LARGURA_VIGOTA = 0.13                         # m, da base da vigota de fábrica (critério lajes_trelicada_largura_vigota)
NOME_JUS = "OP Lajes JUS"                     # no TQS: EST-OP-LAJES-JUS
DESTINO_JUS = DESTINO.with_name("Obra-padrao-lajes-justapostas-TQS" + arquivo.EXTENSAO)
JUSTAPOSTAS = {(0.0, 0.0): {4: 0.26}, (5.0, 0.0): {4: 0.35}, (10.0, 0.0): {1: 0.26}, (0.0, 5.0): {1: 0.35},
               (10.0, 5.0): {2: 0.26, 6: 0.35}}
# sonda dos vãos maciços (D-2632): dois vãos por laje (cm) em dois pisos, para ler a seção de cada barra no .GRE do TQS
NOME_JUS_SONDA = "OP Lajes JUSS"              # no TQS: EST-OP-LAJES-JUSS
DESTINO_JUS_SONDA = DESTINO.with_name("Obra-padrao-lajes-justapostas-sonda-TQS" + arquivo.EXTENSAO)
VAOS_SONDA = {"Piso 1": ((12, 33), (15, 36), (18, 38), (20, 39), (22, 40), (24, 42)),
              "Piso 2": ((19, 34), (25, 45), (26, 46), (28, 48), (30, 52), (32, 55))}


def _pilares(e: Edificio, fund: Pavimento, cob: Pavimento) -> None:
    n = 0
    for y in YS:
        for x in XS:
            n += 1
            p = Pilar(f"P{n}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id)
            p.nasce_em = "Pilar, sapata, bloco, tubulão ou cortina"
            sincronizar_lances(e, p)
            interno = 0.0 < y < YS[-1] and 0.0 < x < XS[-1]
            canto = x in (XS[0], XS[-1]) and y in (YS[0], YS[-1])
            for lc in p.lances:
                if interno:
                    lc.b, lc.h = 0.40, 0.40
                elif canto:
                    lc.b, lc.h = 0.30, 0.30
                elif y in (YS[0], YS[-1]):               # borda ao longo de x: lado maior na direção da viga
                    lc.b, lc.h = 0.50, 0.25
                else:
                    lc.b, lc.h = 0.25, 0.50
            e.pilares.append(p)


def _vigas(pav: Pavimento, so_borda: bool, alvenaria: bool) -> None:
    def viga(nome, pontos):
        v = Viga(nome, b=0.15, h=0.50, pontos=list(pontos))
        pav.vigas.append(v)
        return v
    linha_x = lambda y: [(x, y) for x in XS]          # noqa: E731 (um ponto em cada pilar: trechos por vão)
    linha_y = lambda x: [(x, y) for y in YS]          # noqa: E731
    borda = [viga("V1", linha_x(YS[0])), viga("V2", linha_x(YS[-1])),
             viga("V3", linha_y(XS[0])), viga("V4", linha_y(XS[-1]))]
    if not so_borda:
        viga("V5", linha_x(YS[1]))
        for k, x in enumerate(XS[1:-1], start=6):
            viga(f"V{k}", linha_y(x))
    if alvenaria:
        for v in borda:
            v.cargas.append(CargaAplicada("Permanente", ALVENARIA * TF))


def _cargas(laje: Laje, chave: str) -> Laje:
    g, q = CARGAS[chave]
    laje.cargas.append(CargaAplicada("Permanente", g * TF))
    laje.cargas.append(CargaAplicada("Variável", q * TF))
    return laje


def _paineis():
    return [(x0, y0, x1, y1) for y0, y1 in zip(YS, YS[1:]) for x0, x1 in zip(XS, XS[1:])]


def _obstaculos(e: Edificio, pav: Pavimento):
    vigas = [faixa_viga(v.pontos[0], v.pontos[-1], v.b) for v in pav.vigas]
    pilares = [contorno_do_pilar(p, lc) for p in e.pilares for lc in p.lances if lc.pavimento_id == pav.id]
    return vigas, pilares


def _nervuradas(e: Edificio, pav: Pavimento, com_furo=None) -> None:
    com_furo = dict([FURO_NERVURADA]) if com_furo is None else com_furo
    # cada laje com a sua cópia da fôrma: quem edita a fôrma de uma laje não muda as outras nem a constante do módulo
    vigas, pilares = _obstaculos(e, pav)
    for k, (x0, y0, x1, y1) in enumerate(_paineis(), start=1):
        contorno = _retangulo(x0, y0, x1, y1)
        furos = [com_furo[(x0, y0)]] if (x0, y0) in com_furo else []
        vazios = distribuir(contorno, FORMA_ATEX, 0.0, CriteriosDistribuicao(afastamento_borda=0.05), furos=furos,
                            vigas=vigas, pilares=pilares)
        laje = Laje(f"L{k}", contorno=contorno, espessura=CAPA_ATEX + FORMA_ATEX.altura, furos=furos)
        laje.tipo = "Nervurada"
        laje.nervura = NervuraLaje(replace(FORMA_ATEX), CAPA_ATEX, 0.0, 0.0, vazios)
        pav.lajes.append(_cargas(laje, "Piso 1"))


def _nervuradas_uni(e: Edificio, pav: Pavimento, furos=None, capiteis=None) -> None:
    """As mesmas direções das vigotas do Piso 2 (nervuras alternando em x e em y); `furos` e `capiteis`: painel → contorno
    (a peça que cai neles sai)."""
    furos, capiteis = furos or {}, capiteis or {}
    vigas, pilares = _obstaculos(e, pav)
    for k, (x0, y0, x1, y1) in enumerate(_paineis(), start=1):
        ang, contorno = TRELICADAS[(x0, y0)], _retangulo(x0, y0, x1, y1)
        f = [furos[(x0, y0)]] if (x0, y0) in furos else []
        cap = [capiteis[(x0, y0)]] if (x0, y0) in capiteis else []
        vazios = distribuir(contorno, FORMA_UNI, ang, CriteriosDistribuicao(afastamento_borda=0.05), furos=f,
                            vigas=vigas, pilares=pilares + cap)
        laje = Laje(f"L{k}", contorno=contorno, espessura=CAPA_UNI + FORMA_UNI.altura, furos=f)
        laje.tipo = "Nervurada"
        laje.nervura = NervuraLaje(replace(FORMA_UNI), CAPA_UNI, ang, 0.0, vazios, cap)
        pav.lajes.append(_cargas(laje, "Piso 1"))


def _nervuradas_uni_e_bi(e: Edificio, pav: Pavimento, cargas: str) -> None:
    """Unidirecionais em `UNIDIRECIONAIS_UNB` e bidirecionais nos outros painéis, da mesma altura."""
    vigas, pilares = _obstaculos(e, pav)
    for k, (x0, y0, x1, y1) in enumerate(_paineis(), start=1):
        ang = UNIDIRECIONAIS_UNB.get((x0, y0))
        forma, capa = (FORMA_ATEX, CAPA_ATEX) if ang is None else (FORMA_UNI, CAPA_UNI)
        contorno = _retangulo(x0, y0, x1, y1)
        vazios = distribuir(contorno, forma, ang or 0.0, CriteriosDistribuicao(afastamento_borda=0.05), furos=[],
                            vigas=vigas, pilares=pilares)
        laje = Laje(f"L{k}", contorno=contorno, espessura=capa + forma.altura)
        laje.tipo = "Nervurada"
        laje.nervura = NervuraLaje(replace(forma), capa, ang or 0.0, 0.0, vazios)
        pav.lajes.append(_cargas(laje, cargas))


def _trelicadas(e: Edificio, pav: Pavimento, com_furo=None) -> None:
    com_furo = dict([FURO_TRELICADA]) if com_furo is None else com_furo
    vigas, pilares = _obstaculos(e, pav)
    forma = FormaNervura_trelicada()
    for k, (x0, y0, x1, y1) in enumerate(_paineis(), start=1):
        ang = TRELICADAS[(x0, y0)]
        contorno = _retangulo(x0, y0, x1, y1)
        furos = [com_furo[(x0, y0)]] if (x0, y0) in com_furo else []
        # os blocos que caem no furo são recortados como no pilar (a ida faz o mesmo; `--roteiro` da parte 3)
        vazios = _blocos_como_ponte(contorno, forma, ang, vigas, pilares + furos)
        laje = Laje(f"L{k}", contorno=contorno, espessura=CAPA_TRELICADA + FORMA_TRELICADA.altura, furos=furos)
        laje.tipo = "Treliçada"
        laje.nervura = NervuraLaje(forma, CAPA_TRELICADA, ang, 0.0, vazios)
        pav.lajes.append(_cargas(laje, "Piso 2"))


def _trelicadas_justapostas(e: Edificio, pav: Pavimento, vaos_da_laje: dict) -> None:
    """VI.11e5: as treliçadas do Piso 2 sem furo e com os grupos de `vaos_da_laje`."""
    vigas, pilares = _obstaculos(e, pav)
    forma = FormaNervura_trelicada()
    larg = max(forma.vazio_inferior_x, forma.vazio_superior_x)
    for k, (x0, y0, x1, y1) in enumerate(_paineis(), start=1):
        ang, contorno = TRELICADAS[(x0, y0)], _retangulo(x0, y0, x1, y1)
        vaos = vaos_da_laje.get((x0, y0), {})
        vazios = _blocos_como_ponte(contorno, forma, ang, vigas, pilares, vaos)
        laje = Laje(f"L{k}", contorno=contorno, espessura=CAPA_TRELICADA + FORMA_TRELICADA.altura)
        laje.tipo = "Treliçada"
        laje.nervura = NervuraLaje(forma, CAPA_TRELICADA, ang, 0.0, vazios)
        t = 1 if ang == 0.0 else 0                              # coordenada transversal às vigotas
        fileiras = sorted({v.centro[t] for v in vazios})
        for i, vao in sorted(vaos.items()):
            c = round(fileiras[i] + (larg + vao) / 2, 6)
            pontas = ((x0, c), (x1, c)) if t else ((c, y0), (c, y1))
            if round(vao / LARGURA_VIGOTA) >= 2:
                laje.nervura.justapostas.append(VigotasJustapostas(*pontas, round(vao / LARGURA_VIGOTA)))
        pav.lajes.append(_cargas(laje, "Justapostas"))


def _lisa(e: Edificio, pav: Pavimento) -> None:
    """Uma maciça só entre as vigas de borda, com os capitéis dos pilares internos e os dois furos."""
    m = CAPITEL / 2
    pil = {p.nome: p for p in e.pilares}
    laje = Laje("L1", contorno=_retangulo(XS[0], YS[0], XS[-1], YS[-1]), espessura=ESPESSURA_LISA,
                furos=[list(f) for f in FUROS_LISA])
    laje.capiteis_macica = [_retangulo(pil[n].x - m, pil[n].y - m, pil[n].x + m, pil[n].y + m) for n in COM_CAPITEL]
    laje.espessura_capitel = ESPESSURA_CAPITEL
    pav.lajes.append(_cargas(laje, "Tipo"))


def _cobertura(pav: Pavimento, com_furo=None) -> None:
    com_furo = dict([FURO_COBERTURA]) if com_furo is None else com_furo
    for k, (x0, y0, x1, y1) in enumerate(_paineis(), start=1):
        furos = [com_furo[(x0, y0)]] if (x0, y0) in com_furo else []
        laje = Laje(f"L{k}", contorno=_retangulo(x0, y0, x1, y1), espessura=ESPESSURA_COBERTURA, furos=furos)
        pav.lajes.append(_cargas(laje, "Cobertura"))


def _fundacoes(e: Edificio, fund: Pavimento) -> None:
    from estructo.modelo import sapatas as sp
    for k, p in enumerate(e.pilares, start=1):
        fund.sapatas.append(sp.sapata_sob_pilares(e, fund.id, [p.id], "Isolada", aba=0.60, altura=0.60, nome=f"S{k}"))


def obra_lajes() -> Edificio:
    fund = Pavimento("Fundação", 0.0, 0.0, "Fundação")
    piso1 = Pavimento("Piso 1", 3.0, 3.0, "Tipo")
    piso2 = Pavimento("Piso 2", 6.0, 3.0, "Tipo")
    tipo = Pavimento("Tipo", 9.0, 3.0, "Tipo", repeticoes=2)
    cob = Pavimento("Cobertura", 15.0, 3.0, "Cobertura")
    e = Edificio(NOME, "Residencial", pavimentos=[fund, piso1, piso2, tipo, cob])
    _pilares(e, fund, cob)

    _vigas(piso1, so_borda=False, alvenaria=True)
    _nervuradas(e, piso1)
    _vigas(piso2, so_borda=False, alvenaria=True)
    _trelicadas(e, piso2)
    _vigas(tipo, so_borda=True, alvenaria=True)
    _lisa(e, tipo)
    _vigas(cob, so_borda=False, alvenaria=False)
    _cobertura(cob)
    _fundacoes(e, fund)
    vento_padrao(e)
    return e


def obra_lajes_uni() -> Edificio:
    fund = Pavimento("Fundação", 0.0, 0.0, "Fundação")
    piso1 = Pavimento("Piso 1", 3.0, 3.0, "Tipo")
    cob = Pavimento("Cobertura", 6.0, 3.0, "Cobertura")
    e = Edificio(NOME_UNI, "Residencial", pavimentos=[fund, piso1, cob])
    _pilares(e, fund, cob)
    _vigas(piso1, so_borda=False, alvenaria=True)
    _nervuradas_uni(e, piso1)
    _vigas(cob, so_borda=False, alvenaria=False)
    _cobertura(cob)
    _fundacoes(e, fund)
    vento_padrao(e)
    return e


def obra_lajes_uni_furo() -> Edificio:
    """VI.11e3h: Piso 1 unidirecional com furos e capitéis, Piso 2 treliçada com o furo de um lado só da vigota."""
    fund = Pavimento("Fundação", 0.0, 0.0, "Fundação")
    piso1 = Pavimento("Piso 1", 3.0, 3.0, "Tipo")
    piso2 = Pavimento("Piso 2", 6.0, 3.0, "Tipo")
    cob = Pavimento("Cobertura", 9.0, 3.0, "Cobertura")
    e = Edificio(NOME_UNF, "Residencial", pavimentos=[fund, piso1, piso2, cob])
    _pilares(e, fund, cob)
    _vigas(piso1, so_borda=False, alvenaria=True)
    _nervuradas_uni(e, piso1, FUROS_UNI, CAPITEIS_UNI)
    _vigas(piso2, so_borda=False, alvenaria=True)
    _trelicadas(e, piso2, FUROS_TRELICADA_UM_LADO)
    _vigas(cob, so_borda=False, alvenaria=False)
    _cobertura(cob)
    _fundacoes(e, fund)
    vento_padrao(e)
    return e


def obra_lajes_uni_bi() -> Edificio:
    """VI.11e3r: apoios de unidirecional com bidirecional, com a carga comum (Piso 1) e com a pesada (Piso 2)."""
    fund = Pavimento("Fundação", 0.0, 0.0, "Fundação")
    piso1 = Pavimento("Piso 1", 3.0, 3.0, "Tipo")
    piso2 = Pavimento("Piso 2", 6.0, 3.0, "Tipo")
    cob = Pavimento("Cobertura", 9.0, 3.0, "Cobertura")
    e = Edificio(NOME_UNB, "Residencial", pavimentos=[fund, piso1, piso2, cob])
    _pilares(e, fund, cob)
    for piso, cargas in ((piso1, "Piso 1"), (piso2, "Piso 2 pesado")):
        _vigas(piso, so_borda=False, alvenaria=True)
        _nervuradas_uni_e_bi(e, piso, cargas)
    _vigas(cob, so_borda=False, alvenaria=False)
    _cobertura(cob)
    _fundacoes(e, fund)
    vento_padrao(e)
    return e


def obra_lajes_furo_borda() -> Edificio:
    """VI.11e3t: furos encostados na viga ou perto dela nos quatro sistemas de laje."""
    fund = Pavimento("Fundação", 0.0, 0.0, "Fundação")
    pisos = [Pavimento(f"Piso {k}", 3.0 * k, 3.0, "Tipo") for k in (1, 2, 3)]
    cob = Pavimento("Cobertura", 12.0, 3.0, "Cobertura")
    e = Edificio(NOME_FBO, "Residencial", pavimentos=[fund, *pisos, cob])
    _pilares(e, fund, cob)
    for piso, lajes in zip(pisos, (_nervuradas, _nervuradas_uni, _trelicadas)):
        _vigas(piso, so_borda=False, alvenaria=True)
        lajes(e, piso, FUROS_BORDA[piso.nome])
    _vigas(cob, so_borda=False, alvenaria=False)
    _cobertura(cob, FUROS_BORDA[cob.nome])
    _fundacoes(e, fund)
    vento_padrao(e)
    return e


def obra_lajes_justapostas(sonda: bool = False) -> Edificio:
    """VI.11e5: um piso treliçado com vigotas justapostas e a Cobertura maciça; `sonda`, dois pisos com os `VAOS_SONDA`."""
    fund = Pavimento("Fundação", 0.0, 0.0, "Fundação")
    piso1 = Pavimento("Piso 1", 3.0, 3.0, "Tipo")
    pisos = [(piso1, JUSTAPOSTAS)]
    if sonda:
        pisos = [(pav, {(x0, y0): {1: a / 100, 6: b / 100} for (x0, y0, _x1, _y1), (a, b) in zip(_paineis(), VAOS_SONDA[pav.nome])})
                 for pav in (piso1, Pavimento("Piso 2", 6.0, 3.0, "Tipo"))]
    cob = Pavimento("Cobertura", 3.0 * (len(pisos) + 1), 3.0, "Cobertura")
    e = Edificio(NOME_JUS_SONDA if sonda else NOME_JUS, "Residencial", pavimentos=[fund, *(p for p, _v in pisos), cob])
    _pilares(e, fund, cob)
    for pav, vaos in pisos:
        _vigas(pav, so_borda=False, alvenaria=True)
        _trelicadas_justapostas(e, pav, vaos)
    _vigas(cob, so_borda=False, alvenaria=False)
    _cobertura(cob)
    _fundacoes(e, fund)
    vento_padrao(e)
    return e


def projeto_lajes(uni: bool = False, uni_furo: bool = False, justapostas: bool = False, sonda: bool = False,
                  uni_bi: bool = False, furo_borda: bool = False) -> Projeto:
    if furo_borda:
        e = obra_lajes_furo_borda()
    elif uni_bi:
        e = obra_lajes_uni_bi()
    else:
        e = obra_lajes_justapostas(sonda) if justapostas or sonda else obra_lajes_uni_furo() if uni_furo else obra_lajes_uni() if uni else obra_lajes()
    proj = Projeto(obra=Obra("Obra-padrão de lajes especiais (validação TQS)"), edificios=[e])
    proj.criterios.append(Criterio("analise_acoes_horizontais", 1.0, "edifício", e.id))
    proj.criterios.append(Criterio("els_fator_modulo", 1.1, "edifício", e.id))          # como o TQS (D-2603)
    return proj


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if not a.startswith("--")]
    uni, uni_furo, jus = "--uni" in argv, "--uni-furo" in argv, "--justapostas" in argv
    sonda = "--justapostas-sonda" in argv
    uni_bi, furo_borda = "--uni-bi" in argv, "--furo-borda" in argv
    destino = Path(args[0]) if args else DESTINO_FBO if furo_borda else DESTINO_UNB if uni_bi else DESTINO_JUS_SONDA if sonda else DESTINO_JUS if jus else DESTINO_UNF if uni_furo else DESTINO_UNI if uni else DESTINO
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists():
        destino.unlink()
    print(f"Gravado: {arquivo.salvar(projeto_lajes(uni, uni_furo, jus, sonda, uni_bi, furo_borda), destino)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

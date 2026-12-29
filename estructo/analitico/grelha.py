"""K.3: gerador da grelha do pavimento do Modelo IV (docs/analise/MODELO-ANALITICO.md, seção 7). Sem Qt.

Uma grelha por ocorrência de planta (a ocorrência com exceção tem a sua, pela regra de `pavimento_tipo.ler`). Plana, na
cota da ocorrência, com os GL de grelha (UZ, RX, RY). Regras, cada uma da especificação aprovada (Q4: grelha isolada
depois do pórtico) e do mapa de calibração (G1, G2, G4, G5, G7 a G9, G11):
- barras de laje (maciça) nas linhas x = k·e e y = k·e (espaçamento G4, origem (0, 0) e ângulo 0, G5), recortadas pelo
  contorno da laje, pelos furos, pelas aberturas, pelas faixas das vigas e pelos pilares que apoiam a planta;
- a ponta que para na face de uma viga se prolonga até o eixo dela (nó da viga); a que para na face de um pilar sem
  viga ganha apoio próprio (G11); a que para no contorno sem viga, num furo ou numa abertura fica livre;
- largura tributária da barra: meio espaçamento de cada lado, ou a distância até o bordo quando ela é menor que o
  espaçamento (não há outra linha antes do bordo), medida na perpendicular pelo meio da barra;
- vigas no eixo analítico (alinhamento e excentricidade), com nós nas pontas, vértices, encontros, pontas das barras de
  laje e pilares nascendo nelas; no pilar, G7: nó e mola próprios de cada viga (critério ligado) ou nó comum no
  centroide do pilar, apoio simples (desligado); viga apoiada em viga sem engaste, rótula (D-51, como o pórtico);
- divisores de torção G1 (lajes) e G2 (vigas, ou `Viga.divisor_torcao`); conjunto de rigidez único "grelha".
- G12 (D-55): a barra de laje que chega a uma viga ganha nó na face; o trecho da face ao eixo tem as inércias à flexão
  divididas por `grelha_divisor_plastificacao` (motivo "malha_x_plastificada");
- K.3c (D-56): trecho sem laje de nenhum lado não vira barra; G11 com divisor em Z; laje rebaixada avisa (K3-REBAIXO).
- K.3d2 (D-94): G11 desligado leva a laje ao centroide do pilar (nó comum, apoio simples), por elo rígido (G14) ou barra
  plastificada (G13).
- K.3d7a: seção T das vigas (`grelha_secao_t`) com a mesa do pórtico (P11, item 14.6.2.2) e a torção da alma.
- K.3d8b (D-99): laje nervurada com fôrma bidirecional e vazios: linhas nas nervuras (a meio intereixo do centro de
  um vazio inteiro, a cada intereixo); barra com vazio ao lado é nervura (T escalada pela largura tributária, divisor
  de torção das nervuras), a outra é trecho maciço (retângulo, G1).
- K.3d6a (D-97): barra mais longa que `grelha_barra_maxima` (1 m) dividida em partes iguais.
- FR.4a (D-1065, D-1164): com `grelha_desnivel_engaste`, a laje com desnível em relação à do outro lado da viga fica
  articulada nela (até `grelha_desnivel_limite_articulado`) ou com engaste parcial δ (mola de Monforton e Wu).
Pendentes (K.3d), declarados como aviso no snapshot: G10, rebaixo fora do plano, transferência ao
pórtico, trecho maciço da nervurada em 4 nervuras e capitéis (NERVURA.DAT), lajes treliçadas. Cargas nas barras: `analitico.cargas` (K.4b2, D-59).
"""
from __future__ import annotations

import bisect
import dataclasses
import logging
import math
from collections import Counter, defaultdict
from dataclasses import replace

import numpy as np

from estructo import criterios as cr
from estructo.analitico import aco, articulacao, checagem, rampas
from estructo.analitico import apoio_da_peca as adp
from estructo.analitico import contrato as ct
from estructo.analitico import secao_peca as peca
from estructo.analitico.apoio_da_peca import MOTIVO_APOIO_DA_PECA
from estructo.analitico.portico import (_SOBREPOSICAO_MINIMA, ROTULA_Y, _abscissa, _acumulados, _deslocamento_lateral,
                                        _eixo_analitico, _encontros_de_vigas, _encontros_ligados, _ponto_em, entrada_no_pilar_declarado)
from estructo.geometria import nucleo
from estructo.geometria import poligonos as pg
from estructo.geometria import secoes as sec
from estructo.geometria import solidos
from estructo.geometria.solidos import caixa_do_pilar
from estructo.fundacoes import kv_nspt
from estructo.modelo import ligacoes_pre_moldadas as lig
from estructo.modelo import requadros_na_planta as rp
from estructo.modelo import pavimento_tipo as pt
from estructo.modelo.apoio_no_lado import preso_no_lado
from estructo.modelo.conjuntos_metalicos import pilares_da_fundacao
from estructo.modelo.elementos import (APOIOS_PILAR, LAJES_DE_PAINEIS, TRABALHO_PILAR, excentricidade_do_trecho, recebe_no_x, secao_em,
                                       pendura_a_viga, secoes_ao_longo, so_compatibiliza, trechos_ao_longo, trechos_do_pilar)
from estructo.modelo.ids import ordem_estavel
from estructo.modelo.pre_moldado import e_pre_moldado, fck_final_da_peca

_LOG_GRELHA = logging.getLogger(__name__)

# S.2b2b-4: viga a menos de ~0,006° de X ou Y (|cos·sen| ≤ 1e-4; arredondamento do desenho, como no LDF do Mod-Padrão,
# que o TQS grava a 0° ou 90°) usa a fórmula do G7; acima disso fica sem fórmula (D-183)
INCLINACAO_TOLERADA = 1e-4
SENO_QUASE_PARALELO = math.sin(math.radians(1.0))   # T.1b3 (D-796): lado até 1° da linha, para a distância mínima

GERADOR = "estructo.grelha 1 (K.3)"
CORPO = "1"
GL_GRELHA = (False, False, True, True, True, False)
_BASE_ELASTICA = ("base_elastica", "base_elastica_kv", "base_elastica_tensao_admissivel", "base_elastica_nspt")
MOTIVO_LAJE_NA_FUNDACAO = "apoio_laje_fundacao"   # D-4281: G11 da laje no bloco ou no topo da sapata
MOTIVO_BASE_ELASTICA = "apoio_base_elastica"      # BE.1 (D-2090): mola do solo sob a laje (BEL do TQS)


# m (D-2945): o nó do apoio G11 é o da face do pilar; no pilar girado, com a planta gravada em cm de 4 a 6 casas, ele pode
# ficar alguns micrômetros fora dela (P36 da OBRA-10 limpa: 1,004 µm), e a corda do pilar não era achada
NO_NA_FACE = 1e-5


def area_de_influencia(lados) -> float:
    """BE.4 (D-2092): área de influência (m²) de um nó da malha da laje: metade das barras de cada uma das duas
    famílias de linhas que chegam ao nó, multiplicadas (nó interno de malha s × s: s²; na borda, a metade).
    `lados` = [(cos, sen, comprimento)] das barras de laje no nó."""
    if not lados:
        return 0.0
    ux, uy, _ = lados[0]
    a = sum(c for x, y, c in lados if abs(x * ux + y * uy) >= math.sqrt(0.5)) / 2.0
    b = sum(c for x, y, c in lados if abs(x * ux + y * uy) < math.sqrt(0.5)) / 2.0
    return a * b


def lados_ate_a_borda(lados, na_borda, grau) -> list[tuple[float, float, float]]:
    """SE.4 (D-2810): o nó vizinho na borda, ponta de linha, não tem mola: a faixa de solo dali é toda do último nó da malha, e a barra
    que chega nele conta inteira, não pela metade. A soma das áreas é a da laje. `lados` = [(cos, sen, comprimento, outro nó)];
    `na_borda`: nó → está no contorno; `grau`: nó → {laje: barras}."""
    return [(ux, uy, 2.0 * c if na_borda[outro] and max(grau[outro].values()) < 3 else c) for ux, uy, c, outro in lados]


def matriz_das_molas(molas, acopladas=()) -> np.ndarray:
    """A rigidez 6 × 6 do vínculo (GLS), com os termos cruzados dos dois lados."""
    k = np.zeros((6, 6))
    for g, v in molas:
        k[ct.GLS.index(g), ct.GLS.index(g)] += v
    for a, b, v in acopladas:
        i, j = ct.GLS.index(a), ct.GLS.index(b)
        k[i, j] += v
        k[j, i] += v
    return k


def molas_da_matriz(k: np.ndarray, gls=ct.GLS) -> tuple[tuple, tuple]:
    """(molas, acopladas) do vínculo com a rigidez `k` (6 × 6), só nos graus `gls`."""
    ids = [ct.GLS.index(g) for g in gls]
    return (tuple((ct.GLS[i], float(k[i, i])) for i in ids if k[i, i] > 1e-9),
            tuple((ct.GLS[i], ct.GLS[j], float(k[i, j])) for n, i in enumerate(ids) for j in ids[n + 1:] if abs(k[i, j]) > 1e-9))


def solo_no_mestre(molas, ponto) -> tuple[tuple, tuple]:
    """SE.4a2 (D-2817): (molas, acopladas) no nó mestre, em `ponto`, das molas dos nós ligados a ele por elo rígido, na mesma cota.
    `molas` = [(x, y, k)], k a mola vertical do solo ou a matriz 6 × 6 do nó (SE.5). Pequenos giros: K = Σ Tᵀ·k·T, com u = U + θ × d."""
    soma = np.zeros((6, 6))
    for x, y, k in molas:
        dx, dy = x - ponto[0], y - ponto[1]
        t = np.eye(6)
        t[0, 5], t[1, 5], t[2, 3], t[2, 4] = -dy, dx, dy, -dx
        soma += t.T @ (k if isinstance(k, np.ndarray) else matriz_das_molas((("UZ", k),))) @ t
    return molas_da_matriz(soma)


LIVRE = (False,) * 6
UZ = (False, False, True, False, False, False)
SENO_MINIMO = math.sin(math.radians(10))   # abaixo de 10° entre a linha da malha e a viga, não prolonga
LARGURA_RETANGULO = 0.12   # m, a partir dela a vigota de vão maciço é retângulo, sem mesa, no .GRE do TQS V26 (D-2632)
# D-3373 (sonda EST-OP-LAJES-JUSS, TQS V26): sobra de uma vigota junto da viga, em m. A de 0,11 é a T corrente; as de 0,10 e de 0,13 em diante, retângulo.
# Os limites entre as medidas são hipótese
SOBRA_CORRENTE = (0.105, LARGURA_RETANGULO)
N_NO_LIMITE_EM_T = 4       # D-3373: com 0,12 m exatos por vigota, o vão de 4 é T; os de 1, 2 e 3 são retângulo
LINHA_NO_EIXO_DO_PILAR = 0.02  # m: do eixo do pilar ao nó da peça que recebe a linha da laje que passa nele (PRE.6b)
NO_JUNTO_DO_APOIO = 0.01  # m: nó da peça que serve de ponto de apoio (PRE.6b); mais perto que isso, a barra entre os dois seria curta demais
FATOR_E_RIGID = 10.0     # material RIGID do .GRE do TQS V25: E e G 10 vezes os do concreto (D-2419)
LADO_RIGID = 1.0         # m, seção 1 do .GRE do TQS V25 (barras RIGID): 1 × 1 m (D-2419)
CONJUNTO = "grelha"
MOTIVO_CANTO_NO_DA_VIGA = "laje_canto_pilar_no_da_viga"   # D-2369: elo do nó da viga ao centro do pilar
CORDA_MINIMA_NO_PILAR = 0.01                                       # m, D-3891: a linha que só raspa a quina do pilar não apoia nele
PONTAS_NO_TRECHO = 3.0                                      # D-3891: trecho da face do pilar ao eixo da viga, em pontas, que cabe a ponta própria
MOTIVO_ATE_PILAR = "laje_alem_do_eixo_ate_pilar"          # D-2405: elo da face do pilar girado ao apoio da viga
DIVISOR_BARRA_DE_BORDA = 20.0   # D-3128: malha da maciça ÷ largura da barra da borda com a nervurada
TOL_BORDA_ARTICULADA = 0.03   # m, D-3170: do nó da ponta da barra ao lado articulado da laje
TOL_FACE_DA_FAIXA = 0.005  # m, D-4286: vértices do contorno na mesma borda
TOL_LADO_LIVRE = 0.001    # m, D-4284: do ponto ao lado livre da laje, e do lado livre à face da viga
TOL_BORDA_COMUM = 0.005   # m, entre a ponta da linha e a borda comum das duas lajes
LASCA_SOLTA = 0.05     # m: grupo de barras de laje solto e menor que isso é cunha da geometria (D-1425)
CELULA_RENTE = 0.06      # m: centro da célula sem fôrma junto do contorno, entre os 5,4 cm (sem linha) e os 6,4 cm (com linha) lidos no TQS (D-3015)
SAIDA_DO_PILAR = 0.005   # m: laje além da face oposta para a linha atravessar o pilar; o menor lido no TQS é 9 mm (D-3016)
JUNTO_DO_APOIO = 0.01    # m: a linha que cruza a viga dentro do pilar até aqui do apoio usa o nó dele (5 a 8 mm no TQS, D-2125)
CRUZ_NO_FIM_DA_PONTA = 0.002   # m, D-2993: na OBRA-8 o .GRE do TQS guarda o nó no cruzamento a 1,00 e a 1,17 cm da face do
#                                pilar (o fim da ponta de 1 cm) e não a 0,23, 0,73, 1,77 e 2,77 cm
FURO_ENCOSTADO = 0.005  # m, da face da viga ao furo: até aí está encostado (D-3513, como em `portico`)
LASCA_NA_QUINA = 0.20  # m: teto do grupo solto dentro da quina de duas vigas (D-3857; 0,074 na OBRA-6)
CORDA_DA_QUINA = 0.25  # D-3856: a linha com até esta fração da corda da outra só raspa a quina do pilar (0,18 na OBRA-6)
TRECHO_ISOLADO = 1.0   # m: trecho reto de laje sem cruzamento, preso entre furos, sai da grelha (D-2056)
MOTIVO_MESMO_EIXO = "vigas_no_mesmo_eixo"             # D-2981: nó comum de duas vigas quase no mesmo eixo
APOIOS_JUNTOS = 0.005    # m: apoios de duas vigas no mesmo pilar até esta distância são um nó só (D-2981)
EIXOS_VIZINHOS = 0.05   # m: vigas com os eixos até aqui disputam a mesma ponta de laje (D-2980)
TOCO_NA_LARGA = 0.05    # m: linha do maciço que acaba no pilar a até isso do eixo da nervura larga não existe (D-3172)
TRECHO_MINIMO = 0.001  # m: trecho da linha da malha dentro da laje abaixo disso é lasca da geometria (BOT.2)
_CRITERIOS = ("articulacao_trecho_viga", "grelha_espacamento_macica", "grelha_divisor_torcao_lajes", "grelha_divisor_torcao_vigas",
              "grelha_apoio_elastico_independente", "grelha_redmol", "grelha_lepmol", "grelha_plastifica_lajes_vigas",
              "grelha_divisor_plastificacao", "grelha_comprimento_plastificado", "grelha_nervurada_plastifica_extremos", "grelha_viga_apoiada_continua", "grelha_ponta_plastificada_barra_propria", "grelha_linha_na_face_viga_sai", "grelha_apoio_laje_pilar_independente", "grelha_plastifica_lajes_pilar",
              "grelha_pilar_sem_viga_no_centroide", "grelha_linha_atravessa_pilar_no_centroide",
              "grelha_laje_no_pilar_antes_da_viga", "grelha_vigota_atravessa_pilar", "grelha_travamento_solto_no_pilar",
              "grelha_laje_na_viga_do_contorno", "grelha_vigas_no_mesmo_eixo_nos_comuns", "grelha_rampa_separada_da_viga",
              "grelha_base_elastica_volta_as_vigas", "grelha_cruzamento_junto_viga_sem_no", "grelha_cruzamento_dentro_da_viga",
              "grelha_cruzamento_toco_pilar_viga", "grelha_pilar_circular_poligono",
              "grelha_transversal_ate_a_vigota", "grelha_vigota_solta_na_faixa_da_viga",
              "grelha_trelicada_faixa_curta_sem_barra", "grelha_trelicada_faixa_larga_transversais",
              "grelha_vigota_atravessa_pilar_decrescente",
              "grelha_comprimento_plastificado_pilar",
              "grelha_ponta_plastificada_pilar_g11", "grelha_ponta_g11_com_nervurada", "grelha_barras_rigidas_pilar", "grelha_folga_laje_viga", "grelha_secao_t", "grelha_mesa_capa_nervurada",
              "grelha_divisor_torcao_nervuras", "grelha_divisor_torcao_trelicadas", "grelha_espacamento_trelicada", "grelha_capitel_divisor_flexao", "grelha_capitel_divisor_torcao", "grelha_barra_maxima",
              "grelha_g11_fator_espessura", "grelha_g11_divisor_rotacao", "grelha_g11_divisor_z",
              "grelha_lance_fundacao", "grelha_origem_x", "grelha_origem_y", "grelha_distancia_contorno",
              "grelha_cruzamento_junto_face_todo_pilar", "grelha_cruzamento_na_ponta_do_pilar",
              "grelha_cruzamento_junto_face_linha_que_chega", "grelha_cruzamento_ponta_macica",
              "grelha_cruzamento_faixa_viga_obliqua",
              "grelha_cruzamento_face_planta_nervurada", "grelha_cruzamento_ponta_nervurada",
              "grelha_cruzamento_junto_pilar_nasce_laje",
              "grelha_nervurada_celula_borda_sem_linha", "grelha_nervura_mesa_minima_intereixo",
              "grelha_nervura_mesa_maxima_intereixo", "grelha_elo_elastico_tqs",
              "grelha_cruzamento_ponta_capitel",
              "grelha_capitel_celula_de_entrada", "grelha_capitel_macica_divisor_flexao",
              "grelha_capitel_macica_divisoes", "grelha_furo_sem_linha_na_borda", "grelha_bordo_livre_tqs", "vigas_canto_desenhado_liga",
              "portico_vigas_sem_contato_soltas", "portico_vigas_sem_contato_folga",
              "grelha_laje_ate_o_furo_encostado",
              "grelha_distancia_face_viga", "grelha_toco_junto_ao_pilar", "grelha_toco_folga_face_oposta", "grelha_trecho_rigido_vigas", "grelha_trecho_rigido_fracao_h", "grelha_trecho_rigido_h_maior", "grelha_apoio_alem_do_desenho", "grelha_apoio_fim_trecho_rigido",
              "grelha_laje_cruza_viga_no_pilar", "grelha_malha_dentro_do_pilar", "grelha_laje_corta_canto_pilar",
              "grelha_linha_na_face_atravessa_pilar", "grelha_laje_apoia_na_fundacao",
              "grelha_laje_alem_do_eixo_ate_pilar", "grelha_alem_do_eixo_sem_circular", "grelha_face_no_apoio_mais_perto", "grelha_linha_passa_viga_junto_do_pilar", "grelha_inercia_nervura_tabela",
              "grelha_nervurada_celula_inteira_na_borda",
              "grelha_excentricidade_trechos",
              "grelha_precisao_nos", "grelha_distancia_estacoes_viga", "grelha_trelicada_alma_retangular", "grelha_divisor_plastificacao_trelicada",
              "grelha_comprimento_plastificado_trelicada", "grelha_trelicada_travamentos",
              "grelha_trelicada_macico_do_buraco", "grelha_trelicada_macico_cortes_dos_blocos",
              "grelha_trelicada_furo_no_bloco", "grelha_trelicada_sobra_no_furo",
              "grelha_trelicada_tira_do_shaft", "grelha_trelicada_nervura_do_shaft",
              "grelha_base_elastica_prof_nspt", "grelha_base_elastica_correlacao_kv",
              "grelha_base_elastica_faixa_nspt", "grelha_base_elastica_tensao_nspt",
              "grelha_trelicada_travamento_folga_min", "grelha_trelicada_travamento_degraus",
              "grelha_trelicada_travamento_degrau_ponta", "grelha_trelicada_travamento_ate_a_viga",
              "grelha_trelicada_transversais", "grelha_trelicada_faixa_borda", "grelha_trelicada_largura_faixa_borda",
              "grelha_divisor_plastificacao_borda_trelicada", "grelha_nervurada_faixa_borda",
              "grelha_nervurada_faixa_borda_vazio_medio",
              "grelha_nervurada_faixa_larga_tqs", "grelha_nervurada_linha_pilar_tqs",
              "grelha_nervurada_uni_faixas_tqs", "grelha_nervurada_uni_macicos_tqs", "grelha_nervurada_bi_furo_tqs",
              "grelha_nervurada_bi_particao_furos", "grelha_nervurada_linha_na_viga_de_borda",
              "grelha_trelicada_borda_estreita_tqs", "grelha_trelicada_toco_viga_vigota",
              "grelha_trelicada_transversal_borda", "grelha_trelicada_reducao_transversal_borda",
              "grelha_capitel_malha_tqs", "grelha_nervurada_celulas_tqs", "grelha_laje_no_g7_da_viga",
              "grelha_largura_faixa_malha", "grelha_largura_secao_malha", "grelha_g11_faixa_nervurada_secao",
              "grelha_mola_secao_varia_tqs", "grelha_nervura_ate_a_face", "grelha_desnivel_engaste",
              "grelha_desnivel_limite_articulado", "grelha_desnivel_fator_engaste",
              "lajes_trelicada_largura_vigota", "lajes_enchimento_altura_vigota", "grelha_engaste_parcial_vigas")


def fator_com_engaste_parcial(fi: float, trecho: float, vao: float, delta: float) -> float:
    """FR.4a (procedimento França 9504, D-1065, D-1164): fator da inércia à flexão do trecho da face ao eixo da viga
    (comprimento `trecho`, fator atual `fi`) com uma mola de rotação em série que dá à ponta da laje o fator de
    engastamento `delta` (0 < δ < 1).

    Fator de fixação de Monforton e Wu (G. R. Monforton e T. S. Wu, «Matrix analysis of semi-rigidly connected
    frames», J. Struct. Div. ASCE 89 (ST6), 1963): δ = 1 / (1 + 3·E·I / (K·L)), logo a mola é
    K = 3·E·I·δ / (L·(1 − δ)), com L o vão da linha de laje. Com essa mola, a viga biapoiada-engastada de vão L sob
    carga uniforme q tem no apoio M = δ·q·L²/8 (compatibilidade de rotação no apoio: q·L³/(24EI) − M·L/(3EI) = M/K).
    As flexibilidades em série sob momento constante (Ghali, Neville e Brown, *Structural Analysis*, 6.ª ed., cap. 6)
    dão o fator equivalente do trecho: trecho/(E·I·f_eq) = trecho/(E·I·fi) + 1/K, ou seja,
    f_eq = trecho / (trecho/fi + L·(1 − δ)/(3·δ))."""
    if delta >= 1.0 or trecho <= 0.0 or vao <= 0.0:
        return fi
    return trecho / (trecho / fi + vao * (1.0 - delta) / (3.0 * delta))


# Linha de laje que chega a uma viga perto de uma estação já existente usa o nó dela: D-1224 (3 mm, sistema mal
# condicionado), D-1434 (1 cm, OBRA-9 Superior) e VI.11z17 (D-2350): critério `grelha_distancia_estacoes_viga`, 4 mm
# como o TQS V26, que guarda nós da viga a 5 mm (obra-padrão, Piso 2, V8 em y = 2,800 e 2,805).
# AT.2c (D-2295): distância entre a ponta da barra de viga e a estação do pilar para a ponta contar como apoio no pilar
TOL_PONTA_PILAR = 0.005


# VI.10b (D-1222, hipótese): a fôrma importada do TQS chega com o ângulo arredondado na gravação (89,999° numa obra
# real); até 0,01° dos eixos da planta conta como nos eixos (desvio de 0,17 mm por metro, abaixo da precisão da obra).
TOL_ANGULO_FORMA = 0.01


def _nos_eixos(angulo: float) -> bool:
    """Fôrma a 0°, 90°, 180°… da planta, dentro de TOL_ANGULO_FORMA graus."""
    return abs(angulo - 90.0 * round(angulo / 90.0)) <= TOL_ANGULO_FORMA


def _lances_na_planta(prismas: list, pilar) -> list:
    """Os prismas do pilar com o lance de cima terminando na planta em que o pilar morre. O topo do pilar acompanha a viga
    ou a laje mais alta que chega nele (T.10h, `Pilar.desnivel_topo`), acima ou abaixo da planta; as molas G7 e o lance
    da grelha continuam medidos até a planta, como antes da T.10h e como no TQS (achado da VI.10 na OBRA-3, 06/12/2026:
    o P2 terminando em 14,25 com o piso em 13,95 ficava sem lance abaixo, K3-G7-SEM-LANCE)."""
    desn = float(getattr(pilar, "desnivel_topo", 0.0) or 0.0)
    if abs(desn) <= pg.TOL or not prismas:
        return prismas
    topo = max(pr.z1 for pr in prismas)
    return [dataclasses.replace(pr, z1=pr.z1 + desn) if abs(pr.z1 - topo) <= pg.TOL else pr for pr in prismas]



def _apoio_elastico_na_planta(p) -> bool:
    """IP.1 (D-1370): apoio na planta com as molas digitadas (vínculo elástico); o de vínculo dos critérios é a viga
    apoiada direto na fundação (VI.10d9c, D-1674), que na grelha é apoio como um pilar."""
    return getattr(p, "apoio_na_planta", False) and str(getattr(p, "vinculo", "")).startswith("Elástico")

def _barras_da_faixa_larga(w: float, bw: float) -> list[tuple[float, float]]:
    """D-2995: (centro a partir da face, largura) das barras maciças da faixa de borda de largura `w` da nervurada
    bidirecional: barras de 4·bw (bw médio da nervura) a partir da face da viga e o resto do lado do vazio; o resto
    menor que bw/2 entra na última barra."""
    larg = 4.0 * bw
    n = int(w / larg + 1e-6)
    resto = w - n * larg
    larguras = [larg] * n
    if n and resto < bw / 2:
        larguras[-1] += resto
    else:
        larguras.append(resto)
    saida, x = [], 0.0
    for b in larguras:
        saida.append((x + b / 2, b))
        x += b
    return saida


class _Gerador:
    def __init__(self, projeto, edificio, pavimento_id: str, ocorrencia: int, nivel: int = 0) -> None:
        from estructo.modelo import desnivel_do_nivel
        self.projeto, self.ed = projeto, edificio
        self.pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
        self.nivel = nivel                    # K.9a2 (D-112): 0 = a planta; n = só os elementos do nível auxiliar n
        self._das_rampas = rampas.grupo(edificio, pavimento_id, ocorrencia)      # D-2910: do nível auxiliar para a planta
        insts = edificio.instancias()
        idx = next(i for i, x in enumerate(insts) if x.pavimento_id == pavimento_id and x.indice == ocorrencia)
        self.inst, self.abaixo = insts[idx], (insts[idx - 1] if idx > 0 else None)
        # PG.74: o que o gerador ler da ocorrência ou da cota tem de entrar em `grelha_repetida.assinatura`
        self.k = ocorrencia
        self._ligacoes_pre: dict | None = None
        self._laje_na_peca: dict[tuple, int] = {}       # PRE.6b: (viga, nó do apoio) → para que lado dele a laje chega à peça
        self._bracos_da_peca: dict[str, dict] = {}      # PRE.6b: viga → {(s do apoio, lado): índice da barra rígida}
        self.z = self.inst.cota - desnivel_do_nivel(self.pav, nivel)
        self.par: dict[str, ct.Parametro] = {}
        for chave in _CRITERIOS:
            v = cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id, pavimento=pavimento_id)
            valor = v.valor if isinstance(v.valor, str) else float(v.valor)     # escolha (BE.4) fica texto
            self.par[chave] = ct.Parametro(chave, valor, v.escopo)
        self.par["G5_origem_angulo"] = ct.Parametro("G5_origem_angulo", (0.0, 0.0, 0.0), "padrão")
        self.par["G11_divisores"] = ct.Parametro(                    # dos critérios (D-186), como o TQS
            "G11_divisores", (self.p("grelha_g11_divisor_rotacao"), self.p("grelha_g11_divisor_z")),
            f"critérios ({self.par['grelha_g11_divisor_rotacao'].fonte}, {self.par['grelha_g11_divisor_z'].fonte})")
        self.par["P17_formulacao"] = ct.Parametro("P17_formulacao", "euler_bernoulli", "padrão")
        self.par["planta"] = ct.Parametro("planta", (pavimento_id, ocorrencia), "grelha da ocorrência")
        if nivel:
            self.par["nivel_auxiliar"] = ct.Parametro("nivel_auxiliar", nivel, "grelha do nível auxiliar (K.9a2, D-112)")
        # BOT.4 (D-1428): patamar sem apoio no nível, sustentado só pelos lances, fica fora da grelha do nível
        from estructo.analitico import escadas as _esc
        self._patamares_soltos = _esc.patamares_soltos(edificio, pavimento_id, ocorrencia) if nivel else {}
        self.e = self.p("grelha_espacamento_macica")
        self.o = (self.p("grelha_origem_x"), self.p("grelha_origem_y"))       # K.3d6b: origem da malha (G5)
        self.dmin = self.p("grelha_distancia_contorno")
        self.precisao = self.p("grelha_precisao_nos")
        self._grade: dict[tuple, list[str]] = defaultdict(list)                 # célula da precisão → nós
        self.independente = self.p("grelha_apoio_elastico_independente") >= 0.5
        self.g11 = self.p("grelha_apoio_laje_pilar_independente") >= 0.5
        self.nos: dict[str, dict] = {}
        self.barras: list[ct.BarraAnalitica] = []
        self._ids_barras: set[str] = set()
        self.secoes: dict[str, ct.SecaoAnalitica] = {}
        self._largura_malha: dict[str, float] = {}        # D-1085: barra de laje → b da rigidez (espaçamento da malha)
        self._sem_no: set[tuple[float, float]] = set()   # D-3899: cruzamentos sem nó junto dos pilares
        self._com_nervuras: set[str] = set()             # D-3899: lajes com a malha das nervuras (na maciça é a D-3785)
        self.vinculos: dict[str, ct.Vinculo] = {}
        self.diag: list[ct.Diagnostico] = []
        self.material = f"C{edificio.fck_do_pavimento(self.pav):g}"
        self._fck_da_laje = self.fcks_das_vigotas()       # PRE.8e: laje → fck, quando não é o do pavimento
        self.pilares: list[tuple] = []        # (pilar, polígono, centroide) dos que apoiam a planta
        self.leitura: dict[str, object] = {}   # pilar → leitura na planta de referência (vínculo e molas, S.2b2b)
        self.vigas: list[tuple] = []          # (viga, resolvida, eixo analítico)
        self.estacoes: dict[str, list] = defaultdict(list)   # viga → [(s, tipo, dado)]

    def p(self, chave):
        return self.par[chave].valor

    def _ordem_barra(self, b) -> tuple:
        """A2 (revisão do código, 10/12/2026): barras do snapshot pela geometria (pontas e tipo), não pelo id, que leva o
        do elemento: quem percorre `snap.barras` soma na mesma ordem com quaisquer ids."""
        return (tuple(sorted((tuple(self.nos[b.no_i]["xyz"]), tuple(self.nos[b.no_j]["xyz"])))), b.tipo, b.id)

    def aviso(self, codigo, msg, ident=""):
        self.diag.append(ct.Diagnostico("aviso", codigo, msg, ident))

    def erro(self, codigo, msg, ident=""):
        self.diag.append(ct.Diagnostico("erro", codigo, msg, ident))

    # --- nós, seções e barras --------------------------------------------------------------------------------------
    def no(self, x, y, origem: ct.OrigemAnalitica, apoio: str = "") -> str:
        """Nó da grelha; `apoio` separa os nós coincidentes de apoios independentes (G7, G11)."""
        ident = self._no_proximo(x, y, apoio)
        if ident is None:
            chave = (ct.arred(x), ct.arred(y), ct.arred(self.z), CORPO, apoio)
            ident = ct.id_curto("N", *chave)
            if ident not in self.nos:
                self.nos[ident] = {"xyz": chave[:3], "origem": [], "apoio": apoio}
                if self.precisao > 0.0:
                    self._grade[(apoio, math.floor(x / self.precisao), math.floor(y / self.precisao))].append(ident)
        if origem not in self.nos[ident]["origem"]:
            self.nos[ident]["origem"].append(origem)
        return ident

    def _no_proximo(self, x, y, apoio) -> str | None:
        """K.3d6b (CRITGRE, precisão para igualar nós 2 mm, D-97): o nó existente do mesmo apoio mais próximo, a menos
        da precisão (estritamente), ou None. Busca nas 9 células vizinhas da grade de lado igual à precisão. O nó
        fundido fica com as coordenadas do primeiro ponto criado (a fusão depende da ordem de geração, que é fixa)."""
        if self.precisao <= 0.0:
            return None
        i, j = math.floor(x / self.precisao), math.floor(y / self.precisao)
        melhor = None
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                for ident in self._grade.get((apoio, i + di, j + dj), ()):
                    if ident not in self.nos:                  # nó que saiu da grelha (o canto do radier)
                        continue
                    q = self.nos[ident]["xyz"]
                    d = math.hypot(q[0] - x, q[1] - y)
                    if d < self.precisao - 1e-12 and (melhor is None or d < melhor[0]):
                        melhor = (d, ident)
        return None if melhor is None else melhor[1]

    def secao(self, b, h) -> str:
        ident = ct.id_curto("S", "retangular", ct.arred(b), ct.arred(h))
        if ident not in self.secoes:
            pr = sec.propriedades("retangular", {"b": b, "h": h})
            self.secoes[ident] = ct.SecaoAnalitica(ident, "Retangular", pr.area, pr.iy, pr.iz, pr.iyz, 0.0, pr.j,
                                                   pr.j_aproximado, (("b", ct.arred(b)), ("h", ct.arred(h))))
        return ident

    def fcks_das_vigotas(self) -> dict[str, float]:
        """PRE.8e (D-3310): a laje treliçada do edifício pré-moldado com vigota mais fraca que a capa trabalha com o fck da vigota."""
        if not e_pre_moldado(self.ed):
            return {}
        fck = float(self.ed.pre_moldado.laje.fck)
        if fck >= float(self.ed.fck_do_pavimento(self.pav)):
            return {}
        return {laje.id: fck for laje in self.pav.lajes if pt.ler(laje, self.pav.id, self.k).tipo == "Treliçada"}

    def barra(self, tipo, ni, nj, secao, material, origem, fj, *, lib_i=LIVRE, lib_j=LIVRE, largura=None,
              fi=1.0) -> None:
        if ni == nj:
            return
        if tipo == "grelha_laje" and origem and origem[0].elemento_id in self._fck_da_laje:
            material = f"C{self._fck_da_laje[origem[0].elemento_id]:g}"
        ident = ct.id_curto("B", tipo, [(o.elemento_id, o.ocorrencia, o.motivo) for o in origem], ni, nj)
        if ident in self._ids_barras:
            # D-2706: duas linhas da mesma laje a menos da precisão dos nós dão duas barras entre os mesmos nós; com o
            # mesmo id, os esforços de uma cobriam os da outra e o nó ficava sem equilíbrio
            repeticao = sum(b.no_i == ni and b.no_j == nj for b in self.barras)
            ident = ct.id_curto("B", ident, repeticao)
        self._ids_barras.add(ident)
        self.barras.append(ct.BarraAnalitica(
            ident, tipo, ni, nj, (0.0, 0.0, 1.0), secao, material, self.p("P17_formulacao"), lib_i, lib_j, None, None,
            None, None, ((CONJUNTO, (1.0, fi, fi, fj)),), "", tuple(origem),
            None if largura is None else ct.arred(largura)))

    def vinculo(self, no, origem, regra: ct.MolaLigacao | None, molas=None) -> None:
        ident = ct.id_curto("V", no)
        if regra is not None and any(a == "UZ" for a, _b, _k in regra.coeficientes):   # G7: Z vira mola
            self.vinculos[ident] = ct.Vinculo(ident, no, (False,) * 6, (), "regra (rigidez no G04)", True, (origem,),
                                              regra)
            return
        if molas is not None:             # S.2b2b: apoio elástico do pilar, molas digitadas (Z, rotação em X e em Y)
            mt, mr = molas
            self.vinculos[ident] = ct.Vinculo(ident, no, (False,) * 6, (("RX", mr), ("RY", mr), ("UZ", mt)),
                                              "kN/m e kN·m/rad", False, (origem,))
            return
        self.vinculos[ident] = ct.Vinculo(ident, no, UZ, (), "" if regra is None else "regra (rigidez no G04)",
                                          regra is not None, (origem,), regra)

    def lances(self, pilar, fundacao: bool = False) -> tuple[float | None, float | None]:
        """Comprimentos do lance do pilar logo abaixo e logo acima da cota da grelha (None se não há). Seção diferente
        acima (pilar que diminui ao subir): a fórmula medida no Mod-Padrão só tem seção constante (D-183). Hipótese
        conservadora adotada pela regra de não parar (D-473, 22/11/2026): o lance de cima não entra, como no topo do
        pilar medido no CT-D1 (Σ = 1/L do lance de baixo, com a seção de baixo): o apoio fica menos rígido, o que
        aumenta o momento positivo dos vãos e a flecha (lado da segurança para o dimensionamento das vigas e lajes);
        aviso K3-MOLA-SECAO-VARIA na Central."""
        if getattr(pilar, "apoio_na_planta", False) and not self.nivel:
            # VI.10d9c (D-1674, hipótese): a fundação sob a viga, sem pilar, é como um pilar que nasce no solo nesta
            # planta (T.1b3, D-794 item 4): lance fictício do pé-direito da planta abaixo; na mais baixa, o de 1,0 m
            # (S.3c-3, D-183)
            baixo = [i.cota for i in self.ed.instancias() if i.cota < self.z - pg.TOL]
            return (self.z - max(baixo)) if baixo else self.p("grelha_lance_fundacao"), None
        abaixo = acima = None
        base = topo = None
        prismas = _lances_na_planta(solidos.solidos_do_pilar(self.ed, pilar), pilar)
        if self.nivel and not any(abs(pr.z0 - self.z) <= pg.TOL or abs(pr.z1 - self.z) <= pg.TOL for pr in prismas) \
                and any(pr.z0 + pg.TOL < self.z < pr.z1 - pg.TOL for pr in prismas):
            # S.11b (D-1090, medido no .GRE da escada do Mod-Padrão no TQS V26: os 4 apoios do patamar a meia altura nos
            # pilares que o atravessam têm Z = E·A/2,80 e os giros com Σ = 2/2,80): no nível auxiliar que corta o lance
            # do pilar, o TQS usa as molas da planta, com os pés-direitos dela, e não os meios lances
            if pilar.id not in getattr(self, "_avisos_nivel_aux", set()):
                self._avisos_nivel_aux = getattr(self, "_avisos_nivel_aux", set()) | {pilar.id}
                self.aviso("K3-MOLA-NIVEL-AUX", f"{pilar.nome}: o nível auxiliar corta o lance; molas com os lances "
                           "da planta, como o TQS (D-1090; G11 por extensão, hipótese)", pilar.id)
            z, nivel = self.z, self.nivel
            self.z, self.nivel = self.inst.cota, 0
            try:
                return self.lances(pilar, fundacao)
            finally:
                self.z, self.nivel = z, nivel
        for pr in prismas:
            if abs(pr.z1 - self.z) <= pg.TOL:
                abaixo, base = pr.z1 - pr.z0, pr.contorno
            elif abs(pr.z0 - self.z) <= pg.TOL:
                acima, topo = pr.z1 - pr.z0, pr.contorno
        if abaixo is None and not self.nivel and pendura_a_viga(pilar):
            # D-3853 (OBRA-9, tirante P201 14 × 30 no FOR0005M.GRE do Superior, TQS V25): na viga que ele pendura, as molas
            # são as de um pilar que morre ali, com o pé-direito de baixo (T.1b2, adiante): iguais às do P14, 14 × 30, com
            # Z = E·A/3,63, e não com os 3,22 m do lance que sobe. Sem planta embaixo, fica o lance de cima
            abaixo, base, acima, topo = acima, topo, None, None
        if base is not None and topo is not None and not _mesmo_contorno(base, topo) \
                and self.p("grelha_mola_secao_varia_tqs") >= 0.5:
            # D-1086 (06/12/2026, A2 do CT-D4): medido no .GRE do Piso 3 do EST-CT-D4-P2 (TQS V26), P2 de 30 × 30 com 25 × 25
            # acima: as molas G7 (V1, V6) e G11 (laje) saem com Σ = 2/L e a seção de baixo, iguais às do pilar que não
            # muda de seção (KTZ = E·a²/L, KRX = 2·E·a⁴/12/L, KRY = 2·E·0,15·a³/12/L; laje 1151/304/14090 como no Tipo).
            # O lance de cima entra como se fosse igual ao de baixo, a regra da D-183; a D-473 fica no critério 0
            pass
        elif base is not None and topo is not None and not _mesmo_contorno(base, topo):
            self.aviso("K3-MOLA-SECAO-VARIA", f"{pilar.nome}: seção diferente acima da planta; mola do pilar só com o "
                       "lance de baixo (hipótese conservadora, D-473; a fórmula medida no TQS só tem seção constante, "
                       "D-183)", pilar.id)
            acima = None
        repeticoes = getattr(self.pav, "repeticoes", 1)
        if isinstance(repeticoes, int) and repeticoes > 1 and not self.nivel:
            # D1-4 do CT-D1 (D-183): a grelha do pavimento repetido é uma só, a da repetição típica: o TQS V26 usa o
            # pé-direito do tipo dos dois lados (Σ = 2/h), em qualquer ocorrência, e o pavimento acima da última não
            # entra. O lance de baixo da primeira ocorrência também vira h (o .LST só lista um pé-direito; hipótese)
            # D-2591 (VI.11b2c4): vale também para o pilar que morre na última ocorrência (P6 e P7 da
            # EST-OP-PROTENDIDAS-19V): na repetição típica ele continua, e a grelha é a mesma
            h = float(self.pav.pe_direito)
            continua = acima or (abaixo and self.abaixo is not None and self.abaixo.pavimento_id == self.pav.id)
            return (h if abaixo else None), (h if continua else None)
        mais_baixa = min((i.cota for i in self.ed.instancias()), default=self.z)
        if (fundacao and abaixo is None and abs(self.z - mais_baixa) > pg.TOL and not self.nivel
                and getattr(pilar, "nasce_em", "") == APOIOS_PILAR[0]):
            # T.1b3 (D-794 item 4, medido no GREFOR.LST do TQS V22, pilares vinculados no solo em plantas elevadas de
            # pé-direito 1,00 e 1,60): onde o pilar nasce no solo numa planta acima da mais baixa, o TQS usa um lance
            # fictício do pé-direito da planta abaixo e ignora o de cima (Σ = 1/pé-direito)
            prs = solidos.solidos_do_pilar(self.ed, pilar)
            primeiro = min(prs, key=lambda pr: pr.z0) if prs else None
            baixo = [i.cota for i in self.ed.instancias() if i.cota < self.z - pg.TOL]
            if primeiro is not None and baixo and primeiro.z0 - pg.TOL <= self.z < primeiro.z1 - pg.TOL:
                return self.z - max(baixo), None
        if (fundacao and abaixo is None and abs(self.z - mais_baixa) <= pg.TOL
                and getattr(pilar, "nasce_em", "") not in ("Viga", "Laje")):
            # S.3c-3 (D-183, hipótese medida no .GRE da Fundação do Mod-Padrão, 12 pilares; só G7): na planta mais baixa
            # do edifício, onde o pilar nasce (o primeiro lance começa nela, ou começa abaixo, no bloco ou na sapata, e a
            # atravessa), o TQS grava um lance fictício de 1,0 m abaixo e ignora o de cima (Σ = 1/1,0; Z = E·A/1,0).
            # O 1,0 m não tem critério conhecido. G11, nascimento em planta elevada e pilar sobre pilar seguem sem
            # fórmula (bloqueiam).
            prs = solidos.solidos_do_pilar(self.ed, pilar)
            primeiro = min(prs, key=lambda pr: pr.z0) if prs else None
            if primeiro is not None and primeiro.z0 - pg.TOL <= self.z < primeiro.z1 - pg.TOL:
                self.aviso("K3-G7-FUNDACAO", f"{pilar.nome}: nasce na fundação; molas G7 com o lance fictício de "
                           f"{self.p('grelha_lance_fundacao'):g} m abaixo, sem critério conhecido (hipótese "
                           "medida, D-183)", pilar.id)
                return self.p("grelha_lance_fundacao"), None
        if not self.nivel:
            # T.1b2 (D-794, hipótese medida no GREFOR.LST do TQS V22 de um edifício real): o TQS usa os pés-direitos das
            # plantas («pé direito do piso inferior/superior»), não o comprimento do lance; o pilar com a altura da
            # fundação (HFUN), mais longo embaixo, tem no TQS a mesma mola dos outros
            cotas = sorted({i.cota for i in self.ed.instancias()})
            baixo = [c for c in cotas if c < self.z - pg.TOL]
            cima = [c for c in cotas if c > self.z + pg.TOL]
            if abaixo is not None and baixo:
                abaixo = self.z - baixo[-1]
            if acima is not None and cima:
                acima = cima[0] - self.z
        return abaixo, acima

    def mola_g7(self, pilar, poli, r, eixo, s, *, da_fundacao: bool = False) -> ct.MolaLigacao:
        """S.2b2b-4 (D-183): molas G7 do apoio da viga no pilar, como o TQS V22 as grava no .GRE do Mod-Padrão
        (hipótese medida, 30 apoios conferidos na pasta privada; o CT-D1 confirma):
        - flexão da viga (giro em torno da horizontal perpendicular à viga): 4·E·(LEPMOL·bw)·d³/12·Σ(1/Lᵢ)/REDMOL,
          d = dimensão do pilar na direção da viga (pilar fictício da largura da viga, ajuda do V22 e D-183);
        - giro em torno do eixo da viga: 4·E·I·Σ(1/Lᵢ)/REDMOL, I do pilar inteiro em torno do eixo da viga (com
          REDMOL = 4, o do Mod-Padrão; a rodada D1-1 confirmou que o divisor é o REDMOL);
        - translação vertical: E·A/L do lance de baixo;
        Σ(1/Lᵢ) soma o lance de baixo e o de cima, quando o pilar continua. A largura do pilar fictício é
        Leqv = mín(LEPMOL·bw; largura do pilar no apoio) (CT-D1-0, GREFOR.LST lista Leqv, Lapo e Capo por apoio).
        Viga inclinada em pilar retangular e pilar circular pelas cordas (S.3c-2, D-794, `_mola_g7_inclinada` e
        `_mola_g7_circular`); pilar poligonal (L, U, T) pelo retângulo Capo × Lapo das cordas no apoio (D-375,
        `_mola_g7_cordas`); os giros vão aos eixos globais por
        K = k_t·t·tᵀ + k_n·n·nᵀ (t da viga, n perpendicular em planta).
        `da_fundacao` (D-2297): `poli` é o contorno do bloco ou da sapata, tomado como a seção do pilar."""
        lepmol, redmol = self.p("grelha_lepmol"), self.p("grelha_redmol")
        texto = "G7: pilar fictício da largura da viga (fórmula medida no Mod-Padrão, D-183; E do material, G04)"
        # o bloco tem sempre o lance fictício, também na planta que não é a mais baixa (hipótese: só a mais baixa foi medida)
        abaixo, acima = (self.p("grelha_lance_fundacao"), None) if da_fundacao else self.lances(pilar, fundacao=True)
        if not abaixo:
            self.aviso("K3-G7-SEM-LANCE", f"{pilar.nome}: sem lance abaixo da planta ou seção variando; mola G7 sem "
                       "fórmula", pilar.id)
            return ct.MolaLigacao(texto, lepmol, redmol)
        soma = 1.0 / abaixo + (1.0 / acima if acima else 0.0)
        if not da_fundacao and (nome := self.perfil_do_pilar(pilar)):
            return aco.mola_do_pilar(nome, self.leitura.get(pilar.id, pilar).angulo, soma, abaixo, redmol, "G7: pilar em perfil de aço (D-3072)")
        t = _direcao_em(eixo, s) or (1.0, 0.0)
        n = (-t[1], t[0])
        if not da_fundacao and getattr(self.leitura.get(pilar.id, pilar), "forma", "") == "Circular":
            return self._mola_g7_circular(pilar, poli, r, t, _ponto_em(eixo, s), soma, abaixo, texto, lepmol, redmol)
        inclinada = _inclinacao_no_retangulo(poli, t)
        if inclinada is not None:
            return self._mola_g7_inclinada(pilar, r, t, inclinada, soma, abaixo, texto, lepmol, redmol)
        cx, cy = pg.centroide(poli)
        locais = [((x - cx) * t[0] + (y - cy) * t[1], (x - cx) * n[0] + (y - cy) * n[1]) for x, y in poli]
        pr = sec.propriedades_poligono(locais)
        if not _eh_retangulo(poli):
            # D-375: pilar poligonal (L, U, T, polígono livre) pelo retângulo Capo × Lapo das cordas no apoio, simétrico
            # ou não. Conferido no TQS V26 em 29/11/2026 (EST-TESTE-VALIDACAO, GREFOR.LST): na L e na U o TQS grava
            # KRX ∝ Capo·Lapo³ e KRY ∝ Leqv·Capo³, com Lapo = espessura da lâmina do apoio (0,15 na alma da U, também
            # com a viga no eixo de simetria). A conta das cordas não depende do giro do conjunto
            return self._mola_g7_cordas(pilar, poli, r, t, _ponto_em(eixo, s), soma, abaixo, texto, lepmol, redmol,
                                        pr.iy)
        d = max(u for u, _w in locais) - min(u for u, _w in locais)
        largura = max(w for _u, w in locais) - min(w for _u, w in locais)
        k_t = 4.0 * pr.iy * soma / redmol                  # ∫w² dA: inércia em torno do eixo da viga
        k_n = 4.0 * _leqv(lepmol, r.b, largura) * d ** 3 / 12.0 * soma / redmol
        k_z = pr.area / abaixo
        c, s_ = t
        coef = (("RX", "RX", k_t * c * c + k_n * s_ * s_), ("RY", "RY", k_t * s_ * s_ + k_n * c * c),
                ("RX", "RY", (k_t - k_n) * c * s_), ("UZ", "UZ", k_z))
        coef = tuple((a, b, float(k)) for a, b, k in coef if abs(k) > 1e-15 or a == b)
        return ct.MolaLigacao(texto, lepmol, redmol, True, None, coef, self.material)

    def _mola_g7_inclinada(self, pilar, r, t, inclinada, soma, abaixo, texto, lepmol, redmol):
        """S.3c-2 (D-183, hipótese medida na V5 curva da Cobertura do Mod-Padrão, vigas a 5° e 175° do lado maior de um
        pilar 35 × 14): o TQS toma as dimensões do pilar divididas por cos φ (φ entre a viga e o lado do pilar mais
        próximo da direção dela): d_t = a_ao_longo/cos φ, d_n = a_através/cos φ (as cordas pelo centroide enquanto a
        reta sai pelos lados opostos). Giro em torno da viga 4·E·(d_t·d_n³/12)·Σ/REDMOL (∝ 1/cos⁴ φ no .GRE), flexão
        4·E·(LEPMOL·bw)·d_t³/12·Σ/REDMOL (∝ 1/cos³ φ), Z = E·A/L sem mudança. Só pilar retangular. T.1b2 (D-794): a
        corda que sai pelo lado vizinho também (a menor das duas saídas), medida no GREFOR.LST a 33,4°."""
        cos_phi, a_t, a_n = inclinada
        # S.2b2b (30/11/2026): a regra das cordas medida pela ponte no TQS V26 de 0° a 90° (0°, 5°, 33,44°, 45°, 60°,
        # 90°, pilar 50 × 20, EST-TESTE-MOLA-G7-ANG; pacote na pasta privada): Capo e Lapo pelas cordas, Leqv = mín(bw;
        # Lapo), KZ = E·A/L do lance de baixo, a 0,01 %; deixou de ser extrapolação
        # T.1b2 (D-794, medido no GREFOR.LST: P13 19 × 30 com a viga a 33,44°, Capo = 0,19/cos φ, Lapo = 0,19/sen φ): as
        # cordas pelo centroide também quando a reta sai pelos lados vizinhos (a menor das duas saídas)
        sin_phi = math.sqrt(max(0.0, 1.0 - cos_phi ** 2))
        d_t = min(a_t / cos_phi, a_n / sin_phi if sin_phi > 1e-12 else math.inf)
        d_n = min(a_n / cos_phi, a_t / sin_phi if sin_phi > 1e-12 else math.inf)
        k_t = 4.0 * (d_t * d_n ** 3 / 12.0) * soma / redmol
        k_n = 4.0 * _leqv(lepmol, r.b, d_n) * d_t ** 3 / 12.0 * soma / redmol   # Leqv = mín(bw; Lapo), medido de 0° a 90° (S.2b2b)
        k_z = a_t * a_n / abaixo
        c, s_ = t
        coef = (("RX", "RX", k_t * c * c + k_n * s_ * s_), ("RY", "RY", k_t * s_ * s_ + k_n * c * c),
                ("RX", "RY", (k_t - k_n) * c * s_), ("UZ", "UZ", k_z))
        coef = tuple((a, b, float(k)) for a, b, k in coef if abs(k) > 1e-15 or a == b)
        return ct.MolaLigacao(texto + "; viga inclinada: dimensões do pilar / cos φ", lepmol, redmol, True, None, coef,
                              self.material)

    def _mola_g7_circular(self, pilar, poli, r, t, ponto, soma, abaixo, texto, lepmol, redmol):
        """T.1b2 (D-794, hipótese medida no GREFOR.LST do TQS V22 de um edifício real, pilares Ø 30 e Ø 40): o pilar
        circular entra como o retângulo Capo × Lapo, Capo = corda do círculo ao longo do eixo da viga (2·√(R² − e²), e =
        distância do centro ao eixo), Lapo = diâmetro. Giro em torno da viga 4·E·(Capo·Lapo³/12)·Σ/REDMOL (não a inércia
        do círculo), flexão 4·E·Leqv·Capo³/12·Σ/REDMOL, Leqv = mín(LEPMOL·bw; Lapo); Z = E·A/L do polígono.
        D-4083 (FOR0003M a FOR0005M.GRE da OBRA-9, TQS V25, P26 Ø 40): com o polígono de 16 lados, a corda é a dele (0,263 a 14,8 cm do
        centro) e, com o eixo fora do círculo, as duas molas são as da inércia do polígono, 4·E·I·Σ (3883 tf·m nos nós 49 e 73)."""
        cx, cy = pg.centroide(poli)
        raio = _raio_do_circulo(poli)
        e = abs((ponto[0] - cx) * t[1] - (ponto[1] - cy) * t[0])
        if e >= raio - pg.TOL:
            # D-1526 (medido no FOR0004M.GRE do TQS V26 da OBRA-9, P26 Ø 40 na Superior): o eixo da V207 passa a 22,3 cm
            # do centro e o da V211 a 22,8 cm (fora do círculo, a largura da viga entra na seção); o TQS põe nos dois nós
            # de apoio a mesma mola do nó do centro (KRX = KRY = 4034 tf·m, KZ = 1,035e5 tf/m): Capo = Lapo = diâmetro
            self.aviso("K3-G7-CIRCULAR-FORA", f"{pilar.nome}: o eixo da viga passa fora do pilar circular (a largura "
                       "entra na seção); mola G7 com Capo = diâmetro, como o TQS (D-1526)", pilar.id)
            de_lado, e = len(poli) == 16, 0.0
        else:
            de_lado = False
        corda = cordas_no_apoio(poli, ponto, t) if len(poli) == 16 and not de_lado else None
        d_t = corda[0] if corda else 2.0 * math.sqrt(raio ** 2 - e ** 2)
        d_n = 2.0 * raio
        k_t = 4.0 * (d_t * d_n ** 3 / 12.0) * soma / redmol
        k_n = 4.0 * _leqv(lepmol, r.b, d_n) * d_t ** 3 / 12.0 * soma / redmol
        if de_lado:
            inercia = pg.area(poli) * raio ** 2 * (2.0 + math.cos(math.pi / 8)) / 12.0       # polígono regular de 16 lados
            k_t = k_n = 4.0 * inercia * soma / redmol
        k_z = pg.area(poli) / abaixo
        c, s_ = t
        coef = (("RX", "RX", k_t * c * c + k_n * s_ * s_), ("RY", "RY", k_t * s_ * s_ + k_n * c * c),
                ("RX", "RY", (k_t - k_n) * c * s_), ("UZ", "UZ", k_z))
        coef = tuple((a, b, float(k)) for a, b, k in coef if abs(k) > 1e-15 or a == b)
        return ct.MolaLigacao(texto + "; pilar circular: corda × diâmetro (D-794)", lepmol, redmol, True, None, coef,
                              self.material)

    def _mola_g7_cordas(self, pilar, poli, r, t, ponto, soma, abaixo, texto, lepmol, redmol, i_inteiro):
        """D-375 (29/11/2026; a forma da regra conferida no GREFOR.LST do TQS V26, a medida de Capo ainda não): pilar
        poligonal que não é retângulo nem círculo (L, U, T) entra como o retângulo
        Capo × Lapo medido no apoio, a mesma ideia das duas regras já medidas (o TQS lista Capo e Lapo por apoio no
        GREFOR.LST; D-794: círculo pela corda e pela largura; viga inclinada no retângulo pelas cordas):
        - Capo = corda do pilar sobre o eixo da viga que contém o ponto de apoio (a mais próxima, se o ponto cai num
          vão da U); é a lâmina em que a viga apoia;
        - Lapo = corda perpendicular à viga pelo meio dessa corda.
        Giro em torno da viga 4·E·(Capo·Lapo³/12)·Σ/REDMOL, flexão 4·E·Leqv·Capo³/12·Σ/REDMOL, Leqv = mín(LEPMOL·bw;
        Lapo), Z = E·A/L do pilar inteiro. Só a lâmina do apoio entra nos giros, e o giro em torno da viga fica
        limitado ao do pilar inteiro (`i_inteiro`, ∫w² dA nos eixos da viga): a mola nunca passa da do pilar inteiro (o
        momento positivo dos vãos e a flecha crescem; lado da segurança das vigas e lajes, como a D-473)."""
        cordas = cordas_no_apoio(poli, ponto, t)
        if cordas is None:
            self.aviso("K3-G7-POLIGONAL-FORA", f"{pilar.nome}: o eixo da viga não corta o pilar poligonal; mola G7 sem "
                       "fórmula (D-375), o solver bloqueia", pilar.id)
            return ct.MolaLigacao(texto, lepmol, redmol)
        d_t, d_n = cordas
        self.aviso("K3-G7-CORDAS", f"{pilar.nome}: mola G7 pelo retângulo Capo × Lapo = {d_t:.3f} × {d_n:.3f} m no "
                   "apoio da viga (regra medida no TQS V26, D-375)", pilar.id)
        k_t = 4.0 * min(d_t * d_n ** 3 / 12.0, i_inteiro) * soma / redmol
        k_n = 4.0 * _leqv(lepmol, r.b, d_n) * d_t ** 3 / 12.0 * soma / redmol
        k_z = pg.area(poli) / abaixo
        c, s_ = t
        coef = (("RX", "RX", k_t * c * c + k_n * s_ * s_), ("RY", "RY", k_t * s_ * s_ + k_n * c * c),
                ("RX", "RY", (k_t - k_n) * c * s_), ("UZ", "UZ", k_z))
        coef = tuple((a, b, float(k)) for a, b, k in coef if abs(k) > 1e-15 or a == b)
        return ct.MolaLigacao(texto + "; pilar poligonal: retângulo Capo × Lapo no apoio (D-375)", lepmol, redmol,
                              True, None, coef, self.material)

    def perfil_do_pilar(self, pilar) -> str:
        """MET.20b2: o perfil de aço do lance que chega à planta (ou sai dela)."""
        return aco.perfil_do_pilar(self.leitura.get(pilar.id, pilar), self.pav.id)

    def mola_g11_desligado(self, pilar, poli) -> ct.MolaLigacao:
        """S.2b2b-4 (D-183): com o G11 desligado, o nó da laje no centroide do pilar (D-94) tem no .GRE do Mod-Padrão
        os giros do pilar inteiro, 4·E·I·Σ(1/Lᵢ)/divisor (divisor de rotação G11 = 4), em X e Y globais, e Z preso
        (hipótese medida, "E E R")."""
        texto = "G11 desligado: giros do pilar inteiro no centroide (fórmula medida no Mod-Padrão, D-183)"
        div = self.p("G11_divisores")[0]
        abaixo, acima = self.lances(pilar)
        if not abaixo:                    # sem fórmula: o solver bloqueia (não vira apoio simples em silêncio)
            return ct.MolaLigacao(texto, 1.0, div)
        soma = 1.0 / abaixo + (1.0 / acima if acima else 0.0)
        if nome := self.perfil_do_pilar(pilar):
            return aco.mola_do_pilar(nome, self.leitura.get(pilar.id, pilar).angulo, soma, abaixo, div,
                                     "G11 desligado: pilar em perfil de aço (D-3072)", com_z=False)
        cx, cy = pg.centroide(poli)
        pr = sec.propriedades_poligono([(x - cx, y - cy) for x, y in poli])
        # vértices (x, y): iy = ∫y² (giro em torno de X), iz = ∫x² (em torno de Y), Iyz acoplado
        coef = (("RX", "RX", 4.0 * pr.iy * soma / div), ("RY", "RY", 4.0 * pr.iz * soma / div),
                ("RX", "RY", -4.0 * pr.iyz * soma / div))
        coef = tuple((a, b, float(k)) for a, b, k in coef if abs(k) > 1e-15 or a == b)
        return ct.MolaLigacao(texto, 1.0, div, True, None, coef, self.material)

    def modo_apoio(self, pilar) -> tuple[bool, bool, tuple | None]:
        """S.2b2b (print do TQS V22, Dados de pilares, aba Grelha/Pavimento; D-183): o vínculo do pilar é o modelo do
        apoio dele na grelha. Devolve (vigas independentes, lajes independentes, molas numéricas ou None).
        "Conforme critérios": G7 e G11 dos critérios; "Articulado": só UZ; "Elástico": molas do pilar (translação em Z,
        rotação em X e em Y). "Contínuo": um nó no centroide para vigas e lajes; "independente": um apoio por viga
        (e a laje na face)."""
        p = self.leitura.get(pilar.id, pilar)
        modo = p.vinculo
        if _apoio_elastico_na_planta(p):            # IP.1 (D-1370): vigas e lajes num nó, só as molas digitadas
            return False, False, (p.mola_translacao, p.mola_rotacao)
        if modo == "Conforme critérios":
            return self.independente, self.g11, None
        if modo == "Elástico independente":        # D-185 (TQS: molas bloqueadas na janela): G7 por viga
            return True, self.g11, None
        indep = modo.endswith("independente")
        molas = (p.mola_translacao, p.mola_rotacao) if modo.startswith("Elástico") else None
        if molas is not None and None in molas:
            molas = None                  # o cadastro recusa elástico sem molas (elementos, validação); por garantia
        if molas is not None:             # D-185 (CT-D1, D1-2): elástico contínuo, a laje continua com a mola G11
            return indep, self.g11, molas
        return indep, indep, molas

    def mola_calculada(self, pilar) -> bool:
        """G7 nas vigas e G11 nas lajes pela fórmula (D-183, D-186): "Conforme critérios" e, pela D-185, o elástico
        independente e a laje do elástico contínuo."""
        p = self.leitura.get(pilar.id, pilar)
        if _apoio_elastico_na_planta(p):            # IP.1 (D-1370): sem lance, sem G7 nem G11
            return False
        return p.vinculo in ("Conforme critérios", "Elástico independente", "Elástico contínuo")

    # --- elementos da ocorrência -----------------------------------------------------------------------------------
    def ler_pilares(self) -> None:
        nascem_aqui: set[str] = set()
        self._ler_pilares(nascem_aqui)
        # T.1b (D-793, hipótese): o pilar que nasce na planta em «Pilar, …» sobre outro que chega a ela (TQS
        # importado: P204 sobre o P4 na OBRA-5) é a continuação dele: a planta apoia só no de baixo; com os
        # dois, o nó do de cima ficava sem barra (K3-NO-SOLTO)
        chegam = [(p, poli) for p, poli, _c in self.pilares if p.id not in nascem_aqui]
        for item in [x for x in self.pilares if x[0].id in nascem_aqui]:
            pilar, poli, _c = item
            if pilar.nasce_em != APOIOS_PILAR[3]:
                continue                     # vinculado no solo: apoio próprio, mesmo junto de outro pilar
            # sobreposto de fato (o centroide de um dentro do outro ou, D-1420, área em comum: P702 sobre o P20 do
            # OBRA-7 com os centros fora), não só encostado (pilares justapostos)
            baixo = next((p for p, pb in chegam if pg.ponto_no_poligono(pg.centroide(poli), pb) == pg.DENTRO
                          or pg.ponto_no_poligono(pg.centroide(pb), poli) == pg.DENTRO
                          or pg.area_comum(poli, pb) > pg.TOL ** 2), None)
            if baixo is not None:
                self.pilares.remove(item)
                self.aviso("K3-SOBRE-PILAR", f"{pilar.nome}: nasce sobre o {baixo.nome}; a planta apoia só no "
                           f"{baixo.nome} (hipótese, D-793)", pilar.id)
        # D-1844 (OBRA-3 R02, Cobertura: o P801 inclinado chega no ponto do P108, como no TQS, barras 478 e 480 do
        # FOR0001.POR no mesmo par de nós): o inclinado que chega sobreposto a outro pilar se apoia na planta pelo nó
        # dele (o pórtico junta os nós pela posição); com os dois, o segundo apoio no mesmo ponto ficava sem barra
        # (K3-NO-SOLTO) e a grelha não montava
        from estructo.modelo.pilar_inclinado import eh_inclinado
        for item in [x for x in self.pilares if x[0].id not in nascem_aqui and eh_inclinado(self.leitura.get(x[0].id, x[0]))]:
            pilar, poli, _c = item
            outro = next((p for p, pb, _ in self.pilares if p.id != pilar.id and p.id not in nascem_aqui
                          and not eh_inclinado(self.leitura.get(p.id, p))
                          and (pg.ponto_no_poligono(pg.centroide(poli), pb) == pg.DENTRO
                               or pg.ponto_no_poligono(pg.centroide(pb), poli) == pg.DENTRO)), None)
            if outro is not None:
                self.pilares.remove(item)
                self.aviso("K3-SOBRE-PILAR", f"{pilar.nome}: inclinado chega sobre o {outro.nome}; a planta apoia só "
                           f"no {outro.nome} (D-1844)", pilar.id)

    def _ler_pilares(self, nascem_aqui: set[str]) -> None:
        for pilar in sorted(pilares_da_fundacao(self.ed, True), key=ordem_estavel):       # D-3146 e D-3430: com os pilares metálicos
            trechos = trechos_do_pilar(self.ed, pilar)
            if getattr(pilar, "apoio_na_planta", False):
                # IP.1 (D-1370): apoio elástico na planta, sem lance (fundação fictícia do TQS): apoia só ela
                if pilar.nasce_pavimento_id == self.pav.id and not self.nivel:
                    self._apoio_na_planta(pilar)
                continue
            if not trechos:
                continue
            # D-590: o lance fica guardado na ocorrência do topo dele (`TrechoPilar.topo`)
            chega = next((t for t in trechos if (t.topo.pavimento_id, t.topo.indice) == (self.pav.id, self.k)), None)
            if self.nivel:                    # K.9a2: apoia o nível só o lance que passa pela cota dele (como o pórtico)
                t = next((t for t in trechos if t.z0 + pg.TOL < self.z < t.z1 - pg.TOL), None)
                if t is None:
                    continue
                ref = (t.topo.pavimento_id, t.topo.indice)
            elif chega is not None:
                # D-3133: como no TQS, o pilar de compatibilização que morre na planta não apoia a grelha dela, a não
                # ser que uma viga o declare como apoio (D-3852)
                if chega is trechos[-1] and so_compatibiliza(self.pav, pilar):
                    self.aviso("K3-COMPATIBILIZACAO", f"{pilar.nome}: pilar de compatibilização que morre nesta planta não "
                               "apoia a grelha; ele só trabalha no pórtico (D-3133)", pilar.id)
                    continue
                if chega is trechos[-1] and self.pendurado(pilar):
                    self.aviso("K3-PILAR-PENDURA", f"{pilar.nome}: pilar «{pilar.trabalho}» que morre na viga desta planta; "
                               "a viga o segura e não se apoia nele" + (
                                   "" if pilar.trabalho == TRABALHO_PILAR[3] else "; como no TQS, a força dele não entra na grelha: os "
                                   "esforços desta viga têm de vir do pórtico") + " (D-3853)", pilar.id)
                    continue
                ref = (self.pav.id, self.k)                                  # chega de baixo: apoia a planta
            elif (trechos[0].base.pavimento_id, trechos[0].base.indice) == (self.pav.id, self.k) \
                    and (pilar.nasce_em not in ("Viga", "Laje") or pendura_a_viga(pilar)):       # D-3853: pendura a viga
                ref = (trechos[0].topo.pavimento_id, trechos[0].topo.indice)   # base na planta (fundação, bloco...)
                nascem_aqui.add(pilar.id)
            elif (trechos[0].base.pavimento_id, trechos[0].base.indice) == (self.pav.id, self.k):
                self.nascendo(pilar)
                continue
            else:
                continue
            p = pt.ler(pilar, *ref)
            lance = p.lance(ref[0])
            if lance is None:
                self.aviso("K3-SEM-ORIGEM", f"{pilar.nome}: sem lance na planta de referência, fora da grelha", pilar.id)
                continue
            if p.forma not in ("Retangular", "Circular") and not lance.poligono \
                    and not (lance.abas and p.forma in ("Em L", "Em U", "Em T")):          # K.2e1/K.2e3: têm contorno
                self.erro("K3-SECAO", f"{pilar.nome}: seção {p.forma} ainda sem contorno no gerador (MODELO-ANALITICO "
                          "11)", pilar.id)
                continue
            # D-1844: o lance que chega à planta apoia nela pelo corte do TOPO (no inclinado, o ponto da planta; antes
            # o pé do lance, e o P801 da OBRA-3 apoiava a V316 da Cobertura 1 m antes do ponto dele)
            chegando = not self.nivel and chega is not None and ref == (self.pav.id, self.k)
            poli = self.contorno_do_pilar(p, lance, topo=chegando)
            if p.vinculo == "Articulado independente":
                self.aviso("K3-APOIO-INDEPENDENTE", f"{pilar.nome}: articulado independente com a laje apoiada só em Z "
                           "na face do pilar (hipótese, D-185)", pilar.id)
            if p.vinculo == "Elástico independente":
                self.aviso("K3-ELASTICO-INDEPENDENTE", f"{pilar.nome}: apoio elástico independente com a mola G7 de "
                           "cada viga pela geometria (D1-2 do CT-D1); mola digitada ignorada e lajes com o G11 dos critérios "
                           "(hipótese, D-187)", pilar.id)
            if p.vinculo.startswith("Elástico") and (p.folga_positiva or p.folga_negativa):
                self.erro("K3-FOLGA", f"{pilar.nome}: apoio elástico com folga (gap) é não linear; o solver linear "
                          "não o resolve (G09)", pilar.id)
            self.leitura[pilar.id] = p
            self.pilares.append((pilar, poli, pg.centroide(poli)))

    def contorno_do_pilar(self, p, lance, topo: bool = False) -> list:
        """A seção do lance na planta. D-4083 (OBRA-9, P26 Ø 40, FOR0003M a FOR0005M.GRE do TQS V25): na grelha o círculo é o polígono de 16
        lados da D-3912. As linhas da laje entram nele em y = −4,2009 (x = 8,05) e em x = 7,9709 e 8,0453 (y = −4,20), os pontos do polígono;
        no círculo as duas faces ficavam 3,5 cm mais afastadas, e a linha parava antes da viga ao lado em vez de atravessar o pilar."""
        poli = list(caixa_do_pilar(p, lance, topo=topo))
        if p.forma == "Circular" and self.p("grelha_pilar_circular_poligono") >= 0.5:
            return solidos.circulo_de_16_lados(poli)
        return poli

    def pendurado(self, pilar) -> bool:
        from estructo.analitico.pilares_nascendo import pendurado_na_viga
        return pendurado_na_viga(self.ed, self.pav, pilar)

    def _apoio_na_planta(self, pilar) -> None:
        """IP.1 (D-1370, .GRE da cobertura do TQS: o nó do apoio com UZ, RX e RY nas molas do CML): o apoio elástico
        contínuo do pilar sem lance, com a seção da planta e as molas digitadas (sem G7 nem G11)."""
        p = pt.ler(pilar, self.pav.id, self.k)
        lance = p.lance(self.pav.id)
        elastico = _apoio_elastico_na_planta(p)
        if lance is None or (elastico and (p.mola_translacao is None or p.mola_rotacao is None)):
            self.erro("K3-APOIO-PLANTA", f"{pilar.nome}: apoio na planta sem seção ou sem molas", pilar.id)
            return
        poli = self.contorno_do_pilar(p, lance)
        if elastico:
            self.aviso("K3-APOIO-PLANTA", f"{pilar.nome}: apoio elástico na planta (fundação fictícia do TQS), molas "
                       f"Z {p.mola_translacao:g} kN/m e giros {p.mola_rotacao:g} kN·m/rad (D-1370)", pilar.id)
        else:
            # VI.10d9c (D-1674): viga apoiada direto na fundação do TQS: apoio como um pilar, G7 dos critérios
            self.aviso("K3-APOIO-PLANTA", f"{pilar.nome}: viga apoiada direto na fundação (sem pilar), apoio da grelha "
                       "como um pilar nascendo no solo nesta planta (D-1674)", pilar.id)
        self.leitura[pilar.id] = p
        self.pilares.append((pilar, poli, pg.centroide(poli)))

    def nascendo(self, pilar) -> None:
        self.aviso("K3-CARGA-PILAR", f"{pilar.nome}: nasce em {pilar.nasce_em.lower()} nesta planta; a carga dele entra na "
                   "grelha com as cargas (K.4, Q5)", pilar.id)
        self._nascendo.append(pilar)

    def secoes_nascendo_na_laje(self) -> list:
        """D-2560 (FOR0006M.GRE da Cobertura do EST-OP-TRANS-5, TQS V26): o contorno do pé dos pilares que nascem na
        laje desta planta. A malha do TQS trata a face deles como a do pilar que apoia a laje: no P17 (20 × 20 em
        (11; 7)) a linha y = 7,00 vai de 10,50 à ponta 10,89 e a x = 10,85, a 5 cm da face, passa direto de 6,65 a 7,35;
        a x = 11,20, a 10 cm, guarda o nó."""
        saida = []
        for pilar in self._nascendo:
            trechos = trechos_do_pilar(self.ed, pilar)
            if pilar.nasce_em != "Laje" or not trechos:
                continue
            ref = (trechos[0].topo.pavimento_id, trechos[0].topo.indice)
            p = pt.ler(pilar, *ref)
            lance = p.lance(ref[0])
            if lance is not None:
                saida.append(list(caixa_do_pilar(p, lance)))
        return saida

    def ler_vigas(self) -> None:
        for v in sorted(self.pav.vigas, key=ordem_estavel):
            r = pt.ler(v, self.pav.id, self.k)
            if rampas.nivel_na_grelha(r, self._das_rampas) != self.nivel:
                continue                                  # K.9a2: cada nível auxiliar tem a sua grelha
            if len(r.pontos) < 2 or pg.comprimento(r.pontos) <= pg.TOL:
                self.aviso("K3-SEM-ORIGEM", f"{v.nome}: viga sem eixo, fora da grelha", v.id)
                continue
            self.vigas.append((v, r, _eixo_analitico(r.pontos, r.b, r.alinhamento, r.excentricidade)))
        self.faixas = [(v, r, eixo, [_faixa(a, b, r.b) for a, b in zip(eixo, eixo[1:]) if math.dist(a, b) > pg.TOL])
                       for v, r, eixo in self.vigas]
        self._separar_rampas()

    def _separar_rampas(self) -> None:
        """D-2998 (FOR0005M.GRE do TQS V26 da OBRA-8, Tipo 1): a viga inclinada que corre no mesmo eixo de uma viga plana
        (V8004 sob a V204, V8003 sob a V201) tem nós próprios, com os apoios dela nos pilares, e só toca a outra onde as duas
        alturas se encontram (o topo da rampa). A laje da rampa apoia nas inclinadas e as outras lajes, nas planas."""
        self._rampas_separadas: dict[str, tuple] = {}         # id da viga inclinada → (resolvida, eixo)
        self._lajes_da_rampa: set = set()
        if self.p("grelha_rampa_separada_da_viga") < 0.5 or self.nivel:
            return
        inclinadas = [(v, r, e) for v, r, e in self.vigas if getattr(r, "dfs_fim", None) is not None
                      and abs(float(r.dfs_fim) - float(r.dfs)) > pg.TOL]
        planas = [(r, e) for _v, r, e in self.vigas if getattr(r, "dfs_fim", None) is None]
        for v, r, eixo in inclinadas:
            meio = _ponto_em(eixo, pg.comprimento(eixo) / 2)
            if any(max(math.dist(q, _ponto_em(e, _abscissa(e, q))) for q in (eixo[0], meio, eixo[-1])) <= EIXOS_VIZINHOS
                   and not self._alturas_se_tocam(r, eixo, rp, meio) for rp, e in planas):
                self._rampas_separadas[v.id] = (r, eixo)
        if self._rampas_separadas:
            lajes = [(x.id, [tuple(map(float, q)) for q in rl.contorno]) for x in self.pav.lajes
                     for rl in (pt.ler(x, self.pav.id, self.k),) if len(rl.contorno) >= 3]
            self._lajes_da_rampa = rampas.lajes_sobre_vigas_inclinadas([(r, e) for _v, r, e in inclinadas], lajes)

    @staticmethod
    def _alturas_se_tocam(r, eixo, outra, ponto) -> bool:
        """D-2998: a altura da viga inclinada `r` encontra a da viga `outra` no ponto (DFS positivo para baixo)."""
        t = _abscissa(eixo, ponto) / pg.comprimento(eixo)
        topo = float(r.dfs) + (float(r.dfs_fim) - float(r.dfs)) * t
        return topo < float(outra.dfs) + float(outra.h) - pg.TOL and float(outra.dfs) < topo + float(r.h) - pg.TOL

    def _nos_da(self, viga_id: str, p=None) -> str:
        """O grupo de nós da viga: o comum da grelha ou, na inclinada separada da plana (D-2998), o próprio dela. No ponto `p` em que ela
        passa solta por outra (D-3917), um grupo à parte: a divisão da barra ou o vértice das duas ali não pode virar nó comum."""
        if p is not None and any(math.dist(p, q) <= self.precisao for q in self._cruzamentos_soltos.get(viga_id, ())):
            return f"solta|{viga_id}"
        return f"rampa|{viga_id}" if viga_id in self._rampas_separadas else ""

    # --- S.7d: muro integrado como apoio linear rígido em Z (D-193) ------------------------------------------------
    def ler_muros(self) -> None:
        """Muros da planta (só no nível 0; integrados ou não, S.7e2): a linha do meio do topo do fuste (x = a + t_topo/2 da seção) e a
        faixa do topo (largura t_topo), por trecho. A laje cuja altura alcança o topo (rebaixo ≤ dfs ≤ rebaixo +
        espessura, como o travamento do S.7b4) apoia nele: a linha da malha para na faixa e a ponta vai à linha do meio,
        com apoio rígido em Z (sem rotação: a favor da segurança no vão). A viga sobre o muro (topo do fuste entre o
        fundo e o topo dela) apoia em Z em cada nó dela sobre a faixa. As reações vão ao topo do muro no pórtico
        (`transferencia`, S.7d)."""
        from estructo.modelo import muros as mu
        self.muros_apoio: list[tuple] = []
        if self.nivel:
            return
        muros = [pt.ler(m, self.pav.id, self.k) for m in sorted(getattr(self.pav, "muros", ()) or (), key=ordem_estavel)]
        # S.7e2: o muro não integrado apoia do mesmo jeito; a reação vai ao cálculo isolado dele (`transferencia`)
        muros = [m for m in muros if not mu.problema_da_linha(m) and mu._trechos(m.pontos)]
        for m in muros:
            tt = float(m.espessura_topo)
            a = float(m.ponta)
            linha = [tuple(q) for q in mu.paralela(m.pontos, mu.deslocamento_esquerda(m, a + tt / 2.0))]
            # faixa do topo por trecho entre as faces do fuste, com esquadria nos vértices (sem vão no canto do L)
            f0 = [list(q) for q in mu.paralela(m.pontos, mu.deslocamento_esquerda(m, a))]
            f1 = [list(q) for q in mu.paralela(m.pontos, mu.deslocamento_esquerda(m, a + tt))]
            # ponta do muro que encontra outro muro: a faixa avança t_topo além dela, para cobrir o quadrado do canto
            # externo que as faixas em esquadro dos dois não cobrem (a linha fechada é recusada, `problema_da_linha`)
            trechos = mu._trechos(m.pontos)                 # vértices repetidos fora, como em `paralela`
            pts = [tuple(map(float, t[0])) for t in trechos] + [tuple(map(float, trechos[-1][1]))]
            for k, (i, j) in ((0, (0, 1)), (len(pts) - 1, (len(pts) - 1, len(pts) - 2))):
                ponta = pts[i]
                outros = [mu._trechos(o.pontos) for o in muros
                          if o is not m and abs(float(o.dfs) - float(m.dfs)) <= 1e-3]     # mesmo topo
                encontra = any(pg.distancia_ponto_segmento(ponta, tuple(p), tuple(q)) <= tt + pg.TOL
                                          for segs in outros for p, q in segs)
                L = math.dist(pts[i], pts[j])
                if not encontra or L <= pg.TOL:
                    continue
                u = ((pts[i][0] - pts[j][0]) / L * tt, (pts[i][1] - pts[j][1]) / L * tt)
                for f in (f0, f1):
                    f[k] = [f[k][0] + u[0], f[k][1] + u[1]]
            f0 = [tuple(q) for q in f0]
            f1 = [tuple(q) for q in f1]
            faixas = [[f0[k], f0[k + 1], f1[k + 1], f1[k]] for k in range(len(linha) - 1)
                      if math.dist(linha[k], linha[k + 1]) > pg.TOL]
            self.muros_apoio.append((m, linha, faixas))

    def muros_da_laje(self, r) -> list[tuple]:
        """Os muros em que a laje (resolvida) apoia: o topo do fuste na altura dela."""
        reb, esp = float(getattr(r, "rebaixo", 0.0) or 0.0), float(r.espessura)
        return [x for x in self.muros_apoio if reb - 1e-6 <= float(x[0].dfs) <= reb + esp + 1e-6]

    def apoio_muro(self, m, x, y) -> str:
        origem = ct.OrigemAnalitica(m.id, m.revisao, "apoio", None, self.k, 1, _motivo_muro(m))
        no = self.no(x, y, origem)
        if ct.id_curto("V", no) not in self.vinculos:
            self.vinculo(no, origem, None)
        self.aviso_apoio_muro(m)
        return no

    def aviso_apoio_muro(self, m) -> None:
        """S.7d (D-193 item 2, hipótese registrada): o muro apoia a grelha em Z, rígido e sem restringir a rotação;
        a favor da segurança no vão, contra no negativo do bordo sobre o muro."""
        if m.id in getattr(self, "_avisos_muro", set()):
            return
        self._avisos_muro = getattr(self, "_avisos_muro", set()) | {m.id}
        self.aviso("S7-MURO-APOIO-GRELHA", f"muro {m.nome}: apoio rígido em Z na linha média do topo, sem restrição "
                   "à rotação (D-193 item 2): o negativo da laje ou da viga sobre o muro não sai deste modelo", m.id)
        if not m.integrado:
            self.aviso("S7-MURO-ISOLADO", f"muro {m.nome}: não integrado; as reações da grelha nele vão ao cálculo "
                       "isolado do muro, não ao pórtico (S.7e2, hipótese D-360)", m.id)

    def apoiar_vigas_nos_muros(self) -> None:
        if not self.muros_apoio:
            return
        folga = self.p("grelha_folga_laje_viga")
        por_viga = defaultdict(set)
        for b in self.barras:
            if b.tipo == "grelha_viga":
                por_viga[b.origem[0].elemento_id] |= {b.no_i, b.no_j}
        for v, r, _eixo in self.vigas:
            topo_v = -float(r.dfs)
            for m, linha, _f in self.muros_apoio:
                if not topo_v - float(r.h) - 1e-3 <= -float(m.dfs) <= topo_v + 1e-3:
                    continue
                alcance = (float(r.b) + float(m.espessura_topo)) / 2.0 + folga
                for no in sorted(por_viga.get(v.id, ())):
                    q = self.nos[no]["xyz"][:2]
                    if any(pg.distancia_ponto_segmento(q, a, b) <= alcance + pg.TOL for a, b in zip(linha, linha[1:])):
                        origem = ct.OrigemAnalitica(m.id, m.revisao, "apoio", None, self.k, 1, _motivo_muro(m))
                        if ct.id_curto("V", no) not in self.vinculos:
                            self.vinculo(no, origem, None)
                            self.nos[no]["origem"].append(origem)
                        self.aviso_apoio_muro(m)

    # --- vigas: zonas nos pilares, encontros e nascimentos ---------------------------------------------------------
    def zonas_nos_pilares(self) -> None:
        """Por viga, o trecho do eixo dentro de cada pilar vira um nó só (o apoio, G7)."""
        self.zonas: dict[str, list] = defaultdict(list)    # viga → [(s0, s1, nó)]
        self.zona_pilar: dict[tuple, list] = {}             # (viga, pilar) → [(s0, s1)] das zonas da viga no pilar
        for v, r, eixo in self.vigas:
            total = pg.comprimento(eixo)
            acum = _acumulados(eixo)
            faixas = {}
            for pilar, poli, c in self.pilares:
                faixa = []
                for i, (a, b) in enumerate(zip(eixo, eixo[1:])):
                    L = math.dist(a, b)
                    if L <= pg.TOL:
                        continue
                    for t0, t1 in _dentro(a, ((b[0] - a[0]) / L, (b[1] - a[1]) / L), poli, borda=True, lim=(0.0, L)):
                        faixa += [acum[i] + t0, acum[i] + t1]
                faixas[pilar.id] = faixa
            # VI.10d3b (G1 da OBRA-4, D-1263): a ponta que já está dentro de um pilar apoia só nele; o pilar justaposto
            # a 3 cm (P962 ao lado do P964) não ganha um segundo apoio na mesma ponta, que ficava sem barra (K3-NO-SOLTO)
            dentro = [any(min(f) - 1e-3 <= s <= max(f) + 1e-3 for f in faixas.values() if f) for s in (0.0, total)]
            pela_face = defaultdict(list)                # ponta → pilares que apoiam a ponta pela face
            for pilar, poli, c in self.pilares:
                if faixas[pilar.id]:
                    continue
                for ja, (s, q, desenhada) in zip(dentro, ((0.0, eixo[0], r.pontos[0]), (total, eixo[-1], r.pontos[-1]))):
                    # ponta encostada na face; ou a linha desenhada chega ao pilar e a excentricidade tira o eixo dele
                    if not ja and (_distancia_poligono(q, poli) <= r.b / 2 + 1e-3
                                   or _distancia_poligono(tuple(desenhada), poli) <= r.b / 2 + 1e-3) \
                            and not self._eixo_fora_do_circulo(pilar, poli, eixo, s):
                        pela_face[s].append((pilar, poli, c))
            estacao_face = self._estacoes_pela_face(eixo, r, pela_face)
            for pilar, poli, c in self.pilares:
                faixa = list(faixas[pilar.id])
                if pilar.id in estacao_face:
                    s = estacao_face[pilar.id]
                    if s is None:            # D-1761: a ponta já está apoiada no pilar justaposto mais perto
                        continue
                    faixa += [s, s]
                elif not faixa:
                    # D-1526 (OBRA-9, grelha «Pav Superior» do TQS V26 em Modelo IV, apoios 53 e 78 do P26): a viga com o
                    # eixo fora da seção do pilar mas com a largura cobrindo o centro dele (D-1523) ou entrando pelo
                    # menos `_SOBREPOSICAO_MINIMA` na seção (D-1525; encostada basta, D-1845) também se apoia no pilar na grelha, como no pórtico; aqui ela passava
                    # solta e a laje em volta do P26 descarregava metade do que descarrega no TQS
                    s = _estacao_na_largura(eixo, acum, float(r.b), poli, c)
                    if s is None and pilar.id in (getattr(r, "apoios", None) or ()) \
                            and getattr(self.leitura.get(pilar.id, pilar), "forma", "") != "Circular":
                        # D-2660: o apoio no pilar declarado (LDF «P<n>» ou escolha do usuário) com a viga a alguns
                        # centímetros da face, como no pórtico (D-1857); a ponta junto do circular segue a D-1433
                        s = _estacao_do_apoio_declarado(eixo, acum, float(r.b), poli, c)
                    if s is not None:
                        faixa += [s, s]
                if not faixa:
                    continue
                indep, _laje, molas = self.modo_apoio(pilar)
                conforme = self.mola_calculada(pilar)
                pedacos = _pedacos_da_faixa(faixa) if indep else [(min(faixa), max(faixa))]
                for k_p, (s0, s1) in enumerate(pedacos):
                    origem = ct.OrigemAnalitica(pilar.id, pilar.revisao, "apoio", None, self.k, 1, "apoio_viga_grelha")
                    if indep:
                        if len(pedacos) == 1:
                            s = min(max(_abscissa(eixo, c), s0), s1)
                        else:
                            s = min(max(_meio_da_corda(eixo, acum, poli, (s0 + s1) / 2), s0), s1)
                        if not self.peca_assenta(v, s, zona=(s0, s1)):         # PRE.6b: a barra rígida da peça sai do eixo do pilar
                            s = self._ponta_alem_do_desenho(v.id, pilar, poli, r, eixo, c, s0, s1, s)
                            if (v.id, pilar.id) not in getattr(self, "_pontas_no_declarado", ()):      # D-3132: já na face mais 0,3·h
                                s = self._ponta_no_fim_do_trecho_rigido(pilar, r, eixo, s0, s1, s)
                        x, y = _ponto_em(eixo, s)
                        no = self.no(x, y, origem, apoio=f"{v.id}|{pilar.id}" + (f"|{k_p}" if k_p else ""))
                        regra = self.mola_g7(pilar, poli, r, eixo, s) if conforme else None
                        a, b = _ponto_em(eixo, max(s - 0.01, 0.0)), _ponto_em(eixo, min(s + 0.01, total))
                        self.__dict__.setdefault("_g7_pilar", {}).setdefault(pilar.id, []).append(
                            (no, (x, y), (b[0] - a[0], b[1] - a[1]), eixo, float(r.b)))
                    else:
                        s = min(max(_abscissa(eixo, c), s0), s1)
                        no = self.no(c[0], c[1], origem, apoio=f"pilar|{pilar.id}")
                        regra = None
                    self.vinculo(no, origem, regra, molas)
                    if indep and abs(s1 - s0) <= pg.TOL and (s < -pg.TOL or s > total + pg.TOL):
                        # D-2124: trecho flexível da viga que entra pela face (D-2031), da ponta desenhada ao apoio
                        self.__dict__.setdefault("_vigas_pela_face", {}).setdefault(pilar.id, []).append(
                            (v, eixo, 0.0 if s < 0.0 else total, s, no))
                    elif indep and self.p("grelha_apoio_alem_do_desenho") >= 0.5 and \
                            (s > s1 + pg.TOL and s1 >= total - pg.TOL or s < s0 - pg.TOL and s0 <= pg.TOL):
                        # D-2125: a ponta desenhada dentro do pilar com o apoio além dela (D-2031, V315 no P15 da
                        # OBRA-8): o trecho da face ao apoio
                        self.__dict__.setdefault("_vigas_pela_face", {}).setdefault(pilar.id, []).append(
                            (v, eixo, s0 if s > s1 else s1, s, no))
                    elif indep and s1 - s0 > pg.TOL and (s0 <= pg.TOL) != (s1 >= total - pg.TOL) and \
                            not self._viga_passa_pelo_pilar(poli):
                        # D-3016: a viga que acaba dentro do pilar é flexível do apoio à face por onde ela entra
                        borda = s1 if s0 <= pg.TOL else s0
                        if abs(borda - s) > pg.TOL:
                            self.__dict__.setdefault("_vigas_pela_face", {}).setdefault(pilar.id, []).append((v, eixo, borda, s, no))
                    self.zonas[v.id].append((s0, s1, s, no))
                    self.zona_pilar.setdefault((v.id, pilar.id), []).append((s0, s1))
                    self.estacoes[v.id].append((min(max(s, s0), s1), "pilar", False))   # a viga que passa pelo pilar apoia nele
        if not self.nivel:                               # como o pórtico: a fundação está na cota da planta
            self._pontas_nas_fundacoes()

    def _fundacoes_da_planta(self):
        """(elemento, pilares dele na planta, contorno) dos blocos, sapatas e tubulões da planta (D-2297)."""
        from estructo.modelo import blocos as mb, sapatas as ms, tubuloes as mt
        na_planta = {pilar.id for pilar, _poli, _c in self.pilares}
        saida = []
        for elementos, contorno in ((getattr(self.pav, "blocos", ()), mb.contorno_na_planta),
                                    (getattr(self.pav, "sapatas", ()), ms.contorno_na_planta),
                                    (getattr(self.pav, "tubuloes", ()), mt.contorno_na_planta)):
            for f in elementos:
                ids = [i for i in (f.pilares if isinstance(f.pilares, list) else []) if i in na_planta]
                poli = contorno(f) if ids else []
                if len(poli) >= 3:
                    saida.append((f, ids, poli))
        return saida

    def _pontas_nas_fundacoes(self) -> None:
        """D-2297 (OBRA-8, 00-TOPO-FUND, FOR0002M.GRE do TQS V26): a ponta da viga que cai no contorno de um bloco,
        sapata ou tubulão da planta, sem pilar dele no caminho, apoia na grelha, no pilar da fundação mais perto (a carga
        vai a ele, como a D-1853 já faz no pórtico). A mola é a G7 com o contorno da fundação no lugar da seção do
        pilar e o lance fictício de 1 m: no bloco de 3,90 × 5,40 m do P13 o .GRE traz UZ = E·21,06/1,0 = 6,713e7 tf/m,
        giro em torno da viga E·3,90·5,40³/12 = 1,631e8 e flexão E·0,25·3,90³/12 = 3,939e6 tf·m/rad. O apoio fica a 0,3·h para dentro da fundação (a regra do trecho rígido
        da D-2031, NBR 6118, 14.6.2.1): a V13, com h = 0,60 e a ponta em x = 33,008, tem o nó 799 em 32,828. Sem isso
        a viga entre dois blocos ficava sem apoio nenhum (K3-SEM-APOIO) e a planta inteira fora do pórtico."""
        self.apoiadas_na_fundacao: dict = {}             # id da fundação → (contorno, vigas com a ponta apoiada nela)
        por_id = {}
        for pilar, poli, c in self.pilares:
            por_id.setdefault(pilar.id, (pilar, poli, c))
        fundacoes = self._fundacoes_da_planta()
        if not fundacoes:
            return
        no_pilar = {v.id: {pid for vid, pid in self.zona_pilar if vid == v.id} for v, _r, _e in self.vigas}

        def candidatas(v, r, eixo, s_p):
            """As fundações em que a ponta cai, sem apoio da viga num pilar delas."""
            if self.zona(v.id, s_p) is not None:
                return []
            q = _ponto_em(eixo, s_p)
            return [(f, ids, poli) for f, ids, poli in fundacoes if not no_pilar[v.id] & set(ids)
                    and (pg.ponto_no_poligono(q, poli) != pg.FORA or _distancia_poligono(q, poli) <= float(r.b) / 2 + 1e-3)]
        pontas = [(v, r, eixo, s_p, fora, achadas) for v, r, eixo in self.vigas
                  for s_p, fora in ((0.0, -1.0), (pg.comprimento(eixo), 1.0)) if (achadas := candidatas(v, r, eixo, s_p))]
        chegam = defaultdict(set)                        # fundação → vigas com a ponta nela
        for v, _r, _eixo, _s, _fora, achadas in pontas:
            for f, _ids, _poli in achadas:
                chegam[f.id].add(v.id)
        for v, r, eixo, s_p, fora, achadas in pontas:
            q = _ponto_em(eixo, s_p)
            # a ponta que chega ao meio de outra viga apoia nela, não no bloco; a que termina no mesmo bloco não a segura
            achadas = [x for x in achadas if not any(
                outra.id != v.id and outra.id not in chegam[x[0].id]
                and pg.distancia_ponto_segmento(q, a, b) <= float(ro.b) / 2 + 1e-3
                and min(math.dist(q, eo[0]), math.dist(q, eo[-1])) > float(ro.b) / 2 + 1e-3
                for outra, ro, eo in self.vigas for a, b in zip(eo, eo[1:]))]
            if not achadas:
                continue
            _d, _nome, i, id_f, poli_f = min((math.dist(q, por_id[i][2]), por_id[i][0].nome, i, f.id, poli)
                                            for f, ids, poli in achadas for i in ids)
            pilar, _poli, c = por_id[i]
            indep, _laje, molas = self.modo_apoio(pilar)
            s = s_p
            if indep and self.p("grelha_apoio_alem_do_desenho") >= 0.5 and self.p("grelha_trecho_rigido_vigas") >= 0.5:
                s += fora * self.p("grelha_trecho_rigido_fracao_h") * secao_em(secoes_ao_longo(r), s_p)[1]
            origem = ct.OrigemAnalitica(pilar.id, pilar.revisao, "apoio", None, self.k, 1, "apoio_viga_grelha")
            t, cf = _direcao_em(eixo, s_p) or (1.0, 0.0), pg.centroide(poli_f)
            pelo_centro = [(cf[0] - t[0], cf[1] - t[1]), (cf[0] + t[0], cf[1] + t[1])]
            regra = self.mola_g7(pilar, poli_f, r, pelo_centro, 1.0, da_fundacao=True) \
                if indep and self.mola_calculada(pilar) else None
            no = self.no(*_ponto_em(eixo, s), origem, apoio=f"{v.id}|{pilar.id}|fundacao{fora:+g}")
            self.vinculo(no, origem, regra, molas)
            self.zonas[v.id].append((s_p, s_p, s, no))
            self.zona_pilar.setdefault((v.id, pilar.id), []).append((s_p, s_p))      # duas vigas no mesmo bloco: sem elo
            self.apoiadas_na_fundacao.setdefault(id_f, (poli_f, set()))[1].add(v.id)
            self.estacoes[v.id].append((s_p, "pilar", False))
            self.aviso("K3-APOIO-NA-FUNDACAO", f"{v.nome}: ponta sobre a fundação do {pilar.nome}, a "
                       f"{math.dist(q, c):.2f} m dele; apoia nele (como o TQS, D-2297)", pilar.id)

    def _ponta_alem_do_desenho(self, v_id, pilar, poli, r, eixo, c, s0, s1, s) -> float:
        """D-2031 (VI.10b3o4, FOR0004M.GRE da Cobertura da OBRA-2, TQS V26): a PONTA do eixo que fica na face do pilar
        ou pouco dentro dele apoia (mola G7) na face menos a fração da altura da viga (NBR 6118, 14.6.2.1, a mesma regra
        do trecho rígido), sem passar do meio da corda do eixo no pilar (no retangular, a projeção do centro), além do ponto desenhado: V135 desenhada até
        y = 25,992 (0,095 dentro do P1) com o nó de apoio 2978 em 26,185 = face 25,897 + 0,3 × 0,96; V102 desenhada até a
        face do P1 com o apoio no centro (a face menos 0,3·h passaria dele) e até a face do P2 com o apoio em face +
        0,3 × 0,50. É o apoio da grelha da D-1968/D-2030 do pórtico. Antes o apoio ficava no ponto desenhado e a barra
        flexível terminava ali. Devolve a abscissa do apoio no eixo prolongado (< 0 ou > comprimento: além da ponta)."""
        if self.p("grelha_apoio_alem_do_desenho") < 0.5 or self.p("grelha_trecho_rigido_vigas") < 0.5 \
                or getattr(self.leitura.get(pilar.id, pilar), "forma", "") == "Circular" or r.perfil:
            return s
        total = pg.comprimento(eixo)
        fim = s1 >= total - 1e-3
        if fim == (s0 <= 1e-3):                       # nenhuma ponta no pilar, ou a viga inteira dentro dele
            return s
        ponta, face = (total, s0) if fim else (0.0, s1)
        sentido = 1.0 if fim else -1.0
        t = _direcao_em(eixo, ponta) or (1.0, 0.0)
        q = eixo[-1] if fim else eixo[0]
        if (entra := entrada_no_pilar_declarado(r, eixo, ponta, pilar.id, poli)) is not None:
            self.__dict__.setdefault("_pontas_no_declarado", {})[(v_id, pilar.id)] = ponta       # D-3132
            return ponta + sentido * min(entra[1], entra[0] + self.p("grelha_trecho_rigido_fracao_h") * float(r.h))
        if _distancia_poligono(q, poli) > 1e-3:
            return s                                  # ponta fora da face (D-1223: encostada a até b/2): no desenho
        # «sem passar do centro»: o meio da corda do eixo (prolongado) dentro do pilar a partir da face, como o pórtico
        # (D-1554); no retangular é a projeção do centro, no poligonal o meio da aba em que a viga entra (D-2053)
        p_face = (q[0] + (face - ponta) * t[0], q[1] + (face - ponta) * t[1])
        corda = next((t1 for t0, t1 in _dentro(p_face, (sentido * t[0], sentido * t[1]), poli, borda=True,
                                                lim=(0.0, 1e3)) if t0 <= 1e-6), 0.0)
        meio = face + sentido * corda / 2
        h = float(r.h)                                # a altura da viga, como o pórtico (D-2030; V102 no P2: 0,50)
        alvo = face + sentido * self.p("grelha_trecho_rigido_fracao_h") * h
        return alvo if (meio - alvo) * sentido >= 0.0 else meio

    def _ponta_no_fim_do_trecho_rigido(self, pilar, r, eixo, s0, s1, s) -> float:
        """D-2426 (VI.11c2r, geometria especial, Tipo, V1 no P1 de 30 × 30: vão 1 com h = 0,40, a viga desenhada até o
        centro do pilar): na PONTA da viga dentro do pilar, quando o trecho rígido da grelha (face menos 0,3·h do trecho
        que chega ao pilar, `trechos_rigidos_da_viga`) termina entre o apoio e a face, o TQS põe a mola G7 da viga na
        ponta do trecho rígido, sem barra rígida até o centro: no FOR0004M.GRE (TQS V25) a V1 começa no nó 25, em
        x = 0,03 = 0,15 − 0,3 × 0,40, com restrição própria (molas iguais às do nó 1 do centro, que fica só para a V3).
        O apoio no centro com elo rígido até 0,03 dava à ponta a rotação do centro (a mola em z a 3 cm vira rigidez à
        rotação) e mandava 0,06 tf da faixa x = 0,35 para a V3: reação da V1 no P1 2 % abaixo. A altura é a do trecho
        que chega ao pilar (no P4 a V1 chega com 0,50 e o apoio fica no centro, nó 1579); o `_ponta_alem_do_desenho`
        (D-2031) segue com a altura da viga. Devolve a abscissa do apoio (s sem mudança fora desse caso)."""
        if self.p("grelha_apoio_fim_trecho_rigido") < 0.5 or self.p("grelha_trecho_rigido_vigas") < 0.5 \
                or self.p("grelha_apoio_alem_do_desenho") < 0.5 or r.perfil:       # a D-2031 desligada volta tudo ao desenho
            return s
        total = pg.comprimento(eixo)
        inicio, fim = s0 <= 1e-3, s1 >= total - 1e-3
        if inicio == fim:                             # apoio intermediário ou a viga inteira dentro do pilar
            return s
        face, sentido = (s0, -1.0) if fim else (s1, 1.0)      # sentido: da face para fora do pilar, ao longo do eixo
        _b, h = secao_em(secoes_ao_longo(r), min(max(face + sentido * 1e-3, 0.0), total))
        alvo = face - sentido * self.p("grelha_trecho_rigido_fracao_h") * float(h)
        # só quando o trecho rígido sobraria entre o apoio e a face (alvo entre os dois, com folga de 1 mm)
        if (alvo - s) * sentido > 1e-3 and (face - alvo) * sentido > 1e-3:
            return alvo
        return s

    @staticmethod
    def _estacoes_pela_face(eixo, r, pela_face) -> dict:
        """{pilar: abscissa do apoio} dos pilares que apoiam a ponta da viga pela face. Um pilar só: a ponta. BOT.3
        (D-1424, OBRA-7 V12 de 125 cm na fresta de 3 cm entre o P505 e o P506): dois ou mais na mesma ponta caíam no
        mesmo ponto, e o segundo apoio ficava sem barra (K3-NO-SOLTO); o TQS apoia a V12 em cada pilar num nó próprio do
        eixo (nós 9 e 10 do LDF). Então cada pilar, na ordem dos nomes, fica no vértice do eixo ainda livre mais perto
        da projeção do centro dele, entre os vértices a até b/2 do pilar.

        D-1761 (OBRA-15, V701/V702 entre o P19 e o P20): sem vértice livre, o pilar não apoia a ponta (None), que já
        está apoiada num nó próprio do pilar anterior; antes ele ganhava um segundo nó na ponta, sem barra
        (K3-NO-SOLTO). A ordem é a da distância da ponta ao pilar (o mais perto apoia a ponta) e depois a dos nomes."""
        saida = {}
        acum = _acumulados(eixo)
        for ponta, pilares in pela_face.items():
            if len(pilares) == 1:
                saida[pilares[0][0].id] = ponta
                continue
            usados = set()
            q_ponta = _ponto_em(eixo, ponta)
            ordem = sorted(pilares, key=lambda t: (round(_distancia_poligono(q_ponta, t[1]), 3), t[0].nome, t[2]))
            for pilar, poli, c in ordem:                     # desempate pelo nome (D-1226)
                proj = _abscissa(eixo, c)
                livres = [s for s, q in zip(acum, eixo) if round(s, 6) not in usados
                          and _distancia_poligono(q, poli) <= r.b / 2 + 1e-3]
                if not livres:
                    saida[pilar.id] = None
                    continue
                s = min(livres, key=lambda t: (abs(t - proj), t))
                usados.add(round(s, 6))
                saida[pilar.id] = s
        return saida

    def _eixo_fora_do_circulo(self, pilar, poli, eixo, s) -> bool:
        """TR.3 (D-1433, OBRA-9 P26 Ø 40 no Subsolo, Térreo e Superior): a viga encostada no pilar circular com o eixo
        passando fora do círculo não apoia nele. O TQS não dá apoio (GREFOR.LST: só «Viga 3 apoio pilar 26», que corta
        o círculo; a V2, com a ponta no mesmo nó e o eixo a 2,2 cm do círculo, fica apoiada na V3; no Superior a V207
        passa a 2,25 cm e o TQS avisa «apoio nulo»). Antes a viga ganhava um apoio G7 sem fórmula (a corda não existe)
        e o solver bloqueava a grelha inteira (S2-MOLA-REGRA)."""
        if getattr(self.leitura.get(pilar.id, pilar), "forma", "") != "Circular":
            return False
        t = _direcao_em(eixo, s) or (1.0, 0.0)
        q = _ponto_em(eixo, s)
        cx, cy = pg.centroide(poli)
        raio = _raio_do_circulo(poli)
        return abs((q[0] - cx) * t[1] - (q[1] - cy) * t[0]) >= raio - pg.TOL

    def encontros(self) -> None:
        dados = {v.id: (v, r, eixo) for v, r, eixo in self.vigas}
        ids = sorted(dados)
        self.pares_elo: list = []
        self._cruzamentos_soltos = defaultdict(list)
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                va, ra, ea = dados[a]
                vb, rb, eb = dados[b]
                desenhado = self.p("vigas_canto_desenhado_liga") >= 0.5
                achados = _encontros_de_vigas(ra, rb, desenhado)
                if achados and self.p("portico_vigas_sem_contato_soltas") >= 0.5:      # D-3917: o .GRE da sonda também não tem o nó
                    ligados = _encontros_ligados(achados, ra, rb, desenhado, self.p("portico_vigas_sem_contato_folga"),
                                                 [poli for _p, poli, _c in self.pilares])
                    self._cruzamentos_soltos[b] += [e[0] for e in achados if e not in ligados]
                    achados = ligados
                for ponto, forma, ponta_de in achados:
                    if a in self._rampas_separadas and not self._alturas_se_tocam(ra, ea, rb, ponto) or \
                            b in self._rampas_separadas and not self._alturas_se_tocam(rb, eb, ra, ponto):
                        continue                  # D-2998: uma passa por baixo da outra
                    if any(pg.ponto_no_poligono(ponto, poli) != pg.FORA for _p, poli, _c in self.pilares):
                        continue                  # dentro do pilar: cada viga vai ao seu apoio
                    if self._na_zona_dos_dois(ponto, (va.id, ea), (vb.id, eb)):
                        continue                  # D-1223: encostado na face, as duas já apoiam no mesmo pilar
                    if self._ponta_no_declarado(ponto, (va.id, ea), (vb.id, eb)):
                        continue                  # D-3132: a ponta segue até o pilar em que a outra também apoia
                    if any({va.id, vb.id} <= vigas and pg.ponto_no_poligono(ponto, poli) != pg.FORA
                           for poli, vigas in getattr(self, "apoiadas_na_fundacao", {}).values()):
                        continue                  # D-2297: as duas pontas no mesmo bloco, como dentro do pilar
                    nos = []
                    for v, r, eixo, outra in ((va, ra, ea, vb), (vb, rb, eb, va)):
                        s = _abscissa(eixo, ponto)
                        ponta = s <= 1e-3 or s >= pg.comprimento(eixo) - 1e-3
                        if outra.id in r.apoios:
                            apoiada = True
                        elif v.id in getattr(dados[outra.id][1], "apoios", []):
                            apoiada = False
                        else:                     # a ponta sobre o meio da outra apoia (T), D-30; X: D-991
                            apoiada = (forma == "T" and ponta_de == v.id) or (
                                forma == "X" and recebe_no_x(r, dados[outra.id][1]) == outra.id)
                        engastada = (r.engaste_inicio if s <= 1e-3 else r.engaste_fim) if ponta else True
                        # VI.10b3l (D-1933, como a D-1930 do pórtico): a rótula da D-51 faz o papel da torção desprezível
                        # da viga que recebe (o TQS liga a ponta e divide J por 100). Viga que recebe com divisor de
                        # torção próprio menor que o dos critérios («TOR» do TQS) segura o giro: a ponta fica contínua.
                        # FOR0004M.GRE da Cobertura da OBRA-2: a V123 chega à VPROT101 (V801, «TOR 0,01») com M 1,6
                        # tf·m na ponta (barra 4027); com a rótula ela girava solta e se pendurava na quina da L102
                        # (barra de laje x = 14,35 com 20 kN × 1 kN no TQS)
                        ro = dados[outra.id][1]
                        if getattr(ro, "divisor_torcao", None) and ro.divisor_torcao < self.p("grelha_divisor_torcao_vigas"):
                            engastada = True
                        # VI.11i (D-2302): como o TQS, a ponta apoiada fica ligada (o .GRE não tem rótula; a torção da
                        # que recebe já tem J/100). Obra-padrão, Tipo: V10 sobre a V5 com M = −0,55 kN·m na ponta e
                        # reação +2,0 kN; com a rótula a V10 puxava a V5 (−4,9 kN). Critério 0 = rótula da D-51
                        if self.p("grelha_viga_apoiada_continua") >= 0.5:
                            engastada = True
                        self.estacoes[v.id].append((s, "viga", apoiada and ponta and not engastada))
                        if apoiada:                       # AT.1: apoio do vão da articulação em trecho (D-2290)
                            self.__dict__.setdefault("_apoios_em_viga", {}).setdefault(v.id, []).append(s)
                        nos.append((v, s, eixo))
                    self.pares_elo.append(nos)

    def _na_zona_dos_dois(self, ponto, *vigas) -> bool:
        """D-1223 (VI.10b, hipótese): encontro fora do polígono do pilar, mas dentro da zona de apoio das duas vigas no
        mesmo pilar (pontas encostadas na face, até b/2): cada viga já tem o seu nó apoiado ali, e um elo entre os dois
        nós apoiados é recusado pelo solver (S2-ELO-APOIO). Fica como o encontro dentro do pilar."""
        for pilar, _poli, _c in self.pilares:
            if all((vid, pilar.id) in self.zona_pilar
                   and any(s0 - 1e-3 <= _abscissa(eixo, ponto) <= s1 + 1e-3 for s0, s1 in self.zona_pilar[(vid, pilar.id)])
                   for vid, eixo in vigas):
                return True
        return False

    def _ponta_no_declarado(self, ponto, *vigas) -> bool:
        """D-3132: o encontro na ponta desenhada da viga que segue até o pilar escolhido como apoio, em que a outra também
        apoia (OBRA-10, V310 no canto da V309 junto ao P40: no .GRE a V309 termina no P40 e não liga na V310)."""
        pontas = getattr(self, "_pontas_no_declarado", {})
        for (v, eixo), (outra, _e) in (vigas, vigas[::-1]):
            for (vid, pid), s in pontas.items():
                if vid == v and (outra, pid) in self.zona_pilar and abs(_abscissa(eixo, ponto) - s) <= 1e-3:
                    return True
        return False

    def nascimentos_nas_vigas(self) -> None:
        for pilar in self._nascendo:
            t = trechos_do_pilar(self.ed, pilar)[0]          # o primeiro lance, que sobe desta planta (D-590)
            p = pt.ler(pilar, t.topo.pavimento_id, t.topo.indice)
            lance = p.lance(t.topo.pavimento_id)
            if lance is None:
                continue
            contorno = list(caixa_do_pilar(p, lance))
            c = pg.centroide(contorno)
            for v, r, eixo in self.vigas:
                s = _abscissa(eixo, c)
                if math.dist(_ponto_em(eixo, s), c) <= r.b / 2 + 1e-3 or preso_no_lado(contorno, r, lance.perfil):         # D-4165
                    self.estacoes[v.id].append((self._no_da_viga_no_pilar(v, eixo, s, contorno), "pilar_nascendo",
                                                False))

    def _no_da_viga_no_pilar(self, v, eixo, s, contorno) -> float:
        """TR.3 (D-1431, OBRA-11 02-SUPERIOR, P105 sobre a V902): o TQS faz o pilar nascer num nó da viga («49RP105
        49RV904» no LDF: o nó do cruzamento com a V904). O centroide do lance de cima pode cair a milímetros desse nó (a
        5 mm no P105) e a estação nova virava uma barra de 5 mm entre duas de 0,6 m: contraste de rigidez de 10⁶ e a
        grelha quase singular (o solver acusa mecanismo pelo resíduo). A estação que já existe na viga (encontro com
        outra viga, ponta ou vértice) dentro do contorno do pilar é o nó do nascimento, a mais próxima do centroide."""
        candidatas = [x for x, tipo, _rot in self.estacoes[v.id] if tipo in ("viga", "pilar")]
        candidatas += list(_acumulados(eixo))
        dentro = [x for x in candidatas if abs(x - s) > 1e-9
                  and pg.ponto_no_poligono(_ponto_em(eixo, x), contorno) != pg.FORA]
        return min(dentro, key=lambda x: (abs(x - s), x)) if dentro else s

    # --- lajes ------------------------------------------------------------------------------------------------------
    def lajes(self) -> None:
        aberturas = defaultdict(list)
        self._pelos_nos = []                                  # D-2934: contornos dos buracos fictícios
        for a in self.pav.aberturas:
            ra = pt.ler(a, self.pav.id, self.k)
            if len(ra.contorno) >= 3:
                aberturas[ra.laje_id].append([tuple(map(float, q)) for q in ra.contorno])
                if getattr(ra, "pelos_nos", False):
                    self._pelos_nos.append(aberturas[ra.laje_id][-1])
        self._aberturas = aberturas
        from estructo.piscinas.cargas_edificio import lajes_das_piscinas
        das_piscinas = lajes_das_piscinas(self.pav)
        # FR.4a (D-1065, D-1164): rebaixo e contorno das lajes deste nível, para achar a laje do outro lado da viga
        self._lajes_do_nivel = []
        for lj in self.pav.lajes:
            rl = pt.ler(lj, self.pav.id, self.k)
            if rampas.nivel_na_grelha(rl, self._das_rampas) == self.nivel and len(rl.contorno) >= 3 and lj.id not in das_piscinas \
                    and lj.id not in self._patamares_soltos:
                self._lajes_do_nivel.append((lj.id, float(getattr(rl, "rebaixo", 0.0) or 0.0),
                                             [tuple(map(float, q)) for q in rl.contorno],
                                             [[tuple(map(float, q)) for q in f] for f in rl.furos if len(f) >= 3]))
        self._desniveis_avisados = set()
        for laje in sorted(self.pav.lajes, key=ordem_estavel):
            r = pt.ler(laje, self.pav.id, self.k)
            if rampas.nivel_na_grelha(r, self._das_rampas) != self.nivel:
                continue                                  # K.9a2: cada nível auxiliar tem a sua grelha
            if laje.id in self._patamares_soltos:
                self.aviso("K3-PATAMAR-NOS-LANCES", f"{laje.nome}: patamar sem viga, pilar nem laje com apoio no "
                           "nível; fica fora da grelha e o peso e as cargas dele vão com os lances que chegam nele às "
                           "pontas de fora (escada em viga quebrada, hipótese D-1428)", laje.id)
                continue
            if laje.id in das_piscinas:                       # D-834: o fundo da piscina elevada chega pelas reações
                if any(p.elevada and laje.id in p.lajes for p in self.pav.piscinas):
                    self.aviso("K3-PISCINA-ELEVADA", f"{laje.nome}: fundo de piscina elevada fora da grelha; entram as "
                               "reações das cascas da piscina nas vigas e nos pilares (D-834)", laje.id)
                else:
                    self.aviso("K3-PISCINA-NO-SOLO", f"{laje.nome}: fundo de piscina ou reservatório no solo fora da "
                               "grelha; descarrega no terreno", laje.id)
                continue
            if len(r.contorno) < 3:
                self.aviso("K3-SEM-ORIGEM", f"{laje.nome}: laje sem contorno, fora da grelha", laje.id)
                continue
            self._nerv, self._laje_atual = None, laje
            if r.tipo != "Maciça":
                self._nerv = self.nervuras(laje, r)
                if self._nerv is None:
                    continue
            if abs(float(r.rebaixo)) > 1e-9:
                self.aviso("K3-REBAIXO", f"{laje.nome}: laje rebaixada ({float(r.rebaixo) * 100:g} cm) no plano da "
                           "grelha; a excentricidade em relação às vigas fica para o K.3d", laje.id)
            contorno = [tuple(map(float, q)) for q in r.contorno]
            vazios = [[tuple(map(float, q)) for q in f] for f in r.furos if len(f) >= 3] + aberturas[laje.id]
            # o radier e a laje sobre base elástica têm a regra medida deles no bordo (D-2817)
            self._bordo_tqs = (self._nerv is None and self.p("grelha_bordo_livre_tqs") >= 0.5
                               and not any(getattr(r, k, None) for k in _BASE_ELASTICA))
            self._muros_laje = self.muros_da_laje(r)
            obstaculos = vazios + [poli for _v, _r, _e, fx in self.faixas for poli in fx] + \
                [poli for _p, poli, _c in self.pilares] + [poli for _m, _l, fx in self._muros_laje for poli in fx]
            regiao = (contorno, obstaculos)
            # K.3d5b (D-1070): o pilar sem viga no meio da laje maciça corta também a linha que corre sobre a face
            centrais = [poli for pilar, poli, _c in self.pilares if self._pilar_central(laje, pilar, poli)]
            # K.3d5g (D-1074): a linha sobre a face do pilar que apoia viga e sai da largura dela também para nele (borda
            # incluída), como no
            # .GRE do Piso 1 do EST-CT-D4-P2 (a x = 10,15, sobre a face do P3 de borda, apoia no pilar pelo G11 em
            # (10,15; 0)); o pilar sem viga segue a D-1070/D-1071 (`centrais`; com o critério 0, o G11 por face)
            com_viga = {no for zonas in self.zonas.values() for _a, _b, _s, no in zonas}
            de_viga = {v.origem[0].elemento_id for v in self.vinculos.values() if v.no in com_viga}
            faixas_v = [poli for _v, _r, _e, fx in self.faixas for poli in fx]
            colados = centrais + [poli for pilar, poli, _c in self.pilares if pilar.id in de_viga and any(
                all(pg.ponto_no_poligono(q, f) == pg.FORA for f in faixas_v) for q in poli)]   # sai da viga
            if self._bordo_tqs:
                # VI.11e6c: também no pilar sem viga no bordo livre da laje a linha sobre a face para nele (P12 do Piso 1 do
                # EST-OP-LAJES-PUN, faceado no bordo de cima: a x = 17,50, sobre a face da direita, acaba na face de baixo)
                colados += [poli for pilar, poli, _c in self.pilares if pilar.id not in de_viga
                            and not any(poli is q for q in centrais)]
            if self._nerv is None and self.p("grelha_furo_sem_linha_na_borda") >= 0.5:
                # D-2461 (VI.11e3): na maciça, a linha sobre a borda do furo para nele, como no .GRE do TQS V25
                # (furos da laje e aberturas da planta: o furo do TQS volta pelo LDF como abertura)
                colados += vazios
            fj = 1.0 / self.p("grelha_divisor_torcao_lajes")
            xs = [q[0] for q in contorno]
            ys = [q[1] for q in contorno]
            if self._nerv is None:
                linhas = {"y": _linhas_de(min(xs), max(xs), self.o[0], self.e),
                          "x": _linhas_de(min(ys), max(ys), self.o[1], self.e)}
                malha = {"y", "x"}
            else:                    # K.3d8b: linhas nas nervuras, a cada intereixo; S.5a: na treliçada, só as vigotas
                linhas = {d: list(self._nerv.get("posicoes", {})[d]) if d in self._nerv.get("posicoes", {})
                          else _linhas_de(min(v), max(v), self._nerv["origem"][d], self._nerv["intereixo"][d])
                          if d in self._nerv["intereixo"]
                          else _linhas_de(min(v), max(v), self.o[k], self._nerv["espacamento"])
                          if self._nerv["espacamento"] > 0.0 else []
                          for d, v, k in (("y", xs, 0), ("x", ys, 1))}
                malha = {d for d in ("y", "x") if d not in self._nerv["intereixo"]}
                if self._nerv.get("bases") and not self._nerv.get("trelicada") and \
                        self.p("grelha_nervurada_celulas_tqs") >= 0.5:
                    self.nervuras_largas(linhas, xs, ys)
                    if vazios and self._faixas_divididas_nos_furos():
                        self._largas_nas_bordas_dos_furos(linhas, vazios)                                  # D-3017
            if self._nerv is not None and (self._nerv.get("fileiras") or self._nerv.get("pontas_uni") or (
                    self._nerv.get("bases") and self.p("grelha_nervurada_faixa_borda") >= 0.5)):
                self._laje_atual = laje
                self.faixas_de_borda(linhas, regiao)
            limites = {}                     # S.5: nervura transversal da abertura, linha só no comprimento dela
            if (self._nerv or {}).get("pontas_uni") and self._uni_pedido:
                self.macicos_da_unidirecional(linhas, limites)             # D-2556 e D-2557
            if vazios and (self._nerv or {}).get("bases") and not self._nerv.get("trelicada") and \
                    self.p("grelha_nervurada_bi_furo_tqs") >= 0.5:
                self.particao_dos_furos(regiao, linhas, limites, vazios) or \
                    self.molduras_da_bidirecional(linhas, limites, vazios)     # D-2934 e D-2616
            for rr in (self._nerv or {}).get("nervuras", ()):
                d_nerv = "y" if (self._nerv["trelicada"] == "x") else "x"
                k0, k1 = (0, 1) if d_nerv == "y" else (1, 0)
                c = round((min(q[k0] for q in rr) + max(q[k0] for q in rr)) / 2, 9)
                linhas[d_nerv] = sorted(set(linhas[d_nerv]) | {c})
                limites.setdefault((d_nerv, c), []).append((min(q[k1] for q in rr), max(q[k1] for q in rr)))
            for mc in (self._nerv or {}).get("macicos", ()):      # VI.3d (D-1413): longitudinais do maciço do buraco
                d_m = self._nerv["trelicada"]
                self._nerv.setdefault("mac", {})
                for c in mc["longitudinais"]:
                    linhas[d_m] = sorted(set(linhas[d_m]) | {c})
                    limites.setdefault((d_m, c), []).append(mc["limite"])
                    self._nerv["mac"][c] = mc["b"]
                    self._nerv.setdefault("mac_lim", {}).setdefault(c, []).append(mc["limite"])
            if self._nerv is not None and self._nerv.get("travamentos"):
                # VI.10b9 (D-1280): nervura de travamento da faixa sem bloco: de viga a viga quando atravessa todas as
                # colunas, senão só de vigota a vigota
                d_tr = "y" if self._nerv["trelicada"] == "x" else "x"
                self._nerv["trav"], self._nerv["trav_lim"] = {d_tr: {}}, {}
                k_tr = 0 if d_tr == "y" else 1
                ja = [(min(q[k_tr] for q in rr), max(q[k_tr] for q in rr),
                       min(q[1 - k_tr] for q in rr), max(q[1 - k_tr] for q in rr)) for rr in self._nerv.get("nervuras", ())]
                for c, b, lim in self._nerv["travamentos"]:
                    if any(a - pg.TOL <= c <= z + pg.TOL and (lim is None or (lim[0] < t1 and lim[1] > t0)
                                                              or self._nerv.get("transversal_bloco") is None)
                           for a, z, t0, t1 in ja):
                        continue                           # a faixa é a nervura da abertura (P.14f), já na grelha
                    linhas[d_tr] = sorted(set(linhas[d_tr]) | {c})
                    self._nerv["trav"][d_tr][c] = max(b, self._nerv["trav"][d_tr].get(c, 0.0))
                    self._nerv["trav_lim"].setdefault((d_tr, c), []).append((lim, b))
                    if lim is not None and limites.get((d_tr, c), [None]) is not None:
                        limites.setdefault((d_tr, c), []).append(lim)
                    elif lim is None:
                        limites[(d_tr, c)] = None          # a faixa inteira: sem limite na linha
            # D-2460: capitel da maciça lisa: linhas a mais só dentro dele e barras com a altura dele
            self._cap_mac = self.capitel_macica_na_malha(r, linhas, limites) if self._nerv is None else None
            self._macico = None
            celulas_tqs = self._nerv is not None and self._nerv.get("bases") and not self._nerv.get("trelicada") \
                and self.p("grelha_nervurada_celulas_tqs") >= 0.5
            if self._nerv is not None and self._nerv.get("bases") and not self._nerv.get("trelicada") and (
                    celulas_tqs or (self._nerv.get("capiteis") and self.p("grelha_capitel_malha_tqs") >= 0.5)):
                self._macico = self._nerv.get("particao") or self.malha_do_capitel(contorno, vazios, todas=celulas_tqs)
                for (d_f, c_f) in self._macico["fixas"]:
                    if not any(abs(c_f - x) < 1e-6 for x in linhas[d_f]):
                        linhas[d_f] = sorted(linhas[d_f] + [c_f])
            self.linhas_dos_pilares(contorno, linhas, centrais, limites, vazios)
            self._nos_na_faixa = {}                         # D-2982: (vigota, coordenada) → nós dela dentro da faixa da viga
            trechos, cortados = {}, {}
            for direcao in ("y", "x"):
                # K.3d6b: as linhas da malha (não as nervuras, que são físicas) perdem o trecho a menos de `dmin` de
                # um lado paralelo do contorno (CRITGRE, D-97); a linha sobre o lado fica. S.5d (D-192, 30/11/2026): a
                # face paralela de viga só conta com `grelha_distancia_face_viga` (padrão 0): no TQS V26 (Piso 3 do
                # CT-D4, maciça de 35 cm de malha) a linha a 2,5 cm da face da viga existe e chega ao pilar.
                # A face só quase paralela (T.1b3, D-796) continua contando: é ela que evita as barras de milímetros
                lados = [contorno] + [poli for _v, _r, _e, fx in self.faixas for poli in fx] + \
                    [poli for _m, _l, fx in self._muros_laje for poli in fx]
                so_inclinados = () if self.p("grelha_distancia_face_viga") >= 0.5 else \
                    tuple(id(poli) for _v, _r, _e, fx in self.faixas for poli in fx)
                # VI.11j (D-2304): a linha da malha exatamente sobre a face de uma viga sai, como no .GRE do TQS
                # (FOR0003M da Transição da obra-padrão, vigas de 20 cm: sem as linhas y = 4,9 e x = 4,9 da malha de
                # 35 cm; com vigas de 15 cm a linha a 2,5 cm da face fica). Antes ela ficava e, no pilar, dava apoios
                # de laje que tiravam carga da viga (V6 no P7 −7 %)
                faces_que_tiram = tuple(id(poli) for _v, _r, _e, fx in self.faixas for poli in fx) \
                    if self.p("grelha_linha_na_face_viga_sai") >= 0.5 else ()
                trechos[direcao], cortados[direcao] = {}, {}
                for c in linhas[direcao]:
                    na_viga = self.viga_ao_longo_da_celula(direcao, c)
                    reg_c = (regiao[0], [o for o in regiao[1] if id(o) not in na_viga]) if na_viga else regiao
                    lados_c = [o for o in lados if id(o) not in na_viga] if na_viga else lados
                    trechos[direcao][c], cortados[direcao][c] = _longe_dos_lados(
                        *_reta(direcao, c), _intervalos(*_reta(direcao, c), self.regiao_da_linha(reg_c, direcao, c),
                                                        colados), lados_c,
                        self.dmin if direcao in malha else 0.0, so_inclinados,
                        faces_que_tiram if direcao in malha else ())
                    if self._bordo_tqs:
                        trechos[direcao][c] = self.sem_toco_do_bordo_ao_pilar(direcao, c, self.sem_o_bordo_livre(
                            direcao, c, trechos[direcao][c], contorno), contorno)
                    trechos[direcao][c] = self.vigota_solta_na_faixa_da_viga(direcao, c, trechos[direcao][c], regiao, colados)
                    trechos[direcao][c] = self.trechos_do_pilar(direcao, c, trechos[direcao][c])
                    if direcao in malha and self._nerv is None:      # só a malha da maciça (nervura é física, D-2101)
                        trechos[direcao][c] = self.sem_toco_junto_ao_pilar(direcao, c, trechos[direcao][c], contorno)
                    if self._macico and (direcao, c) in self._macico["fixas"]:     # K.3d5n (D-1082)
                        trechos[direcao][c] = [(max(a, lo), min(b, hi)) for a, b in trechos[direcao][c]
                                               for lo, hi in self._macico["fixas"][(direcao, c)]
                                               if min(b, hi) - max(a, lo) > pg.TOL
                                               and self.do_lado_das_celulas(direcao, c, max(a, lo), min(b, hi), lo, hi, contorno)]
                        trechos[direcao][c] = self.sem_toco_na_nervura_larga(direcao, trechos[direcao][c])
                    trechos[direcao][c] = self.sem_toco_da_faixa_em_outra_ponta(direcao, c, trechos[direcao][c], contorno)
                    if limites.get((direcao, c)):
                        trechos[direcao][c] = [(max(a, lo), min(b, hi)) for a, b in trechos[direcao][c]
                                               for lo, hi in limites[(direcao, c)]
                                               if min(b, hi) - max(a, lo) > pg.TOL]
                        trechos[direcao][c] = self.ate_a_vigota_na_faixa_da_viga(
                            direcao, c, trechos[direcao][c], limites[(direcao, c)], linhas["x" if direcao == "y" else "y"])
                    trechos[direcao][c] = self.sem_toco_da_viga_a_vigota(
                        direcao, c, trechos[direcao][c], linhas["x" if direcao == "y" else "y"])
                sem_transversal = self._nerv is not None and direcao not in self._nerv["intereixo"] and \
                    self._nerv.get("espacamento", 1.0) <= 0.0
                if not any(trechos[direcao].values()) and not sem_transversal:   # laje menor que a malha: pelo centroide
                    cx, cy = pg.centroide(contorno)
                    c = round(cx if direcao == "y" else cy, 9)
                    linhas[direcao] = sorted(linhas[direcao] + [c])
                    trechos[direcao][c] = _intervalos(*_reta(direcao, c), regiao, colados)
            self.malha_na_faixa_da_viga_obliqua(linhas, trechos, regiao)
            if self._nerv is not None and self._nerv.get("pontas_no_bloco"):      # D-2553
                from estructo.lajes import trelicada as tl
                d_v = self._nerv["trelicada"]
                pontas, partidas = self._nerv["pontas_no_bloco"], self._nerv.get("partidas", {})
                novos = {}
                for c, tr in trechos[d_v].items():
                    pa = next((p for e, p in partidas.items() if abs(e - c) < 1e-6), None)
                    if pa is None:
                        novos[c] = tl.recuar_ate_o_bloco(c, tr, pontas,
                                                         borda=c in self._nerv.get("faixas_borda", {}).get(d_v, {}))
                        continue
                    for (eixo, b), trs in zip((pa.cortada, pa.sobra), tl.partir_vigota(pa, tr, pontas)):   # D-2631
                        novos[eixo], cortados[d_v][eixo] = trs, cortados[d_v].get(c, ())
                        self._nerv.setdefault("partes", {})[eixo] = (b, c)
                trechos[d_v], linhas[d_v] = novos, sorted(novos)
                self.faixa_da_ponta_ate_a_tira(trechos["y" if d_v == "x" else "x"], "y" if d_v == "x" else "x")
            macicos_uni = (self._nerv or {}).get("macicos_uni") or (self._nerv or {}).get("molduras")
            for (d_c, c_c), vaos in (macicos_uni or {}).get("cortadas", {}).items():          # D-2556
                trechos[d_c][c_c] = [q for a, b in trechos[d_c][c_c] for q in _sem_os_vaos(a, b, vaos)]
            antes = len(self.barras)
            # D-2308: com o critério, a regra vale também nos pilares com viga (o TQS não cria o nó a até 5 cm da
            # ponta da linha que chega à face, «Dist min para intersec prox a ponta de barra» do CRITGRE.DAT)
            suprimidos = self.cruzamentos_junto_ao_pilar(linhas, centrais)
            if self.p("grelha_cruzamento_junto_face_todo_pilar") >= 0.5:
                outros = [poli for _p, poli, _c in self.pilares if not any(poli is q for q in centrais)]
                suprimidos |= self.cruzamentos_junto_ao_pilar(linhas, outros, atravessa=True)
            if self._nascendo and self.p("grelha_cruzamento_junto_pilar_nasce_laje") >= 0.5 and not self.pavimento_nervurado():
                suprimidos |= self.cruzamentos_junto_ao_pilar(linhas, self.secoes_nascendo_na_laje())   # D-2560
            pontas = set()
            if self.p("grelha_trelicada_travamento_degraus") >= 0.5:
                # D-2334: a nervura de travamento limitada de vigota a vigota começa NO nó da vigota (TQS: x = 0,0875
                # da vigota y = 3,97 à face do P6, 3 cm adiante); a ponta dela não é cruzamento «junto da face»
                pontas = {(d_l, c_l, v) for (d_l, c_l), lims in limites.items() if lims
                          and c_l in (self._nerv or {}).get("trav", {}).get(d_l, {}) for lm in lims for v in lm}
            if self._macico and "larguras" in self._macico:
                # D-2934: a tira entre dois furos acaba no eixo da que a cruza, com nó também junto da face do pilar (x = 42,045 do
                # FOR0010MSE.GRE da OBRA-7, 3,75 cm antes dela); sem ele a tira ficava solta
                pontas |= {(d_l, c_l, v) for d_l in ("y", "x") for c_l, trs in trechos[d_l].items() for tr in trs for v in tr}
            if pontas and suprimidos:
                outra_de = {"x": "y", "y": "x"}
                r6 = lambda d_l, c_l, v: (d_l, round(c_l, 5), round(v, 5))          # noqa: E731
                chaves = {r6(d_l, c_l + a, v + b) for d_l, c_l, v in pontas for a in (-1e-6, 1e-6) for b in (-1e-6, 1e-6)}
                suprimidos = {(d_s, c_s, c2) for d_s, c_s, c2 in suprimidos
                              if r6(d_s, c_s, c2) not in chaves and r6(outra_de[d_s], c2, c_s) not in chaves}
            if suprimidos and self._macico and self._macico.get("larguras_nos_furos"):
                suprimidos -= self._pontas_da_faixa_junto_do_pilar(linhas, trechos, suprimidos)
            # K.3d5b (D-1071): o pilar sem viga no meio da laje não corta a largura tributária das linhas vizinhas (no
            # .GRE do TQS V26 todas as barras da laje lisa do Piso 1 têm a largura da malha, 35 cm, mesmo junto do P8)
            regiao_largura = (contorno, [o for o in obstaculos if not any(o is p for p in centrais)])
            self._cobertura = trechos if (self._macico or self._cap_mac) else None
            if self._nerv is not None:
                self._com_nervuras.add(laje.id)
            for direcao, c, c2 in suprimidos:                  # D-3899: junto do pilar o cruzamento dentro da viga também fica sem nó
                p0, d = _reta(direcao, c)
                self._sem_no.add((round(p0[0] + c2 * d[0], 3), round(p0[1] + c2 * d[1], 3)))
            for direcao, outra in (("y", "x"), ("x", "y")):
                for c in linhas[direcao]:
                    # a linha cruzada que perdeu, pela distância mínima, o trecho que passa aqui não cria nó
                    cruzam = [c2 for c2 in linhas[outra]
                              if not any(a + pg.TOL < c < b - pg.TOL for a, b in cortados[outra].get(c2, ()))
                              and (direcao, c, c2) not in suprimidos]
                    if self._macico:      # K.3d5n: a linha do maciço só cruza onde existe
                        # D-2121: a linha da célula dentro da viga cruza também as do maciço no toco delas
                        dentro_viga = bool(self.viga_ao_longo_da_celula(direcao, c))
                        cruzam = [c2 for c2 in cruzam if dentro_viga or (outra, c2) not in self._macico["fixas"] and
                                  (outra, c2) not in self._macico.get("presas", ()) or
                                  any(a - pg.TOL <= c <= b + pg.TOL for a, b in trechos[outra][c2])]
                    if macicos_uni:       # D-2556: a barra curta da região maciça só dá nó onde existe
                        cruzam = [c2 for c2 in cruzam if (outra, c2) not in limites or
                                  any(a - pg.TOL <= c <= b + pg.TOL for a, b in trechos[outra][c2])]
                        cruzam += [q for q in macicos_uni["nos"].get((direcao, c), ()) if q not in cruzam]
                    na_viga = self.viga_ao_longo_da_celula(direcao, c)
                    reg_l = (regiao_largura[0], [o for o in regiao_largura[1] if id(o) not in na_viga]) \
                        if na_viga else regiao_largura
                    for t0, t1 in trechos[direcao][c]:
                        self.linha_de_laje(laje, r, *_reta(direcao, c), t0, t1, cruzam, reg_l, fj, direcao,
                                           linhas[direcao], c)
            if self._nerv is None and vazios and self.p("grelha_laje_ate_o_furo_encostado") >= 0.5:
                self.laje_ate_o_furo_encostado(laje, r, linhas, trechos, contorno, vazios, fj)
            self.ligar_pilares_entre_linhas(laje)
            if len(self.barras) == antes:
                self.erro("K3-LAJE-SEM-BARRA", f"{laje.nome}: nenhuma barra da malha cabe na laje (carga perdida)",
                          laje.id)

    def capitel_macica_na_malha(self, r, linhas, limites) -> dict | None:
        """D-2460 (VI.11e2): capitel da laje maciça lisa como o TQS V25 (FOR0005M.GRE do Tipo do EST-OP-LAJES, malha
        de 35 cm, capitéis 1,60 × 1,60 de 26 cm na laje de 16): entre duas linhas da malha que cercam o capitel entram
        `grelha_capitel_macica_divisoes` linhas a mais, igualmente espaçadas, só as que caem na caixa do capitel e só
        no comprimento dele (y = 4,375 … 5,775 de x = 4,2 a 5,8); as linhas da malha seguem inteiras. Devolve os
        polígonos, a altura total e a largura das barras do capitel (espaçamento da malha / (divisões + 1))."""
        h = float(getattr(r, "espessura_capitel", 0.0) or 0.0)
        polis = [[tuple(map(float, q)) for q in c] for c in (getattr(r, "capiteis_macica", None) or ()) if len(c) >= 3]
        if not polis or not h > float(r.espessura) + 1e-9:
            return None
        n = int(round(self.p("grelha_capitel_macica_divisoes")))
        originais = {d: sorted(linhas[d]) for d in ("y", "x")}       # dois capitéis na mesma faixa não dividem duas vezes
        for poli in polis:
            xs, ys = [q[0] for q in poli], [q[1] for q in poli]
            for direcao, (lo, hi), (a, b) in (("y", (min(xs), max(xs)), (min(ys), max(ys))),
                                              ("x", (min(ys), max(ys)), (min(xs), max(xs)))):
                base = originais[direcao]
                novas = [c0 + (c1 - c0) * j / (n + 1) for c0, c1 in zip(base, base[1:]) for j in range(1, n + 1)]
                for c in novas:
                    c = round(c, 9)
                    if not lo - pg.TOL <= c <= hi + pg.TOL or any(abs(c - x) < 1e-6 for x in base):
                        continue
                    # VI.11e3 (D-2461): a linha que outro capitel da mesma faixa já criou ganha também o trecho deste
                    # (antes só o primeiro capitel da faixa tinha a malha dividida nessa direção: P7 do Tipo)
                    feita = next((x for x in linhas[direcao] if abs(c - x) < 1e-6), None)
                    if feita is None:
                        linhas[direcao] = sorted(linhas[direcao] + [c])
                        limites.setdefault((direcao, c), []).append((a, b))
                    elif limites.get((direcao, feita)):          # linha inteira (de pilar, de viga) fica inteira
                        limites[(direcao, feita)].append((a, b))
        return {"poligonos": polis, "h": h, "b": self.e / (n + 1)}

    def sem_os_furos_dos_blocos(self, regiao, direcao):
        """D-2631: a região sem os furos em que os blocos encostam: a vigota ao lado deles guarda a mesa do intereixo e a carga
        dela, como no .GRE do TQS."""
        k = 0 if direcao == "x" else 1

        def caixa(o):
            return [v for i in (k, 1 - k) for v in (min(q[i] for q in o), max(q[i] for q in o))]
        furos = [[*vao, *larg] for vao, larg in self._nerv["furos_nos_blocos"]]
        return regiao[0], [o for o in regiao[1] if not any(max(abs(a - b) for a, b in zip(caixa(o), f)) < 1e-6 for f in furos)]

    def regiao_da_linha(self, regiao, direcao, c):
        """K.3d5e (D-1073): na nervurada bidirecional, a linha que não cai numa nervura, pedida por um pilar dentro de um
        capitel (`linhas_dos_pilares`), só existe na parte maciça: para na célula do primeiro vazio (o vazio com meio intereixo em volta, até as
        nervuras vizinhas). No .GRE do Piso 2 do EST-CT-D4-P2 (TQS V26) as linhas x = 9,4, 10,0 e 10,6 do capitel do P8
        vão de y = 3,2 a 6,8 (da nervura antes do primeiro vazio à depois do último); as nervuras x = 9,7 e 10,3 vão até a
        viga. Sem isso a linha do pilar atravessava os vazios como nervura até a viga de borda e apoiava no P3."""
        nv = self._nerv
        if not nv or not nv.get("bases") or direcao not in nv.get("intereixo", {}) or nv.get("trelicada"):
            return regiao
        if (direcao, c) not in getattr(self, "_linha_do_pilar", {}):
            return regiao                       # só a linha de pilar dentro de capitel (o caso medido)
        e, o = nv["intereixo"][direcao], nv["origem"][direcao]
        if e <= 0.0 or abs((c - o) / e - round((c - o) / e)) < 1e-6:
            return regiao                                              # linha numa nervura
        ex, ey = (nv["intereixo"].get("y", e), nv["intereixo"].get("x", e))
        celulas = []
        for x0, x1, y0, y1 in nv["bases"]:
            if (direcao == "y" and x0 < c < x1) or (direcao == "x" and y0 < c < y1):
                mx, my = (x0 + x1) / 2, (y0 + y1) / 2
                celulas.append([(mx - ex / 2, my - ey / 2), (mx + ex / 2, my - ey / 2), (mx + ex / 2, my + ey / 2),
                                (mx - ex / 2, my + ey / 2)])
        return (regiao[0], regiao[1] + celulas) if celulas else regiao

    def ate_a_vigota_na_faixa_da_viga(self, direcao, c, trechos, limites, cruzadas) -> list:
        """D-2982 (hipótese): a transversal limitada de vigota a vigota chega à vigota também quando a faixa de uma viga para a
        linha até `grelha_distancia_contorno` (5 cm) antes dela; o nó fica no trecho da vigota dentro da faixa. FOR0007M.GRE do TQS V25
        da OBRA-10, P34 (canto de duas vigas a 45°): a y = 22,115 vai da face do pilar (18,085) à vigota x = 18,122; cortada na
        faixa da viga, em 18,120, ficava solta, e a vigota não apoiava no pilar."""
        if self.p("grelha_transversal_ate_a_vigota") < 0.5 or not (self._nerv or {}).get("trelicada"):
            return trechos
        saida = []
        for t0, t1 in trechos:
            for lo, hi in limites:
                for ponta, alvo in ((t0, lo), (t1, hi)):
                    falta = (ponta - alvo) if ponta == t0 else (alvo - ponta)
                    vigota = next((x for x in cruzadas if abs(x - alvo) < 1e-6), None)
                    if vigota is None or not pg.TOL < falta <= self.dmin:
                        continue
                    q = (vigota, c) if direcao == "x" else (c, vigota)
                    if not any(pg.ponto_no_poligono(q, poli) == pg.DENTRO for _v, _r, _e, fx in self.faixas for poli in fx):
                        continue
                    self._nos_na_faixa.setdefault(("y" if direcao == "x" else "x", vigota), []).append(c)
                    t0, t1 = (vigota, t1) if ponta == t0 else (t0, vigota)
            saida.append((t0, t1))
        return saida

    def malha_na_faixa_da_viga_obliqua(self, linhas, trechos, regiao) -> None:
        """D-3785: na laje maciça as linhas do TQS vão ao eixo da viga, e na viga oblíqua à malha duas linhas podem se cruzar entre a
        face e o eixo dela. FOR0004M.GRE do Tipo do EST-OP-OBLIQUA (TQS V26), V9 a 45° com 20 cm:
        - os 13 cruzamentos a 7 cm do eixo dela (0,35; 5,25 … 4,55; 9,45) têm nó, a 10 cm da ponta das duas linhas;
        - no canto dela com a V6 (P8), a y = 9,80 vai de eixo a eixo (4,80 a 5,00), embora as faixas das duas vigas se toquem ali.
        O cruzamento a até `grelha_distancia_contorno` da ponta de uma das linhas segue sem nó, como junto do pilar (D-3784)."""
        if self._nerv is not None or self.p("grelha_cruzamento_faixa_viga_obliqua") < 0.5:
            return
        obliquas = [(a, b, float(v.b) / 2.0) for _v, v, eixo in self.vigas for a, b in zip(eixo, eixo[1:])
                    if min(abs(b[0] - a[0]), abs(b[1] - a[1])) > SENO_MINIMO * math.dist(a, b)]
        if not obliquas:
            return
        contorno = regiao[0]
        pilares = [poli for _p, poli, _c in self.pilares]
        dmin = self.dmin + (self.c_ponta_no_pilar() if self.p("grelha_cruzamento_ponta_macica") >= 0.5 else 0.0)

        def cortes(direcao, c):
            return [t for a, b, _m in obliquas if (t := _corte_reta(*_reta(direcao, c), a, b)) is not None]
        eixos = {(d, c): cortes(d, c) for d in ("y", "x") for c in linhas[d]}
        for cx in linhas["y"]:
            for cy in linhas["x"]:
                q = (cx, cy)
                if any(pg.distancia_ponto_segmento(q, a, b) < m - pg.TOL for a, b, m in obliquas) and \
                        pg.ponto_no_poligono(q, contorno) != pg.FORA and \
                        all(pg.ponto_no_poligono(q, poli) == pg.FORA for poli in pilares) and \
                        all(abs(t - v) > dmin + pg.TOL for t, v in ((t, cy) for t in eixos[("y", cx)])) and \
                        all(abs(t - v) > dmin + pg.TOL for t, v in ((t, cx) for t in eixos[("x", cy)])):
                    self._nos_na_faixa.setdefault(("y", cx), []).append(cy)
                    self._nos_na_faixa.setdefault(("x", cy), []).append(cx)
        for direcao in ("y", "x"):
            for c in linhas[direcao]:
                p0, d = _reta(direcao, c)
                todos = sorted(t for _v, _r, eixo in self.vigas for a, b in zip(eixo, eixo[1:])
                               if (t := _corte_reta(p0, d, a, b)) is not None)
                for a, b in zip(todos, todos[1:]):
                    m = (a + b) / 2.0
                    if b - a <= 2.0 * dmin or not any(abs(t - x) <= pg.TOL for t in eixos[(direcao, c)] for x in (a, b)) or \
                            any(t0 < b - pg.TOL and t1 > a + pg.TOL for t0, t1 in trechos[direcao][c]):
                        continue
                    pontos = [(p0[0] + t * d[0], p0[1] + t * d[1]) for t in (a, m, b)]
                    if pg.ponto_no_poligono(pontos[1], contorno) == pg.FORA or any(
                            pg.ponto_no_poligono(q, poli) != pg.FORA for q in pontos for poli in pilares) or not all(
                            any(pg.ponto_no_poligono(pontos[1], poli) != pg.FORA for poli in fx)
                            for t in (a, b) for fx in self._faixas_no_eixo(p0, d, t)):
                        continue
                    trechos[direcao][c] = sorted([*trechos[direcao][c], (m - MEIO_TRECHO_NA_FAIXA, m + MEIO_TRECHO_NA_FAIXA)])

    def _faixas_no_eixo(self, p0, d, t) -> list:
        """As faixas das vigas cujo eixo a reta corta no parâmetro t."""
        return [fx for _v, _r, eixo, fx in self.faixas if any(
            (x := _corte_reta(p0, d, a, b)) is not None and abs(x - t) <= pg.TOL for a, b in zip(eixo, eixo[1:]))]

    def sem_toco_da_viga_a_vigota(self, direcao, c, trechos, vigotas) -> list:
        """D-2986: o pedaço de uma nervura de travamento que só liga uma viga à primeira vigota ao lado dela, mais curto que meio
        bloco (`grelha_trelicada_toco_viga_vigota` × largura do bloco), não tem barra. FOR*M.GRE do TQS da OBRA-10, da OBRA-2 e da
        OBRA-12: sem barra os 9 pedaços de até 0,185 m, com barra os 6 a partir de 0,202 m (blocos de 0,40 m). O que chega a um
        pilar fica (D-2982). É a mesma razão do D-1450: o toco não trava nada, e aqui ele leva a carga da vigota à viga errada."""
        nv = self._nerv or {}
        limite = self.p("grelha_trelicada_toco_viga_vigota") * (nv.get("bloco") or 0.0)
        if limite <= 0.0 or c not in nv.get("trav", {}).get(direcao, {}):
            return trechos
        saida = []
        for t0, t1 in trechos:
            dentro = [x for x in vigotas if t0 - pg.TOL <= x <= t1 + pg.TOL]
            if len(dentro) == 1 and t1 - t0 < limite - pg.TOL and min(dentro[0] - t0, t1 - dentro[0]) <= pg.TOL:
                alem = t1 + 1e-3 if dentro[0] - t0 <= pg.TOL else t0 - 1e-3               # logo depois da ponta do lado da viga
                q = (alem, c) if direcao == "x" else (c, alem)
                na_viga = any(pg.ponto_no_poligono(q, poli) != pg.FORA for _v, _r, _e, fx in self.faixas for poli in fx)
                if na_viga and not any(pg.ponto_no_poligono(q, poli) != pg.FORA for _p, poli, _c in self.pilares):
                    continue                              # muro, furo e bordo livre ficam: não há caso medido
            saida.append((t0, t1))
        return saida

    def vigota_solta_na_faixa_da_viga(self, direcao, c, trechos, regiao, colados=()) -> list:
        """D-3138: a vigota da treliçada que entra na faixa de uma viga paralela onde nada a apoia segue dentro da faixa até o
        próximo apoio (sem apoio lá, fica como estava), na própria laje e do lado de coordenada maior do eixo (o lado da
        D-1976). FOR0006M.GRE do TQS V25 da OBRA-10, L202: a vigota x = 18,529, a 6 cm do eixo da V216 (19 cm), vai até a V205, em y = 28,191; cortada no fim da
        V216, em 28,773, ficava solta."""
        if self.p("grelha_vigota_solta_na_faixa_da_viga") < 0.5 or direcao != (self._nerv or {}).get("trelicada"):
            return trechos
        p0, d = _reta(direcao, c)
        saida = []
        for t0, t1 in trechos:
            for t, sentido in ((t0, -1.0), (t1, 1.0)):
                alem = (p0[0] + (t + sentido * 0.02) * d[0], p0[1] + (t + sentido * 0.02) * d[1])
                if pg.ponto_no_poligono(alem, regiao[0]) == pg.FORA or not self._na_faixa_paralela(alem, d) or \
                        self._apoio_na_ponta(p0, d, t, sentido):
                    continue
                paralelas = {id(poli) for _v, _r, _e, fx in self.faixas for poli in fx
                             if _ao_longo(poli, p0, d, 0 if direcao == "y" else 1) and pg.ponto_no_poligono(alem, poli) == pg.DENTRO}
                livres = _intervalos(p0, d, (regiao[0], [o for o in regiao[1] if id(o) not in paralelas]), colados)
                novo = next((a if sentido < 0 else b for a, b in livres if a - pg.TOL <= t <= b + pg.TOL), t)
                if (novo - t) * sentido > pg.TOL and self._apoio_na_ponta(p0, d, novo, sentido):      # sem apoio lá, fica
                    t0, t1 = (novo, t1) if sentido < 0 else (t0, novo)
            if saida and t0 <= saida[-1][1] + pg.TOL:
                saida[-1] = (saida[-1][0], max(saida[-1][1], t1))
            else:
                saida.append((t0, t1))
        return saida

    def _apoio_na_ponta(self, p0, d, t, sentido) -> bool:
        """A ponta da linha em t chega a uma viga que a corta (o alcance de `ponta`), a um pilar ou a um muro."""
        q = (p0[0] + t * d[0], p0[1] + t * d[1])
        if any(_distancia_poligono(q, poli) <= 1e-6 for _p, poli, _c in self.pilares) or \
                any(pg.ponto_no_poligono(q, poli) != pg.FORA for _m, _l, fx in self._muros_laje for poli in fx):
            return True
        for _v, r, eixo in self.vigas:
            alcance = r.b / 2 + self.p("grelha_folga_laje_viga")
            for a, b in zip(eixo, eixo[1:]):
                L = math.dist(a, b)
                seno = abs(d[0] * (b[1] - a[1]) - d[1] * (b[0] - a[0])) / L if L > pg.TOL else 0.0
                corte = _corte_reta(p0, d, a, b) if seno >= SENO_MINIMO else None
                if corte is not None and -pg.TOL <= (corte - t) * sentido <= alcance / seno + pg.TOL:
                    return True
        return False

    def sem_toco_junto_ao_pilar(self, direcao, c, trechos, contorno):
        """VI.10b4l (D-2024): o trecho curto da linha da malha da maciça que vai da viga (ou do bordo) até a face de um
        pilar atrás do qual a mesma linha segue dentro da laje e da faixa de uma viga que corre ao longo dela (a linha
        passa a menos da meia largura do eixo, que é o contorno da laje) não existe no .GRE do TQS V26 (OBRA-3
        Cobertura L301 x = -1,05 e 6,30 nos P101/P102, L314 x = 2,10 no P109; mais 8 trechos em outras duas obras).
        Lei medida no TQS (rodada EST-D2024-TOCO, 71 ilhas, 12/12/2026): medindo ao longo da linha a partir do
        contorno da laje (o eixo da viga de baixo, não a face), o trecho some quando
        max(centro do pilar; face oposta do pilar − `grelha_toco_folga_face_oposta`) < `grelha_toco_junto_ao_pilar`
        (0,15 m e 1,00 m; não dependem da posição da malha nem das larguras das vigas). Limite 0 desliga."""
        lim = self.p("grelha_toco_junto_ao_pilar")
        if lim <= 0.0 or not trechos:
            return trechos
        folga = self.p("grelha_toco_folga_face_oposta")
        p0, d = _reta(direcao, c)
        k = 0 if direcao == "y" else 1          # coordenada constante da linha
        faixas = [poli for _v, _r, _e, fx in self.faixas for poli in fx]
        cordas = _dentro(p0, d, contorno, borda=True)
        saida = []
        for t0, t1 in trechos:
            toco = False
            for _pilar, poli, _c in self.pilares:
                lo, hi = min(q[k] for q in poli), max(q[k] for q in poli)
                if not lo + pg.TOL < c < hi - pg.TOL:
                    continue
                a = min(_parametro(p0, d, q) for q in poli)
                b = max(_parametro(p0, d, q) for q in poli)
                for ponta, perto, longe, sentido in ((t1, a, b, 1.0), (t0, b, a, -1.0)):
                    if abs(ponta - perto) > 1e-3:
                        continue
                    alem = longe + sentido * 1e-3          # logo depois da outra face do pilar
                    q = (p0[0] + d[0] * alem, p0[1] + d[1] * alem)
                    if pg.ponto_no_poligono(q, contorno) != pg.DENTRO or not any(
                            pg.ponto_no_poligono(q, f) == pg.DENTRO and _ao_longo(f, p0, d, k) for f in faixas) or any(
                            x0 - pg.TOL <= alem <= x1 + pg.TOL for x0, x1 in trechos):
                        continue
                    corda = [(x0, x1) for x0, x1 in cordas if x0 - pg.TOL <= t0 and t1 <= x1 + pg.TOL]
                    if not corda:
                        continue
                    inicio = corda[0][0] if sentido > 0 else corda[0][1]     # o contorno (eixo da viga) no começo
                    medida = max(abs((a + b) / 2 - inicio), abs(longe - inicio) - folga)
                    if medida < lim - 1e-9:
                        toco = True
            if not toco:
                saida.append((t0, t1))
        return saida

    def trechos_do_pilar(self, direcao, c, trechos):
        """K.3d5e (D-1073): da linha da nervurada fora das nervuras (`regiao_da_linha`) fica só o trecho maciço que toca
        o pilar que a pediu (`linhas_dos_pilares`); os pedaços maciços soltos (entre a viga e o primeiro vazio) não
        existem no .GRE. Linha que nenhum pilar pediu (a do centroide da laje pequena) fica inteira."""
        nv = self._nerv
        if not nv or not nv.get("bases") or direcao not in nv.get("intereixo", {}) or nv.get("trelicada"):
            return trechos
        e, o = nv["intereixo"][direcao], nv["origem"][direcao]
        if e <= 0.0 or abs((c - o) / e - round((c - o) / e)) < 1e-6:
            return trechos
        polis = getattr(self, "_linha_do_pilar", {}).get((direcao, c))
        if not polis:
            return trechos
        k = 0 if direcao == "y" else 1
        saida = []
        for t0, t1 in trechos:
            for poli in polis:
                lo, hi = min(q[k] for q in poli), max(q[k] for q in poli)
                a, b = min(q[1 - k] for q in poli), max(q[1 - k] for q in poli)
                if lo - pg.TOL <= c <= hi + pg.TOL and t0 <= b + pg.TOL and t1 >= a - pg.TOL:
                    saida.append((t0, t1))
                    break
        return saida

    def linhas_dos_pilares(self, contorno, linhas, centrais=(), limites=None, vazios=()) -> None:
        """Pilar sem viga dentro da laje que nenhuma linha atravessa: linha pelo centroide em cada direção, para a laje
        apoiar nele (G11). As vizinhas dividem a largura com ela (regra das larguras). K.3d5b (D-1070): no pilar sem
        viga no meio da laje maciça (`centrais`), a linha que corre sobre a face conta como linha que o atravessa (ela
        para no pilar e chega ao centroide por barras rígidas), como no .GRE do TQS V26; não se põe a linha extra."""
        com_viga = {no for zonas in self.zonas.values() for _a, _b, _s, no in zonas}
        self._linha_do_pilar = {}                      # (direção, c) → pilares que pediram a linha (D-1073)
        self._entre_linhas = []                        # D-2997: (pilar, polígono, centro, cantos da célula)
        # D-2995 (FOR*M.GRE da OBRA-8, L501, L110 e L101): na nervurada bidirecional o TQS não cria linha pelo pilar; basta
        # a nervura, a faixa ou a linha de célula que o cruza numa das direções. Sem nenhuma, o pilar vai por barras
        # rígidas aos quatro nós da célula em volta dele (D-2997). Vale também no capitel (L201 do Tipo 1, P931 a P945)
        uma_basta = bool(self._nerv and self._nerv.get("bases") and not self._nerv.get("trelicada")
                         and self._nerv.get("pontas_uni") is None and self.p("grelha_nervurada_linha_pilar_tqs") >= 0.5)
        for pilar, poli, c in self.pilares:
            if any(v.origem[0].elemento_id == pilar.id for v in self.vinculos.values() if v.no in com_viga):
                continue
            if not any(pg.ponto_no_poligono(q, contorno) != pg.FORA for q in (*poli, c)):
                continue
            folga = -pg.TOL if any(poli is p for p in centrais) else pg.TOL
            cruza = {}
            for direcao, k in (("y", 0), ("x", 1)):
                lo, hi = min(q[k] for q in poli), max(q[k] for q in poli)
                cruza[direcao] = any(lo + folga < x < hi - folga for x in linhas[direcao])
            if self._bordo_tqs and any(cruza.values()) and _dentro_da_laje(poli, c, contorno):
                continue                # D-1070, 24/12: basta uma linha que chegue ao pilar, em qualquer das direções (pilar
                #                         inteiro dentro da laje, como os medidos)
            if uma_basta and not any(cruza.values()):
                cantos = self._celula_do_pilar(poli, c, contorno, linhas, limites or {}, vazios)
                if cantos:
                    self._entre_linhas.append((pilar, poli, c, cantos))
                    continue
            for direcao, k in (("y", 0), ("x", 1)):
                if not cruza[direcao]:
                    if uma_basta and any(cruza.values()):
                        continue
                    linhas[direcao] = sorted(linhas[direcao] + [round(c[k], 9)])
                    if self._nerv and any(poli is p for p in centrais):    # D-1073: só o medido (no capitel)
                        self._linha_do_pilar.setdefault((direcao, round(c[k], 9)), []).append(poli)

    def _celula_do_pilar(self, poli, c, contorno, linhas, limites, vazios) -> list:
        """D-2997: os quatro nós da malha em volta do pilar que nenhuma linha cruza, ou [] quando não há a célula inteira
        (bordo da laje, abertura, linha que não chega ao canto); aí vale a linha pelo pilar, como antes."""
        if not all(pg.ponto_no_poligono(q, contorno) == pg.DENTRO for q in poli):
            return []
        fixas = (self._macico or {}).get("fixas", {})

        def existe(direcao, x, t) -> bool:
            return all(any(a - pg.TOL <= t <= b + pg.TOL for a, b in faixas) for faixas in
                       (limites.get((direcao, x)), fixas.get((direcao, x))) if faixas)

        vizinhas = {}
        for direcao, k in (("y", 0), ("x", 1)):
            passam = [x for x in linhas[direcao] if existe(direcao, x, c[1 - k])]
            antes, depois = [x for x in passam if x < c[k]], [x for x in passam if x > c[k]]
            if not antes or not depois:
                return []
            vizinhas[direcao] = (max(antes), min(depois))
        cantos = [(x, y) for x in vizinhas["y"] for y in vizinhas["x"]]
        if all(existe("y", x, y) and existe("x", y, x) and pg.ponto_no_poligono((x, y), contorno) == pg.DENTRO
               and all(pg.ponto_no_poligono((x, y), v) == pg.FORA for v in vazios) for x, y in cantos):
            return cantos
        return []

    def ligar_pilares_entre_linhas(self, laje) -> None:
        """D-2997 (FOR0005M.GRE do TQS V26 da OBRA-8, L201 do Tipo 1, P938 25 × 50): o pilar que nenhuma linha da nervurada
        cruza não ganha linha própria; o nó do centroide, com a mola do pilar, vai por uma barra rígida a cada um dos quatro
        nós da célula em volta dele."""
        for pilar, poli, c, cantos in self._entre_linhas:
            ligados = 0
            for q in cantos:
                no = self._no_proximo(q[0], q[1], "")
                if no is not None:
                    self._ligar_face_da_malha(no, q, (1.0, 0.0), pilar, poli, c, (), laje, "x", "pilar_entre_linhas")
                    ligados += 1
            if not ligados:
                self.erro("K3-PILAR-ENTRE-LINHAS", f"{pilar.nome}: nenhum nó da malha da {laje.nome} em volta do pilar; a "
                          "laje fica sem esse apoio", pilar.id)

    def sem_o_bordo_livre(self, direcao, c, trechos, contorno) -> list[tuple[float, float]]:
        """D-192, item 2 (24/12/2026): a linha da malha exatamente sobre o bordo LIVRE da maciça não existe no TQS
        (FOR0003M.GRE do EST-OP-LAJES-PUN: laje de (0; 0) a (18; 10) sem vigas e malha de 35 cm com a origem no canto,
        sem barra em x = 0 nem em y = 0). O lado com outra laje, viga ou muro além dele fica como estava, e também o que
        corta um pilar (parte dele fora da laje: não medido, e a linha do bordo pode ser a única a chegar a ele)."""
        p0, d = _reta(direcao, c)
        k = 0 if direcao == "y" else 1
        cortados = [poli for _p, poli, _c in self.pilares
                    if min(q[k] for q in poli) + FOLGA_CIRCULO < c < max(q[k] for q in poli) - FOLGA_CIRCULO]
        for a, b in zip(contorno, contorno[1:] + contorno[:1]):
            if abs(a[k] - c) > pg.TOL or abs(b[k] - c) > pg.TOL:
                continue
            c0, c1 = sorted((_parametro(p0, d, a), _parametro(p0, d, b)))
            if any(min(q[1 - k] for q in poli) < max(a[1 - k], b[1 - k]) - pg.TOL
                   and max(q[1 - k] for q in poli) > min(a[1 - k], b[1 - k]) + pg.TOL for poli in cortados):
                continue
            novos = []
            for t0, t1 in trechos:
                i0, i1 = max(t0, c0), min(t1, c1)
                if i1 - i0 <= pg.TOL or not self._bordo_livre_no_meio(p0, d, (i0 + i1) / 2):
                    novos.append((t0, t1))
                    continue
                novos += [(u, v) for u, v in ((t0, i0), (i1, t1)) if v - u > pg.TOL]
            trechos = novos
        return trechos

    def sem_toco_do_bordo_ao_pilar(self, direcao, c, trechos, contorno) -> list[tuple[float, float]]:
        """Sem a barra do bordo livre, o trecho de poucos centímetros entre ele e o pilar não cruza nada e ficava solto da
        laje (P3 circular do EST-OP-LAJES-PUN, 2 cm em x = 11,90). Sai o menor que `grelha_distancia_contorno`. D-4083: o FOR0003M.GRE tem essa
        barra (2508, de y = 0 a 0,0219), e a linha atravessa o pilar, com RIGID das duas faces ao centro. Com o polígono do TQS a face liga e
        ela fica; sem ela, a face de cima caía na mola do pilar de borda. Só sai a menor que `SAIDA_DO_PILAR`, com que
        a linha ainda não conta como atravessando o pilar (a barra de 3 mm ficava solta, com apoio próprio)."""
        p0, d = _reta(direcao, c)

        def no_bordo(t):
            q = (p0[0] + t * d[0], p0[1] + t * d[1])
            return pg.ponto_no_poligono(q, contorno) == pg.BORDA

        def no_pilar(t, sentido):
            q = (p0[0] + (t + sentido * 1e-3) * d[0], p0[1] + (t + sentido * 1e-3) * d[1])
            return any(pg.ponto_no_poligono(q, poli) == pg.DENTRO for _p, poli, _c in self.pilares)
        limite = self.p("grelha_distancia_contorno")
        if self.p("grelha_pilar_circular_poligono") >= 0.5:
            limite = min(limite, SAIDA_DO_PILAR)
        return [(a, b) for a, b in trechos if not (b - a < limite - pg.TOL and (
            no_bordo(a) and no_pilar(b, 1.0) or no_bordo(b) and no_pilar(a, -1.0)))]

    def _bordo_livre_no_meio(self, p0, d, t, delta: float = 1e-3) -> bool:
        """Num dos lados do ponto t da reta não há laje, viga nem muro."""
        x, y = p0[0] + t * d[0], p0[1] + t * d[1]
        apoios = [poli for _v, _r, _e, fx in self.faixas for poli in fx] + \
            [poli for _m, _l, fx in self._muros_laje for poli in fx]
        for s in (delta, -delta):
            q = (x - s * d[1], y + s * d[0])
            if not self._laje_no_ponto(q) and not any(pg.ponto_no_poligono(q, poli) != pg.FORA for poli in apoios):
                return True
        return False

    def _laje_no_ponto(self, p) -> bool:
        """Algum contorno de laje do nível tem o ponto dentro (fora dos furos)."""
        for _id, _reb, contorno, furos in self._lajes_do_nivel:
            if pg.ponto_no_poligono(p, contorno) == pg.DENTRO and \
                    not any(pg.ponto_no_poligono(p, f) == pg.DENTRO for f in furos):
                return True
        return False

    def _so_macica_em_volta(self, poli) -> bool:
        """D-3016: todas as lajes da planta que chegam ao pilar `poli` são maciças (a lista de cada pilar é calculada uma vez)."""
        memo = self.__dict__.setdefault("_macica_em_volta", {})
        chave = tuple(map(tuple, poli))
        if chave not in memo:
            tipos = {pt.ler(x, self.pav.id, self.k).tipo for x in self.pav.lajes if len(x.contorno) >= 3 and (
                any(_distancia_poligono(q, x.contorno) <= 0.01 for q in poli) or any(_distancia_poligono(q, poli) <= 0.01 for q in x.contorno))}
            memo[chave] = tipos == {"Maciça"}
        return memo[chave]

    @staticmethod
    def _pontas_da_faixa_junto_do_pilar(linhas, trechos, suprimidos) -> set[tuple[str, float, float]]:
        """D-3013: a faixa curta entre dois furos, a menos de 5 cm do pilar, em que TODOS os cruzamentos ficariam sem nó (D-2413)
        guarda o primeiro e o último; sem eles ela não se ligava a nada. FOR0014M.GRE da OBRA-7 (TQS V26): a x = 42,045 (b 0,075), a 3,7 cm
        da face do P9 (42,082), tem nó nas linhas y = 22,822 e 23,732, as das pontas, e passa sem nó pelas cinco do meio."""
        saida: set[tuple[str, float, float]] = set()
        for direcao, outra in (("y", "x"), ("x", "y")):
            for c in {q[1] for q in suprimidos if q[0] == direcao}:
                for t0, t1 in trechos[direcao].get(c, ()):
                    dentro = sorted(v for v in linhas[outra] if t0 + pg.TOL < v < t1 - pg.TOL
                                    and any(a - pg.TOL <= c <= b + pg.TOL for a, b in trechos[outra].get(v, ())))
                    if dentro and all((direcao, c, v) in suprimidos for v in dentro):
                        for v in (dentro[0], dentro[-1]):
                            saida |= {(direcao, c, v), (outra, v, c)}
        return saida

    def cruzamentos_junto_ao_pilar(self, linhas, centrais, atravessa: bool = False) -> set[tuple[str, float, float]]:
        """K.3d5b (D-1071, hipótese): no .GRE do Piso 1 do EST-TESTE-VALIDACAO (TQS V26) a linha y = 4,90 que entra no
        P8 (face em x = 9,85) não tem nó no cruzamento com a linha x = 9,80, 5 cm antes da face: vai de 9,45 a 9,84 e
        à ponta de 0,01 m, e a x = 9,80 passa direto de 4,55 a 5,25. No P7 a linha x = 5,25, a 10 cm da face, guarda o
        nó. Aqui: a linha que atravessa um pilar de `centrais` não cria nó nos cruzamentos que ficam fora do pilar a até
        `grelha_distancia_contorno` (5 cm) da face, nem a linha cruzada nesse ponto. Devolve (direção, c, c2)."""
        dmin = self.dmin
        saida: set[tuple[str, float, float]] = set()
        if dmin <= 0.0:
            return saida
        # D-2339 (FOR0004M.GRE do TQS V26 da obra-padrão, Piso 2): na planta com nervurada ou treliçada a grelha sai
        # dos critérios do NERVURA.DAT (D-2300), sem a «Dist min para intersec prox a ponta de barra» do CRITGRE: junto
        # da face de pilar com viga, só o cruzamento entre faixas da treliçada (borda, transversal de borda, travamento)
        # fica sem nó (P2: a faixa de borda y = 0,155 passa direto pela x = 4,90, 3 cm além da face; P11: 0,5 cm, D-2309;
        # P1: a travamento x = 0,0875 pela y = 0,155, 1,2 cm); a vigota (P6: y = 3,97, 3 cm, D-2334) e a maciça (P16:
        # x = 7,35 pela y = 4,90, 2,5 cm; P8: x = 9,80, 5 cm) guardam o nó
        nervurada = (atravessa and self.pavimento_nervurado()
                     and self.p("grelha_cruzamento_face_planta_nervurada") >= 0.5)
        # D-2413 (FOR0003M.GRE do TQS V25 do modelo de geometria, Piso 1, L1 nervurada): a faixa maciça y = 0,182 que
        # atravessa o P3 tem a ponta de 1 cm (11,79 → 11,80) e a nervura x = 11,743, 4,7 cm antes do início da ponta,
        # passa sem nó por ela; a x = 12,352 (14 cm além da ponta) guarda o nó. Na nervurada (não treliçada) a «Dist
        # min para intersec prox a ponta de barra» conta do início da ponta plastificada
        cp_nerv = self.c_ponta_no_pilar() if (
            nervurada and self._nerv is not None and not self._nerv.get("trelicada")
            and self.p("grelha_cruzamento_ponta_nervurada") >= 0.5) else 0.0
        # D-2420 (FOR0003M.GRE do TQS V25 do modelo de geometria, Piso 1, capitéis do P6 e do P7): dentro do capitel só
        # o cruzamento na própria ponta de 1 cm fica sem nó (P6: y = 5,695 × x = 5,9525, 0,5 cm da face); além dela o nó
        # fica (P7 girado: y = 6,0 × x = 11,743 e y = 5,695 × x = 12,047, 4,5 cm da face). Sem os dois nós o bloco do
        # P7 girava em torno de y em vez de x e o momento do pilar caía todo no eixo forte
        capiteis = (self._nerv or {}).get("capiteis", ()) if (
            not atravessa and self.p("grelha_cruzamento_ponta_capitel") >= 0.5) else ()
        if not capiteis and not atravessa and self._nerv is None and getattr(self, "_cap_mac", None) and \
                self.p("grelha_cruzamento_ponta_capitel") >= 0.5:
            # D-2461 (VI.11e3, FOR0005M.GRE do Tipo do EST-OP-LAJES, TQS V25): no capitel da laje MACIÇA vale o mesmo
            # (P6 e P7: as linhas x = 9,975 e 10,15 cruzam a y = 5,25, 5 cm além da face 5,20, com nó; sem ele a
            # face de cima do pilar ficava mais mole que a de baixo, y = 4,725 a 7,5 cm, e o eixo menor do P7 no
            # Tipo saía 3× o do TQS)
            capiteis = self._cap_mac["poligonos"]
        cp_capitel = self.c_ponta_no_pilar() if capiteis else 0.0
        # D-3374 (FOR0003M.GRE do EST-OP-LAJES-JUS2 e FOR0004M.GRE do EST-OP-LAJES-JUSS, TQS V26): entre as faixas da treliçada a distância
        # conta do início da ponta de 1 cm (P6: x = 5,255, a 5,5 cm da face, passa sem nó pela y = 4,90, que vai da face à ponta 5,21); a
        # faixa que passa na própria face (P11: x = 10,2505, face 10,25) tem o nó da face, que o pilar apoia
        alcance = dmin + (self.c_ponta_no_pilar() if self.p("grelha_cruzamento_ponta_nervurada") >= 0.5 else 0.0)
        junto = max(pg.TOL, self.precisao)
        cp_fim = self.c_ponta_no_pilar() if self.p("grelha_cruzamento_na_ponta_do_pilar") >= 0.5 else 0.0
        # D-3784 (FOR0004M.GRE do Tipo do EST-OP-OBLIQUA, TQS V26): na maciça a distância também conta do início da ponta de
        # 1 cm (P9 girado: a y = 5,25 passa direto pela x = 17,15, a 5,7 cm da face 17,207 e a 4,7 cm da ponta 17,197)
        dmin_macica = dmin + (self.c_ponta_no_pilar() if self.p("grelha_cruzamento_ponta_macica") >= 0.5
                              and not self.pavimento_nervurado() else 0.0)
        no_fim: set[tuple[str, float, float]] = set()
        for direcao, outra in (("y", "x"), ("x", "y")):
            for c in linhas[direcao]:
                p0, d = _reta(direcao, c)
                for poli in centrais:
                    for t0, t1 in _dentro(p0, d, poli, borda=True):
                        # D-2993: o cruzamento que cai no fim da ponta própria é o nó da ponta (ver CRUZ_NO_FIM_DA_PONTA), na
                        # face perpendicular à linha; no pilar girado (P11 do modelo de geometria, 60°) ele segue sem nó
                        fins = [t for t, face in ((t0 - cp_fim, t0), (t1 + cp_fim, t1))
                                if cp_fim > 0.0 and _face_perpendicular(p0, d, poli, face)]
                        no_fim |= {q for c2 in linhas[outra] if any(abs(c2 - t) <= CRUZ_NO_FIM_DA_PONTA for t in fins)
                                   for q in ((direcao, c, c2), (outra, c2, c))}
                        if nervurada:
                            # D-2413: só a linha que ATRAVESSA o pilar (laje dos dois lados); a que só chega à face
                            # (x = 4,90 no P2 de borda do Piso 2 do EST-CT-D4-P2, D-1087) guarda o nó
                            cp_aqui = cp_nerv if cp_nerv > 0.0 and all(self._laje_no_ponto(
                                (p0[0] + t * d[0], p0[1] + t * d[1])) for t in (t0 - 2.0 * dmin, t1 + 2.0 * dmin)) \
                                else 0.0
                            for c2 in linhas[outra]:
                                if self.faixa_da_trelicada(outra, c2) and (
                                        t0 - alcance - pg.TOL <= c2 < t0 - junto or t1 + junto < c2 <= t1 + alcance + pg.TOL):
                                    saida |= {(direcao, c, c2), (outra, c2, c)}
                                elif cp_aqui > 0.0 and (t0 - cp_aqui - dmin - pg.TOL <= c2 < t0 - pg.TOL
                                                        or t1 + pg.TOL < c2 <= t1 + cp_aqui + dmin + pg.TOL):
                                    saida |= {(direcao, c, c2), (outra, c2, c)}
                            continue
                        if atravessa:
                            # D-2308: no pilar com viga, só a linha que ATRAVESSA o pilar (laje dos dois lados, como a
                            # y = 4,90 no P8 do Tipo da obra-padrão); a que só chega à face (x = 4,90 no P2 de borda do
                            # EST-CT-D4-P2, planta nervurada, D-1085) guarda o nó; na maciça, D-2536 abaixo
                            fora = 2.0 * dmin
                            pa = (p0[0] + (t0 - fora) * d[0], p0[1] + (t0 - fora) * d[1])
                            pb = (p0[0] + (t1 + fora) * d[0], p0[1] + (t1 + fora) * d[1])
                            lado_a, lado_b = self._laje_no_ponto(pa), self._laje_no_ponto(pb)
                            if not (lado_a and lado_b):
                                # D-2309: na linha que só CHEGA à face (laje de um lado), o TQS não cria nó dentro da
                                # ponta própria de 1 cm (P11 de canto do Piso 2 da obra-padrão: a vigota x = 0,155 passa
                                # direto pela y = 9,90, que vai da face 0,15 à ponta 0,16)
                                cp = self.c_ponta_no_pilar() if self.p("grelha_cruzamento_na_ponta_do_pilar") >= 0.5 else 0.0
                                if cp <= 0.0 or lado_a == lado_b:
                                    continue
                                # D-2536 (FOR0003M.GRE do Tipo 1 e FOR0006M.GRE da Cobertura do EST-OP-PROTENDIDAS-19V, TQS
                                # V25): na planta maciça a distância é a mesma da linha que atravessa; a y = 15,75, 5 cm
                                # antes da face dos pilares de borda P10 e P11, passa direto pelas linhas que chegam a eles
                                if self.p("grelha_cruzamento_junto_face_linha_que_chega") >= 0.5 and \
                                        not self.pavimento_nervurado():
                                    cp = max(cp, dmin_macica)
                                for c2 in linhas[outra]:
                                    if (lado_a and t0 - cp - pg.TOL <= c2 < t0 - pg.TOL) or \
                                            (lado_b and t1 + pg.TOL < c2 <= t1 + cp + pg.TOL):
                                        saida |= {(direcao, c, c2), (outra, c2, c)}
                                continue
                        for c2 in linhas[outra]:
                            if (t0 - dmin_macica - pg.TOL <= c2 < t0 - pg.TOL
                                    or t1 + pg.TOL < c2 <= t1 + dmin_macica + pg.TOL):
                                if capiteis and not (t0 - cp_capitel - pg.TOL <= c2 <= t1 + cp_capitel + pg.TOL) and any(
                                        pg.ponto_no_poligono((p0[0] + c2 * d[0], p0[1] + c2 * d[1]), cap) != pg.FORA
                                        for cap in capiteis):
                                    continue                    # D-2420: no capitel, além da ponta, o nó fica
                                saida |= {(direcao, c, c2), (outra, c2, c)}
        return saida - no_fim

    def pavimento_nervurado(self) -> bool:
        """D-2300: a planta tem laje nervurada ou treliçada. O TQS gera a grelha dela com os critérios do NERVURA.DAT
        (grelha de lajes nervuradas) em vez dos do LAJEPLAN.DAT (FOR0004M.GRE do Piso 2 da obra-padrão, TQS V26:
        nenhuma ponta de 1 cm nas maciças sobre as vigas, só a I/200 das vigotas)."""
        if "_pav_nervurado" not in self.__dict__:
            self._pav_nervurado = any(l.tipo in ("Nervurada", "Treliçada") for l in self.pav.lajes)
        return self._pav_nervurado

    def g12_na_ponta(self, direcao, c=None) -> bool:
        """D-2300: a ponta da linha sobre a viga leva o G12 (`grelha_plastifica_lajes_vigas`). Na planta nervurada vale o
        «(0) nao plastifica (1) plastifica extremos das barras» do NERVURA.DAT (`grelha_nervurada_plastifica_extremos`,
        0 de fábrica); a vigota da treliçada segue com o divisor especial dela."""
        if not self.pavimento_nervurado() or self.ponta_de_vigota(direcao, c):
            return True
        return self.p("grelha_nervurada_plastifica_extremos") >= 0.5

    def plastifica_na_viga(self, viga_id: str) -> bool:
        """G12 na viga `viga_id`: o valor efetivo de `grelha_plastifica_lajes_vigas` no elemento (P.12c-laje5,
        D-892); a sobrescrita por viga vai aos parâmetros do snapshot, o valor do edifício/pavimento já está lá."""
        cache = self.__dict__.setdefault("_plastifica_viga", {})
        if viga_id not in cache:
            v = cr.valor_efetivo("grelha_plastifica_lajes_vigas", self.projeto.criterios, self.ed.norma,
                                 edificio=self.ed.id, pavimento=self.pav.id, elemento=viga_id)
            if v.escopo == "elemento":
                nome = f"grelha_plastifica_lajes_vigas@{viga_id}"
                self.par.setdefault(nome, ct.Parametro(nome, float(v.valor), "elemento"))
            cache[viga_id] = float(v.valor) >= 0.5
        return cache[viga_id]

    def apoiado_em(self, q, laje=None) -> bool:
        """FR.4a: o ponto q (ponta de uma linha de laje) cai sobre uma viga (meia largura mais a folga) ou num pilar
        que apoia a planta. Sem efeito colateral (não cria nó nem estação, ao contrário de `ponta`). Muro não conta:
        na dúvida a ponta é tida como livre e a regra do desnível não se aplica (fica contínuo, o padrão do TQS). A viga
        que só encosta num lado livre da `laje` não conta (D-4284)."""
        folga = self.p("grelha_folga_laje_viga") + 1e-6
        no_lado_livre = laje is not None and self._no_lado_livre(laje, q)
        for _v, rv, eixo in self.vigas:
            limite = float(rv.b) / 2.0 + (-TOL_LADO_LIVRE if no_lado_livre else folga)
            if any(pg.distancia_ponto_segmento(q, a, b) <= limite for a, b in zip(eixo, eixo[1:])):
                return True
        return any(pg.ponto_no_poligono(q, poli) != pg.FORA for _p, poli, _c in self.pilares)

    def engaste_pelo_desnivel(self, laje, r, p0, d, t_eixo, sentido, viga_id, apoio_oposto) -> float | None:
        """FR.4a (procedimento França 9504, D-1065, D-1164): fator de engastamento δ da ponta da linha de laje que
        chega à viga `viga_id` no parâmetro `t_eixo` (eixo da viga), pelo desnível entre esta laje e a do outro lado
        da viga; None quando a regra não se aplica (critério desligado, sem laje do outro lado, desnível nulo).
        - desnível ≤ `grelha_desnivel_limite_articulado` (20 cm): δ = 0 (articulado);
        - acima: δ = `grelha_desnivel_fator_engaste` (0,70).
        Hipóteses (D-1164): só o desnível entre as DUAS lajes da viga conta; a laje de borda rebaixada em relação ao
        topo da viga, sem laje do outro lado, segue como hoje (o bordo sem continuidade já não tem negativo de
        continuidade a perder). Só lajes do mesmo nível auxiliar (outro nível já é outra grelha, K.9a2). Balanço: se
        a linha desta laje (ponta oposta `apoio_oposto` livre) ou a da laje do outro lado não chega a outro apoio, a
        ligação fica contínua (a sacada rebaixada vive do engaste; articular faria mecanismo)."""
        if self.p("grelha_desnivel_engaste") < 0.5 or viga_id is None or apoio_oposto == "livre":
            return None
        viga = next(((rv, eixo) for v, rv, eixo in self.vigas if v.id == viga_id), None)
        if viga is None:
            return None
        rv, eixo = viga
        qe = (p0[0] + t_eixo * d[0], p0[1] + t_eixo * d[1])
        a, b = min(zip(eixo, eixo[1:]), key=lambda s_: pg.distancia_ponto_segmento(qe, *s_))
        L = math.dist(a, b)
        seno = abs(d[0] * (b[1] - a[1]) - d[1] * (b[0] - a[0])) / L if L > pg.TOL else 1.0
        # viga inclinada: a meia largura ao longo da linha é b/2 / sen θ (como em `ponta`)
        passo = (float(rv.b) / 2.0 + self.p("grelha_folga_laje_viga")) / max(seno, SENO_MINIMO) + 0.05
        q = (p0[0] + (t_eixo + sentido * passo) * d[0], p0[1] + (t_eixo + sentido * passo) * d[1])
        reb = float(getattr(r, "rebaixo", 0.0) or 0.0)
        outra = next(((lid, rb, cont, furos) for lid, rb, cont, furos in self._lajes_do_nivel
                      if lid != laje.id and pg.ponto_no_poligono(q, cont) != pg.FORA
                      and all(pg.ponto_no_poligono(q, f) == pg.FORA for f in furos)), None)
        if outra is None:
            return None
        # a linha da laje do outro lado tem de chegar a outro apoio (senão é balanço)
        tq = t_eixo + sentido * passo
        trecho = next(((t0, t1) for t0, t1 in _intervalos(p0, d, (outra[2], outra[3]))   # furos cortam a linha
                       if t0 - pg.TOL <= tq <= t1 + pg.TOL), None)
        if trecho is None:
            return None
        t_far = trecho[1] if sentido > 0 else trecho[0]
        if not self.apoiado_em((p0[0] + t_far * d[0], p0[1] + t_far * d[1]), next((x for x in self.pav.lajes if x.id == outra[0]), None)):
            return None
        outra = (outra[0], outra[1])
        desnivel = abs(outra[1] - reb)
        if desnivel <= 1e-3:                               # mesmo nível (arredondamento de 1 mm)
            return None
        limite = self.p("grelha_desnivel_limite_articulado")
        delta = 0.0 if desnivel <= limite + 1e-9 else self.p("grelha_desnivel_fator_engaste")
        chave = (laje.id, viga_id)
        if chave not in self._desniveis_avisados:
            self._desniveis_avisados.add(chave)
            nome_v = next((v.nome for v, _rv, _e in self.vigas if v.id == viga_id), viga_id)
            estado = "articulado" if delta <= 0.0 else f"engaste parcial δ = {delta:g}"
            self.aviso("K3-DESNIVEL", f"{laje.nome}: desnível de {desnivel * 100:g} cm sobre a viga {nome_v}; bordo "
                       f"{estado} (procedimento França 9504, critério grelha_desnivel_engaste)", laje.id)
        return delta

    def laje_ate_o_furo_encostado(self, laje, r, linhas, trechos, contorno, vazios, fj) -> None:
        """D-3513 (VI.11g4): furo encostado na face da viga. O trecho de laje do eixo da viga à face não tem laje adiante, e
        a linha da malha não passava ali; no .GRE do TQS (FOR0004M do EST-OP-NUCLEO, V26.8: poço rente à V5, linhas x = 8,05
        a 9,80) ela vai do eixo à borda do furo, com a ponta plastificada do G12 e a carga da faixa, em balanço. Só na
        maciça, na linha perpendicular à viga e fora dos pilares (o caso medido); não onde a linha normal já chega à face, nem com o furo
        avançando sob a viga. Duas vigas no mesmo eixo (D-2998): uma barra só, na primeira."""
        feitas: set = set()
        cp = self.p("grelha_comprimento_plastificado")
        origem_no = ct.OrigemAnalitica(laje.id, laje.revisao, "no", None, self.k, 1, "laje")
        for v, r_v, eixo in self.vigas:
            for a, b in zip(eixo, eixo[1:]):
                comp = math.dist(a, b)
                direcao = "y" if abs(a[1] - b[1]) <= 1e-6 else "x" if abs(a[0] - b[0]) <= 1e-6 else None
                if comp <= pg.TOL or direcao is None:
                    continue
                k = 0 if direcao == "y" else 1
                lo, hi = sorted((a[k], b[k]))
                for c in linhas[direcao]:
                    if not lo + pg.TOL < c < hi - pg.TOL:
                        continue
                    p0, d = _reta(direcao, c)
                    ext = a[1 - k]
                    for sentido in (-1.0, 1.0):
                        face = ext + sentido * r_v.b / 2
                        ponto = lambda t: (p0[0] + t * d[0], p0[1] + t * d[1])      # noqa: E731, B023
                        meio, alem = ponto((ext + face) / 2), ponto(face + sentido * FURO_ENCOSTADO)
                        chave = (direcao, round(c, 6), round(face, 4), sentido)
                        if chave in feitas or \
                                any(t0 - pg.TOL <= face + sentido * pg.TOL <= t1 + pg.TOL for t0, t1 in trechos[direcao].get(c, ())) or \
                                pg.ponto_no_poligono(meio, contorno) != pg.DENTRO or \
                                any(pg.ponto_no_poligono(ponto(t), f) == pg.DENTRO for f in vazios
                                    for t in (ext, (ext + face) / 2, face - sentido * FURO_ENCOSTADO)) or \
                                not any(pg.ponto_no_poligono(alem, f) == pg.DENTRO for f in vazios) or \
                                any(pg.ponto_no_poligono(ponto(t), poli) != pg.FORA
                                    for _p, poli, _c in self.pilares for t in (ext, (ext + face) / 2, face)):
                            continue
                        feitas.add(chave)
                        no_v = self.no_da_laje_na_viga(v, eixo, *ponto(ext), origem_no)
                        plastifica = self.plastifica_na_viga(v.id) and pg.TOL < cp < abs(face - ext) - pg.TOL
                        params = [ext, *([ext + sentido * cp] if plastifica else []), face]
                        nos = [no_v, *(self.no(*ponto(t), origem_no) for t in params[1:])]
                        regiao = (contorno, vazios)
                        largura = self.largura(meio, d, regiao, direcao, linhas[direcao], c)
                        rigidez = self.largura(meio, d, regiao, direcao, linhas[direcao], c, rigidez=True, malha=True) \
                            if self.p("grelha_largura_faixa_malha") >= 0.5 else largura
                        secao, fj_barra, fi = self.secao_da_laje(r, meio, direcao, rigidez, fj)
                        origem = ct.OrigemAnalitica(laje.id, laje.revisao, "barra", None, self.k, 1, f"malha_{direcao}")
                        for i, (n0, n1) in enumerate(zip(nos, nos[1:])):
                            self.barra("grelha_laje", n0, n1, secao, self.material, [origem], fj_barra, largura=largura,
                                       fi=1.0 / self.divisor_da_ponta(direcao, c) if plastifica and i == 0 else fi)

    def linha_de_laje(self, laje, r, p0, d, t0, t1, cruzam, regiao, fj, direcao, paralelas, c) -> None:
        origem_no = ct.OrigemAnalitica(laje.id, laje.revisao, "no", None, self.k, 1, "laje")
        ta, na, apoio_a = self.ponta(laje, p0, d, t0, -1, origem_no, (direcao, c))
        viga_a = self._viga_da_ponta
        tb, nb, apoio_b = self.ponta(laje, p0, d, t1, +1, origem_no, (direcao, c))
        viga_b = self._viga_da_ponta
        # G12 (D-55): a barra que chega a uma viga ganha nó na face; o trecho da face ao eixo, sobre a viga, tem a
        # inércia à flexão dividida (plastificação do negativo). O comprimento é o da faixa da viga, não o da malha.
        # P.12c-laje5 (D-892): o critério vale também por viga (escopo «elemento», alvo = a viga do apoio).
        # FR.4a (D-1065, D-1164): bordo sobre viga de desnível articulado ou com engaste parcial δ; o trecho da face
        # ao eixo vira barra própria (toco) mesmo sem o G12, para levar a rótula ou a mola
        delta_a = self.engaste_pelo_desnivel(laje, r, p0, d, ta, -1, viga_a, apoio_b) if apoio_a == "viga" else None
        delta_b = self.engaste_pelo_desnivel(laje, r, p0, d, tb, +1, viga_b, apoio_a) if apoio_b == "viga" else None
        # sem trecho da face ao eixo não cabe a mola: articula (lado do positivo do vão, CONSERVADOR, D-1164)
        if delta_a is not None and 0.0 < delta_a < 1.0 and not t0 - ta > pg.TOL:
            delta_a = 0.0
        if delta_b is not None and 0.0 < delta_b < 1.0 and not tb - t1 > pg.TOL:
            delta_b = 0.0
        toco_a = apoio_a == "viga" and t0 - ta > pg.TOL and (self.plastifica_na_viga(viga_a) or delta_a is not None)
        toco_b = apoio_b == "viga" and tb - t1 > pg.TOL and (self.plastifica_na_viga(viga_b) or delta_b is not None)
        # D-2369: o trecho da face ao eixo da viga que corta o canto de um pilar (girado) apoia nele, sem o toco do G12
        canto = {lado: k for lado, face, ext, apoio, delta in (("a", t0, ta, apoio_a, delta_a),
                                                               ("b", t1, tb, apoio_b, delta_b))
                 if apoio == "viga" and delta is None
                 if not self.alem_do_apoio_da_peca(viga_a if lado == "a" else viga_b, (p0[0] + ext * d[0], p0[1] + ext * d[1]))
                 for k in (self.canto_do_pilar_no_toco(p0, d, face, ext),) if k is not None}
        if "a" in canto:
            toco_a = False
        if "b" in canto:
            toco_b = False
        meio = [t for t in cruzam if t0 + pg.TOL < t < t1 - pg.TOL] + self.cortes_do_capitel(direcao, c, t0, t1, cruzam)
        # D-3374: a linha cruzada que passa na face do pilar já tem o nó da ponta (fundido na precisão dos nós)
        meio = [t for t in meio if not (apoio_a == "pilar" and abs(t - ta) < self.precisao - 1e-12
                                        or apoio_b == "pilar" and abs(t - tb) < self.precisao - 1e-12)]
        for k in canto.values():
            meio += [t for t in k["params"] if min(ta, tb) + pg.TOL < t < max(ta, tb) - pg.TOL]
        # D-2121: a linha do centro da célula que corre dentro da viga (`viga_ao_longo_da_celula`) dá nó no trecho da
        # face ao eixo (o toco, ou a própria barra que chega ao eixo sem toco)
        outra = "x" if direcao == "y" else "y"
        no_toco = {lado: sorted(t for t in cruzam if lo + pg.TOL < t < hi - pg.TOL and
                                (self.viga_ao_longo_da_celula(outra, t) or t in self._nos_na_faixa.get((direcao, c), ())))
                   for lado, lo, hi, apoio in (("a", ta, t0, apoio_a), ("b", t1, tb, apoio_b)) if apoio == "viga"}
        meio += [t for lado, toco in (("a", toco_a), ("b", toco_b)) if not toco for t in no_toco.get(lado, ())]
        # S.7d: a linha que apoia no muro ganha nó na borda da laje (onde as linhas cruzadas da borda chegam) e segue
        # até a linha do meio do topo, sem plastificação
        meio = sorted(set(meio + [t for t, ext, apoio in ((t0, ta, apoio_a), (t1, tb, apoio_b))
                                  if apoio == "muro" and abs(t - ext) > pg.TOL]))
        params = _divididos([t0 if toco_a else ta, *meio, t1 if toco_b else tb], self.p("grelha_barra_maxima"))
        # K.3d5b (D-1071): a ponta plastificada junto da face do pilar sem viga é uma barra própria de
        # `grelha_comprimento_plastificado_pilar` (0,01 m), como no .GRE do TQS V26 (seção 7, I/40); a inércia
        # equivalente na barra inteira (D-1070) amolecia a barra toda e não só a ponta
        # S.5d3: na treliçada, a vigota que chega à face do pilar (com viga, G11) também tem a ponta plastificada
        # D-1083: a barra maciça que apoia na face do pilar pelo G11 também (Piso 1 do EST-CT-D4-P2, TQS V26)
        cpa, cpb = (self.c_ponta(direcao, no, c, self.macico_na_face(r, (p0[0] + t * d[0], p0[1] + t * d[1]), direcao, c))
                    if apoio == "pilar" else 0.0 for apoio, no, t in ((apoio_a, na, ta), (apoio_b, nb, tb)))
        if cpa > 0.0 and params[1] - params[0] > cpa + CRUZ_NO_FIM_DA_PONTA:
            params.insert(1, params[0] + cpa)
        if cpb > 0.0 and params[-1] - params[-2] > cpb + CRUZ_NO_FIM_DA_PONTA:
            params.insert(len(params) - 1, params[-1] - cpb)
        toques = self.pontas_no_vertice_do_circulo(p0, d, params)                                                # D-4083
        params = sorted({*params, *(t for x in toques for t in x)})
        meio = params[1:-1]
        ponto = lambda t: self.no(p0[0] + t * d[0], p0[1] + t * d[1], origem_no)   # noqa: E731
        nos = [ponto(t0) if toco_a else na, *(ponto(t) for t in meio), ponto(t1) if toco_b else nb]
        larguras, secoes = [], []
        # D-1070: barra que chega à face do pilar sem viga (nó comum no centroide, elo rígido G14) com a ponta
        # plastificada G13 de `grelha_comprimento_plastificado_pilar` junto da face
        na_face = {i: c_p for i, (apoio, no_f, c_p) in ((0, (apoio_a, nos[0], cpa)), (len(nos) - 2, (apoio_b, nos[-1], cpb)))
                   if apoio == "pilar" and c_p > 0.0}
        for i_barra, ((sa, a), (sb, b)) in enumerate(zip(zip(params, nos), zip(params[1:], nos[1:]))):
            tm = (max(sa, t0) + min(sb, t1)) / 2           # meio da parte dentro da laje (fora da faixa da viga)
            m = (p0[0] + tm * d[0], p0[1] + tm * d[1])
            cob = getattr(self, "_cobertura", None)
            if cob:              # K.3d5n: só as paralelas que existem na altura desta barra dividem a largura
                paralelas_aqui = [x for x in paralelas if any(a - pg.TOL <= tm <= b + pg.TOL
                                                                for a, b in cob[direcao].get(x, ()))] or paralelas
            else:
                paralelas_aqui = paralelas
            da_vigota = direcao == (self._nerv or {}).get("trelicada")
            partes = (self._nerv or {}).get("partes") if da_vigota else None
            if partes:           # D-2631: para as vizinhas, as duas partes contam como a vigota inteira
                paralelas_aqui = sorted({partes[x][1] if x in partes else x for x in paralelas_aqui})
            mac = (self._nerv or {}).get("mac") if da_vigota else None
            if mac:              # VI.3d (D-1413): a longitudinal do maciço do buraco só divide a largura onde existe
                ao_longo = m[1] if direcao == "y" else m[0]
                lims = self._nerv["mac_lim"]
                paralelas_aqui = [x for x in paralelas_aqui
                                  if x not in mac or any(a - pg.TOL <= ao_longo <= z + pg.TOL for a, z in lims[x])]
                # D-2631: a do buraco que é o próprio furo não tem barra ali e não divide a largura da vigota ao lado
                no_furo = [t for (f0, f1), t in self._nerv.get("furos_nos_blocos", ()) if f0 < ao_longo < f1]
                paralelas_aqui = [x for x in paralelas_aqui if x not in mac or not any(a < x < z for a, z in no_furo)]
            # D-2631: o furo em que os blocos encostam não tira a mesa da vigota ao lado
            regioes = [regiao, self.sem_os_furos_dos_blocos(regiao, direcao)] \
                if da_vigota and self._nerv.get("furos_nos_blocos") else [regiao]
            largura = max(self.largura(m, d, reg, direcao, paralelas_aqui, c) for reg in regioes)
            if self._nerv is None and self.p("grelha_largura_faixa_malha") >= 0.5 \
                    and self.p("grelha_largura_secao_malha") >= 0.5:
                # VI.11z13 (D-2337): na maciça o TQS V26 dá a TODA barra da malha a seção b = espaçamento da malha
                # (LAJEPLAN.DAT, 35 cm), também junto de pilar e com a paralela longe (FOR0005M.GRE do Tipo da
                # obra-padrão: 3858 barras de laje, todas b = 0,35; o Estructo dava 0,25–0,50 em 95)
                b_rigidez = self.largura(m, d, regiao, direcao, paralelas_aqui, c, rigidez=True, malha=True)
            elif self._nerv is None and self.p("grelha_largura_faixa_malha") >= 0.5:
                b_rigidez = self.largura(m, d, regiao, direcao, paralelas_aqui, c, rigidez=True)
            else:
                b_rigidez = largura
            if da_vigota and c in self._nerv.get("larguras_dos_paineis", ()):                # PRE.8: a do próprio painel
                largura = b_rigidez = self._nerv["larguras_dos_paineis"][c]
            if mac and c in mac:
                largura = b_rigidez = mac[c]
            elif mac:            # a vigota ao lado do maciço guarda a T inteira (seção 19 do .GRE do TQS)
                sem_mac = [x for x in paralelas_aqui if x not in mac]
                b_rigidez = max(self.largura(m, d, reg, direcao, sem_mac, c) for reg in regioes)
            if partes and c in partes:
                # a carga vem da seção (D-2331, D-2412); a tributária é a da vigota inteira, dividida pelas duas partes: é
                # por ela que o momento vira aço por metro na capa e o aço por metro volta à barra
                b_rigidez, eixo = partes[c]
                outras = [x for x in paralelas_aqui if x != eixo]
                inteira = min(self.largura(m, d, regioes[-1], direcao, outras, c), self._nerv["intereixo"][direcao])
                largura = inteira * b_rigidez / sum(b for b, e in partes.values() if e == eixo)
            bt = self.transversal_de_borda(direcao, c)
            if bt is None:
                bt = self.travamento(direcao, c, m)       # VI.10b9 (D-1280): a nervura de travamento, idem
            if bt is not None:
                # S.5d5 (D-1058): a transversal de borda da treliçada leva a carga da largura dela (a sobra), não a da
                # laje inteira até a outra face (é a única linha da direção); o resto fica nas vigotas
                largura = bt
            macico = self.secao_no_macico(r, m, direcao, c) if getattr(self, "_macico", None) else None
            bl = self.larga(direcao, c) if self._nerv is not None else None
            if bl is not None and not self._linha_do_capitel(m, direcao, c):
                # D-1941: nervura larga, retângulo b × h (seções 29/30); no capitel, a barra dele (D-2997)
                sec_l = self.secao(bl, r.espessura)
                self.__dict__.setdefault("_secoes_centro", set()).add(sec_l)
                macico = (sec_l, 1.0 / self.p("grelha_divisor_torcao_nervuras"), 1.0, None)
            uni = self.no_macico_uni(direcao, c, m[0] if direcao == "x" else m[1])
            if uni is not None:                           # D-2556 e D-2557: região maciça da unidirecional
                b_uni, no_capitel = uni
                macico = (self.secao(b_uni, r.espessura),
                          1.0 / self.p("grelha_capitel_divisor_torcao" if no_capitel else "grelha_divisor_torcao_nervuras"),
                          1.0 / self.p("grelha_capitel_divisor_flexao") if no_capitel else 1.0, b_uni)
            rigidez = None
            if macico is not None:
                secao, fj_barra, fi_barra, b_macico = macico
                largura = b_macico if b_macico is not None else largura
            else:
                # D-1085: na maciça, a rigidez com a faixa que não corta na face da viga (o .GRE do TQS V26 dá 0,35 à
                # linha a 0,025 da face da V6); a carga continua pela largura tributária (`largura` da barra)
                rigidez = b_rigidez if bt is None else largura
                secao, fj_barra, fi_barra = self.secao_da_laje(r, m, direcao, rigidez, fj)
            larguras.append(largura)
            secoes.append((secao, fj_barra, fi_barra))
            if any(abs(min(sa, sb) - min(x)) < 1e-9 and abs(max(sa, sb) - max(x)) < 1e-9
                   for x in (*toques, *(x for k in canto.values() for x in k["pontas"]))):
                fi_barra = fi_barra / self.p("grelha_divisor_plastificacao")      # D-2369: ponta G13 na face
            if i_barra in na_face:
                # D-1976: a vigota que atravessa o pilar tem nas faces o divisor G13 (seção 54 do .GRE, I/40)
                atravessa = (a if i_barra == 0 else b) in self._alem_pilar
                fi_barra = self.ponta_plastificada_no_pilar(self.nos[a]["xyz"], self.nos[b]["xyz"], fi_barra,
                                                            None if atravessa else self.divisor_da_ponta(direcao, c),
                                                            na_face[i_barra])
            origem = ct.OrigemAnalitica(laje.id, laje.revisao, "barra", None, self.k, 1, f"malha_{direcao}")
            # FR.4a: articulado pelo desnível sem trecho da face ao eixo (laje até a face, sem folga): a rótula vai na
            # própria barra que chega ao eixo da viga
            rot_i = ROTULA_Y if i_barra == 0 and not toco_a and delta_a == 0.0 else LIVRE
            rot_j = ROTULA_Y if i_barra == len(nos) - 2 and not toco_b and delta_b == 0.0 else LIVRE
            n_antes = len(self.barras)
            self.barra("grelha_laje", a, b, secao, self.material, [origem], fj_barra, largura=largura, fi=fi_barra,
                       lib_i=rot_i, lib_j=rot_j)
            if macico is None and rigidez != largura and len(self.barras) > n_antes:
                self._largura_malha[self.barras[-1].id] = rigidez
        fi = 1.0 / self.divisor_da_ponta(direcao, c)
        cp = self.p("grelha_comprimento_plastificado_trelicada") if self.ponta_de_vigota(direcao, c) else \
            self.p("grelha_comprimento_plastificado")
        vao = abs(tb - ta)
        for toco, (ext, no_ext), (face, no_face), largura, (secao, fj_barra, _fi), delta, viga in (
                (toco_a, (ta, na), (params[0], nos[0]), larguras[0], secoes[0], delta_a, viga_a),
                (toco_b, (tb, nb), (params[-1], nos[-1]), larguras[-1], secoes[-1], delta_b, viga_b)):
            if toco:
                origem = ct.OrigemAnalitica(laje.id, laje.revisao, "barra", None, self.k, 1,
                                            f"malha_{direcao}_plastificada")
                # D-377: só a ponta de `grelha_comprimento_plastificado` junto ao eixo da viga tem a inércia dividida
                # (cpsljp do TQS, 0,01 cm); o resto do trecho até a face tem a inércia da laje. Uma barra de 0,1 mm
                # deixaria a matriz mal condicionada: o trecho fica numa barra só com a inércia equivalente pelas
                # flexibilidades em série sob momento constante, L/(E·I_eq) = (L − c)/(E·I·f) + c/(E·I·f_p)
                # (Ghali, Neville e Brown, *Structural Analysis*, 6.ª ed., cap. 6, flexibilidade de membros)
                # D-2121: nós da linha da célula dentro da viga, do eixo para a face; a plastificação fica no pedaço
                # junto do eixo
                dentro = sorted(no_toco.get("a" if ext == ta and no_ext == na else "b", ()),
                                key=lambda t: abs(t - ext))
                cadeia = [(ext, no_ext)] + [(t, ponto(t)) for t in dentro] + [(face, no_face)]
                # VI.11i (D-2303): como o .GRE do TQS, a ponta plastificada é uma barra própria de `cp` junto ao eixo
                # (FOR0005M da obra-padrão: barra de 0,01 m com I/40 e a laje inteira dali até a face); a inércia
                # equivalente num trecho só (D-377) só vale sob momento constante e, no canto V10/V5, mudava a
                # distribuição do cortante. Critério `grelha_ponta_plastificada_barra_propria` 0 = trecho equivalente
                articula = (self.plastifica_na_viga(viga) and self.g12_na_ponta(direcao, c)
                            and not self.painel_passa(direcao, c, ext, viga))
                propria = (delta is None and self.p("grelha_ponta_plastificada_barra_propria") >= 0.5
                           and articula
                           and pg.TOL < cp < abs(cadeia[1][0] - ext) - pg.TOL)
                if propria:
                    t_c = ext + math.copysign(cp, cadeia[1][0] - ext)
                    cadeia.insert(1, (t_c, ponto(t_c)))
                for i_t, ((s0, n0), (s1, n1)) in enumerate(zip(cadeia, cadeia[1:])):
                    trecho = abs(s1 - s0) if i_t == 0 else abs(face - ext)
                    if propria:
                        fi_toco = fi if i_t == 0 else _fi
                    elif i_t > 0:
                        fi_toco = _fi
                    elif articula:
                        fi_toco = fi if cp >= trecho - pg.TOL else trecho / ((trecho - cp) / _fi + cp / fi)
                    else:                                  # toco só pelo desnível (FR.4a), sem o G12
                        fi_toco = _fi
                    lib = LIVRE
                    if delta is not None:
                        if delta <= 0.0:
                            lib = ROTULA_Y if i_t == 0 else LIVRE      # articulado no eixo da viga
                        elif delta < 1.0:
                            fi_toco = fator_com_engaste_parcial(fi_toco, trecho, vao, delta)
                    self.barra("grelha_laje", n0, n1, secao, self.material, [origem], fj_barra,
                               largura=largura, fi=fi_toco, lib_i=lib)
        for apoio, ext, no_ext, sentido, viga, larg, sec in (
                (apoio_a, ta, na, -1, viga_a, larguras[0], secoes[0]),
                (apoio_b, tb, nb, +1, viga_b, larguras[-1], secoes[-1])):
            if apoio == "viga" and not canto:
                self.alem_do_eixo_ate_pilar(laje, p0, d, ext, no_ext, sentido, viga, larg, sec, direcao, c,
                                            origem_no)
        for k in canto.values():                          # D-2369: as faces do canto por elo rígido ao apoio
            u = (d[0], d[1])
            for t_f in k["faces"]:
                no_f = nos[min(range(len(params)), key=lambda i: abs(params[i] - t_f))]
                # o nó da viga leva à viga, na transferência ao pórtico, o salto do cortante dela (como o TQS)
                motivo = MOTIVO_CANTO_NO_DA_VIGA if t_f in (ta, tb) else None
                self._ligar_face_da_malha(no_f, self.nos[no_f]["xyz"][:2], u, k["pilar"], k["poli"], k["c"], (),
                                          laje, direcao, motivo)
        for apoio, no_face, largura, (secao, fj_barra, fi_barra) in (
                (apoio_a, nos[0], larguras[0], secoes[0]), (apoio_b, nos[-1], larguras[-1], secoes[-1])):
            if apoio == "pilar" and no_face in self._face_pilar:
                self.dentro_do_pilar(laje, r, no_face, direcao, largura, fj, atravessa=no_face in self._alem_pilar,
                                     secao=secao, fj_barra=fj_barra)
                self.prolongar_vigota(laje, r, no_face, direcao, c, largura, secao, fj_barra, fi_barra, fj)

    def alem_do_eixo_ate_pilar(self, laje, p0, d, ext, no_ext, sentido, viga_id, largura, secao_l, direcao, c,
                               origem_no) -> None:
        """VI.11d2c (D-2405, FOR0006M.GRE da Cobertura do EST-OP-TRANS-5, TQS V26.8.42): a linha da laje que chega ao
        eixo da viga e, do outro lado do eixo, encontra um pilar girado antes da face oposta da viga (a face da viga
        fica dentro do pilar) segue do eixo até a face do pilar: P8 30 × 60 a 45° na V5 (15 cm), linha x = 12,25 do eixo
        y = 6,00 à face do pilar y = 5,962 (barras 2995 de 1 cm junto ao eixo, 2993 e 2994 de 1 cm na face) e dali por
        barra RÍGIDA ao apoio do pilar (barra 2991, «tipo 2»). Sem essa barra, a V5 vencia sozinha o trecho até o pilar
        e a reação dela no P8 saía 2 × a do TQS. A ponta junto ao eixo tem o divisor do G12 (como o toco) e a da face, o
        do G13. Critério `grelha_laje_alem_do_eixo_ate_pilar`; só com as barras rígidas no pilar (G14)."""
        if self.p("grelha_laje_alem_do_eixo_ate_pilar") < 0.5 or self.p("grelha_barras_rigidas_pilar") < 0.5:
            return
        n = math.hypot(d[0], d[1])
        r_v = next((r for v, r, _e in self.vigas if v.id == viga_id), None)
        if n <= pg.TOL or r_v is None:
            return
        meia = r_v.b / 2 / n
        lim = (ext, ext + meia) if sentido > 0 else (ext - meia, ext)
        q_ext = (p0[0] + ext * d[0], p0[1] + ext * d[1])
        if self.alem_do_apoio_da_peca(viga_id, q_ext):
            return
        melhor = None
        for pilar, poli, cc in self.pilares:
            if pg.ponto_no_poligono(q_ext, poli) != pg.FORA:
                continue                                  # o eixo dentro do pilar: as regras do apoio da viga
            if not any(abs(b[0] - a[0]) > 1e-6 and abs(b[1] - a[1]) > 1e-6 for a, b in zip(poli, poli[1:] + poli[:1])):
                continue                                  # só o pilar girado (medido); o alinhado fica como antes
            if getattr(pilar, "forma", "") == "Circular" and self.p("grelha_alem_do_eixo_sem_circular") >= 0.5:
                continue                                  # D-3913: no P26 (Ø 40) da OBRA-9 a linha acaba no eixo da V207
            for s0, s1 in _dentro(p0, d, poli, borda=False, lim=lim):
                if (s1 - s0) * n <= pg.TOL:
                    continue
                face = s0 if sentido > 0 else s1          # a face do pilar do lado do eixo
                oposta = s1 if sentido > 0 else s0        # chega à face oposta da viga: a face dela está no pilar
                if abs(oposta - lim[1 if sentido > 0 else 0]) > 1e-9 or abs(face - ext) * n <= pg.TOL:
                    continue
                if melhor is None or abs(face - ext) < abs(melhor[0] - ext):
                    melhor = (face, pilar, poli, cc)
        if melhor is None:
            return
        face, pilar, poli, cc = melhor
        cp_eixo = self.p("grelha_comprimento_plastificado")
        cp_face = self.c_ponta_no_pilar()
        comp = abs(face - ext) * n
        params = [ext]
        g12 = self.plastifica_na_viga(viga_id) and (self.p("grelha_face_no_apoio_mais_perto") < 0.5
                                                    or self.g12_na_ponta(direcao, c))        # D-2300: não na planta nervurada
        if g12 and pg.TOL < cp_eixo < comp - pg.TOL:
            params.append(ext + sentido * cp_eixo / n)
        if pg.TOL < cp_face < comp - (cp_eixo if len(params) > 1 else 0.0) - pg.TOL:
            params.append(face - sentido * cp_face / n)
        params.append(face)
        nos = [no_ext] + [self.no(p0[0] + t * d[0], p0[1] + t * d[1], origem_no) for t in params[1:]]
        secao, fj_barra, fi_barra = secao_l
        origem = ct.OrigemAnalitica(laje.id, laje.revisao, "barra", None, self.k, 1, f"malha_{direcao}_ate_pilar")
        fi_g12 = 1.0 / self.divisor_da_ponta(direcao, c)
        n_antes = len(self.barras)
        for i, (a, b) in enumerate(zip(nos, nos[1:])):
            fi = fi_barra
            if i == 0 and len(params) > 2 and g12:
                fi = fi_g12
            if i == len(nos) - 2 and cp_face > 0.0 and len(params) > 2:
                fi = fi_barra / self.p("grelha_divisor_plastificacao")
            self.barra("grelha_laje", a, b, secao, self.material, [origem], fj_barra, largura=largura, fi=fi)
        ponta = self.barras[-1].id if len(params) > 2 and len(self.barras) > n_antes else None
        self._ate_pilar.append((ponta, nos[-1], (p0[0] + face * d[0], p0[1] + face * d[1]), (d[0] / n, d[1] / n), pilar, poli, cc,
                                laje, direcao))
        if self.p("grelha_face_no_apoio_mais_perto") < 0.5:
            self.ligar_faces_alem_do_eixo()              # na hora, como antes da D-3890: a primeira ligação da face dá o motivo

    def _sem_ponta(self, ident) -> None:
        """Tira o divisor G13 da barra da ponta `ident` (None: não há ponta)."""
        k = next((k for k, b in enumerate(self.barras) if b.id == ident), None)
        if k is None:
            return
        g = self.p("grelha_divisor_plastificacao")
        self.barras[k] = replace(self.barras[k], modificadores=tuple(
            (n, (a, iy * g, iz * g, j)) for n, (a, iy, iz, j) in self.barras[k].modificadores))

    def ligar_faces_alem_do_eixo(self) -> None:
        """A face a que a linha chegou depois do eixo da viga (D-2405) vai por barra rígida ao apoio do pilar. D-3890
        (FOR0004M.GRE da OBRA-6, TQS V25, P10 girado): a que não sai do outro lado do pilar acaba nele e tem a mola G11
        própria, como na D-2125 (x = 2,569 da V112 à face em y = −0,349: RIGID 2671 ao nó restrito 552, 6,6 cm adiante)."""
        com_laje = {n for b in self.barras if b.tipo == "grelha_laje" for n in (b.no_i, b.no_j)}
        pontos = [self.nos[n]["xyz"][:2] for n in com_laje]
        faces, self._ate_pilar = self._ate_pilar, []
        for ponta, no, q, u, pilar, poli, c, laje, direcao in faces:
            corda = self._corda_no_pilar(q, u, poli)
            if self.p("grelha_face_no_apoio_mais_perto") >= 0.5 and corda is not None and not any(
                    math.dist(x, (q[0] + corda * u[0], q[1] + corda * u[1])) <= 1e-3 for x in pontos):
                self._g11_na_face(laje, no, q, u, pilar, poli)
                if self.pavimento_nervurado():            # sem as pontas de 1 cm na planta nervurada (barra 2672, D-2300)
                    self._sem_ponta(ponta)
                continue
            self._ligar_face_da_malha(no, q, u, pilar, poli, c, (), laje, direcao, motivo=MOTIVO_ATE_PILAR)

    def pontas_no_vertice_do_circulo(self, p0, d, params) -> list[tuple[float, float]]:
        """D-4083: a linha da laje maciça que só toca um vértice do pilar circular (polígono de 16 lados) não entra nele, mas o TQS põe a ponta
        plastificada do G13 dos dois lados do toque. FOR0003M.GRE do EST-OP-LAJES-PUN (TQS V26), linha x = 12,25, tangente ao P3 e ao P11 Ø 50:
        barras de 1 cm com I/40 de 0,24 a 0,25 e a 0,26 e de 9,44 a 9,45 e a 9,46, sem RIGID próprio. Devolve os trechos [t, t ± 1 cm]."""
        cp, n = self.c_ponta_no_pilar(), math.hypot(*d)
        if self._nerv is not None or cp <= 0.0 or n <= pg.TOL or self.p("grelha_pilar_circular_poligono") < 0.5:
            return []
        saida = []
        for pilar, poli, _c in self.pilares:
            if pilar.forma != "Circular":
                continue
            lados = [((q[0] - p0[0]) * d[1] - (q[1] - p0[1]) * d[0]) / n for q in poli]          # afastamento da linha, com sinal
            if min(abs(min(lados)), abs(max(lados))) > 1e-4:
                continue
            q = min(zip(map(abs, lados), poli))[1]
            t = ((q[0] - p0[0]) * d[0] + (q[1] - p0[1]) * d[1]) / n ** 2
            t = min(params, key=lambda x: abs(x - t)) if min(abs(x - t) for x in params) * n <= 1e-4 else t
            for fim in (t - cp / n, t + cp / n):
                a, b = sorted((t, fim))
                if a >= params[0] - 1e-9 and b <= params[-1] + 1e-9 and not any(a + 1e-9 < x < b + CRUZ_NO_FIM_DA_PONTA / n - 1e-9
                                                                              for x in params if abs(x - t) > 1e-9):
                    saida.append((t, fim))
        return saida

    def _na_faixa_de_viga(self, p0, d, a, b) -> bool:
        """D-3891: o trecho [a, b] da reta p0 + t·d corre inteiro na largura de vigas (sem laje livre no meio)."""
        n = math.hypot(*d)
        k = max(2, math.ceil(abs(b - a) * n / 0.02))
        return all(any(pg.ponto_no_poligono((p0[0] + t * d[0], p0[1] + t * d[1]), f) != pg.FORA for _v, _r, _e, fx in self.faixas for f in fx)
                   for t in (a + (b - a) * (i + 0.5) / k for i in range(k)))

    def canto_do_pilar_no_toco(self, p0, d, face, ext) -> dict | None:
        """D-2369 (VI.11c2b, medida no FOR0003M.GRE do Piso 1 do modelo-padrão de geometria especial, TQS V25): a linha
        da laje que chega à face da viga em `face` e, no trecho até o eixo dela (`ext`), corta o canto de um pilar fora
        da linha (o P2 25 × 50 girado a 30°: a nervura x = 6,257 entra no pilar 4 mm antes do eixo da V1 e sai pela face
        menor em y = 0,054) apoia no pilar como a malha que o atravessa (D-2125): nó na face de saída, por barra RÍGIDA
        ao centroide (barra 1016), ponta de `grelha_comprimento_plastificado_pilar` com o divisor G13 (barra 1029, seção
        15 = seção 7 com I/40) e a barra da própria nervura dali até o eixo, sem o toco do G12 (barra 1017, seção 7).
        A face de entrada também vai ao centroide; a menos de 1 cm do eixo (CRITGRE, «barras de comprimento pequeno»)
        ela é o próprio nó da viga (barra 1015, RIGID do nó (6,257; 0) da V1 ao centro do P2). Devolve os parâmetros
        dos nós novos na linha, as faces e as pontas plastificadas, ou None. D-3891 (FOR0004M e FOR0006M.GRE da OBRA-6, TQS
        V25): vale também quando a face do pilar é a própria ponta da linha (P502: y = 4,55 entra em x = −3,486, sai em −3,610 e
        acaba na V501 em −3,639); a ponta de 1 cm da face fica do lado da laje mesmo além da face da viga (P201), e a face do
        lado do eixo também tem a dela se o trecho até o eixo tem mais de três pontas (P10, 9,4 cm; sem ela no P202, 2,8 cm,
        e no P502, 2,9 cm). Critério `grelha_laje_corta_canto_pilar`;
        só com as barras rígidas no pilar (G14)."""
        if self.p("grelha_laje_corta_canto_pilar") < 0.5 or self.p("grelha_barras_rigidas_pilar") < 0.5:
            return None
        n = math.hypot(d[0], d[1])
        if n <= pg.TOL or abs(ext - face) * n <= pg.TOL:
            return None
        q = (p0[0] + face * d[0], p0[1] + face * d[1])
        lo, hi = sorted((face, ext))
        todo = self.p("grelha_linha_passa_viga_junto_do_pilar") >= 0.5                       # D-3891
        for pilar, poli, c in self.pilares:
            na_face = _distancia_poligono(q, poli) <= 1e-6
            if na_face and not todo:
                continue                                  # a linha para na face do pilar: as regras de antes
            for s0, s1 in _dentro(p0, d, poli, borda=False, lim=(lo, hi)):
                if (s1 - s0) * n <= (CORDA_MINIMA_NO_PILAR if na_face else pg.TOL):
                    continue
                sai, entra = (s1, s0) if face > ext else (s0, s1)
                if abs(entra - ext) <= 1e-9 or abs(sai - face) <= 1e-9 and not na_face:
                    continue                              # o eixo dentro do pilar ou a face na borda: outras regras
                if na_face and not self._na_faixa_de_viga(p0, d, entra, ext):
                    continue                              # há laje do pilar à viga: esse pedaço da linha já é outro trecho, com a face dele
                if abs(ext - entra) * n <= 0.01 + 1e-9:
                    entra = ext                           # barra de menos de 1 cm: o nó da viga
                cp = self.c_ponta_no_pilar()
                ponta = sai + math.copysign(cp / n, face - ext)
                params, pontas = [sai, entra], []
                if cp > 0.0 and (todo or abs(face - sai) * n > cp + pg.TOL):
                    params.append(ponta)
                    pontas.append((sai, ponta))
                if todo and cp > 0.0 and abs(ext - entra) * n > PONTAS_NO_TRECHO * cp + pg.TOL:
                    params.append(entra - math.copysign(cp / n, face - ext))
                    pontas.append((entra, params[-1]))
                return {"pilar": pilar, "poli": poli, "c": c, "params": params, "faces": (sai, entra), "pontas": pontas}
        return None

    # --- K.3d5n: malha do capitel da nervurada como o TQS ----------------------------------------------------------
    def malha_do_capitel(self, contorno, furos, todas: bool = False) -> dict:
        """K.3d5n (D-1082, critério `grelha_capitel_malha_tqs`): malha da grelha no capitel da nervurada bidirecional
        como o .GRE do TQS V26 (Piso 2 do EST-CT-D4-ROTEIRO, capitéis de 2,20, 1,60 e 2,20 deslocado, e do
        EST-CT-D4-P2, capitéis de 2,40). Medido:
        - o maciço do capitel, em cada direção, junta as fôrmas cujo centro cai em [a, b) da caixa do capitel e as
          nervuras cujo eixo cai em [a, b); vai da face da primeira à da última (fôrma de largura intereixo − bw
          médio);
        - no maciço, linhas nas nervuras e nos centros das fôrmas (a cada meio intereixo, presas ao reticulado das
          fôrmas, sem origem própria); a barra do capitel tem b = W/(n − 1), W a largura do maciço e n o número de
          linhas nele, e a da borda (primeira e última linha), b/2 (W/(n − 1) = 0,3842, 0,4263 e 0,3429 nos três);
        - as linhas dos centros das fôrmas seguem pelas células sem fôrma vizinhas do capitel (até um intereixo do
          maciço) até a nervura depois da última, com o retângulo de largura intereixo − bw e sem torção (seção «s8»
          do .GRE, It = 0); as nervuras nessas células seguem com a T da nervura.
        Devolve as caixas dos maciços, com as linhas e a largura W em cada direção, e as linhas fixas (direção, c) →
        trechos."""
        nv = self._nerv
        e = {d: nv["intereixo"][d] for d in ("y", "x")}
        o = {d: nv["origem"][d] for d in ("y", "x")}
        bw = {d: nv["secoes"][d].bw_medio for d in ("y", "x")}
        tol = 1e-9

        def no_reticulado(a, b, o_, e_):
            k = math.ceil((a - o_) / e_ - 1e-6)
            saida = []
            while o_ + k * e_ < b - 1e-6:
                saida.append(round(o_ + k * e_, 9))
                k += 1
            return saida

        caixas = []
        for cap in nv["capiteis"]:
            xs, ys = [q[0] for q in cap], [q[1] for q in cap]
            caixa, linhas_c, larguras = {}, {}, {}
            for d, (a, b_cap) in (("y", (min(xs), max(xs))), ("x", (min(ys), max(ys)))):
                nerv = no_reticulado(a, b_cap, o[d], e[d])
                centros = no_reticulado(a, b_cap, o[d] + e[d] / 2, e[d])
                bordas = [(t - bw[d] / 2, t + bw[d] / 2) for t in nerv] + \
                    [(t - (e[d] - bw[d]) / 2, t + (e[d] - bw[d]) / 2) for t in centros]
                if not bordas:
                    break
                caixa[d] = (min(lo for lo, _hi in bordas), max(hi for _lo, hi in bordas))
                # D-2997: a nervura larga (D-1941) que passa no capitel conta como uma linha dele, no lugar das que juntou
                # (L201 do Tipo 1 da OBRA-8: 66,019, 66,324, 67,239 e 68,154; b = 2,44/3 = 0,8133, também na larga)
                larg = nv.get("largas", {}).get(d, {})
                linhas_c[d] = sorted({t for t in nerv + centros if not any(abs(t - c0) < b / 2 for c0, b in larg.items())}
                                     | {c0 for c0 in larg if a < c0 < b_cap})
                larguras[d] = caixa[d][1] - caixa[d][0]
            if len(caixa) == 2:
                centros_c = {d: [t for t in linhas_c[d] if abs(((t - o[d]) / e[d]) % 1.0 - 0.5) < 1e-6]
                             for d in ("y", "x")}
                # D-2416 (FOR0003M.GRE do TQS V25 do modelo de geometria, capitéis do P6 e do P7): a fileira de
                # células ANTES da primeira nervura da caixa («de entrada») não é capitel nas linhas dos centros que a
                # atravessam quando a face do capitel corta a nervura de antes (P6: face 5,10 na nervura 4,958–5,118);
                # quando a face corta a própria célula, ela é capitel (CT-D4, TQS V26: face 3,90 na célula 3,75–4,25)
                # D-3941 (FOR0006MSE.GRE do EST-OP-LAJES-C50, TQS V26.8, P6 e P7): a face que entra na célula a menos da
                # distância mínima dos nós (5 cm) da face da nervura de antes também a deixa fora do capitel (face 4,80
                # na célula 4,752–5,201 e face 11,80 na célula 11,799–12,248; no CT-D4 a face entra 15 cm)
                entrada = {}
                dmin = self.p("grelha_distancia_contorno")
                for d, (a, _b) in (("y", (min(xs), max(xs))), ("x", (min(ys), max(ys)))):
                    nerv_d = [t for t in linhas_c[d] if t not in centros_c[d]]
                    lead = [t for t in centros_c[d] if nerv_d and t < min(nerv_d)]
                    antes = min(lead) - e[d] / 2 if lead else None          # a nervura antes da célula de entrada
                    entrada[d] = (min(nerv_d) - bw[d] / 2) if antes is not None and antes + bw[d] / 2 > a - dmin + 1e-9 \
                        else None
                caixas.append({"caixa": caixa, "linhas": linhas_c, "W": larguras, "centros": centros_c,
                               "entrada": entrada})
        cheias = [(x0, x1, y0, y1) for x0, x1, y0, y1 in nv["bases"]]
        celulas = set()
        if todas:            # D-1941: toda célula sem fôrma da laje, não só as em volta do capitel
            xs, ys = [q[0] for q in contorno], [q[1] for q in contorno]
            regioes = [((min(xs), max(xs)), (min(ys), max(ys)))]
        else:
            regioes = [(cx_["caixa"]["y"], cx_["caixa"]["x"]) for cx_ in caixas]
        for (x0, x1), (y0, y1) in regioes:
            for cx in no_reticulado(x0 - e["y"], x1 + e["y"] + tol, o["y"] + e["y"] / 2, e["y"]):
                for cy in no_reticulado(y0 - e["x"], y1 + e["x"] + tol, o["x"] + e["x"] / 2, e["x"]):
                    if any(a < cx < b and c < cy < d for a, b, c, d in cheias):
                        continue
                    if pg.ponto_no_poligono((cx, cy), contorno) == pg.FORA or \
                            any(pg.ponto_no_poligono((cx, cy), f) != pg.FORA for f in furos):
                        continue
                    if any(a < cx < b and c < cy < d for a, b, c, d in nv.get("molduras", {}).get("caixas", ())):
                        continue                          # D-2616: a moldura do furo já tem as tiras dela
                    if todas and any(abs(c0 - t) < b / 2 for dd, t in (("y", cx), ("x", cy))
                                     for c0, b in nv.get("largas", {}).get(dd, {}).items()):
                        continue                          # D-1941: célula da nervura larga
                    celulas.add((cx, cy))
        fixas, centros = {}, {}
        for d, k, kk in (("y", 0, 1), ("x", 1, 0)):
            outra = "x" if d == "y" else "y"
            # D-1941: a célula da faixa maciça de borda (fileira de ponta sem fôrma) não dá linha ao longo da faixa
            # (a linha da faixa de borda faz esse papel), só a que a atravessa até o contorno: x = 28,186 do .GRE da
            # OBRA-8 vai de 37,674 a 38,837 pela faixa de baixo, y = 50,704 de 36,447 a 37,198 pela da direita
            lo_f, hi_f = nv.get("fileiras_com_forma", {}).get(d, (-math.inf, math.inf)) if todas else \
                (-math.inf, math.inf)
            uteis = [cel for cel in celulas if lo_f < cel[k] < hi_f and     # D-2733: a tira da moldura no lugar da linha
                     not any(a < cel[0] < b and c < cel[1] < z
                             for a, b, c, z in nv.get("molduras", {}).get("ao_longo", {}).get(d, ()))]
            # D-3015: só no Modelo VI; no IV a linha existe a 5,3 cm (FOR0010M.GRE da OBRA-8, x = 25,136 com o contorno em 25,188)
            rentes = {(round(cel[0], 6), round(cel[1], 6)) for cel in uteis if _celula_rente_ao_contorno(cel, k, contorno)} \
                if todas and self.ed.modelo_estrutural == "VI" else ()
            if rentes:                                   # D-3015
                uteis = [cel for cel in uteis if (round(cel[0], 6), round(cel[1], 6)) not in rentes]
            if todas and self.p("grelha_nervurada_celula_borda_sem_linha") >= 0.5:
                # D-2414 (FOR0004M.GRE do TQS da obra-padrão, Piso 2, L9 Atex): a célula da fileira de ponta sem fôrma
                # (faixa maciça de borda) com o centro DENTRO da faixa da viga de borda (1,3 cm além da face) não
                # começa linha que a atravesse: sem as x = 15,671, 16,281… de y = 0 a 0,367 nem as y = 0,671, 1,281…
                # de x = 15,0 a 15,367. Com o centro fora da viga ela dá a linha (x = 28,186 da OBRA-8, D-1941); a
                # coluna de células de DENTRO que corre na viga segue a D-2121
                lo_o, hi_o = nv.get("fileiras_com_forma", {}).get(outra, (-math.inf, math.inf))
                faixas_v = [poli for _v, _r, _e, fx in self.faixas for poli in fx]
                meia, ext = (e[outra] - nv["secoes"][outra].bw_medio) / 2, nv.get("extremos")
                if ext is not None and self.p("grelha_nervurada_celula_inteira_na_borda") >= 0.5:
                    # D-3896: a fileira de ponta em que a cubeta não cabe inteira até a face da viga também não dá linha (FOR0004M.GRE da
                    # OBRA-6, L102: 0,593 da face ao vazio, sem as linhas x = −2,311, −1,701…; na L201, com 0,643, elas existem)
                    uteis = [cel for cel in uteis if lo_o < cel[kk] < hi_o or
                             ext[kk] - pg.TOL <= cel[kk] - meia and cel[kk] + meia <= ext[kk + 2] + pg.TOL]
                # D-3788 (FOR0004M.GRE do EST-OP-VAOS, Tipo): com o centro 2,2 cm FORA da viga (55 % do vazio da célula livre) o TQS também
                # não tem a linha; na OBRA-8 a célula está inteira fora dela. Entre os dois, hipótese: a linha pede 3/4 do vazio livre
                quarto = (e[outra] - bw[outra]) / 4 - 1e-6

                def _na_viga(cel):
                    para_fora = quarto if cel[kk] >= hi_o else -quarto
                    pontos = [cel[kk] + para_fora * i / 2 for i in range(3)]           # do centro ao meio da meia largura do vazio
                    return any(pg.ponto_no_poligono((cel[0], t) if d == "y" else (t, cel[1]), f) != pg.FORA
                               for t in pontos for f in faixas_v)
                uteis = [cel for cel in uteis if lo_o < cel[kk] < hi_o or not _na_viga(cel)]
            for c in sorted({cel[k] for cel in uteis}):
                ao_longo = sorted(cel[kk] for cel in uteis if abs(cel[k] - c) < 1e-6)
                corridas = []
                if todas and self.ed.modelo_estrutural == "VI":       # D-4285: lida no Modelo VI
                    centros[(d, c)] = ao_longo
                for t in ao_longo:
                    if corridas and t - corridas[-1][1] < e[outra] * 1.5:
                        corridas[-1][1] = t
                    else:
                        corridas.append([t, t])
                fixas[(d, c)] = [(round(a - e[outra] / 2, 9), round(b + e[outra] / 2, 9)) for a, b in corridas]
                if todas:
                    # D-1941: a corrida que não acaba numa fôrma segue, como o .GRE do TQS: pela célula fora da laje, no
                    # furo, na viga ou na faixa de borda até a face (x = 22,695 da OBRA-8 vai à face do P8) ou até a
                    # primeira fôrma adiante; na célula da nervura larga, até o eixo dela (y = 42,164 começa em 30,930)
                    def ate_o_contorno(t0, passo, d, c, eixo):
                        # D-3172: além do eixo da nervura larga de borda só há o maciço dela até o contorno da laje: a linha segue até ele
                        # (y = 39,11, 43,99 e 44,60 do Tipo da OBRA-8 começam em x = 18,138, no contorno, e não no eixo 18,730)
                        meia = nv["largas"][outra][eixo] / 2
                        while abs(t0 - eixo) < meia:
                            t0 += passo
                        if pg.ponto_no_poligono((c, t0) if d == "y" else (t0, c), contorno) != pg.FORA:
                            return eixo
                        # a célula cortada pelo contorno ao longo da linha fica sem ela (y = 45,21, a 7,5 cm do contorno)
                        t1 = t0 - passo
                        inteira = all(pg.ponto_no_poligono((c + s, t1) if d == "y" else (t1, c + s), contorno) != pg.FORA
                                      for s in (-e[d] / 2, e[d] / 2))
                        return t0 if inteira else eixo

                    def adiante(t0, passo):
                        for n_ in range(1, 400):
                            t = t0 + n_ * passo
                            q = (c, t) if d == "y" else (t, c)
                            if any(a_ < q[0] < b_ and c_ < q[1] < d_ for a_, b_, c_, d_ in cheias):
                                return t - passo / 2 if n_ > 1 else None
                            if any(a_ < q[0] < b_ and c_ < q[1] < d_ for a_, b_, c_, d_ in nv.get("molduras", {}).get("caixas", ())):
                                return t - passo / 2 if n_ > 1 else None         # D-2616: a moldura do furo tem as tiras dela
                            larga = next((c0 for c0, b in nv.get("largas", {}).get(outra, {}).items()
                                          if abs(c0 - t) < b / 2), None)
                            if larga is not None:
                                return ate_o_contorno(t, passo, d, c, larga)
                            if (round(q[0], 6), round(q[1], 6)) in rentes:
                                return t - passo / 2
                            if (round(q[0], 6), round(q[1], 6)) in cel6 or not (lim[0] - e[outra] < t < lim[1] + e[outra]):
                                break
                        return -math.inf if passo < 0 else math.inf
                    lim = (min(ys), max(ys)) if d == "y" else (min(xs), max(xs))
                    cel6 = {(round(a_, 6), round(b_, 6)) for a_, b_ in celulas}
                    fx = fixas[(d, c)]
                    saida = []
                    for (a, b), (lo, hi) in zip(corridas, fx):
                        a2, b2 = adiante(a, -e[outra]), adiante(b, e[outra])
                        saida.append((lo if a2 is None else min(lo, a2), hi if b2 is None else max(hi, b2)))
                    if self.p("grelha_capitel_celula_de_entrada") >= 0.5:
                        # D-2416: a linha do centro que acaba numa célula do capitel (a fôrma vem logo depois) acaba na
                        # face da caixa do capitel, não na nervura seguinte (x = 5,343 do Piso 1 da geometria vai até
                        # y = 6,834, não 6,914); a que começa numa célula de entrada segue da nervura de antes
                        saida = [(self._ponta_no_capitel(caixas, d, outra, c, a, lo, -1),
                                  self._ponta_no_capitel(caixas, d, outra, c, b, hi, +1))
                                 for (a, b), (lo, hi) in zip(corridas, saida)]
                    # duas corridas que se encontram no meio (furo, pilar) dividem o vão
                    for i in range(len(saida) - 1):
                        if saida[i][1] > saida[i + 1][0]:
                            meio = (fx[i][1] + fx[i + 1][0]) / 2
                            saida[i], saida[i + 1] = (saida[i][0], meio), (meio, saida[i + 1][1])
                    fixas[(d, c)] = saida
        larguras = self._celulas_nas_bordas_dos_furos(fixas, contorno, furos, caixas) if todas and self._faixas_divididas_nos_furos() else {}
        return {"caixas": caixas, "fixas": fixas, "celulas": celulas, "celulas_por_x": sorted(celulas), "todas": todas,
                "larguras_nos_furos": larguras, "centros": centros}

    def do_lado_das_celulas(self, direcao, c, t0, t1, lo, hi, contorno) -> bool:
        """D-4285: o trecho (t0, t1) da linha das células sem fôrma está do mesmo lado do contorno que uma célula dela."""
        centros = self._macico.get("centros", {}).get((direcao, c))
        if not centros:
            return True
        return any(a - pg.TOL <= t0 and t1 <= b + pg.TOL and any(max(a, lo) <= t <= min(b, hi) for t in centros)
                   for a, b in _dentro(*_reta(direcao, c), contorno, borda=True))

    def sem_toco_da_faixa_em_outra_ponta(self, direcao, c, trechos, contorno) -> list:
        """D-4286: a linha da faixa maciça de borda da nervurada bidirecional é da ponta da laje que chega à face dessa borda. Noutra ponta,
        que não chega lá, o pedaço dela mais curto que o intereixo não existe no TQS."""
        nv = self._nerv or {}
        if len(trechos) < 2 or self.ed.modelo_estrutural != "VI" or nv.get("trelicada") or nv.get("pontas_uni") is not None or not (self._macico or {}).get("todas") or \
                c not in nv.get("faixas_borda", {}).get(direcao, {}):
            return trechos
        k = 0 if direcao == "y" else 1
        valores = [q[k] for q in contorno]
        lado = min((min(valores), max(valores)), key=lambda v: abs(v - c))
        partes = _dentro(*_reta(direcao, c), contorno, borda=True)
        n = len(contorno)
        da_borda = set()
        for i in (i for i, v in enumerate(valores) if abs(v - lado) <= TOL_FACE_DA_FAIXA):
            for passo in (1, -1):                         # do vértice da borda, pelo contorno, até cruzar a linha
                for j in range(1, n):
                    a, b = contorno[(i + (j - 1) * passo) % n], contorno[(i + j * passo) % n]
                    if (a[k] - c) * (b[k] - c) <= 0 and abs(a[k] - b[k]) > pg.TOL:
                        t = a[1 - k] + (c - a[k]) / (b[k] - a[k]) * (b[1 - k] - a[1 - k])
                        da_borda.update(m for m, (u, v) in enumerate(partes) if u - 1e-6 <= t <= v + 1e-6)
                        break
        if not da_borda:
            return trechos
        return [tr for tr in trechos if tr[1] - tr[0] >= nv["intereixo"][direcao] - pg.TOL or
                any(partes[m][0] - 1e-6 <= tr[0] and tr[1] <= partes[m][1] + 1e-6 for m in da_borda)]

    def _faixas_divididas_nos_furos(self) -> bool:
        """D-3013 e D-3017 valem só no Modelo VI, em que foram lidas (OBRA-7). No IV as linhas das células (D-1941) seguem inteiras ao lado do
        furo: na planta-tipo da OBRA-8 (FOR0008M.GRE, TQS V26), 1.181 m em comum e 8 m a mais sem a divisão, 1.152 m e 62 m com ela (D-3123)."""
        return self.p("grelha_nervurada_bi_furo_tqs") >= 0.5 and self.ed.modelo_estrutural == "VI"

    def _celulas_nas_bordas_dos_furos(self, fixas: dict, contorno, furos, capiteis=()) -> dict:
        """D-3013: a linha do centro das células sem fôrma (D-1941) com a borda de um furo dentro da largura dela se divide ali, como as tiras
        da moldura. FOR0014M.GRE da OBRA-7 (TQS V26): a célula de 23,66 a 24,13, com a borda do furo F6 em 23,80, são as linhas y = 23,73
        (até 23,80) e 23,966 (b 0,329); numa linha só, em 23,90, a faixa não chegava ao P1, que acaba em 23,80. O pedaço de até 1 cm entra no
        vizinho. A corrida que só existe por causa de um furo (até uma célula além dele)
        segue inteira, como na D-2616, e a que passa por um capitel também (D-2416). Troca as corridas em `fixas` e devolve
        (direção, c) → [(de, até, b)] das divididas."""
        nv, saida = self._nerv, {}
        caixas = [(min(q[0] for q in f), max(q[0] for q in f), min(q[1] for q in f), max(q[1] for q in f)) for f in furos if len(f) >= 3]
        for (d, c), corridas in list(fixas.items()):
            k = 0 if d == "y" else 1
            meia = (nv["intereixo"][d] - nv["secoes"][d].bw_medio) / 2
            inteiras = []
            outra = "x" if d == "y" else "y"
            passo = nv["intereixo"][outra]
            borda = [f(q[1 - k] for q in contorno) for f in (min, max)]
            for lo, hi in corridas:
                de, ate = max(lo, borda[0]), min(hi, borda[1])
                if any(f[2 - 2 * k] - passo <= de and ate <= f[3 - 2 * k] + passo and f[2 * k] < c + meia and f[2 * k + 1] > c - meia
                       for f in caixas) or any(m[d][0] < c + meia and m[d][1] > c - meia and m[outra][0] < ate and m[outra][1] > de
                                               for m in (cap["caixa"] for cap in capiteis)):
                    inteiras.append((lo, hi))
                    continue
                tiras = _tiras_entre(c - meia, c + meia, [v for f in caixas for v in f[2 * k:2 * k + 2]])
                if len(tiras) == 1:
                    inteiras.append((lo, hi))
                    continue
                for a, b in tiras:
                    t = round((a + b) / 2, 9)
                    fixas.setdefault((d, t), []).append((lo, hi)) if t != c else inteiras.append((lo, hi))
                    saida.setdefault((d, t), []).append((lo, hi, b - a))
            if inteiras:
                fixas[(d, c)] = inteiras
            else:
                del fixas[(d, c)]
        return saida

    def nervuras_largas(self, linhas, xs, ys) -> None:
        """D-1941 (.GRE do TQS V26 da OBRA-8, 06-TIPO, L501): na nervurada bidirecional, a fileira de fôrmas que não tem
        nenhuma fôrma na laje (as faixas maciças dos alinhamentos de pilares, x = 18,425/19,035, 25,745 e 30,625/31,235)
        não tem nervuras nas bordas nem linhas nos centros: as nervuras dos dois lados se juntam numa só, no meio do vão
        entre as fileiras com fôrma, com a largura de face a face das fôrmas (m·intereixo + bw: 0,75 com uma fileira
        vazia, seção 30; 1,36 com duas, seção 29), retângulo na altura toda. As fileiras vazias da ponta (entre o
        contorno e a primeira fileira com fôrma) seguem com a faixa maciça de borda."""
        nv = self._nerv
        nv["largas"] = {}
        for d, k, v in (("y", 0, xs), ("x", 1, ys)):
            e, o = nv["intereixo"][d], nv["origem"][d]
            bw = nv["secoes"][d].bw_medio
            ocupadas = sorted({round((((b[2 * k] + b[2 * k + 1]) / 2) - o - e / 2) / e) for b in nv["bases"]})
            nv["largas"][d] = {}
            # fileiras de ponta sem fôrma: faixa maciça de borda (sem linha de centro de célula)
            nv.setdefault("fileiras_com_forma", {})[d] = (o + e / 2 + ocupadas[0] * e - e / 2,
                                                          o + e / 2 + ocupadas[-1] * e + e / 2)
            for i0, i1 in zip(ocupadas, ocupadas[1:]):
                m = i1 - i0 - 1                               # fileiras vazias entre as duas com fôrma
                if m < 1:
                    continue
                c0, c1 = o + e / 2 + i0 * e, o + e / 2 + i1 * e
                fora = [c for c in linhas[d] if c0 + 1e-6 < c < c1 - 1e-6]
                linhas[d] = [c for c in linhas[d] if c not in fora]
                meio = round((c0 + c1) / 2, 9)
                linhas[d] = sorted(linhas[d] + [meio])
                nv["largas"][d][meio] = m * e + bw

    def _largas_nas_bordas_dos_furos(self, linhas, furos) -> None:
        """D-3017: a nervura larga (D-1941) com a borda de um furo dentro da largura dela se divide ali em toda a extensão, como as células da
        D-3013. FOR0014M.GRE da OBRA-7 (TQS V26): a de 22,892 a 23,662, com bordas de furos em 23,202, 23,402, 23,502 e 23,602, são as linhas
        y = 23,047 (b 0,31), 23,302 (0,20), 23,452 (0,10), 23,552 (0,10) e 23,631 (0,06), esta por dentro da V601 (D-2121). A nervurada com capitel fica como estava (não lida)."""
        nv = self._nerv
        if nv.get("capiteis"):
            return
        caixas = [(min(q[0] for q in f), max(q[0] for q in f), min(q[1] for q in f), max(q[1] for q in f)) for f in furos if len(f) >= 3]
        for d, k in (("y", 0), ("x", 1)):
            for c, b in list(nv["largas"].get(d, {}).items()):
                tiras = _tiras_entre(c - b / 2, c + b / 2, [v for f in caixas for v in f[2 * k:2 * k + 2]])
                if len(tiras) < 2:
                    continue
                del nv["largas"][d][c]
                nv["largas"][d].update({round((x0 + x1) / 2, 9): x1 - x0 for x0, x1 in tiras})
                nv.setdefault("tiras_das_largas", set()).update((d, round((x0 + x1) / 2, 9)) for x0, x1 in tiras)
                linhas[d] = sorted([x for x in linhas[d] if x != c] + [round((x0 + x1) / 2, 9) for x0, x1 in tiras])

    def sem_toco_na_nervura_larga(self, direcao, trechos) -> list:
        """D-3172: a linha do maciço que sai do eixo da nervura larga e acaba em até 5 cm na face do pilar não existe no .GRE do
        TQS (y = 45,21 do Tipo da OBRA-8, 2,3 mm entre o eixo e a face do P8): ela prenderia a faixa ao pilar. O pedaço da linha que segue do outro lado do eixo fica."""
        eixos = self._nerv.get("largas", {}).get("x" if direcao == "y" else "y", {})
        solta = lambda v, tr: not any(q is not tr and min(abs(q[0] - v), abs(q[1] - v)) < 1e-6 for q in trechos)   # noqa: E731
        return [tr for tr in trechos if tr[1] - tr[0] > TOCO_NA_LARGA or
                not any(abs(v - x) < 1e-6 and solta(v, tr) for v in tr for x in eixos)]

    def viga_ao_longo_da_celula(self, direcao, c) -> set[int]:
        """D-2121 (hipótese medida; FOR0006M.GRE do TQS V26 da OBRA-8, 04-TIPO_02): com as células sem fôrma da
        nervurada na malha (D-1941, critério `grelha_nervurada_celulas_tqs`), a linha do centro da célula ou a nervura
        que cai DENTRO da largura de uma viga paralela não é cortada pela faixa dela: o TQS a corre por dentro da viga
        até a face do pilar (V325 × P3: x = 25,1355, 1,3 cm dentro da face, de y = 51,344 a 55,489, seção 28 de
        0,47 × 0,20; V309: a nervura y = 53,4494, 3,5 cm do eixo, da face do pilar em x = 17,163 a 18,73, seção 30) e
        as linhas que cruzam a viga ganham nó nela (barra 1835 de 8 cm da linha ao eixo da V325). Devolve os id() das
        faixas de viga que essa linha atravessa ao comprido (vazio fora da regra)."""
        mac = getattr(self, "_macico", None)
        if not mac or not mac.get("todas"):
            return set()
        nv = self._nerv or {}
        e, o = nv.get("intereixo", {}).get(direcao, 0.0), nv.get("origem", {}).get(direcao, 0.0)
        nervura = e > 0.0 and abs((c - o) / e - round((c - o) / e)) < 1e-6 and self.larga(direcao, c) is None
        if (direcao, c) not in mac["fixas"] and not nervura and (direcao, c) not in nv.get("faixas_da_ponta_livre", ()) and \
                (direcao, c) not in nv.get("tiras_das_largas", ()):
            return set()
        memo = mac.setdefault("na_viga", {})
        if (direcao, c) in memo:
            return memo[(direcao, c)]
        k = 0 if direcao == "y" else 1
        saida = memo[(direcao, c)] = set()
        na_borda = self._linha_na_viga_de_borda()       # D-2937: no Modelo VI o TQS não a tem
        for _v, r, eixo, fx in self.faixas:
            for (a, b), poli in zip([(a, b) for a, b in zip(eixo, eixo[1:]) if math.dist(a, b) > pg.TOL], fx):
                if abs(a[k] - b[k]) <= pg.TOL and abs(c - a[k]) < float(r.b) / 2 - pg.TOL \
                        and (na_borda or not self._viga_na_borda(a, b, float(r.b))):
                    saida.add(id(poli))
        return saida

    def _linha_na_viga_de_borda(self) -> bool:
        """D-2937: a linha corre dentro da viga sem laje do outro lado: no TQS, no Modelo IV sim e no VI não."""
        modo = self.p("grelha_nervurada_linha_na_viga_de_borda")
        return modo >= (1.5 if self.ed.modelo_estrutural == "VI" else 0.5)

    def _viga_na_borda(self, a, b, largura: float) -> bool:
        """D-2937: na maior parte de um dos lados do trecho a–b da viga não há laje nenhuma deste nível."""
        L = math.dist(a, b)
        u = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        lajes = [x[2] for x in self._lajes_do_nivel]
        n = max(4, math.ceil(L / 0.25))
        for lado in (-1.0, 1.0):
            d = lado * (largura / 2 + 0.05)
            pontos = [(a[0] + u[0] * L * (i + 0.5) / n - u[1] * d, a[1] + u[1] * L * (i + 0.5) / n + u[0] * d) for i in range(n)]
            if sum(all(pg.ponto_no_poligono(p, f) == pg.FORA for f in lajes) for p in pontos) > n / 2:
                return True
        return False

    def larga(self, direcao, c) -> float | None:
        """D-1941: largura da nervura larga da linha `c` (`nervuras_largas`); None nas outras."""
        larg = (self._nerv or {}).get("largas", {}).get(direcao, {})
        return next((b for c0, b in larg.items() if abs(c0 - c) < 1e-6), None)

    @staticmethod
    def _ponta_no_capitel(caixas, d, outra, c, celula, ponta, sentido):
        """D-2416: a ponta da corrida de células da linha (d, c) que acaba na célula `celula` dentro da caixa de um
        capitel (fora da fileira de entrada) para na face da caixa."""
        for cx_ in caixas:
            (lo_p, hi_p), (lo_a, hi_a) = cx_["caixa"][d], cx_["caixa"][outra]
            ent = cx_["entrada"][outra]
            if not (lo_p < c < hi_p and lo_a < celula < hi_a) or (ent is not None and celula < ent):
                continue
            if sentido > 0 and ponta > hi_a:
                return hi_a
            if sentido < 0 and ponta < lo_a:
                return lo_a
        return ponta

    def cortes_do_capitel(self, direcao, c, t0, t1, cruzam=()) -> list[float]:
        """D-2416 (FOR0003M.GRE do TQS V25 do modelo de geometria, P6 e P7): a linha que passa pela caixa do capitel
        tem nó nas faces da caixa (onde a seção muda: x = 5,6478 em y = 5,166 e 6,834) e, na linha do centro, na face
        da primeira nervura depois da fileira de entrada (x = 5,343 em y = 5,615)."""
        mac = getattr(self, "_macico", None)
        if not mac or self.p("grelha_capitel_celula_de_entrada") < 0.5:
            return []
        outra = "x" if direcao == "y" else "y"
        saida = []
        for cx_ in mac["caixas"]:
            lo_p, hi_p = cx_["caixa"][direcao]
            if not lo_p - pg.TOL <= c <= hi_p + pg.TOL:
                continue
            lo, hi = cx_["caixa"][outra]
            ent = cx_["entrada"][outra]
            if ent is not None and any(abs(c - t) < 1e-6 for t in cx_["centros"][direcao]):
                lo = ent
            saida += [t for t in (lo, hi) if t0 + pg.TOL < t < t1 - pg.TOL]
        # sem nó a menos da distância mínima de outro nó da linha (CRITGRE; CT-D4: a face 3,8475 a 4,75 cm da nervura
        # 3,80 não dá nó no .GRE do TQS V26)
        dmin = self.p("grelha_distancia_contorno")
        outros = [t0, t1] + [t for t in cruzam if t0 < t < t1]
        return [t for t in saida if all(abs(t - u) >= dmin - 1e-9 for u in outros)]

    def _linha_do_capitel(self, m, direcao, c) -> bool:
        """D-2997: o ponto m está na caixa de um capitel que conta a linha `c` entre as dele."""
        for cx_ in (getattr(self, "_macico", None) or {}).get("caixas", ()):
            (x0, x1), (y0, y1) = cx_["caixa"]["y"], cx_["caixa"]["x"]
            if x0 - pg.TOL <= m[0] <= x1 + pg.TOL and y0 - pg.TOL <= m[1] <= y1 + pg.TOL:
                return len(cx_["linhas"][direcao]) > 1 and any(abs(c - t) < 1e-6 for t in cx_["linhas"][direcao])
        return False

    def secao_no_macico(self, r, m, direcao, c):
        """K.3d5n (D-1082): seção, fator de torção, fator de flexão e largura (None = a tributária) da barra de laje no
        maciço do capitel ou nas células sem fôrma em volta dele (`malha_do_capitel`); None fora deles."""
        nv, mac = self._nerv, self._macico
        for cx_ in mac["caixas"]:
            (x0, x1), (y0, y1) = cx_["caixa"]["y"], cx_["caixa"]["x"]
            if x0 - pg.TOL <= m[0] <= x1 + pg.TOL and y0 - pg.TOL <= m[1] <= y1 + pg.TOL:
                outra = "x" if direcao == "y" else "y"
                ent = cx_.get("entrada", {}).get(outra)
                if ent is not None and (m[1] if direcao == "y" else m[0]) < ent and \
                        any(abs(c - t) < 1e-6 for t in cx_["centros"][direcao]) and \
                        self.p("grelha_capitel_celula_de_entrada") >= 0.5:
                    break                     # D-2416: célula de entrada, a seção da célula sem fôrma (abaixo)
                linhas = cx_["linhas"][direcao]
                i = next((j for j, t in enumerate(linhas) if abs(t - c) < 1e-6), None)
                if i is None or len(linhas) < 2:
                    return None
                b = cx_["W"][direcao] / (len(linhas) - 1)
                if i in (0, len(linhas) - 1):
                    b /= 2
                return (self.secao(b, r.espessura), 1.0 / self.p("grelha_capitel_divisor_torcao"),
                        1.0 / self.p("grelha_capitel_divisor_flexao"), b)
        if mac.get("todas") and self.p("grelha_nervurada_celula_borda_sem_linha") >= 0.5 and \
                self.faixa_de_borda(direcao, c) is not None and (direcao, c) not in mac["fixas"]:
            # D-2414 (FOR0004M.GRE do TQS da obra-padrão, Piso 2, L9): a linha da faixa maciça de borda ao lado das
            # células da fileira de ponta segue o retângulo da faixa (seção 23, 0,372 × 0,30), não a T da nervura
            return None
        e = nv["intereixo"][direcao]
        s = nv["secoes"][direcao]
        lados = ((m[0] - e / 2, m[1]), (m[0] + e / 2, m[1])) if direcao == "y" else \
            ((m[0], m[1] - e / 2), (m[0], m[1] + e / 2))
        if (direcao, c) in mac["fixas"]:                  # centro de fôrma fora do capitel: retângulo sem torção
            # D-1941: na regra de todas as células (TG23 do TQS, Ix = It/100) a torção é a das nervuras
            fj = 1.0 / self.p("grelha_divisor_torcao_nervuras") if mac.get("todas") else 0.0
            u = m[1] if direcao == "y" else m[0]
            b = next((b for lo, hi, b in mac.get("larguras_nos_furos", {}).get((direcao, c), ()) if lo - pg.TOL <= u <= hi + pg.TOL),
                     mac.get("larguras", {}).get((direcao, c), e - s.bw_medio))
            sec = self.secao(b, r.espessura)
            if mac.get("todas"):
                self.__dict__.setdefault("_secoes_centro", set()).add(sec)
            return sec, fj, 1.0, None
        if "larguras" in mac:                             # D-2934: a nervura que nenhum furo dividiu segue T na laje toda
            return self.secao_nervura(s, e), 1.0 / self.p("grelha_divisor_torcao_nervuras"), 1.0, None
        # nervura entre células sem fôrma: segue com a T da nervura do intereixo, como fora do maciço
        por_x = mac["celulas_por_x"]                      # PG.81: só as células na faixa de x do ponto (a folga não decide)

        def na_celula(p):
            perto = por_x[bisect.bisect_left(por_x, (p[0] - e - 1e-6,)):bisect.bisect_right(por_x, (p[0] + e + 1e-6,))]
            return any(abs(p[0] - a) < e and abs(p[1] - b) < e and abs(p[0] - a) <= e / 2 + 1e-6 and
                       abs(p[1] - b) <= e / 2 + 1e-6 for a, b in perto)
        if any(na_celula(p) for p in lados):
            return self.secao_nervura(s, e), 1.0 / self.p("grelha_divisor_torcao_nervuras"), 1.0, None
        return None

    # --- K.3d8b: laje nervurada -----------------------------------------------------------------------------------
    def nervuras(self, laje, r) -> dict | None:
        """Dados da malha da nervurada (D-99): linhas nas nervuras, a meio intereixo do centro de um vazio inteiro e a
        cada intereixo; bases dos vazios (embaixo, a maior) em coordenadas da planta. None, com erro, quando não há
        regra: treliçada, fôrma unidirecional, sem vazios ou fôrma girada fora dos eixos da planta (a malha do G5 é
        ortogonal)."""
        from estructo.modelo import formas_nervura as fn
        if r.tipo == "Treliçada":
            return self.trelicada(laje, r)
        if r.tipo in LAJES_DE_PAINEIS:
            return self.alveolar(laje, r)
        n = getattr(r, "nervura", None)
        if r.tipo == "Nervurada" and n is not None and getattr(n.forma, "tipo", "") == "unidirecional":
            return self.trelicada(laje, r, nervurada=True)
        motivo = ""
        if r.tipo != "Nervurada":
            motivo = f"laje {r.tipo.lower()} ainda sem regra de grelha"
        elif n is None or not n.vazios or fn.volume_do_vazio(n.forma) is None:
            motivo = "nervurada sem a fôrma bidirecional e os vazios"
        elif not _nos_eixos(n.angulo):
            motivo = f"fôrma girada {n.angulo:g}° (a malha só segue fôrma a 0° ou 90° da planta)"
        if motivo:
            self.erro("K3-TIPO-LAJE", f"{laje.nome}: {motivo}", laje.id)
            return None
        girada = round(n.angulo / 90.0) % 2 == 1
        f = n.forma
        # direção da fôrma de cada linha da grelha: "y" = linha x = c, barras ao longo de y (nervura que corre em y)
        forma_da = {"y": "x" if girada else "y", "x": "y" if girada else "x"}
        intereixo = {d: getattr(f, f"intereixo_{forma_da[d]}") for d in ("y", "x")}
        bases, medias = [], []
        for v in n.vazios:
            (lx, lx_s), (ly, ly_s) = fn.extensoes_do_vazio(f, v.medida_x, v.medida_y)   # ao longo de x e de y da fôrma
            gx, gy = (ly, lx) if girada else (lx, ly)
            cx, cy = map(float, v.centro)
            bases.append((cx - gx / 2, cx + gx / 2, cy - gy / 2, cy + gy / 2))
            # VI.11z9 (D-2333): o vazio na largura média (meia altura), a que o TQS mede da face à faixa de borda
            mx, my = ((ly + ly_s) / 2, (lx + lx_s) / 2) if girada else ((lx + lx_s) / 2, (ly + ly_s) / 2)
            medias.append((cx - mx / 2, cx + mx / 2, cy - my / 2, cy + my / 2))
        # D-2661: as linhas seguem os vazios lançados: o passo deles manda quando não é o intereixo da fôrma
        intereixo = {d: fn.passo_dos_vazios([tuple(map(float, v.centro)) for v in n.vazios], 0 if d == "y" else 1, e)
                     for d, e in intereixo.items()}
        cheio = next((v for v in n.vazios if not v.medida_x and not v.medida_y), None)
        medidos = [v for v in n.vazios if v.medida_x and v.medida_y]
        if cheio is None and medidos:
            # D-1422 (hipótese, OBRA-7 L202/L801/L902): a nervurada importada do LDF traz todos os vazios com as duas
            # medidas (47 × 47 cm na fôrma de 61), nenhum «inteiro»; o vazio mais comum com as duas medidas (o corrente)
            # alinha a malha. Vazio cortado numa direção só (uma medida) não alinha: segue o erro
            medidas = Counter((round(float(v.medida_x), 4), round(float(v.medida_y), 4)) for v in medidos)
            mx, my = max(medidas, key=lambda m: (medidas[m], m[0] * m[1]))
            cheio = next(v for v in medidos if (round(float(v.medida_x), 4), round(float(v.medida_y), 4)) == (mx, my))
            self.aviso("K3-NERVURA-ALINHAMENTO", f"{laje.nome}: sem vazio inteiro; malha alinhada pelo vazio corrente "
                       f"({mx * 100:g} × {my * 100:g} cm, hipótese D-1422)", laje.id)
        if cheio is None:
            self.erro("K3-TIPO-LAJE", f"{laje.nome}: nervurada sem vazio inteiro para alinhar as linhas da malha", laje.id)
            return None
        cx, cy = map(float, cheio.centro)
        origem = {"y": cx + intereixo["y"] / 2, "x": cy + intereixo["x"] / 2}
        secoes = {d: fn.secao_da_nervura(f, forma_da[d], n.capa) for d in ("y", "x")}
        if self.p("grelha_inercia_nervura_tabela") >= 0.5:      # D-3894: a inércia do cadastro da fôrma, como o .GRE do TQS
            secoes = {d: dataclasses.replace(s, inercia=i) if s is not None and (i := fn.inercia_da_tabela(f, forma_da[d], n.capa)) else s
                      for d, s in secoes.items()}
        capiteis = [[tuple(map(float, q)) for q in c] for c in n.capiteis if len(c) >= 3]
        return {"intereixo": intereixo, "origem": origem, "bases": bases, "secoes": secoes, "capa": n.capa,
                "capiteis": capiteis, "bases_medias": medias}

    # --- PRE.8: laje alveolar --------------------------------------------------------------------------------------
    def alveolar(self, laje, r) -> dict | None:
        """Alveolar ou π (PRE.23): uma linha por painel, no eixo dele, com a seção solidarizada à capa, e nenhuma na transversal: o
        painel leva a carga só aos apoios das pontas, onde é articulado como a vigota (D-3081). None, com erro, se girado fora dos eixos."""
        from estructo.modelo import alveolares as al
        from estructo.modelo.formas_nervura import SecaoNervura
        n = r.nervura
        if n is None or not n.paineis:
            self.erro("K3-TIPO-LAJE", f"{laje.nome}: laje sem painéis distribuídos", laje.id)
            return None
        if not _nos_eixos(n.angulo):
            self.erro("K3-TIPO-LAJE", f"{laje.nome}: painéis a {n.angulo:g}° (a malha só segue painéis a 0° ou 90° da planta)",
                      laje.id)
            return None
        dv = "y" if round(n.angulo / 90.0) % 2 == 1 else "x"
        larguras = al.linhas_da_grelha(n)
        eixos = sorted(larguras)
        b, h = n.painel.largura, n.painel.altura
        area, yc, inercia = al.propriedades(n.painel, n.capa)
        bw = n.painel.area / h                            # a alma equivalente, só para a torção
        return {"trelicada": dv, "intereixo": {dv: b}, "origem": {dv: eixos[0]}, "posicoes": {dv: eixos}, "larguras_dos_paineis": larguras,
                "paineis": al.trechos_ao_longo(n), "bases": [],
                "secoes": {dv: SecaoNervura("x", bw, bw, h + n.capa, b, area, yc, inercia)}, "capa": n.capa, "espacamento": 0.0,
                "capiteis": [], "nervuras": [], "divisor": "grelha_divisor_torcao_trelicadas"}

    # --- S.5a: laje treliçada --------------------------------------------------------------------------------------
    def trelicada(self, laje, r, nervurada: bool = False) -> dict | None:
        """S.5a1 (D-190): malha da treliçada unidirecional. Uma linha por vigota, no intereixo da fôrma do catálogo
        (K.3d3a), a primeira a meio intereixo do bordo do contorno (hipótese: faixas de um intereixo cobrindo a laje);
        a vigota é a T da nervura da fôrma com a capa, com o divisor de torção da treliçada. Na transversal, nada (S.5d3,
        como o TQS V26) ou, com `grelha_trelicada_transversais`, só a capa (retângulo largura × capa, sem nervura de
        travamento; hipótese antiga da D-190), no espaçamento do critério `grelha_espacamento_trelicada`. None, com erro, sem fôrma, com fôrma bidirecional (S.5b) ou girada
        fora dos eixos da planta.
        T.1b (D-792, hipótese): `nervurada` = laje nervurada de fôrma unidirecional (a do TQS importada, D-521), na
        mesma malha: nervura no lugar da vigota, com o divisor de torção das nervuras; com os vazios, as nervuras a meio
        intereixo do centro de um vazio (como a bidirecional, K.3d8b), senão a meio intereixo do bordo."""
        from estructo.modelo import formas_nervura as fn
        n = getattr(r, "nervura", None)
        motivo = ""
        if n is None or fn.validar_forma(n.forma):
            motivo = ("nervurada sem fôrma válida" if nervurada
                      else "treliçada sem a fôrma do catálogo (vigota e enchimento)")
        elif not n.capa > 0:
            motivo = "treliçada sem capa"
        elif n.forma.tipo != "unidirecional":
            motivo = "treliçada bidirecional ainda sem regra de grelha (S.5b)"
        elif not _nos_eixos(n.angulo):
            motivo = f"fôrma girada {n.angulo:g}° (a malha só segue fôrma a 0° ou 90° da planta)"
        if motivo:
            self.erro("K3-TIPO-LAJE", f"{laje.nome}: {motivo}", laje.id)
            return None
        dv = "y" if round(n.angulo / 90.0) % 2 == 1 else "x"        # direção das barras de vigota na planta
        e = n.forma.intereixo_x
        perp = [float(q[1] if dv == "x" else q[0]) for q in r.contorno]
        forma_secao = n.forma
        if not nervurada and self.p("grelha_trelicada_alma_retangular") >= 0.5:
            # S.5d3 (D-190, 30/11/2026): no .GRE do TQS V26 (Piso 3 do CT-D4 com a treliçada EPS) a vigota é a T com a
            # alma retangular de largura LNX = intereixo − largura do bloco (a de cima), não o trapézio da fôrma
            forma_secao = dataclasses.replace(n.forma, vazio_inferior_x=n.forma.vazio_superior_x)
        dados = {"trelicada": dv, "intereixo": {dv: e}, "origem": {dv: min(perp) + e / 2}, "bases": [],
                 "secoes": {dv: fn.secao_da_nervura(forma_secao, "x", n.capa)}, "capa": n.capa,
                 "bloco": float(n.forma.vazio_superior_x),
                 # S.5d3 (D-190): no .GRE do TQS V26 a treliçada sem nervura de travamento não tem barra transversal
                 # interna (só as vigotas); `grelha_trelicada_transversais` 1 volta às linhas da capa (hipótese antiga)
                 "espacamento": self.p("grelha_espacamento_trelicada")
                 if nervurada or self.p("grelha_trelicada_transversais") >= 0.5 else 0.0,
                 "capiteis": [[tuple(map(float, q)) for q in c] for c in n.capiteis if len(c) >= 3],
                 "posicoes": {}, "nervuras": [],
                 "divisor": "grelha_divisor_torcao_nervuras" if nervurada else "grelha_divisor_torcao_trelicadas"}
        if not nervurada and n.forma.calha > 0:      # CT.3 (D-2541): nervura transversal do bloco com calha
            aba = float(cr.valor_efetivo("lajes_enchimento_altura_vigota", self.projeto.criterios, self.ed.norma,
                                         edificio=self.ed.id, pavimento=self.pav.id, elemento=laje.id).valor)
            dados["transversal_bloco"] = fn.secao_transversal_da_calha(n.forma, n.capa, aba)
        if nervurada:
            if n.vazios:
                c = n.vazios[0].centro
                dados["origem"][dv] = float(c[1] if dv == "x" else c[0]) + e / 2
                pontas = self.pontas_da_unidirecional(r, dv)
                if pontas is not None:
                    dados["espacamento"], dados["pontas_uni"] = 0.0, pontas
            return dados
        if n.vazios:
            # S.5 (22/11/2026, D-447 item 1): com os blocos distribuídos, uma linha por vigota, nas posições do
            # detalhamento (entre as fileiras, as justapostas lado a lado), e as nervuras transversais das aberturas
            # (P.14f) como barras retangulares (largura da nervura × espessura), onde as vigotas cortadas apoiam
            from estructo.lajes import trelicada as tl
            from estructo.modelo import enchimentos as en
            cubetas = en.cubetas_da_laje(r)
            # S.5d4 (D-1057, 30/11/2026): no .GRE do TQS V26 (Piso 3 do CT-D4 e sonda da treliçada) não há vigota por
            # fora da fileira da ponta: a região da face da viga à primeira fileira de blocos é a faixa maciça de borda
            # (`faixas_de_borda`, no laço das lajes); `grelha_trelicada_faixa_borda` 0 volta à vigota encostada (S.5)
            borda = self.p("grelha_trelicada_faixa_borda") >= 0.5
            faces = (math.inf, -math.inf) if borda else (-math.inf, math.inf)
            posicoes = tl.vigotas_dos_enchimentos(cubetas, dv, faces, en.base_da_vigota(n.forma),
                                                  self.p("lajes_trelicada_largura_vigota"))
            if posicoes:
                dados["posicoes"][dv] = posicoes
                dados["vaos"] = {dv: tl.vaos_entre_fileiras(cubetas, dv)}                      # D-2632
                dados["largura_vigota"] = self.p("lajes_trelicada_largura_vigota")
            if self.p("grelha_trelicada_travamentos") >= 0.5:
                # VI.10b9 (D-1280): nervuras de travamento nas faixas sem bloco, como o .GRE do TQS das obras reais
                dados["travamentos"] = tl.travamentos_dos_enchimentos(
                    cubetas, dv, posicoes, self.p("grelha_trelicada_travamento_folga_min"), r.contorno,
                    degraus=self.p("grelha_trelicada_travamento_degraus") >= 0.5,              # D-2334
                    pontas=self.p("grelha_trelicada_travamento_degrau_ponta") >= 0.5,          # D-2359
                    ate_a_viga=self.p("grelha_trelicada_travamento_ate_a_viga") >= 0.5,        # D-2359
                    ate_o_meio=self.p("grelha_trelicada_macico_cortes_dos_blocos") >= 0.5)     # D-2949
            aberturas = [*r.furos, *self._aberturas.get(laje.id, ())]
            nervuras = [[tuple(map(float, q)) for q in rr]
                        for rr in en.nervuras_das_aberturas_da_laje(r, *self._obstaculos_da_laje(r))]
            nos_blocos = {(*v, *l) for *_p, v, l in tl.pontas_nos_furos(cubetas, dv, aberturas)} \
                if self.p("grelha_trelicada_furo_no_bloco") >= 0.5 else ()                         # D-2735
            tiras = tl.tiras_dos_shafts(cubetas, dv, aberturas, self.p("lajes_trelicada_largura_vigota"),
                                        nos_blocos=nos_blocos) \
                if self.p("grelha_trelicada_tira_do_shaft") >= 0.5 else []
            macicos = []
            if self.p("grelha_trelicada_macico_do_buraco") >= 0.5 and cubetas:
                # VI.3d (D-1413): bloco que falta no meio da coluna de blocos = região maciça, como o .GRE do TQS
                _v, pils, _a = en.obstaculos_da_planta(self.ed, self.pav.id)
                macicos = tl.macicos_dos_enchimentos(cubetas, dv, posicoes or (),
                                                     self.p("lajes_trelicada_largura_vigota"), pils,
                                                     self.p("grelha_trelicada_macico_cortes_dos_blocos") >= 0.5)
                macicos = [m for m in macicos if not tl.na_tira(m["buraco"], tiras)]           # CT.9: o do shaft é outro
                if macicos:
                    dados["macicos"] = macicos
            todos, da_calha = dados.get("travamentos", ()), []
            do_macico = [t for m in macicos for t in m["transversais"]]
            como_tqs = self.p("grelha_trelicada_nervura_do_shaft") >= 0.5
            if como_tqs:                    # CT.10 (D-2546): ligada às vigotas e ao lado da nervura da calha
                dados["nervura_shaft_rebaixada"] = dados.get("transversal_bloco") is not None
                nervuras = tl.nervuras_do_shaft_na_malha(
                    nervuras, [t for t in todos if dados["nervura_shaft_rebaixada"] and abs(t[1] - 2 * n.forma.calha) <= 0.005],
                    dv, posicoes or ())
            if dados.get("transversal_bloco") is not None and todos:
                # CT.6 (D-2544): a nervura da calha existe fora do buraco (com ou sem maciço) e segue inteira
                da_calha, do_macico = tl.nervuras_da_calha(
                    todos, macicos, nervuras, dv,
                    2 * n.forma.calha, posicoes or ())
                todos = [t for t in todos if abs(t[1] - 2 * n.forma.calha) > 0.005]
            if macicos or da_calha:
                trav = [t for t in todos                                    # o travamento do buraco sai: as
                        if not any(m["buraco"][0] - 1e-6 <= t[0] <= m["buraco"][1] + 1e-6 and   # transversais
                                   (t[2] is None or (t[2][0] < m["buraco"][3] and t[2][1] > m["buraco"][2]))
                                   for m in macicos)]                                         # do maciço ficam
                dados["travamentos"] = [*da_calha, *trav, *do_macico]
            if self.p("grelha_trelicada_furo_no_bloco") >= 0.5 and cubetas:
                # D-2553: o bloco cortado no furo não deixa barra transversal no vão dele, e a vigota para no meio do bloco
                dados["pontas_no_bloco"] = pontas = tl.pontas_nos_furos(
                    cubetas, dv, aberturas)
                kt = 1 if dv == "x" else 0
                dados["travamentos"] = tl.travamentos_fora_dos_furos(dados.get("travamentos", ()), pontas, blocos=(
                    min(q[kt] for c in cubetas for q in c.contorno), max(q[kt] for c in cubetas for q in c.contorno)))
                if self.p("grelha_trelicada_sobra_no_furo") >= 0.5:
                    # D-2631: a vigota com a borda do furo dentro dela são duas barras, e a do lado do furo guarda a mesa
                    dados["partidas"] = tl.vigotas_partidas(posicoes or (), pontas)
                    dados["travamentos"] = tl.travamentos_nas_partidas(dados["travamentos"], dados["partidas"])
                    dados["furos_nos_blocos"] = {(v, l) for *_p, v, l in pontas}
            if como_tqs and nervuras:
                nervuras, dados["travamentos"] = tl.faixas_na_nervura_do_shaft(
                    nervuras, dados.get("travamentos", ()), aberturas, dv)
            if tiras:
                k = 0 if dv == "x" else 1
                self.tiras_junto_dos_shafts(dados, tl, tiras, dv, aberturas, nervuras, r.contorno,
                                            (min(q[k] for c in cubetas for q in c.contorno),
                                             max(q[k] for c in cubetas for q in c.contorno)))
            if borda and cubetas:
                dados["base"], dados["cubetas"] = en.base_da_vigota(n.forma), cubetas
                k = 1 if dv == "x" else 0
                dados["fileiras"] = (min(q[k] for c in cubetas for q in c.contorno),
                                     max(q[k] for c in cubetas for q in c.contorno),
                                     min(q[1 - k] for c in cubetas for q in c.contorno),
                                     max(q[1 - k] for c in cubetas for q in c.contorno))
            dados["nervuras"] = nervuras
        return dados

    def faixa_da_ponta_ate_a_tira(self, trechos, direcao: str) -> None:
        """D-2735: a faixa maciça das pontas das vigotas, cortada pelo furo que encosta na viga delas, para no eixo da tira maciça
        ao lado do furo (`tiras_dos_shafts`), e não na borda dele, como o .GRE do TQS."""
        tiras = [x for x in self._nerv.get("tiras", ()) if x.get("no_bloco") and any(map(math.isinf, x["vao"]))]
        for c in self._nerv.get("transversais_borda", {}).get(direcao, {}) if tiras else ():
            def ponta(v, i, c=c):
                x = next((x for x in tiras if abs(x["tira"][i] - v) <= 0.01 and x["vao"][0] < c < x["vao"][1]), None)
                return v if x is None else x["eixo"]
            trechos[c] = [(ponta(a, 0), ponta(b, 1)) for a, b in trechos.get(c, ())]

    def tiras_junto_dos_shafts(self, dados: dict, tl, tiras, dv: str, aberturas, nervuras, contorno,
                               blocos: tuple = (-math.inf, math.inf)) -> None:
        """CT.9 (D-2545): as tiras maciças em volta dos shafts da treliçada entram nos `macicos` da malha, e sai o travamento só
        do vão do shaft, entre a borda dele e a vigota ao lado, que é a própria tira (no .GRE do TQS não há)."""
        k = 0 if dv == "x" else 1
        caixas = [(min(q[k] for q in f), max(q[k] for q in f), min(q[1 - k] for q in f), max(q[1 - k] for q in f))
                  for f in aberturas if len(f) >= 3]
        calha = dados["transversal_bloco"].bw_inferior if dados.get("transversal_bloco") is not None else None
        lado = [x["tira"] for x in tiras if x["ao_lado"]]
        l0, l1 = min((a for a, _z in lado), default=0.0) - 0.1, max((z for _a, z in lado), default=0.0) + 0.1

        def do_vao(c, b, lim):
            return lim is not None and (calha is None or abs(b - calha) > 0.005) and lim[0] >= l0 and lim[1] <= l1 and any(
                f0 < c < f1 and lim[0] < t1 and lim[1] > t0 for f0, f1, t0, t1 in caixas)
        dados["travamentos"] = [t for t in dados.get("travamentos", ()) if not do_vao(*t)]
        transversais = [(c, lim) for c, _b, lim in dados["travamentos"]] + [
            ((min(q[k] for q in rr) + max(q[k] for q in rr)) / 2, (min(q[1 - k] for q in rr), max(q[1 - k] for q in rr)))
            for rr in nervuras]
        com_tira = [y for x in tiras for y in tl.limites_das_tiras(
            [x], transversais, tl.trecho_da_laje(contorno, k, x["eixo"], x["vao"]), blocos=blocos)]
        dados["macicos"] = [*dados.get("macicos", ()), *({"longitudinais": [x["eixo"]], "b": x["b"], "limite": x["limite"]}
                                                         for x in com_tira)]
        dados["tiras"] = com_tira

    def _obstaculos_da_laje(self, r) -> tuple:
        """(vigas, pilares, aberturas) da planta, com só as aberturas que tocam a laje `r`."""
        from estructo.modelo import enchimentos as en
        vigas, pilares, aberturas = en.obstaculos_da_planta(self.ed, self.pav.id)
        return vigas, pilares, [a for a in aberturas
                                if pg.se_sobrepoem([tuple(q) for q in a], [tuple(q) for q in r.contorno])]

    def pontas_da_unidirecional(self, r, dv: str) -> tuple[float, float, float, float] | None:
        """VI.11e3e4 (D-2550): caixa das peças da nervurada unidirecional (perpendicular mín/máx dos centros, ao longo
        mín/máx das faces) quando vale a malha do TQS V26: sem transversais no vão e, da face da viga à primeira peça,
        uma faixa maciça com a espessura da laje (`faixas_de_borda`). Só no caso medido: laje retangular, malha de peças
        completa (ou com as regiões maciças de um furo ou de um capitel de canto, `lajes.macicos_uni`, D-2556 e D-2557)
        e nada mais dentro dela. Fora dele, None: a malha com as linhas da capa (D-792), que segura as nervuras cortadas."""
        from estructo.modelo import enchimentos as en
        from estructo.modelo import formas_nervura as fn
        n, contorno = r.nervura, [tuple(map(float, q)) for q in r.contorno]
        if not n.forma.comprimento > 0.0 or self.p("grelha_nervurada_uni_faixas_tqs") < 0.5:
            return None
        vigas, pilares, _shafts = en.obstaculos_da_planta(self.ed, self.pav.id)
        # todas as aberturas da planta: o furo importado do TQS volta como abertura do tipo "Furo em laje"
        aberturas = [pt.ler(a, self.pav.id, self.k).contorno for a in self.pav.aberturas]
        vazados = [[tuple(map(float, q)) for q in f] for f in r.furos if len(f) >= 3] + \
            [a for a in ([tuple(map(float, q)) for q in a] for a in aberturas)
             if len(a) >= 3 and pg.area_comum(a, contorno) > 1e-6]
        capiteis = [[tuple(map(float, q)) for q in c] for c in n.capiteis if len(c) >= 3]
        if (vazados or capiteis) and self.p("grelha_nervurada_uni_macicos_tqs") < 0.5:
            return None
        k = 1 if dv == "x" else 0
        perp = [float(v.centro[k]) for v in n.vazios]
        meios = [float(v.centro[1 - k]) for v in n.vazios]
        meias = [max(fn.extensoes_do_vazio(n.forma, v.medida_x, v.medida_y)[0]) / 2 for v in n.vazios]
        lo, hi = min(m - h for m, h in zip(meios, meias)), max(m + h for m, h in zip(meios, meias))
        fileiras, colunas = {round(p, 3) for p in perp}, {round(m, 3) for m in meios}
        if len(n.vazios) != len(fileiras) * len(colunas) and not (vazados or capiteis):
            return None                                            # peça que falta: região maciça ou recorte
        xs, ys = [q[0] for q in contorno], [q[1] for q in contorno]
        if abs(pg.area(contorno)) < 0.99 * (max(xs) - min(xs)) * (max(ys) - min(ys)):
            return None
        ao_longo = xs if dv == "x" else ys
        e = n.forma.intereixo_x
        if lo - min(ao_longo) > e or max(ao_longo) - hi > e:       # região maciça larga na ponta, sem medida no TQS
            return None
        folga = 0.05                                               # peça encostada que entra um pouco sob a viga
        (x0, x1), (y0, y1) = ((lo, hi), (min(perp), max(perp))) if dv == "x" else ((min(perp), max(perp)), (lo, hi))
        x0, x1, y0, y1 = x0 + folga, x1 - folga, y0 - folga, y1 + folga
        caixa = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        if any(pg.se_sobrepoem([tuple(q) for q in v], caixa) for v in vigas) or \
                any(pg.ponto_no_poligono(pg.centroide([tuple(q) for q in p]), caixa) != pg.FORA for p in pilares):
            return None
        if vazados or capiteis:
            # a face de cada viga em que as nervuras apoiam: a borda dela mais perto das peças, na largura das fileiras
            def bordas(lado):
                return [f(q[1 - k] for q in v) for v in vigas for f in [max if lado == 0 else min]
                        if min(q[k] for q in v) < max(perp) and max(q[k] for q in v) > min(perp)]
            faces = (max((b for b in bordas(0) if b <= lo + folga), default=None),
                     min((b for b in bordas(1) if b >= hi - folga), default=None))
            if self._macicos_uni(n, dv, vazados, capiteis, faces, (lo, hi)) is None:
                return None
            self._uni_pedido = (n, dv, vazados, capiteis, faces)
        else:
            self._uni_pedido = None
        return min(perp), max(perp), lo, hi

    @staticmethod
    def _macicos_uni(n, dv: str, vazados, capiteis, faces, pontas):
        """`lajes.macicos_uni.malha` com as caixas nas coordenadas da nervura (s ao longo dela, t na transversal). Sem as
        `faces` (lado sem viga), a ponta da malha de peças. None: polígono que não é retângulo
        nos eixos, ou caso não lido."""
        from estructo.lajes import macicos_uni as mu
        from estructo.modelo import formas_nervura as fn
        k = 0 if dv == "x" else 1

        def caixa(poli):
            xs, ys = [q[k] for q in poli], [q[1 - k] for q in poli]
            c = (min(xs), max(xs), min(ys), max(ys))
            return c if abs(abs(pg.area(poli)) - (c[1] - c[0]) * (c[3] - c[2])) < 1e-6 else None
        furos, caps = [caixa(p) for p in vazados], [caixa(p) for p in capiteis]
        if None in furos or None in caps:
            return None
        pecas = []
        for v in n.vazios:
            (ls, _ls), (lt, lt_s) = fn.extensoes_do_vazio(n.forma, v.medida_x, v.medida_y)
            s, t, lt = float(v.centro[k]), float(v.centro[1 - k]), (lt + lt_s) / 2
            pecas.append((s - ls / 2, s + ls / 2, t - lt / 2, t + lt / 2))
        return mu.malha(pecas, n.forma.intereixo_x, furos, caps,
                        tuple(p if f is None else f for f, p in zip(faces, pontas)))

    def macicos_da_unidirecional(self, linhas, limites) -> None:
        """VI.11e3h (D-2556 e D-2557): põe na malha as barras das regiões maciças do furo e do capitel da nervurada
        unidirecional. As faixas das pontas (`faixas_de_borda`) já estão nas linhas."""
        n, dv, vazados, capiteis, faces = self._uni_pedido         # as mesmas faces do aceite: não volta None aqui
        outra = "y" if dv == "x" else "x"
        m = self._macicos_uni(n, dv, vazados, capiteis, faces, self._nerv["pontas_uni"][2:])
        eixo = {"s": dv, "t": outra}

        def na_malha(d, c):
            return min(linhas[d], key=lambda v: abs(v - c), default=None)
        dados = {"larguras": {}, "nos": {}, "cortadas": {}}
        for (e, c), trechos in m.larguras.items():
            d = eixo[e]
            perto = na_malha(d, c)
            if perto is None or abs(perto - c) > 1e-3:
                linhas[d] = sorted(linhas[d] + [c])
                perto = c
            dados["larguras"][(d, perto)] = trechos
            if (e, c) in m.novas:
                limites.setdefault((d, perto), []).extend(m.novas[(e, c)])
            if (e, c) in m.nos:
                dados["nos"][(d, perto)] = m.nos[(e, c)]
        for t, trechos in m.cortadas.items():
            perto = na_malha(dv, t)
            if perto is not None and abs(perto - t) < 0.02:             # a nervura da borda dentro da viga não tem linha
                dados["cortadas"].setdefault((dv, perto), []).extend(trechos)
        for k, trechos in m.pontas.items():                        # D-2733: a faixa da ponta que o furo interrompe
            dados["cortadas"].setdefault((outra, (min, max)[k](linhas[outra])), []).extend(trechos)
        self._nerv["macicos_uni"] = dados

    def molduras_da_bidirecional(self, linhas, limites, vazios) -> None:
        """VI.11e3n (D-2616): em volta do furo da nervurada bidirecional, as tiras maciças entre ele e as nervuras inteiras mais
        perto (`lajes.macicos_bi`); a nervura cortada para na tira. O furo fora do caso lido segue com as linhas das
        células sem cubeta (D-1941)."""
        nv = self._nerv
        (boas, _fora), bordas, faces = self._molduras(linhas, vazios)
        if not boas:
            return
        dados = nv["molduras"] = {"larguras": {}, "nos": {}, "cortadas": {}, "caixas": [m.caixa for m in boas],
                                 "ao_longo": {"y": [], "x": []}}
        for m in boas:
            for d, c, de, ate, b in m.tiras:
                c = next((v for v in linhas[d] if abs(v - c) < 1e-6), c)
                linhas[d] = sorted(set(linhas[d]) | {c})
                limites.setdefault((d, c), []).append((de, ate))
                dados["larguras"].setdefault((d, c), []).append((de, ate, b, False))
                # D-2733: na célula sem cubeta ao lado da moldura, a tira que segue por ela é a linha ao longo dela
                dados["ao_longo"][d].append((c - b / 2, c + b / 2, de, ate) if d == "y" else (de, ate, c - b / 2, c + b / 2))
            for d, a, b, de, ate in m.colunas:            # D-3013: as tiras cobrem a coluna sem cubeta; sem a linha do centro
                dados["ao_longo"][d].append((a, b, de, ate) if d == "y" else (de, ate, a, b))
            for d, c, de, ate in m.cortadas:
                dados["cortadas"].setdefault((d, c), []).append((de, ate))
        self._bordas_nos_furos(boas, bordas, faces, linhas, dados["cortadas"])

    def _molduras(self, linhas, vazios):
        """(molduras, furos sem moldura), faixas junto das vigas e faces delas (D-2616, D-2733)."""
        from estructo.lajes import macicos_bi as mb
        nv = self._nerv
        nervuras = {d: [c for c in linhas[d] if self.larga(d, c) is None and self.faixa_de_borda(d, c) is None
                        and abs((c - nv["origem"][d]) / nv["intereixo"][d]
                                - round((c - nv["origem"][d]) / nv["intereixo"][d])) < 1e-6] for d in ("y", "x")}
        # D-2733: a faixa maciça junto de cada viga, que o furo perto dela corta ou divide
        bordas = {d: (min(((c, b) for c, b in fx.items() if c < min(nervuras[d], default=-math.inf)), default=None),
                      max(((c, b) for c, b in fx.items() if c > max(nervuras[d], default=math.inf)), default=None))
                  for d in ("y", "x") for fx in [nv.get("faixas_borda", {}).get(d, {})]}
        faces = {d: tuple(None if q is None else q[0] + k * q[1] / 2 for k, q in zip((-1, 1), bordas[d])) for d in bordas}
        return mb.molduras(vazios, nervuras, {d: nv["secoes"][d].bw_medio for d in ("y", "x")}, nv["bases"],
                           [mb.caixa(c) for c in nv["capiteis"]], faces), bordas, faces

    def particao_dos_furos(self, regiao, linhas, limites, vazios) -> bool:
        """VI.11f3 (D-2934, critério `grelha_nervurada_bi_particao_furos`): com algum furo fora do caso da moldura (D-2616), as linhas
        da laje são as tiras da partição pelas faces das cubetas e pelas bordas de todos os furos (`lajes.particao_bi`), como no
        superelemento do TQS. Com capitel segue a regra de antes (não medido). D-3123: 1 = só no Modelo VI, porque no IV o
        FOR*M.GRE do TQS tem as linhas das células (D-1941); 2 = também no IV. Devolve se a partição foi usada."""
        nv = self._nerv
        modo = self.p("grelha_nervurada_bi_particao_furos")
        if modo < 0.5 or modo < 1.5 and self.ed.modelo_estrutural != "VI":
            return False
        if nv["capiteis"] or self.p("grelha_nervurada_celulas_tqs") < 0.5 \
                or not self._molduras(linhas, vazios)[0][1]:
            return False
        from estructo.lajes import macicos_bi as mb
        from estructo.lajes import particao_bi as pb
        contorno = regiao[0]

        def fina(r, i):
            """A largura do trecho `i` da viga (a do LDF, `secoes_trecho`, quando houver) é até `pb.VIGA_FINA`."""
            b = next((t["b"] for t in getattr(r, "secoes_trecho", None) or [] if isinstance(t, dict) and t.get("trecho") == i and "b" in t), r.b)
            return float(b) <= pb.VIGA_FINA + 1e-6
        vigas = {k: [(mb.caixa(f), f) for _v, r, _e, fx in self.faixas for i, f in enumerate(fx) if fina(r, i) == k] for k in (False, True)}
        pilares = [(mb.caixa(f), f) for _p, f, _c in self.pilares]
        caixas = [(mb.caixa(f), f) for f in vazios]

        def dentro(p, polis):
            return any(q[0] <= p[0] <= q[1] and q[2] <= p[1] <= q[3] and pg.ponto_no_poligono(p, f) != pg.FORA for q, f in polis)

        def apoio(p):
            return "pilar" if dentro(p, pilares) else "viga" if dentro(p, vigas[False]) else "viga fina" if dentro(p, vigas[True]) else None
        reais = [f for f in vazios if not any(f is g for g in self._pelos_nos)]
        furos = pb.furos_na_laje(reais, lambda p: pg.ponto_no_poligono(p, contorno) != pg.FORA and not apoio(p)
                                 and not dentro(p, caixas))
        cubetas = nv.get("bases_medias") or nv["bases"]
        # a face de fora da laje em cada direção: a mais afastada nas linhas que passam pelas fileiras de cubetas e pelas bordas da laje
        pontas = {}
        for d, k in (("y", 0), ("x", 1)):
            outra = "x" if d == "y" else "y"
            j = 2 * (1 - k)
            cortes = {round((q[j] + q[j + 1]) / 2, 6) for q in cubetas} | {round(q[1 - k] + s, 6) for q in contorno for s in (-0.02, 0.02)}
            faces = [t for c in cortes for vao in _intervalos(*_reta(outra, c), regiao) for t in vao]
            if not faces:                                  # o furo toma o vão livre todo: segue a malha de antes, com o aviso dela
                return False
            pontas[d] = min(faces), max(faces)
        lajes = [contorno, *(x.contorno for x in self.pav.lajes if len(x.contorno) >= 3)]
        na_borda = self._linha_na_viga_de_borda()       # D-2937: a viga do poço sem a linha é do Modelo VI
        tiras = pb.tiras(pontas, {d: nv["secoes"][d].bw_medio for d in ("y", "x")}, cubetas, furos, contorno, apoio,
                         [f for f in vazios if not any(f is g for g in furos)],
                         lambda p: not na_borda and all(pg.ponto_no_poligono(p, f) == pg.FORA for f in lajes))
        fixas, larguras, presas = {}, {}, set()
        for d in ("y", "x"):
            e, o = nv["intereixo"][d], nv["origem"][d]
            linhas[d] = []
            for t in tiras[d]:
                if not t.trechos:
                    continue
                c = round(o + round((t.eixo - o) / e) * e, 9) if t.nervura else t.eixo        # a coordenada do reticulado
                linhas[d].append(c)
                if t.nervura:                              # a T de sempre, só parada nos furos
                    limites.setdefault((d, c), []).extend(t.trechos)
                    presas.add((d, c))
                else:
                    fixas[(d, c)], larguras[(d, c)] = list(t.trechos), t.b
        nv["particao"] = {"caixas": [], "fixas": fixas, "larguras": larguras, "presas": presas, "celulas": set(),
                          "celulas_por_x": [], "todas": True}
        return True

    def _bordas_nos_furos(self, molduras, bordas, faces, linhas, cortadas) -> None:
        """D-2733: a faixa maciça junto da viga para nas tiras do furo encostado nela; com o furo afastado, a parte entre ele e a viga
        corre inteira e só a outra para. Vários furos junto da mesma viga: a parte da viga vai até o mais perto dela. D-3372: o furo de canto
        com o recorte do pilar divide a faixa no vértice dele, e as duas partes param."""
        nas_faixas = self._nerv["faixas_borda"]
        for d in ("y", "x"):
            for i in (0, 1):
                aqui = [b for m in molduras for b in m.bordas if b[:2] == (d, i)]
                if not aqui:
                    continue
                (c, w), sinal, afastado = bordas[d][i], (1, -1)[i], min(b[2] for b in aqui)
                # D-3372: a faixa se divide também no recorte do pilar do furo de canto
                cortes = sorted(v for v in {afastado, *(q[2] for m in molduras for q in m.recortes if q[:2] == (d, i))} if 0.01 < v < w - 0.01)
                partes = [(c, w)]                                    # [(eixo da parte, distância da face da viga ao fim dela)]
                if cortes:
                    nas_faixas[d].pop(c)
                    lados = list(zip([0.0, *cortes], [*cortes, w]))
                    partes = [(round(faces[d][i] + sinal * (a + z) / 2, 9), z) for a, z in lados]
                    nas_faixas[d].update({e: z - a for (e, _z), (a, z) in zip(partes, lados)})
                    linhas[d] = sorted(set(linhas[d]) - {c} | {e for e, _z in partes})
                for e, z in partes:
                    if furos := [b[3:] for b in aqui if b[2] < z - 0.01]:
                        cortadas.setdefault((d, e), []).extend(furos)

    def no_macico_uni(self, direcao, c, t) -> tuple[float, bool] | None:
        """(b do retângulo, é do capitel?) da barra da linha `c` com o meio em `t`, nas regiões maciças da unidirecional e na
        moldura do furo da bidirecional; None fora."""
        nv = self._nerv or {}
        for a, z, b, no_capitel in (nv.get("macicos_uni") or nv.get("molduras") or {}).get("larguras", {}).get((direcao, c), ()):
            if a < t < z:
                return b, no_capitel
        return None

    def secao_da_laje(self, r, m, direcao, largura, fj) -> tuple[str, float, float]:
        """Seção, fator de torção e fator de flexão da barra de laje com o meio em m: na nervurada, a T da nervura
        (escalada pela largura tributária / intereixo) quando há vazio logo ao lado da nervura, com o divisor de torção
        das nervuras; no capitel (meio dentro ou na borda dele, K.3d8c), o retângulo com a flexão e a torção divididas
        pelos critérios do capitel; senão (maciça, ou trecho maciço da nervurada), o retângulo largura × espessura com
        G1."""
        nv = self._nerv
        if nv is None:
            cap = getattr(self, "_cap_mac", None)
            if cap and any(pg.ponto_no_poligono(m, c) != pg.FORA for c in cap["poligonos"]):
                # D-2460: barra do capitel da maciça (meio dentro ou na borda dele): retângulo com a altura do capitel,
                # a largura da malha dividida (FOR0005M.GRE do EST-OP-LAJES: b 0,175, h 0,26, I/2) e a torção da laje
                b = cap["b"] if self.p("grelha_largura_secao_malha") >= 0.5 else largura
                return self.secao(b, cap["h"]), fj, 1.0 / self.p("grelha_capitel_macica_divisor_flexao")
            return self.secao(largura, r.espessura), fj, 1.0
        # D-2557: na unidirecional o capitel já entrou pelas barras da região maciça (`no_macico_uni`)
        if not nv.get("macicos_uni") and any(pg.ponto_no_poligono(m, c) != pg.FORA for c in nv["capiteis"]):
            return (self.secao(largura, r.espessura), 1.0 / self.p("grelha_capitel_divisor_torcao"),
                    1.0 / self.p("grelha_capitel_divisor_flexao"))
        dv = nv.get("trelicada")
        if dv is not None:                                # S.5a: vigota (T com a capa) ou capa na transversal
            for rr in nv.get("nervuras", ()):             # S.5: nervura transversal da abertura (retângulo b × h)
                if direcao != dv and pg.ponto_no_poligono(m, rr) != pg.FORA:
                    k = 0 if direcao == "y" else 1
                    b = max(q[k] for q in rr) - min(q[k] for q in rr)
                    h = r.espessura - (self.p("grelha_trelicada_reducao_transversal_borda")
                                       if nv.get("nervura_shaft_rebaixada") else 0.0)       # D-2546: a altura das transversais
                    return self.secao(b, h), fj, 1.0
            ao_longo = m[1] if direcao == "x" else m[0]
            bt = self.transversal_de_borda(direcao, ao_longo)
            if bt is None:
                bt = self.travamento(direcao, ao_longo, m)   # VI.10b9 (D-1280): retângulo b × (h − redução), como a S.5d5
            tb = nv.get("transversal_bloco")
            if direcao != dv and tb is not None and abs((self.travamento(direcao, ao_longo, m) or 0.0)
                                                        - tb.bw_inferior) < 0.005:
                # CT.3 (D-2541): a nervura entre blocos com calha é a T com a mesa do passo deles (.GRE do TQS V26)
                return self.secao_nervura(tb, tb.largura_mesa), 1.0 / self.p(nv["divisor"]), 1.0
            if direcao != dv and bt is not None:          # S.5d5: transversal de borda na sobra (D-1058)
                h = r.espessura - (0.0 if nv.get("pontas_uni") else self.p("grelha_trelicada_reducao_transversal_borda"))
                return self.secao(bt, h), 1.0 / self.p(nv["divisor"]), 1.0
            if direcao == dv:
                bm = next((b for c0, b in nv.get("mac", {}).items()
                           if abs(c0 - (m[1] if dv == "x" else m[0])) < 1e-6), None)
                if bm is not None:                        # VI.3d (D-1413): maciço do buraco, retângulo b × h
                    return self.secao(bm, r.espessura), 1.0 / self.p(nv["divisor"]), 1.0
                bm = next((b for c0, (b, _e) in nv.get("partes", {}).items()
                           if abs(c0 - (m[1] if dv == "x" else m[0])) < 1e-6), None)
                if bm is not None:                        # D-2631: as duas partes da vigota no furo, retângulos b × h
                    return self.secao(bm, r.espessura), 1.0 / self.p(nv["divisor"]), 1.0
                b = self.faixa_de_borda(direcao, m[1] if dv == "x" else m[0])
                if b is not None:                         # S.5d4: faixa maciça de borda, retângulo b × h
                    return self.secao(b, r.espessura), 1.0 / self.p(nv["divisor"]), 1.0
                if nv.get("faixas_borda", {}).get(dv):     # S.5d4: com a faixa de borda, a vigota não leva a sobra
                    largura = min(largura, nv["intereixo"][dv])     # (T com a mesa do intereixo, como o .GRE do TQS)
                bj = self.justaposta(dv, m[1] if dv == "x" else m[0])
                if bj is not None:                        # D-1395: vigota justaposta, seção própria (como o .GRE do TQS)
                    return self.secao_justaposta(*bj, r.espessura), 1.0 / self.p(nv["divisor"]), 1.0
                e = nv["intereixo"][dv]
                if nv.get("fileiras") and self.p("grelha_trelicada_borda_estreita_tqs") >= 0.5 and (
                        largura > e or not self._mesa_cortada_por_furo(r, m, dv, e)):
                    largura = e                            # D-2947: com blocos, a mesa é o intereixo (.GRE do TQS)
                return self.secao_nervura(nv["secoes"][dv], largura), 1.0 / self.p(nv["divisor"]), 1.0
            return self.secao(largura, nv["capa"]), fj, 1.0
        b = self.faixa_de_borda(direcao, m[1] if direcao == "x" else m[0])
        if b is not None:                                 # S.5d5 (D-1058): faixa maciça de borda da nervurada
            return self.secao(b, r.espessura), 1.0 / self.p("grelha_divisor_torcao_nervuras"), 1.0
        s = nv["secoes"][direcao]
        folga = s.bw_inferior / 2 + 0.005                 # logo depois da face da nervura, embaixo
        perp = (1.0, 0.0) if direcao == "y" else (0.0, 1.0)
        indice = _indice_das_bases(nv["bases"])

        def ao_lado_de_vazio(q):
            # PG.30 (11/12/2026): só as bases da célula do ponto (antes, todas as da laje para cada ponto); «algum
            # vazio contém um dos dois pontos», a mesma resposta
            for px, py in ((q[0] + k * folga * perp[0], q[1] + k * folga * perp[1]) for k in (-1, 1)):
                for x0, x1, y0, y1 in indice.candidatas(px, py):
                    if x0 < px < x1 and y0 < py < y1:
                        return True
            return False
        nervura = ao_lado_de_vazio(m)
        if not nervura and self.p("grelha_nervurada_celulas_tqs") >= 0.5 and nv.get("largas") is not None:
            # D-1941: com as células sem fôrma na malha (linhas dos centros), a nervura segue com a T em toda a laje,
            # também no maciço, na faixa larga e até a face (seção 25 do .GRE do TQS V26 em todo o 06-TIPO da OBRA-8)
            nervura = True
        if not nervura and self.p("grelha_nervura_ate_a_face") >= 0.5:
            # D-1087 (06/12/2026, A2 do CT-D4): no .GRE do Piso 2 do EST-CT-D4-P2 (TQS V26) a nervura que atravessa a
            # faixa maciça de borda até a face da viga ou do pilar tem a seção T da nervura (seção 5, I = 5,954E-4),
            # não o retângulo maciço: o trecho da nervura dentro da faixa de borda da outra direção continua nervura
            outra = "x" if direcao == "y" else "y"
            ao_longo = m[1] if direcao == "y" else m[0]
            passo = nv["intereixo"].get(outra, 0.0) / 2
            for c0, w in nv.get("faixas_borda", {}).get(outra, {}).items():
                if c0 - w / 2 - pg.TOL <= ao_longo <= c0 + w / 2 + pg.TOL or abs(ao_longo - c0) <= w + pg.TOL:
                    alem = [c0 + k * (w / 2 + passo) for k in (-1, 1)]
                    pontos = [(m[0], a) if direcao == "y" else (a, m[1]) for a in alem]
                    if any(ao_lado_de_vazio(q) for q in pontos):
                        nervura = True
                        break
        if not nervura:
            return self.secao(largura, r.espessura), fj, 1.0
        if largura < s.largura_mesa and self.p("grelha_nervura_mesa_minima_intereixo") >= 0.5:
            # D-2415 (21/12/2026, FOR0003M.GRE do TQS V25 do modelo de geometria, Piso 1): a barra NO EIXO de uma
            # nervura com largura tributária menor que o intereixo (linha da face de pilar ou de outra peça ao lado)
            # segue com a T do intereixo inteira, como as 1162 barras da seção 7 do .GRE; a mesa mais larga junto da
            # faixa de borda (D-2358, L9) fica, e a linha fora do eixo das nervuras segue escalada
            e, o = nv["intereixo"].get(direcao, 0.0), nv["origem"].get(direcao, 0.0)
            c = m[1] if direcao == "x" else m[0]
            if e > 0.0 and abs((c - o) / e - round((c - o) / e)) < 1e-6 and not self._ao_longo_de_viga(m, direcao):
                largura = s.largura_mesa
        elif largura > s.largura_mesa + 1e-6 and self.p("grelha_nervura_mesa_maxima_intereixo") >= 0.5:
            # D-2418 (21/12/2026, .GRE do TQS V25: Piso 1 do modelo de geometria, FOR0003M, e Piso 2 da obra-padrão,
            # FOR0004M, L9): a barra NO EIXO de uma nervura com largura tributária MAIOR que o intereixo (junto da faixa
            # maciça de borda ou de um pilar sem linha entre os dois) também é a T do intereixo, como todas as barras de
            # nervura dos dois .GRE (seções 7 e 24, mesa 0,61); a sobra da largura não entra na rigidez
            e, o = nv["intereixo"].get(direcao, 0.0), nv["origem"].get(direcao, 0.0)
            c = m[1] if direcao == "x" else m[0]
            if e > 0.0 and abs((c - o) / e - round((c - o) / e)) < 1e-6 and not self._ao_longo_de_viga(m, direcao):
                largura = s.largura_mesa
        return self.secao_nervura(s, largura), 1.0 / self.p("grelha_divisor_torcao_nervuras"), 1.0

    def _mesa_cortada_por_furo(self, r, m, direcao: str, e: float) -> bool:
        """D-2947: um furo da laje entra na mesa (± e/2) da vigota no meio `m` da barra; ali o TQS põe menos que a T inteira
        (EST-OP-TRE-SHAFT, FOR0003M.GRE, L2 junto do shaft) e a largura tributária fica."""
        k = 1 if direcao == "x" else 0
        for f in [*(r.furos or ()), *self._aberturas.get(self._laje_atual.id, ())]:
            if len(f) >= 3 and any(pg.ponto_no_poligono(tuple(m[j] + (i * e / 16 if j == k else 0.0) for j in (0, 1)), f)
                                   != pg.FORA for i in range(-8, 9)):
                return True
        return False

    def _ao_longo_de_viga(self, m, direcao: str) -> bool:
        """D-2415: o ponto `m` dentro da faixa de uma viga paralela à barra (a linha da laje que corre por dentro da
        viga, junto da face, não é nervura)."""
        k = 0 if direcao == "x" else 1
        for _v, _r, eixo, fx in self.faixas:
            trechos = [(a, b) for a, b in zip(eixo, eixo[1:]) if math.dist(a, b) > pg.TOL]
            for (a, b), poli in zip(trechos, fx):
                comp = math.dist(a, b)
                if abs(b[k] - a[k]) / comp > 0.99 and pg.ponto_no_poligono(m, poli) != pg.FORA:
                    return True
        return False

    def justaposta(self, dv: str, c: float) -> tuple[float, int] | None:
        """D-1395 e D-2632: (largura da alma em m, quantidade n) das vigotas que dividem o vão maciço entre blocos em que cai
        a linha transversal `c`; None na vigota corrente. Vão de uma vigota só, mais largo que a nervura do bloco e com
        LARGURA_RETANGULO ou mais, também é seção própria (o TQS o faz retangular)."""
        from estructo.lajes import trelicada as tl
        nv = self._nerv
        for a, b in nv.get("vaos", {}).get(dv) or ():
            if a < c < b:
                n = tl.barras_do_macico(b - a, nv["largura_vigota"])
                bw = (b - a) / n
                if n == 1 and bw < nv["intereixo"][dv] - nv["bloco"] - 5e-3:
                    return bw, n          # D-2948: vão mais estreito que a nervura do bloco: retângulo do vão
                if n == 1 and (bw < LARGURA_RETANGULO - 1e-6 or bw < nv["intereixo"][dv] - nv["bloco"] + 5e-3):
                    return None
                return bw, n
        return None

    def secao_justaposta(self, bw: float, n: int, h: float) -> str:
        """D-1395 e D-2632: a barra da vigota justaposta, na altura toda, com alma `bw` = vão entre os blocos ÷ as `n`
        vigotas. Como o .GRE do TQS V26: com menos de 12 cm é a T de mesa (vão + largura do bloco) ÷ n e a capa (obras
        reais, bloco de 40: (35 + 40)/3 = 25 cm, I = 1,063E-4 m⁴ com h = 20; EST-OP-LAJES-JUS2, bloco de 33: 22,67 cm);
        com 12 cm ou mais, o retângulo bw × h, sem mesa (aqui, mesa = bw). D-2948: também o vão de uma vigota só mais
        estreito que a nervura do bloco (OBRA-10 limpa, FOR0006M.GRE, L205: vão de 6 cm, seção 0,06 × 0,16). D-3373: quatro de 12 cm exatos, T."""
        capa = self._nerv["capa"]
        em_t = n > 1 and bw < LARGURA_RETANGULO + (1e-6 if n >= N_NO_LIMITE_EM_T else -1e-6)          # D-3373
        bf = (n * bw + self._nerv["bloco"]) / n if em_t else bw
        ident = ct.id_curto("S", "T_justaposta", ct.arred(bw), ct.arred(h), ct.arred(capa), ct.arred(bf))
        if ident not in self.secoes:
            hw = h - capa
            a1, a2 = bw * hw, bf * capa
            area = a1 + a2
            y = (a1 * hw / 2 + a2 * (hw + capa / 2)) / area
            iy = (bw * hw ** 3 / 12 + a1 * (hw / 2 - y) ** 2 + bf * capa ** 3 / 12 + a2 * (hw + capa / 2 - y) ** 2)
            j = sec.j_retangulo(bw, hw) + sec.j_retangulo(bf, capa) if bf > bw else sec.j_retangulo(bw, h)
            iz = (hw * bw ** 3 + capa * bf ** 3) / 12
            dims = (("bw", bw), ("h", h), ("capa", capa), ("mesa", bf))
            self.secoes[ident] = ct.SecaoAnalitica(ident, "T_justaposta", area, iy, iz, 0.0, 0.0, j, True,
                                                   tuple((n, ct.arred(x)) for n, x in dims))
        return ident

    def _inercia_de_tabela(self, s) -> float:
        """D-3894: a inércia da seção `s` quando veio do cadastro da fôrma (não é a das medidas), 0 na geométrica."""
        from estructo.modelo import formas_nervura as fn
        capa = self._nerv["capa"]
        if not capa > 0.0:                                 # painel pré-moldado sem capa (D-4109): a seção é a dele
            return s.inercia
        medidas = fn.FormaNervura("", "", "unidirecional", s.altura_total - capa, s.largura_mesa, s.largura_mesa - s.bw_inferior,
                                  s.largura_mesa - s.bw_superior)
        geometrica = fn.secao_da_nervura(medidas, "x", capa)
        return s.inercia if abs(s.inercia - geometrica.inercia) > 1e-9 * geometrica.inercia else 0.0

    def secao_nervura(self, s, largura) -> str:
        """Seção T da nervura (`formas_nervura.secao_da_nervura`: trapézio mais a capa do intereixo) para a largura
        tributária: área e inércia à flexão × largura / intereixo. Torção pela soma dos retângulos (alma de largura
        média e capa; Roark, tabela 10.7, caso 26, como `secoes.viga_com_mesas`), aproximada; inércia lateral pelos
        mesmos retângulos (não entra na grelha)."""
        f = largura / s.largura_mesa
        capa = self._nerv["capa"]
        hn = s.altura_total - capa
        # VI.11e3e4 (D-2550): na nervurada unidirecional o .GRE do TQS V26 dá à nervura o retângulo bw × h, sem a mesa
        # (seção 4 do FOR0003M: b 0,12, h 0,30, bf 0, torção ÷ 100); as medidas da T ficam, para as cargas e a flecha
        retangulo = bool(self._nerv.get("pontas_uni"))
        if retangulo:
            largura = s.largura_mesa          # todas as nervuras iguais no .GRE, também a encostada na viga
        ident = ct.id_da_nervura(largura, s.bw_inferior, s.bw_superior, s.altura_total, capa, s.largura_mesa, retangulo,
                                   0.0 if retangulo else self._inercia_de_tabela(s))
        if ident not in self.secoes and retangulo:
            bw, h = s.bw_medio, s.altura_total
            dims = (("largura", largura), ("bw_inferior", s.bw_inferior), ("bw_superior", s.bw_superior),
                    ("h", h), ("capa", capa), ("intereixo", s.largura_mesa))
            self.secoes[ident] = ct.SecaoAnalitica(ident, "T_nervura", bw * h, bw * h ** 3 / 12, h * bw ** 3 / 12, 0.0, 0.0,
                                                   sec.j_retangulo(bw, h), True, tuple((n, ct.arred(x)) for n, x in dims))
        if ident not in self.secoes:
            j = (sec.j_retangulo(s.bw_medio, hn) + sec.j_retangulo(s.largura_mesa, capa)) * f
            iz = (hn * s.bw_medio ** 3 + capa * s.largura_mesa ** 3) / 12 * f
            dims = (("largura", largura), ("bw_inferior", s.bw_inferior), ("bw_superior", s.bw_superior),
                    ("h", s.altura_total), ("capa", capa), ("intereixo", s.largura_mesa))
            self.secoes[ident] = ct.SecaoAnalitica(ident, "T_nervura", s.area * f, s.inercia * f, iz, 0.0, 0.0, j, True,
                                                   tuple((n, ct.arred(x)) for n, x in dims))
        return ident

    def dentro_do_pilar(self, laje, r, no_face, direcao, largura, fj, atravessa: bool = False, secao=None,
                        fj_barra=None) -> None:
        """K.3d2 (D-94), G11 desligado: a barra de laje que chega à face do pilar continua até um nó comum no centroide,
        apoio simples em Z (como o G7 desligado das vigas). O trecho da face ao centroide é elo rígido (G14) ou, sem
        ele, barra de laje com a flexão dividida pelo divisor de plastificação (G13) ou integral."""
        pilar, c = self._face_pilar[no_face]
        if no_face in self._faces_da_malha and self.p("grelha_barras_rigidas_pilar") >= 0.5:
            # D-2125: a linha que atravessa o pilar entra na malha de dentro dele (`malha_dentro_dos_pilares`)
            self._malha_pilar.setdefault(pilar.id, []).append(
                (no_face, laje, r, direcao, largura, fj, secao or self.secao(largura, r.espessura),
                 fj if fj_barra is None else fj_barra))
            return
        if self._linha_cruza_viga_no_pilar(laje, r, no_face, pilar, c, direcao, largura, fj):
            return
        q, u = self.nos[no_face]["xyz"][:2], (1.0, 0.0) if direcao == "x" else (0.0, 1.0)
        d_c = abs((c[0] - q[0]) * u[1] - (c[1] - q[1]) * u[0])
        if self.p("grelha_barras_rigidas_pilar") >= 0.5 and any(
                abs((p[0] - q[0]) * u[1] - (p[1] - q[1]) * u[0]) < d_c - 1e-6 for p, _no in self._apoios_de_viga_no_pilar(pilar)):
            self._ligar_face_da_malha(no_face, q, u, pilar, poli_do(self.pilares, pilar), c, (), laje, direcao,
                                      f"malha_{direcao}_pilar" + ("_atravessa" if atravessa else ""))      # D-3890
            return
        origem_apoio = ct.OrigemAnalitica(pilar.id, pilar.revisao, "apoio", None, self.k, 1, "apoio_laje_grelha")
        centro = self.no(c[0], c[1], origem_apoio, apoio=f"pilar|{pilar.id}")
        if ct.id_curto("V", centro) not in self.vinculos:       # o G7 desligado das vigas pode já ter posto o apoio
            molas = self.modo_apoio(pilar)[2]
            conforme = self.leitura.get(pilar.id, pilar).vinculo in ("Conforme critérios", "Elástico independente")
            regra = self.mola_g11_desligado(pilar, poli_do(self.pilares, pilar)) if conforme else None
            self.vinculo(centro, origem_apoio, regra, molas)
        if (no_face, centro) in self._trechos_no_pilar:          # duas linhas no mesmo ponto (canto): um trecho só
            return
        self._trechos_no_pilar.add((no_face, centro))
        if self.p("grelha_barras_rigidas_pilar") >= 0.5:
            # D-1976: a vigota que atravessa o pilar marca o elo (no Modelo VI ele vai ao nó da viga além da P1)
            origem = (ct.OrigemAnalitica(laje.id, laje.revisao, "trecho_rigido", None, self.k, 1,
                                         f"malha_{direcao}_pilar" + ("_atravessa" if atravessa else "")),)
            ident = ct.id_curto("B", "elo_rigido", no_face, centro)
            self.barras.append(ct.BarraAnalitica(ident, "elo_rigido", no_face, centro, (0.0, 0.0, 1.0), "", "",
                                                 self.p("P17_formulacao"), LIVRE, LIVRE, None, None, None, None,
                                                 (), "", origem))
            return
        fi = 1.0 / self.p("grelha_divisor_plastificacao") if self.p("grelha_plastifica_lajes_pilar") >= 0.5 else 1.0
        origem = ct.OrigemAnalitica(laje.id, laje.revisao, "barra", None, self.k, 1, f"malha_{direcao}_pilar")
        self.barra("grelha_laje", no_face, centro, self.secao(largura, r.espessura), self.material, [origem], fj,
                   largura=largura, fi=fi)

    def _linha_cruza_viga_no_pilar(self, laje, r, no_face, pilar, c, direcao, largura, fj) -> bool:
        """D-2124 (VI.10b3h7, medida no FOR0006M.GRE do TQS V26 da OBRA-8, 04-TIPO_02): a linha da malha que atravessa
        o pilar (D-1931/D-2122) e, lá dentro, cruza o trecho flexível de uma viga que entra nele (D-2031) segue como
        barra de laje da face até um nó dessa viga, e a face vai por barra rígida ao apoio mais perto da LINHA: o da viga
        ou o do centroide (empate: o centroide). No P13 35 × 150 a linha y = 47,654 (célula maciça) entra pelas faces
        x = 30,848 e 31,198 (nós 2027 e 2128), cruza a V333 no nó 2073, 5 mm além do apoio dela (nó 2074, y = 47,649),
        e as faces vão por RIGID (1205, 1206) a esse apoio, não ao centroide (y = 47,079): a laje empurra a ponta da
        viga para cima (+89 kN no FCZLL da V333 no .POR) e a reação da viga no P13 cai. False sem essa viga (a regra de
        antes, `dentro_do_pilar`) ou com o critério `grelha_laje_cruza_viga_no_pilar` desligado."""
        if self.p("grelha_laje_cruza_viga_no_pilar") < 0.5:
            return False
        q = self.nos[no_face]["xyz"][:2]
        u = (1.0, 0.0) if direcao == "x" else (0.0, 1.0)
        poli = poli_do(self.pilares, pilar)
        melhor = None
        for v, eixo, borda, s_ap, no_ap in getattr(self, "_vigas_pela_face", {}).get(pilar.id, ()):
            a, b = _ponto_em(eixo, borda), _ponto_em(eixo, s_ap)
            t = _corte_reta(q, u, a, b)
            if t is None:
                continue
            x = (q[0] + t * u[0], q[1] + t * u[1])
            if pg.ponto_no_poligono(x, poli) == pg.FORA or math.dist(x, b) <= 1e-3:
                continue                      # fora do pilar ou no próprio apoio
            if pg.distancia_ponto_segmento(x, a, b) > 1e-6:
                continue
            if melhor is None or abs(t) < abs(melhor[0]):
                melhor = (t, v, eixo, x, b, no_ap, borda, s_ap)
        if melhor is None:
            return False
        t, v, eixo, x, p_ap, no_ap, borda, s_ap = melhor
        # nó da viga no cruzamento: estação da viga (o nó é o mesmo que `barras_das_vigas` cria nesse ponto)
        s_x = borda + (s_ap - borda) * math.dist(x, _ponto_em(eixo, borda)) / max(abs(s_ap - borda), pg.TOL)
        self.estacoes[v.id].append((s_x, "laje", False))
        no_x = self.no(x[0], x[1], ct.OrigemAnalitica(v.id, v.revisao, "no", None, self.k, 1, "viga"), self._nos_da(v.id, x))
        origem = ct.OrigemAnalitica(laje.id, laje.revisao, "barra", None, self.k, 1, f"malha_{direcao}_pilar")
        if no_x != no_face:
            self.barra("grelha_laje", no_face, no_x, self.secao(largura, r.espessura), self.material, [origem], fj,
                       largura=largura)
        # a face vai ao apoio mais perto da linha (distância perpendicular), com empate no centroide
        d_ap = abs((p_ap[0] - q[0]) * u[1] - (p_ap[1] - q[1]) * u[0])
        d_c = abs((c[0] - q[0]) * u[1] - (c[1] - q[1]) * u[0])
        if d_ap < d_c - 1e-6:
            alvo = no_ap
        else:
            origem_apoio = ct.OrigemAnalitica(pilar.id, pilar.revisao, "apoio", None, self.k, 1, "apoio_laje_grelha")
            alvo = self.no(c[0], c[1], origem_apoio, apoio=f"pilar|{pilar.id}")
            if ct.id_curto("V", alvo) not in self.vinculos:
                molas = self.modo_apoio(pilar)[2]
                conforme = self.leitura.get(pilar.id, pilar).vinculo in ("Conforme critérios", "Elástico independente")
                regra = self.mola_g11_desligado(pilar, poli) if conforme else None
                self.vinculo(alvo, origem_apoio, regra, molas)
        if (no_face, alvo) not in self._trechos_no_pilar:
            self._trechos_no_pilar.add((no_face, alvo))
            o = (ct.OrigemAnalitica(laje.id, laje.revisao, "trecho_rigido", None, self.k, 1, f"malha_{direcao}_pilar"),)
            self.barras.append(ct.BarraAnalitica(ct.id_curto("B", "elo_rigido", no_face, alvo), "elo_rigido", no_face,
                                                 alvo, (0.0, 0.0, 1.0), "", "", self.p("P17_formulacao"), LIVRE, LIVRE,
                                                 None, None, None, None, (), "", o))
        return True

    def _malha_no_pilar(self) -> bool:
        """D-2125: critério `grelha_malha_dentro_do_pilar` ligado e trechos rígidos no pilar (G14)."""
        return self.p("grelha_malha_dentro_do_pilar") >= 0.5 and self.p("grelha_barras_rigidas_pilar") >= 0.5

    def malha_dentro_dos_pilares(self) -> None:
        """D-2125 (VI.10b3h8, hipótese medida no FOR0006M.GRE do TQS V26 da OBRA-8, 04-TIPO_02): a malha da laje
        CONTINUA dentro do pilar. Nos 20 pilares da planta, toda linha que chega ao pilar por um lado só acaba na face
        com o G11 (RIGID até a mola, como o nó 1971 do P13); toda linha que ATRAVESSA o pilar (laje dos dois lados,
        também na nervurada: nervuras de 0,14, centros das células maciças e nervuras largas) segue dentro dele como
        barra da própria seção, de face a face, com nó em cada cruzamento com as linhas da outra direção e com o trecho
        flexível das vigas que entram pela face (D-2123), e cada face vai por RIGID ao apoio mais perto da linha: o
        centroide ou, com a D-2124, o apoio da viga. P13 35 × 150: as linhas y = 46,739, 47,349 (nervuras) e a
        x = 30,931 (nervura larga, b 1,36) cruzam-se nos nós 1933, 1978 e 2025 e as faces vão ao centroide 1932
        («EEREEE»); a y = 47,654 passa pelo 2025, cruza a V333 no 2073 e as faces vão ao apoio da viga (2074). P16
        25 × 100 (sem viga dentro): três linhas em x e a x = 25,745 (b 0,75) cruzando-se, oito faces no centroide 1534.
        Com todas as faces no mesmo apoio as barras de dentro não trabalham; o que muda é o caminho da laje à viga que
        entra no pilar e o apoio da linha no centroide (antes, o G11 em cada face na nervurada, D-186 do Mod-Padrão
        V22). Critério `grelha_malha_dentro_do_pilar` (padrão 0)."""
        for pid, regs in self._malha_pilar.items():
            pilar, poli, c = next(x for x in self.pilares if x[0].id == pid)
            vigas = getattr(self, "_vigas_pela_face", {}).get(pid, ()) \
                if self.p("grelha_laje_cruza_viga_no_pilar") >= 0.5 else ()
            segs: dict = {}
            faces = [(self.nos[reg[0]]["xyz"][:2], reg[3], reg[1].id) for reg in regs]
            for no_face, laje, r, direcao, largura, fj, secao, fj_barra in regs:
                q = self.nos[no_face]["xyz"][:2]
                u = (1.0, 0.0) if direcao == "x" else (0.0, 1.0)
                corda = self._corda_no_pilar(q, u, poli)
                p_b = None if corda is None else (q[0] + corda * u[0], q[1] + corda * u[1])
                if p_b is None or not any(d2 == direcao and l2 == laje.id and math.dist(q2, p_b) <= 1e-3 for q2, d2, l2 in faces):
                    # a mesma linha não sai do outro lado (célula com fôrma, viga, borda): G11 na face, como o nó
                    # 1971 do P13 (linha y = 46,434 só do lado direito)
                    # D-3171: do outro lado é a linha de OUTRA laje (P13 do Rooftop da OBRA-8, L603 e L602): cada uma acaba no seu G11
                    self._g11_na_face(laje, no_face, q, u, pilar, poli)
                    continue
                a, b = sorted((q, p_b))
                chave = (direcao, ct.arred(a[0]), ct.arred(a[1]), ct.arred(b[0]), ct.arred(b[1]))
                if chave not in segs:
                    segs[chave] = (a, b, u, laje, r, direcao, largura, secao, fj_barra)
            linhas = list(segs.values())
            for a, b, u, laje, r, direcao, largura, secao, fj_barra in linhas:
                L = math.dist(a, b)
                origem_no = ct.OrigemAnalitica(laje.id, laje.revisao, "no", None, self.k, 1, "laje")
                pontos = [(0.0, self.no(a[0], a[1], origem_no)), (L, self.no(b[0], b[1], origem_no))]
                for a2, b2, u2, *_resto in linhas:            # cruzamentos com as linhas da outra direção
                    if u2 == u:
                        continue
                    t = _corte_reta(a, u, a2, b2)
                    if t is not None and pg.TOL < t < L - pg.TOL:
                        x = (a[0] + t * u[0], a[1] + t * u[1])
                        pontos.append((t, self.no(x[0], x[1], origem_no)))
                for v, eixo, borda, s_ap, no_ap in vigas:      # cruzamentos com a viga que entra pela face
                    pa, pb = _ponto_em(eixo, borda), _ponto_em(eixo, s_ap)
                    t = _corte_reta(a, u, pa, pb)
                    if t is None or not pg.TOL < t < L - pg.TOL:
                        continue
                    x = (a[0] + t * u[0], a[1] + t * u[1])
                    if math.dist(x, pb) <= 1e-3:
                        pontos.append((t, no_ap))
                        continue
                    s_x = borda + (s_ap - borda) * math.dist(x, pa) / max(abs(s_ap - borda), pg.TOL)
                    if abs(s_x - s_ap) > JUNTO_DO_APOIO:   # D-3016: a zona da viga que acaba no pilar encolhe até o apoio
                        self.zonas[v.id] = [(s_ap, s_ap, s_, n_) if n_ == no_ap and z0 - pg.TOL <= s_ap <= z1 + pg.TOL else (z0, z1, s_, n_)
                                            for z0, z1, s_, n_ in self.zonas[v.id]]
                    if self.zona(v.id, s_x) is not None:
                        pontos.append((t, no_ap))      # dentro da zona do apoio: o nó dele (TQS: 5 a 8 mm do apoio)
                        continue
                    self.estacoes[v.id].append((s_x, "laje", False))
                    pontos.append((t, self.no(x[0], x[1], ct.OrigemAnalitica(v.id, v.revisao, "no", None, self.k, 1,
                                                                            "viga"), self._nos_da(v.id, x))))
                for v, _r, eixo in self.vigas if pid in self._cruza_passante else ():      # D-4287: a viga que passa pelo pilar
                    if not self._entra_e_sai(eixo, poli):
                        continue
                    s_a = 0.0
                    for pa, pb in zip(eixo, eixo[1:]):
                        t = _corte_reta(a, u, pa, pb)
                        s_0, s_a = s_a, s_a + math.dist(pa, pb)
                        if t is None or not pg.TOL < t < L - pg.TOL:
                            continue
                        x = (a[0] + t * u[0], a[1] + t * u[1])
                        if pg.distancia_ponto_segmento(x, pa, pb) > 1e-6:
                            continue
                        s_x = s_0 + math.dist(pa, x)
                        z = next((z for z in self.zonas[v.id] if z[0] - pg.TOL <= s_x <= z[1] + pg.TOL), None)
                        if z is not None and abs(s_x - z[2]) <= JUNTO_DO_APOIO:
                            pontos.append((t, z[3]))
                            break
                        if z is not None:                  # como na D-3016, a zona do apoio encolhe até ele
                            self.zonas[v.id] = [(z[2], z[2], *z[2:]) if y is z else y for y in self.zonas[v.id]]
                        self.estacoes[v.id].append((s_x, "laje", False))
                        pontos.append((t, self.no(x[0], x[1], ct.OrigemAnalitica(v.id, v.revisao, "no", None, self.k, 1, "viga"),
                                                  self._nos_da(v.id, x))))
                        break
                pontos.sort(key=lambda tp: tp[0])
                origem = ct.OrigemAnalitica(laje.id, laje.revisao, "barra", None, self.k, 1, f"malha_{direcao}_pilar")
                for (_t0, n0), (_t1, n1) in zip(pontos, pontos[1:]):
                    self.barra("grelha_laje", n0, n1, secao, self.material, [origem], fj_barra, largura=largura)
                for no in (pontos[0][1], pontos[-1][1]):
                    self._ligar_face_da_malha(no, self.nos[no]["xyz"][:2], u, pilar, poli, c, vigas, laje, direcao)

    def _g11_na_face(self, laje, no_face, q, u, pilar, poli) -> None:
        """D-2125: a linha guardada para a malha do pilar que não sai do outro lado volta ao apoio de antes na face: o
        nó G7 da viga junto da linha (D-1940) ou o G11 (mola no próprio nó da face, como `apoio_no_pilar`)."""
        self._face_pilar.pop(no_face, None)
        g7 = self.g7_junto_da_linha(pilar, q, u, self.espessura_da_laje(laje))
        if g7 is not None and g7 != no_face:
            o = (ct.OrigemAnalitica(laje.id, laje.revisao, "trecho_rigido", None, self.k, 1, "laje_no_g7_da_viga"),)
            self.barras.append(ct.BarraAnalitica(ct.id_curto("B", "elo_rigido", no_face, g7), "elo_rigido", no_face,
                                                 g7, (0.0, 0.0, 1.0), "", "", self.p("P17_formulacao"), LIVRE, LIVRE,
                                                 None, None, None, None, (), "", o))
            return
        origem = ct.OrigemAnalitica(pilar.id, pilar.revisao, "apoio", None, self.k, 1, "apoio_laje_grelha")
        self._g11_pilar[no_face] = (pilar, poli)
        if not self.mola_calculada(pilar):
            self.vinculo(no_face, origem, None)
            return
        g_rot, g_z = self.p("G11_divisores")
        self.vinculo(no_face, origem, ct.MolaLigacao(
            f"G11: apoio elástico independente da barra de laje no pilar (divisores {g_rot:g} na rotação e "
            f"{g_z:g} em Z; rigidez com o material, G04, que troca a restrição em Z pela mola)", 1.0, g_rot,
            redmol_z=g_z))

    def _ligar_face_da_malha(self, no_face, q, u, pilar, poli, c, vigas, laje, direcao, motivo=None) -> None:
        """D-2125/D-2124: a face da linha vai por barra rígida ao apoio mais perto da LINHA (distância perpendicular):
        o apoio da viga que entra pela face ou o centroide (empate: o centroide)."""
        alvo, d_alvo = None, abs((c[0] - q[0]) * u[1] - (c[1] - q[1]) * u[0])
        apoios = [(_ponto_em(eixo, s_ap), no_ap) for _v, eixo, _borda, s_ap, no_ap in vigas]
        # D-3890: o apoio a menos de 1 mm da face fica de fora (barra rígida de décimos de milímetro estraga a solução)
        apoios += [x for x in self._apoios_de_viga_no_pilar(pilar) if math.dist(x[0], q) > 1e-3]
        for p_ap, no_ap in apoios:
            d_ap = abs((p_ap[0] - q[0]) * u[1] - (p_ap[1] - q[1]) * u[0])
            if d_ap < d_alvo - 1e-6:
                alvo, d_alvo = no_ap, d_ap
        if alvo is None:
            # VI.11c (D-2367): o apoio da viga NO centroide (viga de borda pelo eixo do pilar) é o próprio nó do
            # centroide, um apoio só, como o nó 376 do P3 no .GRE do Piso 1 do modelo de geometria especial (TQS V25);
            # antes, um nó novo no mesmo ponto com mola própria dividia a reação em dois apoios
            alvo = self._apoio_de_viga_no_ponto(pilar, c)
        if alvo is None:
            origem_apoio = ct.OrigemAnalitica(pilar.id, pilar.revisao, "apoio", None, self.k, 1, "apoio_laje_grelha")
            alvo = self.no(c[0], c[1], origem_apoio, apoio=f"pilar|{pilar.id}")
            if ct.id_curto("V", alvo) not in self.vinculos:
                molas = self.modo_apoio(pilar)[2]
                conforme = self.leitura.get(pilar.id, pilar).vinculo in ("Conforme critérios", "Elástico independente")
                regra = self.mola_g11_desligado(pilar, poli) if conforme else None
                self.vinculo(alvo, origem_apoio, regra, molas)
        if no_face == alvo or (no_face, alvo) in self._trechos_no_pilar:
            return
        self._trechos_no_pilar.add((no_face, alvo))
        o = (ct.OrigemAnalitica(laje.id, laje.revisao, "trecho_rigido", None, self.k, 1,
                                motivo or f"malha_{direcao}_pilar"),)
        self.barras.append(ct.BarraAnalitica(ct.id_curto("B", "elo_rigido", no_face, alvo), "elo_rigido", no_face,
                                             alvo, (0.0, 0.0, 1.0), "", "", self.p("P17_formulacao"), LIVRE, LIVRE,
                                             None, None, None, None, (), "", o))

    def _apoios_de_viga_no_pilar(self, pilar) -> list:
        """D-3890 (FOR0004M/FOR0005M/FOR0006M.GRE da OBRA-6 e plantas das OBRA-3, 9, 12 e 15, TQS V25/V26): a face da laje
        que vai por RIGID a um apoio do pilar vai ao mais perto da LINHA entre TODOS os apoios de viga dele e o centroide,
        também o da viga que a linha não cruza (P7 girado: a linha y = 1,121 vai ao nó 461, ponta da V105 a 7,6 cm dela, e
        não ao 466, da V112 no centro, a 19 cm). Devolve [(ponto, nó)] dos apoios de viga do `pilar`; vazia com o critério
        `grelha_face_no_apoio_mais_perto` desligado."""
        if self.p("grelha_face_no_apoio_mais_perto") < 0.5 or self.p("grelha_laje_cruza_viga_no_pilar") < 0.5:
            return []
        return [(p, no) for no, p, *_resto in getattr(self, "_g7_pilar", {}).get(pilar.id, ())]

    def _apoio_de_viga_no_ponto(self, pilar, c) -> str | None:
        """D-2367: o nó de apoio de viga (G7) do `pilar` que já está no ponto `c` (a menos de 1 mm), ou None."""
        for v in self.vinculos.values():
            q = self.nos.get(v.no, {}).get("xyz")
            if q is not None and math.hypot(q[0] - c[0], q[1] - c[1]) <= 1e-3 and \
                    any(o.elemento_id == pilar.id and o.motivo == "apoio_viga_grelha" for o in v.origem):
                return v.no
        return None

    def vigota(self, direcao) -> bool:
        """A linha da `direcao` é de vigota de laje treliçada (não a nervurada unidirecional, T.1b)."""
        nv = self._nerv
        return nv is not None and nv.get("trelicada") == direcao and nv.get("divisor") == "grelha_divisor_torcao_trelicadas"

    def painel_passa(self, direcao, c: float, t: float, viga) -> bool:
        """PRE.8d (D-3084): a linha `c` da laje alveolar tem um painel que passa direto por `t`, além da viga dos dois lados: não há
        articulação ali. O que só termina depois do eixo, ainda sobre a viga, continua articulado."""
        nv = self._nerv or {}
        if nv.get("trelicada") != direcao or not nv.get("paineis"):
            return False
        alem = next((max(b for _s, b, _h, _d in trechos_ao_longo(v)) for v in self.pav.vigas if v.id == viga), 0.0) + 0.05
        return any(a < c < b and i + alem < t < f - alem for a, b, i, f in nv["paineis"])

    def ponta_de_vigota(self, direcao, c=None) -> bool:
        """A linha tem a ponta plastificada da treliçada (S.5d3): vigota (ou, S.5d5, a transversal de borda na linha `c`),
        com `grelha_comprimento_plastificado_trelicada` maior que zero (0 = a regra geral do G12 e nenhuma ponta na face
        do pilar, como antes da S.5d3)."""
        if self.p("grelha_comprimento_plastificado_trelicada") <= 0.0 or (self._nerv or {}).get("pontas_uni"):
            return False                  # D-2550: na nervurada unidirecional o .GRE não tem ponta plastificada
        return self.vigota(direcao) or (c is not None and (self.transversal_de_borda(direcao, c) is not None or
                                                           self.travamento(direcao, c) is not None))

    def divisor_da_ponta(self, direcao, c: float | None = None) -> float:
        """Divisor da inércia à flexão da ponta plastificada da linha. S.5d3 (D-190, 30/11/2026): na treliçada, as barras
        na direção das vigotas (vigotas e faixa maciça de borda) têm nas duas pontas, sobre a viga e na face do pilar,
        o divisor especial da treliçada (NERVURA.DAT do TQS, 200) numa barra de 0,01 m, como no .GRE do TQS V26 (Piso 3
        do CT-D4): a vigota fica quase biapoiada. Nas outras, o divisor de plastificação (G12/G13). S.5d4 (D-1057): a
        faixa maciça de borda da treliçada (linha `c`) tem o divisor próprio (`grelha_divisor_plastificacao_borda_trelicada`)."""
        # VI.10b9 (D-1280): a nervura de travamento tem na ponta o divisor da vigota (I/200 no .GRE V22 das obras reais)
        if c is not None and self.ponta_de_vigota(direcao, c) and (self.faixa_de_borda(direcao, c) is not None or
                                                                  self.transversal_de_borda(direcao, c) is not None):
            return self.p("grelha_divisor_plastificacao_borda_trelicada")
        return self.p("grelha_divisor_plastificacao_trelicada") if self.ponta_de_vigota(direcao, c) else \
            self.p("grelha_divisor_plastificacao")

    def faixa_de_borda(self, direcao, c) -> float | None:
        """Largura da faixa maciça de borda (S.5d4/S.5d5) cuja linha da `direcao` está em `c`, ou None."""
        nv = self._nerv
        for c0, b in ((nv or {}).get("faixas_borda", {}).get(direcao, {})).items():
            if abs(c0 - c) < 1e-6:
                return b
        return None

    def faixa_da_trelicada(self, direcao, c) -> bool:
        """D-2339: a linha `c` da treliçada é faixa (de borda, transversal de borda ou de travamento), não vigota. Só na
        treliçada: na nervurada a faixa de borda guarda o nó com a linha da face do pilar (EST-CT-D4-P2, Piso 2, x = 4,90
        da face do P2 à faixa y = 0,1675, 1,75 cm, D-1085)."""
        if (self._nerv or {}).get("pontas_uni"):
            # D-2550: a faixa da nervurada unidirecional guarda o nó com a nervura junto da face do pilar (FOR0003M.GRE
            # do EST-OP-LAJES-UNI2, P6: x = 4,7625 × y = 4,865, 3,75 cm antes da face)
            return False
        return self._nerv is not None and self._nerv.get("trelicada") is not None and (self.faixa_de_borda(direcao, c) is not None or
                                           self.transversal_de_borda(direcao, c) is not None or
                                           self.travamento(direcao, c) is not None)

    def transversal_de_borda(self, direcao, c) -> float | None:
        """Largura da barra transversal de borda da treliçada (S.5d5) cuja linha está em `c`, ou None."""
        nv = self._nerv
        for c0, b in ((nv or {}).get("transversais_borda", {}).get(direcao, {})).items():
            if abs(c0 - c) < 1e-6:
                return b
        return None

    def travamento(self, direcao, c, meio=None) -> float | None:
        """Largura da nervura de travamento da treliçada (VI.10b9, D-1280) cuja linha está em `c`, ou None. Com o `meio` da
        barra, a do trecho em que ela está: a mesma linha pode ter trechos de larguras diferentes (o buraco de bloco e a
        faixa larga da borda, D-3136); fora de todos eles, a maior da linha."""
        for c0, b in ((self._nerv or {}).get("trav", {}).get(direcao, {})).items():
            if abs(c0 - c) < 1e-6:
                if meio is None:
                    return b
                t = meio[0] if direcao == "x" else meio[1]
                return max((b1 for lim, b1 in self._nerv["trav_lim"].get((direcao, c0), ())
                            if lim is None or lim[0] - pg.TOL <= t <= lim[1] + pg.TOL), default=b)
        return None

    def face_de_borda(self, regiao, d, alvo, lado, amostras, extrema: bool = False) -> float | None:
        """Coordenada (perpendicular às linhas da `d`) da face da laje antes (`lado` 0) ou depois (1) de `alvo`: o
        bordo do trecho que contém `alvo` na primeira perpendicular das `amostras` (coordenadas ao longo da `d`) em que
        ele existe; None se nenhuma o acha (furo ou pilar em todas).
        D-1087: a face de VIGA vem primeiro: a amostra cuja perpendicular para num pilar (o pilar de borda P3 dava
        0,15 em vez da face da V1 a 0,075 no Piso 2 do EST-CT-D4-P2) cede a vez a uma vizinha que acha a viga; sem viga
        em nenhuma, a primeira achada, como antes.
        `extrema` (D-2995): a face mais afastada do `alvo` entre as amostras, de viga ou do bordo livre. A viga interna
        que só passa por parte da laje não encurta a faixa (OBRA-8, L501: a viga em y = 38,364 fica dentro da faixa de
        37,674 a 38,879)."""
        _contorno, _obst = regiao
        vigas = [poli for _v, _r, _e, fx in self.faixas for poli in fx]
        primeira, faces = None, []
        for meio in amostras:
            p0, dd = ((meio, 0.0), (0.0, 1.0)) if d == "x" else ((0.0, meio), (1.0, 0.0))
            for t0, t1 in _intervalos(p0, dd, regiao):
                if t0 - pg.TOL <= alvo <= t1 + pg.TOL:
                    t = t0 if lado == 0 else t1
                    if primeira is None:
                        primeira = t
                    fora = t - 1e-4 if lado == 0 else t + 1e-4
                    q = (p0[0] + fora * dd[0], p0[1] + fora * dd[1])
                    if extrema:
                        faces.append(t)
                    elif any(pg.ponto_no_poligono(q, f) != pg.FORA for f in vigas):
                        return t
                    break
        if faces:
            return min(faces) if lado == 0 else max(faces)
        return primeira

    def faixas_de_borda(self, linhas, regiao) -> None:
        """Faixas maciças de borda da treliçada com os blocos (S.5d4, D-1057) e da nervurada bidirecional (S.5d5,
        D-1058), como no .GRE do TQS V26 (rodadas S.5d e S5d-borda da ponte). Entre a face (o bordo da região da laje
        na perpendicular pelo meio dos vazios ou, se ela cai num furo ou pilar, numa vizinha) e o primeiro vazio,
        linhas na direção das nervuras com o retângulo largura × espessura total; as linhas de nervura que caem nessa
        região saem.
        - Treliçada: faixas iguais, tantas quantas as vigotas de 13 cm que o TQS põe num vão maciço da mesma largura
          (`trelicada.barras_do_macico`, D-2632: uma até 0,205 e duas de 0,22 a 0,345); com f =
          `grelha_trelicada_largura_faixa_borda` > 0, n = ⌈w / (f · intereixo)⌉ (hipótese da D-1057). Sem a face, a
          vigota encostada da S.5 com aviso. Na sobra ao longo da vigota (entre a ponta das fileiras e a face), uma
          barra transversal no meio dela, largura = sobra, altura = espessura − `grelha_trelicada_reducao_transversal_borda`
          (D-1058, hipótese).
        - Nervurada: uma linha só, no meio da faixa, b = w (sondas de 0,25 a 0,8 intereixo: sempre uma). D-2995: a faixa
          mais larga que 4·bw + bw/2 vira várias barras (`_barras_da_faixa_larga`), sem nervuras dentro. A face e o primeiro vazio vêm do envelope dos vazios: em laje não retangular valem para a laje toda."""
        nv = self._nerv
        nv["faixas_borda"], nv["transversais_borda"] = {}, {}
        dv = nv.get("trelicada")
        uni = nv.get("pontas_uni")            # VI.11e3e4 (D-2550): nervurada unidirecional, só as faixas das pontas
        # D-2947 (VI.11f4b, FOR*M.GRE do TQS V26 em sete obras): na treliçada, a sobra até a viga com menos de meia nervura não
        # tem barra (1,0 a 4,3 cm com nervura de 9: sem barra; 4,5 a 17 cm: com barra), e a da largura da nervura é
        # uma vigota corrente, T com a mesa do intereixo (seis lajes com sobra de 9 cm), não o retângulo da sobra
        estreita = uni is None and dv is not None and self.p("grelha_trelicada_borda_estreita_tqs") >= 0.5
        nervura = nv["intereixo"][dv] - nv["bloco"] if estreita else 0.0                      # entre os contornos dos blocos
        minima = max(0.01, nervura / 2 - 5e-4)
        correntes = set()
        if uni is not None:
            grupos = []
        elif dv is not None:
            lo, hi, a0, a1 = nv["fileiras"]
            grupos = [(dv, lo, hi, a0, a1, self.p("grelha_trelicada_largura_faixa_borda") * nv["intereixo"][dv])]
        else:
            grupos = []
            # VI.11z9 (D-2333): a faixa vai da face ao vazio na largura média (o .GRE do TQS V26, obra-padrão Piso 2,
            # L9: fôrma 61 com vazio 48,45 embaixo e 41,35 em cima, faixa 0,372 = 0,075 a 0,6715 − 0,449/2); com o
            # critério «não», o vazio na base (embaixo), como na S.5d5
            medio = self.p("grelha_nervurada_faixa_borda_vazio_medio") >= 0.5 and nv.get("bases_medias")
            for d, (i0, i1, j0, j1) in (("x", (2, 3, 0, 1)), ("y", (0, 1, 2, 3))):
                bs = nv["bases_medias"] if medio else nv["bases"]
                grupos.append((d, min(q[i0] for q in bs), max(q[i1] for q in bs), min(q[j0] for q in bs),
                               max(q[j1] for q in bs), math.inf))
        larga_tqs = dv is None and uni is None and self.p("grelha_nervurada_faixa_larga_tqs") >= 0.5
        extremos = nv["extremos"] = self._extremos_entre_vigas(regiao[0]) if larga_tqs else None
        for d, lo, hi, a0, a1, fx in grupos:
            amostras = [a0 + f * (a1 - a0) for f in (0.5, 0.25, 0.75, 0.1, 0.9)]
            faixas, sem_face, largas = {}, [], []
            for lado, alvo in ((0, lo), (1, hi)):
                face = self.face_de_borda(regiao, d, alvo, lado, amostras, extrema=larga_tqs)
                if extremos is not None:                                                                      # D-3895
                    k = (0 if d == "y" else 1) + 2 * lado
                    face = extremos[k] if face is None else (min if lado == 0 else max)(face, extremos[k])
                if face is None:
                    if dv is not None:
                        sem_face.append(alvo - nv["base"] / 2 if lado == 0 else alvo + nv["base"] / 2)
                    continue
                ponta = self._ponta_livre(d, lado, face) if dv is None else None                            # D-3014
                face = face if ponta is None else ponta
                a, b = (face, lo) if lado == 0 else (hi, face)
                w = b - a
                if w <= minima:                           # vazio encostado na face: sem faixa
                    continue
                if dv is None and larga_tqs:
                    # D-2995: a faixa larga (região maciça junto da viga, sem vazios) é cortada em barras de 4·bw a
                    # partir da face; o resto fica do lado do vazio, e com menos de bw/2 junta-se à última barra
                    linhas[d] = [c for c in linhas[d] if not (a - pg.TOL < c < b + pg.TOL)]
                    for c, larg in _barras_da_faixa_larga(w, nv["secoes"][d].bw_medio):
                        faixas[round(face + c if lado == 0 else face - c, 9)] = larg
                        if ponta is not None:             # D-3014
                            nv.setdefault("faixas_da_ponta_livre", set()).add((d, round(face + c if lado == 0 else face - c, 9)))
                    continue
                if dv is None and w > nv["intereixo"][d] + pg.TOL:
                    # K.3d5m2 (D-1079): faixa mais larga que o intereixo (capitel ou região maciça junto da viga, sem
                    # vazios): as sondas do TQS foram de 0,25 a 0,8 intereixo; ficam as linhas no intereixo (hipótese)
                    continue
                # as linhas de nervura dentro da faixa maciça saem (no TQS a 1ª nervura é a do 1º vazio)
                linhas[d] = [c for c in linhas[d] if not (a - pg.TOL < c < b + pg.TOL)]
                if estreita and (abs(w - nervura) <= 5e-3          # D-2947: a sobra é uma nervura corrente
                                 or SOBRA_CORRENTE[0] - 1e-6 < w < SOBRA_CORRENTE[1] - 1e-6):                      # D-3373
                    correntes.add(round((a + b) / 2, 9))
                    continue
                if fx > 0.0:
                    n = max(1, math.ceil(w / fx - 1e-6)) if math.isfinite(fx) else 1
                else:
                    from estructo.lajes import trelicada as tl
                    n = tl.barras_do_macico(w, self.p("lajes_trelicada_largura_vigota"))                  # D-2632
                if dv is not None and uni is None and self._faixa_mais_curta_que_o_bloco(d, (a + b) / 2, regiao):
                    continue                              # D-2984
                barras = [round(a + (i + 0.5) * w / n, 9) for i in range(n)]
                faixas.update(dict.fromkeys(barras, w / n))
                if dv is not None and uni is None and w >= nv["intereixo"][dv] - pg.TOL:
                    largas.append((lado, barras if lado else barras[::-1]))
            if largas and self.p("grelha_trelicada_faixa_larga_transversais") >= 0.5 and self.p("grelha_trelicada_travamentos") >= 0.5:
                self.transversais_da_faixa_larga(largas)                                              # D-3136
            if sem_face:        # sem a face achada (furos e pilares em todas as amostras): a vigota encostada da S.5
                self.aviso("K3-TRELICADA-BORDA", f"{self._laje_atual.nome}: faixa maciça de borda da treliçada sem a "
                           "face da viga; ficou a vigota encostada na fileira da ponta (D-1057)", self._laje_atual.id)
                linhas[d] = sorted(set(linhas[d]) | {round(c, 4) for c in sem_face})
            nv["faixas_borda"][d] = faixas
            linhas[d] = sorted(set(linhas[d]) | set(faixas) | correntes)
        if dv is None or uni is None and self.p("grelha_trelicada_transversal_borda") < 0.5:
            return
        # S.5d5 (D-1058): a transversal de borda na sobra ao longo da vigota, de viga a viga
        lo, hi, a0, a1 = uni or nv["fileiras"]
        outra = "y" if dv == "x" else "x"
        amostras = [lo + f * (hi - lo) for f in (0.5, 0.25, 0.75, 0.1, 0.9)]
        transv = {}
        for lado, alvo in ((0, a0), (1, a1)):
            face = self.face_de_borda(regiao, outra, alvo, lado, amostras)
            if face is None:
                self.aviso("K3-TRELICADA-BORDA", f"{self._laje_atual.nome}: "
                           + ("faixa maciça da ponta das nervuras" if uni else "transversal de borda da treliçada")
                           + f" sem a face da viga; fica sem ela desse lado ({'D-2550' if uni else 'D-1058'})",
                           self._laje_atual.id)
                continue
            a, b = (face, a0) if lado == 0 else (a1, face)
            if b - a > minima:
                # as linhas da capa (`grelha_trelicada_transversais`) dentro da sobra saem: a transversal já é ela
                linhas[outra] = [c for c in linhas[outra] if not (a - pg.TOL < c < b + pg.TOL)]
                transv[round((a + b) / 2, 9)] = b - a
        nv["transversais_borda"][outra] = transv
        linhas[outra] = sorted(set(linhas[outra]) | set(transv))

    def _extremos_entre_vigas(self, contorno) -> tuple[float, float, float, float] | None:
        """D-3895: a caixa (x mín., y mín., x máx., y máx.) da laje entre as faces das vigas, do pedaço (ou pedaços) com os vazios.
        A faixa larga da D-2995 começa no ponto mais afastado da laje, não na maior das amostras: na laje de contorno inclinado
        nenhuma perpendicular das amostras passa por ele. FOR0004M e FOR0005M.GRE da OBRA-6 (TQS V25): as barras de 0,56 (4 · bw) a partir de
        y = 9,014 e 5,098, x = −6,567 e −0,202, os quatro cantos entre as faces. A ponta do contorno sem largura não conta (o vértice por
        dentro da viga, a −0,245)."""
        from shapely import box
        from shapely.geometry import Polygon
        from shapely.ops import unary_union
        tol = 1e-3
        vigas = unary_union([Polygon(f).buffer(0) for _v, _r, _e, fx in self.faixas for f in fx if len(f) >= 3])
        livre = Polygon(contorno).buffer(0).difference(vigas)
        livre = livre.buffer(-tol, join_style="mitre").buffer(tol, join_style="mitre")
        vazios = unary_union([box(x0, y0, x1, y1) for x0, x1, y0, y1 in self._nerv["bases"]])
        pedacos = [g for g in getattr(livre, "geoms", [livre]) if g.intersects(vazios)]
        return unary_union(pedacos).bounds if pedacos else None

    def _ponta_livre(self, d, lado, face) -> float | None:
        """D-3014: a laje que passa da viga da borda com a ponta livre (balanço ao lado dela, ou só num trecho do lado) tem a faixa maciça desde
        a ponta, como se a viga não estivesse ali. FOR0014M e FOR0017M.GRE da OBRA-7 (TQS V26): com a ponta em x = 25,585 e o primeiro vazio
        em 26,78, as tiras são 0,60 (x = 25,885, por dentro da viga) e 0,59; quando a ponta do contorno está na viga, começam na face dela."""
        k = 0 if d == "y" else 1
        contorno = self._laje_atual.contorno
        ponta = (min if lado == 0 else max)(float(q[k]) for q in contorno)
        w = face - ponta if lado == 0 else ponta - face
        vigas = [f for _v, _r, _e, fx in self.faixas for f in fx]
        if w <= 0.01 or not any(abs(q[k] - face) <= 0.02 for f in vigas for q in f) or \
                any(pg.ponto_no_poligono(q, f) != pg.FORA for q in contorno if abs(q[k] - ponta) <= 0.02 for f in vigas):
            return None                                  # sem viga (laje lisa, a face é a do pilar) ou com a ponta sobre ela
        return ponta

    def transversais_da_faixa_larga(self, largas) -> None:
        """D-3136 (VI.11f4j): na faixa maciça de borda em que cabe uma fileira de blocos inteira, o TQS continua a divisão das
        fileiras de blocos: uma transversal por trecho entre pontas de bloco (b = o trecho), da primeira vigota a mais de
        meia vigota do último bloco até a viga. `largas`: [(lado, vigotas da faixa a partir dos blocos)]."""
        from estructo.lajes import trelicada as tl
        nv = self._nerv
        novas = tl.transversais_da_faixa_larga(nv["cubetas"], nv["trelicada"], largas, nv["largura_vigota"], nv.get("travamentos", ()))
        nv["travamentos"] = [*nv.get("travamentos", ()), *novas]

    def _faixa_mais_curta_que_o_bloco(self, d, c, regiao) -> bool:
        """D-2984 (hipótese): a faixa de borda da treliçada com menos de um bloco de comprimento entre as faces das vigas não tem barra.
        FOR0005M.GRE do TQS da OBRA-10, L102 (em L): sem a faixa de 0,12 × 0,56 m do recorte; as faixas de 1,39 e 1,41 m de outras
        duas lajes têm barra (blocos de 1,00 m)."""
        bloco = getattr(self._laje_atual.nervura.forma, "comprimento", 0.0) or 0.0
        if self.p("grelha_trelicada_faixa_curta_sem_barra") < 0.5 or bloco <= 0.0:
            return False
        trechos = _intervalos(*_reta(d, c), regiao)
        return bool(trechos) and max(t1 - t0 for t0, t1 in trechos) < bloco - pg.TOL

    def c_ponta_no_pilar(self) -> float:
        """Comprimento da ponta plastificada na face do pilar (D-1070): zero sem as barras rígidas (G14) ou sem a
        plastificação (G13)."""
        if self.p("grelha_barras_rigidas_pilar") < 0.5 or self.p("grelha_plastifica_lajes_pilar") < 0.5:
            return 0.0
        return max(0.0, self.p("grelha_comprimento_plastificado_pilar"))

    def c_ponta(self, direcao, no_face, c=None, macico: bool = False) -> float:
        """Comprimento da ponta plastificada da linha que chega ao pilar pelo nó `no_face`: a do pilar sem viga (D-1070);
        na vigota da treliçada que apoia na face do pilar (S.5d3), a da treliçada; na barra maciça (`macico`) que apoia
        na face pelo G11, a do G13 (D-1083); 0 nas outras."""
        if no_face in self._face_pilar:
            return self.c_ponta_no_pilar()
        if self.ponta_de_vigota(direcao, c):
            return self.p("grelha_comprimento_plastificado_trelicada")
        if macico and no_face in self._g11_pilar and self.p("grelha_ponta_plastificada_pilar_g11") >= 0.5 and \
                self.p("grelha_plastifica_lajes_pilar") >= 0.5 and (
                    self._bordo_tqs or self._viga_no_pilar(*self._g11_pilar[no_face])) and \
                (self.p("grelha_ponta_g11_com_nervurada") >= 0.5 or not self._planta_com_nervurada()) and \
                not self._furo_atras_da_parede(no_face, direcao):
            return max(0.0, self.p("grelha_comprimento_plastificado_pilar"))
        return 0.0

    def _furo_atras_da_parede(self, no_face, direcao) -> bool:
        """D-3379: a linha chega à parede do pilar e do outro lado dela, na mesma linha, está o furo da laje (o poço do elevador). No
        .GRE do TQS V26.8 (EST-OP-NUCLEO, P13 em U) essas dezesseis pontas não têm a barra de 0,01 m com I/40 do G13; as que
        têm laje dos dois lados do pilar, e as do bordo da planta, têm."""
        if self._laje_atual is None:
            return False
        furos = [f for f in (*(self._laje_atual.furos or ()), *self._aberturas.get(self._laje_atual.id, ())) if len(f) >= 3]
        if not furos:
            return False
        _pilar, poli = self._g11_pilar[no_face]
        q, d = self.nos[no_face]["xyz"][:2], ((1.0, 0.0) if direcao == "x" else (0.0, 1.0))
        for t0, t1 in _dentro(q, d, poli, borda=True):
            if abs(t0) <= 1e-3 or abs(t1) <= 1e-3:
                saida = t1 if abs(t0) <= 1e-3 else t0
                fora = saida + math.copysign(0.01, saida)
                return any(pg.ponto_no_poligono((q[0] + fora * d[0], q[1] + fora * d[1]), f) != pg.FORA for f in furos)
        return False

    def _planta_com_nervurada(self) -> bool:
        """D-2322: a planta tem laje nervurada (o TQS V26 não põe a ponta do G13 na maciça no G11 dessa planta)."""
        return any(getattr(l, "tipo", "") == "Nervurada" for l in getattr(self.pav, "lajes", ()))

    def _viga_no_pilar(self, pilar, poli) -> bool:
        """D-1083: alguma viga desta planta encosta no pilar (folga da laje à viga), como o P2 medido no Piso 1 do
        EST-CT-D4-P2. O pilar sem viga no bordo da laje lisa também tem a ponta (EST-OP-LAJES-PUN, 24/12/2026), com o
        critério `grelha_bordo_livre_tqs`."""
        cache = self.__dict__.setdefault("_com_viga", {})
        if pilar.id not in cache:
            folga = self.p("grelha_folga_laje_viga")
            cache[pilar.id] = any(pg.se_sobrepoem(_faixa(a, b, r.b + 2.0 * folga), poli)
                                  for _v, r, eixo in self.vigas for a, b in zip(eixo, eixo[1:])
                                  if math.dist(a, b) > pg.TOL)
        return cache[pilar.id]

    def macico_na_face(self, r, ponto, direcao, c) -> bool:
        """D-1083: a barra de laje que chega à face do pilar no `ponto` é de laje maciça. No .GRE do TQS V26 (EST-CT-D4-P2)
        a barra da laje maciça que apoia na face do pilar de borda (com viga) pelo G11 tem a ponta de 0,01 m com I/40 (Piso 1);
        na nervurada, nem a nervura (linha x = 4,90 no P2) nem a faixa maciça de borda (x = 0,11 no P1) têm (Piso 2).
        O capitel segue a D-1072 (nó no centroide) e a treliçada, a regra da vigota (S.5d3)."""
        return self._nerv is None

    def ponta_plastificada_no_pilar(self, pa, pb, fi_barra, divisor: float | None = None,
                                    c: float | None = None) -> float:
        """D-1070 (.GRE do Piso 1 do EST-TESTE-VALIDACAO, TQS V26): na face do pilar sem viga o TQS põe uma barra de
        0,01 m (CRITGRE, «barras de comprimento pequeno») com a inércia à flexão dividida pelo divisor de plastificação
        (40, G13) antes das barras rígidas até o centroide. Aqui a ponta entra na última barra da linha pela inércia
        equivalente das flexibilidades em série sob momento constante, L/(E·I_eq) = (L − c)/(E·I·f) + c/(E·I·f_p)
        (Ghali, Neville e Brown, *Structural Analysis*, 6.ª ed., cap. 6), como a ponta sobre a viga (D-377). Só com as
        barras rígidas (G14) e a plastificação (G13) ligadas; sem o G14 a barra dentro do pilar já é plastificada."""
        c = self.c_ponta_no_pilar() if c is None else c
        if c <= 0.0:
            return fi_barra
        L = math.dist(pa[:2], pb[:2])
        if L <= pg.TOL:
            return fi_barra
        fp = fi_barra / (self.p("grelha_divisor_plastificacao") if divisor is None else divisor)
        if c >= L - pg.TOL:
            return fp
        return L / ((L - c) / fi_barra + c / fp)

    def _viga_dentro_do_pilar(self, q, corte, laje=None) -> bool:
        """D-1972 (OBRA-9, P101 do Superior; .GRE e superelemento do TQS V22): a linha de laje que chega à face do pilar
        em q e só encontraria o eixo da viga DENTRO do pilar apoia no pilar (G11), não na viga. No P101 (14 × 30, a
        V210 de 14 cm com as faces no alinhamento das faces do pilar) o FOR0004M.GRE tem a barra 617 parando na face
        (nó 657), o RIGID 618 levando a d/2 dentro (nó 693) e ali a mola G11; com a viga, a linha ia por barra
        plastificada ao nó do centro e a laje levava ao pilar 13 kN em vez de 5. Contradiz a hipótese da D-91 (o toco
        até o nó G7 da viga, «a conferir»). D-1937 (VI.10b3o): o .GRE do TQS V26 confirma a regra na OBRA-2 (Cobertura:
        34 dos 37 apoios novos têm a mola de laje do TQS ao lado, RIGID da face ao nó restrito, como as barras 3139 e
        3140 do P19) e na OBRA-1 (Superior: 13 de 15); o critério `grelha_laje_no_pilar_antes_da_viga` passou a 1 por
        padrão (0 volta à viga, D-91).
        D-2568 (VI.11d2s4; FOR0003MSE.GRE da Transição do EST-OP-TRANS-16): vale também para a linha que corre
        exatamente SOBRE a face do pilar (x = 23,80 no P5 e no P10, 40 × 60, com a V1 e a V5 de 60 cm): o eixo da viga a
        corta na borda do pilar, e no TQS ela para nos cantos com a P1 própria (RIGID 4269, 4288 e 4879). É a D-2534 no
        caminho da viga, com o mesmo critério e só com laje do lado de fora da face."""
        if self.p("grelha_laje_no_pilar_antes_da_viga") < 0.5:
            return False
        for _pilar, poli, _c in self.pilares:
            if _distancia_poligono(q, poli) <= 1e-6 and (pg.ponto_no_poligono(corte, poli) == pg.DENTRO or
                                                         self._corre_sobre_a_face(q, corte, poli) or
                                                         self._passa_pela_viga_junto_do_pilar(q, corte, poli, laje)):
                return True
        return False

    def _corre_sobre_a_face(self, q, corte, poli) -> bool:
        """D-2568: de q ao ponto `corte` a linha da malha corre sobre a face do pilar, com laje do lado de fora dela. Não
        vale na linha que corre também dentro ou sobre a face de uma viga paralela, que o TQS nem gera (D-2304)."""
        n = math.dist(q, corte)
        if n <= pg.TOL or self.p("grelha_linha_na_face_atravessa_pilar") < 0.5:
            return False
        meio = (0.5 * (q[0] + corte[0]), 0.5 * (q[1] + corte[1]))
        for _v, r, eixo in self.vigas:
            for a, b in zip(eixo, eixo[1:]):
                L = math.dist(a, b)
                if L > pg.TOL and pg.distancia_ponto_segmento(meio, a, b) <= r.b / 2 + pg.TOL and \
                        abs((b[0] - a[0]) * (corte[1] - q[1]) - (b[1] - a[1]) * (corte[0] - q[0])) / (L * n) < SENO_MINIMO:
                    return False
        if any(_distancia_poligono(p, poli) > 1e-6 for p in (meio, corte)) or \
                any(pg.ponto_no_poligono(p, poli) == pg.DENTRO for p in (meio, corte)):
            return False
        u = ((corte[0] - q[0]) / n, (corte[1] - q[1]) / n)
        for w in ((-u[1], u[0]), (u[1], -u[0])):           # do lado de fora: ao meio da face e, com o contorno da laje na
            fora = (meio[0] + 0.05 * w[0], meio[1] + 0.05 * w[1])       # face da viga, logo antes do canto
            antes = (q[0] + 0.05 * (w[0] - u[0]), q[1] + 0.05 * (w[1] - u[1]))
            if pg.ponto_no_poligono(fora, poli) == pg.FORA and (self._laje_no_ponto(fora) or self._laje_no_ponto(antes)):
                return True
        return False

    def _passa_pela_viga_junto_do_pilar(self, q, corte, poli, laje) -> bool:
        """D-3891 (FOR0004M/FOR0005M.GRE da OBRA-6, P7 girado, nervurada): a linha de UMA laje que cruza o eixo da viga
        FORA do pilar, a até `grelha_distancia_contorno` (5 cm) da face dele, passa pela viga sem nó (y = 1,121 no
        eixo da V112 a 3,4 cm da face: barra 1467 direto até a ponta da face) e apoia nas faces do pilar. A linha que ACABA
        na viga, porque ali acaba a laje, guarda o nó (P502 da mesma planta a 2,9 cm; V5 no P8 do EST-OP-TRANS-5 a 3,8 cm,
        com outra laje do outro lado, D-2405). `q`: face da
        viga ou do pilar por onde a linha chega; `corte`: o cruzamento com o eixo."""
        if self.p("grelha_linha_passa_viga_junto_do_pilar") < 0.5 or self.dmin <= 0.0 or \
                laje is None or pg.ponto_no_poligono(corte, poli) != pg.FORA:
            return False
        L = math.dist(q, corte)
        if L <= pg.TOL:
            return False
        u = ((corte[0] - q[0]) / L, (corte[1] - q[1]) / L)
        t = next(((a, b) for a, b in _dentro(q, u, poli, borda=False) if b > pg.TOL), None)
        if t is None or t[1] - t[0] <= CORDA_MINIMA_NO_PILAR:
            return False
        perto = t[0] - L if t[0] > L else L - t[1]              # do eixo à face do pilar, depois ou antes dele na linha
        if not pg.TOL < perto <= self.dmin + 1e-6:
            return False
        alem = max(t[1], L) + 1e-3                              # a mesma laje segue além da viga e do pilar, com barra
        saida = max((b for _v, _r, _e, fx in self.faixas for f in fx for a, b in _dentro(q, u, f, borda=True) if a <= alem < b),
                    default=alem)
        alem = max(alem, saida + 1e-3)                          # a linha que corre dentro de uma viga até o fim da laje não tem barra lá
        if pg.ponto_no_poligono((q[0] + alem * u[0], q[1] + alem * u[1]),
                                [tuple(map(float, x)) for x in pt.ler(laje, self.pav.id, self.k).contorno]) != pg.DENTRO:
            return False
        self._passa_junto.add((id(poli), *_chave_da_linha(q, u)))
        return True

    def _face_do_pilar_alem_da_viga(self, q, d, sentido, corte, laje=None) -> float | None:
        """D-1974 (OBRA-9, Térreo, P26 circular de 40 cm com a viga de 19 cm passando a 15 cm do centro; FOR0003M.GRE
        do TQS V22): a linha que chega à face da VIGA (fora do pilar) e cruzaria o eixo dela DENTRO do pilar segue por
        cima da viga até a face do pilar e apoia nele pelo G11 (nó 122 na face, RIGID ao 126 a d/2), como a D-1972 com
        a face do pilar no alinhamento da face da viga. Devolve a distância de q à face do pilar ao longo da linha, ou
        None. Só com o critério `grelha_laje_no_pilar_antes_da_viga`."""
        if self.p("grelha_laje_no_pilar_antes_da_viga") < 0.5:
            return None
        n = math.hypot(d[0], d[1])
        if n <= pg.TOL:
            return None
        u = (sentido * d[0] / n, sentido * d[1] / n)
        melhor = None
        for _pilar, poli, _c in self.pilares:
            if _distancia_poligono(q, poli) <= 1e-6 or (pg.ponto_no_poligono(corte, poli) != pg.DENTRO and
                                                        not self._passa_pela_viga_junto_do_pilar(q, corte, poli, laje)):
                continue
            for t0, _t1 in _dentro(q, u, poli, borda=False):
                if t0 > pg.TOL and (melhor is None or t0 < melhor):
                    melhor = t0
                    break
        return None if melhor is None else melhor / n

    def ponta(self, laje, p0, d, t, sentido, origem_no, direcao=None):
        """Ponta da linha de laje: prolonga até o eixo da viga (nó da viga), apoia no pilar (G11) ou fica livre.
        Devolve (parâmetro, nó, "viga" | "muro" | "pilar" | "livre"). `direcao`: (direção, coordenada) da linha (D-1976,
        vigota que atravessa o pilar)."""
        q = (p0[0] + t * d[0], p0[1] + t * d[1])
        melhor = None
        estende = None
        achadas = []
        self._viga_da_ponta = None
        no_lado_livre = self._no_lado_livre(laje, q)
        for v, r, eixo in self.vigas:
            alcance = r.b / 2 + self.p("grelha_folga_laje_viga")
            for a, b in zip(eixo, eixo[1:]):
                L = math.dist(a, b)
                if L <= pg.TOL or pg.distancia_ponto_segmento(q, a, b) > alcance + pg.TOL:
                    continue
                if no_lado_livre and pg.distancia_ponto_segmento(q, a, b) >= r.b / 2 - TOL_LADO_LIVRE:
                    continue                             # D-4284
                seno = abs(d[0] * (b[1] - a[1]) - d[1] * (b[0] - a[0])) / L
                if seno < SENO_MINIMO:                   # linha quase paralela à viga: não prolonga
                    continue
                corte = _corte_reta(p0, d, a, b)
                if corte is None:
                    continue
                dt = (corte - t) * sentido                # viga inclinada: o alcance ao longo da linha é b/2 / sen θ
                if -pg.TOL <= dt <= alcance / seno + pg.TOL:
                    if self._viga_dentro_do_pilar(q, (p0[0] + corte * d[0], p0[1] + corte * d[1]), laje):
                        continue
                    ext = self._face_do_pilar_alem_da_viga(q, d, sentido, (p0[0] + corte * d[0], p0[1] + corte * d[1]), laje)
                    if ext is not None:
                        estende = ext if estende is None else min(estende, ext)
                        continue
                    achadas.append((dt, corte, v, eixo))
        if self._rampas_separadas and len(achadas) > 1:          # D-2998: cada laje na viga do seu nível
            na_rampa = laje.id in self._lajes_da_rampa
            achadas = [a for a in achadas if (a[2].id in self._rampas_separadas) == na_rampa] or achadas
        if achadas:
            melhor = self._viga_do_contorno(laje, p0, d, achadas)
        if melhor is None and estende is not None:
            tf = t + sentido * estende
            qf = (p0[0] + tf * d[0], p0[1] + tf * d[1])
            no = self.apoio_no_pilar(laje, qf, origem_no, d)
            if no is not None:
                return tf, no, "pilar"
        if melhor is not None:
            _dt, corte, v, eixo = melhor
            self._viga_da_ponta = v.id
            return corte, self.no_da_laje_na_viga(v, eixo, p0[0] + corte * d[0], p0[1] + corte * d[1], origem_no), "viga"
        for m, linha, _f in getattr(self, "_muros_laje", ()):        # S.7d: apoio no topo do muro
            alcance = float(m.espessura_topo) / 2.0 + self.p("grelha_folga_laje_viga")
            for a, b in zip(linha, linha[1:]):
                L = math.dist(a, b)
                if L <= pg.TOL or pg.distancia_ponto_segmento(q, a, b) > alcance + pg.TOL:
                    continue
                seno = abs(d[0] * (b[1] - a[1]) - d[1] * (b[0] - a[0])) / L
                if seno < SENO_MINIMO:
                    continue
                corte = _corte_reta(p0, d, a, b)
                if corte is None:
                    continue
                dt = (corte - t) * sentido
                if -pg.TOL <= dt <= alcance / seno + pg.TOL and (melhor is None or dt < melhor[0]):
                    melhor = (dt, corte, m)
        if melhor is not None:
            _dt, corte, m = melhor
            return corte, self.apoio_muro(m, p0[0] + corte * d[0], p0[1] + corte * d[1]), "muro"
        alem = self.vigota_alem_do_pilar(laje, q, d, sentido, direcao)
        if alem is not None:
            no = self.no(q[0], q[1], origem_no)
            self._face_pilar[no] = (alem["pilar"], alem["c"])
            self._alem_pilar[no] = alem
            return t, no, "pilar"
        if direcao is not None and self.travamento_solto_no_pilar(q, d, sentido, direcao):
            no = self.no(q[0], q[1], origem_no)
            if self.p("grelha_travamento_solto_no_pilar") < 1.5:
                return t, no, "livre"
            pilar, c = next((p, c) for p, poli, c in self.pilares if _distancia_poligono(q, poli) <= 1e-6)
            self._face_pilar[no] = (pilar, c)                    # D-3855: barra rígida ao apoio do pilar, no centroide
            return t, no, "pilar"
        no = self.apoio_no_pilar(laje, q, origem_no, d)
        if no is not None:
            return t, no, "pilar"
        return t, self.no(q[0], q[1], origem_no), "livre"

    def _no_lado_livre(self, laje, q) -> bool:
        """D-4284 (FOR0006M.GRE da OBRA-15 remontada, L201 do Superior): o ponto está num lado livre imposto («LIV») da laje. A viga
        que só encosta nesse lado (V210, com a face nele) não recebe a laje: as barras acabam soltas na face."""
        return any(pg.distancia_ponto_segmento(q, a, b) <= TOL_LADO_LIVRE
                   for a, b in pt.ler(laje, self.pav.id, self.k).bordas_livres)

    def _viga_do_contorno(self, laje, p0, d, achadas):
        """D-2980: das vigas que a ponta da linha alcança, a primeira; com duas quase no mesmo eixo, a do contorno da laje."""
        primeira = min(achadas, key=lambda a: a[0])
        if len(achadas) == 1 or self.p("grelha_laje_na_viga_do_contorno") < 0.5:
            return primeira
        contorno = [tuple(map(float, q)) for q in pt.ler(laje, self.pav.id, self.k).contorno]

        def no_contorno(a) -> bool:
            q = (p0[0] + a[1] * d[0], p0[1] + a[1] * d[1])
            return min(pg.distancia_ponto_segmento(q, a, b) for a, b in zip(contorno, contorno[1:] + contorno[:1])) <= 1e-3
        if no_contorno(primeira):
            return primeira
        return min((a for a in achadas if a[0] - primeira[0] <= EIXOS_VIZINHOS and no_contorno(a)),
                   key=lambda a: a[0], default=primeira)

    def travamento_solto_no_pilar(self, q, d, sentido, direcao) -> bool:
        """D-2101 (hipótese medida; .GRE do TQS V22 da OBRA-9 R01 e R02, V22 da OBRA-3 e da OBRA-10 e V26 da OBRA-13): a
        nervura de travamento da treliçada (VI.10b9) que chega à face do pilar em q:
        - acaba ali solta, sem apoio no pilar, quando nenhum eixo de viga corta a linha dentro do pilar e, do outro lado
          dele, ela segue na faixa de uma viga paralela do lado de coordenada MENOR do eixo (o lado em que a D-1976 não
          atravessa). OBRA-9, Superior: a linha x = 30,736 da L206 (2 cm aquém do eixo da V217, que nasce no P14; a V206
          também nasce no P14 e o eixo dela começa 2 cm além da linha) acaba em y = 1,612, solta (ponta de 0,01 m com
          I/200 e nó sem outra barra), antes da face do P14 em 1,737; na R02, a x = 18,709 no P11, a mesma coisa (−7,113
          × face −6,988). O apoio G11 na face fazia dela uma viga sob as vigotas: na vigota y = 1,312, −5,8 kN·m no
          cruzamento onde o TQS tem +3,3;
        - continua apoiada (G11 na face, como antes) quando um eixo de viga corta a linha dentro do pilar: no TQS ela
          vai por trecho rígido ao nó dessa viga (OBRA-10 P15 e V908; OBRA-3, Cobertura, P12 e V308; OBRA-13, Cobertura,
          P9 e V205, P902 e V206), e quando do outro lado não há viga paralela (OBRA-3, Superior, P23: trecho de 0,12 m
          da V118 ao pilar, apoiado nele);
        - do lado de coordenada maior da viga paralela, o TQS atravessa o pilar (OBRA-3, Cobertura, P19 e V320, também no
          sentido decrescente): fica com a D-1976 e, fora dela, com o G11 de antes.
        O TQS para a linha no meio da última fileira de blocos; o Estructo, na face (a ponta solta não leva carga que
        mude as vigotas). Critério `grelha_travamento_solto_no_pilar` (1; 0 volta ao G11).
        D-3855: na OBRA-9 remontada no TQS V25 a mesma linha x = 30,736 não fica solta: chega à face do P14 (barra 2654) e vai
        por barra rígida (2657) ao nó do centro dele (1655, Z preso), com 25 kN. É o valor 2 do critério, o padrão."""
        if self.p("grelha_travamento_solto_no_pilar") < 0.5 or self.travamento(*direcao) is None:
            return False
        n = math.hypot(d[0], d[1])
        if n <= pg.TOL:
            return False
        u = (sentido * d[0] / n, sentido * d[1] / n)
        for _pilar, poli, _c in self.pilares:
            if _distancia_poligono(q, poli) > 1e-6:
                continue
            saida = next((t1 for t0, t1 in _dentro(q, u, poli, borda=False) if abs(t0) <= 1e-6 and t1 > pg.TOL), None)
            if saida is None:
                return False
            for _v, _r, eixo in self.vigas:                 # eixo de viga que corta a linha dentro do pilar
                for a, b in zip(eixo, eixo[1:]):
                    L = math.dist(a, b)
                    if L <= pg.TOL or abs(u[0] * (b[1] - a[1]) - u[1] * (b[0] - a[0])) / L < SENO_MINIMO:
                        continue
                    s_ = _corte_reta(q, u, a, b)
                    if s_ is not None and -pg.TOL <= s_ <= saida + pg.TOL and \
                            pg.distancia_ponto_segmento((q[0] + s_ * u[0], q[1] + s_ * u[1]), a, b) <= 1e-6:
                        return False
            alem = (q[0] + (saida + 0.02) * u[0], q[1] + (saida + 0.02) * u[1])
            return self._na_faixa_paralela(alem, u, maior=False) and not self._na_faixa_paralela(alem, u)
        return False

    def no_da_laje_na_viga(self, v, eixo, x, y, origem_no) -> str:
        """Nó da viga `v` onde a linha de laje chega ao eixo dela em (x, y): a estação vira nó da viga."""
        s = _abscissa(eixo, (x, y))
        # D-1427 (BOT.3, OBRA-7 V802/V901 na 06-LAZER): os vértices do eixo (viga poligonal) também viram nó da
        # viga; linha de laje a 2–5 mm de um vértice dava barra de viga de 2 mm e a grelha carregada ficava quase
        # singular. Os vértices entram como estações candidatas, como as do D-1224.
        candidatas = [e for e, _t, _r in self.estacoes[v.id]] + list(_acumulados(eixo))[1:-1]
        # VI.11z17 (D-2350): a distância vem do critério (padrão 4 mm: o TQS V26 guarda nós a 5 mm, D-1434 dava 1 cm)
        dmin = self.p("grelha_distancia_estacoes_viga")
        perto = min((e for e in candidatas if abs(e - s) < dmin - 1e-9),
                    key=lambda e: abs(e - s), default=None)
        if perto is not None and perto != s:          # D-1224: usa o nó da estação próxima
            s = perto
            x, y = _ponto_em(eixo, s)
        no_apoio = self.zona(v.id, s)
        lado = self._laje_na_peca.get((v.id, no_apoio))
        if lado is not None:                          # PRE.6b: a linha no eixo do pilar, ou além dele, também chega à peça, e não ao pilar
            s = next(z[2] for z in self.zonas[v.id] if z[3] == no_apoio) + lado * LINHA_NO_EIXO_DO_PILAR
            x, y = _ponto_em(eixo, s)
        self.estacoes[v.id].append((s, "laje", False))
        zona = self.zona(v.id, s)
        return zona if zona is not None else self.no(x, y, origem_no, self._nos_da(v.id, (x, y)))

    def vigota_alem_do_pilar(self, laje, q, d, sentido, direcao) -> dict | None:
        """D-1976 (hipótese medida, OBRA-9; FOR0004M.GRE e FOR0005M.GRE do TQS V22): a vigota da treliçada (ou a
        nervura de travamento, VI.10b9, como no Superior, ou a transversal de borda, S.5d5) que chega à face do pilar e, do outro lado dele, segue dentro da faixa de uma viga PARALELA a ela (entre o eixo e a face da
        viga) atravessa o pilar e continua até o próximo apoio da linha. Superior, P13 14 × 30: a nervura de travamento x = +0,02 entra
        na face y = −0,15 (nó 543), sai na +0,15 (nó 576), as duas faces RIGID ao centro 575, ponta de 0,01 m com I/40
        (seção 54) em cada face, e segue dentro da viga de 14 cm do eixo x = 0 até o eixo da viga de 19 cm em y = +0,295
        (nó 648 da viga, ponta de 0,01 m com I/200, seção 53). Cobertura, P10: a linha x = +0,026 sai da face +0,07 e
        corre 1,55 m dentro da viga até a face do P2 (ponta I/200, seção 25). A vigota leva a carga também nesse trecho
        (FUZLL igual ao das outras barras). Devolve o pilar, o centroide, a saída e o fim (viga ou pilar) ao longo da
        linha, ou None. Só com o critério `grelha_vigota_atravessa_pilar` e no vínculo «Conforme critérios».
        Hipótese medida (D-1976): a linha que sai do pilar no sentido CRESCENTE da coordenada (os dois casos do TQS
        sobem em y; no DECRESCENTE só com a D-2102, `_atravessa_decrescente`) e dentro do contorno da própria laje
        (no Superior da OBRA-9, P20/P22, a linha sairia para outra laje e o TQS para na face)."""
        if direcao is None or self.p("grelha_vigota_atravessa_pilar") < 0.5:
            return None
        direcao, c_linha = direcao
        if not (self.vigota(direcao) or self.transversal_de_borda(direcao, c_linha) is not None or
                self.travamento(direcao, c_linha) is not None):
            return None                     # vigota, transversal de borda (S.5d5) ou nervura de travamento (VI.10b9)
        n = math.hypot(d[0], d[1])
        if n <= pg.TOL:
            return None
        u = (sentido * d[0] / n, sentido * d[1] / n)
        if u[0] + u[1] <= 0.0 and not self._atravessa_decrescente(direcao, c_linha):
            return None                   # sentido decrescente só com a D-2102
        contorno = [tuple(map(float, v)) for v in pt.ler(laje, self.pav.id, self.k).contorno]

        def ponto(s_):
            return (q[0] + s_ * u[0], q[1] + s_ * u[1])

        def na_laje(s_):                  # dentro da faixa da viga paralela e do contorno da própria laje
            return self._na_faixa_paralela(ponto(s_), u) and pg.ponto_no_poligono(ponto(s_), contorno) != pg.FORA

        for pilar, poli, c in self.pilares:
            if _distancia_poligono(q, poli) > 1e-6:
                continue
            if self.leitura.get(pilar.id, pilar).vinculo != "Conforme critérios":
                return None
            saida = next((t1 for t0, t1 in _dentro(q, u, poli, borda=False) if abs(t0) <= 1e-6 and t1 > pg.TOL), None)
            if saida is None:
                return None
            if not na_laje(saida + 0.02):
                return None
            fim = None                                    # o próximo apoio: eixo de viga que corta a linha ou pilar
            for v, _r, eixo in self.vigas:
                for a, b in zip(eixo, eixo[1:]):
                    L = math.dist(a, b)
                    if L <= pg.TOL or abs(u[0] * (b[1] - a[1]) - u[1] * (b[0] - a[0])) / L < SENO_MINIMO:
                        continue
                    s_ = _corte_reta(q, u, a, b)
                    if s_ is not None and s_ > saida + pg.TOL and (fim is None or s_ < fim[0]):
                        fim = (s_, "viga", v, eixo)
            for outro, poli2, _c2 in self.pilares:
                if outro is pilar:
                    continue
                for t0, _t1 in _dentro(q, u, poli2, borda=True):
                    if t0 > saida + pg.TOL and (fim is None or t0 < fim[0]):
                        fim = (t0, "pilar", outro, None)
            if fim is None:
                return None
            passo = 0.10                                  # o trecho inteiro corre dentro da faixa da viga paralela
            k = 1
            while saida + k * passo < fim[0] - 0.02:
                if not na_laje(saida + k * passo):
                    return None
                k += 1
            return {"pilar": pilar, "c": c, "u": u, "saida": ponto(saida), "fim": ponto(fim[0]), "tipo": fim[1],
                    "viga": fim[2] if fim[1] == "viga" else None, "eixo": fim[3]}
        return None

    def _atravessa_decrescente(self, direcao, c_linha) -> bool:
        """D-2102 (hipótese medida; .GRE do TQS V22 da OBRA-3 R00, Cobertura, e da OBRA-13, Superior): a linha que sai
        do pilar no sentido DECRESCENTE da coordenada também atravessa, com as outras condições da D-1976 (do outro lado,
        na faixa de uma viga paralela, do lado de coordenada maior do eixo, dentro da própria laje). OBRA-3, P19: a
        nervura de travamento x = 4,078 (V320 em x = 4,058) desce pelo pilar até o eixo da V323 (y = −7,769) e a vigota
        y = −6,279 (V310 em −6,304) vai por −x até a face do P18 (x = 2,123); OBRA-13, P11: a vigota y = 9,183 vai por
        −x até a viga em x = 5,023. O único caso que a D-1976 tinha contra (OBRA-10, Térreo, P22) é uma vigota que o TQS
        nem lança (a primeira da L102 no TQS fica em x = 19,017, um intereixo além da 18,527 do Estructo).
        Critério `grelha_vigota_atravessa_pilar_decrescente` (1; 0 volta a só o crescente)."""
        return self.p("grelha_vigota_atravessa_pilar_decrescente") >= 0.5

    def _na_faixa_paralela(self, ponto, u, maior: bool = True) -> bool:
        """D-1976: o ponto está dentro da faixa (largura b) de uma viga paralela à direção u, do lado de coordenada
        MAIOR do eixo dela (x maior na viga em y, y maior na viga em x), e fora dos pilares. O lado medido: o P13 do
        Superior (linha 2 cm além do eixo da V213) e o P10 da Cobertura (2,6 cm além) atravessam; no P14 do Superior as
        duas linhas do lado de coordenada menor (1,2 e 2 cm aquém do eixo da V206 e da V217) param na face (G11 na
        vigota; a nervura de travamento acaba solta, D-2101), como a D-1975 (a linha da malha do TQS nasce no eixo da viga e segue no sentido crescente)."""
        if any(pg.ponto_no_poligono(ponto, poli) != pg.FORA for _p, poli, _c in self.pilares):
            return False
        for _v, r, eixo in self.vigas:
            for a, b in zip(eixo, eixo[1:]):
                L = math.dist(a, b)
                if L <= pg.TOL or abs(u[0] * (b[1] - a[1]) - u[1] * (b[0] - a[0])) / L >= SENO_MINIMO:
                    continue
                if pg.distancia_ponto_segmento(ponto, a, b) >= r.b / 2 - pg.TOL:
                    continue
                k = 0 if abs(u[0]) < abs(u[1]) else 1        # a coordenada perpendicular à linha
                t = ((ponto[0] - a[0]) * (b[0] - a[0]) + (ponto[1] - a[1]) * (b[1] - a[1])) / (L * L)
                eixo_k = a[k] + t * (b[k] - a[k])
                if (ponto[k] > eixo_k + 1e-6) if maior else (ponto[k] < eixo_k - 1e-6):   # D-2101: o lado menor
                    return True
        return False

    def prolongar_vigota(self, laje, r, no_face, direcao, c, largura, secao, fj_barra, fi_barra, fj) -> None:
        """D-1976: o trecho da vigota além do pilar atravessado (`vigota_alem_do_pilar`): nó na face de saída (barra
        rígida ao centroide, como a de entrada), ponta de `grelha_comprimento_plastificado_pilar` com o divisor G13 na
        face e, no fim, o nó da viga (ponta da treliçada sobre a viga, D-377/S.5d3) ou o apoio no outro pilar (ponta da
        vigota na face, S.5d3). Mesma seção e largura de carga da vigota."""
        alem = self._alem_pilar.pop(no_face, None)
        if alem is None:
            return
        origem_no = ct.OrigemAnalitica(laje.id, laje.revisao, "no", None, self.k, 1, "laje")
        u, (xs, ys), (xf, yf) = alem["u"], alem["saida"], alem["fim"]
        n_saida = self.no(xs, ys, origem_no)
        self._face_pilar[n_saida] = (alem["pilar"], alem["c"])
        if alem["tipo"] == "viga":
            n_fim = self.no_da_laje_na_viga(alem["viga"], alem["eixo"], xf, yf, origem_no)
            c_fim = (self.p("grelha_comprimento_plastificado_trelicada") if self.ponta_de_vigota(direcao, c) else
                     self.p("grelha_comprimento_plastificado")) if (self.plastifica_na_viga(alem["viga"].id) and
                                                                    self.g12_na_ponta(direcao, c)) else 0.0
        else:
            n_fim = self.apoio_no_pilar(laje, (xf, yf), origem_no, u)
            if n_fim is None:
                return
            c_fim = self.c_ponta(direcao, n_fim, c)
        L = math.dist((xs, ys), (xf, yf))
        c_ini = self.c_ponta_no_pilar()
        params = [0.0, *([c_ini] if 0.0 < c_ini < L - pg.TOL else [])]
        fim = L - c_fim if 0.0 < c_fim < L - params[-1] - pg.TOL else L
        params = _divididos([*params, fim], self.p("grelha_barra_maxima"))
        if fim < L:
            params.append(L)
        nos = [n_saida] + [self.no(xs + s_ * u[0], ys + s_ * u[1], origem_no) for s_ in params[1:-1]] + [n_fim]
        origem = ct.OrigemAnalitica(laje.id, laje.revisao, "barra", None, self.k, 1, f"malha_{direcao}")
        for i, (a, b) in enumerate(zip(nos, nos[1:])):
            fi = fi_barra
            if i == 0 and c_ini > 0.0 and len(params) > 2:
                fi = fi_barra / self.p("grelha_divisor_plastificacao")
            elif i == len(nos) - 2 and fim < L:
                fi = fi_barra / self.divisor_da_ponta(direcao, c)
            self.barra("grelha_laje", a, b, secao, self.material, [origem], fj_barra, largura=largura, fi=fi)
        self.dentro_do_pilar(laje, r, n_saida, direcao, largura, fj, atravessa=True)
        if n_fim in self._face_pilar:
            self.dentro_do_pilar(laje, r, n_fim, direcao, largura, fj)

    def apoio_no_pilar(self, laje, q, origem_no, d=None) -> str | None:
        """Nó de apoio G11 da laje no ponto q da face (ou do contorno) de um pilar; None se q não está num pilar. Com o
        G11 desligado (D-94), o nó comum da laje na face, que `dentro_do_pilar` liga ao centroide. `d`: direção da linha
        da malha (D-1931, a linha que atravessa o pilar também vai ao centroide)."""
        for pilar, poli, c in self.pilares:
            if _distancia_poligono(q, poli) <= 1e-6:
                _vigas, indep, _molas = self.modo_apoio(pilar)
                na_malha = False
                # D-3016: a linha junto do eixo da viga que acaba no pilar também atravessa (y = 23,732 no P1 e no P2 da OBRA-7)
                vigas_que_acabam = {None} if self._viga_passa_pelo_pilar(poli) else \
                    {None} | {x[4] for x in getattr(self, "_vigas_pela_face", {}).get(pilar.id, ())}
                if indep and self._regra_do_centroide(laje, poli) and self.no_centroide_sem_viga(pilar, poli):
                    indep = False
                if indep and d is not None and (self._regra_do_centroide(laje, poli) or
                                        bool(self._linha_na_viga(q, d, afastada=True))) \
                        and self.linha_atravessa_pilar(pilar, poli, q, d):
                    indep = False
                    na_malha = self._malha_no_pilar()
                elif indep and d is not None and self._malha_no_pilar() and \
                        self.g7_junto_da_linha(pilar, q, d, self.espessura_da_laje(laje)) in vigas_que_acabam and \
                        self.linha_atravessa_pilar(pilar, poli, q, d, sem_trelicada=True):
                    indep = False             # D-2125: também na nervurada, como o .GRE do TQS V26 da OBRA-8
                    na_malha = True
                if not indep:
                    no = self.no(q[0], q[1], origem_no)
                    self._face_pilar[no] = (pilar, c)
                    if na_malha:
                        self._faces_da_malha.add(no)
                    return no
                g7 = self.g7_junto_da_linha(pilar, q, d, self.espessura_da_laje(laje))
                if g7 is not None:
                    return self.laje_no_g7(laje, q, origem_no, g7)
                origem = ct.OrigemAnalitica(pilar.id, pilar.revisao, "apoio", None, self.k, 1, "apoio_laje_grelha")
                no = self.no(q[0], q[1], origem, apoio=f"{laje.id}|{pilar.id}|{ct.arred(q[0])}|{ct.arred(q[1])}")
                self._apoios_g11[(laje.id, ct.arred(q[0]), ct.arred(q[1]))] = no
                self._g11_pilar[no] = (pilar, poli)
                if not self.mola_calculada(pilar):
                    self.vinculo(no, origem, None)          # articulado independente: só UZ
                    return no
                g_rot, g_z = self.p("G11_divisores")
                self.vinculo(no, origem, ct.MolaLigacao(
                    f"G11: apoio elástico independente da barra de laje no pilar (divisores {g_rot:g} na rotação e "
                    f"{g_z:g} em Z; rigidez com o material, G04, que troca a restrição em Z pela mola)", 1.0, g_rot,
                    redmol_z=g_z))
                return no
        return self._apoio_na_fundacao(laje, q, d)

    def _topos_das_fundacoes(self):
        """[(pilares, contorno, lance fictício)] dos blocos e das sapatas da planta, pelo topo plano (D-4237)."""
        if "_topos_fund" not in self.__dict__:
            from estructo.modelo import blocos as mb, sapatas as ms
            por_id = {}
            for pilar, _poli, c in self.pilares:
                por_id.setdefault(pilar.id, (pilar, c))
            base = self.p("grelha_lance_fundacao")
            lance = float(self.pav.pe_direito) if any(i.cota < self.z - pg.TOL for i in self.ed.instancias()) else base
            todas = [] if self.nivel or self.k > 1 or self.p("grelha_laje_apoia_na_fundacao") < 0.5 else \
                [(f, mb.contorno_na_planta(f), base) for f in getattr(self.pav, "blocos", ()) or ()] + \
                [(f, ms.topo_na_planta(self.ed, self.pav.id, f), lance) for f in getattr(self.pav, "sapatas", ()) or ()]
            self._topos_fund = [([por_id[i] for i in f.pilares if i in por_id], [tuple(map(float, q)) for q in poli], alt)
                                for f, poli, alt in todas if isinstance(f.pilares, list) and len(poli) >= 3]
        return self._topos_fund

    def _apoio_na_fundacao(self, laje, q, d) -> str | None:
        """D-4281 (OBRA-15, 02-FUND2, FOR0004M.GRE e FOR0004MSE.GRE do TQS V25): a linha da malha que acaba no contorno do bloco
        ou do topo da sapata apoia nele com a G11, como num pilar com as medidas da fundação (a do bloco e da sapata é a do pilar,
        D-4237): RIGID do contorno ao nó d/2 para dentro (251 a 252, 0,15 m = 1,5·h/2) e mola de lance igual ao pé-direito da planta, só o de
        baixo (252: Z = E·0,35·0,30/2,0/4 = 38 740 tf/m, giros 1 582 e 1 162 tf·m). Na planta mais baixa e no bloco, o lance
        fictício de 1 m das vigas (D-2297; HIPÓTESE, sem laje medida ali). Antes a ponta ficava solta, e a laje em balanço ao longo da viga
        torcia só a viga. Só a linha em X ou Y que entra na fundação; a que corre sobre a borda dela segue solta."""
        n = math.hypot(d[0], d[1]) if d is not None else 0.0
        if n <= pg.TOL or abs(d[0] * d[1]) / n ** 2 > INCLINACAO_TOLERADA:
            return None
        passo = [(q[0] + s * 1e-3 * d[0] / n, q[1] + s * 1e-3 * d[1] / n) for s in (1.0, -1.0)]
        for pilares, poli, lance in self._topos_das_fundacoes():
            if not pilares or _distancia_poligono(q, poli) > 1e-6 or \
                    sorted(pg.ponto_no_poligono(x, poli) for x in passo) != sorted((pg.DENTRO, pg.FORA)):
                continue
            pilar = min(pilares, key=lambda p: (math.dist(q, p[1]), p[0].nome))[0]
            origem = ct.OrigemAnalitica(pilar.id, pilar.revisao, "apoio", None, self.k, 1, MOTIVO_LAJE_NA_FUNDACAO)
            no = self.no(q[0], q[1], origem, apoio=f"{laje.id}|{pilar.id}|{ct.arred(q[0])}|{ct.arred(q[1])}")
            self._apoios_g11[(laje.id, ct.arred(q[0]), ct.arred(q[1]))] = no
            if not self.mola_calculada(pilar):
                self.vinculo(no, origem, None)              # articulado: só UZ
                return no
            self._g11_pilar[no] = (pilar, poli)
            self._lance_g11[no] = lance
            g_rot, g_z = self.p("G11_divisores")
            self.vinculo(no, origem, ct.MolaLigacao(
                f"G11: apoio elástico da barra de laje na fundação (divisores {g_rot:g} na rotação e {g_z:g} em Z)", 1.0, g_rot, redmol_z=g_z))
            return no
        return None

    def g7_junto_da_linha(self, pilar, q, d, h: float | None = None) -> str | None:
        """D-1940 (VI.10b3h4, medida no .GRE do TQS V26 da OBRA-8, 06-TIPO): a linha da malha que chega à face do pilar
        a até `grelha_distancia_contorno` (5 cm) do eixo paralelo de uma viga que se apoia nele não ganha G11 próprio: o
        nó da face vai por barra rígida ao nó do apoio G7 dessa viga (P9: nó 629 da face, y = 49,179, RIGID 1151 ao nó
        628 da V507, y = 49,204; P8: 519 → 536 pelo RIGID 1140). As outras linhas da mesma face seguem com o G11 (nós
        518, 497…). Só a viga do outro lado, e a linha fora do eixo dela: a que chega correndo sobre a viga e a que
        prolonga o próprio eixo (a borda da sacada da T.10, D-1937, não medida nesta regra) seguem com o G11. None
        quando não há essa viga, com o critério `grelha_laje_no_g7_da_viga` desligado ou sem direção. Só fora da
        treliçada: a vigota a 3 cm do eixo da viga do outro lado do pilar para na face com
        o G11 no .GRE do TQS V22 da OBRA-9 (D-1976); a regra foi medida na nervurada bidirecional.
        D-2032 (VI.10b3o5): só na nervurada (critério 1, padrão). Na MACIÇA o .GRE do TQS V26 dá ao nó da face a mola
        própria (RIGID ao nó restrito a 7–9 cm dentro da face), mesmo a 1,7 cm do eixo da viga que chega pelo outro
        lado: 7 de 7 casos da Cobertura da OBRA-2 (P42: nó 2089 → RIGID 3006 → nó 2125, não ao G7 2057) e 3 de 3 da
        Superior/Cobertura da OBRA-1. 2 volta à regra em todas as lajes (como na D-1940)."""
        valor = self.p("grelha_laje_no_g7_da_viga")
        if d is None or valor < 0.5:
            return None
        if valor < 1.5 and getattr(self, "_nerv", None) is None:
            return None          # maciça: D-2032 (TQS V26, OBRA-2 e OBRA-1: G11 próprio na face)
        if (getattr(self, "_nerv", None) or {}).get("trelicada"):
            return None          # vigota da treliçada: D-1976 (TQS V22, OBRA-9: a 3 cm do eixo para na face, G11)
        n = math.hypot(d[0], d[1])
        if n <= pg.TOL:
            return None
        u = (d[0] / n, d[1] / n)
        poli = poli_do(self.pilares, pilar)
        lado_laje = [r for r in ((q[0] + 0.05 * u[0], q[1] + 0.05 * u[1]), (q[0] - 0.05 * u[0], q[1] - 0.05 * u[1]))
                     if pg.ponto_no_poligono(r, poli) == pg.FORA]
        # D-1941: o nó G7 tem de ficar, ao longo da linha, a até d = `grelha_g11_fator_espessura` · h da face (o
        # comprimento do pilar fictício do G11; no P9 da OBRA-8, 0,195 ≤ 0,30). A linha do centro da célula y = 51,314
        # chega à alma do P8 a 3 cm do eixo da V219, cujo G7 fica na ponta da aba, 0,80 m adiante: no .GRE ela tem
        # mola própria (nó 439)
        alcance = math.inf
        if h is not None and h > pg.TOL:
            alcance = self.p("grelha_g11_fator_espessura") * h
        melhor = None
        for no, p, t, eixo, b in getattr(self, "_g7_pilar", {}).get(pilar.id, ()):
            if abs((p[0] - q[0]) * u[0] + (p[1] - q[1]) * u[1]) > alcance + 1e-6:
                continue                                # G7 além do pilar fictício do G11
            nt = math.hypot(t[0], t[1])
            if nt <= pg.TOL or abs(u[0] * t[1] - u[1] * t[0]) / nt > 1e-3:
                continue                                # só a viga paralela à linha
            if any(pg.distancia_ponto_segmento(r, a, c) <= b / 2 + 1e-6
                   for r in lado_laje for a, c in zip(eixo, eixo[1:])):
                continue                                # a linha chega correndo sobre a viga
            dist = abs((p[0] - q[0]) * u[1] - (p[1] - q[1]) * u[0])     # do eixo da viga à linha
            if 1e-3 < dist <= self.dmin + 1e-6 and (melhor is None or dist < melhor[0]):
                melhor = (dist, no)
        return melhor[1] if melhor else None

    def espessura_da_laje(self, laje) -> float | None:
        """Espessura (m) da laje na planta desta grelha, guardada por laje."""
        cache = self.__dict__.setdefault("_espessuras", {})
        if laje.id not in cache:
            try:
                cache[laje.id] = float(pt.ler(laje, self.pav.id, self.k).espessura)
            except Exception:                         # noqa: BLE001 (sem a leitura, sem limite)
                cache[laje.id] = None
        return cache[laje.id]

    def laje_no_g7(self, laje, q, origem_no, g7) -> str:
        """D-1940: nó da laje na face do pilar ligado por elo rígido ao nó G7 da viga (`g7_junto_da_linha`)."""
        no = self.no(q[0], q[1], origem_no)
        if no == g7:
            return no
        origem = (ct.OrigemAnalitica(laje.id, laje.revisao, "trecho_rigido", None, self.k, 1, "laje_no_g7_da_viga"),)
        self.barras.append(ct.BarraAnalitica(ct.id_curto("B", "elo_rigido", no, g7), "elo_rigido", no, g7,
                                             (0.0, 0.0, 1.0), "", "", self.p("P17_formulacao"), LIVRE, LIVRE, None,
                                             None, None, None, (), "", origem))
        return no

    def _corda_no_pilar(self, q, u, poli) -> float | None:
        """t da outra ponta da corda do pilar na linha que passa por q (ponto do contorno) na direção u; None se a linha
        só encosta no canto. D-2534 (VI.11b2b; FOR0003M.GRE do Tipo 1 do EST-OP-PROTENDIDAS-19, TQS V25): a linha que
        corre exatamente sobre a face do pilar também o atravessa. P8 40 × 105 em (24; 8), linha x = 23,80 = face: os
        nós dos dois cantos, (23,80; 7,475) e (23,80; 8,525), vão por RIGID ao apoio da viga no centroide, e entre eles
        há barra RIGID; antes, cada canto tinha a mola própria do G11. Só com laje do lado de fora da face, como no
        caso medido: na face sobre o bordo livre da laje a linha não tem laje de lado nenhum e sai ali. Critério
        `grelha_linha_na_face_atravessa_pilar`."""
        na_face = self.p("grelha_linha_na_face_atravessa_pilar") >= 0.5
        for borda in (False, True) if na_face else (False,):
            for t0, t1 in _dentro(q, u, poli, borda=borda):
                if t1 - t0 > pg.TOL and (abs(t0) <= 1e-6 or abs(t1) <= 1e-6):
                    if borda and not self._laje_fora_da_face(q, u, 0.5 * (t0 + t1), poli):
                        continue
                    return t1 if abs(t0) <= 1e-6 else t0
        return None

    def _laje_fora_da_face(self, q, u, t, poli) -> bool:
        """D-2534: há laje a 5 cm da face do pilar, do lado de fora, no ponto t da linha que corre sobre ela."""
        x = (q[0] + t * u[0], q[1] + t * u[1])
        lados = [(x[0] - s * 0.05 * u[1], x[1] + s * 0.05 * u[0]) for s in (1.0, -1.0)]
        return any(pg.ponto_no_poligono(p, poli) == pg.FORA and self._laje_no_ponto(p) for p in lados)

    def linha_atravessa_pilar(self, pilar, poli, q, d, sem_trelicada: bool = False) -> bool:
        """D-1931 (VI.10b3j, hipótese medida): a linha da malha que chega à face do pilar em q ATRAVESSA o pilar e sai
        na face oposta para laje desta planta. No .GRE do TQS V26 o G11 só age na barra que termina no pilar; a linha
        que o atravessa para nas duas faces e chega por barras rígidas a um nó no centroide (Z preso, giros do pilar
        inteiro), também no pilar com viga: OBRA-2, Cobertura, P29 40 × 50 com a VPROT101 passando dentro dele (linha
        x = 14,35, nós 1667 e 1694 ligados ao 1693 «E E R», FOR0004M.GRE); OBRA-11, Superior, P7 35 × 80 com a
        VPROT102 (linha x = 0, nós 1616 e 1617 ligados ao 1583 «E E R», FOR0004M.GRE). Com o G11 por face, a laje
        apoiada no pilar por molas de divisor 4 em Z não segura a viga que passa a 18 cm dela, e a viga recebe a carga
        que no TQS a laje leva ao pilar (VPROT101: Estructo ~800 kN × TQS ~600 kN). É a regra da D-1070 estendida ao
        pilar com viga; só no vínculo «Conforme critérios», com o critério `grelha_linha_atravessa_pilar_no_centroide` e,
        como a D-1070, na laje maciça (e na nervurada com o pilar no capitel, D-1072): no Mod-Padrão do TQS V22 a
        nervurada de 0,25 que atravessa um pilar de 0,40 tem uma mola G11 em cada face (D-186).
        A linha que a faixa de uma viga corta dentro do pilar não o atravessa (P29, y = 11,55: G11 no nó 1668 do TQS).
        D-3016 (FOR0014M.GRE da OBRA-7, TQS V26: 21 linhas no P1, P2, P17 e P18): a viga que ACABA dentro do pilar não corta a
        linha, e basta a laje passar da face oposta (9 mm no P1, y = 22,822). Ela é flexível do apoio à face e ganha nó em cada
        linha que a cruza (V601 no P1: apoio em x = 25,835 e nó em 25,885, na faixa maciça).
        Só onde nenhuma outra viga PASSA pelo pilar: na TRANS-5 (FOR0005M.GRE, P12, P13 e P14) a V6, a V7 e a V8 acabam no pilar em cima da
        V2, que segue, e a linha y = 11,90 para nas duas faces, com o G11.
        Saída: além da face oposta, laje desta planta (fora de furo e abertura) e fora da faixa das vigas que não acabam no pilar.
        Só no pilar com viga desta planta (os dois casos medidos): o pilar sem viga segue a D-1070 no meio da laje e o
        G11 na borda (pilar de borda de laje lisa atravessado pela linha paralela à borda: não medido)."""
        if self.p("grelha_linha_atravessa_pilar_no_centroide") < 0.5:
            return False
        if not sem_trelicada and not self._viga_no_pilar(pilar, poli):
            return False              # sem viga: D-1070 (no meio da laje) ou G11 (borda); D-2125: P16 da OBRA-8 também

        if self.leitura.get(pilar.id, pilar).vinculo != "Conforme critérios":
            return False
        n = math.hypot(d[0], d[1])
        if n <= pg.TOL:
            return False
        u = (d[0] / n, d[1] / n)
        corda = self._corda_no_pilar(q, u, poli)
        if corda is None:
            return False                  # a linha só encosta no canto (ou corre sobre a face, com a D-2534 desligada)
        if (id(poli), *_chave_da_linha(q, u)) in self._passa_junto:
            return True                   # D-3891: passa também pela viga junto da face
        lado = 1.0 if corda > 0 else -1.0
        if self._viga_logo_alem_do_pilar(q, u, corda, lado):
            return True
        t_a, t_b = sorted((0.0, corda))
        na_viga = self._linha_na_viga(q, u)
        passa = self._viga_passa_pelo_pilar(poli)
        na_malha = sem_trelicada and self._cruza_a_viga_que_passa()
        saida = 0.05 if passa else SAIDA_DO_PILAR
        acaba = lambda eixo: not passa and any(pg.ponto_no_poligono(e, poli) != pg.FORA for e in (eixo[0], eixo[-1]))    # noqa: E731
        for _v, _r, eixo_v, fx in self.faixas:      # viga dentro do pilar cortando a linha (P29 × y = 11,55): G11
            if acaba(eixo_v):                       # D-3016: a que acaba no pilar não corta
                continue
            if na_malha and self._entra_e_sai(eixo_v, poli):    # D-4287: a linha ganha nó no eixo dela
                self._cruza_passante.add(pilar.id)
                continue
            for f in fx:
                if id(f) in na_viga:                # D-2122: a viga ao longo da qual a linha corre (D-2121) não corta
                    continue
                if any(min(t1, t_b) - max(t0, t_a) > pg.TOL for t0, t1 in _dentro(q, u, f, borda=False)):
                    return False
        fora = (q[0] + (corda + lado * saida) * u[0], q[1] + (corda + lado * saida) * u[1])
        if pg.ponto_no_poligono(fora, poli) != pg.FORA:
            return False
        # D-2122: a linha da nervurada que corre dentro da viga (D-2121) atravessa o pilar como a da maciça
        # D-2125 (`sem_trelicada`): na nervurada, qualquer laje desta planta que não seja treliçada (D-1974)
        lajes, aberturas = self._regioes_de_laje(so_macicas=not na_viga and not sem_trelicada,
                                                 sem_trelicada=sem_trelicada)
        if any(pg.ponto_no_poligono(fora, v) != pg.FORA for v in aberturas):
            return False
        # D-1974 (OBRA-9, Superior, P7 14 × 30 na V de 14 cm; FOR0004M.GRE do TQS V22): do outro lado do pilar a laje
        # precisa CONTINUAR a linha, ou seja, ser maciça (a malha das maciças é a mesma, G5). Com uma treliçada do outro
        # lado (vigotas próprias, a linha não segue) o TQS para a linha na face e põe o G11 (nó 2287, RIGID 0,06 da face).
        if not any(pg.ponto_no_poligono(fora, c) != pg.FORA and all(pg.ponto_no_poligono(fora, f) == pg.FORA for f in fs)
                   for c, fs in lajes):
            return False
        if na_viga:
            return True
        folga = self.p("grelha_folga_laje_viga")

        def no_pilar(a, b):                         # D-3016: o ponto do eixo mais perto da saída, na viga que acaba no pilar, está dentro dele
            L2 = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2
            t = min(1.0, max(0.0, ((fora[0] - a[0]) * (b[0] - a[0]) + (fora[1] - a[1]) * (b[1] - a[1])) / L2))
            return pg.ponto_no_poligono((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])), poli) != pg.FORA
        return not any(pg.distancia_ponto_segmento(fora, a, b) <= r.b / 2 + folga + pg.TOL and not (acaba(eixo) and no_pilar(a, b))
                       and not (na_malha and self._entra_e_sai(eixo, poli))
                       for _v, r, eixo in self.vigas for a, b in zip(eixo, eixo[1:]) if math.dist(a, b) > pg.TOL)

    def _viga_passa_pelo_pilar(self, poli) -> bool:
        """D-3016: alguma viga da planta entra e sai do pilar `poli` (as duas pontas do eixo fora dele), ou acaba nele uma rampa com nós
        separados dos da viga plana (D-2998: os dois apoios ficam no mesmo ponto da planta, e a linha não liga um ao outro), ou, no
        Modelo IV, só há laje maciça em volta (V904 no P705 da OBRA-8, FOR0011M.GRE do TQS V26: as linhas y = 49,35 a 50,75 param nas faces,
        sem nó na viga; na nervurada da mesma obra e na maciça do Modelo VI, TELHADO da OBRA-7, elas atravessam)."""
        if self.ed.modelo_estrutural != "VI" and self._so_macica_em_volta(poli):
            return True
        for v, _r, eixo in self.vigas:
            if any(pg.ponto_no_poligono(e, poli) != pg.FORA for e in (eixo[0], eixo[-1])):
                if v.id in self._rampas_separadas:
                    return True
                continue
            if self._entra_e_sai(eixo, poli):
                return True
        return False

    @staticmethod
    def _entra_e_sai(eixo, poli) -> bool:
        """O eixo da viga passa pelo pilar com as duas pontas fora dele."""
        if any(pg.ponto_no_poligono(e, poli) != pg.FORA for e in (eixo[0], eixo[-1])):
            return False
        return any(t1 - t0 > pg.TOL for a, b in zip(eixo, eixo[1:]) if (L := math.dist(a, b)) > pg.TOL
                   for t0, t1 in _dentro(a, ((b[0] - a[0]) / L, (b[1] - a[1]) / L), poli, borda=True, lim=(0.0, L)))

    def _cruza_a_viga_que_passa(self) -> bool:
        """D-4287 (FOR0005M.GRE da OBRA-6, P3 com a V208): na nervurada bidirecional do Modelo VI a linha que atravessa o pilar cruza também
        a viga que PASSA por ele, com nó no eixo dela. Na maciça ela para nas duas faces (D-1931 e D-3016)."""
        nv = self._nerv or {}
        return self.ed.modelo_estrutural == "VI" and bool(nv) and not nv.get("trelicada") and nv.get("pontas_uni") is None \
            and bool((self._macico or {}).get("todas"))

    def _viga_logo_alem_do_pilar(self, q, u, corda, lado) -> bool:
        """D-1975 (hipótese medida num par, OBRA-9, Superior, P26 circular de 40 cm; FOR0004MSE.GRE do TQS V22): a linha
        que chega à face do pilar e, do outro lado dele, encontra o EIXO de uma viga fora do pilar (a menos de meia
        largura da face de saída) ATRAVESSA o pilar: a linha x = 8,00 vem da laje por +y, entra na face y = −4,19 (nó 71,
        RIGID ao centro 57, sem mola) e sai a 2,2 cm do eixo da V207 (b = 19), onde o toco da viga ao pilar leva o G11
        (nó 43). Na mesma planta a linha y = −4,40, que vem da laje por −x com a V211 a 2,8 cm além da face oposta, para
        na face com o G11 (nó 45): o TQS só atravessa com a viga do lado de coordenada MENOR (a linha da malha nasce no
        eixo da viga e segue no sentido crescente). Só com o critério `grelha_laje_no_pilar_antes_da_viga` (D-1972);
        o toco de 2 cm da viga ao pilar com o G11 não é gerado (a viga já chega ao pilar pelo eixo)."""
        if self.p("grelha_laje_no_pilar_antes_da_viga") < 0.5:
            return False
        if u[0] * lado + u[1] * lado > 0.0:          # saída no sentido crescente: G11 na face (nó 45 do TQS)
            return False
        for _v, r, eixo in self.vigas:
            for a, b in zip(eixo, eixo[1:]):
                t = _corte_reta(q, u, a, b)
                if t is not None and 1e-4 < (t - corda) * lado <= r.b / 2 + pg.TOL:
                    return True
        return False

    def no_centroide_sem_viga(self, pilar, poli) -> bool:
        """D-1070 (R4 da ponte, .GRE do Piso 1 do EST-TESTE-VALIDACAO no TQS V26): o pilar no meio da laje lisa, sem
        viga desta planta encostando nele, recebe a laje num nó só no centroide (Z preso, giros do pilar inteiro), com
        barras rígidas das faces até ele, como o G11 desligado (D-94); o apoio G11 por face (D-186) fica para o pilar
        com viga. Com um apoio por face, a linha da malha que passa fora do eixo do pilar (a malha de 35 cm não passa
        pelo centroide) deixa a reação dela fora do eixo e a transferência a leva ao pilar com o momento F·e, que não
        existe no TQS. Só no vínculo «Conforme critérios» e com o critério `grelha_pilar_sem_viga_no_centroide`."""
        if self.p("grelha_pilar_sem_viga_no_centroide") < 0.5:
            return False
        if self.leitura.get(pilar.id, pilar).vinculo != "Conforme critérios":
            return False
        cache = self.__dict__.setdefault("_sem_viga", {})
        if pilar.id not in cache:
            folga = self.p("grelha_folga_laje_viga")
            cache[pilar.id] = not any(pg.se_sobrepoem(_faixa(a, b, r.b + 2.0 * folga), poli)
                                      for _v, r, eixo in self.vigas for a, b in zip(eixo, eixo[1:])
                                      if math.dist(a, b) > pg.TOL) and self._cercado_de_laje(poli)
        return cache[pilar.id]

    def _pilar_central(self, laje, pilar, poli) -> bool:
        """O pilar recebe esta laje no nó do centroide pela regra D-1070 (G11 ligado, laje maciça, pilar sem viga no
        meio da laje); é o mesmo teste de `apoio_no_pilar`."""
        return self.modo_apoio(pilar)[1] and self._regra_do_centroide(laje, poli) and self.no_centroide_sem_viga(pilar, poli)

    def _linha_na_viga(self, q, d, afastada: bool = False) -> set[int]:
        """D-2122: faixas das vigas paralelas dentro das quais corre a linha da malha que passa por q na direção d
        (D-2121); vazio nas outras linhas. `afastada`: só as vigas cujo eixo fica a mais de `grelha_distancia_contorno`
        (5 cm) da linha; mais perto vale a D-1940 (FOR0006M.GRE da OBRA-8: a y = 49,1794, 2,5 cm do eixo da V313,
        atravessa o P8 com as duas faces no nó do G7 da viga, 1949, «EEEEEE»; a x = 25,1355, 8,2 cm do eixo da V325,
        vai ao nó do centroide do P3, 3170, «EEREEE»)."""
        if d is None or getattr(self, "_macico", None) is None:
            return set()
        if abs(d[0]) <= 1e-9:
            direcao, c = "y", self._coord_da_linha("y", q[0])
        elif abs(d[1]) <= 1e-9:
            direcao, c = "x", self._coord_da_linha("x", q[1])
        else:
            return set()
        ids = self.viga_ao_longo_da_celula(direcao, c)
        if not afastada or not ids:
            return ids
        k = 0 if direcao == "y" else 1
        dist = self.p("grelha_distancia_contorno")
        return {id(poli) for _v, _r, eixo, fx in self.faixas
                for (a, b), poli in zip([(a, b) for a, b in zip(eixo, eixo[1:]) if math.dist(a, b) > pg.TOL], fx)
                if id(poli) in ids and abs(c - a[k]) > dist + pg.TOL}

    def _coord_da_linha(self, direcao, v) -> float:
        """A coordenada da linha guardada na malha (fixas da célula ou nervura) mais próxima de v."""
        nv = self._nerv or {}
        cands = [c for (dd, c) in self._macico["fixas"] if dd == direcao]
        e, o = nv.get("intereixo", {}).get(direcao, 0.0), nv.get("origem", {}).get(direcao, 0.0)
        if e > 0.0:
            cands.append(o + round((v - o) / e) * e)
        return min(cands, key=lambda c: abs(c - v), default=v) if cands and min(abs(c - v) for c in cands) < 1e-6 \
            else v

    def _regra_do_centroide(self, laje, poli) -> bool:
        """D-1070 na laje lisa maciça (Piso 1 do EST-TESTE-VALIDACAO) e, K.3d5c (D-1072), na nervurada com o pilar
        dentro de um capitel (Piso 2 do EST-CT-D4-P2: o .GRE liga as barras do capitel ao nó do centroide, apoiado com
        as molas à rotação, e plastifica a ponta com I/40 sobre a inércia do capitel). Pilar de nervurada fora de
        capitel segue com o G11 (caso não medido)."""
        r = pt.ler(laje, self.pav.id, self.k)
        if r.tipo == "Maciça":
            return True
        n = getattr(r, "nervura", None)
        if r.tipo != "Nervurada" or n is None or not getattr(n, "capiteis", None):
            return False
        c = pg.centroide(poli)
        return any(len(cap) >= 3 and pg.ponto_no_poligono(c, [tuple(map(float, q)) for q in cap]) == pg.DENTRO
                   for cap in n.capiteis)

    def _regioes_de_laje(self, so_macicas: bool = False, sem_trelicada: bool = False):
        """(lajes desta planta e nível como (contorno, furos), aberturas), guardadas na primeira chamada; `so_macicas`
        deixa só as lajes maciças (D-1974); `sem_trelicada`, todas menos as treliçadas (D-2125)."""
        chave = "_regioes_laje_macicas" if so_macicas else ("_regioes_laje_sem_trelicada" if sem_trelicada else
                                                             "_regioes_laje")
        regioes = self.__dict__.get(chave)
        if regioes is None:
            aberturas = [[tuple(map(float, q)) for q in pt.ler(a, self.pav.id, self.k).contorno]
                         for a in self.pav.aberturas]
            regioes = []
            for laje in self.pav.lajes:
                r = pt.ler(laje, self.pav.id, self.k)
                if rampas.nivel_na_grelha(r, self._das_rampas) != self.nivel or len(r.contorno) < 3:
                    continue
                if so_macicas and r.tipo != "Maciça":
                    continue
                if sem_trelicada and r.tipo == "Treliçada":
                    continue
                furos = [[tuple(map(float, q)) for q in f] for f in r.furos if len(f) >= 3]
                regioes.append(([tuple(map(float, q)) for q in r.contorno], furos))
            regioes = (regioes, [a for a in aberturas if len(a) >= 3])
            self.__dict__[chave] = regioes
        return regioes

    def _cercado_de_laje(self, poli) -> bool:
        """O pilar está no meio da laje: logo fora do meio de cada face (5 cm) há laje desta planta, fora de furo e de
        abertura. É o caso medido (as linhas atravessam o pilar e o TQS as liga ao centroide por barras rígidas); na
        borda livre, onde a linha termina no pilar, o G11 do TQS dá apoio próprio à barra (resposta da ponte de
        30/11/2026, LAJEPLAN L23), e o G11 continua."""
        lajes, aberturas = self._regioes_de_laje()
        sentido = 1.0 if pg.area_assinada(poli) > 0 else -1.0
        for a, b in zip(poli, poli[1:] + poli[:1]):
            L = math.dist(a, b)
            if L <= pg.TOL:
                continue
            nx, ny = (b[1] - a[1]) / L * sentido, -(b[0] - a[0]) / L * sentido     # normal para fora (anti-horário)
            q = ((a[0] + b[0]) / 2 + 0.05 * nx, (a[1] + b[1]) / 2 + 0.05 * ny)
            if pg.ponto_no_poligono(q, poli) != pg.FORA:
                return False
            if any(pg.ponto_no_poligono(q, v) != pg.FORA for v in aberturas):
                return False
            if not any(pg.ponto_no_poligono(q, c) != pg.FORA and all(pg.ponto_no_poligono(q, f) == pg.FORA for f in fs)
                       for c, fs in lajes):
                return False
        return True

    def unir_nos_nos_apoios_g11(self) -> None:
        """K.3d1 (D-91; achado do K.6): a linha da malha que corre sobre a face de um pilar cruza, no ponto em que outra
        linha da mesma laje chega à face, o nó de apoio G11 dessa outra. O nó comum da laje ali passa a ser o próprio
        nó de apoio (as barras que passavam por ele vão para o apoio). Só esse caso: cruzamento sem linha chegando à
        face (canto do pilar) e nó de viga ou de toco G12 não mudam."""
        troca = {}
        for (laje_id, x, y), apoio in sorted(self._apoios_g11.items()):
            comum = ct.id_curto("N", x, y, ct.arred(self.z), CORPO, "")
            if comum not in self.nos:                 # K.3d6b: o ponto pode ter sido fundido a um nó a menos da precisão
                comum = self._no_proximo(x, y, "") or comum
            d = self.nos.get(comum)
            if d is None or not d["origem"] or any(o.elemento_id != laje_id or o.motivo != "laje" for o in d["origem"]):
                continue
            troca[comum] = apoio
            for o in d["origem"]:
                if o not in self.nos[apoio]["origem"]:
                    self.nos[apoio]["origem"].append(o)
        if not troca:
            return
        novas = []
        for b in self.barras:
            if b.no_i not in troca and b.no_j not in troca:
                novas.append(b)
                continue
            ni, nj = troca.get(b.no_i, b.no_i), troca.get(b.no_j, b.no_j)
            ident = ct.id_curto("B", b.tipo, [(o.elemento_id, o.ocorrencia, o.motivo) for o in b.origem], ni, nj)
            novas.append(replace(b, id=ident, no_i=ni, no_j=nj))
        self.barras = novas
        for comum in troca:
            del self.nos[comum]
            # D-3892 (pilar 20 × 60 a 45° com a malha cruzando no meio da face): o nó comum podia ter o G11 da linha que
            # cruza (`_g11_na_face`); as duas linhas chegam agora ao mesmo nó, com um apoio só
            if self._g11_pilar.pop(comum, None) is not None:
                self.vinculos.pop(ct.id_curto("V", comum), None)

    def molas_g11(self) -> None:
        """S.3c-1 (D-186): molas do apoio G11 (laje no pilar, apoio independente por barra) como o TQS V22 as grava no
        .GRE do Mod-Padrão (Cobertura e Tipo; hipótese medida, o CT-D1 confirma). A barra de laje para na face; um
        trecho rígido leva da face a um nó a d/2 dentro do pilar (d = corda do pilar na direção da barra); ali, a mola
        de um pilar fictício de largura b (a largura tributária da barra; na nervurada, a alma, D-1077) e comprimento d, com o lance de cima tomado
        igual ao de baixo quando o pilar continua (Σ = 2/L; na Cobertura, com lance de cima de 2,3 m, o .GRE usa 2/2,8)
        e só o de baixo no topo do pilar (Σ = 1/L, seis apoios de topo na Cobertura):
        - giro em torno do eixo da barra: 4·E·(d·b³/12)·Σ/div_rot; flexão: 4·E·(b·d³/12)·Σ/div_rot;
        - Z: E·b·d/L/div_z (divisores G11, 4 e 4).
        CT-D1-0 (.GRE do Tipo e da Cobertura, D-186): d = mín(corda; 1,5·h), h a altura da barra de laje (0,18 = 1,5 ×
        0,12 em pilares de 0,20 a 0,30; no Mod-Padrão, 0,375 = 1,5 × 0,25 num pilar de 0,40 com LEPMOL 1, então o 1,5
        não é o LEPMOL). Quando o limite age, cada face tem o seu nó e a sua mola, sem ligação entre elas.
        A mola vai ao nó da face com o braço rígido r (face → meio) levado para ela, K_face = Tᵀ·K_meio·T, com
        w_meio = w_face + θx·r_y − θy·r_x (corpo rígido, Beer e Johnston). A linha que atravessa o pilar (as duas
        faces na mesma reta) tem um nó só no .GRE: aqui, um elo rígido entre as faces e uma mola só, na face de menor
        coordenada, com b = média das duas larguras (no .GRE as duas eram iguais). Sem lance abaixo, seção que varia,
        barra fora de X e Y ou nó sem uma barra chegando: a mola fica sem fórmula (aviso; o solver bloqueia)."""
        chegada = {}
        saindo: dict[str, list] = {}
        for b in self.barras:
            if b.tipo == "grelha_laje":
                saindo.setdefault(b.no_i, []).append(b)
                saindo.setdefault(b.no_j, []).append(b)
        for no, (pilar, poli) in sorted(self._g11_pilar.items()):
            v = self.vinculos.get(ct.id_curto("V", no))
            if v is None or v.mola_regra is None or v.mola_regra.coeficientes:
                continue
            a = self.nos[no]["xyz"][:2]
            achadas, rente, atravessam = [], [], []
            for b in self.barras:
                if b.tipo != "grelha_laje" or no not in (b.no_i, b.no_j):
                    continue
                o = self.nos[b.no_j if b.no_i == no else b.no_i]["xyz"][:2]
                L = math.dist(a, o)
                if L <= pg.TOL:
                    continue
                t = ((a[0] - o[0]) / L, (a[1] - o[1]) / L)
                if pg.ponto_no_poligono(o, poli) != pg.FORA and b.origem[0].motivo.endswith("_pilar"):
                    atravessam.append((-t[0], -t[1]))
                    continue                             # trecho da malha dentro do pilar (ou na face dele): não chega a ele
                k = 0 if abs(t[0]) >= abs(t[1]) else 1
                if 1e-6 < abs(t[1 - k]) and L * abs(t[1 - k]) < self.precisao:
                    # D-2934: a barra curta (2 cm) cuja outra ponta se fundiu a um nó a menos da precisão segue no eixo da linha dela
                    t = (math.copysign(1.0, t[0]), 0.0) if k == 0 else (0.0, math.copysign(1.0, t[1]))
                lugar = pg.ponto_no_poligono((a[0] + 1e-4 * t[0], a[1] + 1e-4 * t[1]), poli)
                if lugar == pg.FORA and pg.ponto_no_poligono((a[0] - 1e-4 * t[0], a[1] - 1e-4 * t[1]), poli) == pg.BORDA:
                    # LP.9 (D-504 estendida, D-1272): a barra corre sobre a face e TERMINA no canto do pilar (laje rente
                    # à face, a linha da malha na face lateral; o P8 do EST-LAJE-PROT): a face fica atrás do nó, então
                    # é «rente» com a corda medida para trás, ao longo da face
                    t, lugar = (-t[0], -t[1]), pg.BORDA
                if lugar != pg.FORA:
                    h = dict(self.secoes[b.secao_id].dimensoes).get("h", 0.0) if b.secao_id in self.secoes else 0.0
                    (achadas if lugar == pg.DENTRO else rente).append((t, self._largura_g11(b, no, saindo), h))
            # L.10n5 (D-504, hipótese): laje rente à face do pilar sem viga de contorno; a barra da borda corre SOBRE a
            # face do pilar (não entra nele). Só quando nenhuma barra entra: a mesma mola, com a corda medida ao longo
            # da face (a borda do pilar conta como dentro).
            sobre_a_face = not achadas and len(rente) == 1
            if sobre_a_face:
                achadas = rente
            if not achadas and len(rente) == 2 and self._canto_reentrante(a, rente):
                # VI.11a2 (D-2232; FOR0005M.GRE do TQS V26 na obra-padrão, P8 30 × 50 do Tipo entre a V5 e a V7):
                # o nó cai no canto do pilar e as DUAS linhas da malha que correm sobre as faces chegam a ele, nenhuma
                # entrando. O TQS liga o canto a dois trechos rígidos de d/2 = 0,09, um ao longo de cada face (na
                # direção em que a barra chega), cada um com a sua mola G11 completa (b = 0,35, d = 0,18; os mesmos
                # 1151 / 304,4 / 14 090 dos nós do meio das faces). Trecho rígido com mola na ponta = a mola levada
                # ao canto (K_face = Tᵀ·K_meio·T, como no caso de uma barra), então as duas somam no mesmo nó.
                partes = []
                medidas = []
                for t, largura, h in rente:
                    largura = self._largura_g11_faixa_macica(no, a, t, poli, largura)
                    corda = next((t1 for t0, t1 in _dentro(a, t, poli, borda=True) if abs(t0) <= NO_NA_FACE), 0.0)
                    if corda <= pg.TOL:
                        break
                    d = min(corda, self.p("grelha_g11_fator_espessura") * h) if h > pg.TOL else corda
                    coef = self._coef_g11(pilar, t, largura, d, self._lance_g11.get(no))
                    if not coef:
                        break
                    partes.append(coef)
                    medidas.append(self._medida_g11)
                else:
                    soma: dict[tuple[str, str], float] = {}
                    for coef in partes:
                        for g1, g2, k in coef:
                            soma[(g1, g2)] = soma.get((g1, g2), 0.0) + k
                    self.vinculos[v.id] = replace(v, restricoes=(False,) * 6, mola_regra=replace(
                        v.mola_regra, coeficientes=tuple((g1, g2, k) for (g1, g2), k in soma.items()),
                        material_id=self.material, medidas_g11=tuple(medidas)))
                    continue
            if len(achadas) == 2 and abs(achadas[0][0][0] * achadas[1][0][0] + achadas[0][0][1] * achadas[1][0][1]) < 1e-6:
                # D-3856 (HIPÓTESE medida num pilar só, FOR0004M.GRE e FOR0005M.GRE do TQS V25 na OBRA-6, P7 19 × 40 girado de 27°):
                # duas linhas perpendiculares da malha entram pelo mesmo nó, junto da quina do pilar girado. O TQS põe uma mola só, a
                # da linha que corta o pilar (d = 0,41, k_z = E·b·d/L/4); a que só raspa a quina (0,07, `CORDA_DA_QUINA` da outra) não
                # ganha mola. Com cordas parecidas não há medida: segue sem fórmula
                cordas = [max((t1 for t0, t1 in _dentro(a, x[0], poli, borda=False) if abs(t0) <= NO_NA_FACE), default=0.0)
                          for x in achadas]
                if min(cordas) <= CORDA_DA_QUINA * max(cordas):
                    self.aviso("K3-G11-QUINA", f"{pilar.nome}: duas linhas da malha no mesmo nó da face, uma só na quina do pilar; mola "
                               "G11 da que corta o pilar (hipótese D-3856)", pilar.id)
                    achadas = [achadas[cordas.index(max(cordas))]]
                else:
                    # D-4289: a linha que atravessa o pilar já se liga ao centro dele pela malha de dentro (D-2125) e não tem mola G11: a mola é
                    # só da que para na face
                    param = [x for x in achadas if not any(x[0][0] * d[0] + x[0][1] * d[1] > 0.999 for d in atravessam)]
                    if len(param) == 1:
                        achadas = param
                    elif len(param) == 2 and min(cordas) > pg.TOL:
                        # as duas param na face (HIPÓTESE): cada uma com a sua mola, como as duas do canto (D-2232) e como seriam com os
                        # cruzamentos a 1 cm um do outro, em dois nós
                        self.aviso("K3-G11-DUAS-LINHAS", f"{pilar.nome}: duas linhas da malha param no mesmo nó da face; uma mola G11 para "
                                   "cada uma, somadas nele (hipótese D-4289)", pilar.id)
                        for i, ((t, largura, h), corda) in enumerate(zip(achadas, cordas)):
                            chegada[(no, i)] = (pilar, poli, a, t, self._largura_g11_faixa_macica(no, a, t, poli, largura), corda, h)
                        continue
            if len(achadas) > 1 and all(any(x[0][0] * d[0] + x[0][1] * d[1] > 0.99 for d in atravessam) for x in achadas) and \
                    any(b.tipo == "elo_rigido" and no in (b.no_i, b.no_j) for b in self.barras):
                # D-4289: as duas atravessam (a barra curta fundida a um nó a menos da precisão chega um pouco torta); o nó já está preso ao
                # centro do pilar pelo elo da malha de dentro, sem mola na face
                del self.vinculos[v.id]
                continue
            if len(achadas) != 1:
                self.aviso("K3-G11-SEM-REGRA", f"{pilar.nome}: apoio G11 sem uma barra de laje entrando no pilar; "
                           "mola sem fórmula conferida (D-186), o solver bloqueia", pilar.id)
                continue
            t, largura, h = achadas[0]
            largura = self._largura_g11_faixa_macica(no, a, t, poli, largura)
            trechos = _dentro(a, t, poli, borda=sobre_a_face)
            corda = next((t1 for t0, t1 in trechos if abs(t0) <= NO_NA_FACE), 0.0)
            if corda <= pg.TOL:
                self.aviso("K3-G11-SEM-REGRA", f"{pilar.nome}: apoio G11 sem corda do pilar na direção da barra; mola "
                           "sem fórmula conferida (D-186), o solver bloqueia", pilar.id)
                continue
            chegada[(no, 0)] = (pilar, poli, a, t, largura, corda, h)
        feitos = set()
        molas: dict[str, list] = {no: [] for no, _i in chegada}           # nó → (coeficientes, medidas) de cada linha que entra por ele
        for chave, (pilar, poli, a, t, largura, corda, h) in sorted(chegada.items(), key=lambda x: (x[1][2], x[0])):
            if chave in feitos:
                continue
            feitos.add(chave)
            no = chave[0]
            d = min(corda, self.p("grelha_g11_fator_espessura") * h) if h > pg.TOL else corda
            fim = (a[0] + corda * t[0], a[1] + corda * t[1])
            par = None if d < corda - 1e-6 else next(
                (n for n, c in sorted(chegada.items()) if n not in feitos and c[0].id == pilar.id
                 and math.dist(c[2], fim) <= 1e-4 and c[3][0] * t[0] + c[3][1] * t[1] < -1 + 1e-9
                 and min(c[5], self.p("grelha_g11_fator_espessura") * c[6]) >= c[5] - 1e-6), None)
            if par is not None:
                feitos.add(par)
                largura = (largura + chegada[par][4]) / 2
                par = par[0]
                origem = (ct.OrigemAnalitica(pilar.id, pilar.revisao, "trecho_rigido", None, self.k, 1,
                                             "apoio_laje_grelha"),)
                self.barras.append(ct.BarraAnalitica(ct.id_curto("B", "elo_rigido", no, par), "elo_rigido", no, par,
                                                     (0.0, 0.0, 1.0), "", "", self.p("P17_formulacao"), LIVRE, LIVRE,
                                                     None, None, None, None, (), "", origem))
            coef = self._coef_g11(pilar, t, largura, d, self._lance_g11.get(no))
            molas[no].append((coef, self._medida_g11 if coef else None))
        for no, partes in molas.items():
            if not partes:                               # a mola das linhas dele ficou na outra face, pelo elo rígido
                del self.vinculos[ct.id_curto("V", no)]
                continue
            if not all(coef for coef, _m in partes):
                continue
            soma: dict[tuple[str, str], float] = {}
            for coef, _m in partes:
                for g1, g2, k in coef:
                    soma[(g1, g2)] = soma.get((g1, g2), 0.0) + k
            v = self.vinculos[ct.id_curto("V", no)]
            self.vinculos[v.id] = replace(v, restricoes=(False,) * 6, mola_regra=replace(
                v.mola_regra, coeficientes=tuple((g1, g2, k) for (g1, g2), k in soma.items()), material_id=self.material,
                medidas_g11=tuple(m for _c, m in partes)))

    @staticmethod
    def _canto_reentrante(a, rente) -> bool:
        """As duas barras rentes chegam ao nó em direções perpendiculares (uma sobre cada face do canto do pilar)."""
        (t1, _l1, _h1), (t2, _l2, _h2) = rente
        return abs(t1[0] * t2[0] + t1[1] * t2[1]) <= 1e-6

    def _largura_g11_faixa_macica(self, no, a, t, poli, largura) -> float:
        """D-2054 (VI.10f, OBRA-7 08-TIPO-03, alma do U do P13; FOR0014M.GRE do TQS V26): na nervurada com os vazios
        desenhados (VNERV do LDF), a malha do TQS tem linhas nas nervuras (b = 0,15, alma) e também no meio das fileiras
        de vazios, onde a laje é maciça (b = 0,47, a largura do vazio; a linha some dentro de cada vazio). Junto da face
        do pilar, com maciço entre a face e o primeiro vazio (17 cm na alma do P13), as linhas do meio também chegam ao
        pilar e ganham o seu G11: as molas da alma alternam 10 140 (b = 0,15) e 31 790 tf/m (b = 0,47), soma 2,6·10⁵
        tf/m em 3,7 m. Aqui a malha só tem as linhas das nervuras, e o G11 delas toma a alma (D-1077): soma 7,1·10⁴ tf/m,
        e a laje da alma ia aos pilares vizinhos (P13 −9 tf, P7 e P14 +3 a +4 tf na grelha do tipo). A linha do meio que
        chegaria ao mesmo pilar, saindo de maciço (1 cm fora da face, fora de vazio), soma metade da largura do vazio
        (intereixo − alma) ao b do G11 da nervura de cada lado; sem vazios desenhados ou com o vazio encostado na face,
        nada muda (D-1077).
        D-3940 (VI.11l): com a malha do TQS nas células (`grelha_nervurada_celulas_tqs`, padrão), a linha do meio já
        existe onde o TQS a põe, e a soma sobra. EST-OP-LAJES-C50, Cobertura, P2: a nervura x = 8,062 é a única que
        chega à face e a ligação do FOR0006MSE.GRE tem o b da alma (0,16), não 0,385."""
        if self.p("grelha_nervurada_celulas_tqs") >= 0.5:
            return largura
        o = self._laje_do_no(no)
        if o is None:
            return largura
        laje, r = o
        bases = self._bases_dos_vazios(laje, r)
        if not bases:
            return largura
        f = r.nervura.forma
        e = float(f.intereixo_x if abs(t[0]) >= abs(t[1]) else f.intereixo_y)
        if not (pg.TOL < largura < 0.9 * e):
            return largura
        n = (-t[1], t[0])
        extra = 0.0
        for lado in (1.0, -1.0):
            m = (a[0] + lado * e / 2 * n[0], a[1] + lado * e / 2 * n[1])
            dentro = (m[0] + 0.01 * t[0], m[1] + 0.01 * t[1])
            fora = (m[0] - 0.01 * t[0], m[1] - 0.01 * t[1])
            if pg.ponto_no_poligono(dentro, poli) != pg.DENTRO or pg.ponto_no_poligono(fora, poli) != pg.FORA:
                continue
            if pg.ponto_no_poligono(fora, [tuple(map(float, q)) for q in r.contorno]) == pg.FORA:
                continue
            if any(b0 <= fora[0] <= b1 and c0 <= fora[1] <= c1 for b0, b1, c0, c1 in bases):
                continue
            if self._g11_vizinho_na_faixa(no, a, t, n, lado, e / 2):
                # D-2057 (VI.10f5): a linha do meio já chega ao pilar com o seu G11 (`grelha_nervurada_celulas_tqs`,
                # D-1941); somar a metade do vazio aqui contaria a mesma faixa duas vezes (P6 da OBRA-7: molas de
                # b = 0,61 em todas as linhas, Σb 2,59 m × 1,39 m no FOR0014M.GRE do TQS)
                continue
            extra += (e - largura) / 2
        return largura + extra

    def _g11_vizinho_na_faixa(self, no, a, t, n, lado, meia) -> bool:
        """D-2057: há outro G11 na mesma face (a até 1 cm da reta da face) do lado `lado` da normal n, a até `meia`
        (metade do intereixo) do nó `a`: a meia-faixa desse lado já é de outra linha da malha."""
        for x in self._g11_pilar:
            if x == no:
                continue
            q = self.nos[x]["xyz"][:2]
            dx, dy = q[0] - a[0], q[1] - a[1]
            if abs(dx * t[0] + dy * t[1]) > 0.01:
                continue
            s = lado * (dx * n[0] + dy * n[1])
            if 1e-6 < s <= meia + 1e-3:
                return True
        return False

    def _barra_de_nervurada(self, barra) -> bool:
        """A barra de laje é de uma laje nervurada desta planta (pela origem)."""
        lid = barra.origem[0].elemento_id if barra.origem else None
        laje = next((x for x in self.pav.lajes if x.id == lid), None)
        return laje is not None and pt.ler(laje, self.pav.id, self.k).tipo == "Nervurada"

    def _laje_do_no(self, no):
        """(laje, leitura) da nervurada desta planta dona da barra de laje que chega ao nó; None se não há."""
        for b in self.barras:
            if b.tipo != "grelha_laje" or no not in (b.no_i, b.no_j) or not b.origem:
                continue
            lid = b.origem[0].elemento_id
            laje = next((x for x in self.pav.lajes if x.id == lid), None)
            if laje is None:
                continue
            r = pt.ler(laje, self.pav.id, self.k)
            return (laje, r) if r.tipo == "Nervurada" else None
        return None

    def _bases_dos_vazios(self, laje, r) -> list | None:
        """(x0, x1, y0, y1) das bases (a maior) dos vazios da nervurada bidirecional com os vazios desenhados, em
        coordenadas da planta; None fora desse caso."""
        from estructo.modelo import formas_nervura as fn
        cache = self.__dict__.setdefault("_bases_vazios", {})
        if laje.id not in cache:
            n = getattr(r, "nervura", None)
            bases = None
            if (n is not None and n.vazios and getattr(n.forma, "tipo", "") == "bidirecional"
                    and _nos_eixos(n.angulo)):
                girada = round(n.angulo / 90.0) % 2 == 1
                bases = []
                for v in n.vazios:
                    (lx, _), (ly, _) = fn.extensoes_do_vazio(n.forma, v.medida_x, v.medida_y)
                    gx, gy = (ly, lx) if girada else (lx, ly)
                    cx, cy = map(float, v.centro)
                    bases.append((cx - gx / 2, cx + gx / 2, cy - gy / 2, cy + gy / 2))
            cache[laje.id] = bases
        return cache[laje.id]

    def _largura_g11(self, barra, no, saindo) -> float:
        """K.3d5i (D-1077): largura b do pilar fictício do G11. Na maciça, a largura tributária da barra (D-186). Na
        nervurada, a alma da nervura da linha: o .GRE do Piso 2 do EST-CT-D4-P2 (TQS V26) dá às barras que chegam aos
        pilares de borda a seção da nervura (seção 5, b = 0,095 = alma média da fôrma 60 × 60; seção 14, b = 0,0725, na
        nervura de borda) desde a face da viga, e as molas saem com esse b (E·b·d/L/4 = 6374 e 4898 tf/m), enquanto
        aqui o trecho entre a face e o primeiro cruzamento de nervuras é maciço (retângulo de largura tributária, mola
        6 a 8 vezes mais rígida, que puxa a carga para a borda). A barra maciça da face herda a largura da primeira
        barra em T da mesma linha, a até um intereixo do pilar (bw médio × largura / intereixo, a proporção de
        `secao_nervura`); sem nervura nesse alcance (capitel, faixa maciça), fica a largura tributária."""
        def largura_t(b):
            dims = dict(self.secoes[b.secao_id].dimensoes) if b.secao_id in self.secoes else {}
            if "bw" in dims and "mesa" in dims and "bw_inferior" not in dims:
                # D-1974 (OBRA-9 P20/P22 e OBRA-10 P9 do Superior; superelemento do TQS V22): a vigota justaposta (T de
                # alma bw, D-1395) dá ao G11 a alma bw, nas duas faces do pilar (k_n 37 e 37 no TQS; aqui a segunda
                # face caía na largura tributária, 0,31, e saía 2,65 × mais rígida)
                return dims["bw"], dims["mesa"]
            if "bw_inferior" not in dims or not dims.get("intereixo"):
                return None, 0.0
            e = dims["intereixo"]
            return (dims["bw_inferior"] + dims["bw_superior"]) / 2.0 * dims.get("largura", e) / e, e
        propria, _e = largura_t(barra)
        if propria is not None:
            return propria
        # D-1974 (superelemento do TQS V22, Modelo VI): na maciça o b do pilar fictício não passa do espaçamento da
        # malha (OBRA-9 P102 do Superior, barra de bordo de 0,574: k_n 31 no TQS, b = 0,40), e a barra que não é da
        # malha (faixa estreita junto do pilar) dá o b da própria seção (OBRA-10 P24 da Cobertura, faixa de 5 cm: k_n 16
        # no TQS, b = 0,05; aqui saía a largura tributária, 0,26, k_n 83)
        espac = self.p("grelha_espacamento_macica")
        dims = dict(self.secoes[barra.secao_id].dimensoes) if barra.secao_id in self.secoes else {}
        if barra.secao_id in getattr(self, "_secoes_centro", ()) and "b" in dims:
            # D-1941: a linha do centro da célula sem fôrma dá ao G11 a largura dela (TG23, b = 0,47: KZ 36 720 tf/m
            # nos nós 551/731/438 do .GRE da OBRA-8 = E·0,47·0,30/3,06/4); o espaçamento da maciça não vale aqui
            return dims["b"]
        sem_nervura = min(dims["b"], espac) if "b" in dims and "bw" not in dims else barra.largura_tributaria or 0.0
        if "b" in dims and "bw" not in dims and self.p("grelha_g11_faixa_nervurada_secao") >= 0.5 \
                and self._barra_de_nervurada(barra):
            # VI.11z14 (D-2338, FOR0004M.GRE do TQS V26 da obra-padrão, Piso 2, L9): a faixa maciça da nervurada
            # (D-2333, b = 0,372) dá ao G11 o b da própria seção, acima do espaçamento da maciça: P5 kz = 33 280 tf/m
            # = E·0,372·0,40/3,0/4 e P9 0,372 × 0,30; o teto do espaçamento (D-1974) foi medido na maciça
            sem_nervura = dims["b"]
        if barra.id in self._largura_malha:
            # D-1085: o b da seção da barra da malha (o espaçamento; kz = E·0,35·0,18/3/4 = 14091 tf/m no P2 do Piso 3
            # do EST-CT-D4-P2, TQS V26), não a largura tributária
            return min(self._largura_malha[barra.id], espac)
        alcance = max((dict(x.dimensoes).get("intereixo", 0.0) for x in self.secoes.values()), default=0.0)
        a0 = self.nos[no]["xyz"][:2]
        atual, b = no, barra
        p1 = self.nos[b.no_j if b.no_i == no else b.no_i]["xyz"][:2]
        L = math.dist(a0, p1)
        if alcance <= 0.0 or L <= pg.TOL:
            return sem_nervura
        d = ((p1[0] - a0[0]) / L, (p1[1] - a0[1]) / L)
        while b is not None and math.dist(a0, self.nos[atual]["xyz"][:2]) <= alcance + pg.TOL:
            larg, _e = largura_t(b)
            if larg is not None:
                return larg
            atual = b.no_j if b.no_i == atual else b.no_i
            q0 = self.nos[atual]["xyz"][:2]
            seguinte = None
            for c in saindo.get(atual, ()):
                if c is b:
                    continue
                q1 = self.nos[c.no_j if c.no_i == atual else c.no_i]["xyz"][:2]
                Lc = math.dist(q0, q1)
                if Lc > pg.TOL and ((q1[0] - q0[0]) * d[0] + (q1[1] - q0[1]) * d[1]) / Lc > 1.0 - 1e-6:
                    seguinte = c
                    break
            b = seguinte
        return sem_nervura

    def _coef_g11(self, pilar, t, largura, d, lance: float | None = None) -> tuple:
        if abs(t[0] * t[1]) > INCLINACAO_TOLERADA:
            self.aviso("K3-G11-INCLINADA", f"{pilar.nome}: barra de laje fora das direções X e Y no apoio G11; mola "
                       "sem regra conferida (D-186), o solver bloqueia", pilar.id)
            return ()
        # BE.1 (D-2091, FOR0001M.GRE da OBRA-7): no pilar que nasce na planta mais baixa o G11 usa o mesmo lance
        # fictício de 1,0 m do G7 (S.3c-3, D-183): b = 0,35, d = 0,60 (1,5·h, h = 0,40) dão no TQS Z = E·b·d/1,0/4 =
        # 1,841E5 tf/m, giro na barra E·d·b³/12 = 7516 e flexão E·b·d³/12 = 22090 tf·m (Σ = 1/1,0, divisores 4)
        abaixo, acima = (lance, None) if lance else self.lances(pilar, fundacao=True)      # `lance`: a fundação (D-4281)
        if not abaixo:
            self.aviso("K3-G11-SEM-LANCE", f"{pilar.nome}: sem lance abaixo da planta ou seção variando; mola G11 sem "
                       "fórmula (D-186)", pilar.id)
            return ()
        g_rot, g_z = self.p("G11_divisores")
        soma = (2.0 if acima else 1.0) / abaixo         # lance de cima tomado igual ao de baixo, quando existe
        k_t = 4.0 * (d * largura ** 3 / 12.0) * soma / g_rot
        k_n = 4.0 * (largura * d ** 3 / 12.0) * soma / g_rot
        k_z = largura * d / abaixo / g_z
        # GR.11: as medidas para o «ELA b/d/H/rot/z» do desenho; o TQS escreve o divisor da rotação já dividido pelos
        # lances somados (GRE0003–GRE0006 da obra-padrão: «/2/4» com lance de cima, «/4/4» na Cobertura)
        self._medida_g11 = (float(t[0]), float(t[1]), float(largura), float(d), float(abaixo),
                            g_rot / (2.0 if acima else 1.0), float(g_z))
        c, s_ = t
        rx, ry = d / 2 * c, d / 2 * s_                        # braço da face ao nó do meio
        coef = (("UZ", "UZ", k_z), ("RX", "RX", k_t * c * c + k_n * s_ * s_ + k_z * ry * ry),
                ("RY", "RY", k_t * s_ * s_ + k_n * c * c + k_z * rx * rx),
                ("RX", "RY", (k_t - k_n) * c * s_ - k_z * rx * ry), ("UZ", "RX", k_z * ry), ("UZ", "RY", -k_z * rx))
        return tuple((a, b, float(k)) for a, b, k in coef if abs(k) > 1e-15 or a == b)

    def zona(self, viga_id, s):
        for s0, s1, _s, no in self.zonas.get(viga_id, []):
            if s0 - pg.TOL <= s <= s1 + pg.TOL:
                return no
        return None

    def largura(self, m, d, regiao, direcao, paralelas, c, *, rigidez: bool = False, malha: bool = False) -> float:
        """Largura tributária: na perpendicular pelo meio da barra, até a metade da distância à linha paralela vizinha
        de cada lado, ou até o bordo quando ele vem antes dessa linha (seção 7, "ou à faixa até o bordo").
        `rigidez` (D-1085, .GRE do TQS V26 no EST-CT-D4-P2): o lado que termina na face de uma VIGA dá meio espaçamento
        da malha (ou meio vão até a paralela, se menor), perto ou longe da face: o TQS dá b = 0,35 à linha a 0,025 da
        face da V6 e à linha a 0,275 da face da V1; bordo livre, furo e pilar cortam como antes.
        `malha` (VI.11z13, D-2337, com `rigidez`): também o lado que termina num pilar e o lado com a paralela além de
        um espaçamento dão meio espaçamento (o TQS V26 dá b = 0,35 a toda barra da maciça na obra-padrão); o bordo
        livre também, com `grelha_bordo_livre_tqs` (EST-OP-LAJES-PUN, 24/12/2026: b = 0,35 na linha a 5 cm do bordo),
        mas não a linha sobre ele, mantida quando corta um pilar (não medida: só o lado com laje); só o furo corta."""
        perp = (-d[1], d[0])                    # linha x = c: perp = (−1, 0); linha y = c: perp = (0, 1)
        antes = [x for x in paralelas if x < c - 1e-9]
        depois = [x for x in paralelas if x > c + 1e-9]
        vaos = (c - max(antes) if antes else math.inf, min(depois) - c if depois else math.inf)
        for t0, t1 in _intervalos(m, perp, regiao):
            if t0 - pg.TOL <= 0.0 <= t1 + pg.TOL:
                menos, mais = max(0.0, -t0), max(0.0, t1)           # ao longo de perp
                bordo = malha and self._bordo_tqs
                viga_menos = rigidez and (self._viga_alem(m, perp, t0 - 1e-4, pilar=malha) or
                                          bordo and t0 < -pg.TOL and _alem_do_contorno(m, perp, t0 - 1e-4, regiao[0]))
                viga_mais = rigidez and (self._viga_alem(m, perp, t1 + 1e-4, pilar=malha) or
                                         bordo and t1 > pg.TOL and _alem_do_contorno(m, perp, t1 + 1e-4, regiao[0]))
                abaixo, acima = (mais, menos) if direcao == "y" else (menos, mais)   # em coordenada crescente
                v_ab, v_ac = (viga_mais, viga_menos) if direcao == "y" else (viga_menos, viga_mais)
                total = 0.0
                for dist, vao, na_viga in ((abaixo, vaos[0], v_ab), (acima, vaos[1], v_ac)):
                    if na_viga:
                        total += min(vao, self.e) / 2
                    elif dist < vao - 1e-9:
                        total += dist
                    else:
                        total += min(vao, self.e) / 2 if malha else vao / 2
                return total
        return self.e

    def _viga_alem(self, m, perp, t, pilar: bool = False) -> bool:
        """O ponto da perpendicular logo além da ponta do trecho de laje cai na faixa de uma viga (D-1085) ou, com
        `pilar` (D-2337), na seção de um pilar."""
        q = (m[0] + t * perp[0], m[1] + t * perp[1])
        if any(pg.ponto_no_poligono(q, poli) != pg.FORA for _v, _r, _e, fx in self.faixas for poli in fx):
            return True
        return pilar and any(pg.ponto_no_poligono(q, poli) != pg.FORA for _p, poli, _c in self.pilares)

    # --- barras das vigas -------------------------------------------------------------------------------------------
    def barras_das_vigas(self) -> None:
        fj_padrao = self.p("grelha_divisor_torcao_vigas")
        mesas = self.mesas_do_portico() if self.p("grelha_secao_t") >= 0.5 and self.pav.lajes else {}
        self.no_de_estacao: dict[tuple[str, float], str] = {}
        avisadas: set[str] = set()
        for v, r, eixo in self.vigas:
            acum = _acumulados(eixo)
            origem_no = ct.OrigemAnalitica(v.id, v.revisao, "no", None, self.k, 1, "viga")
            lista = [(s, "ponta" if i in (0, len(eixo) - 1) else "vertice", False) for i, s in enumerate(acum)]
            lista += self.estacoes[v.id]
            pontos: list[list] = []                       # [s, nó, rótula]
            for s, tipo, rot in sorted(lista, key=lambda t: t[0]):
                zona = self.zona(v.id, s)
                if zona is not None:
                    s_no = next(z[2] for z in self.zonas[v.id] if z[3] == zona)
                    no = zona
                else:
                    s_no = s
                    x, y = _ponto_em(eixo, s)
                    no = self._no_comum.get((v.id, ct.arred(s))) or self.no(x, y, origem_no, self._nos_da(v.id, (x, y)))
                self.no_de_estacao[(v.id, ct.arred(s))] = no
                if pontos and pontos[-1][1] == no:
                    pontos[-1][2] = pontos[-1][2] or rot
                    continue
                pontos.append([s_no, no, rot])
            pontos.sort(key=lambda t: t[0])
            da_planta = self.ligacoes_da_planta()
            torcida = v.id in lig.vigas_torcidas(da_planta)                                  # PRE.6b (D-2839)
            fj = 1.0 / (r.divisor_torcao or (min(fj_padrao, lig.DIVISOR_DA_VIGA_TORCIDA) if torcida else fj_padrao))
            # TR.5c (D-1452): o divisor da inércia à flexão da viga («FLE f» do TQS, `Viga.divisor_flexao`) vale também
            # na grelha, como no pórtico (D-1252). O .GRE do TQS (OBRA-11 02-SUPERIOR, FOR0004M) grava as vigas
            # protendidas com «FLE 0.01» com I = 100·b·h³/12 (V904 60/35: 0,2144 m⁴) e a V120 «FLE 0.20» com 5·b·h³/12;
            # sem isso a V904 cedia 2,1 mm na quina (TQS 0,17 mm) e a V106 se pendurava na vigota da borda da L111
            fi = 1.0 / r.divisor_flexao if getattr(r, "divisor_flexao", None) else 1.0
            k0 = len(self.barras)
            fck_peca = fck_final_da_peca(self.ed, r, "Viga")                                 # PRE.6d (D-2920)
            material = self.material if fck_peca is None else f"C{fck_peca:g}"
            if r.perfil:                                                                     # MET.20b2
                material, fj = aco.MATERIAL, 1.0
            abscissas: dict[str, float] = {no: s_no for s_no, no, _r in pontos}
            cadeias = self.cadeias_da_peca(v, eixo, pontos, da_planta.get(v.id))
            for (sa, na, ra), (sb, nb, rb) in (par for cadeia in cadeias for par in zip(cadeia, cadeia[1:])):
                if na == nb or sb - sa <= pg.TOL:
                    continue
                sa, na, sb, nb = self.trechos_rigidos_da_viga(v, r, eixo, sa, na, sb, nb)
                abscissas.setdefault(na, sa)
                abscissas.setdefault(nb, sb)
                if mesas and v.id not in mesas and v.id not in avisadas:
                    avisadas.add(v.id)
                    self.aviso("K3-SECAO-T", f"{v.nome}: o pórtico não gerou barra para a viga; seção retangular na "
                               "grelha (sem a mesa colaborante)", v.id)
                # K.3d6a: partes iguais; D-411: nó em cada mudança de seção dentro do trecho (a barra não atravessa
                # o degrau); T.1b3: dentro do pilar o trecho é o nó do apoio, a mudança ali não gera nó (barra de
                # 0,04 mm no Ático da OBRA-5, pivô nulo)
                mudas = [m for m, _b, _h in secoes_ao_longo(r)[1:] if sa + pg.TOL < m < sb - pg.TOL
                         and self.zona(v.id, m) is None]
                cortes = _divididos([sa, *mudas, sb], self.p("grelha_barra_maxima"))
                nos_c = [na, *(self.no(*q, origem_no, self._nos_da(v.id, q)) for q in (_ponto_em(eixo, s) for s in cortes[1:-1])), nb]
                for s_c, n_c in zip(cortes, nos_c):
                    abscissas.setdefault(n_c, s_c)
                for i, (s0, s1) in enumerate(zip(cortes, cortes[1:])):
                    secao = self.secao_da_viga(r, mesas.get(v.id, ()), (s0 + s1) / 2)
                    self.barra("grelha_viga", nos_c[i], nos_c[i + 1], secao, material,
                               [ct.OrigemAnalitica(v.id, v.revisao, "barra", (ct.arred(s0), ct.arred(s1)), self.k, 1,
                                                   "trecho_viga")], fj,
                               lib_i=ROTULA_Y if ra and i == 0 else LIVRE,
                               lib_j=ROTULA_Y if rb and i == len(cortes) - 2 else LIVRE, fi=fi)
            if self.p("grelha_excentricidade_trechos") >= 0.5:
                self.degraus_da_viga(v, r, eixo, k0, abscissas)
            if not self.engastar_a_peca(v, k0):
                self.engaste_parcial_nos_pilares(v, eixo, k0)
                self.articulacoes_em_trecho(v, eixo, k0)

    def ligacoes_da_planta(self) -> dict[str, list[dict]]:
        """PRE.6a (ADR-0022): as ligações das vigas pré-moldadas nesta ocorrência; a moldada no local não aparece."""
        if self._ligacoes_pre is None:
            self._ligacoes_pre = lig.ligacoes(self.ed, self.pav.id, self.k, self.projeto.criterios)
        return self._ligacoes_pre

    def peca_assenta(self, v, s: float, *lados, zona=None) -> bool:
        """PRE.6b: a peça pré-moldada tem ponto de apoio conhecido no apoio em `s` (num dos `lados`, ou em qualquer um). Na viga desenhada
        além do centro do pilar, a ligação está na ponta e o apoio, no centro: vale o mesmo trecho do eixo dentro do pilar (`zona`)."""
        zonas = [zona] if zona else [z for (viga_id, _p), zs in self.zona_pilar.items() if viga_id == v.id for z in zs]
        faixas = [(s, s), *((s0, s1) for s0, s1 in zonas if s0 - lig.NO_APOIO <= s <= s1 + lig.NO_APOIO)]
        return any(a[lig.APOIO] is not None and (not lados or a["lado"] in lados)
                   and any(s0 - lig.NO_APOIO <= a["s"] <= s1 + lig.NO_APOIO for s0, s1 in faixas)
                   for a in self.ligacoes_da_planta().get(v.id, ()))

    def pilares_com_a_laje_na_peca(self) -> set[str]:
        """PRE.6b (D-2837, critério `pre_moldados_consolo_laje_no_pilar`): os pilares em que uma peça assenta e que não apoiam a laje.
        Ela chega à ponta da peça, até o eixo do pilar, e a carga dela passa pelo consolo; ligada também ao pilar, a laje faria par com
        a barra rígida e engastaria a peça. O trecho da viga dentro do pilar deixa de ser um nó só do lado da peça. O pilar com laje do
        lado oposto ao da peça, sem viga que a receba, continua apoiando a laje."""
        saida: set[str] = set()
        if not any(a[lig.APOIO] is not None for x in self.ligacoes_da_planta().values() for a in x):
            return saida
        ligado = cr.valor_efetivo("pre_moldados_consolo_laje_no_pilar", self.projeto.criterios, self.ed.norma, edificio=self.ed.id).valor >= 0.5
        contornos = [[tuple(map(float, q)) for q in r.contorno]
                     for r in (pt.ler(x, self.pav.id, self.k) for x in self.pav.lajes) if len(r.contorno) >= 3]
        for pilar, poli, c in self.pilares:
            trechos, precisa = [], False
            for v, _r, eixo in self.vigas:
                total = pg.comprimento(eixo)
                for i, (s0, s1, s, no) in enumerate(self.zonas.get(v.id, ())):
                    if (s0, s1) not in self.zona_pilar.get((v.id, pilar.id), ()):
                        continue
                    antes, depois = self.peca_assenta(v, s, "fim"), self.peca_assenta(v, s, "inicio")
                    if not antes and not depois:
                        continue
                    trechos.append((v.id, i, (s if antes else s0, s if depois else s1, s, no)))
                    for assenta, segue, sentido in ((antes, s1 < total - pg.TOL, 1.0), (depois, s0 > pg.TOL, -1.0)):
                        if assenta and not segue:
                            a, b = _ponto_em(eixo, max(s - 0.01, 0.0)), _ponto_em(eixo, min(s + 0.01, total))
                            u = ((b[0] - a[0]) / math.dist(a, b), (b[1] - a[1]) / math.dist(a, b))         # direção da viga no apoio
                            d = sentido * (max(sentido * ((q[0] - c[0]) * u[0] + (q[1] - c[1]) * u[1]) for q in poli) + 0.05)
                            q = (c[0] + d * u[0], c[1] + d * u[1])
                            precisa = precisa or (any(pg.ponto_no_poligono(q, k) != pg.FORA for k in contornos) and not any(
                                pg.ponto_no_poligono(q, f) != pg.FORA for _v, _x, _e, fx in self.faixas for f in fx))
            if trechos and not ligado and any(pg.ponto_no_poligono(q, k) != pg.FORA for k in contornos for q in (*poli, c)):
                self.aviso("K3-LAJE-NO-PILAR-DA-PECA", f"{pilar.nome}: com o critério da laje junto do pilar desligado, ela apoia também no pilar, "
                           "e a viga pré-moldada, só na outra parte. O momento no pilar e a reação no consolo saem menores, contra a segurança. "
                           "Religue o critério ou confira os dois à mão (D-2837)", pilar.id)
            elif trechos and precisa:
                self.aviso("K3-LAJE-NO-PILAR-DA-PECA", f"{pilar.nome}: a laje passa da face do pilar oposta à viga pré-moldada, sem viga junto "
                           "dessa face, e apoia também no pilar. O momento no pilar sai menor, contra a segurança. Lance uma viga encostada na "
                           "face, leve a laje só até ela ou confira o pilar com a reação da viga vezes a distância ao consolo (D-2837)", pilar.id)
            elif trechos and ligado:
                saida.add(pilar.id)
                for viga_id, i, zona in trechos:
                    self.zonas[viga_id][i] = zona
                    if zona[0] == zona[2] or zona[1] == zona[2]:
                        self._laje_na_peca[(viga_id, zona[3])] = 1 if zona[1] == zona[2] else -1
        return saida

    def alem_do_apoio_da_peca(self, viga_id: str, ponto) -> bool:
        """PRE.6b (D-2837): o `ponto` do eixo está entre o apoio e o ponto em que a peça pré-moldada assenta. Ali a laje não se liga ao
        pilar por barra curta ou rígida: o par com a barra rígida da peça a engastaria, e ela gira no ponto de apoio."""
        ligacoes = [a for a in self.ligacoes_da_planta().get(viga_id, ()) if a[lig.APOIO] is not None]
        eixo = next((e for v, _r, e in self.vigas if v.id == viga_id), None) if ligacoes else None
        if eixo is None:
            return False
        s = _abscissa(eixo, ponto)
        return any(min(a["s"], a[lig.APOIO]) - pg.TOL <= s <= max(a["s"], a[lig.APOIO]) + lig.JUNTO for a in ligacoes)

    def cadeias_da_peca(self, v, eixo, pontos, ligacoes) -> list[list]:
        """PRE.6b (ADR-0022, D-2837): os `pontos` = [s, nó, rótula] da viga partidos em peças, cada uma do seu ponto de apoio,
        ligado ao nó do apoio por uma barra rígida. O que a peça recebe entre o eixo e o ponto de apoio (linhas da laje) fica nela,
        em balanço além do apoio: por isso a articulação está na barra rígida (`engastar_a_peca`), e não na peça."""
        em_viga = {ct.arred(s) for s, tipo, _r in self.estacoes[v.id] if tipo == "viga"}
        apoios = [(k, s, s) for k, (s, no, _r) in enumerate(pontos)
                  if any(z[3] == no for z in self.zonas.get(v.id, ())) or ct.arred(s) in em_viga]
        bracos = {x: a for x, a in lig.bracos(ligacoes, apoios).items() if abs(a[lig.APOIO] - pontos[x[0]][0]) > lig.JUNTO}
        self._bracos_da_peca[v.id] = {}
        if not bracos:
            return [pontos]
        pecas, atual, sai_de = [], [], None         # (pontos, apoio de que ela sai, apoio a que chega): os de barra rígida
        for k, ponto in enumerate(pontos):
            chega, sai = (k, "fim") in bracos, (k, "inicio") in bracos
            if not chega:                           # segue, ou para no eixo do apoio
                atual.append(ponto)
            if chega or sai:
                pecas.append((atual, sai_de, k if chega else None))
                atual, sai_de = ([], k) if sai else ([ponto], None)
        cadeias = []
        for cadeia, sai_de, chega_a in (*pecas, (atual, sai_de, None)):
            for k, lado in ((sai_de, "inicio"), (chega_a, "fim")):
                if k is not None:
                    cadeia = self.barra_rigida_da_peca(v, eixo, cadeia, pontos[k], bracos[(k, lado)])
            # PRE.6j (D-2975): a viga solidarizada segue até o nó do pilar; no peso próprio, essa ponta fica solta dele
            if sai_de is not None and bracos[(sai_de, "inicio")][lig.ATE_O_PILAR]:
                cadeia = [[*pontos[sai_de][:2], False], *cadeia]
            if chega_a is not None and bracos[(chega_a, "fim")][lig.ATE_O_PILAR]:
                cadeia = [*cadeia, [*pontos[chega_a][:2], False]]
            if None not in (sai_de, chega_a) and bracos[(chega_a, "fim")][lig.APOIO] <= bracos[(sai_de, "inicio")][lig.APOIO]:
                self.erro("K3-APOIO-DA-PECA", f"{v.nome}: os pontos de apoio da peça se cruzam; confira os consolos e as abas (PRE.6b)", v.id)
            cadeias.append(cadeia)
        return cadeias

    def barra_rigida_da_peca(self, v, eixo, cadeia, apoio, ligacao) -> list:
        """A barra rígida do nó do `apoio` ao ponto em que a peça assenta; devolve os pontos da peça com ele."""
        s, lado = ligacao[lig.APOIO], ligacao["lado"]
        junto = min(cadeia, key=lambda p: abs(p[0] - s), default=None)
        if junto is None or abs(junto[0] - s) > NO_JUNTO_DO_APOIO:
            junto = [s, self.no(*_ponto_em(eixo, s), ct.OrigemAnalitica(v.id, v.revisao, "no", None, self.k, 1, "viga"),
                                apoio=f"{v.id}|peca|{ct.arred(ligacao['s'])}|{lado}"), False]
            cadeia = sorted([*cadeia, junto], key=lambda p: p[0])
        ni, nj = (apoio[1], junto[1]) if lado == "inicio" else (junto[1], apoio[1])
        origem = ct.OrigemAnalitica(v.id, v.revisao, "trecho_rigido", None, self.k, 1 if lado == "inicio" else -1, MOTIVO_APOIO_DA_PECA)
        self._bracos_da_peca[v.id][(ligacao["s"], lado)] = len(self.barras)
        self.barras.append(ct.BarraAnalitica(
            ct.id_curto("B", "elo_rigido", ni, nj, "peca"), "elo_rigido", ni, nj, (0.0, 0.0, 1.0), self.secao(LADO_RIGID, LADO_RIGID),
            f"{self.material}_RIGID", self.p("P17_formulacao"), LIVRE, LIVRE, None, None, None, None,
            ((CONJUNTO, (1.0, 1.0, 1.0, 1.0)),), "", (origem,)))
        return cadeia

    def engastar_a_peca(self, v, k0: int) -> bool:
        """PRE.6a (ADR-0022): as ligações da viga pré-moldada nas pontas das barras, na mesma regra da AT.2c: fator 0 é
        rótula, entre 0 e 1 é o momento imposto; e a marca da ponta que gira livre no caso do peso próprio. A barra é a que
        começa ou termina mais perto do apoio, também com o nó da ponta fora do eixo do pilar largo. False: moldada no local."""
        ligacoes = self.ligacoes_da_planta().get(v.id)
        if ligacoes is None:
            return False
        intervalos = self._barras_da_viga(v, k0)
        for a in ligacoes if intervalos else ():
            braco = self._bracos_da_peca[v.id].get((a["s"], a["lado"]))
            solidaria = braco is not None and a[lig.ATE_O_PILAR]                        # PRE.6j: a ligação fica no eixo do pilar
            if solidaria:
                self.barras[braco] = adp.barra_do_consolo(self.barras[braco], a, (articulacao.GL_DA_RESTRICAO["flexao"],))
                braco = None
            k = braco if braco is not None else lig.barra_da_ponta(intervalos, a)
            if k is None:
                self.erro("K3-LIGACAO-SEM-TRECHO", f"{v.nome}: ligação da peça pré-moldada em s = {a['s']:.2f} m sem barra da "
                          "viga nessa ponta; confira o apoio dela (PRE.6a)", v.id)
                continue
            # na barra rígida (PRE.6b), a ponta que assenta é a de fora do apoio
            p, f, b = "i" if (a["lado"] == "inicio") == (braco is None) else "j", articulacao.fatores(a)[0], self.barras[k]
            campos = {f"rotula_caso_{p}": True} if a.get(lig.ROTULA_NO_PESO) and f > 0.0 else {}
            if f <= 0.0:
                campos[f"liberacoes_{p}"] = tuple(x or gl == 4 for gl, x in enumerate(getattr(b, f"liberacoes_{p}")))
            elif f < 1.0:
                campos[f"momento_imposto_{p}"] = (ct.arred(f),)
            if solidaria and a.get(lig.ROTULA_NO_PESO):
                campos[f"liberacoes_caso_{p}"] = articulacao.SOLTA
            self.barras[k] = replace(b, **campos)
        return True

    def _barras_da_viga(self, v, k0: int) -> list[tuple[int, float, float]]:
        return [(k, *self.barras[k].origem[0].intervalo) for k in range(k0, len(self.barras))
                if self.barras[k].tipo == "grelha_viga" and self.barras[k].origem
                and self.barras[k].origem[0].elemento_id == v.id and self.barras[k].origem[0].intervalo]

    def _apoios_da_viga(self, v) -> list[float]:
        """Abscissas em que a viga se apoia: pilares e as vigas em que ela se apoia (não as que ela recebe)."""
        return sorted({x for x, tipo, _r in self.estacoes.get(v.id, ()) if tipo == "pilar"}
                      | set(self.__dict__.get("_apoios_em_viga", {}).get(v.id, ())))

    def _flexao_explicita(self, v, apoios, comprimento) -> dict[tuple[float, str], float]:
        """{(apoio, lado): f} das pontas da viga com o fator de flexão dado pelo usuário (articulação em trecho com a
        chave «flexao», mesmo 1, e o engaste parcial das pontas da D-2010)."""
        saida: dict[tuple[float, str], float] = {}
        if self.p("articulacao_trecho_viga") < 0.5:
            return saida

        def apoio_de(x):
            return min(apoios, key=lambda a: abs(a - x)) if apoios and \
                min(abs(a - x) for a in apoios) <= articulacao.TOLERANCIA_PONTA else None
        for art in getattr(v, "articulacoes", None) or []:
            if isinstance(art, dict) and "flexao" in art:
                x = apoio_de(float(art.get("s", 0.0)))
                if x is not None:
                    saida[(x, art.get("lado", "inicio"))] = articulacao.fatores(art)[0]
        for f, x, lado in ((getattr(v, "fixidez_inicio", 0.0), 0.0, "inicio"),
                           (getattr(v, "fixidez_fim", 0.0), comprimento, "fim")):
            if f and 0.0 < f < 1.0 and (x0 := apoio_de(x)) is not None:
                saida.setdefault((x0, lado), float(f))
        return saida

    def engaste_parcial_nos_pilares(self, v, eixo, k0: int) -> None:
        """AT.2c (D-2295, rodadas AT.2b e AT.2c no TQS V26): a grelha do TQS faz o «Engastamento parcial de vigas»
        (ENGVIG do CRITGRE, critério 30016 da ajuda) por momento imposto: em cada ponta da viga APOIADA que chega a um
        apoio (pilar ou viga em que ela se apoia), M = f·M_el (EST-ART-E05/F05: −1,151 = 0,5 × −2,301). Vale nas
        pontas de extremidade e dos dois lados de um apoio contínuo; a viga que dá o apoio segue contínua; as pontas
        junto de um trecho em balanço ficam sem o f do critério (EST-TESTE-FRONTEIRA, V2 no P6).
        O fator de flexão dado na ponta (articulação em trecho, «ENG f» do LDF, mesmo 1) vence o do critério
        (EST-ART-E10: «ENG 1.00» em todas as pontas dá o elástico com ENGVIG 0,9). Fator 0 é rótula de verdade, também
        na passada elástica (EST-ART-FLE: P1 = 0,9 × −0,094, o elástico com as rótulas no P2). O solver resolve em duas
        passadas (`snapshot._com_momento_imposto`). Critério `grelha_engaste_parcial_vigas`, 1 como o TQS de
        fábrica."""
        f = self.p("grelha_engaste_parcial_vigas")
        apoios = self._apoios_da_viga(v)
        if not apoios:
            return
        comprimento = pg.comprimento(eixo)
        explicitos = self._flexao_explicita(v, apoios, comprimento)
        if f >= 1.0 and not explicitos:
            return
        # D-2296: há balanço quando existe barra além do apoio extremo, mesmo de poucos centímetros (com o f, o giro livre
        # da passada elástica deixava essa barra solta e a grelha parava em mecanismo). A viga desenhada até o fundo de um
        # pilar largo não tem barra além do apoio e não é balanço (OBRA-8, V6 no P-parede, apoio a 0,755 m da ponta)
        intervalos = self._barras_da_viga(v, k0)

        def no_eixo(s):              # D-2297: o apoio além da ponta desenhada (D-2031, bloco) tem s fora do eixo, e a
            return min(max(s, 0.0), comprimento)             # estação dele é a ponta
        balanco = set()
        if any(no_eixo(s1) <= apoios[0] + TOL_PONTA_PILAR for _k, _s0, s1 in intervalos):
            balanco.add(apoios[0])
        if any(no_eixo(s0) >= apoios[-1] - TOL_PONTA_PILAR for _k, s0, _s1 in intervalos):
            balanco.add(apoios[-1])
        # D-2298: no pilar largo a barra começa no fim do trecho rígido (face menos 0,3·h), longe da estação do apoio; no
        # .GRE do TQS o f do critério está nessa ponta (OBRA-8, FOR0003M.GRE, V6 no P-parede: barra 16, em x = 29,228)
        do_rigido = {}
        for no, x in ((z[3], min(max(z[2], z[0]), z[1])) for z in self.zonas.get(v.id, ())):
            for b in self.barras[k0:]:
                if b.tipo == "elo_rigido" and b.no_i == no and b.origem and b.origem[0].motivo == "trecho_rigido_viga" \
                        and b.origem[0].elemento_id == v.id:
                    do_rigido[b.no_j] = x
        for k, s0, s1 in intervalos:
            campos = {}
            for ponta, s_p, lado in ((0, s0, "inicio"), (1, s1, "fim")):
                s_d = do_rigido.get(self.barras[k].no_j if ponta else self.barras[k].no_i, no_eixo(s_p))
                x = next((a for a in apoios if abs(s_d - a) <= TOL_PONTA_PILAR), None)
                libs = self.barras[k].liberacoes_j if ponta else self.barras[k].liberacoes_i
                if x is None or libs[4]:
                    continue
                fp = explicitos.get((x, lado))
                if fp is None:
                    if x in balanco or f >= 1.0:
                        continue
                    fp = f
                if fp >= 1.0:
                    continue
                if fp <= 0.0:
                    nova = list(libs)
                    nova[4] = True
                    campos["liberacoes_j" if ponta else "liberacoes_i"] = tuple(nova)
                else:
                    campos["momento_imposto_j" if ponta else "momento_imposto_i"] = (ct.arred(fp),)
            if campos:
                self.barras[k] = replace(self.barras[k], **campos)
        self.fator_no_pilar_largo(v, k0, apoios, explicitos)

    def fator_no_pilar_largo(self, v, k0: int, apoios, explicitos) -> None:
        """PRE.6e (D-2836, D-2927): no pilar largo na direção da viga, a barra começa entre o centro dele e a face, no fim do
        trecho rígido, e não no apoio; o fator dado pelo usuário vai a essa ponta, na regra da AT.2c."""
        intervalos = self._barras_da_viga(v, k0)
        for (x, lado), f in explicitos.items():
            j = lado == "fim"
            if f >= 1.0 or any(abs((s1 if j else s0) - x) <= TOL_PONTA_PILAR for _k, s0, s1 in intervalos):
                continue
            # a ponta desenhada junto da face é prolongada: o nó `s` do apoio fica além de x (D-2031, D-2426)
            trecho = next(((z0 if j else z1, s) for z0, z1, s, _no in self.zonas.get(v.id, ()) if abs(min(max(s, z0), z1) - x) <= pg.TOL), (x,))
            de, ate = min(x, *trecho) - lig.NO_APOIO, max(x, *trecho) + lig.NO_APOIO
            achadas = [(abs((s1 if j else s0) - x), k) for k, s0, s1 in intervalos if de <= (s1 if j else s0) <= ate]
            if not achadas:
                self.aviso("K3-ARTICULACAO-SEM-TRECHO", f"{v.nome}: articulação em s = {x:.2f} m sem trecho de viga nessa ponta; "
                           "ignorada (D-2290)", v.id)
                continue
            k, p = min(achadas)[1], "j" if j else "i"
            if f <= 0.0:
                campos = {f"liberacoes_{p}": tuple(livre or gl == 4 for gl, livre in enumerate(getattr(self.barras[k], f"liberacoes_{p}")))}
            else:
                campos = {f"momento_imposto_{p}": (ct.arred(f),)}
            if not getattr(self.barras[k], f"liberacoes_{p}")[4]:
                self.barras[k] = replace(self.barras[k], **campos)

    def articulacoes_em_trecho(self, v, eixo, k0: int) -> None:
        """AT.1 (D-2290, «Articular um trecho» do TQS, docs.tqs.com.br doc. 3778: a articulação vai à grelha e ao
        pórtico): como `portico.articulacoes_em_trecho`, na barra da grelha que começa («inicio») ou termina («fim») no
        apoio da abscissa s. O vão vai até o apoio seguinte (pilar ou viga em que esta se apoia). AT.2 (rodadas
        EST-ART-LAT, -TOR e -TRA no TQS V26): na grelha só conta a flexão; flexão lateral, torção e translação não
        mudam nada nela (D-2292)."""
        arts = [a for a in (getattr(v, "articulacoes", None) or []) if isinstance(a, dict) and articulacao.articulada(a)]
        if not arts or self.p("articulacao_trecho_viga") < 0.5:
            return
        intervalos = [(k, *self.barras[k].origem[0].intervalo) for k in range(k0, len(self.barras))
                      if self.barras[k].tipo == "grelha_viga" and self.barras[k].origem
                      and self.barras[k].origem[0].elemento_id == v.id and self.barras[k].origem[0].intervalo]
        if not intervalos:
            return
        apoios = sorted({s for s, tipo, _r in self.estacoes.get(v.id, ()) if tipo == "pilar"}
                        | set(self.__dict__.get("_apoios_em_viga", {}).get(v.id, ())))
        comprimento = pg.comprimento(eixo)
        for a in arts:
            s, lado = float(a.get("s", 0.0)), a.get("lado", "inicio")
            k = articulacao.barra_da_ponta(intervalos, s, lado)
            if k is None:
                self.aviso("K3-ARTICULACAO-SEM-TRECHO", f"{v.nome}: articulação em s = {s:.2f} m sem trecho de viga "
                           "nessa ponta; ignorada (D-2290)", v.id)
                continue
            vao = articulacao.vao_do_trecho(s, lado, apoios, comprimento)
            ff = articulacao.fatores(a)[0]
            # AT.2c (D-2295): no apoio (pilar ou viga em que esta se apoia), o fator vai pelo momento imposto
            # (`engaste_parcial_nos_pilares`); fora deles, a mola em série (hipótese D-2294)
            if any(abs(s - x) <= articulacao.TOLERANCIA_PONTA for x in apoios):
                continue
            if ff >= 1.0:
                continue
            campo = "articulacao_i" if lado == "inicio" else "articulacao_j"
            self.barras[k] = replace(self.barras[k], **{campo: (ct.arred(ff), 1.0, 1.0, 1.0,
                                                                 ct.arred(max(vao, 1e-3)))})

    def degraus_da_viga(self, v, r, eixo, k0: int, abscissas: dict[str, float]) -> None:
        """D-2052 (VI.10f4, OBRA-7 08-TIPO-03, FOR0014M.GRE do TQS V26): o trecho da viga com excentricidade própria
        («EXC e» do trecho no LDF, `secoes_trecho[i]["exc"]`) fica com o eixo deslocado na grelha. A V614 (20/80 com o
        primeiro trecho 35/80, EXC 7,5 cm) tem no TQS as barras desse trecho em x = 25,760, no eixo do P6 (nós 11194,
        11109, 11195, 11275), as do outro em x = 25,835, e o degrau em y = 20,902 com duas barras RIGID (18 e 19,
        11275 → 11347 → 11348). Com a torção da viga dividida, a cortante que passa pelo degrau torce a viga e a ponta do
        P6 é puxada para baixo (GREANA01: cortante −4,30 tf no P6, a carga vai ao P1). Sem o degrau, um solver
        independente do .GRE do próprio TQS leva 3,3 tf do P1 ao P6 (P1 31,9 → 28,6; P6 14,9 → 17,9).
        Aqui: os nós da viga já criados (`abscissas`, nó → abscissa no eixo) andam o desvio do trecho deles; no vértice
        entre dois trechos de desvio diferente nasce um segundo nó, as barras do trecho de depois passam a ele e um elo
        rígido liga os dois. Só em vértice reto (trechos alinhados); nó que outra viga também usa não anda (aviso)."""
        pts = [tuple(map(float, q)) for q in r.pontos]
        pts = [q for k, q in enumerate(pts) if k == 0 or math.dist(q, pts[k - 1]) > pg.TOL]
        if len(pts) != len(eixo) or len(pts) < 3:
            return
        base = _deslocamento_lateral(r.b, r.alinhamento, r.excentricidade)
        secoes = {t["trecho"]: float(t["b"]) for t in getattr(r, "secoes_trecho", None) or []
                  if isinstance(t, dict) and "trecho" in t and "b" in t}
        desvios = []
        for i in range(len(pts) - 1):
            exc = excentricidade_do_trecho(r, i) - float(getattr(r, "excentricidade", 0.0) or 0.0)
            desvios.append(_deslocamento_lateral(secoes.get(i, r.b), r.alinhamento, r.excentricidade + exc) - base)
        if all(abs(d) <= pg.TOL for d in desvios):
            return
        acum = _acumulados(eixo)
        normais = []
        for a, c in zip(eixo, eixo[1:]):
            L = math.dist(a, c)
            normais.append((-(c[1] - a[1]) / L, (c[0] - a[0]) / L))
        degraus = [k for k in range(1, len(pts) - 1) if abs(desvios[k - 1] - desvios[k]) > pg.TOL]
        if any(abs(normais[k - 1][0] * normais[k][0] + normais[k - 1][1] * normais[k][1] - 1.0) > 1e-6 for k in degraus):
            self.aviso("K3-DEGRAU-VIGA", f"{v.nome}: trechos com excentricidades diferentes num vértice com mudança de "
                       "direção; eixo sem o degrau (D-2052)", v.id)
            return
        outras = {x.id for x, _r, _e in self.vigas} - {v.id}
        presos = [n for n in abscissas if any(o.elemento_id in outras for o in self.nos[n]["origem"])]

        def trecho(s):
            return min(range(len(desvios)), key=lambda i: 0.0 if acum[i] - pg.TOL <= s <= acum[i + 1] + pg.TOL
                       else min(abs(s - acum[i]), abs(s - acum[i + 1])))

        def celula(n):
            x, y, _z = self.nos[n]["xyz"]
            return (self.nos[n]["apoio"], math.floor(x / self.precisao), math.floor(y / self.precisao))

        def mover(n, d, i):
            if self.precisao > 0.0 and n in self._grade.get(celula(n), ()):
                self._grade[celula(n)].remove(n)
            x, y, z = self.nos[n]["xyz"]
            self.nos[n]["xyz"] = (ct.arred(x + normais[i][0] * d), ct.arred(y + normais[i][1] * d), z)
            if self.precisao > 0.0:
                self._grade[celula(n)].append(n)

        novos: dict[str, str] = {}
        origem = ct.OrigemAnalitica(v.id, v.revisao, "trecho_rigido", None, self.k, 1, "degrau_excentricidade")
        for n, s_n in sorted(abscissas.items(), key=lambda t: t[1]):
            if n in presos:
                if any(abs(desvios[i]) > pg.TOL for i in range(len(desvios))
                       if acum[i] - pg.TOL <= s_n <= acum[i + 1] + pg.TOL):
                    self.aviso("K3-DEGRAU-VIGA", f"{v.nome}: nó em comum com outra viga no trecho deslocado; o nó "
                               "fica no eixo desenhado (D-2052)", v.id)
                continue
            k = next((k for k in degraus if abs(s_n - acum[k]) <= pg.TOL), None)
            if k is None:
                i = trecho(s_n)
                if abs(desvios[i]) > pg.TOL:
                    mover(n, desvios[i], i)
                continue
            # vértice do degrau: o nó fica com o trecho de antes; o de depois ganha nó próprio e o elo rígido
            x, y, _z = self.nos[n]["xyz"]
            mover(n, desvios[k - 1], k - 1)
            xn, yn = x + normais[k][0] * desvios[k], y + normais[k][1] * desvios[k]
            chave = (ct.arred(xn), ct.arred(yn), ct.arred(self.z), CORPO, "")
            novo = ct.id_curto("N", *chave, "degrau", v.id)
            self.nos[novo] = {"xyz": chave[:3], "origem": [ct.OrigemAnalitica(v.id, v.revisao, "no", None, self.k, 1,
                                                                             "viga")], "apoio": ""}
            novos[n] = novo
            if self.precisao > 0.0:
                self._grade[celula(novo)].append(novo)
            self.barras.append(ct.BarraAnalitica(ct.id_curto("B", "elo_rigido", n, novo), "elo_rigido", n, novo,
                                                 (0.0, 0.0, 1.0), "", "", self.p("P17_formulacao"), LIVRE, LIVRE,
                                                 None, None, None, None, (), "", (origem,)))
        if not novos:
            return
        for j in range(k0, len(self.barras)):
            b = self.barras[j]
            if b.tipo != "grelha_viga" or not b.origem or b.origem[0].intervalo is None:
                continue
            s0, s1 = b.origem[0].intervalo
            for n, novo in novos.items():
                s_n = abscissas[n]
                if b.no_i == n and s0 >= s_n - pg.TOL:
                    b = replace(b, no_i=novo)
                if b.no_j == n and s1 >= s_n + pg.TOL and s0 >= s_n - pg.TOL:
                    b = replace(b, no_j=novo)
            self.barras[j] = b

    def trechos_rigidos_da_viga(self, v, r, eixo, sa, na, sb, nb):
        """K.3d5k (D-1078): trecho da viga dentro do pilar rígido do nó do apoio até a face menos 0,3·h (NBR 6118,
        14.6.2.1, nós de dimensões finitas, como o trecho rígido do pórtico). O .GRE do Piso 2 do EST-CT-D4-P2 (TQS V26)
        traz a V3 sobre o pilar-parede P6 (200 cm ao longo da viga, h = 50) com barras rígidas (seção 1) de 4,15 a 5,85 m:
        face 4,00 + 0,3 × 0,50. Sem isso a barra flexível entra 1 m no pilar, a viga cede sobre ele e a carga da laje vai
        às molas G11 em vez da viga (cortante da V3 no apoio de 6–7 kN contra 43–44 kN do TQS, R4e). Em pilar de 30 cm com
        viga de 50, a face menos 0,3·h cai no eixo: nada muda. O trecho rígido é elo rígido (sem carga, como a seção 1
        do TQS); a barra flexível começa onde ele termina."""
        if self.p("grelha_trecho_rigido_vigas") < 0.5 or r.perfil:                    # MET.20b2: a barra de aço vai ao eixo
            return sa, na, sb, nb
        fr = self.p("grelha_trecho_rigido_fracao_h")
        for lado in (0, 1):
            no, s_no, s_out = (na, sa, sb) if lado == 0 else (nb, sb, sa)
            zona = next((z for z in self.zonas.get(v.id, []) if z[3] == no), None)
            if zona is None or self.peca_assenta(v, s_no, "inicio" if lado == 0 else "fim"):
                continue
            s0, s1 = zona[0], zona[1]
            face = s1 if s_out > s_no else s0
            _b, h = secao_em(secoes_ao_longo(r), (face + s_out) / 2)
            if self.p("grelha_trecho_rigido_h_maior") >= 0.5:
                # VI.11c2q (D-2425, geometria especial, Tipo, V1 no P2 de 0,50: vão 1 com h = 0,40, vão 2 com 0,50): no
                # pilar em que a viga contínua muda de altura, o trecho rígido dos dois lados sai da MAIOR altura, como
                # o .GRE do TQS (nó 5,900 = face 5,75 + 0,3 × 0,50; DEPEV 0,10 do RELGER) e o pórtico (D-1973)
                oposta = s0 if face == s1 else s1
                fora = oposta - 1e-3 if face == s1 else oposta + 1e-3
                if 0.0 < fora < pg.comprimento(eixo):
                    h = max(h, secao_em(secoes_ao_longo(r), fora)[1])
            ext = abs(face - s_no) - fr * h
            if ext <= 1e-3 or ext >= abs(s_out - s_no) - pg.TOL:
                continue
            s_novo = s_no + (ext if s_out > s_no else -ext)
            origem = ct.OrigemAnalitica(v.id, v.revisao, "trecho_rigido", None, self.k, 1, "trecho_rigido_viga")
            # TR.3 (D-1432, OBRA-13 04-ÁTICO, V308 e V309 sobrepostas no P202): no apoio independente (G7) cada viga
            # tem o seu nó de apoio, e a ponta do trecho rígido é dela também. Duas vigas com a ponta do trecho rígido a
            # menos da precisão (0,06 mm) fundiam os dois nós num só, preso por elo aos dois apoios: elo entre nós
            # apoiados, que o solver recusa (S2-ELO-APOIO). O TQS dá um apoio a cada viga (GREFOR.LST: «Viga 308
            # apoio pilar 202» e «Viga 309 apoio pilar 202»)
            chave = self.nos[no]["apoio"] if self.nos[no]["apoio"].startswith(f"{v.id}|") else ""
            novo = self.no(*_ponto_em(eixo, s_novo), ct.OrigemAnalitica(v.id, v.revisao, "no", None, self.k, 1, "viga"),
                           apoio=chave and chave + "|rigido" or self._nos_da(v.id, _ponto_em(eixo, s_novo)))
            self.barras.append(ct.BarraAnalitica(ct.id_curto("B", "elo_rigido", no, novo), "elo_rigido", no, novo,
                                                 (0.0, 0.0, 1.0), "", "", self.p("P17_formulacao"), LIVRE, LIVRE,
                                                 None, None, None, None, (), "", (origem,)))
            if lado == 0:
                sa, na = s_novo, novo
            else:
                sb, nb = s_novo, novo
        return sa, na, sb, nb

    def mesas_do_portico(self) -> dict[str, list[tuple[float, float, ct.SecaoAnalitica]]]:
        """K.3d7a: seções T das vigas desta ocorrência pela regra do pórtico (P11, NBR 6118, item 14.6.2.2, D-53), para
        a mesma mesa nos dois modelos. O pórtico é gerado com a mesa ligada (o critério da grelha é `grelha_secao_t`,
        independente do `portico_secao_t`). Viga → [(s0, s1, seção)] pelo eixo analítico, o mesmo dos dois geradores."""
        from estructo.modelo import Criterio
        # D-1557: a grelha do TQS põe a mesa da capa na viga ao lado de nervurada ou treliçada (D-1056), o pórtico não;
        # a mesa da grelha segue o critério dela, `grelha_mesa_capa_nervurada`
        criterios = [c for c in self.projeto.criterios if c.chave not in ("portico_secao_t", "portico_mesa_capa_nervurada")]
        criterios.append(Criterio("portico_secao_t", 1.0, "edifício", self.ed.id))
        criterios.append(Criterio("portico_mesa_capa_nervurada", self.p("grelha_mesa_capa_nervurada"), "edifício",
                                  self.ed.id))
        snap = _portico_das_mesas(replace(self.projeto, criterios=criterios), self.ed)
        secoes = {x.id: x for x in snap.secoes}
        ids = {v.id for v, _r, _e in self.vigas}
        saida: dict[str, list] = defaultdict(list)
        for b in snap.barras:
            o = b.origem[0] if b.origem else None
            if (b.tipo == "portico" and o is not None and o.motivo == "trecho_viga" and o.elemento_id in ids
                    and o.ocorrencia == self.k and o.intervalo is not None):
                saida[o.elemento_id].append((*o.intervalo, secoes[b.secao_id]))
        return saida

    def secao_da_viga(self, r, mesas, s) -> str:
        """Seção da barra de viga com o meio na abscissa s: a T do trecho do pórtico que contém s (o mais próximo,
        dentro do pilar), com a inércia à torção da alma retangular, como a barra de viga da grelha do TQS; sem mesa,
        a retangular."""
        if r.perfil:                                                # MET.20b2
            achada = aco.secao(r.perfil)
            self.secoes.setdefault(achada.id, achada)
            return achada.id
        b, h = secao_em(secoes_ao_longo(r), s)                      # D-411: seção do trecho
        if peca.trabalha_como_peca(self.ed, r):
            return self.secao_da_peca(r, b, h, mesas, s)
        if not mesas:
            return self.secao(b, h)
        s0, s1, t = min(mesas, key=lambda m: 0.0 if m[0] <= s <= m[1] else min(abs(s - m[0]), abs(s - m[1])))
        if t.forma != "T":
            return self.secao(b, h)
        ident = ct.id_curto("S", "T_grelha", *(x for _n, x in t.dimensoes), t.iy)   # D-2326b: a T só da alma à parte
        if ident not in self.secoes:
            alma = sec.propriedades("retangular", {"b": b, "h": h})
            self.secoes[ident] = replace(t, id=ident, j=alma.j, j_aproximado=alma.j_aproximado)
        return ident

    def nos_comuns_no_mesmo_eixo(self) -> None:
        """D-2981: o nó da laje numa viga é também da outra viga cujo eixo passa a menos da precisão de igualar nós dele.
        Os apoios das duas no mesmo pilar, a até `APOIOS_JUNTOS`, são um nó só: o afastamento cresce dele até a outra ponta."""
        self._no_comum: dict[tuple[str, float], str] = {}
        if self.p("grelha_vigas_no_mesmo_eixo_nos_comuns") < 0.5 or self.precisao <= 0.0:
            return
        for i, (va, _ra, ea) in enumerate(self.vigas):
            for vb, _rb, eb in self.vigas[i + 1:]:
                if len(ea) != 2 and len(eb) != 2:
                    continue
                if va.id in self._rampas_separadas or vb.id in self._rampas_separadas:
                    continue                               # D-2998: a inclinada tem os nós dela
                (v, e), (w, f) = ((va, ea), (vb, eb)) if len(ea) == 2 and (
                    len(eb) != 2 or math.dist(*ea) <= math.dist(*eb)) else ((vb, eb), (va, ea))
                comp = math.dist(*e)
                afasta = [math.dist(q, _ponto_em(f, _abscissa(f, q))) for q in e]
                if max(afasta) > EIXOS_VIZINHOS:           # `v` (reta, a mais curta) corre ao longo de `w`
                    continue
                for k, q in enumerate(e):
                    if any(pv == pw and math.dist(_ponto_em(e, zv[2]), _ponto_em(f, zw[2])) <= APOIOS_JUNTOS + 1e-6
                           and abs(zv[2] - k * comp) <= max(zv[1] - zv[0], pg.TOL) + pg.TOL
                           for pv, zv in self._zonas_por_pilar(v.id) for pw, zw in self._zonas_por_pilar(w.id)):
                        afasta[k] = 0.0
                da_laje = {s for s, tipo, _r in self.estacoes[v.id] if tipo == "laje"} | \
                    {_abscissa(e, _ponto_em(f, s)) for s, tipo, _r in self.estacoes[w.id] if tipo == "laje"
                     and pg.distancia_ponto_segmento(_ponto_em(f, s), *e) <= EIXOS_VIZINHOS}
                for s in sorted(da_laje):
                    q = _ponto_em(e, s)
                    t = _abscissa(f, q)
                    longe = afasta[0] + (afasta[1] - afasta[0]) * s / comp
                    if longe >= self.precisao or self.zona(v.id, s) is not None or self.zona(w.id, t) is not None:
                        continue
                    de_w = _ponto_em(f, t)
                    no, outro = self._no_existente(q), self._no_existente(de_w)
                    if no and outro and no != outro:
                        continue                          # as lajes já chegam às duas ali: um nó em cada viga
                    no = no or outro
                    for viga in (v, w):
                        self.nos[no]["origem"].append(ct.OrigemAnalitica(viga.id, viga.revisao, "no", None, self.k, 1,
                                                                         MOTIVO_MESMO_EIXO))
                    if (d := math.dist(q, de_w)) > 1e-9:  # na linha que sai do apoio comum
                        self.nos[no]["xyz"] = (*(ct.arred(b + (a - b) * longe / d) for a, b in zip(q, de_w)),
                                               self.nos[no]["xyz"][2])
                    for viga, x in ((v, s), (w, t)):
                        self.estacoes[viga.id].append((x, "laje", False))
                        self._no_comum[viga.id, ct.arred(x)] = no

    def _no_existente(self, q) -> str | None:
        ident = ct.id_curto("N", ct.arred(q[0]), ct.arred(q[1]), ct.arred(self.z), CORPO, "")
        return ident if ident in self.nos else self._no_proximo(*q, "")

    def _zonas_por_pilar(self, viga_id: str) -> list[tuple[str, tuple]]:
        return [(o.elemento_id, z) for z in self.zonas[viga_id] for o in self.nos[z[3]]["origem"]
                if o.motivo == "apoio_viga_grelha"]

    def secao_da_peca(self, r, b, h, mesas, s) -> str:
        """PRE.6d (D-2920): a seção da peça pré-moldada, a mesma do pórtico, com a mesa da laje que ele achou."""
        t = min(mesas, key=lambda m: 0.0 if m[0] <= s <= m[1] else min(abs(s - m[0]), abs(s - m[1])))[2] if mesas else None
        abas, so_alma = peca.abas_da_laje(t)
        achada = peca.secao(self.ed, self.pav, r, b, h, abas, self.projeto.criterios, so_alma)
        if achada is None:
            return self.secao(b, h)
        self.secoes.setdefault(achada[0].id, achada[0])
        return achada[0].id

    def elos_de_encontro(self) -> None:
        feitos = set()                            # D-2998: a plana e a transversal chegam ao mesmo nó no topo da rampa
        for nos in self.pares_elo:
            ids = sorted({self.no_de_estacao.get((v.id, ct.arred(s))) for v, s, _e in nos} - {None})
            if len(ids) == 2 and tuple(ids) not in feitos:
                feitos.add(tuple(ids))
                a, b = ids
                origem = tuple(sorted((ct.OrigemAnalitica(v.id, v.revisao, "trecho_rigido", None, self.k, 1,
                                                          "encontro_vigas") for v, _s, _e in nos), key=_chave_origem))
                ident = ct.id_curto("B", "elo_rigido", a, b)
                self.barras.append(ct.BarraAnalitica(ident, "elo_rigido", a, b, (0.0, 0.0, 1.0), "", "",
                                                     self.p("P17_formulacao"), LIVRE, LIVRE, None, None, None, None,
                                                     (), "", origem))

    # --- cruzamentos dentro das vigas --------------------------------------------------------------------------------
    def cruzar_dentro_das_vigas(self) -> None:
        """D-3899 (FOR0004M, FOR0005M e FOR0006M.GRE da OBRA-6, TQS V25): numa viga inclinada em relação à malha, duas linhas da mesma laje
        podem se cruzar da face ao eixo da viga, e o TQS põe um nó ali como nos outros cruzamentos (34 pontos nas três plantas, todos a
        5 cm ou mais da ponta das linhas que acabam na viga, ou com a linha seguindo do outro lado). O trecho da face ao eixo não tinha esse
        nó e as duas linhas passavam sem se ligar. Os que ficam a menos de 5 cm da ponta saem depois, pela D-3126. É a mesma leitura
        da D-3785, que cuida da laje maciça (EST-OP-OBLIQUA, V26); aqui, as lajes com nervuras."""
        if self.p("grelha_cruzamento_dentro_da_viga") < 0.5:
            return
        folga = 2 * self.precisao
        tocos = defaultdict(lambda: ([], []))                  # por laje: tocos das linhas x e das y
        for i, b in enumerate(self.barras):
            if b.tipo == "grelha_laje" and b.origem and b.origem[0].motivo in ("malha_x_plastificada", "malha_y_plastificada"):
                tocos[b.origem[0].elemento_id][b.origem[0].motivo == "malha_y_plastificada"].append(
                    (i, self.nos[b.no_i]["xyz"][:2], self.nos[b.no_j]["xyz"][:2]))
        cortes = defaultdict(list)
        for laje_id, (tocos_x, tocos_y) in tocos.items():
            if laje_id not in self._com_nervuras:
                continue
            for i, a, b in tocos_x:
                u, lu = (b[0] - a[0], b[1] - a[1]), math.dist(a, b)
                for j, c, d in tocos_y:
                    if max(a[0], b[0]) < min(c[0], d[0]) or max(c[0], d[0]) < min(a[0], b[0]) or \
                            max(a[1], b[1]) < min(c[1], d[1]) or max(c[1], d[1]) < min(a[1], b[1]):
                        continue
                    v, lv = (d[0] - c[0], d[1] - c[1]), math.dist(c, d)
                    det = u[0] * v[1] - u[1] * v[0]
                    if abs(det) < 1e-6 * lu * lv:
                        continue
                    t = ((c[0] - a[0]) * v[1] - (c[1] - a[1]) * v[0]) / det
                    s = ((c[0] - a[0]) * u[1] - (c[1] - a[1]) * u[0]) / det
                    p = (a[0] + t * u[0], a[1] + t * u[1])
                    if folga < t * lu < lu - folga and folga < s * lv < lv - folga and \
                            (round(p[0], 3), round(p[1], 3)) not in self._sem_no:
                        cortes[i].append((t, p))
                        cortes[j].append((s, p))
        self._partir_nos_cruzamentos(cortes)

    def _partir_nos_cruzamentos(self, cortes) -> None:
        """Parte as barras de laje nos cruzamentos `cortes` (índice da barra → [(fração do comprimento, ponto)]), com nó comum em cada um."""
        for i, pontos in sorted(cortes.items()):
            b = self.barras[i]
            nos = [b.no_i, *(self.no(*p, b.origem[0]) for _t, p in sorted(pontos)), b.no_j]
            for k, (no_i, no_j) in enumerate(zip(nos, nos[1:])):
                pedaco = replace(b, no_i=no_i, no_j=no_j, liberacoes_i=b.liberacoes_i if k == 0 else LIVRE,
                                 liberacoes_j=b.liberacoes_j if k == len(nos) - 2 else LIVRE)
                if k == 0:
                    self.barras[i] = pedaco
                else:
                    ident = ct.id_curto("B", b.id, k)
                    self._ids_barras.add(ident)
                    self.barras.append(replace(pedaco, id=ident))
                    if b.id in self._largura_malha:
                        self._largura_malha[ident] = self._largura_malha[b.id]

    def cruzar_no_toco_do_pilar_a_viga(self) -> None:
        """D-4082 (FOR0005M e FOR0006M.GRE da OBRA-6, TQS V25): o toco de uma linha da laje que vai da face do pilar ao eixo de uma viga, de
        até duas vezes `grelha_distancia_contorno`, guarda o nó com a linha que o cruza, mesmo a menos de 5 cm das duas pontas. São os três
        tocos cruzados das plantas lidas de 11 obras (7,7 a 10,7 cm; P3, P6 e P101), os três com nó a 1,6 a 6,5 cm das pontas. Sem ele as duas
        linhas passavam uma sobre a outra: no P101 a V318 trocava 120 kN a menos com a laje no trecho junto do pilar."""
        self._nos_de_toco: set[str] = set()
        if self.p("grelha_cruzamento_toco_pilar_viga") < 0.5 or self.dmin <= 0.0:
            return
        presos, nas_vigas, lajes = {v.no for v in self.vinculos.values()}, set(), defaultdict(list)
        for i, b in enumerate(self.barras):
            if b.tipo == "elo_rigido":
                presos |= {b.no_i, b.no_j}
            elif b.tipo == "grelha_viga":
                nas_vigas |= {b.no_i, b.no_j}
            elif b.tipo == "grelha_laje" and b.origem:
                lajes[b.no_i].append(i)
                lajes[b.no_j].append(i)

        def xy(no):
            return self.nos[no]["xyz"][:2]

        def adiante(no, i):
            """A barra de laje que segue a `i` na mesma reta, além do nó `no`."""
            b = self.barras[i]
            a, q = xy(b.no_i if b.no_j == no else b.no_j), xy(no)
            u = (q[0] - a[0], q[1] - a[1])
            for k in lajes[no]:
                c = self.barras[k]
                r = xy(c.no_i if c.no_j == no else c.no_j)
                w = (r[0] - q[0], r[1] - q[1])
                if k != i and u[0] * w[0] + u[1] * w[1] > (1.0 - 1e-6) * math.hypot(*u) * math.hypot(*w) > 0.0:
                    return k
            return None

        tocos: dict[int, str] = {}                             # barra do toco → laje
        for ponta in sorted(nas_vigas & set(lajes)):
            for i in lajes[ponta]:
                cadeia, no, k = [], ponta, i
                while k is not None:
                    b = self.barras[k]
                    no = b.no_i if b.no_j == no else b.no_j
                    cadeia.append(k)
                    if math.dist(xy(ponta), xy(no)) > 2.0 * self.dmin + self.c_ponta_no_pilar() or no in nas_vigas:
                        break
                    if no in presos:
                        tocos.update(dict.fromkeys(cadeia, b.origem[0].elemento_id))
                        break
                    k = adiante(no, k)
        if not tocos:
            return
        folga = 2 * self.precisao
        cortes, pontos = defaultdict(list), []
        for i, laje_id in sorted(tocos.items()):
            a, b = xy(self.barras[i].no_i), xy(self.barras[i].no_j)
            lu = math.dist(a, b)
            for j, outra in enumerate(self.barras):
                if j == i or outra.tipo != "grelha_laje" or not outra.origem or outra.origem[0].elemento_id != laje_id:
                    continue
                c, d = xy(outra.no_i), xy(outra.no_j)
                lv, det = math.dist(c, d), (b[0] - a[0]) * (d[1] - c[1]) - (b[1] - a[1]) * (d[0] - c[0])
                if abs(det) <= 1e-6 * lu * lv:              # paralelas, ou uma barra de comprimento nulo
                    continue
                t = ((c[0] - a[0]) * (d[1] - c[1]) - (c[1] - a[1]) * (d[0] - c[0])) / det
                s = ((c[0] - a[0]) * (b[1] - a[1]) - (c[1] - a[1]) * (b[0] - a[0])) / det
                if not (-folga <= t * lu <= lu + folga and -folga <= s * lv <= lv + folga):
                    continue
                p = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
                pontos.append(p)
                if folga < t * lu < lu - folga and folga < s * lv < lv - folga:
                    cortes[i].append((t, p))
                    if j not in tocos:                         # o toco que cruza outro entra na vez dele
                        cortes[j].append((s, p))
        self._partir_nos_cruzamentos(cortes)
        self._nos_de_toco = {k for k, n in self.nos.items() if k not in nas_vigas and k not in presos
                             and any(math.dist(n["xyz"][:2], p) <= folga for p in pontos)}

    # --- trecho de laje solto ---------------------------------------------------------------------------------------
    def soltar_cruzamentos_junto_das_vigas(self) -> None:
        """D-3126 («Dist min para intersec prox a ponta de barra» do CRITGRE.DAT, 5 cm; .GRE do TQS V26 das OBRA-7 e OBRA-8): a linha da
        laje que TERMINA numa viga passa sem nó pelas linhas a até `grelha_distancia_contorno` da ponta dela, o eixo da viga (243 cruzamentos
        de 0,2 a 4,8 cm, 4 com nó; de 5,1 cm em diante todos têm). A que segue do outro lado da viga não acaba ali e guarda o nó (327 de 329 a
        2,9 e 3,0 cm). Com o nó, a linha de um pilar a 2 cm do eixo trocava com a viga até 190 kN em 30 cm. A linha que termina ganha nó
        próprio no cruzamento: as duas ficam uma sobre a outra, sem se ligar."""
        if self.p("grelha_cruzamento_junto_viga_sem_no") < 0.5 or self.dmin <= 0.0:
            return
        lajes, vigas, presos = defaultdict(list), defaultdict(list), {v.no for v in self.vinculos.values()}
        for i, b in enumerate(self.barras):
            if b.tipo == "elo_rigido":
                presos |= {b.no_i, b.no_j}
                continue
            onde = lajes if b.tipo == "grelha_laje" else vigas if b.tipo == "grelha_viga" else None
            if onde is not None:
                onde[b.no_i].append((i, b.no_j))
                onde[b.no_j].append((i, b.no_i))

        def direcao(a, b):
            p, q = self.nos[a]["xyz"], self.nos[b]["xyz"]
            c = math.dist(p[:2], q[:2])
            return ((q[0] - p[0]) / c, (q[1] - p[1]) / c) if c > 1e-9 else (0.0, 0.0)

        def seguem(no, u):
            return [(i, outro) for i, outro in lajes[no] if (w := direcao(no, outro))[0] * u[0] + w[1] * u[1] > 1.0 - 1e-6]

        for ponta in sorted(set(vigas) & set(lajes)):
            for _i, vizinho in sorted(lajes[ponta]):
                u = direcao(ponta, vizinho)
                if u == (0.0, 0.0) or seguem(ponta, (-u[0], -u[1])) or any(
                        abs((w := direcao(ponta, o))[0] * u[1] - w[1] * u[0]) < 1e-3 for _k, o in vigas[ponta]):
                    continue                                   # segue do outro lado, ou corre ao longo da viga
                no, chegou = vizinho, ponta
                while math.dist(self.nos[ponta]["xyz"][:2], self.nos[no]["xyz"][:2]) <= self.dmin + pg.TOL:
                    adiante = seguem(no, u)
                    if not adiante or no in presos or no in vigas or no in self._nos_de_toco:      # D-4082
                        break
                    da_linha = adiante + [(i, o) for i, o in lajes[no] if o == chegou]
                    outras = [x for x in lajes[no] if x not in da_linha]
                    proximo = adiante[0][1]
                    if any(seguem(no, tuple(-c for c in direcao(no, o))) for _k, o in outras):       # uma linha atravessa ali
                        d = self.nos[no]
                        novo = self.no(*d["xyz"][:2], d["origem"][0], f"ponta_na_viga|{ponta}")
                        self.nos[novo]["origem"] = list(d["origem"])
                        for i, o in da_linha:
                            b = self.barras[i]
                            self.barras[i] = replace(b, no_i=novo if b.no_i == no else b.no_i, no_j=novo if b.no_j == no else b.no_j)
                            lajes[o] = [(k, novo if k == i else q) for k, q in lajes[o]]
                        lajes[novo], lajes[no] = da_linha, outras
                        no = novo
                    chegou, no = no, proximo

    def ligar_macicas_as_nervuradas(self) -> None:
        """D-3128 (FOR0004M.GRE do Lazer e FOR0009M.GRE do Rooftop da OBRA-8, TQS V26): na borda comum da laje maciça com a nervurada, sem viga
        entre elas, as linhas das duas malhas não coincidem. O TQS corre uma barra pela borda, de ponta em ponta das linhas, com a altura da
        maciça e 1/20 da malha dela de largura (35 → 1,75 cm). Sem ela as nervuras terminavam soltas na borda e as duas lajes trabalhavam
        como se houvesse uma junta ali (10,6 mm no peso próprio do Rooftop, contra 3,3 mm no TQS)."""
        lidas = [(x, r) for x in sorted(self.pav.lajes, key=ordem_estavel) for r in (pt.ler(x, self.pav.id, self.k),) if len(r.contorno) >= 3]
        macicas, nervuradas = ([q for q in lidas if q[0].tipo == t] for t in ("Maciça", "Nervurada"))
        if not macicas or not nervuradas:
            return
        das_lajes: dict[str, list] = defaultdict(list)
        for b in self.barras:
            if b.tipo == "grelha_laje" and b.origem:
                das_lajes[b.origem[0].elemento_id].append(b)
        feitas = {frozenset((b.no_i, b.no_j)) for bs in das_lajes.values() for b in bs}
        largura = self.p("grelha_espacamento_macica") / DIVISOR_BARRA_DE_BORDA
        for mac, rm in macicas:
            modelo = next(iter(das_lajes.get(mac.id, ())), None)
            if modelo is None:
                continue
            contorno = [tuple(map(float, q[:2])) for q in rm.contorno]
            for nerv, rn in nervuradas:
                outro = [tuple(map(float, q[:2])) for q in rn.contorno]
                nos = {n for b in (*das_lajes[mac.id], *das_lajes.get(nerv.id, ())) for n in (b.no_i, b.no_j)}
                for a, c in zip(contorno, contorno[1:] + contorno[:1]):
                    comp = math.dist(a, c)
                    if comp <= pg.TOL:
                        continue
                    na_borda = []
                    for n in nos:
                        q = self.nos[n]["xyz"][:2]
                        if pg.distancia_ponto_segmento(q, a, c) <= TOL_BORDA_COMUM and _distancia_poligono(q, outro) <= TOL_BORDA_COMUM:
                            na_borda.append((((q[0] - a[0]) * (c[0] - a[0]) + (q[1] - a[1]) * (c[1] - a[1])) / comp ** 2, n))
                    cadeia = _cadeia_sem_coincidentes(sorted(na_borda), lambda i: self.nos[i]["xyz"][:2],
                                                      {v.no for v in self.vinculos.values()}, set(), 1e-3)
                    for (_t0, i), (_t1, j) in zip(cadeia, cadeia[1:]):
                        p, q = self.nos[i]["xyz"], self.nos[j]["xyz"]
                        m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
                        if frozenset((i, j)) in feitas or _distancia_poligono(m, outro) > TOL_BORDA_COMUM or \
                                any(pg.ponto_no_poligono(m, f) != pg.FORA for *_r, fs in self.faixas for f in fs):
                            continue
                        feitas.add(frozenset((i, j)))
                        o = modelo.origem[0]
                        origem = [replace(o, intervalo=None, motivo="borda_macica_nervurada")]
                        self.barra("grelha_laje", i, j, self.secao(largura, float(rm.espessura)), modelo.material_id, origem,
                                   modelo.modificadores[0][1][3] if modelo.modificadores else 1.0, largura=largura)

    def articular_bordas_das_lajes(self) -> None:
        """D-3170 (FOR0009M.GRE do Rooftop da OBRA-8 e as outras plantas dela, TQS V26): a barra da laje com apoio articulado imposto num lado
        («APO») tem o momento liberado na ponta que está nesse lado; a laje do outro lado da viga não muda. Fica como está a ponta que só
        chega a barras de laje (sem viga, elo ou apoio no nó), que perderia o equilíbrio."""
        lados = {x.id: r.bordas_articuladas for x in self.pav.lajes for r in (pt.ler(x, self.pav.id, self.k),) if r.bordas_articuladas}
        if not lados:
            return
        firmes = {v.no for v in self.vinculos.values()} | {n for b in self.barras if b.tipo != "grelha_laje" for n in (b.no_i, b.no_j)}
        for k, b in enumerate(self.barras):
            if b.tipo != "grelha_laje" or not b.origem or b.origem[0].elemento_id not in lados or b.origem[0].motivo == "borda_macica_nervurada":
                continue
            xy = [self.nos[n]["xyz"][:2] for n in (b.no_i, b.no_j)]
            for a, c in lados[b.origem[0].elemento_id]:
                di, dj = (pg.distancia_ponto_segmento(q, a, c) for q in xy)
                if min(di, dj) > TOL_BORDA_ARTICULADA or abs(di - dj) <= 1e-3:       # fora da borda, ou correndo sobre ela
                    continue
                p, no = ("i", b.no_i) if di < dj else ("j", b.no_j)
                if no in firmes:
                    livres = tuple(x or gl == 4 for gl, x in enumerate(getattr(self.barras[k], f"liberacoes_{p}")))
                    self.barras[k] = replace(self.barras[k], **{f"liberacoes_{p}": livres})

    def ligar_pelas_bordas(self) -> None:
        """T.10 (achado da VI.10 na OBRA-1, 02-SUPERIOR, L102: a sacada tem uma cunha entre duas bordas livres, de 0 a
        21 cm, ligada ao resto da laje só pelos cantos). As barras de laje que ficam sem caminho até um apoio se ligam
        por barras ao longo do contorno da laje, de nó em nó (com nós nos vértices), como as barras de contorno que o
        TQS põe nessas bordas (FOR0004M.GRE da OBRA-1: barras 311 a 318 sobre as duas bordas da cunha). Só age onde
        há trecho solto: o resto da grelha não muda. A seção, o material e a largura tributária são os de uma barra do
        trecho solto.
        SE.4: roda depois das molas do solo; antes delas o radier inteiro contava como solto e o contorno dele ganhava barras repetidas."""
        tol = 1e-3
        da_peca = {no for _v, no in self._laje_na_peca}         # PRE.6b: a borda da laje segue até a peça, sem se ligar ao pilar
        for laje in sorted(self.pav.lajes, key=ordem_estavel):
            todas = [b for b in self.barras if b.tipo == "grelha_laje" and b.origem
                     and b.origem[0].elemento_id == laje.id]
            if not todas:
                continue
            # D-3013: o resto reto entre um furo e o contorno (`_trecho_reto_entre_furos`) sai logo adiante; ligá-lo punha barras em toda a volta
            isolado = lambda b: self._trecho_reto_entre_furos([b]) and all(       # noqa: E731
                x is b or not {x.no_i, x.no_j} & {b.no_i, b.no_j} for x in self.barras)
            soltas = [b for b in self._barras_soltas(todas) if not isolado(b)]
            if not soltas or all(self._lasca(g) for g in self._grupos_de(soltas)):
                continue                                  # D-3897: só lascas, que saem logo adiante
            r = pt.ler(laje, self.pav.id, self.k)
            contorno = [tuple(map(float, q[:2])) for q in r.contorno]
            modelo = soltas[0]
            origem = list(modelo.origem)
            fj = modelo.modificadores[0][1][3] if modelo.modificadores else 1.0
            ativos = {n for b in soltas for n in (b.no_i, b.no_j)}
            feitas, novas = set(), 0
            mudou = True
            while mudou and any(not isolado(b) for b in self._barras_soltas(todas)):
                mudou = False
                for k in range(len(contorno)):
                    if k in feitas:
                        continue
                    a, c = contorno[k], contorno[(k + 1) % len(contorno)]
                    comp = math.dist(a, c)
                    if comp <= tol:
                        feitas.add(k)
                        continue
                    na_borda = []
                    for ident, d in self.nos.items():
                        if ident in da_peca:
                            continue
                        x, y = d["xyz"][0], d["xyz"][1]
                        t = ((x - a[0]) * (c[0] - a[0]) + (y - a[1]) * (c[1] - a[1])) / comp ** 2
                        if -1e-9 <= t <= 1 + 1e-9 and pg.distancia_ponto_segmento((x, y), a, c) <= tol:
                            na_borda.append((t, ident))
                    if not any(i in ativos for _t, i in na_borda):
                        continue
                    # D-2050 (OBRA-7, L8008 da 05-GARAGEM): o vértice que cai num nó já existente (o apoio do P540
                    # na viga, nó próprio do G7) usa esse nó; nós coincidentes na borda viram um só elo da cadeia
                    vertices = [(t, self.no(q[0], q[1], origem[0])) for t, q in ((0.0, a), (1.0, c))
                                if not any(math.dist(q, self.nos[i]["xyz"][:2]) <= tol for _t, i in na_borda)]
                    apoiados = {v.no for v in self.vinculos.values()}
                    cadeia = _cadeia_sem_coincidentes(sorted(set(na_borda) | set(vertices)),
                                                      lambda i: self.nos[i]["xyz"][:2], apoiados, ativos, tol)
                    for (_t0, i), (_t1, j) in zip(cadeia, cadeia[1:]):
                        if i != j:
                            self.barra("grelha_laje", i, j, modelo.secao_id, modelo.material_id, origem, fj,
                                       largura=modelo.largura_tributaria)
                            novas += 1
                    ativos |= {i for _t, i in cadeia}
                    feitas.add(k)
                    mudou = True
                    todas = [b for b in self.barras if b.tipo == "grelha_laje" and b.origem
                             and b.origem[0].elemento_id == laje.id]
                    break
            if novas:
                self.aviso("K3-BORDA-LIGADA", f"{laje.nome}: trecho de laje sem caminho até um apoio ligado por "
                           f"{novas} barra(s) ao longo do contorno (como as barras de contorno do TQS)", laje.id)

    def tirar_lascas_soltas(self) -> None:
        """BOT.3 (D-1425, OBRA-7 L413 no 06-LAZER): a viga poligonal curva (V802) deixa, entre os retângulos dos
        trechos, cunhas de laje de 1 cm por onde a reta da malha passa; a barra dessa cunha não toca em nada (nem viga
        nem o resto da laje) e a grelha parava em K3-SEM-APOIO. Grupo só de barras de laje, sem caminho até um apoio e
        com menos de `LASCA_SOLTA` de comprimento somado, sai com aviso: a carga de uma cunha de 1 cm é desprezível."""
        lajes = [b for b in self.barras if b.tipo == "grelha_laje"]
        soltas = self._barras_soltas(lajes)
        if not soltas:
            return
        tirar, isolados = set(), set()
        for g in self._grupos_de(soltas):
            if self._lasca(g):
                tirar |= {x.id for x in g}
            elif all(x.tipo == "grelha_laje" for x in g) and self._trecho_reto_entre_furos(g):
                tirar |= {x.id for x in g}
                isolados |= {x.id for x in g}
        if not tirar:
            return
        nos = {n for b in self.barras if b.id in tirar for n in (b.no_i, b.no_j)}
        por_laje = Counter(b.origem[0].elemento_id for b in self.barras
                           if b.id in tirar and b.id not in isolados and b.origem)
        por_laje_iso = Counter(b.origem[0].elemento_id for b in self.barras if b.id in isolados and b.origem)
        self.barras = [b for b in self.barras if b.id not in tirar]
        for n in nos - {x for b in self.barras for x in (b.no_i, b.no_j)}:
            if not any(v.no == n for v in self.vinculos.values()):
                del self.nos[n]
        nomes = {x.id: x.nome for x in self.pav.lajes}
        for e, n in sorted(por_laje.items()):
            self.aviso("K3-LASCA-SOLTA", f"{nomes.get(e, e)}: {n} barra(s) de lasca de laje sem "
                       f"ligação (menos de {LASCA_SOLTA * 100:g} cm ou dentro da quina de uma viga) fora da grelha "
                       "(D-1425, D-3857)", e)
        for e, n in sorted(por_laje_iso.items()):
            self.aviso("K3-TRECHO-ISOLADO", f"{nomes.get(e, e)}: {n} barra(s) de um trecho reto de laje preso entre "
                       f"furos, sem cruzamento nem apoio, fora da grelha (até {TRECHO_ISOLADO:g} m; D-2056)", e)

    def _grupos_de(self, barras) -> list[list]:
        """Os grupos de barras ligadas entre si, de todos os tipos, que contêm alguma de `barras`."""
        pai = {n: n for n in self.nos}

        def raiz(n):
            while pai[n] != n:
                pai[n] = pai[pai[n]]
                n = pai[n]
            return n
        for b in self.barras:
            pai[raiz(b.no_i)] = raiz(b.no_j)
        grupos = defaultdict(list)
        for b in self.barras:
            grupos[raiz(b.no_i)].append(b)
        return [grupos[r] for r in dict.fromkeys(raiz(b.no_i) for b in barras)]

    def _lasca(self, grupo) -> bool:
        """O grupo solto é só de barras de laje e tem menos de `LASCA_SOLTA` (D-1425) ou fica dentro da quina de uma viga (D-3857). D-3897: a
        laje que só tem lascas não ganha as barras do contorno. OBRA-6, 04-ATICO, L401: uma lasca de 1,2 cm na quina da V308 punha 376 barras em
        toda a volta da laje, também sobre os eixos das vigas; o FOR0006M.GRE do TQS V25 não tem nenhuma."""
        return all(x.tipo == "grelha_laje" for x in grupo) and (
            sum(math.dist(self.nos[x.no_i]["xyz"], self.nos[x.no_j]["xyz"]) for x in grupo) < LASCA_SOLTA or self._dentro_da_quina(grupo))

    def _dentro_da_quina(self, grupo) -> bool:
        """D-3857 (HIPÓTESE; OBRA-6, 04-ATICO, V302 com V318): na quina externa de duas vigas a cunha entre os retângulos dos trechos
        chega a meia largura da viga, mais que `LASCA_SOLTA`. O grupo solto que cabe todo no círculo de meia largura em volta da quina
        é concreto do encontro, não laje, e sai como a lasca da D-1425. Quina é o vértice interno do eixo de uma viga ou a ponta a que
        outra viga também chega (a ponta livre não: fora dela não há concreto). Até `LASCA_NA_QUINA` de comprimento somado, e nunca
        todas as barras de uma laje."""
        if sum(math.dist(self.nos[x.no_i]["xyz"], self.nos[x.no_j]["xyz"]) for x in grupo) > LASCA_NA_QUINA:
            return False
        ids = {x.id for x in grupo}
        lajes = {x.origem[0].elemento_id for x in grupo if x.origem}
        if lajes - {b.origem[0].elemento_id for b in self.barras if b.tipo == "grelha_laje" and b.origem and b.id not in ids}:
            return False
        pts = [self.nos[n]["xyz"][:2] for x in grupo for n in (x.no_i, x.no_j)]
        for v, r, eixo in self.vigas:
            for k, q in enumerate(eixo):
                if all(math.dist(p, q) <= r.b / 2 + pg.TOL for p in pts) and (0 < k < len(eixo) - 1 or any(
                        pg.distancia_ponto_segmento(q, a, c) <= ro.b / 2 + pg.TOL
                        for vo, ro, eo in self.vigas if vo.id != v.id for a, c in zip(eo, eo[1:]))):
                    return True
        return False

    def _trecho_reto_entre_furos(self, grupo) -> bool:
        """D-2056 (VI.10f5, OBRA-7 08-TIPO-03, L601 com `grelha_nervurada_celulas_tqs`): a nervura x = 39,775 passa
        por dois furos pequenos (F36, y 9,03 a 9,13, e F57, y 9,60 a 9,75) e as linhas que a cruzariam (y = 9,076 e
        9,686) também morrem neles: sobra entre os furos um trecho reto de 0,47 m sem cruzamento nenhum, e a grelha
        parava em K3-SEM-APOIO (mecanismo). No .GRE do TQS V26 a malha ali é outra (linhas próprias do maciço), sem o
        trecho solto. Grupo só de barras de laje, todas na mesma reta, com as duas pontas na borda de furo ou
        abertura, sem apoio e com até `TRECHO_ISOLADO` de comprimento sai como a lasca da D-1425, com aviso
        K3-TRECHO-ISOLADO: a carga de uma faixa de nervura de meio metro (≈ 0,1 tf) é desprezível diante da planta.
        D-2933: a outra ponta também pode estar onde o maciço acaba e começam os vazios da nervurada.
        O trecho solto no meio da laje, longe de furo, continua erro (pode ser laje de verdade sem apoio)."""
        if not grupo:
            return False
        pts = [self.nos[n]["xyz"][:2] for x in grupo for n in (x.no_i, x.no_j)]
        b = max(pts, key=lambda q: math.dist(pts[0], q))
        a = max(pts, key=lambda q: math.dist(b, q))             # as duas pontas do trecho
        L = math.dist(a, b)
        if L <= pg.TOL or L > TRECHO_ISOLADO:
            return False
        if not all(abs((b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0])) / L <= 1e-6 for q in pts):
            return False
        lajes, aberturas = self._regioes_de_laje()
        vazios = aberturas + [f for _c, fs in lajes for f in fs]
        # as duas pontas na borda de um furo ou abertura: o trecho no meio da laje (D-1425) continua erro
        no_furo = [any(_distancia_poligono(q, v) <= 1e-3 for v in vazios) for q in (a, b)]
        if any(no_furo) and not all(no_furo):
            no_furo[no_furo.index(False)] = self._onde_acaba_o_macico(grupo[0], a if no_furo[1] else b)
        return all(no_furo)

    def _onde_acaba_o_macico(self, barra, q) -> bool:
        """D-2933 (OBRA-7, L601 junto do P15): a linha do maciço nasce na borda da célula do último vazio, a meio intereixo
        do centro dele. Quando logo depois ela morre num furo, sobra um trecho de 0,14 m sem cruzamento."""
        laje = next((x for x in self.pav.lajes if barra.origem and x.id == barra.origem[0].elemento_id), None)
        n = getattr(laje and pt.ler(laje, self.pav.id, self.k), "nervura", None)
        if n is None or getattr(n.forma, "tipo", "") != "bidirecional" or not _nos_eixos(n.angulo):
            return False
        meio_x, meio_y = n.forma.intereixo_y / 2, n.forma.intereixo_x / 2          # ao longo de x e de y da planta
        if round(n.angulo / 90.0) % 2:
            meio_x, meio_y = meio_y, meio_x
        i = 0 if barra.origem[0].motivo.startswith("malha_x") else 1
        meios = (meio_x, meio_y)
        return any(abs(abs(q[i] - float(v.centro[i])) - meios[i]) <= 1e-3 and
                   abs(q[1 - i] - float(v.centro[1 - i])) <= meios[1 - i] + 1e-3 for v in n.vazios)

    def _barras_soltas(self, barras) -> list:
        """As barras da lista que não chegam a um apoio pela grelha montada até aqui. SE.4b: um trecho reto só sobre molas do solo conta como solto, porque
        gira em torno de si mesmo (a ponta de um radier de borda muito inclinada, com uma barra que não cruza nenhuma outra)."""
        pai = {n: n for n in self.nos}

        def raiz(n):
            while pai[n] != n:
                pai[n] = pai[pai[n]]
                n = pai[n]
            return n
        for b in self.barras:
            pai[raiz(b.no_i)] = raiz(b.no_j)
        solo = {raiz(v.no) for v in self.vinculos.values() if v.origem and v.origem[0].motivo == MOTIVO_BASE_ELASTICA}
        apoiados = {raiz(v.no) for v in self.vinculos.values() if not (v.origem and v.origem[0].motivo == MOTIVO_BASE_ELASTICA)}
        if solo - apoiados:
            pontos = defaultdict(list)
            for n in {n for b in self.barras for n in (b.no_i, b.no_j)}:
                pontos[raiz(n)].append(self.nos[n]["xyz"][:2])
            apoiados |= {g for g in solo - apoiados if not _alinhados(pontos[g])}
        return [b for b in barras if raiz(b.no_i) not in apoiados]

    # --- conferências ------------------------------------------------------------------------------------------------
    def apoiar_rampas(self) -> None:
        """D-2910 (FOR0003M.GRE do 03-TOPO-FUND2 da OBRA-7): a ponta da rampa sobre a viga fictícia apoia em Z em cada nó
        dela na linha da ponta, com giro livre; a carga vai ao apoio, não às vigas nem aos pilares da planta."""
        if self.nivel or not any(x.rampa for x in self.pav.lajes):
            return
        perdidas = rampas.ligacoes_perdidas(self.ed, self.pav.id, self.k)
        for laje in sorted(self.pav.lajes, key=ordem_estavel):
            if laje.id in perdidas:
                self.aviso("K3-RAMPA-SOLTA", f"{laje.nome}: a grelha não liga a rampa como ela é: {perdidas[laje.id]}; confira os "
                           "apoios, os esforços e a armadura (D-2910)", laje.id)
            r = pt.ler(laje, self.pav.id, self.k)
            pontas = rampas.pontas_apoiadas(r)
            if not pontas:
                continue
            nos = {n for b in self.barras if b.tipo == "grelha_laje" and b.origem and b.origem[0].elemento_id == laje.id
                   for n in (b.no_i, b.no_j)}
            origem = ct.OrigemAnalitica(laje.id, laje.revisao, "apoio", None, self.k, 1, rampas.MOTIVO_APOIO_RAMPA)
            for (px, py), (ux, uy) in pontas:
                na_linha = [n for n in sorted(nos) if abs((self.nos[n]["xyz"][0] - px) * ux + (self.nos[n]["xyz"][1] - py) * uy)
                            <= rampas.TOL_PLANTA]
                for n in na_linha:
                    if ct.id_curto("V", n) not in self.vinculos:
                        self.vinculo(n, origem, None)
                if not na_linha:
                    self.aviso("K3-RAMPA-SEM-APOIO", f"{laje.nome}: ponta da rampa em ({px:.2f}; {py:.2f}) sem nó da grelha; "
                               "fica sem o apoio", laje.id)

    def apoiar_vigas_inclinadas(self) -> None:
        """D-3127 (FOR0004M.GRE do Lazer e FOR0005M.GRE do Tipo 1 da OBRA-8, TQS V26): a viga inclinada que desce até o patamar apoia nas
        vigas dele, que o TQS tem na mesma grelha. Aqui o patamar é outra grelha (K.9a2) e a rampa ficava em balanço, pendurada no topo
        (−70 mm no peso próprio, contra −3 mm no TQS); a ponta ganha apoio em Z, com giro livre. No pórtico as duas já se encontram no
        mesmo nó. No Modelo VI a grelha entra inteira no pórtico e o apoio seria um chão que não existe: fica sem ele."""
        if self.nivel or self.ed.modelo_estrutural == "VI":
            return
        pontas = rampas.pontas_das_vigas_no_patamar(self.ed, self.pav.id, self.k)
        for viga, r, _eixo in self.vigas:
            nos = {n for b in self.barras if pontas.get(viga.id) and b.tipo == "grelha_viga" and b.origem
                   and b.origem[0].elemento_id == viga.id for n in (b.no_i, b.no_j)}
            for ponto in pontas.get(viga.id, ()) if nos else ():
                no = min(sorted(nos), key=lambda n: math.dist(self.nos[n]["xyz"][:2], ponto))
                if math.dist(self.nos[no]["xyz"][:2], ponto) <= float(r.b) and ct.id_curto("V", no) not in self.vinculos:
                    self.vinculo(no, ct.OrigemAnalitica(viga.id, viga.revisao, "apoio", None, self.k, 1,
                                                        rampas.MOTIVO_APOIO_VIGA_INCLINADA), None)

    def apoiar_vigas_nos_requadros(self) -> None:
        """D-4510 (AS.6k): a ponta da viga de aço que se apoia no requadro de uma abertura ganha apoio em Z, com giro livre, porque o requadro só existe no
        pórtico; a carga que ela leva a ele desce pelo pórtico. A que se apoia neles nas duas pontas fica também presa à torção numa delas, e a
        que só tem aquele apoio, engastada nele, como no pórtico. As que acabam no mesmo ponto não passam momento uma à outra. No Modelo VI o pórtico tem o
        requadro, e `modelo_vi` deixa estes apoios de fora."""
        achados = {} if self.nivel else rp.pontas_nos_requadros(self.ed, self.pav, self.k)
        if not achados:
            return
        chegam = defaultdict(list)
        for k, b in enumerate(self.barras):
            for n in (b.no_i, b.no_j):
                chegam[n].append(k)
        presos, acabam, nos_da = {v.no for v in self.vinculos.values()}, defaultdict(dict), {}
        for viga, _r, eixo in self.vigas:
            minhas = nos_da[viga.id] = sorted(n for n, x in chegam.items() for k in x
                                              if self.barras[k].tipo == "grelha_viga" and self.barras[k].origem[0].elemento_id == viga.id)
            for fim in achados.get(viga.id, ()) if minhas else ():
                no = min(minhas, key=lambda n: math.dist(self.nos[n]["xyz"][:2], eixo[fim]))
                acabam[no].setdefault(viga.id, (viga, fim))

        def segura(viga_id, no) -> bool:
            """Se o nó apoia a viga: vínculo, peça que não é viga nem laje, ou viga que passa por ele. A que também acaba ali não segura (`barras_soltas._tem_apoio`)."""
            vezes = defaultdict(int)
            for b in (self.barras[k] for k in chegam[no]):
                if b.tipo not in ("grelha_viga", "grelha_laje"):
                    return True
                if b.tipo == "grelha_viga" and b.origem[0].elemento_id != viga_id:
                    vezes[b.origem[0].elemento_id] += 1
            return no in presos or any(x > 1 for x in vezes.values())
        so_esta = {(v, no) for no, vigas in acabam.items() for v in vigas if not any(n != no and (v in acabam.get(n, ()) or segura(v, n)) for n in nos_da[v])}
        # sem as pontas que um pilar ou uma viga que passa ali já segura
        pontas = {no: [k for k in chegam[no] if self.barras[k].tipo == "grelha_viga"] for no, vigas in acabam.items()
                  if no not in presos and all(self.barras[k].tipo == "grelha_laje" or self.barras[k].origem[0].elemento_id in vigas for k in chegam[no])}
        engasta = {no for no in pontas if any((v, no) in so_esta for v in acabam[no])}
        torcao = {}                                          # nó → (viga que ele prende à torção, a outra ponta dela)
        for viga, _r, _eixo in self.vigas:
            minhas = sorted((no for no in pontas if viga.id in acabam[no]), key=lambda n: (len(acabam[n]), n))
            livre = next((no for no in minhas if no not in torcao), None)
            if len(minhas) > 1 and livre is not None and not engasta & set(minhas):
                torcao[livre] = viga.id, next(n for n in minhas if n != livre)
        for no, barras in pontas.items():
            vigas, (dona, outra) = acabam[no], torcao.get(no, (None, None))
            origens = [ct.OrigemAnalitica(v.id, v.revisao, "apoio", None, self.k, 1, rp.MOTIVO_APOIO) for v, _fim in vigas.values()]
            self.vinculo(no, origens[0], None)
            mudancas = {"origem": tuple(origens)}
            if no in engasta:
                mudancas["restricoes"] = (False, False, True, True, True, False)
            elif dona is not None:
                (x0, y0), (x1, y1) = (self.nos[n]["xyz"][:2] for n in (no, outra))
                c, s = ((x1 - x0) / math.dist((x0, y0), (x1, y1)), (y1 - y0) / math.dist((x0, y0), (x1, y1)))
                mudancas |= {"unidade_molas": "kN·m/rad", "molas": (("RX", rp.K_TORCAO * c * c), ("RY", rp.K_TORCAO * s * s)),
                             "acopladas": (("RX", "RY", rp.K_TORCAO * c * s),)}
            ident = ct.id_curto("V", no)
            self.vinculos[ident] = replace(self.vinculos[ident], **mudancas)
            soltas = [k for k in barras if (x := vigas[self.barras[k].origem[0].elemento_id]) and (x[0].id, no) not in so_esta and x[0].id != dona
                      and not (x[0].engaste_fim if x[1] else x[0].engaste_inicio)]
            for k in soltas[no not in engasta and len(soltas) == len(barras):]:          # uma fica presa ao nó, para o giro dele ter rigidez
                b, campo = self.barras[k], "liberacoes_i" if self.barras[k].no_i == no else "liberacoes_j"
                self.barras[k] = replace(b, **{campo: tuple(x or y for x, y in zip(getattr(b, campo), (False, False, False, False, True, False)))})

    def molas_base_elastica(self) -> None:
        """BE.1 (D-2090, medido no FOR0001M.GRE da 01-TOPO-FUND1 da OBRA-7, TQS V26): laje sobre base elástica («BEL k,
        kx, ky» na dimensão da laje do LDF; `Laje.base_elastica`). O TQS põe uma mola vertical de valor k (tf/m) em CADA
        nó de cruzamento da malha da laje (151 nós «RRE000» com 500 tf/m, borda ou meio, sem área de influência), e
        nenhuma nos nós de ponta (contorno, face do pilar, ponta plastificada) nem nos que já têm apoio (G11). SE.4a2 (D-2817,
        FOR0002M.GRE do EST-RADIER): têm mola também o cruzamento sobre o bordo livre, menos os cantos, e o que cai dentro do pilar
        que nasce na laje; e não há barra ao longo do bordo. A carga
        que vai ao solo pelas molas não desce às vigas nem aos pilares (GREFOR.LST: «Lajes cujo carregamento não foi
        distribuído para as vigas»). kx e ky não entram na grelha (giro e translação no plano livres no .GRE)."""
        com_bel = {}
        kv_laje: dict[str, float] = {}                     # BE.4 (D-2092): mola = kv × área de influência do nó
        for laje in self.pav.lajes:
            r = pt.ler(laje, self.pav.id, self.k)
            if rampas.nivel_na_grelha(r, self._das_rampas) != self.nivel:
                continue
            k = float(getattr(r, "base_elastica", 0.0) or 0.0)
            kv = self._kv_base_elastica(laje, r)
            if kv is not None:
                kv_laje[laje.id] = kv
            if k > 0.0 or laje.id in kv_laje:
                com_bel[laje.id] = (laje, k, [tuple(map(float, q)) for q in r.contorno])
        if not com_bel:
            return
        grau: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        lados: dict[str, list] = defaultdict(list)          # BE.4: (vetor, comprimento, outra ponta) das barras da laje no nó
        de_outro = set()
        for b in self.barras:
            dono = b.origem[0].elemento_id if b.origem else ""
            if b.tipo == "grelha_laje" and dono in com_bel:
                xi, yi = self.nos[b.no_i]["xyz"][:2]
                xj, yj = self.nos[b.no_j]["xyz"][:2]
                comp = math.hypot(xj - xi, yj - yi)
                for n in (b.no_i, b.no_j):
                    grau[n][dono] += 1
                    if comp > 0.0:
                        lados[n].append(((xj - xi) / comp, (yj - yi) / comp, comp, b.no_j if n == b.no_i else b.no_i))
            else:
                de_outro |= {b.no_i, b.no_j}
        com_mola, no_solo, molas = set(), set(), []
        em_planta = {n: self.nos[n]["xyz"][:2] for n in grau}
        na_borda = {n: any(len(c) >= 3 and pg.ponto_no_poligono(xy, c) == pg.BORDA for _l, _k, c in com_bel.values())
                    for n, xy in em_planta.items()}
        for no in sorted(grau):
            if no in de_outro or ct.id_curto("V", no) in self.vinculos:
                continue
            dono, n = max(grau[no].items(), key=lambda x: (x[1], x[0]))
            if n < 3:                                      # ponta de linha (contorno, face, trecho plastificado)
                continue
            laje, k, contorno = com_bel[dono]
            if len(contorno) >= 3 and pg.ponto_no_poligono(em_planta[no], contorno) == pg.FORA:
                continue
            if dono in kv_laje:
                k = kv_laje[dono] * area_de_influencia(lados_ate_a_borda(lados[no], na_borda, grau))
                if k <= 0.0:
                    continue
            molas.append((no, dono, k))
        fator = dict.fromkeys(com_bel, 1.0)
        for dono, kv in kv_laje.items():                   # junto do pilar, o nó que falta conta nos dois sentidos: nunca acima da área da laje
            laje, _k, contorno = com_bel[dono]
            area = pg.area(contorno) - sum(pg.area([tuple(map(float, q[:2])) for q in f]) for f in getattr(laje, "furos", None) or ())
            total = sum(k for _n, d, k in molas if d == dono)
            fator[dono] = min(1.0, kv * area / total) if total > 0.0 and area > 0.0 else 1.0
        for no, dono, k in molas:
            laje = com_bel[dono][0]
            k *= fator[dono]
            origem = ct.OrigemAnalitica(laje.id, laje.revisao, "apoio", None, self.k, 1, MOTIVO_BASE_ELASTICA)
            ident = ct.id_curto("V", no)
            self.vinculos[ident] = ct.Vinculo(ident, no, (False,) * 6, (("UZ", k),), "kN/m", False, (origem,))
            com_mola.add(dono)
            no_solo.add(no)
        self._estacas_do_radier(com_bel, com_mola, grau)
        # SE.4a2 (D-2817): sem barra ao longo do bordo livre, como o TQS; os cruzamentos do bordo ficam, na ponta das linhas que chegam
        presos = de_outro | {v.no for v in self.vinculos.values()} - no_solo
        self.barras = [b for b in self.barras if not (
            b.tipo == "grelha_laje" and (b.origem[0].elemento_id if b.origem else "") in com_mola
            and all(na_borda[n] and n not in presos for n in (b.no_i, b.no_j))
            and self._no_bordo(b, com_bel[b.origem[0].elemento_id][2]))]
        usados = {n for b in self.barras for n in (b.no_i, b.no_j)}
        for n in [n for n in grau if n not in usados]:
            self.nos.pop(n)                                # o canto, que só tinha as duas barras do bordo
        for dono in sorted(com_bel):
            laje, k, _c = com_bel[dono]
            if dono in com_mola and dono in kv_laje:
                self.aviso("K3-BASE-ELASTICA", f"{laje.nome}: laje sobre base elástica, kv {kv_laje[dono]:g} kN/m³ × área "
                           "de influência de cada nó da malha (a carga que vai ao solo não desce às vigas; D-2092)",
                           laje.id)
            elif dono in com_mola:
                self.aviso("K3-BASE-ELASTICA", f"{laje.nome}: laje sobre base elástica, mola vertical de {k:g} kN/m em "
                           "cada nó da malha, como o TQS (BEL; a carga que vai ao solo não desce às vigas; D-2090)",
                           laje.id)
            else:
                self.aviso("K3-BASE-ELASTICA-SEM-NO", f"{laje.nome}: laje sobre base elástica sem nó de malha livre; "
                           "molas não aplicadas (D-2090)", laje.id)

    def _estacas_do_radier(self, com_bel: dict, com_mola: set, grau: dict) -> None:
        """SE.5 (D-2819), como o TQS (FOR0002M.GRE do EST-RADIER-EST): a estaca tem nó próprio na posição lançada, só com as molas dela, ligado por
        barras RIGID aos cruzamentos da malha em volta, que continuam com a mola do solo. No próprio cruzamento, as molas dela somam à do solo."""
        from estructo.fundacoes import radier_estacas as res
        cargas: dict = {}
        if self.ed.modelo_estrutural != "VI":        # SE.5d (D-2850); no Modelo VI, com as reações do pórtico
            cargas, aviso = res.cargas_na_grelha(self.projeto, self.ed, self.pav.id, self.k)
            self.par.update({res.CARGA + e: ct.Parametro(res.CARGA + e, q, res.FONTE_DA_CARGA) for e, q in cargas.items()})
            if aviso:
                self.aviso("SE5-ESTACAS", aviso, self.pav.id)
        for dono in sorted(com_mola):
            laje, _k, _c = com_bel[dono]
            r = pt.ler(laje, self.pav.id, self.k)
            if not r.estacas:
                continue
            try:
                estacas = res.do_radier(self.projeto, self.ed, self.pav, r, self.z, cargas)
            except ValueError as erro:
                self.erro("SE5-ESTACAS", f"{laje.nome}: estacas do radier sem as molas ({erro})", laje.id)
                continue
            nos = [(n, self.nos[n]["xyz"]) for n in sorted(grau) if dono in grau[n] and ct.id_curto("V", n) in self.vinculos
                   and self.vinculos[ct.id_curto("V", n)].origem[0].motivo == MOTIVO_BASE_ELASTICA]
            for e in estacas:
                origem = ct.OrigemAnalitica(laje.id, laje.revisao, "apoio", None, self.k, 1, res.motivo(e.id))
                cantos = res.cruzamentos_da_estaca(e.x, e.y, nos, self.p("grelha_espacamento_macica"))
                n = cantos[0]
                if math.dist(self.nos[n]["xyz"][:2], (e.x, e.y)) > res.NO_CRUZAMENTO:
                    n = self.no(e.x, e.y, origem, apoio=origem.motivo)
                    ligacao = replace(origem, papel="trecho_rigido", motivo=res.MOTIVO_LIGACAO)
                    self.barras += [ct.BarraAnalitica(ct.id_curto("B", "elo_rigido", n, c), "elo_rigido", n, c, (0.0, 0.0, 1.0), "", "",
                                                      self.p("P17_formulacao"), LIVRE, LIVRE, None, None, None, None, (), "", (ligacao,)) for c in cantos]
                ident = ct.id_curto("V", n)
                v = self.vinculos.get(ident) or ct.Vinculo(ident, n, LIVRE, (), "", False, ())
                molas, acopladas = molas_da_matriz(matriz_das_molas(v.molas, v.acopladas) + e.rigidez(self.nos[n]["xyz"]), ("UZ", "RX", "RY"))
                self.vinculos[ident] = replace(v, molas=molas, acopladas=acopladas, origem=(*v.origem, origem), unidade_molas="kN/m e kN·m/rad")
            for texto in dict.fromkeys(a for e in estacas for a in e.avisos):
                self.aviso("SE5-ESTACAS", f"{laje.nome}: {texto}", laje.id)

    def _no_bordo(self, barra, contorno) -> bool:
        """A barra corre ao longo de um lado do contorno."""
        pontas = [self.nos[n]["xyz"][:2] for n in (barra.no_i, barra.no_j)]
        return any(all(pg.distancia_ponto_segmento(p, a, b) <= pg.TOL for p in pontas) for a, b in zip(contorno, contorno[1:] + contorno[:1]))

    def _kv_base_elastica(self, laje, r) -> float | None:
        """BE.4 (D-2092): kv (kN/m³) da laje sobre base elástica, na ordem: digitado (`base_elastica_kv`); pela tensão
        admissível digitada (`base_elastica_tensao_admissivel`); pela sondagem mais próxima do centroide
        (`base_elastica_nspt`: NSPT médio no bulbo abaixo da face inferior, `grelha_base_elastica_faixa_nspt`; σadm por
        `grelha_base_elastica_tensao_nspt`, N/5 ou Teixeira 1996). Tensão → kv pela correlação `grelha_base_elastica_correlacao_kv` (tabela do escritório ou Bowles).
        None = o k por nó do BEL."""
        correlacao = self.p("grelha_base_elastica_correlacao_kv")
        regra = self.p("grelha_base_elastica_tensao_nspt")
        res = kv_nspt.kv_da_laje(self.ed, r, self.z, correlacao, self.p("grelha_base_elastica_faixa_nspt"),
                                 self.p("grelha_base_elastica_prof_nspt"), regra)
        if res is None:
            return None
        if res == kv_nspt.SEM_SONDAGEM:
            self.aviso("K3-BASE-ELASTICA-SEM-SONDAGEM", f"{laje.nome}: kv pelo NSPT pedido, mas não há sondagem com "
                       "leitura abaixo da laje; fica o k do BEL (D-2092)", laje.id)
            return None
        if res.origem == "tensão":
            self._aviso_tabela(laje, res.sigma, correlacao)
            self.aviso("K3-BASE-ELASTICA-KV", f"{laje.nome}: kv = {res.kv:g} kN/m³ pela tensão admissível digitada "
                       f"{res.sigma:g} kPa ({correlacao}; D-2092)", laje.id)
        elif res.origem == "NSPT":
            s = res.sondagem
            for texto in s.avisos:
                self.aviso("K3-BASE-ELASTICA-NSPT", f"{laje.nome}: {texto}", laje.id)
            self._aviso_tabela(laje, s.sigma, correlacao)
            self.aviso("K3-BASE-ELASTICA-KV", f"{laje.nome}: kv = {s.kv:g} kN/m³ ({correlacao}) com σadm {regra} = "
                       f"{s.sigma:g} kPa, N médio {s.n_medio:.1f} ({s.leituras} leituras de {s.z0:.2f} a "
                       f"{s.z1:.2f} m) da sondagem {s.sondagem} a {s.distancia:.1f} m (D-2092)", laje.id)
        return res.kv

    def _aviso_tabela(self, laje, sigma, correlacao) -> None:
        if correlacao == kv_nspt.TABELA and sigma / kv_nspt.KGF_CM2 > kv_nspt.SIGMA_MAX_TABELA + 1e-9:
            self.aviso("K3-BASE-ELASTICA-NSPT", f"{laje.nome}: tensão admissível {sigma / kv_nspt.KGF_CM2:.2f} kgf/cm² "
                       "acima da tabela do escritório (3,95): kv extrapolado com kv = 2·σ (D-2092)", laje.id)

    def conferir_conectividade(self) -> None:
        pai = {n: n for n in self.nos}

        def raiz(n):
            while pai[n] != n:
                pai[n] = pai[pai[n]]
                n = pai[n]
            return n
        usados = set()
        for b in self.barras:
            usados |= {b.no_i, b.no_j}
            pai[raiz(b.no_i)] = raiz(b.no_j)
        for n, d in sorted(self.nos.items()):
            if n not in usados:
                self.erro("K3-NO-SOLTO", "nó sem barra", d["origem"][0].elemento_id if d["origem"] else "")
        apoiados = {raiz(v.no) for v in self.vinculos.values()}
        grupos = defaultdict(set)
        for b in self.barras:
            for o in b.origem:
                grupos[raiz(b.no_i)].add(o.elemento_id)
        nomes = {v.id: v.nome for v in self.pav.vigas} | {x.id: x.nome for x in self.pav.lajes}
        for r, elementos in sorted(grupos.items()):
            if r not in apoiados:
                lista = sorted(nomes.get(e, e) for e in elementos)
                self.erro("K3-SEM-APOIO", "barras da grelha sem caminho até um apoio (mecanismo): " + ", ".join(lista[:8])
                          + ("…" if len(lista) > 8 else ""), min(elementos))

    def gerar(self) -> ct.AnalysisSnapshot:
        self._nascendo: list = []
        self.ler_pilares()
        self.ler_vigas()
        self.ler_muros()
        self.zonas_nos_pilares()
        self.encontros()
        self.nascimentos_nas_vigas()
        self._apoios_g11: dict = {}
        self._g11_pilar: dict = {}
        self._lance_g11: dict = {}            # D-4281: nó da G11 na fundação → lance fictício dela
        self._face_pilar: dict = {}
        self._alem_pilar: dict = {}           # D-1976: nó da face de entrada → trecho da vigota além do pilar
        self._trechos_no_pilar: set = set()
        self._faces_da_malha: set = set()     # D-2125: nós das faces das linhas que atravessam o pilar
        self._cruza_passante: set = set()     # D-4287: pilares em que a linha cruza a viga que passa por eles
        self._malha_pilar: dict = {}          # D-2125: pilar → linhas guardadas por `dentro_do_pilar`
        self._ate_pilar: list = []            # D-2405: faces a que a linha chega depois do eixo da viga
        self._passa_junto: set = set()        # D-3891: (pilar, linha) que passa sem nó pela viga junto da face
        pilares, da_peca = self.pilares, self.pilares_com_a_laje_na_peca()
        self.pilares = [x for x in pilares if x[0].id not in da_peca]        # PRE.6b: a laje passa por eles e chega só à peça
        self.lajes()
        self.ligar_faces_alem_do_eixo()
        self.malha_dentro_dos_pilares()
        self.pilares = pilares
        self.unir_nos_nos_apoios_g11()
        self.molas_g11()
        self.nos_comuns_no_mesmo_eixo()
        self.barras_das_vigas()
        self.apoiar_vigas_nos_muros()
        self.elos_de_encontro()
        self.cruzar_dentro_das_vigas()
        self.cruzar_no_toco_do_pilar_a_viga()
        self.soltar_cruzamentos_junto_das_vigas()
        self.molas_base_elastica()
        self.apoiar_rampas()
        self.apoiar_vigas_inclinadas()
        self.apoiar_vigas_nos_requadros()
        self.ligar_macicas_as_nervuradas()
        self.ligar_pelas_bordas()
        self.articular_bordas_das_lajes()
        self.tirar_lascas_soltas()
        self.conferir_conectividade()
        ligados = {o.elemento_id for v in self.vinculos.values() for o in v.origem}
        # no nível auxiliar, o pilar que só atravessa o nível (sem viga nem laje dele) não é aviso
        for pilar, _poli, _c in self.pilares if (self.pav.vigas or self.pav.lajes) and not self.nivel else ():
            if pilar.id not in ligados:
                self.aviso("K3-PILAR-SEM-BARRA", f"{pilar.nome}: nenhuma viga nem laje desta planta chega a ele (não "
                           "recebe carga dela)", pilar.id)
        self.aviso("K3-PARAMETRO", "origem e ângulo da malha (G5) no padrão (0, 0, 0); torção das barras de laje pela "
                   "seção retangular dividida por G1 (base a conferir no CT-C3); molas G7 e G11 com rigidez no G04; "
                   "plastificação G12 no trecho sobre a viga, do eixo à face (D-55, a conferir no CT-C4); laje sobre pilar "
                   "sem viga com G11 desligado: nó no centroide, elo rígido G14 ou plastificação G13 (D-94, a conferir "
                   "no CT-C4 e no CT-C5); seção T das vigas pela mesa do pórtico (item 14.6.2.2), torção da alma; ainda não "
                   "aplicado: engaste parcial (G10)")
        if getattr(self.ed, "juntas", None) or len(getattr(self.ed, "corpos", ()) or ()) > 1:
            self.aviso("K3-CORPOS", "corpos e juntas dentro do edifício não separam a grelha: lance cada corpo como "
                       "um edifício do projeto (D-82)")
        materiais = [ct.MaterialAnalitico(self.material, float(self.ed.fck_do_pavimento(self.pav)))]
        rigid = self.elos_elasticos(materiais[0], self.p("grelha_elo_elastico_tqs") >= 0.5)
        if rigid is None and any(self._bracos_da_peca.values()):                    # PRE.6b: a barra rígida da peça é sempre barra
            rigid = self.material_rigido(materiais[0])
        if rigid is not None:
            materiais.append(rigid)
        pecas = {f"C{f:g}": f for _v, r, _e in self.vigas if (f := fck_final_da_peca(self.ed, r, "Viga")) is not None}
        pecas |= {f"C{f:g}": f for f in self._fck_da_laje.values()}
        materiais += [ct.MaterialAnalitico(m, f) for m, f in sorted(pecas.items()) if m != self.material]
        if any(r.perfil for _v, r, _e in self.vigas) or any(self.perfil_do_pilar(p) for p, _poli, _c in self.pilares):
            materiais.append(aco.material())
        soltos = self.giros_sem_rigidez()
        nos = tuple(sorted((ct.NoAnalitico(i, *d["xyz"], soltos.get(i, GL_GRELHA), CORPO, self.pav.id, self.k,
                                           tuple(sorted(d["origem"], key=_chave_origem)))
                            for i, d in self.nos.items()), key=lambda n: (n.x, n.y, n.z, n.id)))
        snap = ct.AnalysisSnapshot(
            ct.VERSAO_ESQUEMA, self.projeto.revisao, hash_do_modelo(self.projeto, self.ed), "IV_grelha",
            GERADOR, tuple(sorted(self.par.values(), key=lambda x: x.chave)), nos,
            tuple(sorted(self.barras, key=self._ordem_barra)), tuple(sorted(self.secoes.values(), key=lambda x: x.id)),
            tuple(materiais), (),
            tuple(sorted(self.vinculos.values(), key=lambda x: x.id)),
            (ct.ConjuntoRigidez(CONJUNTO, "rigidez integral; torção dividida por G1 (lajes) e G2 (vigas)"),),
            tuple(sorted(set(self.diag), key=lambda d: (d.gravidade, d.codigo, d.elemento_id, d.mensagem))))
        # K.6: checagem sem solver; nó solto e grupo sem apoio o gerador já deu com os nomes dos elementos
        return checagem.anexar(ct.com_hash(snap), omitir=("K6-NO-SOLTO", "K6-SEM-APOIO"))


    @staticmethod
    def material_rigido(concreto: ct.MaterialAnalitico) -> ct.MaterialAnalitico:
        return replace(concreto, id=f"{concreto.id}_RIGID", fator_e=FATOR_E_RIGID,
                       nota="barra RIGID do .GRE do TQS: 10·E do concreto (D-2419)")

    def elos_elasticos(self, concreto: ct.MaterialAnalitico, todos: bool = True) -> ct.MaterialAnalitico | None:
        """D-2419 (21/12/2026, .GRE do TQS V25: Piso 1 do modelo de geometria e Piso 2 da obra-padrão): o TQS liga a laje e
        a viga ao pilar por barras RIGID, elásticas: material 2 com 10 vezes o E (e o G) do concreto e a seção 1 do .GRE
        (1 × 1 m, I = b·h³/12, torção do retângulo sem divisor). Junto do P2 girado da geometria, a nervura entre duas
        delas leva 4,75 tf ao nó da V1 (com elo de corpo rígido, nada: Vk esq. da V1 7,46 × 5,01 kN). Aqui cada elo rígido
        com comprimento ganha essa seção e esse material e o solver o monta como barra (`snapshot.elo_elastico`); os
        outros módulos seguem vendo o elo (tipo `elo_rigido`). None sem elo com comprimento. Sem `todos`, só os da estaca do radier (D-2819): os
        cruzamentos que eles ligam têm mola do solo, e um corpo rígido só aceita um nó apoiado."""
        from estructo.fundacoes.radier_estacas import MOTIVO_LIGACAO
        material = self.material_rigido(concreto)
        pos = {i: d["xyz"] for i, d in self.nos.items()}
        elos = [k for k, b in enumerate(self.barras)
                if b.tipo == "elo_rigido" and not b.secao_id and (todos or b.origem[0].motivo == MOTIVO_LIGACAO) and math.dist(pos[b.no_i], pos[b.no_j]) > 1e-4]
        if not elos:                                      # sem elo, sem o material nem a seção (o snapshot de antes)
            return None
        secao = self.secao(LADO_RIGID, LADO_RIGID)
        for k in elos:
            self.barras[k] = replace(self.barras[k], secao_id=secao, material_id=material.id,
                                     modificadores=((CONJUNTO, (1.0, 1.0, 1.0, 1.0)),))
        return material

    def giros_sem_rigidez(self) -> dict:
        """Nó em que todas as barras são colineares e nenhuma tem rigidez à torção (fJ = 0 em todos os conjuntos, ou a
        torção liberada na ponta), sem vínculo de giro: o giro em torno do eixo das barras não tem rigidez nenhuma e o
        solver acusaria mecanismo. Acontece com as linhas da malha do capitel da nervurada como o TQS (D-1076/D-1082:
        seção «s8» sem torção) quando a linha é partida num nó sem barra transversal (OBRA-7, 07-TIPO-01, L505, 14/12/
        2026). O giro fica preso (GL inativo): ele não tem rigidez nem recebe momento das barras, então nada muda no
        resto. Só para eixo alinhado com X ou Y (GL global RX ou RY). Devolve {nó: gl_ativos}."""
        por_no: dict[str, list] = {}
        for b in self.barras:
            por_no.setdefault(b.no_i, []).append((b, 3))
            por_no.setdefault(b.no_j, []).append((b, 9))
        com_vinculo = {v.no for v in self.vinculos.values() if any(v.restricoes[3:5]) or any(
            gl in ("RX", "RY") for gl, _k in v.molas) or v.mola_regra is not None}
        saida = {}
        for no, lista in por_no.items():
            if no in com_vinculo:
                continue
            eixo = None
            for b, k in lista:
                pa, pb = self.nos[b.no_i]["xyz"], self.nos[b.no_j]["xyz"]
                L = math.dist(pa[:2], pb[:2])
                if L < 1e-9:
                    eixo = None
                    break
                t = ((pb[0] - pa[0]) / L, (pb[1] - pa[1]) / L)
                if eixo is None:
                    eixo = t
                elif abs(eixo[0] * t[1] - eixo[1] * t[0]) > 1e-6:
                    eixo = None
                    break
                fjs = [m[3] for _c, m in b.modificadores] or [1.0]
                liberada = (b.liberacoes_i if k == 3 else b.liberacoes_j)[3]
                if max(fjs) > 0.0 and not liberada:
                    eixo = None
                    break
            if eixo is None:
                continue
            if abs(abs(eixo[0]) - 1.0) < 1e-9:
                saida[no] = (False, False, True, False, True, False)        # barras em X: RX sem rigidez
            elif abs(abs(eixo[1]) - 1.0) < 1e-9:
                saida[no] = (False, False, True, True, False, False)        # barras em Y: RY sem rigidez
        return saida


def gerar(projeto, edificio, pavimento_id: str, ocorrencia: int = 1, nivel: int = 0) -> ct.AnalysisSnapshot:
    """Grelha da ocorrência da planta (Modelo IV; as cargas entram com `cargas.carregar_grelha`, K.4b2). Erro nos diagnósticos bloqueia o solver.
    K.9a2 (D-112): `nivel` > 0 dá a grelha só dos elementos do nível auxiliar, na cota dele; a do nível 0 deixa esses
    elementos de fora (sem mudar o resto)."""
    return _Gerador(projeto, edificio, pavimento_id, ocorrencia, nivel).gerar()


# GR.8: tolerâncias do contorno livre (nível 240 do desenho da grelha)
TOL_BORDA_VIGA = 0.01          # m além da meia largura da viga: o lado na face (ou no eixo) da viga está sobre ela
SENO_PARALELO = math.sin(math.radians(2.0))   # lado e viga paralelos até 2°: só então a viga tira o lado
TRECHO_MINIMO = 1e-3           # m: sobra menor que isto não sai


def _trechos_cobertos(a, b, faixas) -> list[tuple[float, float]]:
    """Os intervalos [t0, t1] (0..1) do segmento a→b dentro das faixas (quadriláteros convexos), pelo corte de
    Cyrus–Beck."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    saida = []
    for poli in faixas:
        area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(poli, poli[1:] + poli[:1]))
        t0, t1 = 0.0, 1.0
        for p, q in zip(poli, poli[1:] + poli[:1]):
            ex, ey = q[0] - p[0], q[1] - p[1]
            nx, ny = (ey, -ex) if area > 0 else (-ey, ex)          # normal para fora
            num = nx * (a[0] - p[0]) + ny * (a[1] - p[1])
            den = nx * dx + ny * dy
            if abs(den) < 1e-15:
                if num > 0:
                    t0, t1 = 1.0, 0.0
                    break
                continue
            t = -num / den
            if den < 0:
                t0 = max(t0, t)
            else:
                t1 = min(t1, t)
        if t1 > t0:
            saida.append((t0, t1))
    return saida


def bordas_livres(projeto, edificio, pavimento_id: str, ocorrencia: int = 1, nivel: int = 0) -> list[tuple]:
    """GR.8: os lados do contorno das lajes do nível que não correm sobre uma viga dele, como o nível 240 do
    GRE####.DWG do TQS (medido em três pavimentos contra o .LDF, 16/12/2026: sai todo lado livre, LIV fora de viga, e
    todo lado no pilar; não saem os lados sobre viga nem os apoiados). Um lado comum a duas lajes sai nas duas. A viga
    só tira do lado o trecho paralelo (até 2°) dentro da faixa dela (meia largura + 1 cm, o lado na face ou no eixo);
    o lado que a atravessa sai inteiro. O topo de um muro em que a laje apoia conta como viga (o APO do TQS).
    Devolve [((x0, y0), (x1, y1))] na ordem do contorno de cada laje."""
    from estructo.piscinas.cargas_edificio import lajes_das_piscinas
    g = _Gerador(projeto, edificio, pavimento_id, ocorrencia, nivel)
    g.ler_vigas()
    g.ler_muros()
    faixas_viga = []
    for _v, r, eixo, _fx in g.faixas:
        larg = float(r.b) + 2.0 * TOL_BORDA_VIGA
        for a, b in zip(eixo, eixo[1:]):
            L = math.dist(a, b)
            if L <= pg.TOL:
                continue
            faixas_viga.append((((b[0] - a[0]) / L, (b[1] - a[1]) / L), _faixa(a, b, larg)))   # até a ponta do eixo
    das_piscinas = lajes_das_piscinas(g.pav)
    saida = []
    for laje in sorted(g.pav.lajes, key=ordem_estavel):
        if laje.id in das_piscinas or laje.id in g._patamares_soltos:
            continue
        r = pt.ler(laje, g.pav.id, g.k)
        if rampas.nivel_na_grelha(r, g._das_rampas) != nivel or len(r.contorno) < 3:
            continue
        faixas = list(faixas_viga)
        for _m, linha, fx in g.muros_da_laje(r):
            for (a, b), poli in zip(zip(linha, linha[1:]), fx):
                L = math.dist(a, b)
                if L > pg.TOL:
                    faixas.append((((b[0] - a[0]) / L, (b[1] - a[1]) / L), [tuple(q) for q in poli]))
        contorno = [tuple(map(float, q)) for q in r.contorno]
        for a, b in zip(contorno, contorno[1:] + contorno[:1]):
            L = math.dist(a, b)
            if L <= TRECHO_MINIMO:
                continue
            w = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
            paralelas = [poli for u, poli in faixas if abs(u[0] * w[1] - u[1] * w[0]) <= SENO_PARALELO]
            cobertos = sorted(_trechos_cobertos(a, b, paralelas))
            t = 0.0
            for t0, t1 in cobertos + [(1.0, 1.0)]:
                if (t0 - t) * L > TRECHO_MINIMO:
                    saida.append(((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])),
                                  (a[0] + t0 * (b[0] - a[0]), a[1] + t0 * (b[1] - a[1]))))
                t = max(t, t1)
    return saida


def niveis_da_planta(edificio, pavimento_id: str, ocorrencia: int = 1) -> list[int]:
    """K.9a2: níveis com grelha nesta ocorrência: 0 e os auxiliares que têm viga ou laje (pela leitura da ocorrência)."""
    from estructo.analitico import escadas as _esc
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    soltos = _esc.patamares_soltos(edificio, pavimento_id, ocorrencia)    # BOT.4 (D-1428): fora da grelha do nível
    das_rampas = rampas.grupo(edificio, pavimento_id, ocorrencia)
    usados = {rampas.nivel_na_grelha(pt.ler(x, pavimento_id, ocorrencia), das_rampas) for x in (*pav.vigas, *pav.lajes)
              if x.id not in soltos}
    return sorted({0} | {n for n in usados if isinstance(n, int) and n > 0})


# --- geometria ---------------------------------------------------------------------------------------------------
def _mesmo_contorno(a, b) -> bool:
    return len(a) == len(b) and all(math.dist(p, q) <= 1e-6 for p, q in zip(a, b))


def poli_do(pilares, pilar):
    return next(poli for p, poli, _c in pilares if p.id == pilar.id)


def _leqv(lepmol: float, bw: float, largura: float) -> float:
    """D-183 (CT-D1, medido no GREFOR.LST do TQS V26; não conferido no V22): largura equivalente do pilar fictício da mola G7,
    Leqv = mín(LEPMOL·bw; Lapo), Lapo a largura do pilar no apoio, perpendicular à viga."""
    return min(lepmol * bw, largura)


def _raio_do_circulo(poli) -> float:
    """Raio do pilar circular pelo contorno: o do vértice no polígono de 16 lados do TQS (D-4083, inscrito) e o de mesma área no do desenho
    (D-81, `circulo_pilar`)."""
    if len(poli) == 16:
        return math.dist(poli[0], pg.centroide(poli))
    return math.sqrt(pg.area(poli) / math.pi)


def cordas_no_apoio(poli, ponto, t) -> tuple[float, float] | None:
    """D-375: (Capo, Lapo) do pilar poligonal no apoio da viga. Capo = comprimento do trecho da reta ponto + λ·t dentro do
    polígono (com a borda) que contém o ponto, ou o mais próximo dele; Lapo = trecho da perpendicular pelo meio de
    Capo. None se a reta não corta o polígono."""
    trechos = _dentro(ponto, t, poli, borda=True)
    if not trechos:
        return None
    t0, t1 = min(trechos, key=lambda tr: 0.0 if tr[0] - 1e-9 <= 0.0 <= tr[1] + 1e-9 else min(abs(tr[0]), abs(tr[1])))
    meio = (ponto[0] + (t0 + t1) / 2 * t[0], ponto[1] + (t0 + t1) / 2 * t[1])
    n = (-t[1], t[0])
    lados = [tr for tr in _dentro(meio, n, poli, borda=True) if tr[0] - 1e-9 <= 0.0 <= tr[1] + 1e-9]
    if not lados or t1 - t0 <= pg.TOL:
        return None
    return t1 - t0, lados[0][1] - lados[0][0]


def _eh_retangulo(poli) -> bool:
    """4 vértices com ângulos retos (pilar retangular, em qualquer giro)."""
    if len(poli) != 4:
        return False
    lados = [(poli[(i + 1) % 4][0] - poli[i][0], poli[(i + 1) % 4][1] - poli[i][1]) for i in range(4)]
    comp = [math.hypot(*v) for v in lados]
    return min(comp) > pg.TOL and all(abs(lados[i][0] * lados[(i + 1) % 4][0] + lados[i][1] * lados[(i + 1) % 4][1])
                                      <= 1e-9 * comp[i] * comp[(i + 1) % 4] for i in range(4))


def _inclinacao_no_retangulo(poli, t) -> tuple[float, float, float] | None:
    """Pilar retangular (4 vértices, ângulos retos) com a viga fora dos lados dele (|sen φ·cos φ| > tolerância):
    (cos φ, lado ao longo da viga, lado através), φ ângulo entre a viga e o lado mais próximo. None se o pilar não é
    retângulo ou se a viga está alinhada com um lado."""
    if len(poli) != 4:
        return None
    lados = [(poli[(i + 1) % 4][0] - poli[i][0], poli[(i + 1) % 4][1] - poli[i][1]) for i in range(4)]
    comp = [math.hypot(*v) for v in lados]
    if min(comp) <= pg.TOL:
        return None
    for i in range(4):
        a, b = lados[i], lados[(i + 1) % 4]
        if abs(a[0] * b[0] + a[1] * b[1]) > 1e-9 * comp[i] * comp[(i + 1) % 4]:
            return None
    u = (lados[0][0] / comp[0], lados[0][1] / comp[0])
    cu = abs(u[0] * t[0] + u[1] * t[1])               # |cos| entre a viga e o lado 0
    su = abs(u[0] * t[1] - u[1] * t[0])
    if cu * su <= INCLINACAO_TOLERADA:
        return None
    if cu >= su:                                      # o lado 0 é o mais próximo da direção da viga
        return cu, comp[0], comp[1]
    return su, comp[1], comp[0]


def _direcao_em(eixo, s) -> tuple[float, float]:
    """Direção unitária do trecho do eixo que contém a abscissa s."""
    acum = 0.0
    melhor = None
    for a, b in zip(eixo, eixo[1:]):
        L = math.dist(a, b)
        if L <= pg.TOL:
            continue
        melhor = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        if s <= acum + L + pg.TOL:
            return melhor
        acum += L
    return melhor


def _chave_origem(o: ct.OrigemAnalitica):
    return (o.elemento_id, o.papel, o.intervalo or (), o.ocorrencia, o.motivo)


def _divididos(params: list[float], maximo: float) -> list[float]:
    """K.3d6a (D-97): cada intervalo mais longo que `maximo` vira n = teto(L / máximo) partes iguais (0 desliga)."""
    if maximo <= 0.0:
        return list(params)
    saida = [params[0]]
    for a, b in zip(params, params[1:]):
        n = max(1, math.ceil((b - a) / maximo - 1e-9))
        saida += [a + (b - a) * i / n for i in range(1, n)] + [b]
    return saida


def _linhas_de(minimo: float, maximo: float, origem: float, e: float) -> list[float]:
    """K.3d8b: linhas origem + k·e dentro de [mínimo, máximo] (as nervuras da fôrma)."""
    k = math.ceil((minimo - origem) / e - 1e-9)
    saida = []
    while origem + k * e <= maximo + 1e-9:
        saida.append(round(origem + k * e, 9))
        k += 1
    return saida


MOTIVO_MURO, MOTIVO_MURO_ISOLADO = MOTIVOS_MURO = ("apoio_muro_grelha", "apoio_muro_isolado")


def _motivo_muro(m) -> str:
    """Motivo do apoio de muro na grelha: integrado (S.7d, vai ao topo do muro no pórtico) ou não (S.7e2, vai ao
    cálculo isolado do muro)."""
    return MOTIVO_MURO if m.integrado else MOTIVO_MURO_ISOLADO


def _faixa(a, b, largura) -> list[tuple[float, float]]:
    L = math.dist(a, b)
    nx, ny = -(b[1] - a[1]) / L * largura / 2, (b[0] - a[0]) / L * largura / 2
    return [(a[0] - nx, a[1] - ny), (b[0] - nx, b[1] - ny), (b[0] + nx, b[1] + ny), (a[0] + nx, a[1] + ny)]


def _reta(direcao: str, c: float):
    """Linha da malha: x = c (barras na direção y) ou y = c (direção x), como ponto e direção."""
    return ((c, 0.0), (0.0, 1.0)) if direcao == "y" else ((0.0, c), (1.0, 0.0))


def _pedacos_da_faixa(faixa, folga: float = 1e-3) -> list[tuple[float, float]]:
    """D-2053 (VI.10f, OBRA-7 08-TIPO-03, V620 de P13 a P13; FOR0014M.GRE do TQS V26): os trechos do eixo da viga dentro
    do pilar, em pares (entrada, saída) como `zonas_nos_pilares` os junta, unidos onde se tocam. A viga que fecha o U do
    P13 tem as duas pontas nas abas e o vão inteiro fora dele; o TQS a apoia em cada aba (nós 5686 e 5459, G7 próprios).
    Um trecho só (o caso comum): a faixa inteira, como antes."""
    pares = sorted((min(a, b), max(a, b)) for a, b in zip(faixa[0::2], faixa[1::2]))
    saida: list[list[float]] = []
    for a, b in pares:
        if saida and a <= saida[-1][1] + folga:
            saida[-1][1] = max(saida[-1][1], b)
        else:
            saida.append([a, b])
    return [(a, b) for a, b in saida]


def _meio_da_corda(eixo, acum, poli, s) -> float:
    """D-2053: abscissa do meio da corda do pilar na reta do trecho do eixo que contém s, sem limitar à viga (a V620 do
    P13 termina dentro da aba e o TQS põe o apoio no meio dela: nó 5686 em y = 10,345, aba de 10,221 a 10,471)."""
    for i, (a, b) in enumerate(zip(eixo, eixo[1:])):
        L = math.dist(a, b)
        if L <= pg.TOL or not (acum[i] - 1e-9 <= s <= acum[i] + L + 1e-9):
            continue
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        t = s - acum[i]
        for t0, t1 in _dentro(a, u, poli, borda=True):
            if t0 - 1e-6 <= t <= t1 + 1e-6:
                return acum[i] + (t0 + t1) / 2
    return s


MEIO_TRECHO_NA_FAIXA = 0.01          # m; D-3785: o trecho mínimo entre dois eixos de vigas de faixas que se tocam


def _corte_reta(p0, d, a, b) -> float | None:
    """Parâmetro t da reta p0 + t·d onde ela corta o segmento a–b (None se paralela ou fora dele)."""
    r = (b[0] - a[0], b[1] - a[1])
    den = d[0] * r[1] - d[1] * r[0]
    if abs(den) < 1e-12:
        return None
    w = (a[0] - p0[0], a[1] - p0[1])
    t = (w[0] * r[1] - w[1] * r[0]) / den
    u = (w[0] * d[1] - w[1] * d[0]) / den
    return t if -1e-9 <= u <= 1 + 1e-9 else None


def _estacao_na_largura(eixo, acum, b, poli, c) -> float | None:
    """D-1526: abscissa da projeção do centro do pilar no eixo da viga quando o eixo passa fora da seção mas a largura
    da viga cobre o centro (D-1523) ou entra pelo menos `_SOBREPOSICAO_MINIMA` na seção (D-1525), com a projeção dentro
    do trecho e a viga continuando além do pilar dos dois lados (a ponta encostada é a regra da face, D-1433); None nos
    outros casos. A mesma regra do pórtico."""
    melhor = None
    for i, (a, q) in enumerate(zip(eixo, eixo[1:])):
        L = math.dist(a, q)
        if L <= pg.TOL:
            continue
        dx, dy = q[0] - a[0], q[1] - a[1]
        t = ((c[0] - a[0]) * dx + (c[1] - a[1]) * dy) / (L * L)
        if not -1e-9 <= t <= 1.0 + 1e-9:
            continue
        t = min(max(t, 0.0), 1.0)
        d_centro = pg.distancia_ponto_segmento(c, a, q)
        d_secao = min(pg.distancia_ponto_segmento(v, a, q) for v in poli)
        if d_centro <= b / 2 + 1e-3 or d_secao <= b / 2 - _SOBREPOSICAO_MINIMA:
            d = min(d_centro, d_secao)
            if melhor is None or d < melhor[0]:
                melhor = (d, acum[i] + t * L)
    if melhor is None:
        return None
    # só a viga que PASSA pelo pilar (TQS: «apoio nulo» entre dois vãos, OBRA-9 Superior); a que termina encostada
    # com o eixo fora do círculo não apoia nele (D-1433, GREFOR.LST do Subsolo)
    alcance = max(math.dist(v, c) for v in poli)
    return melhor[1] if acum[0] + alcance < melhor[1] < acum[-1] - alcance else None


def _estacao_do_apoio_declarado(eixo, acum, b, poli, c) -> float | None:
    """D-2660: abscissa da projeção do centro do pilar declarado como apoio no trecho mais perto do eixo da viga (a
    mesma conta do pórtico, D-1857). OBRA-7 (TQS V26, FOR0004M.GRE do 04-TÉRREO): a V238 e a V239 (20/70) contornam o P6 e
    o P1 com 3 cm de folga, o LDF traz «135P6» e «128P1» no EIXO e a grelha do TQS tem as molas do pilar nos nós 2444 e
    2215, na projeção do centro; aqui as duas passavam soltas e a borda das lajes protendidas descia 5 cm.
    None se a largura da viga entra na seção do pilar: aí valem as outras regras (a V525 (65/65) do 07-TIPO-01 cobre o P1 e o
    TQS não dá apoio próprio a ela, só à laje sobre o pilar)."""
    if min(pg.distancia_ponto_segmento(q, p0, p1) for q in poli for p0, p1 in zip(eixo, eixo[1:])) <= b / 2 + 1e-3:
        return None
    melhor = None
    for i, (a, q) in enumerate(zip(eixo, eixo[1:])):
        L = math.dist(a, q)
        if L <= pg.TOL:
            continue
        d = pg.distancia_ponto_segmento(c, a, q)
        if melhor is None or d < melhor[0] - 1e-9:
            t = ((c[0] - a[0]) * (q[0] - a[0]) + (c[1] - a[1]) * (q[1] - a[1])) / (L * L)
            melhor = (d, acum[i] + min(max(t, 0.0), 1.0) * L)
    return melhor[1] if melhor else None


def _celula_rente_ao_contorno(celula, k: int, contorno) -> bool:
    """D-3015: a célula sem fôrma com o centro a menos de `CELULA_RENTE` do lado paralelo do contorno (o eixo da viga de borda) não dá linha ao
    longo dele. TQS V26: a 5,4 cm não há linha (FOR0014M e FOR0017M.GRE da OBRA-7, à direita do P7); a 6,4 e a 8,4 cm há (OBRA-4, y = 47,654 e
    x = 25,136, D-2121)."""
    return any(abs(a[k] - b[k]) <= 1e-3 and abs(celula[k] - a[k]) < CELULA_RENTE and min(a[1 - k], b[1 - k]) < celula[1 - k] < max(a[1 - k], b[1 - k])
               for a, b in zip(contorno, contorno[1:] + contorno[:1]))


def _tiras_entre(a: float, b: float, bordas, minimo: float = 0.01) -> list[tuple[float, float]]:
    """D-3013: a faixa de a até b dividida nas `bordas` dos furos; o pedaço de até 1 cm entra no vizinho."""
    cortes = [a]
    for v in sorted(set(bordas)):
        if v - cortes[-1] > minimo and b - v > minimo:
            cortes.append(v)
    return list(zip(cortes, cortes[1:] + [b]))


class _IndiceBases:
    """PG.30 (11/12/2026): as bases (x0, x1, y0, y1) dos vazios da nervurada por célula quadrada de lado `_CELULA`;
    a base entra em toda célula que a caixa dela toca (pontas incluídas), então o ponto estritamente dentro dela acha a
    base na célula dele. Base com coordenada não finita fica numa lista testada sempre."""

    def __init__(self, bases) -> None:
        self.celulas: dict = {}
        self.sempre = []
        for b in bases:
            x0, x1, y0, y1 = b
            if not all(math.isfinite(v) for v in b):
                self.sempre.append(b)
                continue
            for i in range(math.floor(x0 / _CELULA), math.floor(x1 / _CELULA) + 1):
                for j in range(math.floor(y0 / _CELULA), math.floor(y1 / _CELULA) + 1):
                    self.celulas.setdefault((i, j), []).append(b)

    def candidatas(self, px, py):
        if not (math.isfinite(px) and math.isfinite(py)):
            return [*self.sempre, *(b for c in self.celulas.values() for b in c)]
        perto = self.celulas.get((math.floor(px / _CELULA), math.floor(py / _CELULA)), ())
        return [*perto, *self.sempre] if self.sempre else perto


_CELULA = 0.5
_INDICES_BASES: dict = {}


def _indice_das_bases(bases) -> _IndiceBases:
    """O índice da lista `bases` (guardado pela identidade dela e pelo tamanho: a lista é montada uma vez por laje em
    `nervuras`/`trelicada` e só lida depois)."""
    guardado = _INDICES_BASES.get(id(bases))
    if guardado is not None and guardado[0] is bases and guardado[1] == len(bases):
        return guardado[2]
    indice = _IndiceBases(bases)
    if len(_INDICES_BASES) > 256:
        _INDICES_BASES.clear()
    _INDICES_BASES[id(bases)] = (bases, len(bases), indice)
    return indice


# PG.76 (24/12/2026): `_dentro` e `_intervalos` no núcleo compilado (nucleo/src/grelha.rs); None: sem ele, a conta em Python
_DENTRO_RS = getattr(nucleo.modulo(), "grelha_dentro", None)
_INTERVALOS_RS = getattr(nucleo.modulo(), "grelha_intervalos", None)


def _longe_da_reta(p0, d, poli) -> bool:
    """PG.29 (11/12/2026): todos os vértices do polígono do mesmo lado da reta p0 + t·d, com folga: nenhum lado corta
    a reta nem corre sobre ela, e o `_dentro` daria a lista vazia (o obstáculo não tira nada da linha). A folga
    (1e-6 ou 1e-8 do maior afastamento) passa longe das tolerâncias de `_corte_reta` (1e-9 no parâmetro do lado, 1e-12
    no paralelo) e de `_dentro` (1e-9 no vértice sobre a reta)."""
    lados = [(q[0] - p0[0]) * d[1] - (q[1] - p0[1]) * d[0] for q in poli]
    if not lados:
        return True
    menor, maior = min(lados), max(lados)
    folga = max(1e-6, 1e-8 * max(abs(menor), abs(maior)))
    return menor > folga or maior < -folga


def _chave_da_linha(q, u) -> tuple[bool, float]:
    """(a linha é na direção x, coordenada dela) da linha da malha que passa por `q` na direção `u` (x ou y)."""
    em_x = abs(u[0]) >= abs(u[1])
    return em_x, round(q[1] if em_x else q[0], 6)


def _dentro(p0, d, poli, *, borda: bool, lim=None) -> list[tuple[float, float]]:
    """Trechos [t0, t1] da reta p0 + t·d dentro do polígono (com a borda, se `borda`), opcionalmente limitados. PG.76: no
    núcleo compilado quando existe (igual bit a bit); None dele (coordenada que não é float) cai na conta abaixo."""
    if _DENTRO_RS is not None and (r := _DENTRO_RS(p0, d, poli, borda, lim)) is not None:
        return r
    ts = []
    for a, b in zip(poli, poli[1:] + poli[:1]):
        t = _corte_reta(p0, d, a, b)
        if t is not None:
            ts.append(t)
        else:                                     # lado paralelo: as pontas dele, se estiverem na reta
            for q in (a, b):
                w = (q[0] - p0[0], q[1] - p0[1])
                if abs(w[0] * d[1] - w[1] * d[0]) <= 1e-9:
                    ts.append(w[0] * d[0] + w[1] * d[1])
    if lim is not None:
        ts = [min(max(t, lim[0]), lim[1]) for t in ts] + list(lim)
    ts = sorted(set(round(t, 12) for t in ts))
    saida = []
    for t0, t1 in zip(ts, ts[1:]):
        if t1 - t0 <= 1e-12:
            continue
        tm = (t0 + t1) / 2
        lugar = pg.ponto_no_poligono((p0[0] + tm * d[0], p0[1] + tm * d[1]), poli)
        if lugar == pg.DENTRO or (borda and lugar != pg.FORA):
            if saida and abs(saida[-1][1] - t0) <= 1e-12:
                saida[-1] = (saida[-1][0], t1)
            else:
                saida.append((t0, t1))
    return saida


def _face_perpendicular(p0, d, poli, t) -> bool:
    """O ponto t da reta p0 + t·d está num lado do polígono perpendicular a ela?"""
    x = (p0[0] + t * d[0], p0[1] + t * d[1])
    for a, b in zip(poli, [*poli[1:], poli[0]]):
        v, comp = (b[0] - a[0], b[1] - a[1]), math.dist(a, b)
        if comp > pg.TOL and abs(v[0] * d[0] + v[1] * d[1]) <= 1e-6 * comp and \
                abs((x[0] - a[0]) * d[0] + (x[1] - a[1]) * d[1]) <= 1e-6 and \
                -1e-6 <= ((x[0] - a[0]) * v[0] + (x[1] - a[1]) * v[1]) / comp <= comp + 1e-6:
            return True
    return False


def _alinhados(pts) -> bool:
    """Os pontos caem todos numa reta."""
    if len(pts) < 3:
        return True
    a = max(pts, key=lambda q: math.dist(pts[0], q))
    b = max(pts, key=lambda q: math.dist(a, q))
    comp = math.dist(a, b)
    return comp <= pg.TOL or all(abs((b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0])) / comp <= 1e-6 for q in pts)


def _cadeia_sem_coincidentes(cadeia, xyz, apoiados, ativos, tol) -> list[tuple[float, str]]:
    """D-2050: a cadeia de nós de uma borda (`ligar_pelas_bordas`, [(t, nó)] em ordem de t) sem nós na mesma posição
    (a menos de `tol`, m). A barra entre dois nós coincidentes teria comprimento zero (na OBRA-7 a carga da laje
    dividia por zero e a planta inteira saía do pórtico, D-2050). De cada grupo de coincidentes fica um nó: o que tem
    vínculo (a borda chega ao apoio), senão o do trecho solto (`ativos`), senão o de menor id (ordem fixa, D-1226)."""
    saida: list[tuple[float, str]] = []
    grupo: list[tuple[float, str]] = []

    def fechar():
        if grupo:
            saida.append(min(grupo, key=lambda ti: (ti[1] not in apoiados, ti[1] not in ativos, ti[1])))
    for t, i in cadeia:
        if grupo and math.dist(xyz(grupo[0][1]), xyz(i)) <= tol:
            grupo.append((t, i))
            continue
        fechar()
        grupo = [(t, i)]
    fechar()
    return saida


def _intervalos(p0, d, regiao, colados=()) -> list[tuple[float, float]]:
    """Trechos da reta dentro da laje (com o contorno), fora dos furos, aberturas, vigas e pilares (só o interior; dos
    obstáculos em `colados`, também a borda: K.3d5b, a linha sobre a face do pilar sem viga para nele, D-1070). PG.76: no
    núcleo compilado quando existe, como o `_dentro`."""
    contorno, obstaculos = regiao
    if _INTERVALOS_RS is not None and (
            r := _INTERVALOS_RS(p0, d, contorno, obstaculos, colados, TRECHO_MINIMO)) is not None:
        return r
    trechos = _dentro(p0, d, contorno, borda=True)
    for poli in obstaculos:
        if _longe_da_reta(p0, d, poli):
            continue
        for c0, c1 in _dentro(p0, d, poli, borda=any(poli is p for p in colados)):
            novos = []
            for t0, t1 in trechos:
                if c1 <= t0 or c0 >= t1:
                    novos.append((t0, t1))
                    continue
                if c0 > t0 + pg.TOL:
                    novos.append((t0, c0))
                if c1 < t1 - pg.TOL:
                    novos.append((c1, t1))
            trechos = novos
    # BOT.2 (OBRA-7 L303/L407): lasca de laje de menos de 1 mm entre a face de um pilar e o bordo (contorno e pilar
    # importados com 0,16 mm de diferença) não é trecho de linha: virava barra de 0,16 mm até o apoio, que a união com
    # o apoio G11 deixava com comprimento zero (K6-BARRA-CURTA e divisão por zero na carga da laje)
    trechos = [(t0, t1) for t0, t1 in trechos if t1 - t0 > TRECHO_MINIMO]
    # K.3c (D-56): a reta pode correr colada na face de um obstáculo ou no bordo só em parte do trecho. Parte-se o trecho
    # nos vértices que ficam sobre a reta e cada pedaço fica só se tiver laje de um lado; pedaços contíguos se juntam.
    cortes = sorted({_parametro(p0, d, q) for poli in (contorno, *obstaculos) for q in poli
                     if abs((q[0] - p0[0]) * d[1] - (q[1] - p0[1]) * d[0]) <= pg.TOL})
    saida: list[list[float]] = []
    for t0, t1 in trechos:
        marcos = [t0, *(t for t in cortes if t0 + pg.TOL < t < t1 - pg.TOL), t1]
        for a, b in zip(marcos, marcos[1:]):
            if not _laje_ao_lado(p0, d, (a + b) / 2, regiao):
                continue
            if saida and abs(saida[-1][1] - a) <= pg.TOL:
                saida[-1][1] = b
            else:
                saida.append([a, b])
    return [(a, b) for a, b in saida if b - a > pg.TOL]


def _sem_os_vaos(a: float, b: float, vaos) -> list[tuple[float, float]]:
    """O trecho (a, b) sem os `vaos` [(de, até)] (D-2556: a nervura cortada para na transversal da região maciça)."""
    saida = [(a, b)]
    for v0, v1 in vaos:
        saida = [q for p, z in saida for q in ((p, min(z, v0)), (max(p, v1), z)) if q[1] - q[0] > pg.TOL]
    return saida


def _longe_dos_lados(p0, d, trechos, polis, dmin, so_inclinados=(), faces_que_tiram=()) -> tuple[
        list[tuple[float, float]], list[tuple[float, float]]]:
    """K.3d6b (CRITGRE, distância mínima de barra ao contorno 5 cm, D-97, D-192): tira dos trechos a projeção dos lados
    paralelos à reta a uma distância entre zero (exclusive: a linha sobre o lado é a do bordo, K.3c) e `dmin`
    (exclusive). Furos e aberturas ficam fora da regra. A face de viga conta (D-192: o trecho sai, as vizinhas
    absorvem a largura), mas os polígonos de `so_inclinados` (ids; S.5d: as faces de viga com
    `grelha_distancia_face_viga` 0) contam só quando o lado é quase paralelo, não exatamente paralelo (T.1b3). Devolve os trechos e os vãos cortados (as linhas cruzadas não
    criam nó no meio deles).
    VI.11j (D-2304): nos polígonos de `faces_que_tiram` (ids; as faixas de viga com `grelha_linha_na_face_viga_sai`)
    a linha exatamente sobre o lado paralelo também sai, com qualquer `dmin`."""
    cortados: list[tuple[float, float]] = []
    if (dmin <= 0.0 and not faces_que_tiram) or not trechos:
        return trechos, cortados
    for poli in polis:
        for a, b in zip(poli, poli[1:] + poli[:1]):
            u = (b[0] - a[0], b[1] - a[1])
            L = math.hypot(*u)
            if L <= pg.TOL or abs(u[0] * d[1] - u[1] * d[0]) > SENO_QUASE_PARALELO * L:
                continue
            # T.1b3 (D-796, hipótese): lado até 1° da linha conta como paralelo; sai o trecho onde a distância à reta
            # do lado (linear ao longo da linha) fica abaixo de `dmin`. Lado paralelo: distância constante (K.3d6b)
            ta, tb = _parametro(p0, d, a), _parametro(p0, d, b)
            da = (a[0] - p0[0]) * d[1] - (a[1] - p0[1]) * d[0]
            db = (b[0] - p0[0]) * d[1] - (b[1] - p0[1]) * d[0]
            if abs(u[0] * d[1] - u[1] * d[0]) <= INCLINACAO_TOLERADA * L or abs(tb - ta) <= pg.TOL:
                dist = abs(da)
                if id(poli) in faces_que_tiram and dist <= pg.TOL:
                    pass                           # D-2304: a linha sobre a face da viga sai, como no .GRE do TQS
                elif id(poli) in so_inclinados or not pg.TOL < dist < dmin - 1e-12:
                    continue
                c0, c1 = sorted((ta, tb))
            elif dmin <= 0.0:
                continue
            else:
                (t0_, d0_), (t1_, d1_) = sorted(((ta, da), (tb, db)))
                inclin = (d1_ - d0_) / (t1_ - t0_)
                c0, c1 = t0_, t1_
                for limite in (dmin - 1e-12, -(dmin - 1e-12)):     # |dist| < dmin
                    tc = t0_ + (limite - d0_) / inclin
                    if limite * inclin > 0:
                        c1 = min(c1, tc)
                    else:
                        c0 = max(c0, tc)
                if c1 - c0 <= pg.TOL:
                    continue
                # a linha que cruza o lado quase paralelo (entra na faixa da viga) perde também o trecho dos dois lados
                # do cruzamento a menos de `dmin`; o de dentro da faixa já saiu (`_intervalos`)
            if any(c1 > t0 + pg.TOL and c0 < t1 - pg.TOL for t0, t1 in trechos):
                cortados.append((c0, c1))
            novos = []
            for t0, t1 in trechos:
                if c1 <= t0 + pg.TOL or c0 >= t1 - pg.TOL:
                    novos.append((t0, t1))
                    continue
                if c0 > t0 + pg.TOL:
                    novos.append((t0, c0))
                if c1 < t1 - pg.TOL:
                    novos.append((c1, t1))
            trechos = novos
    return trechos, cortados


def _ao_longo(poli, p0, d, k) -> bool:
    """A faixa de viga corre ao longo da reta (mais comprida nela que de través): a viga paralela, não a que cruza."""
    ts = [_parametro(p0, d, q) for q in poli]
    return max(ts) - min(ts) > max(q[k] for q in poli) - min(q[k] for q in poli)


FOLGA_CIRCULO = 0.01          # m: o polígono de mesma área do pilar circular passa alguns milímetros do círculo


def _dentro_da_laje(poli, centro, contorno) -> bool:
    """A seção do pilar inteira dentro do contorno (ou rente a ele), com a folga do polígono do círculo."""
    for q in poli:
        r = math.dist(q, centro)
        f = max(0.0, 1.0 - FOLGA_CIRCULO / r) if r > 0.0 else 0.0
        if pg.ponto_no_poligono((centro[0] + f * (q[0] - centro[0]), centro[1] + f * (q[1] - centro[1])), contorno) == pg.FORA:
            return False
    return True


def _alem_do_contorno(m, perp, t, contorno) -> bool:
    return pg.ponto_no_poligono((m[0] + t * perp[0], m[1] + t * perp[1]), contorno) == pg.FORA


def _parametro(p0, d, q) -> float:
    return ((q[0] - p0[0]) * d[0] + (q[1] - p0[1]) * d[1]) / (d[0] ** 2 + d[1] ** 2)


def _laje_ao_lado(p0, d, t, regiao, delta=1e-4) -> bool:
    """O trecho sobre o contorno de um obstáculo só é laje se houver laje de um dos lados (K.3c): a linha que corre na
    testa de uma viga, no bordo da laje (canto em L desenhado face a face), não tem largura e sai."""
    contorno, obstaculos = regiao
    m = (p0[0] + t * d[0], p0[1] + t * d[1])
    for sinal in (-1.0, 1.0):
        q = (m[0] - sinal * delta * d[1], m[1] + sinal * delta * d[0])
        if pg.ponto_no_poligono(q, contorno) != pg.FORA and \
                all(pg.ponto_no_poligono(q, o) == pg.FORA for o in obstaculos):
            return True
    return False


_DISTANCIA_RS = getattr(nucleo.modulo(), "distancia_ao_poligono", None)      # PG.81


def _distancia_poligono(p, poli) -> float:
    if _DISTANCIA_RS is not None and (d := _DISTANCIA_RS(p, poli)) is not None:
        return d
    if pg.ponto_no_poligono(p, poli) != pg.FORA:
        return 0.0
    return min(pg.distancia_ponto_segmento(p, a, b) for a, b in zip(poli, poli[1:] + poli[:1]))


# --- PG.7 (28/11/2026): o pórtico das mesas uma vez por processamento global --------------------------------------
# Cada grelha (a das vigas de cada planta e as da transferência ao pórtico) gerava o pórtico inteiro só para ler as
# seções T das vigas; na OBRA-5 eram 6 gerações iguais por global. Dentro de `mesas_guardadas()` (o global,
# com a janela de andamento modal: o modelo não muda), o pórtico das mesas sai uma vez por edifício e critérios e é só
# lido (seções e barras), o mesmo snapshot para todas as grelhas. Fora do contexto, gerado a cada chamada, como antes.
import threading as _threading
from contextlib import contextmanager as _contextmanager

_MESAS = _threading.local()


@_contextmanager
def mesas_guardadas():
    """Guarda o pórtico das mesas durante o bloco (aninhável; vale só na linha que abriu o bloco)."""
    anterior = getattr(_MESAS, "guardados", None)
    if anterior is None:
        _MESAS.guardados = {}
    try:
        yield
    finally:
        if anterior is None:
            _MESAS.guardados = None


@_contextmanager
def mesas_da_etapa():
    """PRE.10: um contexto só da etapa de montagem, solto no fim; o de fora volta como estava."""
    anterior = getattr(_MESAS, "guardados", None)
    _MESAS.guardados = {}
    try:
        yield
    finally:
        _MESAS.guardados = anterior


def _chave_criterios(projeto) -> tuple:
    # os critérios pelo que vale no cálculo (chave, valor, escopo, alvo); o id muda a cada `Criterio` criado
    return tuple((c.chave, repr(c.valor), c.escopo, c.alvo) for c in projeto.criterios)


def hash_do_modelo(projeto, edificio) -> str:
    """`revisoes.calcular_hash(projeto, edificio)`, guardado dentro de `mesas_guardadas()` (PG.36, 11/12/2026): o
    global gerava a grelha de cada pavimento e cada variante do pórtico das mesas refazendo o hash do edifício inteiro
    (1,1 s por chamada na OBRA-7; 70 % do `gerar` da grelha na OBRA-4). Dentro do bloco o edifício não muda (a mesma
    hipótese do pórtico das mesas e das grelhas guardadas, acima); a chave leva a identidade do edifício, todos os
    campos de cada critério (o id entra no hash) e a norma, que podem mudar entre as chamadas."""
    from dataclasses import astuple

    from estructo.modelo import revisoes
    guardados = getattr(_MESAS, "guardados", None)
    if guardados is None:
        return revisoes.calcular_hash(projeto, edificio)
    chave = ("hash", id(edificio), repr([astuple(c) for c in projeto.criterios]), repr(projeto.norma))
    item = guardados.get(chave)
    if item is None or item[0] is not edificio:
        item = guardados[chave] = (edificio, revisoes.calcular_hash(projeto, edificio))
    return item[1]


# RR.16 (15/12/2026): o pórtico das mesas guardado no processo pelo CONTEÚDO do modelo, entre os blocos de
# `mesas_guardadas()`. Cada tarefa dos processos de trabalho do global (uma grelha da transferência, as vigas de uma
# planta) abre o seu bloco e gerava o pórtico das mesas inteiro de novo, com as molas da laje dos pilares que nascem
# nela: na OBRA-7, 27 grelhas × ~20 s, ~790 s de processador. A chave é o hash do modelo (projeto, critérios e
# edifício, como o dos snapshots, sem o id sorteado de cada critério: `_hash_sem_ids_dos_criterios`) e o estado das
# molas (`mola_laje.calculando`: dentro do cálculo da mola o pórtico sai sem elas); o snapshot é imutável. Pequeno
# (OBRA-7: 2 MB em pickle): no máximo `MESAS_DO_PROCESSO_MAX` modelos, o mais antigo sai.
_MESAS_DO_PROCESSO: dict = {}
MESAS_DO_PROCESSO_MAX = 2


def _hash_sem_ids_dos_criterios(projeto, edificio) -> str:
    """O hash do modelo (`revisoes.calcular_hash`) com o id de cada critério em branco: as tarefas montam o projeto do
    cálculo com critérios novos (id sorteado a cada `Criterio`), que o cálculo não lê (`_chave_criterios`)."""
    import copy
    from dataclasses import replace

    from estructo.modelo import revisoes
    leve = copy.copy(projeto)
    leve.criterios = [replace(c, id="") for c in projeto.criterios]
    return revisoes.calcular_hash(leve, edificio)


def _portico_das_mesas(projeto, edificio):
    from estructo.analitico import mola_laje, portico
    guardados = getattr(_MESAS, "guardados", None)
    if guardados is None:
        return portico.gerar(projeto, edificio)
    chave = (id(edificio), _chave_criterios(projeto))
    item = guardados.get(chave)
    if item is None or item[0] is not edificio:
        conteudo = (_hash_sem_ids_dos_criterios(projeto, edificio), mola_laje.calculando())
        snap = _MESAS_DO_PROCESSO.get(conteudo)
        if snap is None:
            snap = portico.gerar(projeto, edificio)
            while len(_MESAS_DO_PROCESSO) >= MESAS_DO_PROCESSO_MAX:
                _MESAS_DO_PROCESSO.pop(next(iter(_MESAS_DO_PROCESSO)), None)
            _MESAS_DO_PROCESSO[conteudo] = snap
        item = guardados[chave] = (edificio, snap)
    return item[1]


# --- PG.16 (29/11/2026): cada grelha gerada, carregada e resolvida uma vez por processamento global -----------------
# A transferência das lajes ao pórtico (`transferencia.transferir_edificio`) e as vigas de cada planta
# (`vigas.processamento.resolver_grelha`) geravam, carregavam e resolviam a mesma grelha cada uma (no edifício de teste
# do TQS, 80 % do tempo do pórtico). Dentro de `mesas_guardadas()` a grelha carregada e o resultado de cada caso saem
# uma vez e são só lidos (snapshots e resultados imutáveis). Fora do contexto, como antes. Com processos, as grelhas da
# transferência são calculadas nos processos de trabalho e entregues ao processo do pórtico (`guardar_grelha`).

def carregada(projeto, edificio, pavimento_id: str, ocorrencia: int = 1, nivel: int = 0) -> ct.AnalysisSnapshot:
    """`cargas.carregar_grelha(projeto, edificio, gerar(...), pavimento_id, ocorrencia)`, guardada no contexto."""
    from estructo.analitico import cargas
    guardados = getattr(_MESAS, "guardados", None)
    if guardados is None:
        return cargas.carregar_grelha(projeto, edificio, gerar(projeto, edificio, pavimento_id, ocorrencia, nivel),
                                      pavimento_id, ocorrencia)
    chave = ("grelha", id(edificio), _chave_criterios(projeto), pavimento_id, ocorrencia, nivel)
    item = guardados.get(chave)
    if item is None or item[0] is not edificio:
        from estructo.analitico import grelha_repetida as gr
        k = gr.representante(projeto, edificio, pavimento_id, ocorrencia, nivel, guardados)
        if k != ocorrencia:                      # PG.74: igual à de um andar de baixo do tipo
            base = carregada(projeto, edificio, pavimento_id, k)
            snap = gr.copia(base, ocorrencia, gr.cota(edificio, pavimento_id, ocorrencia))
            guardados[("repetida", id(snap))] = (snap, base)
        else:
            snap = cargas.carregar_grelha(projeto, edificio, gerar(projeto, edificio, pavimento_id, ocorrencia, nivel),
                                          pavimento_id, ocorrencia)
        item = guardados[chave] = (edificio, snap)
    return item[1]


def resolvido(snap, caso: str, **kw):
    """`snapshot.resolver_snapshot(snap, caso, **kw)`, guardado no contexto (a exceção não se guarda: refaz e sobe)."""
    from estructo.analitico.solver import snapshot as ss
    guardados = getattr(_MESAS, "guardados", None)
    if guardados is None:
        return ss.resolver_snapshot(snap, caso, **kw)
    chave = ("resolvido", id(snap), caso, tuple(sorted(kw.items())))
    item = guardados.get(chave)
    if item is None or item[0] is not snap:
        r = None
        origem = guardados.get(("repetida", id(snap)))
        if origem is not None and origem[0] is snap:         # PG.74: os números são os da grelha de origem
            from estructo.analitico import grelha_repetida as gr
            r = gr.do_resultado(resolvido(origem[1], caso, **kw), snap)
        elif not snap.erros:
            # RR.24: a mesma grelha por outro caminho, só com outros avisos do gerador (a descida dos pilares que
            # nascem pela grelha das vigas e pela transferência), já resolvida: os mesmos números. O hash sem os
            # avisos só se calcula quando há outra grelha já resolvida com as mesmas contagens (a prévia)
            previa = ("resolvido_calculo", caso, chave[3], len(snap.nos), len(snap.barras), len(snap.cargas),
                      len(snap.cargas_concentradas), len(snap.cargas_nodais), len(snap.engastamentos),
                      len(snap.vinculos), tuple(c.id for c in snap.casos),
                      # as ocorrências de um tipo têm as mesmas contagens; a planta e os ids das pontas as separam
                      next((x.valor for x in snap.parametros if x.chave == "planta"), None),
                      snap.nos[0].id if snap.nos else "", snap.barras[-1].id if snap.barras else "")
            vistos = guardados.setdefault(previa, [])
            for de, rd in vistos:
                if de.hash == snap.hash:                  # a mesma grelha, outro objeto
                    r = rd
                elif de.diagnosticos != snap.diagnosticos and \
                        _sem_avisos(guardados, de) == _sem_avisos(guardados, snap):
                    r = _com_os_avisos_de(rd, de, snap)
                if r is not None:
                    break
        if r is None:
            r = ss.resolver_snapshot(snap, caso, **kw)
            if not snap.erros:
                vistos.append((snap, r))
        item = guardados[chave] = (snap, r)
    return item[1]


def _sem_avisos(guardados: dict, snap) -> str:
    """RR.24 (15/12/2026): o hash do snapshot sem os diagnósticos (o que o solver lê para as contas; os avisos do
    gerador só passam ao resultado), guardado pela identidade do snapshot."""
    import hashlib
    from dataclasses import replace
    chave = ("sem_avisos", id(snap))
    item = guardados.get(chave)
    if item is None or item[0] is not snap:
        texto = ct.texto_canonico(replace(snap, diagnosticos=()))
        item = guardados[chave] = (snap, hashlib.sha256(texto.encode("utf-8")).hexdigest())
    return item[1]


def _com_os_avisos_de(r, de, para):
    """RR.24: o resultado `r` do snapshot `de` como o de `para`, que só difere nos diagnósticos (sem erro nos dois): o
    hash e os avisos do gerador de `para` (o `resolver_snapshot` põe primeiro os avisos do snapshot, depois os da
    montagem, que não dependem dos diagnósticos). None se os avisos de `r` não começam pelos de `de`."""
    from dataclasses import replace
    antes = tuple(d for d in de.diagnosticos if d.gravidade != "erro")
    if tuple(r.avisos[:len(antes)]) != antes:
        return None
    depois = tuple(d for d in para.diagnosticos if d.gravidade != "erro")
    return replace(r, hash_snapshot=para.hash, avisos=depois + tuple(r.avisos[len(antes):]))


def resolvidas_aqui() -> list:
    """RR.26 (15/12/2026): [(prévia, grelha, resultado)] dos casos que este contexto resolveu (`resolvido`, as que
    entram na busca do RR.24), para outro processo reaproveitá-las (`guardar_resolvidas`)."""
    guardados = getattr(_MESAS, "guardados", None) or {}
    return [(k, s_, r) for k, v in guardados.items() if type(k) is tuple and k and k[0] == "resolvido_calculo"
            for s_, r in v]


def guardar_resolvidas(itens) -> None:
    """RR.26: põe no contexto as grelhas resolvidas em outro processo (`resolvidas_aqui`): o `resolvido` daqui as acha
    pela mesma busca do RR.24 (mesmo hash, ou o mesmo sem os avisos do gerador) em vez de resolver de novo."""
    guardados = getattr(_MESAS, "guardados", None)
    if guardados is None:
        return
    for previa, s_, r in itens:
        guardados.setdefault(previa, []).append((s_, r))


def guardar_grelha(projeto, edificio, pavimento_id: str, ocorrencia: int, nivel: int, snap, resultados: dict) -> None:
    """Põe no contexto a grelha carregada e os casos resolvidos (com os argumentos padrão) vindos de outro processo."""
    guardados = getattr(_MESAS, "guardados", None)
    if guardados is None:
        return
    guardados[("grelha", id(edificio), _chave_criterios(projeto), pavimento_id, ocorrencia, nivel)] = (edificio, snap)
    for caso, r in resultados.items():
        guardados[("resolvido", id(snap), caso, ())] = (snap, r)


def _da_grelha(chave) -> bool:
    """Chave do contexto de uma grelha carregada, resolvida ou do que sai dela (`esquecer_grelhas`)."""
    return type(chave) is tuple and bool(chave) and chave[0] in ("grelha", "resolvido", "resolvido_calculo",
                                                                 "sem_avisos", "transferencia", "repetida",
                                                                 "assinaturas")


def esquecer_grelhas() -> None:
    """PG.55 (13/12/2026): tira do contexto as grelhas carregadas e os casos resolvidos (o pórtico das mesas e o hash
    ficam). O processo do pórtico chama depois da transferência: as grelhas da OBRA-7 ocupavam ~2 GB até o fim do
    pórtico (enrijecido e VTN), sem uso. Quem precisar de uma de novo a refaz (mesmo resultado)."""
    guardados = getattr(_MESAS, "guardados", None)
    if guardados:
        for chave in [k for k in guardados if _da_grelha(k)]:
            del guardados[chave]


_EDIFICIO = "<edifício>"                  # no arquivo, no lugar do edifício e do id() dele


def _trocar_na_chave(chave, de, para):
    """A chave do contexto com `para` no lugar de cada `de`, também nas tuplas de dentro."""
    if type(chave) is tuple:
        return tuple(_trocar_na_chave(x, de, para) for x in chave)
    return para if type(chave) is type(de) and chave == de else chave


def contexto_no_arquivo(edificio, caminho: str) -> None:
    """PG.58 (23/12/2026): o contexto de `mesas_guardadas()` (grelhas carregadas e resolvidas, transferência, pórtico das
    mesas, hash do modelo, hiperestático das RPUs) gravado em `caminho`, para a 2ª volta do pórtico (D-2335) seguir em
    outro processo sem refazer o que a 1ª já fez (OBRA-7: 8 min). O que é de outro edifício não vai. Depois sai daqui."""
    import pickle
    guardados = getattr(_MESAS, "guardados", None) or {}
    itens, eu = [], id(edificio)
    for k, v in guardados.items():
        if k[0] == "assinaturas":                # PG.74: com os sólidos dos andares; refazem-se se alguém pedir
            continue
        if type(v) is tuple and v and type(v[0]) is type(edificio):
            if v[0] is not edificio:
                continue
            v = (_EDIFICIO, *v[1:])
        itens.append((_trocar_na_chave(k, eu, _EDIFICIO), v))
    with open(caminho, "wb") as f:
        pickle.dump(itens, f, pickle.HIGHEST_PROTOCOL)
    guardados.clear()


def contexto_do_arquivo(edificio, caminho: str) -> None:
    """PG.58: põe no contexto o que `contexto_no_arquivo` gravou, para este `edificio` (o mesmo modelo). As chaves pela
    identidade do edifício e do snapshot mudam para a dos relidos; as outras (conteúdo) são as mesmas."""
    import pickle
    guardados = getattr(_MESAS, "guardados", None)
    if guardados is None:
        return
    with open(caminho, "rb") as f:
        itens = pickle.load(f)
    for k, v in itens:
        if type(v) is tuple and v and type(v[0]) is str and v[0] == _EDIFICIO:
            v = (edificio, *v[1:])
        if k[0] in ("resolvido", "sem_avisos", "repetida"):
            k = (k[0], id(v[0]), *k[2:])
        guardados.setdefault(_trocar_na_chave(k, _EDIFICIO, id(edificio)), v)


def herdar_resolvidos(de, para) -> None:
    """VI.10b3d: os casos já resolvidos da grelha `de` valem para `para`, a mesma grelha com um caso a mais (o
    hiperestático de protensão, `lajes.hiperestatico`): os outros casos não mudam (mesma rigidez e mesmas cargas)."""
    guardados = getattr(_MESAS, "guardados", None)
    if guardados is None:
        return
    # GD.5 (14/12/2026): o resultado herdado leva o hash da grelha nova. Com o hash da antiga, a combinação do caso
    # herdado com o hiperestático era recusada («casos de snapshots diferentes não se superpõem»): na OBRA-3 as lajes
    # do 02-SUPERIOR e da 03-COBERTURA saíam do global sem detalhe, e a etapa Protensão do «Gerar detalhamento»
    # refazia essas grelhas (PG.55, `grelha_coerente`). Os valores são os mesmos (mesma rigidez e mesmas cargas).
    from dataclasses import replace
    for c in de.casos:
        item = guardados.get(("resolvido", id(de), c.id, ()))
        if item is not None and item[0] is de:
            r = item[1]
            if getattr(r, "hash_snapshot", para.hash) != para.hash:
                r = replace(r, hash_snapshot=para.hash)
            guardados[("resolvido", id(para), c.id, ())] = (para, r)


def grelhas_da_transferencia(edificio) -> list[tuple[str, int, int]]:
    """(planta, ocorrência, nível) das grelhas que a transferência ao pórtico gera, na ordem dela. A planta só com vigas
    entra quando recebe a ponta de uma escada ou de uma rampa de outra planta (D-2912): sem a grelha, a carga se perdia."""
    from estructo.analitico import escadas as _esc
    recebem = {p.grelha[:2] for p in (*_esc.pontas(edificio, pelos_patamares=False), *rampas.pes_do_edificio(edificio))
               if p.grelha is not None}
    out = []
    for inst in edificio.instancias():
        pav = next(p for p in edificio.pavimentos if p.id == inst.pavimento_id)
        if not (pav.lajes or getattr(pav, "escadas", None) or (pav.vigas and (pav.id, inst.indice) in recebem)):
            continue
        for nivel in niveis_da_planta(edificio, pav.id, inst.indice):
            out.append((pav.id, inst.indice, nivel))
    return out


def resolver_grelha_completa(projeto, edificio, pavimento_id: str, ocorrencia: int, nivel: int) -> tuple:
    """(grelha carregada, {caso: resultado}) de uma grelha da transferência, para o processo de trabalho (PG.16).
    Caso que não resolve fica de fora (o processo do pórtico refaz e o erro sobe lá, como no serial)."""
    snap = carregada(projeto, edificio, pavimento_id, ocorrencia, nivel)
    res = {}
    if not snap.erros:
        for c in snap.casos:
            try:
                res[c.id] = resolvido(snap, c.id)
            except Exception as erro:            # noqa: BLE001 (refeito e levantado no processo do pórtico)
                # A3 (revisão de 10/12/2026): o mecanismo/bloqueio é esperado (o pórtico refaz e o erro sobe lá);
                # qualquer outro vai ao registro
                from estructo import falhas_esperadas as fe
                from estructo.analitico.solver.nucleo import Mecanismo
                from estructo.analitico.solver.snapshot import Bloqueado
                fe.registrar(_LOG_GRELHA, f"grelha {pavimento_id}/{ocorrencia}/{nivel} caso {c.id}", erro,
                             (Mecanismo, Bloqueado, *fe.GEOMETRIA))
    return snap, res

"""V.5: dimensionamento ao longo da viga a partir do `EsforcoViga` de ELU. Sem Qt.

Etapas (NBR 6118:2023 com a Emenda 1 de 2026):
1. Redistribuição dos momentos dos apoios (14.6.4.3), opcional: em cada diagrama de ELU, o momento negativo de cada
   apoio hiperestático passa a δ·M e o vão se reequilibra com a reta que liga as correções dos dois apoios (o mesmo
   procedimento de `esforcos.redistribuir` do VigaCalc). A seção do apoio fica com x/d ≤ (δ − 0,44)/1,25 até C50 e
   (δ − 0,56)/1,25 de C55 a C90. Padrão δ = 1 (sem redistribuição); D-288.
2. Seções de cálculo: o positivo máximo de cada vão (com os apoios vizinhos) e o negativo de cada apoio (o menor
   M entre as faces do apoio, D-288); a cortante e a torção de cada vão pelo maior |V| e |T| entre as faces.
3. Cortante, torção e estribos de cada vão pelos motores do VigaCalc (`cortante`, `torcao`), e aℓ do vão
   (17.4.2.2 c ou 17.4.2.3 c).
4. Envoltória decalada (18.3.2.3.1): cada ponto do diagrama de M se desloca de aℓ do seu vão no sentido mais
   desfavorável. A decalagem não muda o máximo de cada seção (o pico continua o mesmo); ela é a curva do corte das
   barras no V.6.

Unidades na borda (ADR-0001): m, kN, kN·m. Os motores do app trabalham em cm e kN·cm; a conversão fica aqui.
Mesa colaborante (VT.1, D-1630/D-1631): com `VigaEntrada.mesas` (a mesa das lajes da grelha, 14.6.2.2), a flexão de
cada vão usa a seção T com a menor mesa do vão e a de cada apoio, a menor dos vãos vizinhos (14.6.2.2: largura única
pelo trecho de positivos onde ela é mínima). No positivo a mesa comprime (17.2.2); no negativo ela só entra no W0 e na
área da armadura mínima (17.3.5.2.1), como o TQS-Vigas (docs.tqs.com.br id 3586: a seção T vale no dimensionamento e
nas armaduras mínimas). No positivo com mesa, a ligação mesa-alma (18.3.7, D-1530) com a maior cortante do vão.
"""
from __future__ import annotations

import bisect
import math
from dataclasses import dataclass, field, replace

from estructo.geometria import nucleo
from estructo.normas import materiais_6118 as pm6118
from estructo.vigas import acao_local as al
from estructo.vigas import cortante as ct
from estructo.vigas import detalhamento as dt
from estructo.vigas import flexao as fx
from estructo.vigas import parametros as pm
from estructo.vigas import furos as fur
from estructo.vigas import torcao as tc
from estructo.vigas import yg_tqs as yt
from estructo.vigas.entrada import FATOR_A, VIGA, ApoioViga, VaoViga, VigaEntrada, chave_do_apoio
from estructo.vigas.parametros import SecaoBruta
from estructo.vigas.esforcos import ELU, SOLVER, TOL, DiagramaViga, Envoltoria, EsforcoViga
from estructo.vigas.furos import _interp

CM = 100.0


class ErroDimensionamento(ValueError):
    """Esforços ou parâmetros que não permitem dimensionar a viga."""


@dataclass(frozen=True)
class ParametrosViga:
    """Escolhas de projeto do dimensionamento (vão para a Central de critérios no V.9). Medidas em m, φ em mm."""
    fck: float                        # MPa
    fyk: float = 500.0                # MPa, armadura longitudinal
    fywk: float = 500.0               # MPa, estribos
    cobrimento: float = 0.03          # m, c nominal (7.4.7.6)
    phi_estribo: float = 5.0          # mm
    phi_long: float = 16.0            # mm, bitola estimada da longitudinal (d′ e c1)
    modelo: str = ct.MODELO_I         # 17.4.2.2 (I) ou 17.4.2.3 (II)
    theta: float = 45.0               # graus, modelo II
    alpha: float = 90.0               # graus, inclinação dos estribos
    ramos: int = 0                    # 0: automático, o menor número par que respeita st,max (18.3.3.2), como no TQS
    delta: float = 1.0                # 14.6.4.3: 1 = sem redistribuição (D-288)
    nos_moveis: bool = False          # 14.6.4.3: δ ≥ 0,90 com nós móveis, ≥ 0,75 com nós fixos
    # VI.11c2u (D-2429): resistências como o TQS, que guarda fck e fyk em kgf/cm² (300 e 5000) e os converte com
    # g = 9,80665 (29,42 e 490,3 MPa); só no cálculo (`dimensionar_viga`), o detalhe segue com os valores nominais
    materiais_kgf_tqs: bool = False
    mesa_inf: tuple[float, float] | None = None  # D-3153: m, (largura, espessura) da mesa de baixo da seção em cálculo (viga invertida)
    largura_d: float = 0.0            # PRE.6d (D-2923): m, largura da face da peça para o arranjo das barras; 0 = bw
    crit: pm.Criterios = pm.PADRAO
    # V.6c3c: barras dobradas da cortante junto aos apoios (D47 do VigaCalc; opção, desligada como no VigaCalc)
    dobradas: bool = False
    phi_dob: float = 12.5             # mm
    n_dob: int = 2                    # barras por plano
    alpha_dob: float = 45.0           # graus (17.4.1.1.5: 45° a 90°)
    s_dob: float = 0.0                # cm entre planos; 0: o máximo de 18.3.3.3.2
    # FR.3a (procedimento França 9074, D-1163): forças e braços do balancim, gancho e impacto (critérios
    # `vigas_acao_local_*`); a ação vem da viga (`VigaEntrada.acao_local`)
    acao_local: al.ParametrosAcaoLocal = al.PADRAO
    # FR.6a (procedimento França 9452, D-1241): altura interna mínima (m) do estribo do banzo do furo; o banzo mais
    # baixo que isso + 2c não leva estribo e a cortante vai para o outro (critério `vigas_furo_estribo_banzo_min`;
    # 0 = desligado)
    furo_estribo_banzo_min: float = 0.08
    # VI.10b8 (D-1229): TSd abaixo desta fração de TRd2 não entra no dimensionamento (resíduo da torção de
    # compatibilidade com a rigidez à torção reduzida, 14.6.6.2 e 17.5.1.2), como o «limite mínimo de momento de torção»
    # do CAD/Vigas do TQS (VC8_LIMDMT = 5 %); critério `vigas_torcao_limite_trd2`, 0 desliga
    torcao_limite_trd2: float = 0.05
    # VI.10b9b (D-1281, decisão do Eng. Rodrigo 09/12/2026): o TSd do vão é o maior |T| da envoltória lido em
    # `torcao_pontos_leitura` pontos igualmente espaçados entre as faces dos apoios, como o CAD/Vigas do TQS (13 pontos
    # por vão, sem média); critério `vigas_torcao_pontos_leitura`, 0 = pico em todos os pontos do diagrama
    torcao_pontos_leitura: int = 13
    # VI.11l (D-2306): o VSd do vão é o maior |V| da envoltória lido em `cortante_pontos_leitura` pontos igualmente
    # espaçados entre os EIXOS dos apoios (no eixo, o lado de dentro do vão), como o CAD/Vigas do TQS (Vsd do RELGER =
    # 1,4 × o maior |Q| dos 13 pontos da VGESFS); critério `vigas_cortante_pontos_leitura` no edifício (13); aqui 0 =
    # o maior |V| entre as faces dos apoios (antes)
    cortante_pontos_leitura: int = 0
    # VI.11r (D-2312): os pontos entre os eixos EFETIVOS dos apoios (14.6.2.4: a = mín(t/2; 0,3·h) da face), como as
    # pontas da VGESFS do TQS (depev); critério `vigas_cortante_vao_efetivo`; aqui desligado (eixos dos apoios)
    cortante_vao_efetivo: bool = False
    # VI.11c3i (D-2496): no apoio interno com o eixo efetivo fora do eixo do pilar, as 13 leituras do CAD/Vigas do TQS
    # (RELDTVeT) vão de eixo a eixo dos pilares, com 1,015·V no eixo (`leituras_cortante_eixo_tqs`); critério
    # `vigas_cortante_eixo_apoio_tqs`; só com `cortante_vao_efetivo`
    cortante_eixo_apoio_tqs: bool = False
    # VI.11d3c9 (D-2454): Vc, VRd2 e Asw com d = h − yg, o yg de cada faixa do vão pelos momentos dela, como o RELDTVeT do
    # CAD/Vigas do TQS (`yg_tqs`); critério `vigas_cortante_yg_tqs`; aqui desligado (d = h − d′)
    cortante_yg_tqs: bool = False
    # VI.11c3e (D-2492): o Md positivo do vão é o maior da envoltória lido em `positivo_pontos_leitura` pontos igualmente
    # espaçados entre os eixos dos apoios (os efetivos com `cortante_vao_efetivo`), como o «M.[+] Max» do RELGER do TQS
    # (a «Abcis.» é sempre um dos 13 pontos da VGESFS: 208, 250, 291 cm num vão de 5 m). Critério
    # `vigas_positivo_pontos_leitura`; aqui 0 = o pico da envoltória entre as faces (antes; do lado da segurança)
    positivo_pontos_leitura: int = 0
    # VI.11d2s8 (D-2624): na viga que termina em outra viga, os esforços se leem no eixo da que recebe (o nó do pórtico), como
    # o CAD/Vigas do TQS, e não no eixo efetivo da 14.6.2.4; só muda com t/2 > 0,3·h (viga larga). Critério
    # `vigas_extremo_em_viga_no_eixo`; aqui desligado
    extremo_em_viga_no_eixo: bool = False
    # VI.11s (D-2313, escolha do Eng. Rodrigo em 15/12/2026): o negativo de cada LADO do apoio com o momento do eixo
    # efetivo daquele lado (14.6.2.4: a = mín(t/2; 0,3·h) da face, h do vão do lado), como o RELGER do TQS (M[-] à
    # esquerda e à direita de cada vão = pontos 0 e 12 da VGESFS); o apoio fica com o maior dos lados (a barra sobre o
    # apoio é uma só). Critério `vigas_negativo_por_lado`; aqui desligado (o maior negativo entre as faces)
    negativo_por_lado: bool = False
    # VI.11c2o (D-2423): com o negativo por lado, o lado fica com o maior entre o eixo efetivo e o ponto a L/12 dele,
    # como o RELGER do TQS no «Diagrama M[-] não usual». Critério `vigas_negativo_ponto_l12`; aqui desligado
    negativo_ponto_l12: bool = False
    # VI.11z20 (D-2352): no apoio EXTREMO em viga (ponta ligada pela torção desprezível da que recebe, 17.5.1.2), o
    # negativo com |Md| abaixo deste limite (kN·m) não é dimensionado, como o RELGER do TQS V26 (M[-] «-0.0» tf·m sem
    # armadura; «-0.1» com a mínima). Critério `vigas_negativo_desprezivel_apoio_viga`; aqui 0 (todo negativo). O mesmo
    # limite vale para os trechos negativos separados no meio do vão (D-2707)
    negativo_desprezivel_apoio_viga: float = 0.0
    # VI.11f4h (D-3134): no apoio EXTREMO em pilar, o negativo abaixo do mesmo limite leva só esta fração das barras de
    # baixo do vão, em vez da mínima, como o RELGER do TQS (1/7). Critério `vigas_fracao_vao_apoio_sem_negativo`; aqui 0
    # (a mínima inteira)
    fracao_vao_apoio_sem_negativo: float = 0.0
    # VI.11f4m (D-3152): viga «de compatibilização»: a mínima inteira em todo apoio, em cima, e em todo vão, embaixo, haja ou
    # não momento de cálculo, como o RELGER do TQS. Critério `vigas_compatibilizacao_armadura_minima`
    compatibilizacao: bool = False
    # VI.11z12 (D-2336): na viga de transição (recebe pilar que nasce), a envoltória dos 13 pontos de leitura do vão é o
    # mínimo/máximo da envoltória na janela de ±Δ/2 em torno de cada ponto (Δ = L/12), cortada no vão, como o TEV e a
    # VGESFS do TQS (Transição V5 da obra-padrão, vão 2 ponto 1: −15,62 tf·m no TQS, −15,53 na janela, −11,19 no ponto;
    # nas vigas sem pilar nascendo o TQS lê no ponto). Critério `vigas_envoltoria_janela` (o edifício liga só na viga de
    # transição); aqui desligado (no ponto)
    envoltoria_janela: bool = False
    # VI.10b9c (D-1282, hipótese até a decisão do Eng. Rodrigo): antes da leitura, |T| é a média numa faixa de
    # `torcao_faixa_media` × h centrada no ponto (cortada nas faces), para que o par de momentos das vigotas que chegam
    # desencontradas dos dois lados da viga (torção de compatibilidade num trecho de poucos centímetros, 17.5.1.2) não
    # vire TSd; a torção de equilíbrio, que se acumula ao longo da viga, passa pela média. Critério
    # `vigas_torcao_faixa_media`, 0 desliga (leitura direta do diagrama)
    torcao_faixa_media: float = 2.0
    # VI.11c3b (D-2438): TSd como o CAD/Vigas do TQS: |T| nos 13 pontos da VGESFS (entre os eixos EFETIVOS dos apoios,
    # 14.6.2.4, no eixo o lado de dentro do vão), em linha reta entre eles, e o maior desse traçado entre as faces (ou
    # nas divisas e dentro de cada trecho de estribos, CAL.5); sem a faixa média (D-1282). RELGER × VGESFS da obra-padrão
    # e da geometria especial: 53 de 53 «Tsd» (lendo só nos pontos, 39); obra real (TQS V22) 19 de 19. Critério
    # `vigas_torcao_leitura_tqs`; aqui desligado (`torcao_pontos_leitura` entre as faces, com a faixa)
    torcao_leitura_tqs: bool = False
    # CAL.1 (D-1731, calibração do detalhamento, 10/12/2026): espaçamento mínimo (m) dos estribos de cortante e torção;
    # abaixo dele, a bitola sobe (até bw/10, 18.3.3.2) como na ação local (D-1163). 18.3.3.2 pede espaçamento que deixe
    # passar o vibrador; a OBRA-2 tinha ø5 c/3 na torção (TQS: ø8 c/8). Critério `vigas_estribo_s_minimo` (12 cm no edifício, D-2364); aqui 0,
    # desligado, para os cálculos avulsos e os oráculos à mão
    s_minimo_estribo: float = 0.0
    # CAL.4 (D-1821, calibração do detalhamento contra o TQS, 11/12/2026): o vão se divide em até `estribo_trechos`
    # trechos iguais de pelo menos `estribo_trecho_minimo` (m), cada um com os estribos da maior cortante dele (17.4.2,
    # o ESTRIB.LST do CAD/Vigas do TQS: V107 da OBRA-2 com ø6,3 c/12 no 1º quarto e c/18 no resto); trechos vizinhos
    # iguais se juntam. A torção, a ação local, o desnível, as dobradas e a mudança de seção ficam com o vão inteiro.
    # Critérios `vigas_estribo_trechos` e `vigas_estribo_trecho_minimo`; aqui 0, um trecho por vão
    estribo_trechos: int = 0
    estribo_trecho_minimo: float = 1.0
    # CAL.5 (D-1822): com torção, a mínima vale UMA vez para a soma cortante + torção calculadas (17.7.2.3 com
    # 17.4.1.1.1 e 17.5.1.2), como o «Asw[C+T]» do CAD/Vigas do TQS; critério `vigas_torcao_minima_unica`; aqui
    # desligado (a do VigaCalc: a cortante já com a mínima + a torção)
    torcao_minima_unica: bool = False
    # CAL.5 (D-1823): nos trechos de estribos do vão (D-1821), a torção de cada um com o maior |T| lido nele (os
    # trechos de «T O R C A O» do RELGER do TQS: V208 vão 3 0,61 tf·m até 1,02 m e 0,37 no resto); o limite de
    # `torcao_limite_trd2` vale também por trecho. A armadura longitudinal de torção continua a do vão. Critério
    # `vigas_torcao_por_trecho`; aqui desligado (a torção do vão em todos os trechos)
    torcao_por_trecho: bool = False
    # CAL.5 (D-1824): trechos vizinhos de estribos com a mesma bitola só ficam separados se economizam pelo menos
    # `estribo_trecho_economia` estribos (senão viram um, com o menor espaçamento); critério
    # `vigas_estribo_trecho_economia`; aqui 0, desligado
    estribo_trecho_economia: int = 0
    # VI.11q (D-2311): d′ de cada seção de flexão pelo CG do arranjo das barras, como o CAD/Vigas do TQS V26 (RELGER da
    # obra-padrão, Piso 2, V4 no P10: 4 ø16 em 15 cm, 2 + 2, CG = 6,1 cm, As 7,00 cm²; com d′ = 4,3, 6,52). Bitolas
    # candidatas (a de menor área com n ≥ 2, no máximo `max_barras_d` por face, folga `folga_d` para menos barras,
    # como a D-1030); vazio = d′ fixo (cobrimento + estribo + φ/2). Critério `vigas_d_pelo_arranjo`
    bitolas_d: tuple[float, ...] = ()
    max_barras_d: int = 0
    folga_d: float = 0.0
    brita_d: float = 19.0             # mm, dimensão máxima do agregado (18.3.2.2)
    # VI.11w (D-2317): no CG do arranjo (D-2311), a abertura do vibrador (cm) na face de cima (negativo) e a última camada
    # com uma barra só, como o CAD/Vigas do TQS V26 (RELGER da obra-padrão: 284 dos 287 CGs com 3,0 < abertura ≤ 4,4 cm
    # e camada de uma barra, 226 sem; Transição V5 no P7: 3 ø25 em 20 cm, 2 + 1, CG = 6,4). Critérios
    # `vigas_d_vibrador_negativo` e `vigas_d_camada_uma_barra`; aqui 0 e não (o arranjo do detalhamento)
    vibrador_d: float = 0.0
    camada_uma_barra_d: bool = False
    # VI.11c2p (D-2424): camadas do arranjo da altura útil pelos espaçamentos dos critérios do CAD/Vigas do TQS (ah,mín
    # = máx(2 cm; φ), sem o termo da brita; 2 cm a mais numa camada de cima, para o vibrador; a camada leva k barras com
    # folga: k·φ + (k − 1)·ah + adicional < largura interna; uma barra por camada quando duas não cabem). Substitui a
    # abertura `vibrador_d`. Critério `vigas_d_espacamentos_tqs`; aqui não
    espacamentos_tqs_d: bool = False
    # VI.11y (D-2320): no arranjo da altura útil, a bitola do estribo do próprio vão (a «Bit» do cisalhamento do RELGER;
    # Transição V5 da obra-padrão, vão 2 com ø8: 4 ø25 em 20 cm, 2 + 2, CG = 7,5 como o TQS; com ø5, 3 + 1, 6,0) em vez
    # de `phi_estribo`. Critério `vigas_d_estribo_do_vao`; aqui não
    estribo_do_vao_d: bool = False
    # VI.11y (D-2321): espaçamento mínimo (m) dos estribos SÓ na escolha da bitola que entra nesse arranjo, como o
    # CAD/Vigas do TQS (ESTRIB.LST da obra-padrão, Transição V5 vão 2: ø6,3 c/7,8 recusado, ø8 c/10,9 aceito; o TQS
    # fica entre 7,8 e 10,9 cm); 0 = a dos estribos do detalhamento (`s_minimo_estribo`). Critério
    # `vigas_d_estribo_s_minimo`; aqui 0
    s_minimo_estribo_d: float = 0.0
    # VI.11c2y (D-2435): no arranjo da altura útil, as barras pela tabela de arranjos do CAD/Vigas do TQS (`TABELA_
    # BARRAS_TQS`: a primeira, na ordem da tabela, com área ≥ (1 − `tolerancia_barras_d`)·As), no lugar da bitola de
    # menor área (D-2311). Critérios `vigas_d_tabela_barras_tqs` e `vigas_d_tolerancia_barras`; aqui () e 0
    tabela_barras_d: tuple[tuple[int, float], ...] = ()
    tolerancia_barras_d: float = 0.0
    # VI.11c2z (D-2436): no negativo de um apoio com vão dos dois lados, uma bitola só para os dois lados, a maior das
    # duas escolhas (RELGER do TQS: «Esp,bar» igual nos dois lados e a mesma bitola em todos os apoios com dois lados;
    # Tipo V4 no P10: 2 ø16 para 4,13 e 3 ø16 para 4,72, não 4 ø12,5). Critério `vigas_d_bitola_unica_apoio` (desligado:
    # a «maior» não acerta a Tipo V8 no P9 nem a Cobertura V6 da geometria especial); aqui não
    bitola_unica_apoio_d: bool = False
    # D-2436: bitola imposta à escolha das barras (mm; 0 = livre): n = máx(2, ⌈(1 − tolerância)·As/A1⌉). Interno: o
    # `dimensionar_viga` a põe nos lados do apoio
    bitola_d: float = 0.0
    # VI.11c3a (D-2437): d′ mínimo do CÁLCULO do negativo = cobrimento + máx(φt; 6 mm) + `cg_minimo_d` (m), como o
    # CAD/Vigas do TQS: o «CG» do RELGER é o do arranjo, mas a As e a linha neutra do FLEXNG saem com d′ = máx(CG;
    # c + máx(φt; 0,6) + 1,0 cm) (obra-padrão, Piso 2, V5 no P7: 2 ø16, CG 4,3, M = 365,5 tf·cm, LN 5,415 cm e As 2,72
    # só com d′ = 3 + 0,6 + 1,0 = 4,6; 90 de 90 negativos com CG abaixo do piso na obra-padrão e na geometria especial,
    # TQS V26, estribo ø5; obra com c = 2 cm: 3,60 com ø5, 3,63 com ø6,3 e 3,80 com ø8). Só no negativo (o positivo não
    # foi conferido). Critério `vigas_d_cg_minimo`; aqui 0, desligado (o d′ do arranjo)
    cg_minimo_d: float = 0.0
    # VI.11c3h (D-2495): o mesmo d′ mínimo também no POSITIVO: o RELDTFPS do TQS V26 dá M, As e x de cada vão, e d′ =
    # h − (Md/(fyd·As) + 0,4·x) sai máx(CG; 4,6) em 46 de 46 vãos fora da mínima. Critério `vigas_d_cg_minimo_positivo`
    cg_minimo_positivo_d: bool = False
    # VI.11c3d (D-2490): no negativo, as barras do arranjo pela primeira linha da tabela do TQS que cobre a As calculada
    # com o CG dela mesma, sem o laço do d′ (`_escolha_direta`). Critério `vigas_d_escolha_direta`; aqui não
    escolha_direta_d: bool = False
    # VI.11d2h (D-2443): com o d′ do arranjo (D-2311/D-2490), a armadura COMPRIMIDA da armadura dupla fica no d′ fixo
    # da face oposta, não no CG das barras tracionadas (com 5 ø25 em 3 camadas, CG 14,9 cm, o As′ ia a 236 cm² e o
    # cálculo voltava ao d′ fixo: P7 da V6 do Tipo 1 da EST-OP-TRANS-16, 17,9 × 23,16 cm² do TQS). Critério
    # `vigas_d_comprimida_fixa`; aqui não (o d′ das tracionadas também na comprimida, como antes)
    comprimida_fixa_d: bool = False
    # VI.11d3c18 (D-2607): bitola (mm) da armadura comprimida nesse d′ fixo = c + máx(φt; 6 mm) + φ/2, como o CAD/Vigas do
    # TQS (φ10); 0 = o d′ fixo da seção (`d_linha`, com `phi_long`). Critério `vigas_d_comprimida_bitola`; aqui 0
    phi_comprimida_d: float = 0.0

    @property
    def d_linha(self) -> float:
        """d′ (m): cobrimento + estribo + meia barra."""
        return self.cobrimento + self.phi_estribo / 1000.0 + self.phi_long / 2000.0

    @property
    def c1(self) -> float:
        """c1 (m): eixo da barra de canto até a face (17.5.1.4.1)."""
        return self.d_linha


# ---------------------------------------------------------------- redistribuição (14.6.4.3)


def _torcao_a_considerar(tor: tc.ResultadoTorcao, par: ParametrosViga, vao: int,
                         avisos: list[str]) -> tc.ResultadoTorcao | None:
    """D-1229 (VI.10b8): com TSd < `torcao_limite_trd2`·TRd2 a torção do vão é desprezada (sem estribo fechado nem
    Asl de torção), com aviso. É o resíduo da torção de compatibilidade que a grelha e o pórtico deixam com a rigidez
    à torção das vigas dividida (14.6.6.2: podem até anulá-la no ELU, ressalvado 17.5.1.2); o CAD/Vigas do TQS faz o
    mesmo com o «limite mínimo de momento de torção» (VC8_LIMDMT, 5 % de TRd2, lido no PRJ-0001.INS das obras reais)."""
    lim = par.torcao_limite_trd2
    if lim <= 0 or tor.tsd >= lim * tor.trd2:
        return tor
    def br(x: float) -> str:
        return f"{x:.2f}".replace(".", ",")
    avisos.append(f"Vão {vao}: TSd = {br(tor.tsd / 100)} kN·m < {f'{100 * lim:g}'.replace('.', ',')} % de TRd2 = "
                  f"{br(tor.trd2 / 100)} kN·m: torção desprezada (resíduo da torção de compatibilidade, 17.5.1.2; "
                  "D-1229)")
    return None


def delta_minimo(nos_moveis: bool) -> float:
    """δ ≥ 0,90 com nós móveis e ≥ 0,75 com nós fixos (14.6.4.3)."""
    return 0.90 if nos_moveis else 0.75


def xd_redistribuicao(delta: float, fck: float) -> float:
    """x/d ≤ (δ − 0,44)/1,25 até C50 e (δ − 0,56)/1,25 de C55 a C90 (14.6.4.3)."""
    return (delta - (0.44 if fck <= 50 else 0.56)) / 1.25


def _vaos(entrada: VigaEntrada) -> list[VaoViga]:
    return sorted(entrada.vaos, key=lambda v: v.s0)


def redistribuivel(entrada: VigaEntrada, apoio: ApoioViga) -> bool:
    """O momento do apoio é hiperestático: o apoio é de algum vão e nenhum vão vizinho é balanço (no balanço o momento
    é isostático). Vale para o apoio interno e para o da ponta (pilar ou engaste), como no VigaCalc."""
    vizinhos = [v for v in entrada.vaos if apoio in (v.apoio_esq, v.apoio_dir)]
    return bool(vizinhos) and not any(v.balanco for v in vizinhos)


def momento_no_apoio(diagrama: DiagramaViga, apoio: ApoioViga) -> float:
    """M do nó (kN·m): o menor entre as faces e o centro do apoio, dos dois lados (com trecho rígido, o diagrama do
    solver para na face; sem ele, o pico negativo fica no centro)."""
    return min(diagrama.valor("m", s, lado) for s in (apoio.s0, apoio.centro, apoio.s1) for lado in ("esq", "dir"))


def _pontos(diagrama: DiagramaViga, extras: list[float]) -> list[tuple[float, str, int | None]]:
    """Pontos (x, lado, índice no diagrama ou None) com os x extras dentro do diagrama, cada um dos dois lados."""
    pts: list[tuple[float, str, int | None]] = []
    xs = diagrama.x
    for i, x in enumerate(xs):
        repetido_antes = i > 0 and abs(xs[i - 1] - x) <= TOL
        repetido_depois = i + 1 < len(xs) and abs(xs[i + 1] - x) <= TOL
        lado = "dir" if repetido_antes and not repetido_depois else "esq"
        pts.append((x, lado, i))
    for x in extras:
        if not xs[0] - TOL <= x <= xs[-1] + TOL:
            continue
        iguais = [p for p in pts if abs(p[0] - x) <= TOL]
        if iguais and (abs(x - xs[0]) <= TOL or abs(x - xs[-1]) <= TOL):
            continue                             # ponta do diagrama: sem o lado de fora
        if not iguais:
            pts += [(x, "esq", None), (x, "dir", None)]
        elif len(iguais) == 1:
            pts.append((x, "dir", None))
    pts.sort(key=lambda p: (p[0], 0 if p[1] == "esq" else 1))
    return pts


def redistribuir(diagrama: DiagramaViga, entrada: VigaEntrada, delta: float) -> DiagramaViga:
    """Diagrama com os negativos dos apoios hiperestáticos reduzidos a δ·M e cada vão reequilibrado pela reta entre os
    centros dos seus apoios (14.6.4.3): M′ = M − (1 − δ)·[Me·(1 − ξ) + Md·ξ], V′ = V − (1 − δ)·(Md − Me)/L, com
    ξ = (x − ce)/L e L entre os centros. Só os momentos negativos do nó se reduzem (reduzir um positivo seria contra
    a segurança)."""
    if delta >= 1.0 - 1e-12:
        return diagrama
    # (faixa lo, hi, ce, cd, ΔMe, ΔMd) de cada vão; nas pontas sem balanço a faixa vai até a ponta do diagrama e a
    # correção fica constante além do centro do apoio (ΔV = 0 ali, então V′ = dM′/dx continua valendo)
    correcoes: list[tuple[float, float, float, float, float, float]] = []
    centros: list[float] = []
    for (lo, hi, _), v in zip(_dominios(entrada), _vaos(entrada)):
        dm = [0.0, 0.0]
        if not v.balanco:
            for j, apoio in enumerate((v.apoio_esq, v.apoio_dir)):
                m_no = momento_no_apoio(diagrama, apoio) if redistribuivel(entrada, apoio) else 0.0
                dm[j] = (1.0 - delta) * m_no if m_no < 0 else 0.0
        if dm[0] or dm[1]:
            ce, cd = v.apoio_esq.centro, v.apoio_dir.centro
            centros += [ce, cd]
        else:
            ce = cd = math.nan
        correcoes.append((lo, hi, ce, cd, dm[0], dm[1]))

    def no_trecho(x: float, lado: str, a: float, b: float) -> bool:
        return (a + TOL < x < b - TOL) or (abs(x - a) <= TOL and lado == "dir") or (abs(x - b) <= TOL and lado == "esq")

    def correcao(x: float, lado: str) -> tuple[float, float]:
        for lo, hi, ce, cd, de, dd in correcoes:
            if not no_trecho(x, lado, lo, hi):
                continue
            if not (de or dd):
                return 0.0, 0.0
            if no_trecho(x, lado, ce, cd):
                L = cd - ce
                xi = (x - ce) / L
                return -(de * (1.0 - xi) + dd * xi), -(dd - de) / L
            return (-de, 0.0) if x <= ce + TOL else (-dd, 0.0)
        return 0.0, 0.0

    x_ini, x_fim = diagrama.x[0], diagrama.x[-1]
    xs, ms, vs, ts = [], [], [], []
    for x, lado, i in _pontos(diagrama, centros):
        if x <= x_ini + TOL:                     # nas pontas do diagrama só existe o lado de dentro
            lado = "dir"
        elif x >= x_fim - TOL:
            lado = "esq"
        m = diagrama.m[i] if i is not None else diagrama.valor("m", x, lado)
        v = diagrama._serie("v")[i] if i is not None else diagrama.valor("v", x, lado)
        t = diagrama._serie("t")[i] if i is not None else diagrama.valor("t", x, lado)
        dm, dv = correcao(x, lado)
        xs.append(x)
        ms.append(m + dm)
        vs.append(v + dv)
        ts.append(t)
    return DiagramaViga(diagrama.nome, diagrama.tipo, tuple(xs), tuple(ms),
                        tuple(vs) if diagrama.v else (), tuple(ts) if diagrama.t else ())


def redistribuir_esforco(esforco: EsforcoViga, entrada: VigaEntrada, delta: float) -> EsforcoViga:
    """Os diagramas de ELU redistribuídos; os de serviço e os casos ficam como estão (o ELS vem da grelha, D-287)."""
    if delta >= 1.0 - 1e-12:
        return esforco
    diags = tuple(redistribuir(d, entrada, delta) if d.tipo == ELU else d for d in esforco.diagramas)
    return EsforcoViga(esforco.viga_id, esforco.origem, diags, esforco.identificacao, esforco.avisos)


# ---------------------------------------------------------------- leitura da envoltória


def _valores(xs: tuple[float, ...], ys: tuple[float, ...], x: float) -> list[float]:
    """Valores da série em x (os dois lados, num salto); linear entre pontos; constante fora."""
    if x <= xs[0] + TOL:
        return [ys[0]] if x < xs[0] - TOL else [ys[i] for i in range(len(xs)) if abs(xs[i] - xs[0]) <= TOL]
    if x >= xs[-1] - TOL:
        if x > xs[-1] + TOL:
            return [ys[-1]]
        return [ys[i] for i in range(len(xs)) if abs(xs[i] - xs[-1]) <= TOL]
    lo, hi = bisect.bisect_left(xs, x - TOL), bisect.bisect_right(xs, x + TOL)
    if lo < hi:
        return [ys[i] for i in range(lo, hi)]
    i = lo - 1
    x0, x1 = xs[i], xs[i + 1]
    return [ys[i] + (ys[i + 1] - ys[i]) * (x - x0) / (x1 - x0)]


def _no_intervalo(xs: tuple[float, ...], ys: tuple[float, ...], a: float, b: float) -> list[tuple[float, float]]:
    """(x, valor) dos pontos da série em [a, b], com as pontas interpoladas (os dois lados de cada salto)."""
    pts = [(a, y) for y in _valores(xs, ys, a)] + [(b, y) for y in _valores(xs, ys, b)]
    pts += [(x, y) for x, y in zip(xs, ys) if a - TOL <= x <= b + TOL]
    return pts


def extremo(xs: tuple[float, ...], ys: tuple[float, ...], a: float, b: float, maior: bool) -> tuple[float, float]:
    """(x, valor) do máximo (ou mínimo) da série linear por trechos em [a, b]."""
    pts = _no_intervalo(xs, ys, a, b)
    return max(pts, key=lambda p: p[1]) if maior else min(pts, key=lambda p: p[1])


def media_na_faixa(xs: tuple[float, ...], ys: tuple[float, ...], a: float, b: float) -> float:
    """Média da série linear por trechos (saltos = dois pontos com o mesmo x) em [a, b]: integral exata dos trapézios
    dividida por b − a; fora da série vale o valor da ponta."""
    if b - a <= TOL:
        return max(_valores(xs, ys, a))
    total = 0.0
    if a < xs[0]:
        total += ys[0] * (min(b, xs[0]) - a)
    if b > xs[-1]:
        total += ys[-1] * (b - max(a, xs[-1]))
    for x0, x1, y0, y1 in zip(xs, xs[1:], ys, ys[1:]):
        lo, hi = max(a, x0), min(b, x1)
        if hi - lo <= 0.0 or x1 - x0 <= 0.0:
            continue
        def y(x):
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
        total += (y(lo) + y(hi)) / 2 * (hi - lo)
    return total / (b - a)


def leituras_torcao(xs: tuple[float, ...], t_abs: tuple[float, ...], a: float, b: float, pontos: int,
                    faixa: float = 0.0) -> list[tuple[float, float]]:
    """(x, |T|) das seções de leitura do vão entre as faces a e b (D-1281/D-1282), as mesmas de `tsd_do_vao`; o TSd do
    vão é o maior delas e o de um trecho do vão (CAL.5, D-1823), o maior das que caem nele."""
    if faixa > TOL and b - a > TOL:
        if pontos < 2:
            secoes = [a, b] + [x for x in xs if a < x < b]
        else:
            secoes = [a + (b - a) * i / (pontos - 1) for i in range(pontos)]
        return [(x, media_na_faixa(xs, t_abs, max(a, x - faixa / 2), min(b, x + faixa / 2))) for x in secoes]
    if pontos < 2 or b - a <= TOL:
        return [extremo(xs, t_abs, a, b, maior=True)]
    lidas = []
    for i in range(pontos):
        x = a + (b - a) * i / (pontos - 1)
        vs = _valores(xs, t_abs, x)
        lidas.append((x, vs[-1] if i == 0 else vs[0] if i == pontos - 1 else max(vs)))
    return lidas


def tsd_do_vao(xs: tuple[float, ...], t_abs: tuple[float, ...], a: float, b: float, pontos: int,
               faixa: float = 0.0) -> float:
    """TSd do vão entre as faces a e b (D-1281): o maior |T| da envoltória em `pontos` seções igualmente espaçadas
    (as duas faces incluídas), como o CAD/Vigas do TQS (13 pontos por vão, sem média). Na face vale o lado de dentro
    do vão; num salto no meio, o maior dos dois lados. `pontos` < 2: o pico em todos os pontos do diagrama.
    `faixa` (m) > 0 (D-1282): em cada seção, a média de |T| em [x − faixa/2, x + faixa/2] cortada nas faces (com
    `pontos` < 2, nas seções do diagrama e nas faces)."""
    return max(v for _x, v in leituras_torcao(xs, t_abs, a, b, pontos, faixa))


def pontas_de_leitura(v, h: float | None = None) -> tuple[float, float]:
    """(a, b): as pontas dos 13 pontos da VGESFS do vão `v`, os eixos dos apoios (a ponta do vão sem apoio); com `h`,
    os eixos EFETIVOS."""
    a = 0.5 * (v.apoio_esq.s0 + v.apoio_esq.s1) if v.apoio_esq is not None else v.s0
    b = 0.5 * (v.apoio_dir.s0 + v.apoio_dir.s1) if v.apoio_dir is not None else v.s1
    if h is not None:
        # VI.11r (D-2312): eixo efetivo do apoio a mín(t/2; 0,3·h) da face (NBR 6118 14.6.2.4), como as pontas da
        # VGESFS (V3 do Piso 2 da obra-padrão no P6 de 2,0 m: depev 0,85, eixo efetivo 0,15 dentro da face)
        if v.apoio_esq is not None:
            a = v.apoio_esq.s1 - v.apoio_esq.recuo(h)
        if v.apoio_dir is not None:
            b = v.apoio_dir.s0 + v.apoio_dir.recuo(h)
    return a, b


def com_extremos_no_eixo(entrada: VigaEntrada) -> VigaEntrada:
    """D-2624: a entrada com os apoios EXTREMOS em viga lidos no eixo (`ApoioViga.no_eixo`). A viga entra na outra sem
    trecho rígido no pórtico: a barra vai até o nó no eixo, e é nele que o TQS lê o momento (EST-OP-TRANS-16, Transição, V6 e
    V8 na V1 de 60 cm: −9,54 tf·m no ponto 0 da VGESFS da V8; no eixo −9,53, a 12 cm dele −8,49)."""
    novos = {id(ap): replace(ap, no_eixo=True) for ap in entrada.apoios
             if ap.tipo == VIGA and not ap.no_eixo and entrada.vao_extremo(ap) is not None}
    if not novos:
        return entrada
    return replace(entrada, apoios=type(entrada.apoios)(novos.get(id(ap), ap) for ap in entrada.apoios),
                   vaos=type(entrada.vaos)(replace(v, apoio_esq=novos.get(id(v.apoio_esq), v.apoio_esq),
                                                   apoio_dir=novos.get(id(v.apoio_dir), v.apoio_dir)) for v in entrada.vaos))


def positivo_nos_pontos(env, v, pontos: int, h: float | None = None) -> tuple[float, float]:
    """VI.11c3e (D-2492): (s, Md) do positivo do vão `v` como o «M.[+] Max» do RELGER do TQS: o maior da envoltória
    `m_max` em `pontos` seções igualmente espaçadas entre as pontas de leitura (`pontas_de_leitura`), as duas incluídas.
    O pico entre dois pontos (carga concentrada de uma viga que apoia) fica de fora, como no TQS. VI.11d2s6: nas duas
    pontas vale o lado de dentro do vão. No pilar que nasce na viga o momento salta e o lado de fora é do vão vizinho."""
    a, b = pontas_de_leitura(v, h)
    n = max(1, pontos - 1)
    dentro = 1e-6 if b - a > 1e-3 else 0.0
    pontos_s = [(a + (b - a) * i / n, dentro * ((i == 0) - (i == n))) for i in range(n + 1)]
    return max(((x, _interp_x(env.x, env.m_max, x + dx)) for x, dx in pontos_s), key=lambda p: p[1])


def vsd_nos_pontos(env, v, pontos: int, h: float | None = None, internos: tuple[bool, bool] = (False, False)) -> float:
    """VSd do vão: o maior das `leituras_vsd`."""
    return max(leituras_vsd(env, v, pontos, h, internos))


def leituras_vsd(env, v, pontos: int, h: float | None = None, internos: tuple[bool, bool] = (False, False)) -> list[float]:
    """VI.11l (D-2306): o |V| da envoltória (v_max e v_min) do vão `v` em `pontos` seções igualmente
    espaçadas entre os eixos dos apoios, as duas pontas incluídas, como os 13 pontos da VGESFS que o CAD/Vigas do TQS
    lê (Vsd do RELGER = 1,4·máx |Q|). Só valem as amostras da envoltória do próprio vão: a seção que cai entre o eixo
    do apoio e a 1ª (ou última) amostra do vão é extrapolada em linha reta das duas amostras de dentro mais próximas,
    ou fica com o valor da ponta quando há carga concentrada nela (interpolar por cima do apoio misturaria o cortante
    do vão vizinho, de sinal trocado). Ponta livre do balanço: a própria ponta. `internos`: (esq., dir.) apoio com vão dos
    dois lados que segue a leitura do eixo do pilar (D-2496, `leituras_cortante_eixo_tqs`)."""
    a, b = pontas_de_leitura(v, h)
    amostras = list(zip(env.x, env.v_max, env.v_min))
    no_a = [p for p in amostras if abs(p[0] - a) <= 1e-9][-1:]       # no eixo: o valor do lado de dentro do vão
    no_b = [p for p in amostras if abs(p[0] - b) <= 1e-9][:1]
    dentro = no_a + [p for p in amostras if a + 1e-9 < p[0] < b - 1e-9] + no_b
    if len(dentro) < 2:
        return [max(abs(vx), abs(vn)) for _, vx, vn in dentro] or [0.0]
    xs, v_maximos, v_minimos = zip(*dentro)
    x_ini, x_fim = xs[0], xs[-1]

    face_a = v.apoio_esq.s1 if v.apoio_esq is not None else -math.inf
    face_b = v.apoio_dir.s0 if v.apoio_dir is not None else math.inf

    def _ponta(x, xp, perto, longe):
        # carga concentrada na amostra da ponta (abscissa repetida): vale o valor do lado do apoio, sem inclinação
        if xs.count(xp) > 1 or longe is None or abs(longe[0] - perto[0]) < 0.02:
            return perto[1], perto[2]
        # D-2312: dentro do apoio (além da face, trecho rígido sem carga) o cortante não cresce: fica o da amostra
        if h is not None and (x < face_a - 1e-9 <= xp or x > face_b + 1e-9 >= xp):
            return perto[1], perto[2]
        t = (x - perto[0]) / (longe[0] - perto[0])
        return perto[1] + t * (longe[1] - perto[1]), perto[2] + t * (longe[2] - perto[2])

    esq = dentro[0]
    esq2 = next((p for p in dentro if p[0] > x_ini), None)
    dir_ = dentro[-1]
    dir2 = next((p for p in reversed(dentro) if p[0] < x_fim), None)

    n = max(1, pontos - 1)
    lidas = []
    for i in range(n + 1):
        x = a + (b - a) * i / n
        if x < x_ini:
            vx, vn = _ponta(x, x_ini, esq, esq2)
        elif x > x_fim:
            vx, vn = _ponta(x, x_fim, dir_, dir2)
        else:
            # no salto de uma carga concentrada valem os dois lados, senão a leitura dependeria do sentido da viga
            vx, vn = max(_valores(xs, v_maximos, x)), min(_valores(xs, v_minimos, x))
        lidas.append((vx, vn))
    if h is not None and any(internos):
        eixo_a, eixo_b = pontas_de_leitura(v)
        e_a, e_b = (a - eixo_a if internos[0] else 0.0), (eixo_b - b if internos[1] else 0.0)
        lidas = list(zip(*(leituras_cortante_eixo_tqs([p[k] for p in lidas], b - a, e_a, e_b) for k in (0, 1))))
    return [max(abs(x) for x in par_v) for par_v in lidas]


ACRESCIMO_EIXO_TQS = 1.015                       # D-2496: V no eixo do pilar interno = 1,015 × V no eixo efetivo
EXCENTRICIDADE_MINIMA_TQS = 0.01                 # m: abaixo disso o TQS não segue a regra dos dois lados (e = 0,5 cm)


def leituras_cortante_eixo_tqs(q, vao: float, e_a: float, e_b: float) -> list[float]:
    """VI.11c3i (D-2496): as leituras de V com que o CAD/Vigas do TQS dimensiona o cortante (tabela «FORÇAS CORTANTES
    MÁXIMAS E MÍNIMAS» do RELDTVeT) a partir das `q` da VGESFS, igualmente espaçadas no vão efetivo `vao` (m). `e_a` e
    `e_b`: distância do eixo efetivo ao eixo do pilar em cada ponta de apoio interno (0 no apoio extremo ou sem
    distância). Os pontos passam a dividir o vão + e_a + e_b, em linha reta entre as `q`; no eixo do pilar interno V =
    1,015·V(eixo efetivo), e o ponto vizinho fica com o V do eixo efetivo (se este cai antes dele). Um pico no 2.º ponto
    da VGESFS (viga ou laje que apoia junto do pilar) deixa de ser lido, como no TQS."""
    e_a = e_a if e_a >= EXCENTRICIDADE_MINIMA_TQS else 0.0
    e_b = e_b if e_b >= EXCENTRICIDADE_MINIMA_TQS else 0.0
    if e_a == 0.0 and e_b == 0.0:
        return list(q)
    n = len(q) - 1
    xs, ys = [e_a + vao * i / n for i in range(n + 1)], list(q)
    total = vao + e_a + e_b
    if e_a > 0.0:
        xs, ys = [0.0, *xs], [ACRESCIMO_EIXO_TQS * q[0], *ys]
    if e_b > 0.0:
        xs, ys = [*xs, total], [*ys, ACRESCIMO_EIXO_TQS * q[-1]]
    novas = [_interp(xs, ys, total * i / n) for i in range(n + 1)]
    if 0.0 < e_a <= total / n:
        novas[1] = q[0]
    if 0.0 < e_b <= total / n:
        novas[-2] = q[-1]
    return novas


def _apoios_internos(entrada: VigaEntrada, v) -> tuple[bool, bool]:
    """(esq., dir.): o apoio do vão `v` tem outro vão (ou balanço) do outro lado."""
    return tuple(ap is not None and any(w is not v and (w.apoio_esq is ap or w.apoio_dir is ap) for w in entrada.vaos)
                 for ap in (v.apoio_esq, v.apoio_dir))


def leituras_torcao_tqs(env, v, h: float, extras: tuple[float, ...] = ()) -> list[tuple[float, float]]:
    """VI.11c3b (D-2438): (x, |T|) das leituras do TSd como o CAD/Vigas do TQS. |T| da envoltória nos 13 pontos
    igualmente espaçados entre os eixos efetivos dos apoios (a = mín(t/2; 0,3·h) da face, 14.6.2.4; no eixo, o valor do
    lado de dentro do vão; ponta livre do balanço: a própria ponta), em linha reta entre eles; devolve esse traçado
    nas faces, nos `extras` entre as faces (divisas dos trechos de estribos) e nos pontos que caem entre as faces: o
    maior deles é o TSd (máximo de uma poligonal). Piso 2 da obra-padrão, V5 vão 1: pontos 0,109 e 0,045 tf·m (×1,4) a
    0 e L/12 = 0,417 m do eixo efetivo; na face do P6 (0,10 m) 0,109 − 0,064·0,10/0,417 = 0,094 → «Tsd 0.09» do RELGER."""
    a = v.s0 if v.apoio_esq is None else v.apoio_esq.s1 - v.apoio_esq.recuo(h)
    b = v.s1 if v.apoio_dir is None else v.apoio_dir.s0 + v.apoio_dir.recuo(h)
    xs = [a + (b - a) * i / 12.0 for i in range(13)]
    ts = []
    for i, x in enumerate(xs):
        vs = _valores(env.x, env.t_abs, x)
        ts.append(vs[-1] if i == 0 else vs[0] if i == 12 else max(vs))

    def poligonal(x: float) -> float:
        if x <= xs[0]:
            return ts[0]
        if x >= xs[-1]:
            return ts[-1]
        k = min(int((x - a) / (b - a) * 12.0), 11)
        t = (x - xs[k]) / (xs[k + 1] - xs[k])
        return ts[k] + t * (ts[k + 1] - ts[k])

    secoes = sorted({v.s0, v.s1, *(x for x in extras if v.s0 < x < v.s1), *(x for x in xs if v.s0 < x < v.s1)})
    return [(x, poligonal(x)) for x in secoes]


def tsd_do_trecho(lidas: list[tuple[float, float]], a: float, b: float) -> float:
    """CAL.5 (D-1823): TSd do trecho [a, b] do vão, o maior |T| das seções de leitura do vão que caem nele (as das
    divisas valem para os dois trechos); sem seção dentro, a mais próxima do meio do trecho."""
    dentro = [v for x, v in lidas if a - 1e-9 <= x <= b + 1e-9]
    if dentro:
        return max(dentro)
    meio = (a + b) / 2.0
    return min(lidas, key=lambda p: abs(p[0] - meio))[1]


# ---------------------------------------------------------------- envoltória decalada (18.3.2.3.1)


@dataclass(frozen=True)
class EnvoltoriaDecalada:
    x: tuple[float, ...]
    m_max: tuple[float, ...]          # kN·m
    m_min: tuple[float, ...]


def _dominios(entrada: VigaEntrada) -> list[tuple[float, float, int]]:
    """Faixa de cada vão: entre os centros dos apoios internos; o primeiro e o último vão (balanço ou não) vão até o
    infinito do seu lado, para cobrir o trecho entre a ponta do diagrama e o centro do apoio da ponta."""
    vaos = _vaos(entrada)
    faixas = []
    for i, v in enumerate(vaos):
        a = -math.inf if i == 0 or v.apoio_esq is None else v.apoio_esq.centro
        b = math.inf if i == len(vaos) - 1 or v.apoio_dir is None else v.apoio_dir.centro
        faixas.append((a, b, v.indice))
    return faixas


RAMOS_MAX = 8


def _estribos(cort, tor, par: ParametrosViga, indice: int, avisos: list, local: float = 0.0,
              phi: float | None = None) -> tc.Estribos:
    """Estribos do vão: com `par.ramos` fixo, esse número; com 0 (automático), o menor número par de ramos (2, 4, 6...)
    cuja distância entre ramos st = (bw − 2c − φt)/(n − 1) não passa de st,max (18.3.3.2), como faz o TQS. `local`
    (cm²/cm por ramo) e `phi` (mm): ação local na borda (FR.3a)."""
    if phi is None and par.s_minimo_estribo > 0.0:
        # D-1731: a bitola dos critérios e, se o espaçamento fica abaixo do mínimo, a seguinte (até bw/10, 18.3.3.2)
        cands = [p for p in BITOLAS_ESTRIBO_LOCAL if par.phi_estribo - 1e-9 <= p <= cort.bw + 1e-9] or [par.phi_estribo]
        for p in cands:
            est = _estribos(cort, tor, replace(par, s_minimo_estribo=0.0), indice, [], local, p)
            if est.s >= par.s_minimo_estribo * CM - 1e-9:
                break
        else:
            avisos.append(f"Vão {indice}: nem Ø{_virg(cands[-1])} deixa o espaçamento dos estribos em "
                          f"{_virg(par.s_minimo_estribo * CM)} cm ou mais (D-1731).")
        return _estribos(cort, tor, replace(par, s_minimo_estribo=0.0), indice, avisos, local, est.phi)
    phi = par.phi_estribo if phi is None else phi
    if par.ramos:
        return tc.estribos(cort, tor, phi, par.ramos, par.cobrimento * CM, local, par.torcao_minima_unica)
    for n in range(2, RAMOS_MAX + 1, 2):
        est = tc.estribos(cort, tor, phi, n, par.cobrimento * CM, local, par.torcao_minima_unica)
        if est.st <= est.st_max + 1e-9:
            return est
    avisos.append(f"Vão {indice}: nem {RAMOS_MAX} ramos respeitam a distância máxima entre ramos st,max = "
                  f"{est.st_max:.1f} cm (18.3.3.2); ficam {RAMOS_MAX} ramos.".replace(".", ","))
    return est


BITOLAS_ESTRIBO_LOCAL = (5.0, 6.3, 8.0, 10.0, 12.5)      # mm


def estribos_com_acao_local(cort, tor, par: ParametrosViga, indice: int, avisos: list, tipo: str, inversao: float,
                            bw: float, md_desnivel: float = 0.0, minima_desnivel: bool = True
                            ) -> tuple[tc.Estribos, al.ResultadoAcaoLocal | None, al.ResultadoAcaoLocal | None]:
    """FR.3a (procedimento França 9074, D-1163): estribos com a armadura da ação local num ramo. A bitola começa na
    dos critérios e sobe (até bw/10, 18.3.3.2) enquanto o espaçamento fica abaixo do mínimo `s_minimo_estribo`; o
    d da faixa usa a bitola adotada (eixo do ramo a c + φt/2 da face).

    FR.4c2 (procedimento França 9504, D-1167): `md_desnivel` (kN·m/m) é o negativo da laje na viga de desnível; a
    área dele («As(bw)») soma-se no MESMO ramo (a favor da segurança: a ação local e o desnível podem tracionar faces
    diferentes). Devolve (estribos, ação local ou None, desnível ou None)."""
    pa = par.acao_local
    com_acao = tipo not in (al.NENHUMA, "", None)
    cands = [p for p in BITOLAS_ESTRIBO_LOCAL if par.phi_estribo - 1e-9 <= p <= bw * CM + 1e-9] or [par.phi_estribo]

    def com(phi):
        r = (al.calcular(tipo, bw, par.cobrimento, phi, par.fck, par.fywk, inversao, viga=True, par=pa,
                         crit=par.crit) if com_acao else None)
        rd = (al.calcular_desnivel(md_desnivel, bw, par.cobrimento, phi, par.fck, par.fywk, crit=par.crit,
                                   com_minima=minima_desnivel) if md_desnivel > TOL else None)
        return r, rd, sum(x.por_cm for x in (r, rd) if x is not None)

    for phi in cands:
        r, rd, local = com(phi)
        est = _estribos(cort, tor, par, indice, [], local, phi)
        if est.s >= pa.s_minimo_estribo * CM - 1e-9:
            break
    else:
        origem = " e ".join([tipo.lower()] * com_acao + [al.DESNIVEL.lower()] * (md_desnivel > TOL))
        regra = ", ".join(["D-1163"] * com_acao + ["D-1167"] * (md_desnivel > TOL))
        avisos.append(f"Vão {indice}: {origem}: nem Ø{_virg(cands[-1])} deixa o espaçamento dos estribos em "
                      f"{_virg(pa.s_minimo_estribo * CM)} cm ou mais ({regra}).")
    est = _estribos(cort, tor, par, indice, avisos, local, phi)
    avisos += [f"Vão {indice}: {a}" for x in (r, rd) if x is not None for a in x.avisos]
    return est, r, rd


ALCANCE_DESNIVEL = 0.50      # m: vão sem estação de laje dentro dele toma as de até essa distância das faces


def md_desnivel_no_vao(entrada: VigaEntrada, s0: float, s1: float) -> float:
    """FR.4c2 (D-1167): o maior m_d (kN·m/m) do negativo da laje de desnível entre s0 e s1 (m, no eixo da viga). O vão
    curto (até 2 × `ALCANCE_DESNIVEL`) pode não ter estação da malha da laje entre as faces: aí valem as de até
    `ALCANCE_DESNIVEL` além delas (a malha da maciça é de 0,35 m por padrão), a favor da segurança. O vão mais longo
    sem estação dentro não tem desnível (a vizinha de outro topo é a do vão ao lado)."""
    dentro = [md for s, md in entrada.desnivel_laje if s0 - TOL <= s <= s1 + TOL]
    if dentro or s1 - s0 > 2 * ALCANCE_DESNIVEL:
        return max(dentro, default=0.0)
    a = ALCANCE_DESNIVEL
    return max((md for s, md in entrada.desnivel_laje if s0 - a <= s <= s1 + a), default=0.0)


_JANELAS_RS = getattr(nucleo.modulo(), "viga_janelas_decaladas", None)       # PG.81


def envoltoria_decalada(env: Envoltoria, entrada: VigaEntrada, a_l: dict[int, float]) -> EnvoltoriaDecalada:
    """Desloca cada ponto ξ do diagrama de M de aℓ do seu vão (o maior, no centro de um apoio comum a dois vãos) no
    sentido desfavorável (18.3.2.3.1): Mdec,máx(x) = máx M_máx(ξ) com |ξ − x| ≤ aℓ(ξ); o mínimo, igual. Calculada nos
    pontos da envoltória e nos pontos deslocados de ±aℓ (os centros dos apoios internos também, onde a janela de um
    vão começa a contar); entre eles, a reta fica do lado da segurança (o máximo de
    retas é convexo; o mínimo, côncavo)."""
    faixas = [(a, b, a_l[k]) for a, b, k in _dominios(entrada)]
    xs = env.x
    x0, x1 = xs[0], xs[-1]

    grade = set(xs)
    for x in list(xs) + [c for a, b, _ in faixas for c in (a, b) if math.isfinite(c)]:
        for a, b, al in faixas:
            if a - TOL <= x <= b + TOL:
                grade |= {min(max(x - al, x0), x1), min(max(x + al, x0), x1)}

    def janela(x: float, ys: tuple[float, ...], maior: bool) -> float:
        valores = []
        for a, b, al in faixas:
            lo, hi = max(x - al, a, x0), min(x + al, b, x1)
            if lo <= hi + TOL:
                valores += [y for _, y in _no_intervalo(xs, ys, lo, hi)]
        return max(valores) if maior else min(valores)

    def serie(ys: tuple[float, ...], maior: bool) -> tuple[float, ...]:
        if _JANELAS_RS is not None and (r := _JANELAS_RS(xs, ys, faixas, gx, maior)) is not None:
            return tuple(r)
        return tuple(janela(x, ys, maior) for x in gx)

    gx = sorted(grade)
    return EnvoltoriaDecalada(tuple(gx), serie(env.m_max, True), serie(env.m_min, False))


# ---------------------------------------------------------------- seções de cálculo e dimensionamento


@dataclass(frozen=True)
class SecaoFlexao:
    rotulo: str                       # «Vão 1», «Apoio P2»
    s: float                          # m, posição do Md
    md: float                         # kN·m, com sinal (negativo traciona em cima)
    xd_lim: float | None              # limite de x/d da seção redistribuída (14.6.4.3)
    resultado: fx.ResultadoFlexao
    # VT.1 (D-1530/D-1632): ligação mesa-alma do positivo com mesa (18.3.7); None na seção retangular e no negativo
    ligacao: ct.LigacaoMesaAlma | None = None
    # D-2569: As′ (cm²) deste negativo na conta própria do vão (`comprimida_na_conta_do_vao`); None fora do caso
    as_comp_vao: float | None = None
    # D-3134: a mínima da norma (cm²) da seção em que `resultado.as_min` é a armadura de montagem do apoio sem negativo
    as_min_norma: float | None = None
    # D-4451: no apoio, o lado que pede mais que a seção do meio e por isso vai ao detalhe; "" fora do caso
    lado_que_manda: str = ""
    # D-4451: a seção do meio, como era antes do lado que manda; é a que se compara com o TQS no lado sem negativo
    do_meio: "SecaoFlexao | None" = None


@dataclass(frozen=True)
class TrechoCortante:
    vao: int
    vsd: float                        # kN
    tsd: float                        # kN·m
    a_l: float                        # m (18.3.2.3.1)
    cortante: ct.ResultadoCortante
    torcao: tc.ResultadoTorcao | None
    estribos: tc.Estribos
    dobradas: ct.BarrasDobradas | None = None          # V.6c3c: planos de barras dobradas (com estribos reduzidos)
    planos: tuple["PlanosDobradas", ...] = ()
    # mudança de seção no meio do vão (exemplo V40 do escritório, 18/11/2026): ((s0, s1, bw, h, estribos), ...) de
    # cada trecho, dimensionado com a seção dele e a cortante do vão; vazio = os estribos do vão valem no vão todo
    subtrechos: tuple = ()
    # FR.3a (D-1163): balancim, gancho ou impacto na borda; a área por ramo entra nos estribos (`tc.estribos(local=)`)
    acao_local: al.ResultadoAcaoLocal | None = None
    # FR.4c2 (procedimento França 9504, D-1167): o negativo da laje na viga de desnível, num ramo do estribo
    desnivel: al.ResultadoAcaoLocal | None = None
    # CAL.4 (D-1821): ((s0, s1, vsd, estribos), ...) dos trechos do vão com estribos diferentes, cada um com a maior
    # cortante dele; vazio = os `estribos` (os da maior cortante do vão) valem no vão todo
    faixas: tuple = ()


@dataclass(frozen=True)
class PlanosDobradas:
    """V.6c3c: planos de barras dobradas junto a um apoio do vão (D47 do VigaCalc, `planos_dobradas`): o 1º centrado a
    s/2 da face e os seguintes a cada s, até a cortante passar a caber nos estribos reduzidos (e no concreto)."""
    vao: int
    apoio: str
    lado: int                         # +1: apoio à esquerda do vão; −1: à direita
    planos: int
    alcance: float                    # m a partir da face: planos·s
    v_face: float                     # kN, |VSd| na face
    v_fim: float                      # kN, maior |VSd| além dos planos
    v_estribos: float                 # kN, o que os estribos reduzidos e o concreto resistem
    limite: float                     # m, até onde os planos podem ir (meio do vão livre; o balanço inteiro)

    @property
    def ok(self) -> bool:
        return self.v_fim <= self.v_estribos * (1 + 1e-6)


@dataclass(frozen=True)
class ResultadoViga:
    entrada: VigaEntrada
    parametros: ParametrosViga
    envoltoria: Envoltoria            # ELU, já redistribuída quando δ < 1
    decalada: EnvoltoriaDecalada
    flexao: tuple[SecaoFlexao, ...]
    cortante: tuple[TrechoCortante, ...]
    avisos: tuple[str, ...] = field(default_factory=tuple)
    furos: tuple[fur.VerifFuro, ...] = field(default_factory=tuple)        # V.6c4a: `furos.VerifFuro` de cada furo (13.2.5.1)
    # VI.11s (D-2313): o negativo de cada lado do apoio («Apoio P2 (esq.)», «Apoio P2 (dir.)»), só com o critério
    flexao_lados: tuple[SecaoFlexao, ...] = field(default_factory=tuple)
    # D-4451: os mesmos lados com a seção que a viga tem na face do apoio (a de `flexao_lados` é a menor do vão)
    flexao_faces: tuple[SecaoFlexao, ...] = ()

    @property
    def ok(self) -> bool:
        return all(s.resultado.ok and (s.ligacao is None or s.ligacao.ok) for s in self.flexao) and all(
            t.cortante.ok and (t.torcao is None or t.torcao.ok) for t in self.cortante) and all(
            f.ok_borda and not f.corta_barra and f.resiste for f in self.furos)


def _validar(entrada: VigaEntrada, esforco: EsforcoViga, par: ParametrosViga) -> None:
    if not esforco.dimensiona:
        raise ErroDimensionamento(f"Esforços de origem «{esforco.origem}» não dimensionam antes das combinações do "
                                  "G06 (D-282).")
    if not esforco.do_tipo(ELU):
        raise ErroDimensionamento("Sem diagramas de ELU.")
    if not entrada.vaos:
        raise ErroDimensionamento("A viga não tem vãos.")
    if not delta_minimo(par.nos_moveis) - 1e-9 <= par.delta <= 1.0:
        raise ErroDimensionamento(f"δ = {par.delta:.2f} fora de [{delta_minimo(par.nos_moveis):.2f}; 1] "
                                  f"(14.6.4.3, nós {'móveis' if par.nos_moveis else 'fixos'}).")


RUIDO_NEGATIVO = 0.01                 # kN·m: abaixo disso o negativo no meio do vão é resíduo numérico


def rotulo_negativo_do_vao(indice: int, k: int = 0) -> str:
    """«Vão 1 (negativo)», o trecho de maior |Md|; os outros, «Vão 1 (negativo 2)», «Vão 1 (negativo 3)»... (D-2707)."""
    return f"Vão {indice} (negativo)" if k == 0 else f"Vão {indice} (negativo {k + 1})"


def _negativos_separados(env: Envoltoria, v: VaoViga, desprezivel: float = 0.0, sem_secao=()) -> list[tuple[float, float]]:
    """D-2707: (s, Md) do maior negativo de cada trecho contínuo de Md < 0 dentro do vão que não chega às faces dos
    apoios (o que chega é coberto pelas barras do apoio, `armacao`), do maior |Md| para o menor. O CAD/Vigas do TQS arma
    esses trechos com pelo menos a mínima («Diagrama M[-] não usual»). Abaixo de `desprezivel` (kN·m, D-2352; no mínimo
    `RUIDO_NEGATIVO`), sem seção própria: a cobertura da armação (`armacao.descobertos`) ainda confere o trecho.
    `sem_secao`: apoios de negativo desprezado, sem barra própria; o trecho que chega neles conta como separado."""
    solto_e, solto_d = (any(a is b for b in sem_secao) for a in (v.apoio_esq, v.apoio_dir))
    saida, atual, aberto = [], [], False
    for x, m in zip(env.x, env.m_min):
        if x < v.s0 - 1e-9:
            aberto = m < -TOL and not solto_e     # já vem negativo do apoio
            continue
        if x > v.s1 + 1e-9:
            if atual and (m >= -TOL or solto_d):  # muda de sinal até o apoio: também é separado
                saida.append(atual)
            atual = []
            break
        if m < -TOL:
            if not aberto and (atual or solto_e or x > v.s0 + 1e-9):
                atual.append((x, m))
            else:
                aberto = True
        else:
            if atual:
                saida.append(atual)
            atual, aberto = [], False
    limite = max(desprezivel, RUIDO_NEGATIVO)
    return sorted((p for t in saida if -(p := min(t, key=lambda q: q[1]))[1] >= limite), key=lambda p: (p[1], p[0]))


def secoes_flexao(entrada: VigaEntrada, env: Envoltoria, desprezivel: float = 0.0) -> list[tuple[str, float, float, ApoioViga | None]]:
    """(rótulo, s, Md, apoio) das seções de cálculo: o positivo máximo de cada vão, com os apoios vizinhos inteiros
    (um M⁺ no centro do apoio, de vento sem trecho rígido, fica do lado da segurança), e o negativo de cada apoio
    entre as suas faces, centro incluído (D-288). Sem positivo (ou sem negativo), a seção não entra. No vão, cada trecho
    negativo separado dos apoios (viga corrida sobre outras mais rígidas) tem a sua seção, com a mínima (D-2707)."""
    secoes = []
    ordem = sorted(dict.fromkeys(entrada.apoios), key=chave_do_apoio)      # D-2190: ordem fixa, sem conjunto
    # D-2352: apoio extremo em viga com o negativo abaixo do desprezível não tem seção (`dimensionar_viga` a tira)
    sem_secao = [a for a in (ordem[0], ordem[-1]) if a.tipo == VIGA
                 and -desprezivel < extremo(env.x, env.m_min, a.s0, a.s1, maior=False)[1]] if ordem else []
    for v in _vaos(entrada):                      # positivo: do começo do apoio da esquerda ao fim do da direita
        a = v.apoio_esq.s0 if v.apoio_esq is not None else v.s0
        b = v.apoio_dir.s1 if v.apoio_dir is not None else v.s1
        s, m = extremo(env.x, env.m_max, a, b, maior=True)
        if m > TOL:
            secoes.append((f"Vão {v.indice}", s, m, None))
    for a in ordem:
        s, m = extremo(env.x, env.m_min, a.s0, a.s1, maior=False)
        if m < -TOL:
            secoes.append((f"Apoio {a.nome}", s, m, a))
    for v in _vaos(entrada):                      # balanço: o negativo da ponta livre até o apoio já está no apoio
        if v.balanco:
            continue
        s, m = extremo(env.x, env.m_min, v.s0, v.s1, maior=False)
        apoios_m = [extremo(env.x, env.m_min, a.s0, a.s1, maior=False)[1] for a in (v.apoio_esq, v.apoio_dir)]
        trechos = _negativos_separados(env, v, desprezivel, sem_secao)
        if m < min(-TOL, min(apoios_m) - TOL):     # negativo no meio do vão maior que nos apoios
            trechos = [(s, m)] + [t for t in trechos if abs(t[1] - m) > TOL or abs(t[0] - s) > TOL]
        for k, (s, m) in enumerate(trechos):
            secoes.append((rotulo_negativo_do_vao(v.indice, k), s, m, None))
    return secoes


def _interp_x(xs: list[float], ys: list[float], x: float, lado: str = "esq") -> float:
    """y(x) linear na envoltória (x crescente; num salto, o primeiro valor, ou o último com `lado` = "dir"); fora dela,
    a ponta."""
    if lado == "dir":
        j = bisect.bisect_right(xs, x + 1e-12) - 1          # D-2316: o último ponto em x (lado direito do salto)
        if 0 <= j and abs(xs[j] - x) <= 1e-12:
            return ys[j]
    if x <= xs[0]:
        return ys[0]
    for i in range(1, len(xs)):
        if xs[i] >= x - 1e-12:
            x0, x1 = xs[i - 1], xs[i]
            return ys[i] if x1 - x0 <= 1e-12 else ys[i - 1] + (ys[i] - ys[i - 1]) * (x - x0) / (x1 - x0)
    return ys[-1]


def _pontas_do_trecho_rigido(xs: list[float], apoio: ApoioViga) -> tuple[float, float] | None:
    """Pontas (esquerda, direita) do trecho rígido da viga dentro do apoio: o diagrama não tem estação entre elas e o
    centro do apoio (K.3d5k2, D-1078). None quando há estação no centro (sem trecho rígido)."""
    c, tol = 0.5 * (apoio.s0 + apoio.s1), 1e-6
    i = bisect.bisect_left(xs, c - tol)
    if i < len(xs) and xs[i] <= c + tol:
        return None
    if i == 0 or i >= len(xs) or xs[i - 1] < apoio.s0 - tol or xs[i] > apoio.s1 + tol:
        return None
    return xs[i - 1], xs[i]


def _junto_a_balanco(entrada: VigaEntrada, apoio: ApoioViga) -> bool:
    return any(w.balanco for w in _vaos(entrada) if apoio in (w.apoio_esq, w.apoio_dir))


def _vao_do_lado(entrada: VigaEntrada, apoio, rotulo: str):
    """VI.11t (D-2314): o vão do lado `rotulo` («Apoio X (esq.)» ou «(dir.)») do apoio; None se não achar."""
    if apoio is None:
        return None
    if rotulo.endswith("(esq.)"):
        return next((v for v in _vaos(entrada) if v.apoio_dir is apoio), None)
    if rotulo.endswith("(dir.)"):
        return next((v for v in _vaos(entrada) if v.apoio_esq is apoio), None)
    return None


# D-4450 (VI.11j13): «fi,pe - fi do estribo por ponto da viga» = 2.50 cm no RELDTFNG do TQS V25 onde VSd > VRd2 (vão já
# reprovado, VIG-03). Só no negativo de cada lado do apoio: no positivo o RELDTFPS segue com o estribo adotado
PHI_ESTRIBO_BIELA_ESGOTADA_TQS = 25.0           # mm


def _phi_estribo_do_trecho(c) -> float:
    """VI.11y (D-2320): a bitola (mm) do estribo do vão (a maior entre o estribo do vão, os das faixas e dos subtrechos),
    como a «Bit» das linhas de cisalhamento do RELGER do TQS."""
    phis = [c.estribos.phi] + [f[3].phi for f in c.faixas] + [x[4].phi for x in c.subtrechos]
    return max(phis)


def _phi_estribo_da_secao(entrada: VigaEntrada, s: float, v_lado, phi_t_vao: dict, apoio=None) -> float | None:
    """VI.11y (D-2320): a bitola do estribo que entra no arranjo da altura útil da seção em `s`: a do vão do lado
    (D-2314); no meio de um vão, a dele; sobre o `apoio`, a maior dos vãos vizinhos (a favor da segurança), em
    qualquer ponto entre as faces (D-4451)."""
    if v_lado is not None:
        return phi_t_vao.get(v_lado.indice)
    if apoio is not None:
        vizinhos = [phi_t_vao[v.indice] for v in _vaos(entrada)
                    if v.indice in phi_t_vao and (v.apoio_esq is apoio or v.apoio_dir is apoio)]
        if vizinhos:
            return max(vizinhos)
    dentro = [v for v in _vaos(entrada) if v.s0 + 1e-6 < s < v.s1 - 1e-6]
    if dentro:
        return phi_t_vao.get(dentro[0].indice)
    junto = [phi_t_vao[v.indice] for v in _vaos(entrada)
             if v.indice in phi_t_vao and (abs(v.s0 - s) <= 1e-6 or abs(v.s1 - s) <= 1e-6)]
    return max(junto) if junto else None


def negativos_por_lado(entrada: VigaEntrada, env: Envoltoria,
                       ponto_l12: bool = False) -> dict[str, list[tuple[str, float, float]]]:
    """VI.11s (D-2313): por apoio (nome), os negativos de cada lado: (rótulo, s, Md) no eixo efetivo do lado
    (14.6.2.4: a = mín(t/2; 0,3·h) da face, h do vão daquele lado), como o M[-] do RELGER do TQS, também
    junto a balanço (D-3375). Só os lados com Md < 0.

    `ponto_l12` (VI.11c2o, D-2423): o lado fica com o maior negativo entre o eixo efetivo e o ponto a L/12 dele (o 2º
    dos 13 pontos da VGESFS, L entre os eixos efetivos do vão), como o RELGER do TQS no «Diagrama M[-] não usual»
    (geometria especial, Piso 1, V1 vão 2 no P2: ponto 0 −13,2 kN·m, ponto 1 −30,8; M[-] = 3,1 tf·m, As 2,34 cm²).
    O balanço segue a mesma leitura (D-4288): o pilar largo que pega a viga antes da face deixa o maior negativo fora do
    eixo efetivo (OBRA-6, Cobertura, V208 no P3: ponto 0 −7,4 tf·m, ponto 1 −24,1; o RELGER arma com M[-] = 24,10)."""
    lados: dict[str, list[tuple[str, float, float]]] = {}
    xs, ms = list(env.x), list(env.m_min)
    if len(xs) < 2:
        return lados

    def eixo_efetivo(v, apoio, nome_lado):
        pontas = _pontas_do_trecho_rigido(xs, apoio)
        if pontas is not None:
            # trecho rígido da viga no pilar (o modelo já tem os eixos efetivos): as pontas dele, como o DEPEV
            return pontas[1] if nome_lado == "dir." else pontas[0]
        a = apoio.recuo(entrada.secao_vao(v)[1])
        return apoio.s1 - a if nome_lado == "dir." else apoio.s0 + a

    for v in _vaos(entrada):
        ini = eixo_efetivo(v, v.apoio_esq, "dir.") if v.apoio_esq is not None else v.s0
        fim = eixo_efetivo(v, v.apoio_dir, "esq.") if v.apoio_dir is not None else v.s1
        for apoio, nome_lado in ((v.apoio_esq, "dir."), (v.apoio_dir, "esq.")):
            if apoio is None:
                continue
            sp = ini if nome_lado == "dir." else fim
            # VI.11v (D-2316): eixo efetivo no centro do apoio (t/2 ≤ 0,3·h), onde o pórtico tem o salto do momento do
            # pilar: cada lado lê o seu limite (TQS, obra-padrão Piso 2, V5 no P7: −3,655 × −5,384 tf·m)
            md = _interp_x(xs, ms, sp, "dir" if nome_lado == "dir." else "esq")
            if ponto_l12 and fim - ini > TOL:                             # D-4288: no balanço também
                s12 = ini + (fim - ini) / 12.0 if nome_lado == "dir." else fim - (fim - ini) / 12.0
                md12 = _interp_x(xs, ms, s12)
                if md12 < md:
                    sp, md = s12, md12
            lados.setdefault(apoio.nome, [])
            if md < -TOL:
                lados[apoio.nome].append((f"Apoio {apoio.nome} ({nome_lado})", sp, md))
    return lados


def aviso_dupla_reducao(esforco: EsforcoViga, delta: float) -> str | None:
    """D-288: a redistribuição é feita no modelo (plastificação e flexibilização das ligações, como no TQS); o δ da
    viga sobre esforços do solver conta a redução duas vezes. Os esforços digitados ou importados não avisam.
    Hipótese conservadora: avisa sempre que há δ < 1 sobre esforços do solver, sem ler ainda se o modelo plastifica
    (`grelha_plastifica_lajes_vigas`) ou flexibiliza a ligação viga-pilar; ler essa condição fica pendente."""
    if esforco.origem == SOLVER and delta < 1.0 - 1e-12:
        return (f"Redistribuição δ = {delta:g} sobre esforços do modelo: se o pórtico ou a grelha já plastificam ou "
                "flexibilizam as ligações, a redução fica contada duas vezes (D-288).")
    return None


ACO_DOBRADAS = {250.0: "CA-25", 500.0: "CA-50", 600.0: "CA-60"}


def _dobradas(v, cort: ct.ResultadoCortante, env: Envoltoria, par: ParametrosViga):
    """V.6c3c: planos de barras dobradas do vão (D47 do VigaCalc, 17.4.1.1.3, 17.4.2.2, 18.3.3.3): Vsb dos planos a
    cada s, no máximo 60 % de Vsw; os estribos ficam com o resto, nunca abaixo da mínima (17.4.1.1.1, a mínima é de
    estribos). Os planos vão de cada face de apoio até a |VSd| caber nos estribos reduzidos e no concreto
    (`cortante.capacidade` com o Asw calculado, a favor da segurança), no máximo até o meio do vão livre (o balanço
    inteiro). Devolve (dobradas, cortante dos estribos, planos, avisos)."""
    crit = par.crit
    aco_dob = ACO_DOBRADAS[min(ACO_DOBRADAS, key=lambda k: abs(k - par.fyk))]   # D-2429: fyk do cálculo em kgf/cm²
    dob = ct.barras_dobradas(cort, par.phi_dob, par.n_dob, par.alpha_dob, aco_dob, par.s_dob or None,
                             crit)
    avisos = []
    if not dob.uteis:
        avisos.append("Barras dobradas: VSd ≤ Vc, a armadura mínima de estribos resiste sozinha; as dobradas ficam de "
                      "fora.")
        return None, cort, (), avisos
    if cort.usa_minima:
        avisos.append("Barras dobradas: os estribos já estão na armadura mínima, que é só de estribos (17.4.1.1.1); "
                      "as dobradas não os reduzem e ficam de fora.")
        return None, cort, (), avisos
    if not dob.s_ok:
        avisos.append(f"Barras dobradas: s = {_virg(dob.s)} cm entre planos passa de 0,6·d·(1 + cotg α) = "
                      f"{_virg(dob.s_max)} cm (18.3.3.3.2).")
    cort_est = ct.com_dobradas(cort, dob)
    v_est = ct.capacidade(cort_est, cort_est.asw)
    s_m = dob.s / CM
    xs, vs = env.x, [max(abs(a), abs(b)) for a, b in zip(env.v_max, env.v_min)]
    lados = []
    livre = v.s1 - v.s0
    if v.apoio_esq is not None:
        lados.append((1, v.apoio_esq.nome, v.s0, livre if v.apoio_dir is None else livre / 2.0))
    if v.apoio_dir is not None:
        lados.append((-1, v.apoio_dir.nome, v.s1, livre if v.apoio_esq is None else livre / 2.0))
    planos, curtos = [], []
    for lado, nome, face, lim in lados:
        def no_ponto(u: float) -> float:
            return float(_interp(xs, vs, face + lado * u))

        def alem(a: float) -> float:
            """Maior |VSd| de a até o limite (distâncias da face, m)."""
            a = min(a, lim)
            dentro = [q for x, q in zip(xs, vs) if a - 1e-9 <= lado * (x - face) <= lim + 1e-9]
            return max([no_ponto(a)] + dentro)

        n_max = max(1, math.floor(lim / s_m + 1e-9))
        n = 0
        while n < n_max and alem(n * s_m) > v_est * (1 + 1e-6):
            n += 1
        v_fim = alem(n * s_m) if n * s_m < lim - 1e-9 else 0.0
        p = PlanosDobradas(v.indice, nome, lado, n, n * s_m, no_ponto(0.0), v_fim, v_est, lim)
        planos.append(p)
        if not p.ok:
            curtos.append(nome)
    if curtos:
        # Os estribos são os mesmos no vão inteiro: se os planos não cobrem todo o trecho em que a cortante passa da
        # capacidade dos estribos reduzidos (balanço com carga na ponta, carga concentrada perto do meio), os
        # estribos ficam sem redução e as dobradas saem (a favor da segurança).
        avisos.append(f"Barras dobradas junto a {', '.join(curtos)}: os planos, a cada {_virg(dob.s)} cm até o meio "
                      f"do vão, não chegam até onde a cortante cabe nos estribos reduzidos ({_virg(v_est)} kN); as "
                      "dobradas ficam de fora e os estribos resistem sozinhos.")
        return None, cort, (), avisos
    if dob.limitada:
        avisos.append("Barras dobradas: os planos resistiriam a mais de 60 % da armadura (17.4.1.1.3); vale só 60 %.")
    return dob, cort_est, tuple(planos), avisos


def _virg(x: float) -> str:
    return f"{x:.1f}".replace(".", ",")


def secao_flexao(entrada: VigaEntrada, s: float, apoio) -> tuple[float, float]:
    """(bw, h) da seção de flexão em s (D-411): sobre o apoio, a menor dos dois lados; no vão, a do vão que contém s."""
    if apoio is not None:
        return entrada.secao_apoio(apoio)
    for v in entrada.vaos:
        if v.s0 - 1e-9 <= s <= v.s1 + 1e-9:
            return entrada.secao_vao(v)
    return entrada.secao(s)


def secao_na_face(entrada: VigaEntrada, apoio, rotulo: str) -> tuple[float, float]:
    """D-4451: (bw, h) que a viga tem na face do apoio do lado do `rotulo` («Apoio X (esq.)» ou «(dir.)»), a efetiva se há
    um degrau perto (14.6.2.3, D-4453)."""
    return entrada.secao_efetiva(apoio.s0 - 1e-6 if rotulo.endswith("(esq.)") else apoio.s1 + 1e-6)


def mesa_flexao(entrada: VigaEntrada, s: float, apoio) -> tuple[float, float, float] | None:
    """(abas, hf, maior aba) em m da mesa da seção de flexão em s (VT.1, D-1631): sobre o apoio, a do vizinho de
    maior mesa (`VigaEntrada.mesa_apoio`); no vão, a menor do vão que contém s (o mais perto, se s cai num apoio). None: retangular."""
    if not entrada.mesas:
        return None
    if apoio is not None:
        return entrada.mesa_apoio(apoio)
    v = next((v for v in entrada.vaos if v.s0 - 1e-9 <= s <= v.s1 + 1e-9), None)
    if v is None:
        v = min(entrada.vaos, key=lambda w: min(abs(s - w.s0), abs(s - w.s1)))
    return entrada.mesa_vao(v)


def valor_na_janela(xs, ys, x: float, a: float, b: float, delta: float, menor: bool) -> float:
    """VI.11z12 (D-2336): o mínimo (`menor`) ou o máximo da envoltória (xs, ys) na janela [x − δ/2, x + δ/2] cortada
    no trecho [a, b], como o TQS monta a envoltória de cada um dos 13 pontos do vão (TEV e VGESFS do CAD/Vigas). Nas
    pontas do trecho vale o lado de dentro (no eixo do apoio o cortante salta). δ ≤ 0: o valor no ponto.
    D-2410 (20/12/2026): o TQS só lê três seções da janela, o ponto e as duas pontas (o vão em 24 partes, cada ponto com
    as meias-partes vizinhas); as amostras de dentro da janela não entram (Transição V5 da obra-padrão, PRJ-0003.TEV ×
    FOR0001.RSX, 4 vãos: 52 valores a 0,0005 tf·m; com as amostras de dentro o máximo do vão 3 sobe 2 %)."""
    if not xs:
        return 0.0
    if delta <= 0.0:
        return _interp(xs, ys, x)
    lo, hi = max(a, x - 0.5 * delta), min(b, x + 0.5 * delta)
    if lo <= a + 1e-9:
        lo = a + 1e-6
    if hi >= b - 1e-9:
        hi = b - 1e-6
    if hi < lo:
        lo = hi = x
    vals = [_interp(xs, ys, lo), _interp(xs, ys, min(max(x, lo), hi)), _interp(xs, ys, hi)]
    return min(vals) if menor else max(vals)


def zona_negativa_extremo(entrada: VigaEntrada, env, apoio, pontos: int = 13,
                          h_efetivo: float | None = None, janela: bool = False,
                          h_a_efetivo: float | None = None, m_min=None) -> float | None:
    """VI.11k (D-2305): «a» (m, 14.6.2.2) da mesa do negativo no apoio extremo, como o CAD/Vigas do TQS V26: o vão de
    eixo a eixo dos apoios em `pontos` − 1 partes, a contar do apoio extremo; k = o 1º ponto em que o momento mínimo da
    envoltória já não é negativo; a = 2·k·L/(pontos − 1), o dobro da zona de negativos lida nesses pontos (o balanço
    equivalente). RELGER da obra-padrão (4 plantas, 70 pontas extremas): BCs da ponta = bw + Σ min(b1 do vão, 0,1·a).
    None: apoio não extremo, ou nenhum ponto do vão sem negativo (fica a mesa do vão).
    `h_efetivo` (VI.11z2, D-2323): os pontos lidos ficam entre os eixos efetivos dos apoios, a mín(t/2; 0,3·h) da face
    (14.6.2.4), como os 13 pontos da VGESFS (Transição V3 da obra-padrão no P1: o ponto 2 é −0,034 tf·m no TQS e
    −0,042 no Estructo entre eixos efetivos, +0,198 entre os eixos); o «a» segue com o vão de eixo a eixo (BCs 44).
    `janela` (VI.11z12, D-2336): o momento mínimo de cada ponto é o menor na janela de ±Δ/2 (`valor_na_janela`).
    `h_a_efetivo` (VI.11z36, D-2323): o L do «a» vai do eixo EFETIVO do apoio extremo (a mín(t/2; 0,3·h) da face de
    dentro) ao eixo do outro apoio, como o RELGER do TQS na obra-padrão: V1 no P5 (0,60 ao longo da viga, eixo efetivo
    0,15 antes do eixo) com L 4,85 e não 5,00 (Cobertura k = 3: a 2,425, BCs 39; Piso 2 e Tipo k = 4: a 3,233, BCs 47);
    com o P6 de 2,00 m do outro lado (Transição V3) o L segue até o eixo do P6 (BCs 44). 72 de 72 pontas.
    `m_min` (D-2731): função x → momento mínimo, no lugar da corda entre as estações da envoltória, que fica abaixo da
    parábola e pode contar como negativo um ponto que não é."""
    v = entrada.vao_extremo(apoio)
    if v is None or v.apoio_esq is None or v.apoio_dir is None or not env.x:
        return None
    outro = v.apoio_dir if v.apoio_esq is apoio else v.apoio_esq
    e0, e1 = 0.5 * (apoio.s0 + apoio.s1), 0.5 * (outro.s0 + outro.s1)
    L, n = abs(e1 - e0), pontos - 1
    if L <= TOL or n < 1:
        return None
    sentido = 1.0 if e1 > e0 else -1.0
    p0, p1 = e0, e1

    def _ef(ap, para_dir, a):
        return ap.s1 - a if para_dir else ap.s0 + a
    if h_efetivo is not None:
        p0, p1 = _ef(apoio, sentido > 0, apoio.recuo(h_efetivo)), _ef(outro, sentido < 0, outro.recuo(h_efetivo))
    if h_a_efetivo is not None:
        L = abs(e1 - _ef(apoio, sentido > 0, min(0.5 * apoio.largura, 0.3 * h_a_efetivo)))
    for k in range(1, n + 1):
        s = p0 + k * (p1 - p0) / n
        if k == n:
            s -= sentido * 1e-6                                          # do lado de dentro do vão
        lo, hi = (p0, p1) if p1 > p0 else (p1, p0)
        m = valor_na_janela(env.x, env.m_min, s, lo, hi, abs(p1 - p0) / n, True) if janela \
            else m_min(s) if m_min is not None else _interp(env.x, env.m_min, s)
        if m > 0.0:
            return 2.0 * k * L / n
    return None


# D-2620: b·h²/180 em tf·cm (tensão de 6/180 tf/cm² = 33,3 kgf/cm² na seção retangular), em kN/m² sobre b·h²
TENSAO_MOMENTO_EXTREMO_TQS = yt.TF_CM * CM ** 3 / 180.0


def mesas_pelo_momento_do_extremo(entrada: VigaEntrada, env: Envoltoria, gama_f: float) -> VigaEntrada:
    """VI.11d2s6 (D-2620): a viga com a mesa do vão extremo limitada a 0,1·0,60·ℓ por lado (14.6.2.2, momentos nas duas
    pontas) quando o momento MÁXIMO da envoltória característica no apoio extremo (o menos negativo) passa de b·h²/180,
    como o CAD/Vigas do TQS; ℓ entre os eixos efetivos (D-2315). O modelo monta a mesa antes dos esforços, com 0,75·ℓ.
    O 180 é HIPÓTESE ajustada às listagens (15 × 50 e 20 × 60). Na protendida não atua: o diagrama da passiva não tem negativo.
    Viga de um vão só fica como está: o TQS mantém ℓ nela, mesmo com negativo alto nas duas pontas."""
    if not entrada.mesas or sum(not entrada.e_ponta_curta(v) for v in entrada.vaos) < 2:
        return entrada
    mesas = list(entrada.mesas)
    for v in entrada.vaos:
        for ap in (v.apoio_esq, v.apoio_dir):
            if ap is None or v.apoio_esq is None or v.apoio_dir is None or entrada.vao_extremo(ap) is not v:
                continue
            b, h = entrada.secao_vao(v)
            ini, fim = pontas_de_leitura(v, h)
            s = ini + 1e-6 if ap is v.apoio_esq else fim - 1e-6
            if _interp(env.x, env.m_max, s) / gama_f > -TENSAO_MOMENTO_EXTREMO_TQS * b * h * h:
                continue
            aba = 0.1 * FATOR_A["duas_extremidades"] * (fim - ini)
            mesas = [(m[0], m[1], min(m[2], aba), m[3], min(m[4], aba), *m[5:])
                     if m[1] > v.s0 + 1e-6 and m[0] < v.s1 - 1e-6 else m for m in mesas]
    return entrada if mesas == list(entrada.mesas) else replace(entrada, mesas=tuple(mesas))


def _minima_do_apoio_sem_negativo(entrada: VigaEntrada, par: ParametrosViga, flexao: list, lados: list) -> tuple[list, list]:
    """D-3134: (flexao, lados) com a mínima do negativo desprezível (|Md| < `negativo_desprezivel_apoio_viga`) do apoio
    extremo em pilar trocada por `fracao_vao_apoio_sem_negativo` da área das barras de baixo escolhidas para o vão, quando
    menor. Sem negativo de cálculo ali, o que o TQS dispõe é uma armadura de montagem proporcional à do vão."""
    limite, fracao = par.negativo_desprezivel_apoio_viga, par.fracao_vao_apoio_sem_negativo
    if limite <= 0.0 or fracao <= 0.0 or not entrada.apoios:
        return flexao, lados
    ordem = sorted(dict.fromkeys(entrada.apoios), key=chave_do_apoio)
    reduzida = {}                                                        # nome do apoio: As (cm²)
    for ap in (ordem[0], ordem[-1]):
        v = entrada.vao_extremo(ap)
        do_vao = next((x for x in flexao if v is not None and x.rotulo == f"Vão {v.indice}"), None)
        if ap.tipo == VIGA or do_vao is None or do_vao.md <= 0.0 or not math.isfinite(do_vao.resultado.as_adotada):
            continue
        as_vao = do_vao.resultado.as_adotada
        barras = barras_do_arranjo(as_vao, entrada.secao_vao(v)[0], par) if par.bitolas_d or par.tabela_barras_d else None
        reduzida[ap.nome] = fracao * (barras[0] * pm.area_barra(barras[1]) if barras is not None else as_vao)

    def trocar(x):
        nome = next((n for n in reduzida if x.rotulo == f"Apoio {n}" or x.rotulo.startswith(f"Apoio {n} (")), None)
        if nome is None or not -limite < x.md < 0.0 or x.resultado.as_min <= reduzida[nome]:
            return x
        r = replace(x.resultado, as_min=reduzida[nome], avisos=[AVISO_SEM_NEGATIVO])
        return replace(x, resultado=r, as_min_norma=x.resultado.as_min)

    return [trocar(x) for x in flexao], [trocar(x) for x in lados]


def _apoio_pelos_lados(flexao: list, faces: list) -> list:
    """D-4451: cada apoio com pelo menos a As do lado que pede mais. A seção do meio usa a menor largura e a menor altura
    dos dois lados (D-411): cobre o momento, mas não a mínima (17.3.5.2.1) do lado mais alto, mais largo ou de mesa
    maior. `faces`: (apoio, SecaoFlexao com a seção na face). Onde a mínima manda, só ela sobe; onde é o cálculo da face
    (junto a balanço), o apoio leva o resultado inteiro dela, com Md, As e As′. O apoio sem negativo de cálculo (D-3134) não
    muda."""
    saida = []
    for x, apoio in flexao:
        lados = [y for ap, y in faces if ap is apoio and apoio is not None and math.isfinite(y.resultado.as_adotada)]
        maior = max(lados, key=lambda y: (y.resultado.as_adotada, y.resultado.as_comp), default=None)
        if maior is not None and x.as_min_norma is None and x.md < 0.0 \
                and maior.resultado.as_adotada > x.resultado.as_adotada + 1e-6:
            sec = maior.resultado.sec
            lado = "esquerdo" if maior.rotulo.endswith("(esq.)") else "direito"
            r, manda = maior.resultado, f"lado {lado}, {sec.bw:.0f}/{sec.h:.0f}"
            if r.as_calc > r.as_min + 1e-9 and r.as_comp >= x.resultado.as_comp:
                x = replace(x, s=maior.s, md=maior.md, xd_lim=maior.xd_lim, resultado=r, lado_que_manda=manda, do_meio=x)
            else:
                x = replace(x, resultado=replace(x.resultado, as_min=r.as_adotada), lado_que_manda=manda, do_meio=x)
        saida.append(x)
    return saida


def apoio_do_rotulo(entrada: VigaEntrada, sf: SecaoFlexao):
    """O apoio de «Apoio X» ou «Apoio X (esq.)», o mais perto da seção se dois têm o mesmo nome; None: a seção é do vão."""
    nome = sf.rotulo.removesuffix(" (esq.)").removesuffix(" (dir.)")
    return min((a for a in entrada.apoios if f"Apoio {a.nome}" == nome), key=lambda a: abs(0.5 * (a.s0 + a.s1) - sf.s), default=None)


def apoio_pelas_faces(entrada: VigaEntrada, flexao: list, faces: list) -> list:
    """D-4557: `_apoio_pelos_lados` das seções já prontas, para quem troca a mínima delas (a protendida)."""
    return _apoio_pelos_lados([(x, apoio_do_rotulo(entrada, x)) for x in flexao], [(apoio_do_rotulo(entrada, y), y) for y in faces])


def _secoes_da_compatibilizacao(entrada: VigaEntrada, secoes: list, por_lado: bool) -> list:
    """D-3152: as seções (rótulo, s, Md, apoio, do lado) que faltam na viga de compatibilização: o vão sem positivo e o apoio sem
    negativo de cálculo entram com um momento simbólico, que só pede a mínima. Balanço não tem barra de baixo."""
    feitas = {x[0] for x in secoes}
    novas = [(f"Vão {v.indice}", 0.5 * (v.s0 + v.s1), MD_SIMBOLICO, None, False) for v in _vaos(entrada) if not v.balanco]
    for a in dict.fromkeys(entrada.apoios):
        novas.append((f"Apoio {a.nome}", 0.5 * (a.s0 + a.s1), -MD_SIMBOLICO, a, False))
        if por_lado:
            novas += [(f"Apoio {a.nome} ({lado})", 0.5 * (a.s0 + a.s1), -MD_SIMBOLICO, a, True)
                      for lado, tem in (("dir.", any(v.apoio_esq is a for v in entrada.vaos)),
                                        ("esq.", any(v.apoio_dir is a for v in entrada.vaos))) if tem]
    return [x for x in novas if x[0] not in feitas]


def _barras_do_balanco(entrada: VigaEntrada, lados: list) -> list:
    """D-3153 e D-3375: o lado do vão junto de um balanço fica pelo menos com a As do balanço, porque as barras de cima do balanço entram no
    vão (viga invertida com 7,70 cm² dos dois lados no TQS)."""
    por_rotulo = {x.rotulo: x for x in lados}
    for a in dict.fromkeys(entrada.apoios):
        esq, dir_ = (next((v for v in _vaos(entrada) if p(v) is a), None) for p in (lambda v: v.apoio_dir, lambda v: v.apoio_esq))
        if esq is None or dir_ is None or esq.balanco == dir_.balanco:
            continue
        do_balanco, do_vao = (("esq.", "dir.") if esq.balanco else ("dir.", "esq."))
        b, v = por_rotulo.get(f"Apoio {a.nome} ({do_balanco})"), por_rotulo.get(f"Apoio {a.nome} ({do_vao})")
        if b is not None and v is not None and b.resultado.as_adotada > v.resultado.as_adotada:
            por_rotulo[v.rotulo] = replace(v, resultado=b.resultado)
    return [por_rotulo[x.rotulo] for x in lados]


MD_SIMBOLICO = 1e-3                             # kN·m: D-3152, só para a seção existir; a armadura é a mínima
AVISO_SEM_NEGATIVO = "Apoio extremo sem negativo de cálculo: armadura de montagem proporcional às barras do vão"
AVISO_NEGATIVO_T = "Momento negativo: a mesa fica tracionada"


def ligacao_mesa_alma(r: fx.ResultadoFlexao, aba: float, vsd: float, fywk: float,
                      crit) -> ct.LigacaoMesaAlma | None:
    """18.3.7 (D-1530, VT.1): o plano aba-alma da maior aba (`aba`, cm) da seção T comprimida em cima (no negativo, a de baixo, D-3153), com a
    resultante de compressão do ELU do dimensionamento: Fc = Rc + As′·σs′ e z = Md/Fc (Md = Fc·z no equilíbrio).
    A parcela da aba é a do concreto nela: com o bloco na mesa, Rc·b_aba/bf; com o bloco na alma, Rc,abas·b_aba/(bf −
    bw). Mesma conta da calculadora de viga (`calculadora._ligacao`), sem a hipótese das abas iguais."""
    sec, blk = r.sec, r.bloco
    b_mesa, h_mesa = (sec.bf, sec.hf) if r.positivo else (sec.bi, sec.hi)
    if h_mesa <= 0 or b_mesa <= sec.bw or r.md <= 0 or blk.rc <= 0 or aba <= 0 or vsd <= 0:
        return None
    fc = blk.rc + r.as_comp * r.sigma_s_comp
    fc_aba = blk.r_abas * aba / (b_mesa - sec.bw) if blk.na_alma else blk.rc * aba / b_mesa
    return ct.ligacao_mesa_alma(vsd, r.md, fc, fc_aba, aba, b_mesa, h_mesa, not blk.na_alma, r.conc, fywk, crit)


def ygs_do_vao(env: Envoltoria, v, par: ParametrosViga, bw: float, h: float, a_l: float, n: int) -> list[float]:
    """VI.11d3c9 (D-2454): o yg (cm) de cada uma das `n` faixas iguais do vão `v`, entre as faces dos apoios, com os
    momentos característicos nos 13 pontos do CAD/Vigas do TQS (`yg_tqs`); `a_l` em m. [] com b < 14 cm, fora do que foi
    medido no TQS."""
    if bw * CM < yt.LARGURA_MINIMA - 1e-6:
        return []
    a, b = pontas_de_leitura(v, h if par.cortante_vao_efetivo else None)
    xs = [a + (b - a) * i / 12.0 for i in range(13)]
    k = 1.0 / (yt.GAMA_F * yt.TF_CM)
    ygs = [max(yt.yg(max(0.0, m) * k, bw * CM, h * CM, par.cobrimento * CM)
               for m in (_interp_x(env.x, env.m_max, x), -_interp_x(env.x, env.m_min, x))) for x in xs]
    return yt.yg_nas_faixas(xs, ygs, [v.s0 + (v.s1 - v.s0) * i / n for i in range(n + 1)], a_l)


def _cortante_com_yg(cort: ct.ResultadoCortante, y: float, vsd_faixa: float, h: float, par: ParametrosViga, conc
                     ) -> ct.ResultadoCortante:
    """O cortante do trecho com d = h − `y` (cm): Vsw com o VSd da faixa (`vsd_faixa`), bielas com o do trecho. A
    decalagem e os espaçamentos máximos continuam com o d da flexão, como no RELDTVeT do TQS (D-2454)."""
    novo = ct.dimensionar(cort.bw, h * CM - y, conc, cort.vsd, par.modelo, par.theta, par.alpha, par.fywk, par.crit,
                          vsd_asw=vsd_faixa if vsd_faixa < cort.vsd - 1e-9 else None)
    return replace(novo, da_flexao=cort, s_max=cort.s_max, st_max=cort.st_max)


def _cortante_do_vao_com_yg(cort, env, v, par: ParametrosViga, conc, bw: float, h: float, leituras: list[float]):
    """D-2454: o cortante da faixa (terço do vão entre as faces) que pede mais Asw, cada uma com o seu yg e o seu VSd."""
    ygs = ygs_do_vao(env, v, par, bw, h, cort.a_l / CM, 3)
    if not ygs:
        return cort
    a, b = pontas_de_leitura(v, h if par.cortante_vao_efetivo else None)
    xs = [a + (b - a) * i / (len(leituras) - 1) for i in range(len(leituras))]
    opcoes = []
    for k, y in enumerate(ygs):
        ini, fim = (v.s0 + (v.s1 - v.s0) * j / 3.0 for j in (k, k + 1))
        ini, fim = (a if k == 0 else ini), (b if k == 2 else fim)
        vf = max([_interp(xs, leituras, ini), _interp(xs, leituras, fim)]
                 + [q for x, q in zip(xs, leituras) if ini <= x <= fim])
        opcoes.append(_cortante_com_yg(cort, y, min(vf, cort.vsd), h, par, conc))
    return max(opcoes, key=lambda c: (c.asw_calc, -c.vrd2))


def _faixas_de_estribos(v, env: Envoltoria, par: ParametrosViga, conc, bw: float, h: float, tor, a_l: float = 0.0,
                        com_yg: bool = False) -> tuple:
    """CAL.4 (D-1821): o vão entre as faces em n = mín(`estribo_trechos`, ⌊ℓ/`estribo_trecho_minimo`⌋) trechos iguais;
    cada um com os estribos da maior |Vsd| dentro dele (17.4.2.2 com a cortante da seção); trechos vizinhos com o
    mesmo estribo se juntam. () quando fica um só. A torção é a do vão (a favor da segurança) ou, com
    `torcao_por_trecho` (CAL.5, D-1823), a do maior |T| lido no trecho, desprezada abaixo de `torcao_limite_trd2`."""
    vao = v.s1 - v.s0
    n = min(par.estribo_trechos, int(vao / par.estribo_trecho_minimo + 1e-9)) if par.estribo_trecho_minimo > 0 else 0
    if n <= 1:
        return ()
    d_cm = (h - par.d_linha) * CM
    lidas = None
    if tor is not None and par.torcao_por_trecho:
        if par.torcao_leitura_tqs:                                       # D-2438: com as divisas dos trechos
            lidas = leituras_torcao_tqs(env, v, h, tuple(v.s0 + vao * k / n for k in range(1, n)))
        else:
            lidas = leituras_torcao(env.x, env.t_abs, v.s0, v.s1, par.torcao_pontos_leitura,
                                    par.torcao_faixa_media * h)
    faixas, calc = [], []
    ygs = ygs_do_vao(env, v, par, bw, h, a_l, n) if com_yg else []                          # D-2454
    for k in range(n):
        a, b = v.s0 + vao * k / n, v.s0 + vao * (k + 1) / n
        vsd = max(abs(extremo(env.x, env.v_max, a, b, maior=True)[1]),
                  abs(extremo(env.x, env.v_min, a, b, maior=False)[1]))
        cort = ct.dimensionar(bw * CM, d_cm, conc, vsd, par.modelo, par.theta, par.alpha, par.fywk, par.crit)
        if ygs:
            cort = _cortante_com_yg(cort, ygs[k], vsd, h, par, conc)
        tor_k = tor
        if lidas is not None:
            tsd = tsd_do_trecho(lidas, a, b)
            tor_k = tc.dimensionar(bw * CM, h * CM, conc, tsd * CM, cort.theta, par.c1 * CM, cortante=cort,
                                   fywk=par.fywk, crit=par.crit) if tsd > TOL else None
            if tor_k is not None:
                tor_k = _torcao_a_considerar(tor_k, par, v.indice, [])
        calc.append((a, b, vsd, cort, tor_k))
    phi = None
    if par.estribo_trecho_economia > 0:
        # CAL.5 (D-1824): uma bitola no vão, a maior que algum trecho pede (D-1731), para não alternar ø5 e ø6,3
        phi = max(_estribos(c, t, par, v.indice, []).phi for _a, _b, _v, c, t in calc)
    for a, b, vsd, cort, tor_k in calc:
        est = _estribos(cort, tor_k, par, v.indice, [], phi=phi)
        chave = (est.phi, est.ramos, est.s)
        if faixas and (faixas[-1][3].phi, faixas[-1][3].ramos, faixas[-1][3].s) == chave:
            a0, _b, v0, e0 = faixas[-1]
            faixas[-1] = (a0, b, max(v0, vsd), e0 if v0 >= vsd else est)
        else:
            faixas.append((a, b, vsd, est))
    faixas = _juntar_faixas_parecidas(faixas, par.estribo_trecho_economia)
    return tuple(faixas) if len(faixas) > 1 else ()


def _juntar_faixas_parecidas(faixas: list, economia: int) -> list:
    """CAL.5 (D-1824): com a mesma bitola no vão inteiro (a maior que um trecho pede), dois trechos vizinhos com os
    mesmos ramos viram um só, com o menor espaçamento,
    quando separá-los economiza menos de `economia` estribos (a quantidade de cada trecho é ⌈ℓ/s⌉, como no detalhe):
    um trecho a mais só vale a pena se economiza aço que se veja. 0 desliga."""
    if economia <= 0:
        return faixas
    out = list(faixas)
    mudou = True
    while mudou:
        mudou = False
        for i in range(len(out) - 1):
            (a, b, v0, e0), (_b, c, v1, e1) = out[i], out[i + 1]
            if (e0.phi, e0.ramos) != (e1.phi, e1.ramos):
                continue
            junto = e0 if e0.s <= e1.s else e1
            separados = math.ceil((b - a) * CM / e0.s - 1e-9) + math.ceil((c - b) * CM / e1.s - 1e-9)
            if math.ceil((c - a) * CM / junto.s - 1e-9) - separados < economia:
                out[i:i + 2] = [(a, c, max(v0, v1), junto)]
                mudou = True
                break
    return out


def barras_do_arranjo(as_cm2: float, bw: float, par: ParametrosViga) -> tuple[int, float] | None:
    """D-2311: (n, φ mm) da face com `as_cm2`, entre as `bitolas_d`: n = máx(2, ⌈As/A1⌉) por bitola; a de menor área,
    preferindo as de até `max_barras_d` barras; entre as de área até `folga_d` acima da menor, a de menos barras (como a
    escolha da D-1030 no detalhamento). None sem bitola que caiba na largura. D-2435: com `tabela_barras_d`, a primeira
    da tabela com área ≥ (1 − `tolerancia_barras_d`)·As; acima da última, a maior bitola da tabela e o menor n que cobre
    (D-2629: a escolha de antes trocava de bitola com 0,01 % no momento). D-2436: com `bitola_d`, essa
    bitola e o menor n ≥ 2 com área ≥ (1 − `tolerancia_barras_d`)·As."""
    bw = par.largura_d or bw
    alvo = as_cm2 * (1.0 - par.tolerancia_barras_d) - 1e-9
    if par.bitola_d > 0.0:                    # D-2436: a bitola do apoio, só o número de barras
        return max(2, math.ceil(alvo / pm.area_barra(par.bitola_d))), par.bitola_d
    for n, phi in par.tabela_barras_d:
        if n * pm.area_barra(phi) >= alvo:
            return n, phi
    if par.tabela_barras_d:                   # D-2629: 27 ø25 na V1 da Transição do EST-OP-TRANS-16 (RELDTFNG)
        phi = max(p for _n, p in par.tabela_barras_d)
        return math.ceil(alvo / pm.area_barra(phi)), phi
    escolhas = []
    for phi in sorted(par.bitolas_d):
        a1 = pm.area_barra(phi)
        n = max(2, math.ceil(as_cm2 / a1 - 1e-9))
        try:
            dt.arranjar(n, phi, bw * 100.0, par.cobrimento * 100.0, par.phi_estribo, par.brita_d)
        except dt.ErroDetalhamento:
            continue
        demais = bool(par.max_barras_d) and n > par.max_barras_d
        escolhas.append((demais, round(n * a1, 6), -phi, n))
    if not escolhas:
        return None
    melhor = min(escolhas, key=lambda o: o[:3])
    perto = [o for o in escolhas if o[0] == melhor[0] and o[1] <= melhor[1] * (1.0 + par.folga_d) + 1e-9]
    o = min(perto, key=lambda o: (o[3], o[1]))
    return o[3], -o[2]


def d_linha_do_arranjo(as_cm2: float, bw: float, par: ParametrosViga, superior: bool = False) -> float | None:
    """D-2311: d′ (m) = CG das barras do arranjo (`barras_do_arranjo`) à face tracionada (18.3.2.2: espaçamentos
    horizontal e vertical mínimos, camadas pelo `detalhamento.arranjar`). None: sem arranjo. `superior`: a face de
    cima (momento negativo), onde entra a abertura do vibrador `vibrador_d` (D-2317)."""
    esc = barras_do_arranjo(as_cm2, bw, par)
    if esc is None:
        return None
    n, phi = esc
    bw = par.largura_d or bw
    if par.espacamentos_tqs_d:
        return cg_camadas_tqs(n, phi, bw * 100.0, par.cobrimento * 100.0, par.phi_estribo, par.brita_d,
                              ADICIONAL_SUPERIOR_TQS if superior else 0.0) / 100.0
    vib = par.vibrador_d if superior else 0.0
    if vib <= 0.0 and not par.camada_uma_barra_d:
        arr = dt.arranjar(n, phi, bw * 100.0, par.cobrimento * 100.0, par.phi_estribo, par.brita_d)
        return sum(b.prof for b in arr.barras) / len(arr.barras) / 100.0
    return cg_camadas(n, phi, bw * 100.0, par.cobrimento * 100.0, par.phi_estribo, par.brita_d, vib,
                      par.camada_uma_barra_d) / 100.0


def cg_camadas(n: int, phi: float, bw: float, c: float, phi_t: float, brita: float, vibrador: float,
               uma_barra: bool) -> float:
    """D-2317: profundidade (cm) do CG de n barras φ (mm) em camadas, como o CAD/Vigas do TQS: em cada camada cabem k
    barras com k·φ + (k − 1)·ah,min ≤ largura interna (18.3.2.2), e com o vibrador k·φ + (k − 2)·ah,min + abertura ≤
    largura interna (pelo menos 2, as dos cantos); camadas cheias de cima para baixo, a última com o resto (com
    `uma_barra` falso, nenhuma camada de uma barra só, como `detalhamento.arranjar`); camada i a c + φt + φ/2 +
    i·(φ + av,min) da face."""
    ah, av = dt.espacamentos(phi, brita)
    d = phi / 10.0
    livre = bw - 2.0 * (c + phi_t / 10.0)
    cabem = max(2, int(math.floor((livre + ah) / (d + ah) + 1e-9)))
    if vibrador > 0.0:
        cabem = min(cabem, max(2, int(math.floor((livre - vibrador + 2.0 * ah) / (d + ah) + 1e-9))))
    soma, resto, i = 0.0, n, 0
    while resto:
        k = min(cabem, resto)
        if not uma_barra and resto - k == 1 and k > 2:
            k -= 1
        soma += k * (c + phi_t / 10.0 + d / 2.0 + i * (d + av))
        resto -= k
        i += 1
    return soma / n


# D-2435: tabela de arranjos das barras de flexão do CAD/Vigas do TQS (PRJ-0001.INS da obra-padrão e da geometria
# especial, linhas 21 a 45, 2.ª coluna: n e o índice da bitola, com 8 = ø20 e 9 = ø25 como as barras do RELGER), na ordem
# de área crescente em que o TQS a percorre
TABELA_BARRAS_TQS: tuple[tuple[int, float], ...] = (
    (2, 8.0), (2, 10.0), (3, 10.0), (2, 12.5), (4, 10.0), (3, 12.5), (2, 16.0), (4, 12.5), (3, 16.0), (2, 20.0),
    (4, 16.0), (3, 20.0), (5, 16.0), (4, 20.0), (3, 25.0), (5, 20.0), (4, 25.0), (5, 25.0), (6, 25.0), (7, 25.0),
    (8, 25.0), (9, 25.0), (10, 25.0), (11, 25.0))


# D-2424: espaçamentos do arranjo da altura útil nos critérios do CAD/Vigas do TQS (PRJ-0001.INS da obra-padrão e de
# todos os edifícios de C:\TQS, critérios 82 a 85 do VIGAS.XML: «2.0 0.0 2.0 2.0»): espaçamento horizontal mínimo de
# 2 cm embaixo e em cima, adicional de 0 embaixo e de 2 cm em cima (somado uma vez por camada, para o vibrador)
AH_MINIMO_TQS = 2.0               # cm
ADICIONAL_SUPERIOR_TQS = 2.0      # cm


def barras_por_camada_tqs(phi: float, bw: float, c: float, phi_t: float, adicional: float) -> int:
    """D-2424: barras φ (mm) que cabem numa camada (cm) com os espaçamentos do CAD/Vigas do TQS (ver `cg_camadas_tqs`)."""
    d = phi / 10.0
    ah = max(AH_MINIMO_TQS, d)
    livre = bw - 2.0 * (c + phi_t / 10.0)
    k = 1
    while (k + 1) * d + k * ah + adicional < livre - 1e-9:
        k += 1
    return k


def cg_camadas_tqs(n: int, phi: float, bw: float, c: float, phi_t: float, brita: float, adicional: float) -> float:
    """D-2424: profundidade (cm) do CG de n barras φ (mm) em camadas, como o «CG» do RELGER do TQS V26: ah = máx(2 cm;
    φ) (critério do TQS, sem o 1,2·dmáx da 18.3.2.2); cada camada leva o maior k com k·φ + (k − 1)·ah + `adicional`
    estritamente menor que a largura interna bw − 2·(c + φt) (no limite exato a camada não aceita a barra: Tipo V6 da
    geometria especial, 3 ø20 em 15 cm, 2·2 + 2 + 2 = 8 = largura interna, uma barra por camada, CG 8,5); camadas cheias
    de cima para baixo, a última com o resto (pode ter uma barra); camada i a c + φt + φ/2 + i·(φ + av), av = máx(2 cm;
    φ; 0,5·dmáx) (18.3.2.2)."""
    d = phi / 10.0
    av = max(2.0, d, 0.05 * brita)
    k = barras_por_camada_tqs(phi, bw, c, phi_t, adicional)
    soma, resto, i = 0.0, n, 0
    while resto:
        m = min(k, resto)
        soma += m * (c + phi_t / 10.0 + d / 2.0 + i * (d + av))
        resto -= m
        i += 1
    return soma / n


def _flexao_pelo_arranjo(bw, h, dl, md, par: ParametrosViga, bf, hf, crit, lim):
    """D-2311: a flexão com d′ = CG do arranjo da As adotada, repetida até o d′ parar (como o CAD/Vigas do TQS, «CG»
    do RELGER); sem `bitolas_d`, com o d′ fixo. O d′ fica entre o fixo e meia altura. D-2437: com `cg_minimo_d`, a As
    final do NEGATIVO sai com d′ ≥ cobrimento + máx(φt; 6 mm) + `cg_minimo_d`; as barras do arranjo continuam as escolhidas pelo CG (Tipo V4 no P9
    da obra-padrão: 2 ø16 pela As 4,10 do CG 4,3, como o RELGER, e As 4,13 com d′ = 4,6). D-2495: com
    `cg_minimo_positivo_d`, no POSITIVO o laço já parte desse d′ e não desce dele (RELDTFPS: a 1.ª passada usa 4,6 e só
    repete quando o CG das barras passa disso)."""
    if md > 0.0 and par.cg_minimo_d > 0.0 and par.cg_minimo_positivo_d:
        return _flexao_pelo_arranjo_cg(bw, h, dl, md, par, bf, hf, crit, lim, piso=_d_minimo_do_calculo(h, par))
    direta = _escolha_direta(bw, h, dl, md, par, bf, hf, crit, lim)
    if direta is not None:
        return direta[0]
    r = _flexao_pelo_arranjo_cg(bw, h, dl, md, par, bf, hf, crit, lim)
    if par.cg_minimo_d <= 0.0 or md >= 0.0 or not math.isfinite(r.as_adotada) or r.excede_as_max:
        return r
    piso = _d_minimo_do_calculo(h, par)
    if r.d_linha / 100.0 >= piso - 1e-9:                # d′ do resultado em cm
        return r
    try:
        return fx.dimensionar_md(bw, h, piso, par.fck, md, par.fyk, bf=bf, hf=hf, crit=crit, xd_lim=lim, inf=par.mesa_inf,
                                 d_linha_comp=_d_comprimida(dl, piso, par))
    except (ValueError, ArithmeticError):
        return r


def _d_minimo_do_calculo(h: float, par: ParametrosViga) -> float:
    """D-2437: d′ mínimo (m) do cálculo = c + máx(φt; 6 mm) + `cg_minimo_d`, até meia altura."""
    return min(par.cobrimento + max(par.phi_estribo, ESTRIBO_MINIMO_CG_TQS) / 1000.0 + par.cg_minimo_d, 0.5 * h)


def _d_comprimida(dl: float, d_tracionada: float, par: ParametrosViga) -> float:
    """D-2443: d′ (m) da armadura comprimida da armadura dupla (17.2.4.1): o d′ fixo da face oposta com
    `comprimida_fixa_d`, senão o mesmo d′ das tracionadas (antes). RELDTFPS do TQS V25 (EST-OP-TRANS-16, Tipo 1, V6
    15 × 50, Mk 21,69 tf·m, CG 14,9): As 23,16 e Asl 15,24; com o d′ fixo de 5 cm na comprimida, 23,10 e 15,16."""
    if not par.comprimida_fixa_d:
        return d_tracionada
    return _d_comprimida_da_bitola(par.phi_comprimida_d, par) if par.phi_comprimida_d > 0.0 else dl


def _d_comprimida_da_bitola(phi: float, par: ParametrosViga) -> float:
    """D-2607: d′ (m) da comprimida = c + máx(φt; 6 mm) + φ/2."""
    return par.cobrimento + (max(par.phi_estribo, ESTRIBO_MINIMO_CG_TQS) + phi / 2.0) / 1000.0


def _escolha_direta(bw, h, dl, md, par: ParametrosViga, bf, hf, crit, lim):
    """VI.11c3d (D-2490): no NEGATIVO, com a tabela do TQS (D-2435) e os espaçamentos do TQS (D-2424), as barras são as
    da primeira linha da tabela (ou, com `bitola_d`, o menor n ≥ 2 dessa bitola) cuja área cobre (1 − tolerância) da As.
    VI.11d2r (D-2563): a As de cada passada usa o CG do arranjo da passada anterior, d′ = máx(CG; d′ fixo; piso da
    D-2437), a linha só avança na tabela e a As final é a do CG da linha que fica (RELDTFNG do TQS: Piso 2 V9 do
    EST-OP-TRANS-16, 3 ø20 com CG 8,5 pede 10,59 → 4 ø20, embora 5 ø16 cobrisse com o CG dele, 7,2). A D-2490 comparava
    cada linha com o CG dela mesma; as duas só diferem perto do limite x/d, onde a As cresce depressa com o CG.
    (resultado, (n, φ)) ou None fora do caso (o laço de antes)."""
    if not (par.escolha_direta_d and par.tabela_barras_d and par.espacamentos_tqs_d and par.bitolas_d) or md >= 0.0:
        return None
    piso = dl
    if par.cg_minimo_d > 0.0:
        piso = max(piso, par.cobrimento + max(par.phi_estribo, ESTRIBO_MINIMO_CG_TQS) / 1000.0 + par.cg_minimo_d)
    piso = min(piso, 0.5 * h)
    try:
        base = fx.dimensionar_md(bw, h, piso, par.fck, md, par.fyk, bf=bf, hf=hf, crit=crit, xd_lim=lim, inf=par.mesa_inf,
                                 d_linha_comp=_d_comprimida(dl, piso, par))
    except (ValueError, ArithmeticError):
        return None
    if not math.isfinite(base.as_adotada) or base.excede_as_max:
        return None
    fator = 1.0 - par.tolerancia_barras_d
    if par.bitola_d > 0.0:
        a1 = pm.area_barra(par.bitola_d)
        n0 = max(2, math.ceil(fator * base.as_adotada / a1 - 1e-9))
        linhas = [(n, par.bitola_d) for n in range(n0, n0 + 12)]
    else:
        linhas = list(par.tabela_barras_d)

    def primeira_que_cobre(as_cm2):
        return next((k for k, (n, phi) in enumerate(linhas)
                     if n * pm.area_barra(phi) >= fator * as_cm2 - 1e-9), None)
    # D-2563: cada passada escolhe com a As do CG do arranjo da passada ANTERIOR (a primeira, com o piso) e só avança na
    # tabela; para quando a linha não muda ou recuaria
    atual, r = -1, base
    while True:
        k = primeira_que_cobre(r.as_adotada)
        if k is None:
            return None
        if k <= atual:
            return r, linhas[atual]
        atual = k
        n, phi = linhas[k]
        cg = cg_camadas_tqs(n, phi, (par.largura_d or bw) * 100.0, par.cobrimento * 100.0, par.phi_estribo, par.brita_d,
                            ADICIONAL_SUPERIOR_TQS) / 100.0
        d_l = min(max(cg, piso), 0.5 * h)
        try:
            r = fx.dimensionar_md(bw, h, d_l, par.fck, md, par.fyk, bf=bf, hf=hf, crit=crit, xd_lim=lim, inf=par.mesa_inf,
                                  d_linha_comp=_d_comprimida(dl, d_l, par))
        except (ValueError, ArithmeticError):
            return None
        if not math.isfinite(r.as_adotada) or r.excede_as_max:
            return None


# D-2607 (VI.11d3c18): constantes da conta das pontas do vão no RELDTFPS do TQS. As 22 primeiras passadas lidas (15 × 50, c = 3,
# estribos ø5, ø6,3 e ø8) saem na segunda casa com d′ = 4,75 cm = c + 0,5 + 1,25 e x = 0,448·d; o «ycg» das barras é o
# mesmo com ø5, ø6,3 e ø8 (estribo de 6 mm); a tolerância das barras fica entre 2,99 e 3,05 % (13 edifícios); com mais
# de 6 camadas o TQS desiste do CG e a conta para
D_INICIAL_CONTA_VAO_TQS = 0.0175                # m, além do cobrimento
XD_LIMITE_CONTA_VAO_TQS = 0.448
TOLERANCIA_CONTA_VAO_TQS = 0.03
CAMADAS_CONTA_VAO_TQS = 6
PHI_COMPRIMIDA_TQS = 10.0                       # mm


def comprimida_na_conta_do_vao(bw, h, dl, md, par: ParametrosViga, bf, hf, crit, lim) -> float | None:
    """D-2569 (VI.11d2s6): a As′ (cm²) do negativo de armadura dupla na conta que o TQS refaz para a armadura de baixo
    do vão (RELDTFPS, «ESQUERDA/DIREITA DO VÃO»), à parte da do negativo (RELDTFNG, `_escolha_direta`). Cada passada
    escolhe na tabela a primeira linha que cobre a As e a seguinte usa o CG dela; para quando o CG não aumenta, e vale a
    As′ da última conta feita (o maior CG). Sem a bitola única do apoio (D-2436): só o lado do vão.
    D-2607 (VI.11d3c18): d′ inicial, limite x/d, tolerância e estribo do CG próprios desta conta (constantes acima), a
    comprimida em c + máx(φt; 6 mm) + 5 mm, sem parar nos 4 % de Ac da 17.3.5.2.4 (o TQS segue) e parando quando as
    barras passam de 6 camadas ou da tabela. Não entra na As do dimensionamento. None fora do caso
    (sem a escolha direta da D-2490, positivo ou seção sem solução)."""
    if not (par.escolha_direta_d and par.tabela_barras_d and par.espacamentos_tqs_d and par.bitolas_d) or md >= 0.0:
        return None
    d_l = min(max(dl, par.cobrimento + D_INICIAL_CONTA_VAO_TQS), 0.5 * h)
    xd = XD_LIMITE_CONTA_VAO_TQS if lim is None else min(lim, XD_LIMITE_CONTA_VAO_TQS)
    while True:
        try:
            r = fx.dimensionar_md(bw, h, d_l, par.fck, md, par.fyk, bf=bf, hf=hf, crit=crit, xd_lim=xd, inf=par.mesa_inf,
                                  d_linha_comp=_d_comprimida_da_bitola(PHI_COMPRIMIDA_TQS, par))
        except (ValueError, ArithmeticError):
            return None
        if not math.isfinite(r.as_adotada):
            return None
        alvo = (1.0 - TOLERANCIA_CONTA_VAO_TQS) * r.as_adotada - 1e-9
        linha = next(((n, phi) for n, phi in par.tabela_barras_d if n * pm.area_barra(phi) >= alvo), None)
        if linha is None:
            return r.as_comp
        larg = (par.largura_d or bw) * 100.0
        cabem = barras_por_camada_tqs(linha[1], larg, par.cobrimento * 100.0, par.phi_estribo, ADICIONAL_SUPERIOR_TQS)
        if math.ceil(linha[0] / cabem) > CAMADAS_CONTA_VAO_TQS:
            return r.as_comp
        cg = cg_camadas_tqs(*linha, larg, par.cobrimento * 100.0, par.phi_estribo, par.brita_d, ADICIONAL_SUPERIOR_TQS)
        cg = min((cg + (ESTRIBO_MINIMO_CG_TQS - par.phi_estribo) / 10.0) / 100.0, 0.5 * h)
        if cg <= d_l + 1e-9:
            return r.as_comp
        d_l = cg


def _flexao_pelo_arranjo_cg(bw, h, dl, md, par: ParametrosViga, bf, hf, crit, lim, piso: float = 0.0):
    """D-2311: o laço do d′ pelo CG do arranjo (ver `_flexao_pelo_arranjo`); com `piso`, o d′ (m) parte
    dele e não desce dele (D-2495)."""
    d_min = max(dl, piso) if par.bitolas_d else dl
    r = fx.dimensionar_md(bw, h, d_min, par.fck, md, par.fyk, bf=bf, hf=hf, crit=crit, xd_lim=lim, inf=par.mesa_inf,
                          d_linha_comp=_d_comprimida(dl, d_min, par))
    if not par.bitolas_d:
        return r
    base, atual = r, d_min
    vistos = {round(d_min, 6)}
    for _ in range(8):
        if not math.isfinite(r.as_adotada) or r.excede_as_max:
            return base                       # seção que não passa: fica a do d′ fixo (a mensagem é a mesma)
        novo = d_linha_do_arranjo(r.as_adotada, bw, par, superior=md < 0.0)
        if novo is None:
            return r
        novo = min(max(novo, d_min), 0.5 * h)
        if abs(novo - atual) < 1e-5:
            return r
        repete = round(novo, 6) in vistos
        vistos.add(round(novo, 6))
        atual = novo
        try:
            r = fx.dimensionar_md(bw, h, atual, par.fck, md, par.fyk, bf=bf, hf=hf, crit=crit, xd_lim=lim, inf=par.mesa_inf,
                                  d_linha_comp=_d_comprimida(dl, atual, par))
        except (ValueError, ArithmeticError):
            return base
        if repete and par.tabela_barras_d:
            return r                          # D-2435: ciclo entre dois arranjos: fica o que voltou (como o TQS)
    return r


ESTRIBO_MINIMO_CG_TQS = 6.0                     # mm: D-2437, o estribo ø5 entra como 6 mm no d′ mínimo

FATOR_KGF_TQS = pm6118.FATOR_KGF_TQS            # D-2429: 10 kgf/cm² = 0,980665 MPa (g = 9,80665 m/s²)


def materiais_do_calculo(par: ParametrosViga) -> ParametrosViga:
    """D-2429 (VI.11c2u, RELGER do TQS V25 da EST-OP-GEOMETRIA): o TQS lê «fck=300.kgF/cm2» e o CA-50 como 5000
    kgf/cm²; em MPa, fck = 300 × 0,0980665 = 29,42 e fyk = fywk = 5000 × 0,0980665 = 490,3 (−1,93 %). O VRd2 do RELGER
    sai 1,8 % abaixo do da NBR 6118:2023 (17.4.2.2) com fck = 30 e a mesma altura útil; com 29,42 bate. Valores redondos
    em MPa (classe C30, CA-50) passam pela conversão; os outros ficam como estão (`normas.materiais_6118`, D-2430)."""
    return replace(par, fck=pm6118.fck_kgf_tqs(par.fck), fyk=pm6118.fyk_kgf_tqs(par.fyk),
                   fywk=pm6118.fyk_kgf_tqs(par.fywk), materiais_kgf_tqs=False)


def dimensionar_viga(entrada: VigaEntrada, esforco: EsforcoViga, par: ParametrosViga) -> ResultadoViga:
    """Seções de cálculo, cortante, torção, estribos e envoltória decalada da viga (V.5)."""
    _validar(entrada, esforco, par)
    par_nominal = par
    if par.materiais_kgf_tqs:
        par = materiais_do_calculo(par)
    esf = redistribuir_esforco(esforco, entrada, par.delta)
    env = esf.envoltoria(ELU)

    def momento_minimo(x: float) -> float:
        return min(d.momento(x) for d in esf.do_tipo(ELU))
    crit, peca = par.crit, entrada.peca
    if peca is not None:                     # PRE.6d (D-2923)
        crit = replace(crit, peca=SecaoBruta(peca.w_inf * CM ** 3, peca.w_sup * CM ** 3, peca.area * CM ** 2,
                                             fx.concreto(par.fck, crit).fctk_sup))
    if par.extremo_em_viga_no_eixo:
        entrada = com_extremos_no_eixo(entrada)
    if crit.mesa_extremo_pelo_momento:
        entrada = mesas_pelo_momento_do_extremo(entrada, env, crit.gama_f)
    conc = fx.concreto(par.fck, crit)
    if par_nominal.fck != par.fck:            # D-2434: o αv2 com o fck nominal da classe (TQS), o fcd convertido
        conc = replace(conc, fck_alpha_v2=par_nominal.fck)
    dl = par.d_linha
    avisos: list[str] = list(entrada.avisos)
    dupla = aviso_dupla_reducao(esforco, par.delta)
    if dupla:
        avisos.append(dupla)

    # VI.11y (D-2320): os estribos primeiro, porque a altura útil da flexão (D-2311) usa a bitola do estribo do vão;
    # os avisos do cortante seguem depois dos da flexão
    avisos_flexao, avisos = avisos, []
    cortes, a_l = [], {}
    for v in _vaos(entrada):
        _, vmax = extremo(env.x, env.v_max, v.s0, v.s1, maior=True)
        _, vmin = extremo(env.x, env.v_min, v.s0, v.s1, maior=False)
        bw, h = entrada.secao_vao(v)                                     # D-411: seção do vão
        bw = entrada.alma(bw)
        if par.torcao_leitura_tqs:                                       # VI.11c3b (D-2438): como o TQS
            tsd = max(t for _x, t in leituras_torcao_tqs(env, v, h))
        else:
            tsd = tsd_do_vao(env.x, env.t_abs, v.s0, v.s1, par.torcao_pontos_leitura,  # D-1281
                             par.torcao_faixa_media * h)                                 # D-1282
        vsd = max(abs(vmax), abs(vmin))
        if par.cortante_pontos_leitura >= 2:                             # VI.11l (D-2306): como o TQS
            leituras = leituras_vsd(env, v, par.cortante_pontos_leitura, h if par.cortante_vao_efetivo else None,
                                    _apoios_internos(entrada, v) if par.cortante_eixo_apoio_tqs and not v.balanco
                                    else (False, False))                 # VI.11c3i (D-2496)
            vsd = max(leituras)
        d_cm = (h - dl) * CM
        cort = ct.dimensionar(bw * CM, d_cm, conc, vsd, par.modelo, par.theta, par.alpha, par.fywk, crit)
        com_yg = (par.cortante_yg_tqs and par.cortante_pontos_leitura >= 2 and not v.balanco and not par.dobradas
                  and len(entrada.subtrechos(v)) <= 1 and len(leituras) >= 2)   # vão sem 2 seções lidas: d da flexão
        if com_yg:                                                       # VI.11d3c9 (D-2454): d = h − yg da faixa
            cort = _cortante_do_vao_com_yg(cort, env, v, par, conc, bw, h, leituras)
        tor = None
        if tsd > TOL:
            tor = _torcao_a_considerar(tc.dimensionar(bw * CM, h * CM, conc, tsd * CM, cort.theta, par.c1 * CM,
                                                      cortante=cort, fywk=par.fywk, crit=crit),
                                       par, v.indice, avisos)
            if tor is not None:
                avisos += [f"Vão {v.indice}: {a}" for a in tor.avisos]
        dob, planos, cort_est = None, (), cort
        if par.dobradas:
            dob, cort_est, planos, av = _dobradas(v, cort, env, par)
            avisos += [f"Vão {v.indice}: {a}" for a in av]
        tipo_local, inversao = entrada.acao_local or (al.NENHUMA, 0.0)
        md_desn = md_desnivel_no_vao(entrada, v.s0, v.s1)                      # FR.4c2 (D-1167)
        local = desn = None
        if tipo_local != al.NENHUMA or md_desn > TOL:
            est, local, desn = estribos_com_acao_local(cort_est, tor, par, v.indice, avisos, tipo_local, inversao,
                                                       bw, md_desn, entrada.desnivel_laje_minima)
        else:
            est = _estribos(cort_est, tor, par, v.indice, avisos)
        a_l[v.indice] = cort.a_l / CM
        subs = []
        trechos = entrada.subtrechos(v)
        if len(trechos) > 1 and not par.dobradas:
            # cada trecho com a seção dele e a cortante do vão (a favor da segurança); o VRd2 e a flexão do vão
            # continuam pela menor seção (D-411)
            for s0, s1, bs, hs in trechos:
                ba = entrada.alma(bs)
                cs = ct.dimensionar(ba * CM, (hs - dl) * CM, conc, vsd, par.modelo, par.theta, par.alpha, par.fywk,
                                    crit)
                ts = None
                if tor is not None:                     # D-1229: a torção desprezada no vão fica fora dos trechos
                    ts = tc.dimensionar(ba * CM, hs * CM, conc, tsd * CM, cs.theta, par.c1 * CM, cortante=cs,
                                        fywk=par.fywk, crit=crit)
                # o subtrecho usa o m_d do vão inteiro, como a cortante (a favor da segurança)
                es = (estribos_com_acao_local(cs, ts, par, v.indice, avisos, tipo_local, inversao, ba, md_desn,
                                              entrada.desnivel_laje_minima)[0] if local or desn
                      else _estribos(cs, ts, par, v.indice, avisos))
                subs.append((s0, s1, bs, hs, es))
        faixas = ()
        if par.estribo_trechos > 1 and not subs and dob is None and local is None and desn is None:
            faixas = _faixas_de_estribos(v, env, par, conc, bw, h, tor, cort.a_l / CM, com_yg)
        cortes.append(TrechoCortante(v.indice, vsd, tsd, cort.a_l / CM, cort, tor, est, dob, planos, tuple(subs),
                                     local, desn, faixas))
        avisos += [f"Vão {v.indice}: {a}" for a in cort.avisos]
    avisos_cortante, avisos = avisos, avisos_flexao
    phi_t_vao = {}
    esmagados = {c.vao for c in cortes if not c.cortante.bielas_ok}      # D-4450
    if par.estribo_do_vao_d:
        phi_t_vao = {c.vao: _phi_estribo_do_trecho(c) for c in cortes}
        if par.s_minimo_estribo_d > par.s_minimo_estribo + 1e-9:
            # D-2321: a bitola com o espaçamento mínimo do TQS (só para a altura útil; o desenho segue o do detalhamento)
            par_t = replace(par, s_minimo_estribo=par.s_minimo_estribo_d)
            for c in cortes:
                if c.dobradas is None and c.acao_local is None and c.desnivel is None:
                    phi_t_vao[c.vao] = max(phi_t_vao[c.vao], _estribos(c.cortante, c.torcao, par_t, c.vao, []).phi)

    xd_lim = xd_redistribuicao(par.delta, par.fck) if par.delta < 1.0 - 1e-12 else None
    flexao, lados = [], []
    if par.compatibilizacao:                                            # D-3152: nenhum apoio com menos que a mínima
        par = replace(par, negativo_desprezivel_apoio_viga=0.0, fracao_vao_apoio_sem_negativo=0.0)
    secoes = secoes_flexao(entrada, env, par.negativo_desprezivel_apoio_viga)
    if par.positivo_pontos_leitura >= 2:                                # VI.11c3e (D-2492): como o RELGER do TQS
        vaos_p = {f"Vão {v.indice}": v for v in _vaos(entrada)}
        novas = []
        for rotulo, s, m, apoio in secoes:
            v = vaos_p.get(rotulo) if apoio is None else None
            if v is not None and not v.balanco:
                hv = secao_flexao(entrada, s, None)[1] if par.cortante_vao_efetivo else None
                s, m = positivo_nos_pontos(env, v, par.positivo_pontos_leitura, hv)
                if m <= TOL:
                    continue
            novas.append((rotulo, s, m, apoio))
        secoes = novas
    if par.negativo_desprezivel_apoio_viga > 0.0 and entrada.apoios:
        ordem = sorted(dict.fromkeys(entrada.apoios), key=chave_do_apoio)
        extremos = {id(ordem[0]), id(ordem[-1])}
        secoes = [x for x in secoes if not (x[3] is not None and id(x[3]) in extremos and x[3].tipo == VIGA
                                            and abs(x[2]) < par.negativo_desprezivel_apoio_viga)]
    if par.negativo_por_lado:
        por_lado = negativos_por_lado(entrada, env, par.negativo_ponto_l12)
        novas = []
        for rotulo, s, md, apoio in secoes:
            ls = por_lado.get(apoio.nome) if apoio is not None else None
            if apoio is None or rotulo != f"Apoio {apoio.nome}" or not ls:
                # sem lado com negativo no eixo efetivo: fica o maior entre as faces (a favor)
                novas.append((rotulo, s, md, apoio, False))
                continue
            rot_m, s_m, md_m = min(ls, key=lambda x: x[2])
            if _junto_a_balanco(entrada, apoio):                          # D-3153: o apoio segue o maior entre as faces
                s_m, md_m = s, md
            novas.append((rotulo, s_m, md_m, apoio, False))
            novas += [(r, sl, ml, apoio, True) for r, sl, ml in ls]
        secoes = novas
    else:
        secoes = [(*x, False) for x in secoes]
    if par.compatibilizacao:
        secoes += _secoes_da_compatibilizacao(entrada, secoes, par.negativo_por_lado)
    def _preparar(rotulo, s, apoio, do_lado, vizinho=None, na_face=False):
        lim = xd_lim if apoio is not None and xd_lim is not None and redistribuivel(entrada, apoio) else None
        bw, h = secao_flexao(entrada, s, apoio)                          # D-411: seção do trecho
        mesa = mesa_flexao(entrada, s, apoio)                            # VT.1 (D-1631): seção T
        v_lado = vizinho or (_vao_do_lado(entrada, apoio, rotulo) if do_lado else None)
        if v_lado is not None:
            # VI.11t (D-2314): cada lado com a seção e a T do próprio vão, como o RELGER do TQS (BCs e Asmn,sup da
            # ponta do vão; Cobertura da obra-padrão, V1 no P2: lado do vão 1 BCs = 51 e As = 2,24 cm², lado do vão 2
            # BCs = 44 e As = 2,02); o apoio segue com o maior lado
            bw, h = secao_na_face(entrada, apoio, rotulo) if na_face else entrada.secao_vao(v_lado)
            mesa = entrada.mesa_vao(v_lado) if entrada.mesas else None
        # D-3152: na de compatibilização não há zona negativa de cálculo; a mínima do apoio usa a mesa do vão (BCs do RELGER)
        if mesa is not None and apoio is not None and crit.mesa_apoio_extremo_tqs and not par.compatibilizacao:
            a_neg = zona_negativa_extremo(entrada, env, apoio,           # VI.11k (D-2305): como o CAD/Vigas do TQS
                                          h_efetivo=h if crit.mesa_extremo_eixo_efetivo else None,  # D-2323
                                          janela=par.envoltoria_janela,                    # D-2336
                                          h_a_efetivo=h if crit.mesa_extremo_a_eixo_efetivo else None,
                                          m_min=momento_minimo)                            # D-2731
            if a_neg is not None:
                mesa = entrada.mesa_apoio_extremo(apoio, a_neg) or mesa
        if mesa is not None and not 0.0 < mesa[1] < h:
            mesa = None
        # D-3153: a mesa de baixo do vão da seção, comprimida no negativo; nos dois sinais, entra no W0 da mínima
        inf = entrada.mesa_inf_vao(v_lado or entrada.vao_em(s)) if entrada.mesas_inf else None
        if inf is not None and inf[1] + (mesa[1] if mesa is not None else 0.0) >= h:
            inf = None
        bw = entrada.alma(bw)
        bf, hf = (bw + mesa[0], mesa[1]) if mesa is not None else (None, None)
        par_d = par if inf is None else replace(par, mesa_inf=(bw + inf[0], inf[1]))
        if phi_t_vao:                                                    # VI.11y (D-2320)
            phi_t = _phi_estribo_da_secao(entrada, s, v_lado, phi_t_vao, apoio)
            if do_lado and not na_face and v_lado is not None and v_lado.indice in esmagados:
                phi_t = PHI_ESTRIBO_BIELA_ESGOTADA_TQS
            if phi_t is not None and abs(phi_t - par.phi_estribo) > 1e-9:
                par_d = replace(par_d, phi_estribo=phi_t)
        return bw, h, bf, hf, mesa, par_d, lim

    def _da_peca(par_d, md, mesa):
        """PRE.6d (D-2923): a largura das barras na face tracionada e, no positivo com mesa do local, o concreto dela."""
        if peca is None:
            return par_d
        largura = 0.0 if peca.bw is None else entrada.largura_das_barras(math.inf, md > 0.0)
        fck = par_d.fck
        if md > 0.0 and mesa is not None and peca.fck_topo:
            fck = min(fck, pm6118.fck_kgf_tqs(peca.fck_topo) if par_nominal.materiais_kgf_tqs else peca.fck_topo)
        return replace(par_d, largura_d=largura, fck=fck)

    # VI.11c2z (D-2436): a bitola do apoio com vão dos dois lados, a maior das escolhas de cada lado
    bitola_apoio: dict[int, float] = {}
    if par.bitola_unica_apoio_d and par.tabela_barras_d and par.bitolas_d:
        lados_apoio: dict[int, list] = {}
        for rotulo, s, md, apoio, do_lado in secoes:
            if do_lado and md < 0.0 and apoio is not None:
                lados_apoio.setdefault(id(apoio), []).append((rotulo, s, md, apoio))
        for chave, xs in lados_apoio.items():
            if len(xs) < 2:
                continue
            phis = []
            for rotulo, s, md, apoio in xs:
                bw, h, bf, hf, mesa, par_d, lim = _preparar(rotulo, s, apoio, True)
                par_d = _da_peca(par_d, md, mesa)
                direta = _escolha_direta(bw, h, dl, md, par_d, bf, hf, crit, lim)          # D-2490
                if direta is not None:
                    esc = direta[1]
                else:
                    r = _flexao_pelo_arranjo(bw, h, dl, md, par_d, bf, hf, crit, lim)
                    esc = (barras_do_arranjo(r.as_adotada, bw, par_d)
                           if math.isfinite(r.as_adotada) and not r.excede_as_max else None)
                if esc is not None:
                    phis.append(esc[1])
            if len(phis) == len(xs):
                bitola_apoio[chave] = max(phis)

    def _calcular(rotulo, s, md, apoio, do_lado, vizinho=None, na_face=False):
        bw, h, bf, hf, mesa, par_d, lim = _preparar(rotulo, s, apoio, do_lado, vizinho, na_face)
        par_d = _da_peca(par_d, md, mesa)
        if md < 0.0 and apoio is not None and id(apoio) in bitola_apoio:
            par_d = replace(par_d, bitola_d=bitola_apoio[id(apoio)])
        return vizinho, bw, h, bf, hf, mesa, par_d, lim, _flexao_pelo_arranjo(bw, h, dl, md, par_d, bf, hf, crit, lim)

    def _na_face(rotulo, s, md, apoio):
        """D-4453: a flexão com a seção que resiste na face. Se o degrau ao lado deixa tão pouco concreto comum que nem há conta, a
        face fica com a seção do vão e um aviso; a cobertura reprova o degrau (`armacao.sem_barra`)."""
        try:
            return _calcular(rotulo, s, md, apoio, True, na_face=True)[-1]
        except fx.ErroEntrada:
            h = secao_na_face(entrada, apoio, rotulo)[1]
            if h >= entrada.menor_altura - 1e-6:
                raise
            avisos.append(f"{rotulo}: com o degrau ao lado, só {_virg(h * CM)} cm de concreto comum resistem na face, menos que a flexão "
                          "exige (14.6.2.3). Afaste o degrau do apoio ou aumente a altura.")
            return _calcular(rotulo, s, md, apoio, True)[-1]

    apoios_flexao, faces = [], []                                       # D-4451
    for rotulo, s, md, apoio, do_lado in secoes:
        # D-3153: na viga invertida, o apoio é calculado com a seção de cada vão vizinho, e fica a maior As
        vizinhos = [v for v in _vaos(entrada) if v.apoio_esq is apoio or v.apoio_dir is apoio] \
            if entrada.mesas_inf and md < 0.0 and apoio is not None and not do_lado else []
        v_sec, bw, h, bf, hf, mesa, par_d, lim, r = max((_calcular(rotulo, s, md, apoio, do_lado, v) for v in vizinhos or [None]),
                                                 key=lambda x: x[-1].as_adotada + x[-1].as_comp)
        lig = None
        comprimida = mesa
        if md < 0:                                                       # D-3153: no negativo, a de baixo
            comprimida = entrada.mesa_inf_vao(v_sec or entrada.vao_em(s)) if r.sec.abas_inf > 0 else None
        if comprimida is not None and not do_lado:                                  # 18.3.7 (D-1530): a maior cortante do vão
            v = v_sec or next((v for v in entrada.vaos if v.s0 - 1e-9 <= s <= v.s1 + 1e-9), None) or min(
                entrada.vaos, key=lambda w: min(abs(s - w.s0), abs(s - w.s1)))
            vsd = max(abs(extremo(env.x, env.v_max, v.s0, v.s1, maior=True)[1]),
                      abs(extremo(env.x, env.v_min, v.s0, v.s1, maior=False)[1]))
            lig = ligacao_mesa_alma(r, comprimida[2] * CM, vsd, par.fywk, crit)
            if lig is not None and not lig.ok:
                avisos.append(f"{rotulo}: ligação mesa-alma com τsd = {_virg(lig.tau_sd * 10)} MPa maior que τRd2 = "
                              f"{_virg(lig.tau_rd2 * 10)} MPa no plano aba-alma (18.3.7): aumente a espessura da laje "
                              "ou a seção.")
            elif lig is not None and not lig.usa_minima:
                avisos.append(f"{rotulo}: ligação mesa-alma pede {_virg(lig.asf * CM)} cm²/m de armadura "
                              f"transversal na mesa, acima da mínima de {_virg(lig.asf_min * CM)} cm²/m (18.3.7); a "
                              "armadura da laje no plano de ligação conta, se ancorada.")
        do_vao = (comprimida_na_conta_do_vao(bw, h, dl, md, par_d, bf, hf, crit, lim)              # D-2569
                  if apoio is not None and md < 0.0 else None)
        sec = SecaoFlexao(rotulo, s, md, lim, r, lig, do_vao)
        if do_lado:
            lados.append(sec)
            v = _vao_do_lado(entrada, apoio, rotulo)
            if v is not None:
                # D-4451: na face, a largura e a altura dali (podem mudar no meio do vão), a mesa do vão (D-2314, como o TQS) e o estribo adotado (sem o de 25 mm da D-4450)
                outra = max(abs(a - b) for a, b in zip(secao_na_face(entrada, apoio, rotulo), entrada.secao_vao(v))) > 1e-6
                if outra or v.indice in esmagados:
                    sec = SecaoFlexao(rotulo, s, md, lim, _na_face(rotulo, s, md, apoio))
                faces.append((apoio, sec))
            continue
        flexao.append(sec)
        apoios_flexao.append(apoio)
        avisos += [f"{rotulo}: {a}" for a in r.avisos if not a.startswith(AVISO_NEGATIVO_T)]

    if not par.negativo_por_lado:                    # D-4451: a leitura por lado desligada não dispensa a conta nas faces
        por_nome = negativos_por_lado(entrada, env, par.negativo_ponto_l12)
        lim_ = {x.rotulo: x.xd_lim for x in flexao}
        for apoio in dict.fromkeys(a for a in apoios_flexao if a is not None):
            for rotulo, s, md in por_nome.get(apoio.nome, ()):
                if _vao_do_lado(entrada, apoio, rotulo) is not None:
                    faces.append((apoio, SecaoFlexao(rotulo, s, md, lim_.get(f"Apoio {apoio.nome}"),
                                                     _na_face(rotulo, s, md, apoio))))
    flexao, lados = _minima_do_apoio_sem_negativo(entrada, par, flexao, lados)
    _f, novas = _minima_do_apoio_sem_negativo(entrada, par, flexao, [y for _ap, y in faces])
    faces = [(ap, y) for (ap, _y), y in zip(faces, novas)]
    flexao = _apoio_pelos_lados(list(zip(flexao, apoios_flexao)), faces)
    for x in flexao:                                 # D-3134: o aviso da mínima dá lugar ao da armadura de montagem
        if x.as_min_norma is not None:
            avisos = [a for a in avisos if not a.startswith(f"{x.rotulo}: As calculada")] + [f"{x.rotulo}: {AVISO_SEM_NEGATIVO}."]
        if x.lado_que_manda:                         # D-4451: a mínima citada era a da seção do meio, que não manda mais
            avisos = [a for a in avisos if not a.startswith(f"{x.rotulo}: As calculada")]
            if x.resultado.avisos != x.do_meio.resultado.avisos:         # o cálculo da face manda: os avisos são os dela
                do_meio = {f"{x.rotulo}: {a}" for a in x.do_meio.resultado.avisos}
                avisos = [a for a in avisos if a not in do_meio] + [f"{x.rotulo}: {a}" for a in x.resultado.avisos
                                                                     if not a.startswith(AVISO_NEGATIVO_T)]
    avisos += avisos_cortante
    lados = _barras_do_balanco(entrada, lados)

    dec = envoltoria_decalada(env, entrada, a_l)
    res = ResultadoViga(entrada, par_nominal, env, dec, tuple(flexao), tuple(cortes), tuple(avisos), flexao_lados=tuple(lados),
                        flexao_faces=tuple(y for _ap, y in faces))
    if not entrada.furos:
        return res
    verif = fur.armar(res, fur.verificar(res))
    return replace(res, furos=verif, avisos=res.avisos + fur.avisos_dos_furos(verif))

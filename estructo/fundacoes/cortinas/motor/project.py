"""Modelo de dados do MuroCalc — contrato JSON v1 (padrão de sapcalc/project.py do SapataCalc).

Unidades internas: kN, m, kPa; fck/fyk em MPa; ângulos em graus; Ø das barras em mm.

Projeto = alinhamento em planta (polilinha de vértices, aberta ou fechada) + lista de trechos,
um por segmento (n-1 trechos se aberta, n se fechada; o trecho i liga o vértice i ao i+1, e o
último de uma polilinha fechada liga o vértice n-1 ao 0). O comprimento do trecho NÃO é entrada:
vem do segmento (`comprimento_trecho`).

Convenções da seção transversal de cada trecho (CLAUDE.md / agente de cálculo):
- eixo x horizontal apontando para o aterro, y vertical para cima, origem na aresta inferior da
  base do lado externo (face sem aterro);
- `wall_height` (h_muro) = altura total, da face inferior da base ao topo do fuste;
- `base_height` (h) = espessura da base; `B` = largura da base;
- `a` = distância de x = 0 à face externa do fuste no nível da base (comprimento da ponta);
- L-INT: base voltada para o aterro (talão sob o solo), a + t_base < B (talão > 0);
- L-EXT (divisa): base voltada para o lado contrário ao aterro, sem talão: a + t_base = B;
- `h_soil`, `water_level` e `h_front` medidos a partir da face inferior da base;
- `fill_side` = lado do aterro em planta, à esquerda ou à direita de quem percorre o segmento
  do vértice i para o i+1;
- `base_level` = cota absoluta da face inferior da base do trecho (m);
- `soil.layers` (item 4.2, opcional) = camadas do aterro do topo para baixo
  {thickness, gamma, gamma_sat, phi, c}, espessuras medidas na face do fuste a partir de h_solo
  (interfaces horizontais), soma = h_solo; na CORTINA, sem a regra da soma: as interfaces contam do topo
  do terreno contido e a última camada vai até o pé (D-86, D-162); lista vazia = solo homogêneo (D-29). Com camadas, o
  empuxo usa as camadas; γ, φ', c' e γsat do bloco `soil` continuam obrigatórios (solo
  homogêneo de referência; o peso do solo sobre o talão com camadas é do item 4.3).

Solo de FUNDAÇÃO (item 4.4c; bloco `foundation_soil` do trecho, separado de `soil`, que é o
aterro arrimado): `mode` = 'sigma_adm' (padrão; verifica σmáx <= `soil.sigma_adm`, sem FS — D-06)
ou 'parameters' (capacidade de carga por c', φ', γ com FS = criteria.fs_bearing). Parâmetros:
`gamma`, `gamma_sat` (opcional; exigido no cálculo se houver NA de cálculo), `phi`, `c` do solo
sob a base e `gamma_front`, `phi_front` do solo à frente (None = os do solo de fundação). Arquivos
antigos sem o bloco: modo 'sigma_adm' (D-33). `soil.sigma_adm` é obrigatório em fundação direta
no modo 'sigma_adm' e opcional (None = não informada) no modo 'parameters' (item 4.10b).

Fundação em estacas (tipologias L-INT-EST / L-EXT-EST da especificação) é a tipologia L-INT ou
L-EXT com `foundation.type = 'piles'`. Desde o item 8.34a (decisão do engenheiro de 2026-10-28,
D-148) a geometria transversal é padronizada: folga de 0,10 m entre a face da estaca e a face do
bloco (frente e tardoz), eixos em x_front = Ø/2 + 0,10 e x_back = B − (Ø/2 + 0,10), e = B − Ø − 0,20.
A base do muro e o bloco são a MESMA peça: há um só B (`section.B`), editado na página Muro ou na
página Fundação (direto, ou pela distância entre eixos e — `piles.informar` = 'B' | 'e' guarda qual
medida o usuário informa; a outra é derivada). `piles.x_front`/`x_back` são DERIVADOS: `validate`
os reescreve a partir de Ø e B (arquivos anteriores: B gravado mantido, regra aplicada sem aviso —
os projetos anteriores eram testes, decisão do engenheiro de 2026-10-28 02:39Z).

Cortina de estacas moldadas in loco em balanço (Fase 8, item 8.1; ESPECIFICACAO, "Cortina de
estacas moldadas in loco"; D-64): tipologia de trecho `CORTINA`, ao lado de L-INT/L-EXT. Todo
trecho tem o bloco `cortina` (`new_cortina`) e `criteria['cortina']` (`new_criteria_cortina`);
o bloco só é validado a fundo quando typology == 'CORTINA' (`_validate_cortina`). Num trecho
CORTINA: `fill_side` = lado do solo contido (o outro é a escavação); `base_level` = cota do FUNDO
da escavação; topo do terreno contido = base_level + cortina.H; as posições verticais do bloco
(arrasamento, NA dos dois lados, fim da vedação) são COTAS absolutas no mesmo referencial de
`base_level` (D-83). Os blocos do muro (seção, solo, materiais...) continuam no trecho e são
validados como antes; o cálculo de muro em L recusa o trecho CORTINA (`exigir_muro`).

`validate` falha com ValueError (mensagem em português) e devolve uma CÓPIA normalizada: blocos
opcionais ausentes de arquivos antigos (critérios, drenagem, armadura, dente, NA, ...) recebem os
padrões abaixo. Dados físicos obrigatórios (geometria, solo, materiais) nunca são inventados.
"""
import copy
import json
import math
import pathlib
import re
import unicodedata

from estructo.fundacoes.cortinas.motor.referencia_planta import validar as validar_referencia
from estructo.fundacoes.cortinas.motor.validacao_planta import validar_cruzamentos

SCHEMA_VERSION = 1
FORMAT = 'MuroCalc'

TYPOLOGIES = ('L-INT', 'L-EXT', 'CORTINA')
# tipologias do muro em L: as da página Muro (o cálculo do muro recusa o trecho CORTINA —
# `exigir_muro`; `analise()` despacha a cortina para murocalc.cortina.verificacao, item 8.19). Desde o
# item 8.20 a tabela de trechos da Planta oferece TYPOLOGIES (com CORTINA)
TYPOLOGIES_MURO = ('L-INT', 'L-EXT')
FILL_SIDES = ('left', 'right')
METHODS = ('Rankine', 'Coulomb')
FOUNDATION_TYPES = ('direct', 'piles')
PILE_LENGTH_DEFAULT = 4.0      # m, valor inicial do comprimento da estaca (hipótese; D-56)
# item 8.34a (decisão do engenheiro de 2026-10-28, D-148): Ø padrão das estacas do binário e altura
# inicial do bloco (base) ao trocar a fundação para estacas
PILE_DIAMETER_DEFAULT = 0.30   # m
PILE_CAP_HEIGHT_DEFAULT = 0.40  # m (base_height com fundação em estacas)
PILE_INFORMAR = ('B', 'e')     # medida informada na tela Fundação: largura da base B ou distância e
# campos opcionais do bloco piles (item 6.3a): ausentes em arquivos antigos = None
PILE_OPTIONAL = ('spacing_front', 'spacing_back', 'compression', 'tension', 'horizontal')
EXPOSURE_CLASSES = ('I', 'II', 'III', 'IV')
# NBR 7480: diâmetros nominais comerciais de barras e fios (mm)
BITOLAS = (5., 6.3, 8., 10., 12.5, 16., 20., 25., 32., 40.)
# NBR 7480: categorias CA-25, CA-50, CA-60 (fyk em MPa)
FYK_VALUES = (250., 500., 600.)
# NBR 6118:2026, Tabela 7.1: classe mínima de concreto armado por classe de agressividade (MPa)
FCK_MIN = {'I': 20., 'II': 25., 'III': 30., 'IV': 40.}
# NBR 6118:2026, Tabela 7.2 (Δc = 10 mm): cobrimento nominal mínimo (m)
#   viga/pilar (face livre do fuste):             I 25, II 30, III 40, IV 50 mm
#   elementos estruturais em contato com o solo:  I 30, II 30, III 40, IV 50 mm
COVER_MIN_FREE = {'I': .025, 'II': .030, 'III': .040, 'IV': .050}
COVER_MIN_SOIL = {'I': .030, 'II': .030, 'III': .040, 'IV': .050}
REINFORCEMENT_POSITIONS = ('stem_soil', 'stem_free', 'base_top', 'base_bottom', 'distribution')
TOL = 1e-9
MIN_SEGMENT_LENGTH = 1e-6   # m; abaixo disso o segmento é considerado nulo
# limite padrão do aviso de canto agudo na planta (graus; D-21, editável em Critérios) e a
# faixa aceita: 0 desliga o aviso, 90° avisa todo canto agudo (acima de 90° o canto é obtuso)
ACUTE_ANGLE_MIN = 30.
ACUTE_ANGLE_RANGE = (0., 90.)


# ----------------------------------------------------------------------------- padrões
def new_criteria():
    """Critérios de cálculo. FS mínimos da NBR 11682:2009 (estabilidade de encostas — estruturas de
    contenção): tombamento 2,0; deslizamento 1,5; capacidade de carga da fundação 3,0. O número da
    tabela/seção da norma não foi conferido no texto original: ver docs/DUVIDAS.md (D-07).
    fs_bearing só se aplica à capacidade de carga calculada por parâmetros do solo; com σadm não
    há FS adicional (D-06, decisão final no item 4.4).
    e/B máximo = 1/6 (resultante no núcleo central, base inteiramente comprimida) — hipótese
    conservadora, ver docs/DUVIDAS.md (D-02).
    Combinações dos esforços (item 4.5, murocalc/esforcos.py, D-34): coeficientes de ponderação
    do ELU normal da NBR 6118:2026, Tab. 11.1 (NBR 8681:2003): permanentes — peso próprio, peso do
    solo e empuxo de terra (ação permanente direta, NBR 6118:2026, 11.3.2) — γg = 1,4
    desfavorável / 1,0 favorável; EMPUXO DE TERRA com campo próprio `gamma_earth` = 1,4
    desfavorável / `gamma_earth_fav` = 1,0 (NBR 6118:2026, Tab. 11.1, ações permanentes agrupadas
    — decisão do engenheiro em 2026-10-22, D-34; o campo continua editável em Critérios, ex. 1,5
    da NBR 8681:2003 para empuxos considerados separadamente). Arquivos antigos SEM o campo
    recebem 1,4 (via `_merge` em `_normalize_segment`); arquivos que já gravaram um valor (ex.
    1,5, padrão até a v0.5.0) mantêm o valor gravado — escolha salva não é sobrescrita.
    Variável (sobrecarga q e o seu
    empuxo) γq = 1,4 (favorável: 0); água (empuxo
    hidrostático e subpressão no NA de cálculo) γ = 1,4 / 1,0 (hipótese conservadora, D-34).
    Fatores de redução da sobrecarga para o ELS (NBR 6118:2026, Tab. 11.2):
    ψ1 = 0,7 (combinação frequente, ELS-W) e ψ2 = 0,6 (quase permanente) — valores de
    "bibliotecas, arquivos, oficinas e garagens", os maiores da tabela para cargas acidentais de
    edifícios (conservador para a sobrecarga do terrapleno — D-34).
    Planta (item 2.5, D-21 — decisão do engenheiro em 2026-10-22): `acute_angle_min` = limite
    (graus) do AVISO de canto agudo na planta, padrão 30° (emenda em meia-esquadria de
    1/sen(15°) = 3,9 vezes a espessura). Não é limite normativo e não entra no cálculo; faixa
    aceita 0° <= θ <= 90° (0 desliga o aviso; 90° avisa todo canto agudo no sentido geométrico).
    Arquivos antigos sem o campo recebem 30° (via `_merge` em `_normalize_segment`)."""
    return dict(method='Rankine', fs_overturning=2.0, fs_sliding=1.5, fs_bearing=3.0,
                e_max_ratio=1 / 6, gamma_g=1.4, gamma_g_fav=1.0, gamma_earth=1.4,
                gamma_earth_fav=1.0, gamma_q=1.4, gamma_water=1.4,
                gamma_water_fav=1.0, psi1=0.7, psi2=0.6, acute_angle_min=ACUTE_ANGLE_MIN,
                # item 8.74 (D-206, decisão do engenheiro de 2026-11-04): c' no empuxo ativo do muro em L por padrão, com a
                # pressão mínima de fluido equivalente k_min·z (kPa/m; 0 = sem) nas camadas com c' > 0 e água na fenda
                # só nas camadas não drenadas (φ' = 0) — as regras da cortina (D-144, D-163)
                coesao_ativo_muro=True, mefp_muro=5.0,
                cortina=new_criteria_cortina())


# ----------------------------------------------------------------------------- cortina (Fase 8)
CORTINA_TIPOS = ('ESPACADA', 'JUSTAPOSTA', 'SECANTE')
# processo executivo (NBR 6122:2022): define os limites de fck/γc/cobrimento do item 8.13 (D-71) e,
# desde o item 8.33 (P3; D-145), a linha da Tabela 4 completa (`cortina.processo.PROCESSO_TIPO`). As
# três chaves e os rótulos anteriores ao 8.33 ficam como estavam (arquivos salvos); as novas usam os
# nomes da Tabela 4
PROCESSOS_CORTINA = {'escavada_sem_fluido': 'Escavada mecânica sem fluido estabilizante',
                     'estacao_fluido': 'Escavada com fluido estabilizante (estacão)',
                     'helice_continua': 'Hélice contínua monitorada',
                     'helice_deslocamento': 'Hélice de deslocamento',
                     'trado_segmentado': 'Trado segmentado',
                     'strauss': 'Strauss',
                     'franki': 'Franki',
                     'tubulao_nao_encamisado': 'Tubulão não encamisado',
                     'raiz': 'Raiz',
                     'microestaca': 'Microestaca',
                     'trado_vazado_segmentado': 'Estaca trado vazado segmentado'}
# item 8.33 (P3; D-145): limite de introdução da armadura da nota a da Tab. 4 da NBR 6122:2022 (hélice
# e escavada com fluido) — comprimento armado necessário acima dele dá AVISO (não reprova). Padrão
# sugerido pela especificação MELHORIAS_CORTINAS (12 m); prática, a confirmar com o executor
COMPRIMENTO_INTRODUCAO_PADRAO = 12.0
FICHA_MODOS = ('calculada', 'imposta')
VEDACAO_TIPOS = ('nenhuma', 'concreto_projetado')
METODOS_FICHA = ('maior', 'completo', 'blum')            # D-65
SEGURANCA_FICHA = ('Fp', 'gamma_ficha', 'EC7_DA1_C2')    # D-66; item 8.41b (D-164)
SEGURANCA_EC7 = 'EC7_DA1_C2'
EC7_C2_GAMMA_M = 1.25                                     # EN 1997-1:2004, Tab. A.4 (M2): tg φ' e c'
EC7_C2_GAMMA_Q = 1.3                                      # EN 1997-1:2004, Tab. A.3 (A2): ação variável desfavorável
DELTA_PASSIVO = ('rankine', 'coulomb_phi3')               # D-79
# ganho tridimensional do passivo diante das estacas ESPACADAS (item 8.10a; D-68, D-89): largura
# efetiva de Weißenbach limitada a s (decisão do engenheiro, 2026-10-27) ou nenhum (passivo em D)
PASSIVO_3D = ('weissenbach', 'nenhum')
# item 8.32 (P1 da especificação MELHORIAS_CORTINAS; D-144): profundidade máxima da água nas fendas
# de tração do ativo — 'ate_zc' toda a zona de tração (comportamento até o 8.31), 'ate_H' até o fundo
# de CÁLCULO H + ΔH (padrão; leitura da linha T1-B da especificação), 'valor' até
# `z_fenda_max_valor` (m, do topo do terreno contido), 'sem_agua' sem água na fenda
Z_FENDA_MAX = ('ate_zc', 'ate_H', 'valor', 'sem_agua')
# item 8.41d (decisão do engenheiro, D-163): em quais camadas a fenda recebe água: só nas não drenadas (φ' = 0; padrão) ou em todas
AGUA_FENDA_CAMADAS = ('nao_drenadas', 'todas')
# bloco salvo antes do 8.32 (sem a chave) recebe o padrão atual 'ate_H' via `_merge`, sem aviso: os
# projetos anteriores eram testes (decisão do engenheiro, 2026-10-28; D-151, revê a migração da D-144)
# item 8.32 (D-143 q.3; D-144): modos da pressão mínima de fluido equivalente — True (ligada: camadas
# com c' > 0, como até o 8.31), False (desligada), 'se_coesivo' (padrão; leitura literal da decisão
# "ligada só com c' > 0": camadas com c' > 0, com ou sem c' no empuxo ativo — mesmo efeito de True)
MEFP_SIGMA = 'sigma_020'   # D-172: mínimo 0,20·σz, σz efetivo sem a sobrecarga, nas camadas com c' > 0 (EAB; como o GEO5)
MEFP_MODOS = (True, False, 'se_coesivo', MEFP_SIGMA)
# item 8.34 (P4 da especificação MELHORIAS_CORTINAS; D-146): origem de Mk/Vk da estaca — 'A' máx(equilíbrio
# com Fp; passivo pleno) (até o 8.33), 'B' passivo pleno pelo equilíbrio-limite (padrão, decisão do
# engenheiro, D-143 q.4; regra revista no 8.40b, D-158, decidida em 2026-11-01), 'C' ações × γf e passivo pleno (EC7 DA1-C1). A ficha sai sempre do
# equilíbrio com Fp. Bloco salvo antes do 8.34 (sem a chave) recebe o padrão atual 'B' via `_merge`,
# sem aviso (decisão do engenheiro, 2026-10-28; D-151, revê a migração da D-146)
ORIGEM_MK_VK = ('A', 'B', 'C')
ORIGEM_MK_VK_ANTERIOR = 'A'    # padrão até o 8.33: só para o rótulo "padrão anterior" da memória
# item 8.35 (P5 da especificação MELHORIAS_CORTINAS; D-147): mola de Winkler em camada com φ' > 0 e
# c' > 0 — 'phi' (padrão novo: nh de Terzaghi por φ', a coesão não muda a mola) ou 'argila_mole' (nh =
# 271 kN/m³, a regra até o 8.34, D-99 hip. 4, só por escolha em Critérios). Bloco salvo antes do 8.35
# (sem a chave) recebe o padrão 'phi' via `_merge`, sem aviso — decisão do engenheiro (2026-10-28
# 02:39Z): "apenas passe a usar nh por φ'. Os projetos anteriores foram apenas testes" (D-147, D-151)
MOLA_COESIVO = ('phi', 'argila_mole')
# item 8.37b (D-153, revisão 1 — decidido pelo engenheiro em 2026-10-28): molas do
# solo nas fases COM apoios: 'patamar' (padrão: elastoplásticas, reação limitada pelo passivo menos a
# pressão inicial do lado escavado — conservador) ou 'lineares' (sem limite, como o software MOOV)
MOLAS_APOIOS = ('patamar', 'lineares')
# item 8.35 (D-143 q.6; D-147): nh e kh de Winkler informados por camada / solo homogêneo (kN/m³,
# opcionais — ausentes ou None = correlação) e a escolha explícita de argila mole
MOLA_CHAVES = ('nh', 'kh', 'argila_mole', 'E', 'nu')      # nu: ν do K0 do repouso (item 8.75b, D-207)
# item 8.37a (P2 da especificação MELHORIAS_CORTINAS — situações de projeto; D-143 q.5, D-153): lista
# `fases` do bloco cortina (opcional; ausente ou [] = UMA fase "balanço" que reproduz a análise atual,
# `FASE_PADRAO`). Cada fase: nome, final (bool; a última é final se nenhuma for marcada),
# cota_escavacao (PROFUNDIDADE da escavação da fase a partir do topo do terreno contido, m, 0 < · <= H;
# None = H), apoios [{cota (profundidade, m, 0 <= · <= escavação da fase), tipo, rigidez (kN/m/m;
# None = rígido, só laje), pre_carga (kN/m, só tirante)}], tipo_empuxo, criterio_coesao (None = o
# `coesao_ativo` dos Critérios), fracao_coesao (0–1), gamma_f (None = o γf dos Critérios) e
# verificar_ELS. Padrões das fases NOVAS (P2.5; c' revisto no 8.76, D-208: construção None = o padrão global
# `coesao_fases_construcao`, inteiro; final None = o `coesao_ativo` dos Critérios), γf 1,3 (combinação de
# construção — NBR 6118:2026, Tab. 11.1; NBR 8681:2003), ELS-W só aviso e não calculado por padrão;
# final: γf não informado (= o dos Critérios, padrão 1,4 — nunca rebaixado), ELS-W obrigatório;
# a fase final tem de ir até H
TIPOS_EMPUXO_FASE = ('ativo', 'repouso', 'intermediario')
CRITERIOS_COESAO_FASE = ('integral', 'fracao', 'zero')
TIPOS_APOIO = ('laje', 'estronca', 'tirante')
CARATER_TIRANTE = ('provisoria', 'permanente')   # NBR 5629:2018, B.2.3: até dois anos, provisório
FIXACAO_TIRANTE = ('rosca', 'clavetes')          # NBR 5629:2018, B.2.7
FASES_MAX = 20
APOIOS_MAX = 20
FRACAO_COESAO_CONSTRUCAO = 0.5        # P2.4 (opção desde o 8.76, D-208)
COESAO_FASES_CONSTRUCAO = ('integral', 'fracao', 'zero')   # item 8.76b: padrão global das fases de construção
FASES_COESAO_876 = True               # False = os padrões de antes do 8.76 (fixture dos testes)
GAMMA_F_CONSTRUCAO, GAMMA_F_FINAL = 1.3, 1.4      # P2.5 (NBR 6118:2026, Tab. 11.1; NBR 8681:2003)
FASE_PADRAO = dict(nome='balanço', final=True, cota_escavacao=None, apoios=[], tipo_empuxo='ativo',
                   criterio_coesao=None, fracao_coesao=None, gamma_f=None, verificar_ELS=True)
CORTINA_N_BARRAS_MIN = 6       # seção circular: >= 6 barras (NBR 6118:2026, 18.4.2.2; D-72)
CORTINA_PHI_LONG_MIN = 10.     # mm, Ø longitudinal >= 10 mm (NBR 6118:2026, 18.4.2.1; D-72)
CORTINA_PHI_ESPIRAL_MIN = 5.   # mm, Ø do estribo/espiral >= 5 mm e >= Ø/4 (NBR 6118:2026, 18.4.3)
# nota da Tab. 7.2 da NBR 6118:2026: c_nom >= 45 mm no trecho de pilares em contato com o solo
# junto aos elementos de fundação — estaca de cortina = peça em contato com o solo (D-84)
CORTINA_COVER_MIN_NOTA = .045
# m, cobrimento padrão da estaca moldada in loco: 45 mm desde o 8.37e (decisão do engenheiro em
# 2026-10-29, D-155; = o mínimo da nota da Tab. 7.2); 75 mm até o 8.37d (D-71). Com CAA de mínimo
# maior (IV: 50 mm), ao virar CORTINA o bloco de fábrica sobe ao mínimo (`cobrimento_min_estaca`)
CORTINA_COVER_PADRAO = .045
CORTINA_COVER_PADRAO_ANTERIOR = .075


def cobrimento_viga(segment):
    """Cobrimento da viga de coroamento (m): campo próprio desde o item 8.46 (D-165, revê a D-98)."""
    v = segment['cortina']['viga']
    return v['cobrimento'] if v.get('cobrimento') is not None else segment['materials']['cover_soil']


def cobrimento_min_estaca(caa):
    """Cobrimento mínimo da estaca da cortina (m): máx(Tab. 7.2 "em contato com o solo" da CAA;
    45 mm da nota da Tab. 7.2) — NBR 6118:2026 (D-84)."""
    return max(COVER_MIN_SOIL[caa], CORTINA_COVER_MIN_NOTA)

VIGA_FOLGA_PADRAO = .20        # m, b da viga de coroamento = D + 0,20 (D-78, prático)
VIGA_FOLGA_AVISO = .10         # m, aviso só com b < D + 0,10 (decisão do Eng. Rodrigo, 13/11/2026)

# ----------------------------------------------------------------------------- padrões da cortina (8.20a, 8.25a)
# PADRÕES QUE ATENDEM (item 8.20a; recomendação do coordenador, o engenheiro ainda não respondeu —
# docs/DUVIDAS.md D-111). Concentrados AQUI para reverter fácil: cada linha traz o valor antigo
# (padrões da D-78 / item 8.1); para voltar, troque pelos antigos e desligue
# CORTINA_PREDIM_AO_TROCAR. Conferidos à mão em tests/test_cortina_padroes.py (C30, CA-50, CAA II,
# cobrimento da viga 50 mm — materiais do exemplo).
VIGA_H_PADRAO = .75            # m (8.25a, decisão do engenheiro 2026-10-27, D-129; 0,65 no 8.20a;
#                                0,60 na D-78). Ancoragem reta Ø16 (D-98 hip. 3): ℓ_disp = h − c − Øt
#                                − Ø_sup ≥ ℓb = 0,534 m pedia h ≥ 0,608; o arranque de 40·Ø da N2 no
#                                padrão FundaCalc (D-124) = 65 cm com Ø16 pede ℓ_disp ≥ 0,65 →
#                                h ≥ 0,65 + 0,05 + 0,008 + 0,016 = 0,724 → 0,75 (ℓ_disp = 0,676 m)
VIGA_LONG_PADRAO = dict(n=5, diameter=16.)     # por face (8.25a; 4 Ø16 até o 8.20a): As,mín
#                                (17.3.5.2.1, Tab. 17.3, C30: 0,150 %) = 0,0015·0,80·0,75 = 9,00 cm²
#                                > 4 Ø16 = 8,04; 5 Ø16 = 10,05 cm² (livre (0,80 − 2·0,05 − 2·0,008 −
#                                5·0,016)/4 = 15,1 cm ≥ 2 cm)
VIGA_RAMOS = (2, 4)                    # item 8.46 (D-165): 2 ramos, ou 4 = dois estribos fechados iguais, sobrepostos
COBRIMENTO_VIGA_PADRAO = .05           # m; item 8.46 (D-165, revê a D-98): campo próprio da viga (D-03, contato com o solo)
VIGA_ESTRIBO_PADRAO = dict(diameter=8., spacing=.10, ramos=4)   # (antes 3 e 2 ramos): st ≤ d
#                                (18.3.3.2) com b 0,80 — 2 ramos dão 0,692 m > d (D-98 hip. 7); com
#                                h 0,75: d = 0,75 − 0,05 − 0,008 − 0,008 = 0,684 < 0,692, logo 4 ramos
#                                (st = 0,231 ≤ 0,684); Asw/s = 4·0,503/0,10 = 20,11 ≥ 9,27 cm²/m;
#                                s 10 ≤ mín(0,6d = 41,0; 30) cm
VIGA_PELE_PADRAO = dict(n=4, diameter=12.5)    # por face, só com h > 0,60 m (17.3.5.2.3; 3 Ø12,5 no
#                                8.20a, nenhuma antes): mín(0,10 %·0,80·0,75 = 6,00; 5 cm²/m·0,75 =
#                                3,75) = 3,75 cm² > 3 Ø12,5 = 3,68 → 4 Ø12,5 = 4,91 cm²; vão entre
#                                camadas (0,75 − 2·(0,05 + 0,008 + 0,008))/(4 + 1) = 0,1236 ≤ 0,20 m
VIGA_PELE_DISPENSADA = dict(n=0, diameter=10.)                  # h ≤ 0,60 m (e padrão antigo)
# item 8.94 (D-224): contribuição da viga de coroamento. L None = comprimento do trecho; vínculo biapoiada | engastada;
# fator de fissuração do EI da viga; lateral_auto True = pele das faces laterais dimensionada para a flexão horizontal
VIGA_ALIVIO_PADRAO = dict(ativo=False, L=None, vinculo='biapoiada', fator=.5, lateral_auto=True)
VIGA_ALIVIO_VINCULOS = ('biapoiada', 'engastada')
CORTINA_ESPIRAL_PADRAO = dict(diameter=10., passo=.175)  # (antes Ø6,3 c/15): mínimo 17.4.1.1.1 em
#                                D 0,60 = 6,95 cm²/m; Ø10 c/17,5 → Asw,ef/s = 6,99 (D-93 hip. 4)
CORTINA_TELA_PADRAO = dict(diameter=8., spacing=.15)     # (antes Ø6,3 c/15): As,mín da tela centrada
#                                em h 0,10 = 2,70 cm²/m ≤ 3,35 (D-96 hip. 6)
CORTINA_PREDIM_AO_TROCAR = True  # (antes não existia): trecho que vira CORTINA com o bloco de
#                                fábrica recebe D, s, armadura, espiral, viga e tela do 8.18
# bloco de fábrica ANTERIOR ao 8.20a (só as chaves que mudaram; o resto = new_cortina()): arquivos
# salvos antes com o bloco nunca editado também contam como "de fábrica" (cortina_de_fabrica)
CORTINA_PADROES_ANTIGOS = dict(viga_h=.60, long=dict(n=4, diameter=16.),
                               estribo=dict(diameter=8., spacing=.10, ramos=2),
                               pele=dict(n=0, diameter=10.), espiral=dict(diameter=6.3, passo=.15),
                               tela=dict(diameter=6.3, spacing=.15))
# bloco de fábrica do item 8.20a (h 0,65, 4 Ø16 por face, pele 3 Ø12,5; o resto = new_cortina()), hoje só
# dado de teste, sem reconhecimento de arquivo (D-165); para reverter o 8.25a, volte VIGA_H_PADRAO, VIGA_LONG_PADRAO e VIGA_PELE_PADRAO a estes valores (D-129)
CORTINA_PADROES_820A = dict(viga_h=.65, long=dict(n=4, diameter=16.),
                            estribo=dict(diameter=8., spacing=.10, ramos=3), pele=dict(n=3, diameter=12.5),
                            espiral=dict(CORTINA_ESPIRAL_PADRAO), tela=dict(CORTINA_TELA_PADRAO))


# ----------------------------------------------------------------------------- padrões dos critérios da cortina (8.29)
# Decisão do engenheiro (Rodrigo, 2026-10-27, D-138), depois da comparação com o GEO5/EC7 (no
# exemplo, os padrões anteriores davam ficha 7,41 m e Md 209 kN·m; o equivalente GEO5/EC7 DA3,
# cerca de 5,66 m e 163 kN·m). Fp 1,5, MEFP desligada e sobreescavação: alinhados ao EC7/GEO5;
# método completo e vão 0,3·D: decisão do engenheiro; EI 0,7: proposta do coordenador aceita pelo
# engenheiro. Os anteriores (mais severos) ficam
# em CRITERIOS_CORTINA_PADROES_ANTIGOS para reverter e para a regra "conservadora" da memória
# (`memoria_cortina`: só é conservadora a frase com valor igual ou mais severo que o anterior).
# Arquivos que gravaram criteria['cortina'] mantêm os valores gravados (`_merge` não sobrescreve).
CRITERIOS_CORTINA_PADROES_ANTIGOS = dict(
    metodo_ficha='maior',          # maior ficha entre completo e Blum (D-65)
    Fp=2.0,                        # limite superior da faixa 1,5–2,0 (CIRIA 104; D-66)
    mefp=True,                     # pressão mínima de fluido equivalente (CIRIA C580; D-76)
    vao_livre_sem_vedacao=0.0,     # nenhum vão aceito sem vedação (D-69)
    EI_fator=0.4)                  # 0,4·Ec·Ic, vigas da NBR 6118:2026, 15.7.3 (D-77)
# rótulos dos padrões revistos no 8.29 (memória): só Fp e MEFP têm apoio direto no GEO5/EC7
# (coeficiente de redução do passivo 0,67 ≈ 1/1,5; pressão mínima como opção do usuário); o método
# completo e o vão 0,3·D são decisão do engenheiro; o EI 0,7 é proposta do coordenador aceita pelo
# engenheiro, sem fonte GEO5 (D-138)
# item 8.32 (D-144): a MEFP passou a 'se_coesivo' literal (decisão do engenheiro, D-143 q.3) — deixou de ser
# o padrão "alinhado ao EC7/GEO5" do 8.29; `z_fenda_max` 'ate_H' também é decisão do engenheiro (P1)
CRITERIOS_CORTINA_ALINHADOS_EC7 = ('Fp',)
ROTULOS_PADRAO_CORTINA = {'metodo_ficha': 'padrão; decisão do engenheiro',
                          'mefp': 'padrão; decisão do engenheiro',
                          'z_fenda_max': 'padrão; decisão do engenheiro',
                          'agua_fenda_camadas': 'padrão; decisão do engenheiro',
                          'origem_Mk_Vk': 'padrão; decisão do engenheiro',
                          'mola_coesivo': 'padrão; decisão do engenheiro',
                          'deslocamento_nao_governa': 'padrão; decisão do engenheiro',
                          'molas_apoios': 'padrão; decisão do engenheiro',
                          'molas_contido': 'padrão; decisão do engenheiro',
                          'alivio_escavado': 'padrão desligado; decisão do engenheiro, D-191',
                          'delta_passivo': 'padrão; decisão do engenheiro',
                          'sobreescavacao': 'padrão; decisão do engenheiro',
                          'espacamento_livre_min_estaca': 'padrão; decisão do engenheiro',
                          'deslocamento_metodo': 'padrão; decisão do engenheiro',
                          'vao_livre_fracao_D': 'padrão; decisão do engenheiro',
                          'EI_fator': 'padrão; proposta aceita pelo engenheiro',
                          'rho_max_sugestao': 'padrão; decisão do engenheiro',
                          'phi_max_sugestao': 'padrão; decisão do engenheiro'}
# item 8.30 (D-139): taxa máxima ρ = As/Ac da armadura longitudinal que o PRÉ-DIMENSIONAMENTO propõe
# (decisão do engenheiro em 2026-10-27 21:04Z: "limitar ρ a 2 % na sugestão"; prática, não norma). A
# verificação continua com o máximo normativo de 4 % (8 % nas emendas; NBR 6118:2026, 17.3.5.3.2).
RHO_MAX_SUGESTAO_PADRAO = 0.02
# item 8.30 (D-139, D-141): bitola máxima da armadura longitudinal que o pré-dimensionamento propõe
# (decisão do engenheiro em 2026-10-27 21:44Z: Ø ≤ 20 mm — arranque 40·Ø = 80 cm na viga, h ≈ 0,90 m);
# a verificação aceita qualquer Ø informado (10 mm ≤ Ø ≤ D/8, NBR 6118:2026, 18.4.2.1). Valores
# admitidos = a série da sugestão (`cortina.secao_circular.BITOLAS`, CA-50 — NBR 7480).
PHI_MAX_SUGESTAO_PADRAO = 20.0
BITOLAS_SUGESTAO_ESTACA = (10., 12.5, 16., 20., 25., 32.)
# item 8.30 (D-140, hipótese conservadora; o engenheiro revisa): espaçamento LIVRE mínimo entre as
# barras longitudinais da estaca moldada in loco (concreto que passa pela gaiola sem vibração — hélice
# com a armadura cravada no concreto fresco, estacão sob fluido): 100 mm — EN 1536:2010+A1:2015,
# 7.5.2 (80 mm admitidos com agregado ≤ 20 mm); FHWA GEC 10 (FHWA-NHI-10-016) ≥ 5·dmáx; ACI
# 336.3R — a conferir no texto original; a NBR 6122:2022 não dá valor. Aplicado como o MAIOR com a
# regra de pilar da NBR 6118:2026, 18.4.2.2, no check, na sugestão e no pré-dimensionamento.
# item 8.37e (decisão do engenheiro em 2026-10-29, D-155): padrão 70 mm (antes 100 mm, abaixo)
# 13/11/2026 (decisão do Eng. Rodrigo): padrão 30 mm — aviso/reprovação só com espaçamento livre < 3 cm (antes 70 mm)
ESPACAMENTO_LIVRE_ESTACA_PADRAO = 0.03
ESPACAMENTO_LIVRE_ESTACA_837E = 0.07
ESPACAMENTO_LIVRE_ESTACA_ANTERIOR = 0.10
# item 8.37e (D-155): δ adotado do deslocamento — só a viga sobre molas (padrão) ou máx(a; b)
DESLOCAMENTO_METODOS = ('viga_molas', 'maior')
# item 8.37e (D-155): critérios da cortina com padrão revisto pelo engenheiro em 2026-10-29; os
# anteriores (para reverter e para a regra "conservadora" da memória) em CRITERIOS_CORTINA_ANTES_837E
CRITERIOS_CORTINA_ANTES_837E = dict(delta_passivo='rankine', sobreescavacao=True, coesao_ativo=False,
                                    espacamento_livre_min_estaca=ESPACAMENTO_LIVRE_ESTACA_ANTERIOR,
                                    deslocamento_metodo='maior')
VAO_LIVRE_FRACAO_D_PADRAO = 0.3    # vão livre sem vedação admitido = 0,3·D (decisão do engenheiro,
#                                    D-138; sem valor normativo — arqueamento entre estacas, D-69)


def new_criteria_cortina():
    """Critérios da cortina (Fase 8). Padrões revistos no item 8.29 (decisão do engenheiro em
    2026-10-27, D-138); os anteriores em CRITERIOS_CORTINA_PADROES_ANTIGOS:
    - `metodo_ficha` 'completo' (antes 'maior'; decisão do engenheiro): ficha pelo método completo
      (equilíbrio de forças e momentos, Das cap. 9; Bowles cap. 13). NÃO é o método do GEO5 (que
      acha o ponto de equilíbrio de momentos e depois o comprimento abaixo dele pelo equilíbrio de
      forças horizontais — "depth of fixed end", mais próximo de Blum com acréscimo calculado); Blum
      simplificado continua CALCULADO como informativo, sem governar (D-65, D-138). 'maior' = maior
      ficha entre os dois; 'blum' = só Blum;
    - `seguranca` 'Fp' (FS sobre o passivo, Kp/Fp) com `Fp` = 1,5 (antes 2,0; faixa usual 1,5 a 2,0
      de Padfield & Mair, CIRIA 104 — 1,5 é o limite inferior, da ordem do γR,e = 1,4 do passivo no
      EN 1997-1 DA2 e do γφ' = 1,25 do DA3), ou 'gamma_ficha' (ficha × γ) com `gamma_ficha` = 1,4
      (D-66; Das/Bowles). Apoio direto no GEO5: coeficiente de redução do passivo 0,67 (1/0,67 ≈
      1,5; o GEO5 oferece 0,67/0,50/0,33 conforme a deformação admitida);
    - sobreescavação não prevista DESLIGADA (item 8.37e, decisão do engenheiro em 2026-10-29,
      D-155; ligada até o 8.37d); ligada: ΔH = `sobreescavacao_fracao`·H (10 %) limitada a
      `sobreescavacao_max` = 0,50 m (EN 1997-1:2004, 9.3.2.2(2); Gaba et al., CIRIA C580; D-76);
    - pressão mínima de fluido equivalente `mefp` 'se_coesivo' (item 8.32, decisão do engenheiro,
      D-143 q.3, leitura literal "ligada só com c' > 0"; D-144; antes False desde o 8.29 e True até
      o 8.28): σa + u_fenda ≥ k_min·z, k_min = `mefp_gamma` = 5 kPa/m como gradiente absoluto
      (CIRIA C580), nas camadas com c' > 0, com ou sem c' no empuxo ativo; True = o mesmo
      (significado dos arquivos antigos); False = desligada (só σa ≥ 0). No GEO5 a "pressão mínima
      de dimensionamento" é OPÇÃO que o usuário liga, com critério diferente (Ka ≥ 0,2);
    - `z_fenda_max` 'ate_H' (item 8.32, P1; D-144): água nas fendas de tração do ativo só até o
      fundo de CÁLCULO H + ΔH (min(z_c, H + ΔH)); 'ate_zc' = toda a zona de tração (até o 8.31);
      'valor' = até `z_fenda_max_valor` (m, do topo do terreno contido); 'sem_agua' = sem água.
      Abaixo do limite, só o NA informado. Bloco gravado antes do 8.32 (sem o campo) recebe o
      padrão atual 'ate_H' (via `_merge`, sem aviso; D-151);
    - `agua_fenda_camadas` 'nao_drenadas' (item 8.41d; decisão do engenheiro, D-163): só as camadas com φ' = 0
      recebem a água de `z_fenda_max`; nas com φ' > 0, sem água, vale a MEFP; 'todas' = em toda a zona de tração;
    - `fs_hidraulica` = 2,0 da ruptura hidráulica de fundo (D-75);
    - `desloc_limite` = 1/200 (deslocamento do topo ≤ H/200; D-77): aviso até 3 × o limite e "Não
      atende (ELS — deslocamento)" acima (item 8.35, D-147, revê D-77/D-106);
    - `EI_fator` = 0,7 (antes 0,4): EI = 0,7·Ec·Ic — proposta do coordenador aceita pelo engenheiro
      (D-138), SEM fonte no GEO5/EC7. Analogias (não são regras para estacas): NBR 6118, 15.7.3
      (texto da edição de 2014, a conferir na de 2023) — 0,4 vigas / 0,8 pilares na não linearidade
      física aproximada e (EI)sec = 0,7·Ec·Ic para vigas e pilares quando o contraventamento é só de
      vigas e pilares e γz < 1,3; ACI 318-19, Tab. 6.6.3.1.1(a) — 0,70·Ig para pilares, mas para
      cargas MAJORADAS; para deslocamento lateral em serviço o 6.6.3.2.2 usa 1,4 vezes esses valores
      (≈ 0,98·Ig, limitado a Ig), isto é, 0,7 é mais flexível que a referência de serviço do ACI (D-77);
    - `tolerancia_verticalidade` = 0,01 (1 %, secantes; D-70);
    - vão livre sem vedação (D-69): `vao_livre_sem_vedacao` = ABSOLUTO em m (None = não informado)
      ou, sem ele, RELATIVO `vao_livre_fracao_D`·D com `vao_livre_fracao_D` = 0,3 (padrão novo,
      antes 0 m absoluto; `vao_livre_admissivel`). Arquivo que gravou o absoluto (ex. 0,0) continua
      com ele;
    - `delta_passivo` 'coulomb_phi3' (Coulomb, δ = φ'/3; padrão desde o 8.37e, decisão do
      engenheiro, D-155) ou 'rankine' (δ = 0; o padrão até o 8.37d) (D-79);
    - `coesao_ativo` True (padrão desde o item 8.41a, decisão do engenheiro, D-163): c' característico (cauteloso) no
      empuxo ativo, σa = Ka·σ'v − 2c'√Ka, com MEFP de 5 kPa/m e água nas fendas (D-86, D-144). False = c' desprezado, como
      a D-28 do muro. Valor gravado continua valendo; bloco sem o campo recebe o padrão atual (`_merge`, D-151);
    - `passivo_3d` 'weissenbach' (padrão, decisão do engenheiro em 2026-10-27): na ESPACADA o
      passivo do lado escavado age na largura efetiva de Weißenbach (EAB R 14), limitada a s;
      'nenhum' = passivo na largura D, sem ganho (hipótese conservadora original da D-68). Não
      muda JUSTAPOSTA/SECANTE. Arquivos antigos sem o campo recebem 'weissenbach' (via `_merge`;
      D-68, D-89, item 8.10a);
    - `rho_max_sugestao` = 0,02 (item 8.30, decisão do engenheiro, D-139): o pré-dimensionamento
      (e a sugestão n × Ø do check de flexão) só propõe armaduras com ρ = As/(π·D²/4) ≤ 2 %; a
      VERIFICAÇÃO mantém o máximo normativo de 4 % (8 % nas emendas). Arquivos antigos sem o campo
      recebem 0,02 (via `_merge`);
    - `phi_max_sugestao` = 20,0 mm (item 8.30, decisão do engenheiro, D-139/D-141): bitola máxima
      da armadura longitudinal PROPOSTA (uma da série 10/12,5/16/20/25/32); a verificação aceita
      qualquer Ø informado. Arquivos antigos recebem 20,0;
    - `espacamento_livre_min_estaca` = 0,03 m (decisão do Eng. Rodrigo em 13/11/2026; 0,07 m do item 8.37e, decisão do engenheiro, D-155; 0,10 m do
      item 8.30 até o 8.37d, D-140, hipótese conservadora): espaçamento
      livre mínimo entre barras da estaca (concretagem sem vibração/sob fluido — EN 1536:2010+A1:2015,
      7.5.2; FHWA GEC 10; ACI 336.3R; a conferir), o maior com a regra de pilar da NBR 6118:2026,
      18.4.2.2, no check, na sugestão e no pré-dimensionamento. None ou 0 = desligado (só a regra
      de pilar). Arquivos antigos recebem 0,10;
    - `comprimento_introducao_armadura` = 12,0 m (item 8.33, P3; D-145): limite de introdução da
      armadura da nota a da Tab. 4 da NBR 6122:2022 (hélice e escavada com fluido) — comprimento
      armado necessário maior dá AVISO. Arquivos antigos recebem 12,0 (via `_merge`);
    - `origem_Mk_Vk` 'B' (item 8.34, P4; D-143 q.4, D-146): Mk/Vk do equilíbrio-limite com o passivo pleno
      (Fp = 1; item 8.40b, D-158, decisão do engenheiro), Md = γf·Mk; 'A' = máx(equilíbrio com Fp; passivo pleno) (até o 8.33); 'C' =
      ações × γf com passivo pleno (EC7 DA1-C1), Md sem novo γf. A ficha continua com Fp. Bloco
      gravado antes do 8.34 (sem a chave) recebe o padrão atual 'B' (via `_merge`, sem aviso; D-151);
    - `mola_coesivo` 'phi' (item 8.35, P5; D-147): mola de Winkler pelo φ' (Terzaghi/Meyerhof) também
      com c' > 0; 'argila_mole' = nh 271 kN/m³ em toda camada com c' > 0 (até o 8.34). Bloco gravado
      antes do 8.35 recebe o padrão 'phi' (via `_merge`, sem aviso; D-147, D-151);
    - `deslocamento_nao_governa` False (item 8.35; D-143 q.6, decisão do engenheiro; D-147): δ > 3 ×
      limite é "Não atende (ELS — deslocamento)"; True rebaixa para aviso (sem vizinhos/redes) e a
      memória registra a decisão. Arquivos antigos recebem False (via `_merge`): o status novo vale
      para todos.
    - `deslocamento_metodo` 'viga_molas' (item 8.37e, decisão do engenheiro, D-155): δ adotado só da
      viga sobre molas (método (b)), o balanço no ponto de rotação (a) fica informativo; 'maior' =
      máx(a; b), a regra até o 8.37d. Arquivos antigos recebem 'viga_molas' (via `_merge`, D-151).
    - `molas_apoios` 'patamar' (item 8.37b; D-153, decidido pelo engenheiro em 2026-10-28): molas do solo das fases
      com apoios elastoplásticas (passivo − pressão inicial); 'lineares' = sem limite (como o MOOV).
      Arquivos antigos recebem 'patamar' (via `_merge`).
    Não são valores normativos conferidos: hipóteses adotadas pelo engenheiro, a verificar."""
    return dict(metodo_ficha='completo', seguranca='Fp', Fp=1.5, gamma_ficha=1.4,
                sobreescavacao=False, sobreescavacao_fracao=0.10, sobreescavacao_max=0.50,
                mefp='se_coesivo', mefp_gamma=5.0, fs_hidraulica=2.0, desloc_limite=1 / 200,
                EI_fator=0.7, tolerancia_verticalidade=0.01, vao_livre_sem_vedacao=None,
                vao_livre_fracao_D=VAO_LIVRE_FRACAO_D_PADRAO,
                delta_passivo='coulomb_phi3', coesao_ativo=True, coesao_fases_construcao='integral', passivo_3d='weissenbach',
                rho_max_sugestao=RHO_MAX_SUGESTAO_PADRAO, phi_max_sugestao=PHI_MAX_SUGESTAO_PADRAO,
                espacamento_livre_min_estaca=ESPACAMENTO_LIVRE_ESTACA_PADRAO,
                z_fenda_max='ate_H', z_fenda_max_valor=None, agua_fenda_camadas='nao_drenadas',
                comprimento_introducao_armadura=COMPRIMENTO_INTRODUCAO_PADRAO,
                origem_Mk_Vk='B', mola_coesivo='phi', deslocamento_nao_governa=False,
                deslocamento_metodo='viga_molas', molas_apoios='patamar', molas_contido='repouso', alivio_escavado=False, tirantes=new_criteria_tirantes(), talude=new_criteria_talude())


def new_travamento():
    """Topo da haste travado no muro em L (item 8.50, D-174): `y` None = o topo; `empuxo` 'repouso' (K0, padrão) ou 'ativo'; `sequencia` 'reaterro_apos' (padrão) ou 'reaterro_antes'."""
    return dict(enabled=False, y=None, empuxo='repouso', sequencia='reaterro_apos')


def new_criteria_tirantes():
    """Padrões das linhas de tirantes (item 8.47), editáveis: NBR 5629:2018, 4.5.2.1 (aço), B.2.4.1 (bulbo), B.2.7 (trecho livre), 5.5.1 a) (início do bulbo), 4.5.3.3 (recobrimento).
    `f_L_b`: fração do bulbo no comprimento efetivo; `espaco_bulbos_aviso` e `folga_fase`: não normativos."""
    return dict(f_L_b=.5, aco_fator=.9, fs_aco_permanente=1.75, fs_aco_provisoria=1.5, fs_arr_permanente=1.75, fs_arr_provisoria=1.5,
                L_livre_rosca=3., L_livre_clavetes=5., dist_bulbo_min=3., recobrimento_aviso=5., espaco_bulbos_aviso=1.5, folga_fase=.5)


NIVEIS_SEGURANCA = ('alto', 'medio', 'baixo')
# NBR 11682:2009, 7.3.7.2, Tabela 3; a mesma da NBR 5629:2018, Tabela B.3: (danos materiais e ambientais, vidas humanas)
TABELA3_FS = {('alto', 'alto'): 1.5, ('alto', 'medio'): 1.5, ('alto', 'baixo'): 1.4, ('medio', 'alto'): 1.5, ('medio', 'medio'): 1.4, ('medio', 'baixo'): 1.3,
              ('baixo', 'alto'): 1.4, ('baixo', 'medio'): 1.3, ('baixo', 'baixo'): 1.2}


def new_criteria_talude():
    """FS de estabilidade (item 8.47f; e 8.48): níveis da Tabela 3 da NBR 11682:2009, escolhidos pelo responsável técnico; +10 % com grande variabilidade (Nota 1); obra provisória com tirantes, 1,2 (NBR 5629:2018, B.2.2)."""
    return dict(nivel_vidas='medio', nivel_danos='medio', variabilidade=False, fs_provisoria_tirantes=1.2)


def fs_minimo_talude(vidas, danos, variabilidade=False):
    """FS mínimo da Tabela 3 da NBR 11682:2009; com grande variabilidade dos ensaios, +10 % (Nota 1)."""
    return TABELA3_FS[(danos, vidas)] * (1.1 if variabilidade else 1.)


def rigidez_linha(l, f=.5):
    """Rigidez horizontal por metro de cortina da linha de tirantes (kN/m/m): K_h = (E·A/L_ef)·cos²α/s_t, L_ef = L_l + f·L_b (Ou, Deep Excavation, 2006, cap. 7). `K` informado vale no lugar. E em GPa e A em mm²: E·A em kN."""
    if l.get('K') is not None:
        return float(l['K'])
    return float(l['E_s']) * float(l['A_s']) / (float(l['L_l']) + f * float(l['L_b'])) * math.cos(math.radians(float(l['alpha']))) ** 2 / float(l['s_t'])


def pre_carga_linha(l):
    """Pré-carga horizontal por metro (kN/m): P0·cos α/s_t (estática)."""
    return float(l['P0']) * math.cos(math.radians(float(l['alpha']))) / float(l['s_t'])


def new_criteria_cortina_anterior():
    """Critérios da cortina com os padrões ANTERIORES ao item 8.29 (D-138): para reverter e para os
    testes que fixam as hipóteses de antes. O `vao_livre_fracao_D` fica no padrão novo, sem efeito
    (o absoluto 0,0 governa)."""
    return dict(new_criteria_cortina(), **CRITERIOS_CORTINA_ANTES_837E,
                **CRITERIOS_CORTINA_PADROES_ANTIGOS)


def new_criteria_cortina_antes_837e():
    """Critérios da cortina com os padrões ANTERIORES ao item 8.37e (D-155): Rankine no passivo,
    sobreescavação ligada, espaçamento livre de 100 mm, δ = máx(a; b) e c' fora do ativo (este, até o 8.41a) — para reverter e para os
    testes que fixam as hipóteses de antes."""
    return dict(new_criteria_cortina(), **CRITERIOS_CORTINA_ANTES_837E)


def vao_livre_admissivel(cc, D):
    """Vão livre s − D admitido sem vedação (m; D-69, D-138): o absoluto `vao_livre_sem_vedacao`
    quando informado (não None); senão `vao_livre_fracao_D`·D. `cc` = criteria['cortina']."""
    v = cc.get('vao_livre_sem_vedacao')
    if v is not None:
        return float(v)
    return float(cc.get('vao_livre_fracao_D', VAO_LIVRE_FRACAO_D_PADRAO)) * float(D)


def vao_livre_relativo(cc) -> bool:
    """True se o vão livre admitido sem vedação vem da fração de D (absoluto não informado)."""
    return cc.get('vao_livre_sem_vedacao') is None


def new_cortina():
    """Bloco `cortina` do trecho (Fase 8; ESPECIFICACAO "Cortina de estacas moldadas in loco").
    Valores plausíveis de demonstração (não é laudo), editáveis:
    - `tipo` ESPACADA, `processo` hélice contínua, `D` = 0,60 m (secundária/armada nas secantes),
      `D_primaria` None (= D; só nas secantes), `s` = 1,00 m eixo a eixo, `H` = 3,00 m (altura de
      escavação, do topo do terreno contido ao fundo);
    - `arrasamento` = cota da face inferior da viga de coroamento; None = automático, topo do
      terreno contido − h da viga (`cota_arrasamento`; D-83);
    - `ficha_modo` 'calculada' (ou 'imposta', com `ficha` em m > 0);
    - `vedacao` (só ESPACADA): 'nenhuma' ou 'concreto_projetado' (espessura, fck, tela/barras
      {diameter mm, spacing m}, `cota_fim` None = fundo da escavação);
    - `viga` de coroamento: b = D + 0,20 = 0,80 m (D-78), h = 0,75 m (8.25a: o arranque de 40·Ø
      da N2 cabe na viga — D-129), longitudinais superiores e inferiores 5 Ø16 {n, diameter},
      estribos Ø8 c/10 com 4 ramos {diameter, spacing, ramos} e armadura de pele 4 Ø12,5 por face
      {n por face lateral, diameter} (n = 0: sem pele; exigida só com h > 60 cm, NBR 6118:2026,
      17.3.5.2.3 — item 8.16, D-98; arquivos antigos sem o campo recebem n = 0) — padrões que
      atendem a todos os checks do 8.16 (D-111, D-129);
    - `armadura` da estaca: 8 Ø16, espiral Ø10 c/17,5 {diameter mm, passo m} (atende o mínimo do
      8.11 em D 0,60 — D-111), `cobrimento` 0,045 m (item 8.37e, decisão do engenheiro, D-155;
      0,075 m até o 8.37d, D-71), `comprimento_armado` None = estaca inteira;
    - tela da vedação Ø8 c/15 (atende o As,mín do 8.14 em h 0,10 — D-111);
    Constantes dos padrões do 8.20a no topo do módulo (VIGA_H_PADRAO … CORTINA_TELA_PADRAO), com os
    valores antigos ao lado, para reverter;
    - `na_contido`, `na_escavado`: cotas do NA dos dois lados (None = sem NA; D-83);
    - `provisoria` True (item 8.37e, decisão do engenheiro, D-155: cortina provisória como padrão,
      sem ELS-W; até o 8.37d False, permanente — D-74);
    - `apoios` = [] reservado para tirantes/estroncas (fase futura; validado vazio)."""
    D = 0.60
    return dict(tipo='ESPACADA', processo='helice_continua', D=D, D_primaria=None, s=1.00, H=3.0,
                arrasamento=None, ficha_modo='calculada', ficha=None,
                vedacao=dict(tipo='nenhuma', espessura=0.10, fck=30.,
                             barras=dict(CORTINA_TELA_PADRAO), cota_fim=None),
                viga=dict(b=round(D + VIGA_FOLGA_PADRAO, 9), h=VIGA_H_PADRAO, cobrimento=COBRIMENTO_VIGA_PADRAO,
                          long_sup=dict(VIGA_LONG_PADRAO), long_inf=dict(VIGA_LONG_PADRAO),
                          estribo=dict(VIGA_ESTRIBO_PADRAO),
                          # pele só com h > 0,60 m (NBR 6118:2026, 17.3.5.2.3; D-98 hip. 6)
                          pele=dict(VIGA_PELE_PADRAO if VIGA_H_PADRAO > .60 + 1e-9
                                    else VIGA_PELE_DISPENSADA),
                          # item 8.94 (D-224): contribuição da viga como mola no topo das estacas; desligada por padrão
                          alivio=dict(VIGA_ALIVIO_PADRAO)),
                armadura=dict(n=8, diameter=16., automatica=True, espiral=dict(CORTINA_ESPIRAL_PADRAO),
                              cobrimento=CORTINA_COVER_PADRAO, comprimento_armado=None),
                na_contido=None, na_escavado=None, provisoria=True, apoios=[], linhas_tirante=[])


def _cortina_com(a):
    c = new_cortina()
    c['viga'].update(h=a['viga_h'], long_sup=dict(a['long']), long_inf=dict(a['long']),
                     estribo=dict(a['estribo']), pele=dict(a['pele']))
    c['armadura']['espiral'] = dict(a['espiral'])
    c['vedacao']['barras'] = dict(a['tela'])
    return c


def new_cortina_anterior():
    """Bloco `cortina` de fábrica ANTERIOR ao item 8.20a (h 0,60, 4 Ø16, estribo de 2 ramos, sem
    pele, espiral Ø6,3 c/15, tela Ø6,3 c/15 — D-111): só para reconhecer arquivos antigos nunca
    editados (`cortina_de_fabrica`) e para reverter."""
    return _cortina_com(CORTINA_PADROES_ANTIGOS)


def new_cortina_820a():
    """Bloco `cortina` de fábrica do item 8.20a (h 0,65, 4 Ø16 por face, pele 3 Ø12,5; D-111),
    substituído no 8.25a (h 0,75 — D-129): só dado de teste e para reverter (D-165)."""
    return _cortina_com(CORTINA_PADROES_820A)


def _igual_tol(a, b, tol=1e-9):
    """Igualdade profunda com tolerância nos números (o bloco validado pode trazer int/float)."""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_igual_tol(a[k], b[k], tol) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(_igual_tol(x, y, tol) for x, y in zip(a, b))
    num = (int, float)
    if isinstance(a, num) and isinstance(b, num) and not isinstance(a, bool) \
            and not isinstance(b, bool):
        return abs(a - b) <= tol
    return a == b


def cortina_de_fabrica(cortina):
    """True se o bloco `cortina` nunca foi editado: igual (± 1e-9) ao de fábrica atual
    (`new_cortina`) ou ao anterior ao 8.20a
    (`new_cortina_anterior`, arquivos antigos). Critério do item 8.20a (D-111) para aplicar o pré-dimensionamento ao trocar o trecho
    para CORTINA sem sobrescrever dados do usuário. Limitação: um bloco editado e depois voltado
    exatamente aos padrões conta como de fábrica (não há registro de edição no modelo).
    Item 8.37e (D-155): cada bloco de fábrica conta também com o cobrimento/situação de antes
    (75 mm, permanente) e com o cobrimento elevado ao mínimo da CAA (`trocar_tipologia`, CAA IV)."""
    fabs = []
    for f in (new_cortina(), new_cortina_anterior()):
        for cob, prov in ((CORTINA_COVER_PADRAO, True), (CORTINA_COVER_PADRAO_ANTERIOR, False),
                          (COVER_MIN_SOIL['IV'], True)):
            g = clone(f)
            g['armadura']['cobrimento'], g['provisoria'] = cob, prov
            fabs.append(g)
    return any(_igual_tol(cortina, f) for f in fabs)


def sobreposicao_secante(cortina):
    """Sobreposição e (m) entre a secundária (Ø D) e a primária (Ø Dp; None = D) de eixos a s:
    e = (D + Dp)/2 − s (geometria: soma dos raios menos a distância entre centros)."""
    D = cortina['D']
    Dp = cortina.get('D_primaria')
    Dp = D if Dp is None else Dp
    return (D + Dp) / 2 - cortina['s']


def cota_topo_cortina(segment):
    """Cota do topo do terreno contido = base_level (fundo da escavação) + H (D-83)."""
    return segment['base_level'] + segment['cortina']['H']


def cota_arrasamento(segment):
    """Cota do arrasamento (face inferior da viga de coroamento): a informada ou, com None, o topo
    do terreno contido − h da viga (D-83)."""
    c = segment['cortina']
    if c.get('arrasamento') is not None:
        return c['arrasamento']
    return cota_topo_cortina(segment) - c['viga']['h']


def exigir_muro(segment):
    """Recusa (ValueError) um trecho que não é muro em L nas funções de cálculo do muro."""
    if segment.get('typology') == 'CORTINA':
        raise ValueError(f'Trecho {segment.get("name", "")}: tipologia CORTINA (cortina de estacas) — '
                         'as verificações do muro em L não se aplicam; a cortina é verificada por '
                         'murocalc.cortina.verificacao (item 8.19); a memória da cortina entra no item '
                         '8.23 (Fase 8).')


def new_key():
    """Dente de deslizamento (opcional, padrão desligado = L normal). `position` = x da face do
    dente mais próxima da origem; `width` na direção x; `height` abaixo da face inferior da base."""
    return dict(enabled=False, width=0.30, height=0.30, position=0.0)


SITUACOES_DRENAGEM = ('aterro', 'corte')


def new_drainage():
    """Drenagem (imagem 03). Valores usuais de projeto, não normativos (editáveis): barbacã Ø 75 mm
    a cada 1,5 m; dreno de brita de 30 cm no tardoz, 30 cm abaixo do topo, com filtro de areia de
    10 cm (`sand_thickness`, valor inicial da imagem 03, editável, não normativo — DUVIDAS D-14);
    dreno de fundo com tubo perfurado Ø 100 mm envolto em 30 cm de brita; impermeabilização da
    face em contato com o solo.
    Manta geocomposta (`geotextile`, decisão do engenheiro em 2026-10-22 — D-14/D-25): envolve a
    brita do lado do solo/areia; padrão DESLIGADA e SEM gramatura (`weight_gm2` = None, g/m²: dado
    do projeto/fornecedor, nada inventado). Ligada exige gramatura > 0.
    Transpasse (decisão do engenheiro em 2026-10-22, D-25): `overlap` = largura do transpasse
    entre panos (m) e `roll_width` = largura do rolo (m), ambos SEM valor inicial (None = não
    informado: o transpasse não é quantificado e o 3D avisa); overlap >= 0 (0 = sem transpasse);
    com overlap > 0 a largura do rolo é obrigatória e > overlap (regra em
    murocalc/drenagem3d.area_transpasse).
    `situacao` ('aterro' | 'corte', padrão 'aterro'; decisão do engenheiro em 2026-10-22, D-14):
    escolhe a variante do DETALHE TÍPICO de drenagem das folhas DXF (06 = aterro, 07 = corte, com
    as estacas da fundação). Não entra no cálculo nem no quantitativo. A manta é o GEOCOMPOSTO
    drenante (MacDrain 2L do detalhe típico) e envolve a brita E o tubo (sem luva separada)."""
    return dict(situacao=SITUACOES_DRENAGEM[0], weep_holes=dict(enabled=True, diameter=0.075, spacing=1.5),
                back_drain=dict(enabled=True, thickness=0.30, top_gap=0.30, sand_filter=True,
                                sand_thickness=0.10),
                bottom_drain=dict(enabled=True, pipe_diameter=0.10, gravel=0.30),
                waterproofing=True,
                geotextile=dict(enabled=False, weight_gm2=None, overlap=None, roll_width=None))


def new_reinforcement():
    """Armadura adotada por posição: Ø (mm, NBR 7480) e espaçamento (m). Ponto de partida para o
    dimensionamento; os valores calculados virão do módulo estrutural.
    `key` (opcional, item 5.1, D-41): armadura do dente de deslizamento {diameter, spacing}; AUSENTE
    (ou null no arquivo, descartado na normalização) = não informada: o dente ligado fica sem
    posição de armadura e com pendência. Não faz parte de REINFORCEMENT_POSITIONS (as telas de
    armadura e o pré-dimensionamento tratam só as cinco); use `reinforcement.get('key')`."""
    return dict(stem_soil=dict(diameter=10., spacing=0.15),
                stem_free=dict(diameter=8., spacing=0.20),
                base_top=dict(diameter=10., spacing=0.15),
                base_bottom=dict(diameter=10., spacing=0.15),
                distribution=dict(diameter=6.3, spacing=0.20))


FOUNDATION_SOIL_MODES = ('sigma_adm', 'parameters')


def new_estabilidade():
    """Estabilidade do talude do trecho (item 8.48; bloco opcional). `origem` 'trecho' gera a seção do trecho; 'livre' usa terreno, camadas e NA daqui. Polilinhas [[x, z], ...]; `camadas` de cima para baixo, com `base` polilinha, None na última. `fenda` profundidade (m) ou None. `q`, `q_x1`, `q_x2`: sobrecarga do talude livre. `grade`: limites da busca, None = automática (x0, x1, z0, z1, zt1)."""
    return dict(origem='trecho', terreno=[[-30., 0.], [0., 0.], [10., 6.], [40., 6.]], camadas=[dict(base=None, gamma=18., gamma_sat=None, phi=28., c=5.)],
                na=None, q=0., q_x1=None, q_x2=None, n=30, fenda=None, fenda_agua=False, rompido=False, grade=None)


def estabilidade_trecho(segment):
    """O bloco do trecho, ou o padrão se ele não foi preenchido."""
    return segment.get('estabilidade') or new_estabilidade()


def _validar_estabilidade(e, w):
    w = w + 'estabilidade: '
    if e.get('origem') not in ('trecho', 'livre'):
        raise ValueError(f"{w}origem 'trecho' ou 'livre'.")
    if not isinstance(e.get('n'), int) or not 10 <= e['n'] <= 200:
        raise ValueError(f'{w}número de fatias inteiro, de 10 a 200.')
    if e.get('fenda') is not None and e['fenda'] <= 0.:
        raise ValueError(f'{w}a fenda precisa de profundidade positiva.')
    for nome, pol in (('terreno', e.get('terreno')), ('NA', e.get('na'))):
        if pol is None and nome == 'NA':
            continue
        if not isinstance(pol, list) or len(pol) < 2 or any(len(a) != 2 for a in pol) or any(b[0] < a[0] for a, b in zip(pol, pol[1:])):
            raise ValueError(f'{w}{nome}: ao menos dois pontos, com x não decrescente.')
    g = e.get('grade') or {}
    if g.get('x0') is not None and g.get('x1') is not None and g['x1'] <= g['x0']:
        raise ValueError(f'{w}grade: x final maior que o inicial.')
    if g.get('z0') is not None and g.get('z1') is not None and g['z1'] <= g['z0']:
        raise ValueError(f'{w}grade: z final maior que o inicial.')
    c = e.get('camadas')
    if not isinstance(c, list) or not c or any(k.get('base') is None for k in c[:-1]) or c[-1].get('base') is not None:
        raise ValueError(f'{w}camadas: só a última fica sem base.')
    for k in c:
        b = k.get('base')
        if b is not None and (not isinstance(b, list) or len(b) < 2 or any(len(p) != 2 for p in b) or any(q_[0] < p[0] for p, q_ in zip(b, b[1:]))):
            raise ValueError(f'{w}camadas: a base precisa de ao menos dois pontos x;z, com x não decrescente.')
        if not k['gamma'] > 0. or not 0. <= k['phi'] < 50. or k['c'] < 0. or (k['phi'] == 0. and k['c'] <= 0.):
            raise ValueError(f"{w}camadas: γ > 0, φ' de 0° a 50° e, com φ' = 0, c > 0.")


def new_contrafortes():
    """Contrafortes do muro em L (item 8.51; bloco opcional da seção). `tipo` 'reto' ou 'inclinado'; `t` espessura; `espacamento` entre eixos; `b_base` e `b_topo` larguras junto à base e no topo; armadura: `n` barras de Ø `phi` na face traseira, estribos de Ø `est_phi` a cada `est_s`. Valores iniciais não normativos."""
    # item 8.64 (D-196): `automatica` = armadura escolhida por murocalc.armadura_contrafortes; desligada no modelo (os casos
    # dos testes informam a armadura), ligada pela tela ao ativar os contrafortes
    return dict(enabled=False, tipo='reto', t=.25, espacamento=2.5, b_base=1.2, b_topo=1.2, n=4, phi=16., est_phi=8., est_s=.15, sus_phi=10., sus_s=.15,
                automatica=False,
                haste_h=dict(diameter=10., spacing=.15), talao_l=dict(diameter=12.5, spacing=.15),
                viga_anc=dict(n_sup=4, n_inf=2, phi=16., est_phi=8., est_s=.15))


def _validar_contrafortes(s, sec, w):
    c = sec.get('contrafortes')
    if not c or not c.get('enabled'):
        return
    w = w + 'contrafortes: '
    if s.get('typology') != 'L-INT':
        raise ValueError(f'{w}só no L-INT, que tem talão.')
    if (sec.get('travamento') or {}).get('enabled'):
        raise ValueError(f'{w}não combinados com o topo travado nesta versão (D-176).')
    if c.get('tipo') not in ('reto', 'inclinado'):
        raise ValueError(f"{w}tipo 'reto' ou 'inclinado'.")
    for k in ('t', 'espacamento', 'b_base'):
        number(c, k, 0, True, w)
    number(c, 'b_topo', 0, where=w)
    if c['tipo'] == 'reto':
        c['b_topo'] = c['b_base']
    for k in ('n', 'phi', 'est_phi', 'est_s', 'sus_phi', 'sus_s'):
        if k in c:
            number(c, k, 0, True, w)
    for k in ('haste_h', 'talao_l'):
        if k in c:
            number(c[k], 'diameter', 0, True, w)
            number(c[k], 'spacing', 0, True, w)
    for k in ('n_sup', 'n_inf', 'phi', 'est_phi', 'est_s'):
        if k in (c.get('viga_anc') or {}):
            number(c['viga_anc'], k, 0, True, w)
    H, hb, B, a, tb = (sec[k] for k in ('wall_height', 'base_height', 'B', 'a', 't_base'))
    if c['b_base'] > B - a - tb + TOL:
        raise ValueError(f'{w}b_base não passa do talão ({B - a - tb:.2f} m).')
    if c['tipo'] == 'inclinado' and c['b_topo'] > c['b_base'] + TOL:
        raise ValueError(f'{w}no inclinado, b_topo não passa de b_base.')
    if c['t'] >= c['espacamento']:
        raise ValueError(f'{w}a espessura precisa ser menor que o espaçamento.')
    f = s.get('foundation') or {}
    if f.get('type') != 'direct' and f.get('piles'):
        pl = f['piles']
        c['espacamento'] = float(pl.get('spacing_back') or pl['spacing'])      # um contraforte sobre cada estaca do tardoz (pedido do engenheiro)
        x_b = sec['a'] + tb
        if not x_b - TOL <= pl['x_back'] <= x_b + c['b_base'] + TOL:
            raise ValueError(f"{w}a largura na base precisa alcançar a linha do tardoz, em x = {pl['x_back']:.2f} m.")
        if c['t'] >= c['espacamento']:
            raise ValueError(f'{w}a espessura precisa ser menor que o espaçamento das estacas.')


def new_foundation_soil():
    """Solo de fundação (item 4.4c, D-33): modo 'sigma_adm' (padrão; usa soil.sigma_adm) ou
    'parameters' (c', φ', γ; capacidade de carga com FS). Parâmetros sem padrão (None = não
    informado): nada é inventado."""
    return dict(mode='sigma_adm', gamma=None, gamma_sat=None, phi=None, c=None,
                gamma_front=None, phi_front=None)


def new_foundation():
    return dict(type='direct', piles=None)


def new_piles():
    """Estacas em binário (dados de projeto). x_front e x_back = posição das duas linhas de
    estacas na seção (eixo x da convenção), DERIVADAS de Ø e B pela folga de 0,10 m (item 8.34a,
    D-148; `validate` as reescreve — os valores abaixo são os de B = 2,0 m); `informar` = medida
    que o usuário informa na tela ('B' largura da base | 'e' distância entre eixos). Ø 0,30 m
    (padrão da D-148). `spacing` = espaçamento longitudinal comum;
    `spacing_front`/`spacing_back` = espaçamento próprio de cada linha (None = `spacing`, item
    6.3a). `length` = comprimento da estaca (m; valor inicial 4,0 m — hipótese de valor usual,
    editável, D-56; não entra no cálculo do binário).
    As capacidades ADMISSÍVEIS por estaca (kN, com o FS; D-54) — compressão, tração e horizontal —
    vêm do projeto geotécnico e NÃO têm padrão: None = não informada (verificação das estacas
    "Não verificado"; docs/DUVIDAS.md D-12). Geometria inicial editável, não normativa."""
    return dict(kind='Hélice contínua', diameter=PILE_DIAMETER_DEFAULT, spacing=2.0, spacing_front=None,
                spacing_back=None, x_front=0.25, x_back=1.75, informar='B', length=PILE_LENGTH_DEFAULT,
                compression=None, tension=None, horizontal=None)


def new_materials():
    """CAA II (urbana) com C30 e CA-50; γc = 1,4 e γs = 1,15 (NBR 6118:2026, Tab. 12.1, combinações
    normais); concreto armado 25 kN/m³ (NBR 6118:2026, 8.2.2).
    Cobrimento de 45 mm nas faces em contato com o solo (nota da Tab. 7.2 da NBR 6118:2026: c_nom >= 45 mm
    nas peças em contato com o solo junto aos elementos de fundação) e 30 mm na face livre (Tab. 7.2, CAA II):
    padrão decidido pelo engenheiro em 2026-11-03 (item 8.61; antes 50 mm, D-03), editável na tela.
    CA-50, γc, γs e o peso específico ficam fixos na tela (item 8.61): são os da norma e não se editam."""
    return dict(fck=30., fyk=500., exposure_class='II', cover_soil=0.045, cover_free=0.03,
                gamma_c=1.4, gamma_s=1.15, concrete_weight=25.)


# item 8.61 (decisão do engenheiro em 2026-11-03): solo à frente de 40 cm como padrão de trecho novo
H_FRONT_PADRAO = 0.40


# pedido do Eng. Rodrigo (05/11/2026): peso específico padrão do solo = 1,90 tf/m³ no projeto com que o app abre e no "Projeto
# novo" (`projeto_inicial`; o trecho novo da planta copia o último), em kN/m³ pela conversão do item 8.78 (1 tf = 9,80665 kN,
# ISO 80000-4). `new_segment` e o `example()` guardam 18 kN/m³: são a base dos oráculos à mão dos testes.
GAMMA_SOLO_PADRAO = 1.90 * 9.80665


def new_segment(name='T1', wall_height=3.0, base_level=0.0):
    """Trecho L-INT com valores plausíveis de demonstração (não é laudo): solo arenoso
    γ = 18 kN/m³, φ' = 30°, c' = 0, δ = 2/3 φ' (usado só no método de Coulomb), sobrecarga 10 kPa."""
    H = wall_height
    return dict(
        name=name, typology='L-INT', fill_side='left', base_level=base_level,
        section=dict(wall_height=H, t_top=0.20, t_base=0.20, tapered=False, base_height=0.30, travamento=new_travamento(),
                     B=2.0, a=0.30, key=new_key()),
        soil=dict(h_soil=H, gamma=18., gamma_sat=None, phi=30., c=0., delta=20., beta=0., q=10.,
                  water_level=None, passive=False, h_front=H_FRONT_PADRAO, sigma_adm=200., layers=[]),
        materials=new_materials(), reinforcement=new_reinforcement(), foundation=new_foundation(),
        foundation_soil=new_foundation_soil(), drainage=new_drainage(), criteria=new_criteria(),
        cortina=new_cortina(), armadura_auto={p: True for p in REINFORCEMENT_POSITIONS + ('bloco_estribo',)})     # item 8.59: trecho novo nasce com a armadura automática


def example():
    """Muro em polilinha aberta de 3 trechos: V0 (0; 0) → V1 (10; 0) → V2 (10; 6) → V3 (13; 10),
    comprimentos 10, 6 e 5 m. O trecho T3 tem a base 0,50 m mais baixa (degrau de fundação) e,
    para manter o topo no mesmo nível, h_muro = 3,50 m e base maior."""
    t1 = new_segment('T1')
    t2 = new_segment('T2')
    t3 = new_segment('T3', wall_height=3.5, base_level=-0.5)
    t3['section'].update(base_height=0.35, B=2.3)
    # item 8.59 (D-192): no exemplo a armadura fica INFORMADA, a de sempre, com as falhas de flexão e distribuição que a tela
    # aponta ("armadura menor que a necessária") e que o botão Pré-dimensionar resolve; trecho novo nasce automático
    for t in (t1, t2, t3):
        t['armadura_auto'] = {p: False for p in REINFORCEMENT_POSITIONS + ('bloco_estribo',)}
        # item 8.61: o exemplo é o caso fixo dos testes e guarda os valores de antes (cobrimento 50 mm, sem solo à
        # frente); o projeto que o app abre e o "Projeto novo" usam os padrões atuais (`projeto_inicial`)
        t['materials']['cover_soil'] = 0.05
        t['soil']['h_front'] = 0.0
        t['soil']['gamma'] = 18.            # o exemplo guarda o γ de antes do padrão de 1,90 tf/m³ (05/11/2026)
    return dict(schema_version=SCHEMA_VERSION, format=FORMAT, name='Exemplo — muro em L de 3 trechos',
                author='',
                alignment=dict(vertices=[dict(x=0., y=0.), dict(x=10., y=0.), dict(x=10., y=6.),
                                         dict(x=13., y=10.)],
                               closed=False),
                segments=[t1, t2, t3])


def projeto_inicial():
    """Projeto com que o app abre e o do botão "Projeto novo" (item 8.61): o alinhamento do exemplo com os padrões
    atuais de trecho novo (cobrimentos 45/30 mm de `new_materials`, solo à frente de 40 cm). A armadura do exemplo
    continua informada (D-192)."""
    p = example()
    for t in p['segments']:
        t['materials'] = new_materials()
        t['soil']['h_front'] = H_FRONT_PADRAO
        t['soil']['gamma'] = GAMMA_SOLO_PADRAO      # 1,90 tf/m³ (pedido de 05/11/2026)
    # pedido do Eng. Rodrigo (05/11/2026): T1 inicial com B = 1,50 m, base de 40 cm e h muro total de 3,40 m
    # (h solo acompanha h muro, como em trecho novo)
    t1 = p['segments'][0]
    t1['section'].update(wall_height=3.40, base_height=0.40, B=1.50)
    t1['soil']['h_soil'] = 3.40
    return p


def clone(project):
    return copy.deepcopy(project)


# ----------------------------------------------------------------------------- geometria em planta
def n_segments(alignment):
    n = len(alignment['vertices'])
    return n if alignment['closed'] else n - 1


def extremidades_trecho(project, i):
    """((x0, y0), (x1, y1)) do segmento do trecho i (vértice i → vértice i+1, com fechamento)."""
    al = project['alignment']
    v = al['vertices']
    if not 0 <= i < n_segments(al):
        raise IndexError(f'Trecho {i} inexistente.')
    a, b = v[i], v[(i + 1) % len(v)]
    return (a['x'], a['y']), (b['x'], b['y'])


def comprimento_trecho(project, i):
    """Comprimento do trecho i = distância euclidiana entre os vértices do segmento (m)."""
    (x0, y0), (x1, y1) = extremidades_trecho(project, i)
    return math.hypot(x1 - x0, y1 - y0)


def angulo_trecho(project, i):
    """Direção do segmento i em graus, anti-horária a partir do eixo x da planta."""
    (x0, y0), (x1, y1) = extremidades_trecho(project, i)
    return math.degrees(math.atan2(y1 - y0, x1 - x0))


# ----------------------------------------------------------------------------- carimbo (prancha)
# Autor padrão do carimbo = autor do app (AUTORIA em interface/comum.py).
AUTOR_PADRAO = dict(nome='Rodrigo de Almeida Bispo', titulo='ENG. CIVIL', crea='1218830239')
SHEET_TEXTOS = ('obra', 'endereco', 'cep', 'proprietario', 'cnpj_proprietario', 'construtora',
                'cnpj_construtora', 'assunto', 'tipo_projeto', 'conteudo', 'tipo_empreendimento',
                'equipe', 'comentario', 'data_entrada', 'escala', 'prancha', 'arquivo',
                'liberado_data', 'liberado_responsavel')
SHEET_MAX_AUTORES, SHEET_MAX_REVISOES, SHEET_MAX_OBS = 2, 3, 20


def new_sheet():
    """Carimbo da prancha DXF (item 5.2): campos de TEXTO livre, vazios por padrão (nenhum dado de
    obra, cliente ou construtora é inventado). `autores` começa com o autor do app (AUTOR_PADRAO);
    `tipo_projeto` = 'ESTRUTURAL' e `escala` = 'INDICADA' (a escala numérica do desenho sai do
    DXF); `observacoes` = lista de linhas do quadro OBSERVAÇÕES; `revisoes` = [{r, data,
    descricao}]. Campos vazios que têm valor derivável (conteúdo, arquivo, prancha) são
    preenchidos pelo gerador do DXF. Bloco OPCIONAL do projeto: `project['sheet']`."""
    d = {k: '' for k in SHEET_TEXTOS}
    d.update(tipo_projeto='ESTRUTURAL', escala='INDICADA')
    d.update(autores=[dict(AUTOR_PADRAO)], observacoes=[], revisoes=[])
    return d


def sheet_do_projeto(project):
    """Carimbo do projeto com os padrões aplicados (cópia); `project['sheet']` ausente = padrão."""
    return _merge(new_sheet(), copy.deepcopy(project.get('sheet') or {}))


def _validate_sheet(sh):
    """Valida `project['sheet']` (cópia já normalizada): textos curtos e listas limitadas."""
    if not isinstance(sh, dict):
        raise ValueError('sheet: objeto obrigatório.')
    for k in SHEET_TEXTOS:
        if k in sh:
            text(sh, k, False, 'Carimbo: ')
    for k, mx in (('autores', SHEET_MAX_AUTORES), ('revisoes', SHEET_MAX_REVISOES),
                  ('observacoes', SHEET_MAX_OBS)):
        v = sh.get(k, [])
        if not isinstance(v, list) or len(v) > mx:
            raise ValueError(f'Carimbo: {k} deve ser uma lista de até {mx} itens.')
        for q in v:
            if k == 'observacoes':
                if not isinstance(q, str) or len(q) > 200:
                    raise ValueError('Carimbo: cada observação é um texto de até 200 caracteres.')
            else:
                if not isinstance(q, dict):
                    raise ValueError(f'Carimbo: itens de {k} são objetos.')
                for kk, vv in q.items():
                    if not isinstance(vv, str) or len(vv) > 200:
                        raise ValueError(f'Carimbo: {k}.{kk} deve ser texto de até 200 caracteres.')


# ----------------------------------------------------------------------------- validação
def _merge(defaults, given):
    """Preenche chaves ausentes de `given` com `defaults` (recursivo); não sobrescreve nada."""
    if not isinstance(given, dict) or not isinstance(defaults, dict):
        return given
    out = dict(given)
    for k, v in defaults.items():
        if k not in out:
            out[k] = copy.deepcopy(v)
        elif isinstance(v, dict):
            out[k] = _merge(v, out[k])
    return out


def number(obj, key, lower=None, strict=False, where=''):
    v = obj.get(key) if isinstance(obj, dict) else None
    nome = f'{where}{key}'
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError(f'{nome}: informe um número finito.')
    if lower is not None and (v <= lower if strict else v < lower):
        raise ValueError(f'{nome}: valor deve ser {">" if strict else ">="} {lower:g}.')
    if abs(v) > 1e9:
        raise ValueError(f'{nome}: magnitude fora do limite de entrada (1e9).')
    return v


def text(obj, key, required=True, where=''):
    value = obj.get(key)
    if not isinstance(value, str) or len(value) > 1000 or (required and not value.strip()):
        raise ValueError(f'{where}{key}: texto inválido ou ausente (máximo 1000 caracteres).')
    return value


def boolean(obj, key, where=''):
    if type(obj.get(key)) is not bool:
        raise ValueError(f'{where}{key}: verdadeiro ou falso.')
    return obj[key]


def block(obj, key, where=''):
    if not isinstance(obj.get(key), dict):
        raise ValueError(f'{where}{key}: objeto obrigatório.')
    return obj[key]


def migrate(project):
    """Ponto de migração de versões futuras do formato (hoje só existe a v1)."""
    return project


def validate(project):
    """Valida e devolve uma cópia normalizada do projeto; levanta ValueError se inválido."""
    if not isinstance(project, dict) or type(project.get('schema_version')) is not int \
            or project['schema_version'] != SCHEMA_VERSION:
        raise ValueError(f'Versão de projeto não suportada; esperado schema_version={SCHEMA_VERSION}.')
    try:
        json.dumps(project, allow_nan=False)
    except (ValueError, TypeError, OverflowError, RecursionError) as exc:
        raise ValueError('Projeto contém valores não finitos ou dados não serializáveis.') from exc
    p = copy.deepcopy(project)
    p.setdefault('format', FORMAT)
    p.setdefault('author', '')
    if p['format'] != FORMAT:
        raise ValueError(f'format: arquivo não é um projeto {FORMAT}.')
    text(p, 'name'); text(p, 'author', False)
    if p.get('sheet') is not None:
        p['sheet'] = _merge(new_sheet(), p['sheet'])
        _validate_sheet(p['sheet'])
    else:
        p.pop('sheet', None)
    # item 8.34c (D-150): referência (máscara) da planta importada de DXF — campo opcional, só desenho
    # (não entra no cálculo nem nos exportadores); arquivos sem o campo abrem sem referência
    if p.get('referencia_planta') is not None:
        p['referencia_planta'] = validar_referencia(p['referencia_planta'])
    else:
        p.pop('referencia_planta', None)
    # item 8.78: sistema de unidades da tela e das saídas ('tf', o padrão quando ausente, ou 'kN'); o cálculo é em kN
    if p.get('unidades') is not None and p['unidades'] not in ('tf', 'kN'):
        raise ValueError("unidades: 'tf' ou 'kN'.")

    al = block(p, 'alignment')
    v = al.get('vertices')
    if not isinstance(v, list) or len(v) < 2 or not all(isinstance(q, dict) for q in v):
        raise ValueError('Alinhamento: informe ao menos 2 vértices {x, y}.')
    if len(v) > 500:
        raise ValueError('Alinhamento: no máximo 500 vértices.')
    for k, q in enumerate(v):
        number(q, 'x', where=f'Vértice V{k}: '); number(q, 'y', where=f'Vértice V{k}: ')
    boolean(al, 'closed', 'Alinhamento: ')
    if al['closed'] and len(v) < 3:
        raise ValueError('Alinhamento fechado exige ao menos 3 vértices.')
    n = n_segments(al)
    segs = p.get('segments')
    if not isinstance(segs, list) or len(segs) != n:
        tipo = 'fechada' if al['closed'] else 'aberta'
        raise ValueError(f'Número de trechos incoerente: polilinha {tipo} com {len(v)} vértices '
                         f'exige {n} trechos (um por segmento).')
    for i in range(n):
        if comprimento_trecho(p, i) < MIN_SEGMENT_LENGTH:
            j = (i + 1) % len(v)
            raise ValueError(f'Trecho {i + 1}: segmento de comprimento nulo (vértices V{i} e V{j} coincidem).')
    # item 2.5: trechos que se cruzam, se tocam ou se sobrepõem são ERRO (o muro não pode se
    # atravessar; murocalc/validacao_planta.py, Cormen et al. seção 33.1). Arquivos antigos com
    # cruzamento passam a ser rejeitados ao abrir (docs/DUVIDAS.md D-21).
    nomes = [s['name'] if isinstance(s, dict) and isinstance(s.get('name'), str) and s['name'].strip()
             else f'T{i + 1}' for i, s in enumerate(segs)]
    validar_cruzamentos(v, al['closed'], nomes)

    names = []
    for i, s in enumerate(segs):
        if not isinstance(s, dict):
            raise ValueError(f'Trecho {i + 1}: objeto obrigatório.')
        s = segs[i] = _normalize_segment(s, i)
        _validate_segment(s, f'Trecho {s.get("name", i + 1)}: ')
        names.append(s['name'])
    if len(set(names)) != len(names):
        raise ValueError('Nomes de trechos devem ser únicos.')
    # item 8.45b: a viga do trecho que sai de um canto começa depois da face da anterior (D-122)
    for i, s in enumerate(segs):
        a = segs[i - 1] if i > 0 or al['closed'] else None
        if a is not None and a is not s and s.get('typology') == 'CORTINA' and a.get('typology') == 'CORTINA' \
                and comprimento_trecho(p, i) <= a['cortina']['viga']['b'] / 2.:
            raise ValueError(f'Trecho {s["name"]}: comprimento menor que a meia largura da viga de {a["name"]}; a viga deste trecho '
                             f'começa depois da face dela, e não sobra comprimento (D-122).')
    return p


def _normalize_segment(s, i):
    # campos ausentes recebem o padrão atual (ex. gamma_earth 1,4 — D-34); valores gravados ficam
    # Fase 8 (item 8.1): arquivos antigos sem o bloco `cortina` e sem criteria['cortina'] recebem
    # os padrões; os dados do muro não mudam (o bloco só é usado no trecho CORTINA)
    # item 8.16/D-98: viga gravada sem `pele` (arquivo anterior ao 8.16) recebe n = 0 — NÃO o padrão
    # de fábrica (3 Ø12,5 no 8.20a, 4 Ø12,5 no 8.25a), que não deve aparecer sozinho num arquivo antigo (D-111)
    c0 = s.get('cortina') if isinstance(s, dict) else None
    if isinstance(c0, dict) and isinstance(c0.get('viga'), dict) and 'pele' not in c0['viga']:
        s = dict(s, cortina=dict(c0, viga=dict(c0['viga'], pele=dict(VIGA_PELE_DISPENSADA))))
    # item 8.46 (D-165): viga sem cobrimento próprio usa o do solo; estribo com menos de 2 ramos vira 2 e com mais vira 4, para o arquivo abrir
    c0 = s.get('cortina') if isinstance(s, dict) else None
    if isinstance(c0, dict) and isinstance(c0.get('viga'), dict):
        v0 = dict(c0['viga'])
        if 'cobrimento' not in v0:
            v0['cobrimento'] = (s.get('materials') or {}).get('cover_soil', COBRIMENTO_VIGA_PADRAO)
        e0 = v0.get('estribo')
        if isinstance(e0, dict) and isinstance(e0.get('ramos'), int) and e0['ramos'] not in VIGA_RAMOS:
            v0['estribo'] = dict(e0, ramos=2 if e0['ramos'] < 2 else 4)
        s = dict(s, cortina=dict(c0, viga=v0))
    # critérios ausentes ou antigos (z_fenda_max do 8.32, origem_Mk_Vk do 8.34, mola_coesivo e
    # deslocamento_nao_governa do 8.35, ...) recebem o padrão ATUAL pelo `_merge`, sem aviso; valor
    # gravado explicitamente continua valendo. Decisão do engenheiro (2026-10-28 02:39Z): "os
    # projetos anteriores foram apenas testes" (D-151; revê as migrações da D-144 e da D-146)
    s = _merge(dict(name=f'T{i + 1}', reinforcement=new_reinforcement(), foundation=new_foundation(),
                    drainage=new_drainage(), criteria=new_criteria(), cortina=new_cortina()), s)
    sec = s.get('section')
    if isinstance(sec, dict):
        sec = _merge(dict(tapered=False, key=new_key()), sec)
        if sec['tapered'] is False and 't_base' not in sec and 't_top' in sec:
            sec['t_base'] = sec['t_top']          # prismático: t_base = t_top
        s['section'] = sec
    s['soil'] = _merge(dict(gamma_sat=None, water_level=None, passive=False, h_front=0.0, layers=[]),
                       s.get('soil'))
    if isinstance(s['soil'], dict) and s['soil'].get('layers') is None:
        s['soil']['layers'] = []                  # null em arquivo = solo homogêneo
    s['materials'] = _merge(dict(concrete_weight=25.), s.get('materials'))
    if isinstance(s.get('reinforcement'), dict):
        if s['reinforcement'].get('key') is None:     # armadura do dente: opcional (D-41)
            s['reinforcement'].pop('key', None)
    # estacas (item 6.3a): arquivos antigos sem os campos novos — opcionais None (espaçamento
    # comum, capacidade não informada) e comprimento com o valor inicial 4,0 m (D-56)
    f = s.get('foundation')
    if isinstance(f, dict) and isinstance(f.get('piles'), dict):
        pl = f['piles']
        for k in PILE_OPTIONAL:
            pl.setdefault(k, None)
        if pl.get('length') is None:
            pl['length'] = PILE_LENGTH_DEFAULT
        # item 8.34a (D-148): medida informada ausente (arquivo anterior) = largura da base B
        if pl.get('informar') is None:
            pl['informar'] = 'B'
    # arquivo antigo sem solo de fundação: modo σadm (D-33)
    s['foundation_soil'] = _merge(new_foundation_soil(), s.get('foundation_soil',
                                                               new_foundation_soil()))
    # item 8.37a (D-153): `_fase` é chave INTERNA dos trechos derivados de uma fase (verificacao);
    # nunca vem de arquivo
    s.pop('_fase', None)
    s.pop('_perfil_offset', None)
    s.pop('_fase_muro', None)            # item 10.1: chave interna do trecho derivado de uma fase do muro
    if isinstance(s, dict) and not s.get('fases_muro'):
        s.pop('fases_muro', None)        # sem fases = sem a chave (o trecho fica igual ao de antes do 10.1)
    if isinstance(s.get('cortina'), dict) and isinstance(s['cortina'].get('fases'), list):
        s['cortina'] = dict(s['cortina'], fases=_normalizar_fases(s['cortina']['fases']))
        _expandir_linhas(s)
    if isinstance(s.get('cortina'), dict) and s.get('typology') != 'CORTINA' and ('solos' in s['cortina'] or 'perfil' in s['cortina']):
        # saiu da cortina: `soil` passa a ser o que a tela do muro edita, e não volta a ser sobrescrito
        s['cortina'] = {k: v for k, v in s['cortina'].items() if k not in ('solos', 'perfil')}
    if s.get('typology') == 'CORTINA' and isinstance(s.get('cortina'), dict) and s['cortina'].get('solos') and isinstance(s.get('soil'), dict):
        _aplicar_solos_perfil(s)
    return s


def _expandir_linhas(s):
    """Item 8.47a: o apoio com `linha` recebe cota, rigidez e pré-carga da linha de tirantes (1 = a primeira da lista); a validação recusa o que não fechar."""
    c = s['cortina']
    linhas = c.get('linhas_tirante')
    if not isinstance(linhas, list):
        return
    try:
        f = float(s['criteria']['cortina']['tirantes']['f_L_b'])
    except (KeyError, TypeError, ValueError):
        f = new_criteria_tirantes()['f_L_b']
    for fase in c['fases']:
        for a in (fase.get('apoios') if isinstance(fase, dict) and isinstance(fase.get('apoios'), list) else ()):
            k = a.get('linha') if isinstance(a, dict) else None
            if isinstance(k, int) and not isinstance(k, bool) and 1 <= k <= len(linhas):
                try:
                    a.update(tipo='tirante', cota=float(linhas[k - 1]['z']), rigidez=rigidez_linha(linhas[k - 1], f), pre_carga=pre_carga_linha(linhas[k - 1]))
                except (KeyError, TypeError, ValueError, ZeroDivisionError):
                    pass


def _normalizar_fases(fases):
    """Campos ausentes das fases (item 8.37a; D-153) recebem os padrões da especificação (P2.4/P2.5)
    conforme a fase seja final ou de construção; valores gravados (inclusive None explícito em
    `criterio_coesao`/`gamma_f` = "dos Critérios") ficam. Sem nenhuma `final` = true, a última é a
    final. Tipos errados ficam como estão — a validação (`_validate_fases`) rejeita."""
    if not all(isinstance(f, dict) for f in fases):
        return fases
    out = [copy.deepcopy(f) for f in fases]
    tem_final = any(f.get('final') is True for f in out)
    for k, f in enumerate(out):
        f.setdefault('nome', f'Fase {k + 1}')
        f.setdefault('final', (not tem_final) and k == len(out) - 1)
        fin = f['final'] is True
        f.setdefault('cota_escavacao', None)
        f.setdefault('descricao', None)          # item 8.56: texto executivo; vazio = o automático. Fora do cálculo
        f.setdefault('apoios', [])
        f.setdefault('tipo_empuxo', 'ativo')
        # item 8.76 (D-208, decisão do engenheiro de 2026-11-04): c' INTEIRO no ativo nas fases de construção e a final
        # com o `coesao_ativo` dos Critérios (ligado por padrão, D-163), como em serviço e no GEO5; a fração (0,5) e o
        # zero ficam como opções. Antes (P2.4): 'fracao' 0,5 na construção e 'zero' na final (`FASES_COESAO_876` False)
        if FASES_COESAO_876:
            # item 8.76b: a construção sem escolha (None) segue o padrão global dos Critérios da cortina
            # (`coesao_fases_construcao`, 'integral' por padrão) — `verificacao.segmento_fase`
            f.setdefault('criterio_coesao', None)
        else:
            f.setdefault('criterio_coesao', 'zero' if fin else 'fracao')
        f.setdefault('fracao_coesao',
                     FRACAO_COESAO_CONSTRUCAO if f['criterio_coesao'] == 'fracao' else None)
        # final: γf não informado = o dos Critérios (nunca rebaixado em silêncio — revisão do 8.37a,
        # D-153 hip. 5); construção: 1,3 (P2.5), com aviso se ficar abaixo dos Critérios
        f.setdefault('gamma_f', None if fin else GAMMA_F_CONSTRUCAO)
        f.setdefault('verificar_ELS', fin)
        # item 8.53a (D-183): None herda da etapa anterior; a primeira herda do trecho
        for k_ in ('na_contido', 'na_escavado', 'q'):
            f.setdefault(k_, None)
        if isinstance(f['apoios'], list):
            for a in f['apoios']:
                if isinstance(a, dict):
                    a.setdefault('rigidez', None)
                    a.setdefault('pre_carga', 0. if a.get('tipo') == 'tirante' else None)
    return out


def fases_trecho(segment):
    """Fases EFETIVAS do trecho CORTINA (item 8.37a; D-153): a lista `cortina.fases` validada ou,
    sem ela (ausente ou vazia), UMA fase "balanço" (`FASE_PADRAO`) que reproduz a análise atual.
    Cópias (não altera o trecho)."""
    fs = (segment.get('cortina') or {}).get('fases')
    out = copy.deepcopy(fs) if fs else [copy.deepcopy(FASE_PADRAO)]
    # item 8.53a (D-183): valores de cada etapa, com a herança resolvida
    c, so = segment.get('cortina') or {}, segment.get('soil') or {}
    atual = dict(na_contido=c.get('na_contido'), na_escavado=c.get('na_escavado'), q=so.get('q'))
    for f in out:
        for k in atual:
            if f.get(k) is not None:
                atual[k] = f[k]
        f['_ef'] = dict(atual)
    return out


# item 8.53d (D-183): `cortina.solos` [{name, gamma, gamma_sat, phi, c, mola}] e `cortina.perfil` [{ate (m, do topo; None na última: até o pé), solo (nome)}]. É o que a tela edita; `soil.layers` e γ, φ', c' de `soil` vêm deles, e o cálculo continua lendo `soil`
def solos_perfil(segment):
    """(solos, perfil) do trecho CORTINA: os guardados ou, sem eles, lidos das camadas ou do solo homogêneo. Camadas com os mesmos parâmetros viram um solo só. Cópias."""
    c, so = segment['cortina'], segment['soil']
    if c.get('solos'):
        return copy.deepcopy(c['solos']), copy.deepcopy(c['perfil'])
    chaves = ('gamma', 'gamma_sat', 'phi', 'c') + MOLA_CHAVES
    camadas = so.get('layers') or [{k: so[k] for k in chaves if so.get(k) is not None}]
    solos, perfil, z = [], [], 0.
    for i, k in enumerate(camadas):
        d = {a: v for a, v in k.items() if a not in ('name', 'thickness')}
        d.setdefault('gamma_sat', None)
        d.setdefault('c', 0.)
        igual = next((s for s in solos if {a: v for a, v in s.items() if a != 'name'} == d), None)
        if igual is None:
            nome = str(k.get('name') or f'Solo {len(solos) + 1}')
            while any(s['name'] == nome for s in solos):
                nome += "'"
            igual = dict(d, name=nome)
            solos.append(igual)
        z += float(k.get('thickness') or 0.)
        perfil.append(dict(ate=None if i == len(camadas) - 1 else round(z, 9), solo=igual['name']))
    return solos, perfil


def _aplicar_solos_perfil(s):
    """Valida `cortina.solos` e `perfil` e escreve `soil` a partir deles: uma camada só é o solo homogêneo. A última camada vai até o pé, qualquer que seja a espessura (D-162)."""
    w = f'Trecho {s.get("name", "")}: '
    c, so = s['cortina'], s['soil']
    solos, perfil = c.get('solos'), c.get('perfil')
    if not isinstance(solos, list) or not isinstance(perfil, list):
        raise ValueError(f'{w}solos e perfil: listas.')
    if not perfil:
        raise ValueError(f'{w}o perfil precisa de ao menos uma camada.')
    if len(perfil) > 20:
        raise ValueError(f'{w}perfil: no máximo 20 camadas.')
    por_nome = {}
    for k in solos:
        nome = k.get('name')
        if not isinstance(nome, str) or not nome.strip():
            raise ValueError(f'{w}todo solo precisa de um nome.')
        if nome in por_nome:
            raise ValueError(f'{w}solo "{nome}" repetido.')
        por_nome[nome] = k
        # mesmas regras das camadas (`_validate_layers`), para todo solo da tabela, mesmo fora do perfil
        wl = f'{w}solo "{nome}": '
        k.setdefault('c', 0.)
        k.setdefault('gamma_sat', None)
        number(k, 'gamma', 0, True, wl)
        number(k, 'phi', where=wl)
        number(k, 'c', 0, where=wl)
        if not 0 <= k['phi'] < 50:
            raise ValueError(f"{wl}φ' deve estar entre 0° (inclusive) e 50° (exclusive).")
        if k['phi'] == 0 and k['c'] <= 0:
            raise ValueError(f"{wl}com φ' = 0 (análise não drenada) informe a coesão c > 0.")
        if k['gamma_sat'] is not None:
            number(k, 'gamma_sat', 10, True, wl)
        _validate_mola(k, wl)
    camadas, z = [], 0.
    for i, k in enumerate(perfil):
        if k.get('solo') not in por_nome:
            raise ValueError(f'{w}camada {i + 1} do perfil: o solo "{k.get("solo")}" não está na tabela de solos.')
        ate = k.get('ate')
        ultima = i == len(perfil) - 1
        if ate is None and not ultima:
            raise ValueError(f'{w}perfil: só a última camada fica sem "até", porque vai até o pé.')
        if ate is not None and float(ate) <= z:
            raise ValueError(f'{w}perfil: as profundidades têm de crescer, de cima para baixo (camada {i + 1}).')
        e = 1. if ate is None else float(ate) - z
        camadas.append(dict({a: v for a, v in por_nome[k['solo']].items() if a != 'name'}, thickness=round(e, 9), name=k['solo']))
        z = z if ate is None else float(ate)
    prim = por_nome[perfil[0]['solo']]
    for a in MOLA_CHAVES:
        so.pop(a, None)
    so.update(gamma=prim.get('gamma'), phi=prim.get('phi'), c=prim.get('c') or 0.)
    if len(perfil) == 1:
        so.update({a: prim[a] for a in MOLA_CHAVES if prim.get(a) is not None})
    so['layers'] = [] if len(perfil) == 1 else camadas
    so['gamma_sat'] = next((por_nome[k['solo']]['gamma_sat'] for k in perfil if por_nome[k['solo']].get('gamma_sat') is not None), None)
    tem_na = c.get('na_contido') is not None or c.get('na_escavado') is not None or any(
        f.get('na_contido') is not None or f.get('na_escavado') is not None for f in c.get('fases') or () if isinstance(f, dict))
    if tem_na:
        for k in perfil:
            if por_nome[k['solo']].get('gamma_sat') is None:       # sem cair no γsat de outro solo (`pressoes.camadas_trecho`)
                raise ValueError(f'{w}com NA, informe γsat do solo "{k["solo"]}".')


# item 8.53e (D-183): cota do topo como dado do trecho. O que o estado guarda em cota acompanha, e as profundidades ficam
def mudar_topo_cortina(segment, topo):
    """Passa a cota do topo do terreno contido para `topo`, no lugar."""
    d = float(topo) - cota_topo_cortina(segment)
    c = segment['cortina']
    segment['base_level'] = round(segment['base_level'] + d, 9)
    alvos = [c, c.get('vedacao') or {}] + [f for f in c.get('fases') or ()]
    for bloco in alvos:
        for k in ('na_contido', 'na_escavado', 'arrasamento', 'cota_fim', 'cota_inicio'):
            if bloco.get(k) is not None:
                bloco[k] = round(bloco[k] + d, 9)


def mudar_H_cortina(segment, H):
    """H novo com o topo parado: é o fundo que desce, e o que estava nele vai junto: NA escavado, inclusive das fases, e fim da vedação. Parados, a água ficaria acima do fundo sem ninguém pedir (Md 17 % menor no caso da revisão). A fase final vai até o fundo."""
    topo = cota_topo_cortina(segment)
    c = segment['cortina']
    fundo0, H0 = segment['base_level'], c['H']
    fundo = round(topo - float(H), 9)
    c['H'] = float(H)
    segment['base_level'] = fundo
    for bloco, k in [(c, 'na_escavado'), (c.get('vedacao') or {}, 'cota_fim')] + [(f, 'na_escavado') for f in c.get('fases') or ()]:
        if bloco.get(k) is not None and abs(bloco[k] - fundo0) <= TOL:
            bloco[k] = fundo
    for f in c.get('fases') or ():
        if f.get('final') and f.get('cota_escavacao') is not None and abs(f['cota_escavacao'] - H0) <= TOL:
            f['cota_escavacao'] = None


def com_etapa_final(segment):
    """Cópia do trecho CORTINA com o NA e a sobrecarga da etapa final (item 8.53a), para o que olha a obra pronta: pé do trecho e estabilidade do talude. Sem fases, o próprio trecho."""
    if not (segment.get('cortina') or {}).get('fases'):
        return segment
    fs = fases_trecho(segment)
    ef = next((f for f in fs if f.get('final')), fs[-1])['_ef']
    s = copy.deepcopy(segment)
    s['cortina']['na_contido'], s['cortina']['na_escavado'] = ef['na_contido'], ef['na_escavado']
    s['soil']['q'] = ef['q']
    return s


def _validate_segment(s, w):
    text(s, 'name', where=w)
    if s.get('typology') not in TYPOLOGIES:
        raise ValueError(f'{w}tipologia inválida (use L-INT, L-EXT ou CORTINA; estacas da fundação do '
                         f'muro são escolhidas em Fundação).')
    if s.get('fill_side') not in FILL_SIDES:
        raise ValueError(f'{w}lado do aterro inválido (left = esquerda, right = direita do sentido do segmento).')
    number(s, 'base_level', where=w)

    # --- seção
    sec = block(s, 'section', w)
    ws = w + 'seção: '
    for k in ('wall_height', 't_top', 't_base', 'base_height', 'B'):
        number(sec, k, 0, True, ws)
    number(sec, 'a', 0, where=ws)
    boolean(sec, 'tapered', ws)
    H, tt, tb, hb, B, a = (sec[k] for k in ('wall_height', 't_top', 't_base', 'base_height', 'B', 'a'))
    if sec['tapered']:
        if tt > tb + TOL:
            raise ValueError(f'{ws}fuste trapezoidal exige t_top <= t_base.')
    elif abs(tt - tb) > TOL:
        raise ValueError(f'{ws}fuste prismático exige t_base = t_top (ligue "fuste trapezoidal" para variar).')
    if hb >= H - TOL:
        raise ValueError(f'{ws}a altura da base h deve ser menor que a altura do muro h_muro.')
    if a + tb > B + TOL:
        raise ValueError(f'{ws}o fuste sai da base: a + t_base = {a + tb:.3f} m > B = {B:.3f} m.')
    if s['typology'] == 'L-INT' and a + tb >= B - 1e-6:
        raise ValueError(f'{ws}L-INT exige talão sob o aterro: a + t_base deve ser menor que B '
                         f'(talão = B - a - t_base > 0).')
    if s['typology'] == 'L-EXT' and abs(a + tb - B) > 1e-6:
        raise ValueError(f'{ws}L-EXT (divisa) não tem talão sob o vizinho: exige a + t_base = B '
                         f'(a = {B - tb:.3f} m).')
    key = block(sec, 'key', ws)
    wk = ws + 'dente: '
    boolean(key, 'enabled', wk)
    for k in ('width', 'height', 'position'):
        number(key, k, 0, where=wk)
    if key['enabled']:
        number(key, 'width', 0, True, wk); number(key, 'height', 0, True, wk)
        if key['position'] + key['width'] > B + TOL:
            raise ValueError(f'{wk}o dente sai da base (position + width > B).')

    if s.get('estabilidade') is not None:
        _validar_estabilidade(s['estabilidade'], w)
    _validar_contrafortes(s, sec, ws)
    if sec.get('empuxo_haste', 'ativo') not in ('ativo', 'repouso'):
        raise ValueError(f"{ws}empuxo na haste: 'ativo' ou 'repouso'.")
    tv = block(sec, 'travamento', ws)
    boolean(tv, 'enabled', f'{ws}travamento: ')
    if tv.get('empuxo') not in ('repouso', 'ativo') or tv.get('sequencia') not in ('reaterro_apos', 'reaterro_antes'):
        raise ValueError(f"{ws}travamento: empuxo 'repouso' ou 'ativo'; sequência 'reaterro_apos' ou 'reaterro_antes'.")
    if tv.get('y') is not None:
        number(tv, 'y', 0, True, f'{ws}travamento: ')
        if tv['enabled'] and not hb + TOL < tv['y'] <= H + TOL:
            raise ValueError(f'{ws}travamento: a cota do apoio deve ficar acima da base e até o topo da haste.')

    # --- solo e cargas
    so = block(s, 'soil', w)
    wso = w + 'solo: '
    number(so, 'h_soil', 0, True, wso); number(so, 'gamma', 0, True, wso)
    number(so, 'phi', where=wso); number(so, 'c', 0, where=wso)
    number(so, 'delta', 0, where=wso); number(so, 'beta', 0, where=wso); number(so, 'q', 0, where=wso)
    number(so, 'h_front', 0, where=wso)
    if not 0 <= so['phi'] < 50:
        raise ValueError(f"{wso}φ' deve estar entre 0° (inclusive) e 50° (exclusive).")
    if so['phi'] == 0 and so['c'] <= 0:
        # φ' = 0 só faz sentido em análise não drenada de argila (resistência = c > 0)
        raise ValueError(f"{wso}com φ' = 0 (análise não drenada) informe a coesão c > 0.")
    if so['delta'] > so['phi'] + TOL:
        raise ValueError(f"{wso}δ (atrito solo-muro) não pode passar de φ'.")
    if so['beta'] > so['phi'] + TOL:
        # Rankine/Coulomb: Ka só é real para β <= φ' (Das, Fundamentos de Engenharia Geotécnica)
        raise ValueError(f"{wso}inclinação do terrapleno β não pode passar de φ'.")
    if so['h_soil'] > H + TOL:
        raise ValueError(f'{wso}h_solo não pode passar da altura do muro.')
    if so['h_front'] > H + TOL:
        raise ValueError(f'{wso}altura do solo à frente não pode passar da altura do muro.')
    boolean(so, 'passive', wso)
    _derivar_do_perfil(s, wso)          # item 8.66: camadas do aterro e solo de fundação a partir do perfil (antes do NA)
    if so['gamma_sat'] is not None:
        number(so, 'gamma_sat', 0, True, wso)
    if so['water_level'] is not None:
        number(so, 'water_level', 0, where=wso)
        if so['water_level'] > so['h_soil'] + TOL:
            raise ValueError(f'{wso}o nível d\'água não pode ficar acima do solo arrimado (h_solo).')
        if so['gamma_sat'] is None and not so.get('layers'):
            raise ValueError(f'{wso}com nível d\'água, informe γsat.')
    _validate_mola(so, wso)
    _validate_layers(so, wso, cortina=s.get('typology') == 'CORTINA')
    # item 8.57: furo e proposta da importação do laudo, opcionais; só a origem dos valores (D-190)
    if s.get('sondagem') is not None:
        from estructo.fundacoes.cortinas.motor.sondagem_projeto import validar_bloco
        validar_bloco(s['sondagem'], wso)

    # --- materiais
    m = block(s, 'materials', w)
    wm = w + 'materiais: '
    number(m, 'fck', 0, True, wm); number(m, 'fyk', 0, True, wm)
    number(m, 'gamma_c', 1, where=wm); number(m, 'gamma_s', 1, where=wm)
    number(m, 'cover_soil', 0, True, wm); number(m, 'cover_free', 0, True, wm)
    number(m, 'concrete_weight', 0, True, wm)
    caa = m.get('exposure_class')
    if caa not in EXPOSURE_CLASSES:
        raise ValueError(f'{wm}classe de agressividade ambiental deve ser I, II, III ou IV.')
    if not 20 <= m['fck'] <= 90:
        raise ValueError(f'{wm}fck: domínio da NBR 6118 é C20 a C90.')
    if m['fck'] < FCK_MIN[caa]:
        raise ValueError(f'{wm}CAA {caa} exige concreto >= C{FCK_MIN[caa]:g} (NBR 6118:2026, Tab. 7.1).')
    if m['fyk'] not in FYK_VALUES:
        raise ValueError(f'{wm}fyk deve ser 250, 500 ou 600 MPa (CA-25, CA-50, CA-60).')
    if m['cover_soil'] < COVER_MIN_SOIL[caa] - TOL or m['cover_free'] < COVER_MIN_FREE[caa] - TOL:
        raise ValueError(f'{wm}cobrimento abaixo do mínimo da NBR 6118:2026 Tab. 7.2 para CAA {caa} '
                         f'(contato com o solo {COVER_MIN_SOIL[caa] * 1000:g} mm, '
                         f'face livre {COVER_MIN_FREE[caa] * 1000:g} mm).')
    if m['cover_soil'] + m['cover_free'] >= tt - TOL:
        raise ValueError(f'{wm}os cobrimentos não cabem na espessura do topo do fuste.')
    if 2 * m['cover_soil'] >= hb - TOL:
        raise ValueError(f'{wm}os cobrimentos não cabem na altura da base.')

    # --- armadura
    r = block(s, 'reinforcement', w)
    for k in REINFORCEMENT_POSITIONS:
        wr = f'{w}armadura {k}: '
        bar = block(r, k, wr)
        number(bar, 'diameter', 0, True, wr); number(bar, 'spacing', 0, True, wr)
        if bar['diameter'] not in BITOLAS:
            raise ValueError(f'{wr}Ø comercial em mm ({", ".join(f"{b:g}" for b in BITOLAS)}; NBR 7480).')
    # item 8.59: estado de cada posição — True automática, False informada; ausente (arquivo de antes do 8.59) = informada
    aa = s.setdefault('armadura_auto', {p: False for p in REINFORCEMENT_POSITIONS})
    grupos_auto = REINFORCEMENT_POSITIONS + ('bloco_estribo',)
    if not isinstance(aa, dict) or set(aa) - set(grupos_auto):
        raise ValueError(f'{w}armadura_auto: {{posição: true/false}} das posições {", ".join(grupos_auto)}.')
    for k in grupos_auto:
        aa.setdefault(k, False)
        if type(aa[k]) is not bool:
            raise ValueError(f'{w}armadura_auto.{k}: true (automática) ou false (informada).')
    # item 8.77: posição dos rótulos arrastados na figura da armadura {"N|região": [x, y]} (m, coordenadas da seção);
    # ausente = posição automática (sem padrão gravado: o projeto sem rótulos movidos não muda)
    ro = s.get('rotulos_armadura')
    if ro is not None:
        if not isinstance(ro, dict):
            raise ValueError(f'{w}rotulos_armadura: {{"N|região": [x, y]}}.')
        for k, v in ro.items():
            if not isinstance(k, str) or not isinstance(v, (list, tuple)) or len(v) != 2 \
                    or not all(isinstance(c, (int, float)) and not isinstance(c, bool) and math.isfinite(c) for c in v):
                raise ValueError(f'{w}rotulos_armadura.{k}: [x, y] em m.')
            ro[k] = [float(v[0]), float(v[1])]
    # item 8.60 (D-193): estribo do bloco sobre estacas {diameter, spacing, ramos}; sem ele, o de antes (distribuição, 2 ramos)
    if r.get('bloco_estribo') is not None:
        wr = f'{w}armadura bloco_estribo: '
        bar = block(r, 'bloco_estribo', wr)
        number(bar, 'diameter', 0, True, wr); number(bar, 'spacing', 0, True, wr)
        if bar['diameter'] not in BITOLAS:
            raise ValueError(f'{wr}Ø comercial em mm ({", ".join(f"{b:g}" for b in BITOLAS)}; NBR 7480).')
        bar.setdefault('ramos', 2)
        if isinstance(bar['ramos'], bool) or not isinstance(bar['ramos'], (int, float)) or bar['ramos'] != int(bar['ramos']) \
                or int(bar['ramos']) < 2 or int(bar['ramos']) % 2 or int(bar['ramos']) > 16:
            raise ValueError(f'{wr}ramos: número par de 2 a 16.')
        bar['ramos'] = int(bar['ramos'])
    elif (s.get('foundation') or {}).get('type') == 'piles':
        d_ = r['distribution']
        r['bloco_estribo'] = dict(diameter=d_['diameter'], spacing=d_['spacing'], ramos=2)    # o de antes, editável
    if r.get('key') is not None:                  # armadura do dente (opcional, D-41)
        wr = f'{w}armadura key (dente): '
        bar = block(r, 'key', wr)
        number(bar, 'diameter', 0, True, wr); number(bar, 'spacing', 0, True, wr)
        if bar['diameter'] not in BITOLAS:
            raise ValueError(f'{wr}Ø comercial em mm ({", ".join(f"{b:g}" for b in BITOLAS)}; NBR 7480).')

    # --- fundação
    f = block(s, 'foundation', w)
    wf = w + 'fundação: '
    if f.get('type') not in FOUNDATION_TYPES:
        raise ValueError(f'{wf}tipo deve ser direct (sapata corrida) ou piles (estacas).')
    if f['type'] == 'direct':
        # σadm obrigatória no modo 'sigma_adm'; no modo 'parameters' a verificação é a capacidade
        # de carga com FS e σadm fica opcional (None = não informada; item 4.10b, D-33)
        fso = s.get('foundation_soil')
        modo = fso.get('mode') if isinstance(fso, dict) else None
        if so.get('sigma_adm') is None and modo != 'parameters':
            raise ValueError(f'{wso}sigma_adm: fundação direta no modo σadm exige a tensão '
                             f'admissível σadm (ou preencha γ e φ\' da camada de fundação, em Solo e cargas).')
        if so.get('sigma_adm') is not None:
            number(so, 'sigma_adm', 0, True, wso)
        if f.get('piles') is not None and not isinstance(f['piles'], dict):
            raise ValueError(f'{wf}piles: objeto ou null.')
    else:
        if so.get('sigma_adm') is not None:
            number(so, 'sigma_adm', 0, True, wso)
        pl = f.get('piles')
        if not isinstance(pl, dict):
            raise ValueError(f'{wf}com estacas, informe os dados das estacas.')
        wp = w + 'estacas: '
        text(pl, 'kind', where=wp)
        # regras de geometria e capacidades: as MESMAS de murocalc.estacas (dados_estacas e
        # capacidades_estacas), uma só implementação (item 6.3a). Geometria: Ø > 0; espaçamento
        # de cada linha > 0 e >= Ø; eixos derivados pela folga de 0,10 m com e = B − Ø − 0,20 >= Ø
        # (item 8.34a, D-148: e >= 2,5·Ø é verificação — arquivo que viola abre "Não atende" — e
        # regra de entrada da tela); comprimento > 0.
        # Capacidades ADMISSÍVEIS por estaca (já com o FS do projeto geotécnico), comparadas com
        # a combinação característica — NBR 6122:2022 (decisão do engenheiro, D-54); None = não
        # informada (D-12); compressão > 0, tração e horizontal >= 0.
        from estructo.fundacoes.cortinas.motor import estacas as _EST          # import local: estacas não importa project
        try:
            g = _EST.geometria_estacas(pl, B)
            _EST.capacidades_estacas(s)
        except ValueError as exc:
            raise ValueError(f'{wp}{exc}') from None
        if pl.get('informar', 'B') not in PILE_INFORMAR:
            raise ValueError(f"{wp}informar deve ser 'B' (largura da base) ou 'e' (distância entre eixos).")
        # eixos derivados (D-148): o x gravado (arquivo anterior ou candidato da tela com B/Ø novos)
        # é reescrito pela regra da folga de 0,10 m; B gravado é mantido
        pl['x_front'], pl['x_back'] = g['x_front'], g['x_back']
        for k in ('diameter', 'spacing', 'x_front', 'x_back', 'length', *PILE_OPTIONAL):
            if pl.get(k) is not None:
                number(pl, k, where=wp)           # limite de magnitude das entradas (1e9)
        # `capacity_basis` (natureza das capacidades, existiu só no 6.2a): a capacidade é sempre
        # admissível (D-54) — arquivos antigos com o campo são aceitos e o campo é removido
        pl.pop('capacity_basis', None)

    _validate_foundation_soil(s, w)

    # --- drenagem
    d = block(s, 'drainage', w)
    wd = w + 'drenagem: '
    if d.get('situacao') not in SITUACOES_DRENAGEM:
        raise ValueError(f'{wd}situação deve ser "aterro" ou "corte".')
    wh = block(d, 'weep_holes', wd)
    boolean(wh, 'enabled', wd + 'barbacãs: ')
    number(wh, 'diameter', 0, True, wd + 'barbacãs: '); number(wh, 'spacing', 0, True, wd + 'barbacãs: ')
    bd = block(d, 'back_drain', wd)
    boolean(bd, 'enabled', wd + 'dreno do tardoz: '); boolean(bd, 'sand_filter', wd + 'dreno do tardoz: ')
    number(bd, 'thickness', 0, True, wd + 'dreno do tardoz: ')
    number(bd, 'top_gap', 0, where=wd + 'dreno do tardoz: ')
    if bd['sand_filter']:
        number(bd, 'sand_thickness', 0, True, wd + 'dreno do tardoz: espessura da areia: ')
    else:
        number(bd, 'sand_thickness', 0, where=wd + 'dreno do tardoz: espessura da areia: ')
    if bd['top_gap'] >= H - TOL:
        raise ValueError(f'{wd}a folga do dreno abaixo do topo deve ser menor que a altura do muro.')
    fd = block(d, 'bottom_drain', wd)
    boolean(fd, 'enabled', wd + 'dreno de fundo: ')
    number(fd, 'pipe_diameter', 0, True, wd + 'dreno de fundo: ')
    number(fd, 'gravel', 0, True, wd + 'dreno de fundo: ')
    boolean(d, 'waterproofing', wd)
    # manta geocomposta (D-14/D-25): gramatura obrigatória (> 0) só com a manta ligada
    gt = block(d, 'geotextile', wd)
    wg = wd + 'manta geocomposta: '
    boolean(gt, 'enabled', wg)
    if gt['enabled'] and gt.get('weight_gm2') is None:
        raise ValueError(f'{wg}informe a gramatura (g/m²) para ligar a manta '
                         f'(dado do projeto/fornecedor; sem valor inicial).')
    if gt.get('weight_gm2') is not None:
        number(gt, 'weight_gm2', 0, True, wg + 'gramatura (g/m²): ')
    # transpasse (D-25, decisão de 2026-10-22): None = não informado; >= 0; com transpasse > 0 a
    # largura do rolo é obrigatória e maior que o transpasse (cada pano cobre W − o)
    if gt.get('overlap') is not None:
        number(gt, 'overlap', 0, False, wg + 'transpasse (m): ')
    if gt.get('roll_width') is not None:
        number(gt, 'roll_width', 0, True, wg + 'largura do rolo (m): ')
    if (gt.get('overlap') or 0) > 0:
        if gt.get('roll_width') is None:
            raise ValueError(f'{wg}com transpasse, informe a largura do rolo (m) — dado do '
                             f'fornecedor; sem valor inicial.')
        if gt['roll_width'] <= gt['overlap'] + TOL:
            raise ValueError(f'{wg}a largura do rolo deve ser maior que o transpasse.')

    # --- critérios
    c = block(s, 'criteria', w)
    wc = w + 'critérios: '
    if c.get('method') not in METHODS:
        raise ValueError(f'{wc}método de empuxo deve ser Rankine ou Coulomb.')
    for k, nome in (('fs_overturning', 'tombamento'), ('fs_sliding', 'deslizamento'),
                    ('fs_bearing', 'capacidade de carga')):
        number(c, k, where=wc)
        if c[k] <= 1:
            raise ValueError(f'{wc}FS de {nome} deve ser maior que 1.')
    number(c, 'e_max_ratio', 0, True, wc)
    if c['e_max_ratio'] >= 0.5:
        raise ValueError(f'{wc}e/B máximo deve ser menor que 0,5 (resultante dentro da base).')
    # combinações (item 4.5, D-34): γ desfavorável >= 1; 0 <= γ favorável <= γ desfavorável;
    # 0 <= ψ2 <= ψ1 <= 1 (NBR 8681:2003; NBR 6118:2026, Tab. 11.1 e 11.2)
    for k, nome in (('gamma_g', 'γg'), ('gamma_earth', 'γ do empuxo'), ('gamma_q', 'γq'),
                    ('gamma_water', 'γ da água')):
        number(c, k, where=wc)
        if c[k] < 1:
            raise ValueError(f'{wc}{nome} (desfavorável) deve ser >= 1.')
    for k, kd, nome in (('gamma_g_fav', 'gamma_g', 'γg favorável'),
                        ('gamma_earth_fav', 'gamma_earth', 'γ favorável do empuxo'),
                        ('gamma_water_fav', 'gamma_water', 'γ favorável da água')):
        number(c, k, 0, where=wc)
        if c[k] > c[kd] + TOL:
            raise ValueError(f'{wc}{nome} não pode passar do desfavorável.')
    for k in ('psi1', 'psi2'):
        number(c, k, 0, where=wc)
        if c[k] > 1:
            raise ValueError(f'{wc}ψ deve estar entre 0 e 1.')
    if c['psi2'] > c['psi1'] + TOL:
        raise ValueError(f'{wc}ψ2 (quase permanente) não pode passar de ψ1 (frequente).')
    # aviso de canto agudo na planta (D-21): 0° <= θ <= 90°
    number(c, 'acute_angle_min', where=wc)
    lo, hi = ACUTE_ANGLE_RANGE
    if not lo <= c['acute_angle_min'] <= hi:
        raise ValueError(f'{wc}limite do ângulo agudo da planta deve estar entre {lo:.0f}° e {hi:.0f}° '
                         f'(0° desliga o aviso).')
    # item 8.74 (D-206): c' no ativo do muro em L e a MEFP (kPa/m, >= 0; 0 = sem)
    if not isinstance(c.get('coesao_ativo_muro'), bool):
        raise ValueError(f"{wc}c' no empuxo ativo do muro: sim ou não.")
    number(c, 'mefp_muro', 0, where=wc)
    _validate_criteria_cortina(c, wc)

    # --- cortina (Fase 8): bloco presente em todo trecho, validado a fundo só no trecho CORTINA
    block(s, 'cortina', w)
    if s['typology'] == 'CORTINA':
        _validate_cortina(s, w)
    else:
        # item 10.1 (D-215): fases do muro em L (murocalc/fases.py); a cortina tem as suas (cortina.fases)
        from estructo.fundacoes.cortinas.motor.fases import validar_fases
        validar_fases(s, w)


def _validate_foundation_soil(s, w):
    """Solo de fundação (D-33): modo e parâmetros. No modo 'parameters' γ, φ' e c' são
    obrigatórios; valores informados são validados em qualquer modo. φ' em [0°, 50°) e φ' = 0 só
    com c' > 0 (mesmas regras do aterro); γsat > γw = 10 kN/m³ (D-29)."""
    fs = block(s, 'foundation_soil', w)
    wf = w + 'solo de fundação: '
    if fs.get('mode') not in FOUNDATION_SOIL_MODES:
        raise ValueError(f"{wf}modo deve ser sigma_adm (tensão admissível) ou parameters "
                         f"(c', φ', γ).")
    if fs['mode'] == 'parameters':
        for k, nome in (('gamma', 'γ'), ('phi', "φ'"), ('c', "c'")):
            if fs.get(k) is None:
                raise ValueError(f'{wf}no modo por parâmetros informe {nome}.')
    for k in ('gamma', 'gamma_front'):
        if fs.get(k) is not None:
            number(fs, k, 0, True, wf)
    if fs.get('gamma_sat') is not None:
        number(fs, 'gamma_sat', 10, True, wf)
    if fs.get('c') is not None:
        number(fs, 'c', 0, where=wf)
    for k in ('phi', 'phi_front'):
        if fs.get(k) is not None:
            number(fs, k, where=wf)
            if not 0 <= fs[k] < 50:
                raise ValueError(f"{wf}φ' deve estar entre 0° (inclusive) e 50° (exclusive).")
    if fs.get('phi') == 0 and not (fs.get('c') or 0) > 0:
        raise ValueError(f"{wf}com φ' = 0 (análise não drenada) informe a coesão c > 0.")


def inteiro(obj, key, lower, where=''):
    """Inteiro (não booleano) >= lower."""
    v = obj.get(key) if isinstance(obj, dict) else None
    if isinstance(v, bool) or not isinstance(v, int) or v < lower or v > 10_000:
        raise ValueError(f'{where}{key}: informe um número inteiro >= {lower}.')
    return v


def _bitola(obj, key, where):
    number(obj, key, 0, True, where)
    if obj[key] not in BITOLAS:
        raise ValueError(f'{where}{key}: Ø comercial em mm ({", ".join(f"{b:g}" for b in BITOLAS)}; '
                         f'NBR 7480).')
    return obj[key]


def _validate_criteria_cortina(c, wc):
    """Critérios da cortina (`criteria['cortina']`, D-65..D-79). Validados em todo trecho (o
    bloco existe sempre e os padrões são válidos)."""
    k = block(c, 'cortina', wc)
    w = wc + 'cortina: '
    k.setdefault('coesao_fases_construcao', 'integral')          # item 8.76b (D-208)
    if k['coesao_fases_construcao'] not in COESAO_FASES_CONSTRUCAO:
        raise ValueError(f"{w}c' nas fases de construção: 'integral', 'fracao' ou 'zero'.")
    if k.get('metodo_ficha') not in METODOS_FICHA:
        raise ValueError(f'{w}método da ficha deve ser maior (dos dois), completo ou blum (D-65).')
    if k.get('seguranca') not in SEGURANCA_FICHA:
        raise ValueError(f'{w}forma de segurança da ficha deve ser Fp (FS sobre o passivo), '
                         f'gamma_ficha (γ sobre a ficha) (D-66) ou EC7_DA1_C2 (D-164).')
    for kk, nome in (('Fp', 'Fp (FS sobre o passivo)'), ('gamma_ficha', 'γ da ficha'),
                     ('fs_hidraulica', 'FS da ruptura hidráulica de fundo')):
        number(k, kk, where=w)
        if k[kk] < 1:
            raise ValueError(f'{w}{nome} deve ser >= 1.')
    boolean(k, 'sobreescavacao', w); boolean(k, 'coesao_ativo', w)
    # item 8.32 (D-144): MEFP True / False (arquivos antigos, mesmo significado) ou 'se_coesivo'
    if not any(k.get('mefp') is m or (isinstance(m, str) and k.get('mefp') == m) for m in MEFP_MODOS):
        raise ValueError(f"{w}mefp: pressão mínima de fluido equivalente ligada (true), desligada "
                         f"(false) ou 'se_coesivo' (nas camadas com c' > 0; D-144).")
    if k.get('z_fenda_max') not in Z_FENDA_MAX:
        raise ValueError(f"{w}z_fenda_max: água nas fendas de tração até z_c ('ate_zc'), até o fundo "
                         f"de cálculo ('ate_H'), até um valor ('valor') ou sem água ('sem_agua') "
                         f"(D-144).")
    if k.get('origem_Mk_Vk') not in ORIGEM_MK_VK:
        raise ValueError(f"{w}origem_Mk_Vk: origem de Mk/Vk 'A' (maior entre o equilíbrio com Fp e o "
                         f"passivo pleno), 'B' (passivo pleno, equilíbrio-limite) ou 'C' (ações × γf com "
                         f"passivo pleno, EC7 DA1-C1) (D-146).")
    if k.get('mola_coesivo') not in MOLA_COESIVO:
        raise ValueError(f"{w}mola_coesivo: mola de Winkler em camada com c' > 0 pelo φ' ('phi') ou de "
                         f"argila mole, nh 271 kN/m³ ('argila_mole') (D-147).")
    boolean(k, 'deslocamento_nao_governa', w)
    if k.get('deslocamento_metodo') not in DESLOCAMENTO_METODOS:
        raise ValueError(f"{w}deslocamento_metodo: δ adotado só da viga sobre molas ('viga_molas') ou o "
                         f"maior entre o balanço e a viga sobre molas ('maior') (item 8.37e, D-155).")
    tr = block(k, 'tirantes', w)
    wt = f'{w}tirantes: '
    for kk in new_criteria_tirantes():
        number(tr, kk, 0, kk != 'f_L_b', wt)
    if tr['f_L_b'] > 1 or tr['aco_fator'] > 1:
        raise ValueError(f'{wt}f_L_b e aco_fator devem ficar entre 0 e 1.')
    tl = block(k, 'talude', w)
    if tl.get('nivel_vidas') not in NIVEIS_SEGURANCA or tl.get('nivel_danos') not in NIVEIS_SEGURANCA:
        raise ValueError(f"{w}talude: nível de segurança 'alto', 'medio' ou 'baixo' (NBR 11682:2009, Tabelas 1 e 2).")
    boolean(tl, 'variabilidade', f'{w}talude: ')
    number(tl, 'fs_provisoria_tirantes', 0, True, f'{w}talude: ')
    k.setdefault('alivio_escavado', False)      # D-191
    boolean(k, 'alivio_escavado', w)
    if k.get('molas_contido', 'repouso') not in ('repouso', 'ativo'):
        raise ValueError(f"{w}molas_contido: 'repouso' (molas dos dois lados) ou 'ativo'.")
    if k.get('molas_apoios') not in MOLAS_APOIOS:
        raise ValueError(f"{w}molas_apoios: molas do solo nas fases com apoios elastoplásticas "
                         f"('patamar') ou lineares ('lineares') (item 8.37b).")
    if k.get('agua_fenda_camadas') not in AGUA_FENDA_CAMADAS:
        raise ValueError(f"{w}agua_fenda_camadas: água na fenda só nas camadas não drenadas ('nao_drenadas') "
                         f"ou em todas ('todas').")
    if k['z_fenda_max'] == 'valor':
        number(k, 'z_fenda_max_valor', 0, True, w)
    elif k.get('z_fenda_max_valor') is not None:
        number(k, 'z_fenda_max_valor', 0, True, w)
    number(k, 'sobreescavacao_fracao', 0, where=w)
    if k['sobreescavacao_fracao'] > 1:
        raise ValueError(f'{w}fração de sobreescavação deve estar entre 0 e 1 (padrão 0,10 = 10 % de H; D-76).')
    number(k, 'sobreescavacao_max', 0, where=w)
    number(k, 'mefp_gamma', 0, where=w)
    number(k, 'desloc_limite', 0, True, w)
    if k['desloc_limite'] >= 1:
        raise ValueError(f'{w}deslocamento limite é uma fração de H menor que 1 (padrão 1/200; D-77).')
    number(k, 'EI_fator', 0, True, w)
    if k['EI_fator'] > 1:
        raise ValueError(f'{w}fator de redução de EI deve estar entre 0 (exclusive) e 1 (padrão 0,7; D-77).')
    number(k, 'tolerancia_verticalidade', 0, where=w)
    if k['tolerancia_verticalidade'] > 0.1:
        raise ValueError(f'{w}tolerância de verticalidade deve estar entre 0 e 0,10 (padrão 0,01 = 1 %; D-70).')
    # vão livre sem vedação (D-69, D-138): absoluto (m) opcional; sem ele, fração de D
    if k.get('vao_livre_sem_vedacao') is not None:
        number(k, 'vao_livre_sem_vedacao', 0, where=w)
    number(k, 'vao_livre_fracao_D', 0, where=w)
    if k['vao_livre_fracao_D'] > 10:
        raise ValueError(f'{w}vão livre sem vedação como fração de D deve estar entre 0 e 10 '
                         f'(padrão 0,3·D; D-69).')
    number(k, 'rho_max_sugestao', 0, True, w)
    number(k, 'phi_max_sugestao', 0, True, w)
    if not any(abs(k['phi_max_sugestao'] - b) < 1e-9 for b in BITOLAS_SUGESTAO_ESTACA):
        raise ValueError(f'{w}bitola máxima da armadura sugerida deve ser uma de '
                         f'{", ".join(f"{b:g}".replace(".", ",") for b in BITOLAS_SUGESTAO_ESTACA)} '
                         f'mm (padrão 20 mm; D-141).')
    # None ou 0 = desligado (só a regra de pilar da NBR 6118, 18.4.2.2) — D-140
    if k.get('espacamento_livre_min_estaca') is not None:
        number(k, 'espacamento_livre_min_estaca', 0, where=w)
    if (k.get('espacamento_livre_min_estaca') or 0) > 0.30:
        raise ValueError(f'{w}espaçamento livre mínimo entre barras da estaca deve estar entre 0 e '
                         f'0,30 m (padrão 0,07 m — decisão do engenheiro, D-155; D-140).')
    # item 8.33 (D-145): limite de introdução da armadura (nota a da Tab. 4 da NBR 6122:2022), m
    number(k, 'comprimento_introducao_armadura', 0, True, w)
    if k['rho_max_sugestao'] > 0.08:
        raise ValueError(f'{w}taxa máxima da armadura sugerida deve estar entre 0 (exclusive) e 0,08 '
                         f'(padrão 0,02 = 2 %; a verificação usa 4 %, 8 % nas emendas — D-139).')
    if k.get('delta_passivo') not in DELTA_PASSIVO:
        raise ValueError(f"{w}passivo deve ser rankine (δ = 0) ou coulomb_phi3 (δ <= φ'/3) (D-79).")
    if k.get('passivo_3d') not in PASSIVO_3D:
        raise ValueError(f'{w}ganho 3D do passivo das espaçadas deve ser weissenbach (largura efetiva '
                         f'de Weißenbach, EAB R 14, limitada a s) ou nenhum (passivo na largura D) '
                         f'(D-68, D-89).')


def _validate_cortina(s, w):
    """Bloco `cortina` de um trecho CORTINA (item 8.1). Regras:
    - terreno contido horizontal: soil.beta = 0 (item 8.3; D-86);
    - D > 0, s > 0, H > 0; ESPACADA s > D (vão livre s − D > 0); JUSTAPOSTA s >= D (tangentes);
      SECANTE e = (D + Dp)/2 − s > 0 (sobreposição) e 2·s >= max(D, Dp) (secundárias a 2·s não
      se cortam; D-84);
    - ficha imposta > 0; arrasamento (cota) entre o fundo (base_level) e o topo do terreno contido
      (base_level + H) (D-83);
    - NA dos dois lados (cotas) não acima do topo; NA informado exige γsat (empuxo submerso);
    - armadura: n >= 6 (NBR 6118:2026, 18.4.2.2; D-72); Ø >= 10 mm (18.4.2.1; D-72); espiral
      Ø >= 5 mm e >= Ø/4, passo > 0 (18.4.3); cobrimento >= max(Tab. 7.2 "em contato com o solo",
      45 mm da nota da Tab. 7.2) (D-84); a armadura cabe: D − 2·(c + Ø_esp) − Ø > 0;
    - viga de coroamento: b >= max(D, Dp) (a cabeça da estaca cabe na viga; D-84), h > 0, bitolas
      comerciais, n >= 2, estribos com passo > 0 e >= 2 ramos; pele com n >= 0 por face e bitola
      comercial (as regras de detalhamento da viga são verificações do item 8.16, D-98);
    - vedação (só usada na ESPACADA; D-69): concreto projetado com espessura > 0, fck da classe
      mínima da CAA (NBR 6118:2026, Tab. 7.1), barras comerciais, cota_fim abaixo do topo;
    - `apoios` = [] (tirantes e estroncas: fase futura).
    Detalhamento fino (passo máximo da espiral, espaçamento entre barras, armaduras mínimas) é
    VERIFICAÇÃO dos itens 8.10/8.11/8.16, não validação de entrada."""
    c = block(s, 'cortina', w)
    w = w + 'cortina: '
    if c.get('tipo') not in CORTINA_TIPOS:
        raise ValueError(f'{w}tipo deve ser ESPACADA, JUSTAPOSTA ou SECANTE.')
    if c.get('processo') not in PROCESSOS_CORTINA:
        raise ValueError(f'{w}processo executivo deve ser {", ".join(PROCESSOS_CORTINA)} (NBR 6122:2022).')
    D = number(c, 'D', 0, True, w)
    sp = number(c, 's', 0, True, w)
    H = number(c, 'H', 0, True, w)
    # terreno contido horizontal (ESPECIFICACAO, "Solo e cargas ... terreno horizontal no topo"):
    # os diagramas da cortina (item 8.3, murocalc/cortina/pressoes.py) são para β = 0 (D-86)
    if abs((s.get('soil') or {}).get('beta') or 0.) > TOL:
        raise ValueError(f'{w}a cortina exige terreno contido horizontal (β = 0 em Solo e cargas); '
                         f'terrapleno inclinado não está implementado nesta versão (D-86).')
    tipo = c['tipo']
    Dmax = D
    if tipo == 'ESPACADA' and sp <= D + TOL:
        raise ValueError(f'{w}estacas espaçadas exigem s > D (vão livre s − D > 0; s = {sp:.3f} m, '
                         f'D = {D:.3f} m). Para estacas encostadas use JUSTAPOSTA.')
    if tipo == 'JUSTAPOSTA' and sp < D - TOL:
        raise ValueError(f'{w}estacas justapostas exigem s >= D (s = {sp:.3f} m < D = {D:.3f} m); '
                         f'com sobreposição use SECANTE.')
    if tipo == 'SECANTE':
        if c.get('D_primaria') is not None:
            number(c, 'D_primaria', 0, True, w)
        Dp = D if c.get('D_primaria') is None else c['D_primaria']
        Dmax = max(D, Dp)
        e = sobreposicao_secante(c)
        if e <= TOL:
            raise ValueError(f'{w}estacas secantes exigem sobreposição e = (D + Dp)/2 − s > 0 '
                             f'(e = {e:.3f} m).')
        if 2 * sp < Dmax - TOL:
            raise ValueError(f'{w}nas secantes as secundárias (a 2·s = {2 * sp:.3f} m) não podem se '
                             f'cortar: 2·s >= max(D, Dp) = {Dmax:.3f} m.')
    elif c.get('D_primaria') is not None:
        number(c, 'D_primaria', 0, True, w)
    if c.get('ficha_modo') not in FICHA_MODOS:
        raise ValueError(f'{w}ficha deve ser calculada ou imposta.')
    if c['ficha_modo'] == 'imposta':
        if c.get('ficha') is None:
            raise ValueError(f'{w}com ficha imposta, informe o comprimento da ficha (m).')
        number(c, 'ficha', 0, True, w)
    elif c.get('ficha') is not None:
        number(c, 'ficha', 0, True, w)
    fundo, topo = s['base_level'], s['base_level'] + H
    if c.get('arrasamento') is not None:
        number(c, 'arrasamento', where=w)
        if not fundo + TOL < c['arrasamento'] <= topo + TOL:
            raise ValueError(f'{w}cota do arrasamento deve ficar acima do fundo da escavação '
                             f'({fundo:.3f}) e no máximo no topo do terreno contido ({topo:.3f}).')
    for k, lado in (('na_contido', 'lado contido'), ('na_escavado', 'lado escavado')):
        if c.get(k) is not None:
            number(c, k, where=w)
            if c[k] > topo + TOL:
                raise ValueError(f'{w}NA do {lado} (cota {c[k]:.3f}) acima do topo do terreno contido '
                                 f'({topo:.3f}).')
            if (s.get('soil') or {}).get('gamma_sat') is None:
                raise ValueError(f'{w}com NA do {lado}, informe γsat em Solo e cargas.')
    # item 8.45c, decisão do engenheiro (02/11/2026; D-167); as fases herdam o NA do trecho
    if c.get('na_contido') is not None and c.get('na_escavado') is not None and c['na_escavado'] > c['na_contido'] + TOL:
        raise ValueError(f"{w}NA do lado escavado (cota {c['na_escavado']:.2f}) acima do NA do lado contido (cota {c['na_contido']:.2f}): a água "
                         f"empurraria a cortina para o lado contido, e o cálculo em balanço não cobre esse mecanismo. Ajuste: baixe o NA "
                         f"escavado até a cota do contido, no máximo, ou suba o NA contido.")
    boolean(c, 'provisoria', w)
    if isinstance(c.get('armadura'), dict):       # item 8.44 (D-166): sem a chave, armadura automática
        c['armadura'].setdefault('automatica', True)
        boolean(c['armadura'], 'automatica', w + 'armadura: ')
    caa = s['materials']['exposure_class']

    # armadura da estaca
    a = block(c, 'armadura', w)
    wa = w + 'armadura da estaca: '
    inteiro(a, 'n', 1, wa)
    if a['n'] < CORTINA_N_BARRAS_MIN:
        raise ValueError(f'{wa}seção circular exige no mínimo {CORTINA_N_BARRAS_MIN} barras '
                         f'longitudinais (NBR 6118:2026, 18.4.2.2; D-72).')
    phi = _bitola(a, 'diameter', wa)
    if phi < CORTINA_PHI_LONG_MIN:
        raise ValueError(f'{wa}Ø longitudinal >= {CORTINA_PHI_LONG_MIN:g} mm (NBR 6118:2026, 18.4.2.1; D-72).')
    esp = block(a, 'espiral', wa)
    we = wa + 'espiral: '
    phe = _bitola(esp, 'diameter', we)
    if phe < max(CORTINA_PHI_ESPIRAL_MIN, phi / 4) - TOL:
        raise ValueError(f'{we}Ø da espiral >= 5 mm e >= Ø/4 = {phi / 4:g} mm (NBR 6118:2026, 18.4.3).')
    number(esp, 'passo', 0, True, we)
    cob = number(a, 'cobrimento', 0, True, wa)
    cmin = cobrimento_min_estaca(caa)
    if cob < cmin - TOL:
        raise ValueError(f'{wa}cobrimento abaixo do mínimo para CAA {caa}: {cmin * 1000:g} mm (NBR 6118:2026, '
                         f'Tab. 7.2, elemento em contato com o solo e nota de 45 mm; D-84). Padrão 45 mm (D-155).')
    if D - 2 * (cob + phe / 1000) - phi / 1000 <= TOL:
        raise ValueError(f'{wa}a armadura não cabe na estaca: D − 2·(cobrimento + Ø espiral) − Ø = '
                         f'{D - 2 * (cob + phe / 1000) - phi / 1000:.3f} m (deve ser > 0).')
    if a.get('comprimento_armado') is not None:
        number(a, 'comprimento_armado', 0, True, wa)

    # viga de coroamento
    v = block(c, 'viga', w)
    wv = w + 'viga de coroamento: '
    number(v, 'b', 0, True, wv); number(v, 'h', 0, True, wv)
    number(v, 'cobrimento', 0, True, wv)
    caa_v = s['materials']['exposure_class']
    if v['cobrimento'] < COVER_MIN_SOIL[caa_v] - TOL:
        raise ValueError(f'{wv}cobrimento abaixo do mínimo da NBR 6118:2026 Tab. 7.2 para CAA {caa_v} '
                         f'({COVER_MIN_SOIL[caa_v] * 1000:g} mm, contato com o solo).')
    if 2. * v['cobrimento'] >= min(v['b'], v['h']) - TOL:
        raise ValueError(f'{wv}cobrimento de {v["cobrimento"] * 1000:g} mm não cabe na seção b × h.')
    if v['b'] < Dmax - TOL:
        raise ValueError(f'{wv}a largura b = {v["b"]:.3f} m deve ser >= D = {Dmax:.3f} m (a cabeça da '
                         f'estaca fica dentro da viga; padrão b = D + 0,20 m, D-78).')
    for k in ('long_sup', 'long_inf'):
        bar = block(v, k, wv)
        inteiro(bar, 'n', 2, f'{wv}{k}: ')
        _bitola(bar, 'diameter', f'{wv}{k}: ')
    st_ = block(v, 'estribo', wv)
    _bitola(st_, 'diameter', wv + 'estribo: ')
    number(st_, 'spacing', 0, True, wv + 'estribo: ')
    inteiro(st_, 'ramos', 2, wv + 'estribo: ')
    if st_['ramos'] not in VIGA_RAMOS:
        raise ValueError(f'{wv}estribo: use 2 ramos ou 4 ramos (dois estribos sobrepostos).')
    pele = block(v, 'pele', wv)                    # armadura de pele por face (item 8.16, D-98)
    inteiro(pele, 'n', 0, wv + 'pele: ')
    _bitola(pele, 'diameter', wv + 'pele: ')
    # item 8.94 (D-224): contribuição da viga de coroamento
    al = v.get('alivio')
    if al is None:
        al = v['alivio'] = dict(VIGA_ALIVIO_PADRAO)
    if not isinstance(al, dict):
        raise ValueError(f'{wv}contribuição da viga: bloco inválido.')
    for k_, d_ in VIGA_ALIVIO_PADRAO.items():
        al.setdefault(k_, d_)
    al['ativo'], al['lateral_auto'] = bool(al['ativo']), bool(al['lateral_auto'])
    if al['L'] is not None:
        number(al, 'L', 0, True, wv + 'contribuição: ')
    if al['vinculo'] not in VIGA_ALIVIO_VINCULOS:
        raise ValueError(f'{wv}contribuição: vínculo biapoiada ou engastada.')
    number(al, 'fator', 0, True, wv + 'contribuição: ')
    if al['fator'] > 1. + TOL:
        raise ValueError(f'{wv}contribuição: fator de fissuração entre 0 e 1.')

    # vedação (só usada na ESPACADA; D-69)
    ve = block(c, 'vedacao', w)
    wve = w + 'vedação: '
    if ve.get('tipo') not in VEDACAO_TIPOS:
        raise ValueError(f'{wve}tipo deve ser nenhuma (só arqueamento) ou concreto_projetado.')
    if ve['tipo'] == 'concreto_projetado':
        number(ve, 'espessura', 0, True, wve)
        number(ve, 'fck', 0, True, wve)
        if not FCK_MIN[caa] <= ve['fck'] <= 90:
            raise ValueError(f'{wve}fck entre C{FCK_MIN[caa]:g} (CAA {caa}, NBR 6118:2026, Tab. 7.1) e C90.')
        bar = block(ve, 'barras', wve)
        _bitola(bar, 'diameter', wve + 'barras: ')
        number(bar, 'spacing', 0, True, wve + 'barras: ')
        if ve.get('cota_fim') is not None:
            number(ve, 'cota_fim', where=wve)
            if ve['cota_fim'] >= topo - TOL:
                raise ValueError(f'{wve}a cota do fim da vedação deve ficar abaixo do topo do terreno '
                                 f'contido ({topo:.3f}).')

    # apoios: reservados para a fase de tirantes e estroncas
    ap = c.get('apoios')
    if not isinstance(ap, list):
        raise ValueError(f'{w}apoios: lista (vazia nesta versão).')
    if ap:
        raise ValueError(f'{w}a cortina desta versão é só em balanço: tirantes e estroncas (apoios) '
                         f'são fase futura — deixe a lista de apoios vazia.')
    _validate_linhas(c, H, w)
    # situações de projeto (item 8.37a, P2; D-153): os apoios entram pelas fases
    for f_ in c.get('fases') or ():
        if isinstance(f_, dict) and f_.get('descricao') is not None and (not isinstance(f_['descricao'], str) or len(f_['descricao']) > 500):
            raise ValueError(f'{w}descrição da fase: texto de até 500 caracteres.')
    _validate_fases(c, H, w, topo, (s.get('soil') or {}).get('gamma_sat') is not None)


def _validate_linhas(c, H, w):
    """Linhas de tirantes (item 8.47a): lista opcional, cada uma com z, alpha, s_t, L_l, L_b, A_s (mm²), E_s (GPa), f_yk (MPa), P0 (kN por tirante), carater e fixacao; D_b, q_s e K opcionais."""
    ls = c.get('linhas_tirante')
    if ls is None:
        return
    if not isinstance(ls, list):
        raise ValueError(f'{w}linhas_tirante: lista.')
    if len(ls) > APOIOS_MAX:
        raise ValueError(f'{w}linhas_tirante: no máximo {APOIOS_MAX}.')
    for j, l in enumerate(ls):
        wl = f'{w}linha de tirantes {j + 1}: '
        if not isinstance(l, dict):
            raise ValueError(f'{wl}objeto obrigatório.')
        z = number(l, 'z', 0, where=wl)
        if z > H + TOL:
            raise ValueError(f'{wl}profundidade z = {z:.3f} m deve ficar entre o topo (0) e o fundo da escavação (H = {H:.3f} m).')
        a = number(l, 'alpha', 0, where=wl)
        if a >= 90.:
            raise ValueError(f'{wl}inclinação α deve ficar abaixo de 90°.')
        for k in ('s_t', 'L_l', 'L_b', 'A_s', 'E_s', 'f_yk'):
            number(l, k, 0, True, wl)
        number(l, 'P0', 0, where=wl)
        for k in ('D_b', 'q_s', 'K'):
            if l.get(k) is not None:
                number(l, k, 0, True, wl)
        if l.get('carater') not in CARATER_TIRANTE:
            raise ValueError(f"{wl}caráter: 'provisoria' (provisório, até 2 anos) ou 'permanente' (NBR 5629:2018, B.2.3).")
        if l.get('fixacao') not in FIXACAO_TIRANTE:
            raise ValueError(f"{wl}fixação: 'rosca' ou 'clavetes' (NBR 5629:2018, B.2.7).")


def _validate_fases(c, H, w, topo_=None, tem_sat=True):
    """Lista `fases` do bloco cortina (item 8.37a, P2 da especificação MELHORIAS_CORTINAS; D-153),
    opcional (ausente/None/[] = fase padrão "balanço"). Regras: no máximo FASES_MAX; nomes não vazios e
    únicos; exatamente UMA final; cota_escavacao None ou 0 < · <= H; tipo_empuxo em TIPOS_EMPUXO_FASE;
    criterio_coesao None ou em CRITERIOS_COESAO_FASE, 'fracao' com fracao_coesao em [0, 1]; gamma_f
    None ou >= 1; verificar_ELS booleano e verdadeiro na fase final (ELS-W obrigatório na final, P2.5;
    P6.4); apoios (no máximo APOIOS_MAX) com cota 0 <= · <= escavação da fase, tipo em TIPOS_APOIO,
    rigidez None (rígido) só na laje — estronca e tirante são molas (P2.2) com rigidez > 0 —, pre_carga
    >= 0 só no tirante."""
    fs = c.get('fases')
    if fs is None:
        return
    if not isinstance(fs, list):
        raise ValueError(f'{w}fases: lista de situações de projeto (vazia = fase única em balanço; '
                         f'item 8.37a).')
    if len(fs) > FASES_MAX:
        raise ValueError(f'{w}fases: no máximo {FASES_MAX}.')
    nomes, finais = [], 0
    ef_ = dict(na_contido=c.get('na_contido'), na_escavado=c.get('na_escavado'))
    for k, f in enumerate(fs):
        wf = f'{w}fase {k + 1}: '
        if not isinstance(f, dict):
            raise ValueError(f'{wf}objeto obrigatório.')
        nomes.append(text(f, 'nome', where=wf).strip())
        boolean(f, 'final', wf)
        finais += f['final']
        esc = H
        if f.get('cota_escavacao') is not None:
            esc = number(f, 'cota_escavacao', 0, True, wf)
            if esc > H + TOL:
                raise ValueError(f'{wf}cota_escavacao (profundidade da escavação da fase, {esc:.3f} m) '
                                 f'deve ser <= H = {H:.3f} m.')
            # a fase final é a escavação COMPLETA: sem isso a profundidade H ficaria sem análise
            # (revisão do 8.37a; D-153 hip. 2)
            if f['final'] and abs(esc - H) > TOL:
                raise ValueError(f'{wf}cota_escavacao da fase final deve ser a escavação completa, H = '
                                 f'{H:.3f} m (ou vazia); informado {esc:.3f} m.')
        if f.get('tipo_empuxo') not in TIPOS_EMPUXO_FASE:
            raise ValueError(f"{wf}tipo_empuxo: 'ativo', 'repouso' (K0 = 1 − sen φ') ou "
                             f"'intermediario' ((Ka + K0)/2) (P2.3).")
        cr = f.get('criterio_coesao')
        if cr is not None and cr not in CRITERIOS_COESAO_FASE:
            raise ValueError(f"{wf}criterio_coesao: 'integral', 'fracao' ou 'zero' (P2.4).")
        if cr == 'fracao' or f.get('fracao_coesao') is not None:
            number(f, 'fracao_coesao', 0, where=wf)
            if f['fracao_coesao'] > 1:
                raise ValueError(f'{wf}fracao_coesao deve estar entre 0 e 1 (P2.4).')
        if f.get('gamma_f') is not None:
            number(f, 'gamma_f', where=wf)
            if f['gamma_f'] < 1:
                raise ValueError(f'{wf}gamma_f (γf da fase) deve ser >= 1 (NBR 8681; P2.5).')
        # item 8.53a (D-183): NA e sobrecarga da etapa, com as mesmas regras do trecho, sobre o valor herdado
        if isinstance(f, dict) and f.get('q') is not None:
            number(f, 'q', 0, where=wf)
        for k_, lado_ in (('na_contido', 'lado contido'), ('na_escavado', 'lado escavado')):
            if f.get(k_) is not None:
                number(f, k_, where=wf)
                ef_[k_] = f[k_]
                if topo_ is not None and f[k_] > topo_ + TOL:
                    raise ValueError(f'{wf}NA do {lado_} (cota {f[k_]:.3f}) acima do topo do terreno contido ({topo_:.3f}).')
                if not tem_sat:
                    raise ValueError(f'{wf}com NA do {lado_}, informe γsat em Solo e cargas.')
        if ef_['na_contido'] is not None and ef_['na_escavado'] is not None and ef_['na_escavado'] > ef_['na_contido'] + TOL:
            raise ValueError(f"{wf}NA do lado escavado (cota {ef_['na_escavado']:.2f}) acima do NA do lado contido (cota {ef_['na_contido']:.2f}).")
        boolean(f, 'verificar_ELS', wf)
        if f['final'] and not f['verificar_ELS']:
            raise ValueError(f'{wf}na fase final o ELS-W é obrigatório (verificar_ELS = true; P2.5, '
                             f'P6.4).')
        ap = f.get('apoios')
        if not isinstance(ap, list):
            raise ValueError(f'{wf}apoios: lista (vazia = fase em balanço).')
        if len(ap) > APOIOS_MAX:
            raise ValueError(f'{wf}apoios: no máximo {APOIOS_MAX}.')
        for j, a in enumerate(ap):
            wa = f'{wf}apoio {j + 1}: '
            if not isinstance(a, dict):
                raise ValueError(f'{wa}objeto obrigatório.')
            if a.get('linha') is not None and not (isinstance(a['linha'], int) and not isinstance(a['linha'], bool)
                                                   and 1 <= a['linha'] <= len(c.get('linhas_tirante') or ())):
                raise ValueError(f'{wa}linha de tirantes {a["linha"]} não existe.')
            z = number(a, 'cota', 0, where=wa)
            if z > esc + TOL:
                raise ValueError(f'{wa}cota (profundidade do apoio, {z:.3f} m) deve ficar entre o topo '
                                 f'(0) e o fundo da escavação da fase ({esc:.3f} m).')
            if a.get('tipo') not in TIPOS_APOIO:
                raise ValueError(f"{wa}tipo: 'laje', 'estronca' ou 'tirante' (P2.2).")
            if a.get('rigidez') is not None:
                number(a, 'rigidez', 0, True, wa)
            elif a['tipo'] != 'laje':
                raise ValueError(f'{wa}{a["tipo"]} é mola: informe a rigidez (kN/m por metro) > 0 '
                                 f'(P2.2; só a laje pode ser rígida).')
            if a['tipo'] == 'tirante':
                number(a, 'pre_carga', 0, where=wa)
            elif a.get('pre_carga') not in (None, 0, 0.):
                raise ValueError(f'{wa}pre_carga só no tirante (P2.2).')
    if fs and finais != 1:
        raise ValueError(f'{w}fases: exatamente uma fase final (informadas {finais}).')
    if len(set(nomes)) != len(nomes):
        raise ValueError(f'{w}fases: o nome de cada fase deve ser único.')


LAYER_SUM_TOL = 1e-3     # m; tolerância da soma das espessuras das camadas = h_solo


def _validate_mola(k, w):
    """Mola de Winkler informada (item 8.35, P5; D-147), opcional, no solo homogêneo (`soil`) e em cada
    camada: `nh` (kN/m³, k = nh·(z − z_f)) OU `kh` (kN/m³, k = kh·D) > 0 — não os dois; `argila_mole`
    booleano (escolha explícita de argila mole, nh 271). Ausentes (ou None/False) = correlação; as
    chaves NÃO são criadas na leitura (arquivos e muro em L inalterados). Só a cortina usa."""
    for kk in ('nh', 'kh', 'E'):       # E em MPa, Schmitt (item 8.41c; D-157); nh ou kh têm prioridade
        if k.get(kk) is not None:
            number(k, kk, 0, True, w)
    if k.get('nh') is not None and k.get('kh') is not None:
        raise ValueError(f'{w}mola de Winkler: informe nh OU kh, não os dois (D-147).')
    if 'argila_mole' in k:
        boolean(k, 'argila_mole', w)
    if k.get('nu') is not None:            # item 8.75 (D-207): ν do K0 do repouso em solo coesivo (padrão 0,30)
        number(k, 'nu', 0, True, w)
        if not k['nu'] < .5:
            raise ValueError(f'{w}coeficiente de Poisson ν deve estar entre 0 e 0,5.')


def camada_de_apoio(seg):
    """Item 8.66: (índice da camada do perfil na cota da face inferior da base, metros estendidos da última camada até a base
    quando o perfil termina acima dela). O perfil (`soil.perfil`) conta do topo do aterro (h_solo acima da base) para baixo;
    a camada de apoio é a primeira cuja base fica abaixo da profundidade h_solo (a que está na cota da base e abaixo); perfil
    que termina na base ou acima: a última (D-198). None sem perfil."""
    perfil = (seg['soil'].get('perfil') or [])
    if not perfil:
        return None
    hs, z = float(seg['soil']['h_soil']), 0.
    for j, k in enumerate(perfil):
        z += float(k['thickness'])
        if z > hs + TOL:
            return j, 0.
    return len(perfil) - 1, max(hs - z, 0.)


def _derivar_do_perfil(s, wso):
    """Item 8.66 (decisões do engenheiro em 2026-11-03, 20:42 a 20:44): no muro em L, a tabela é o PERFIL de solo do topo do
    terreno para baixo (`soil.perfil`), que pode passar da base. O cálculo segue com os blocos de sempre, derivados aqui:
    - `soil.layers` = o perfil cortado na profundidade h_solo (a face inferior da base); perfil mais curto: a última camada
      estendida até a base (D-198);
    - `foundation_soil` (γ, γsat, φ', c') = a camada do perfil na cota da base (`camada_de_apoio`); o modo (σadm ou
      capacidade de carga) continua o escolhido; γ/φ' do solo à frente = os dela (None).
    h muro e h_solo não mudam. Perfil ausente: nada muda (casos antigos e dos testes). Perfil vazio (a tela o grava): sem
    camadas, e no modo capacidade de carga o solo de fundação é o do cartão Aterro arrimado (D-198). Na cortina o perfil não
    se aplica."""
    so = s['soil']
    perfil = so.get('perfil')
    if perfil is None or s.get('typology') == 'CORTINA':
        return
    if not isinstance(perfil, list):
        raise ValueError(f'{wso}perfil de solo: lista (vazia = solo homogêneo).')
    if not perfil:                             # revisão do 8.66: perfil limpo = solo homogêneo, também na fundação
        so['layers'] = []
        fs = s.setdefault('foundation_soil', new_foundation_soil())
        if fs.get('mode') == 'parameters':
            fs.update(gamma=so['gamma'], gamma_sat=so.get('gamma_sat'), phi=so['phi'], c=so.get('c') or 0., gamma_front=None,
                      phi_front=None)
        return
    tmp = dict(so, layers=[dict(k) for k in perfil])
    _validate_layers(tmp, wso + 'perfil: ', cortina=True)        # regras de cada camada, sem a da soma
    resto, camadas = float(so['h_soil']), []
    for k in perfil:
        if resto <= TOL:
            break
        e = float(k['thickness'])
        camadas.append(dict(k, thickness=round(min(e, resto), 9)))
        resto -= e
    if resto > TOL:
        camadas[-1]['thickness'] = round(camadas[-1]['thickness'] + resto, 9)
    so['layers'] = camadas if len(camadas) > 1 else []
    if len(camadas) == 1:                      # uma camada só no aterro: o solo homogêneo é ela
        so.update(gamma=camadas[0]['gamma'], phi=camadas[0]['phi'], c=camadas[0].get('c') or 0.)
        if camadas[0].get('gamma_sat') is not None:
            so['gamma_sat'] = camadas[0]['gamma_sat']
    j, _ = camada_de_apoio(s)
    k = perfil[j]
    fs = s.setdefault('foundation_soil', new_foundation_soil())
    fs.update(gamma=k['gamma'], gamma_sat=k.get('gamma_sat'), phi=k['phi'], c=k.get('c') or 0., gamma_front=None,
              phi_front=None)


def _validate_layers(so, wso, cortina=False):
    """Camadas opcionais do aterro (item 4.2): lista do topo para baixo de
    {thickness (m), gamma, gamma_sat (None ou > γw), phi, c}. Lista vazia = solo homogêneo (γ, φ',
    c' e γsat de Solo e cargas). Regras (docs/DUVIDAS.md D-29):
    - espessuras medidas na face do fuste a partir de h_solo, para baixo, interfaces horizontais;
      a SOMA das espessuras deve ser igual a h_solo (± 1 mm) — nada é estendido em silêncio;
    - γ > 0; 0 <= φ' < 50°; φ' = 0 só com c' > 0; c' >= 0 (mesmas regras do solo homogêneo);
    - β e δ não podem passar do φ' de nenhuma camada (Ka de Rankine/Coulomb de cada camada);
    - camada com alguma parte abaixo do NA exige γsat (> 10 kN/m³ = γw).
    Na CORTINA (item 8.40e, D-162): sem a regra da soma nem o NA do muro. As interfaces contam do topo do terreno
    contido, a última camada vai até o pé (D-86), e o NA é o do bloco `cortina`."""
    layers = so.get('layers')
    if not isinstance(layers, list):
        raise ValueError(f'{wso}camadas: lista (vazia = solo homogêneo).')
    if not layers:
        return
    if len(layers) > 20:
        raise ValueError(f'{wso}camadas: no máximo 20.')
    topo = so['h_soil']
    for i, k in enumerate(layers):
        wl = f'{wso}camada {i + 1}: '
        if not isinstance(k, dict):
            raise ValueError(f'{wl}objeto obrigatório.')
        k.setdefault('c', 0.)
        k.setdefault('gamma_sat', None)
        if k.get('name') is not None and not isinstance(k['name'], str):      # item 8.42: opcional, só rótulo
            raise ValueError(f'{wl}o nome da camada deve ser um texto.')
        number(k, 'thickness', 0, True, wl)
        number(k, 'gamma', 0, True, wl)
        number(k, 'phi', where=wl)
        number(k, 'c', 0, where=wl)
        if not 0 <= k['phi'] < 50:
            raise ValueError(f"{wl}φ' deve estar entre 0° (inclusive) e 50° (exclusive).")
        if k['phi'] == 0 and k['c'] <= 0:
            raise ValueError(f"{wl}com φ' = 0 (análise não drenada) informe a coesão c > 0.")
        if so['beta'] > k['phi'] + TOL or so['delta'] > k['phi'] + TOL:
            raise ValueError(f"{wl}β e δ não podem passar do φ' da camada.")
        _validate_mola(k, wl)
        base = topo - k['thickness']
        if k['gamma_sat'] is not None:
            number(k, 'gamma_sat', 10, True, wl)
        elif not cortina and so['water_level'] is not None and base < so['water_level'] - TOL:
            raise ValueError(f"{wl}a camada fica abaixo do nível d'água: informe γsat.")
        topo = base
    if not cortina and abs(topo) > LAYER_SUM_TOL:
        soma = so['h_soil'] - topo
        raise ValueError(f'{wso}a soma das espessuras das camadas ({_virgula(soma)} m) deve ser igual a '
                         f'h_solo ({_virgula(so["h_soil"])} m).')


def _virgula(v, casas=2):
    return f'{v:.{casas}f}'.replace('.', ',')


# ----------------------------------------------------------------------------- JSON
def dumps(project):
    p = validate(project)
    return json.dumps(p, ensure_ascii=False, indent=2, allow_nan=False)


def loads(data):
    if len(data) > 5_000_000:
        raise ValueError('Arquivo excede 5 MB.')
    try:
        result = json.loads(data)
        return validate(migrate(result))
    except json.JSONDecodeError as exc:
        raise ValueError(f'Arquivo de projeto inválido (JSON mal formado: {exc.msg}).') from exc
    except (TypeError, KeyError, OverflowError, RecursionError, UnicodeError) as exc:
        raise ValueError('Arquivo de projeto inválido.') from exc


EXTENSAO = '.json'


def nome_arquivo(project):
    """Nome do arquivo .json do projeto a partir do nome da obra (item 7.4): ASCII, sem acentos e
    sem caracteres proibidos em nomes de arquivo (mesma limpeza de murocalc.ifc/dxf.nome_arquivo);
    nome vazio = 'murocalc'."""
    t = unicodedata.normalize('NFKD', str(project.get('name', ''))).encode('ascii', 'ignore').decode()
    t = re.sub(r'[^A-Za-z0-9._-]+', '-', t).strip('-._')
    t = re.sub(r'-{2,}', '-', t)[:80].strip('-._')
    return f'{t or "murocalc"}{EXTENSAO}'


def abrir(data):
    """Abre o conteúdo de um arquivo de projeto (bytes ou texto; item 7.4): valida com `loads` e
    devolve (projeto normalizado, completado), em que `completado` = o arquivo não tinha algum bloco
    ou campo opcional e recebeu os padrões atuais (arquivo de versão anterior; nada físico é
    inventado — ver `validate`). Levanta ValueError se o arquivo for inválido."""
    p = loads(data)
    return p, json.loads(data) != p


def save(project, path):
    """Salva o projeto validado em arquivo JSON UTF-8."""
    pathlib.Path(path).write_text(dumps(project), encoding='utf-8')


def load(path):
    """Abre um arquivo JSON de projeto, migra, valida e devolve o dict normalizado."""
    return loads(pathlib.Path(path).read_text(encoding='utf-8'))

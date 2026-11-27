"""Coeficientes e expressões normativas usados no dimensionamento, com a fonte de cada um.

Fonte principal: ABNT NBR 6118:2026 (= NBR 6118:2023 + Emenda 1:2026; arquivos locais do acervo, conferidos em
16/10/2026). A Emenda 1:2026 não altera 8.2.5, 8.3.2 (Tabela 8.2), 9.3, 9.4, 17.3.5.2.1, 19.4.1,
19.5.2.1, 19.5.2.2, 19.5.3, 21.2.1, 22.3.2 nem 22.6; em 19.5.2.3 só acrescenta a frase introdutória
e ajusta a formatação (Em. 1, p. 13-14) e em 22.1 só reescreve a simbologia de fcd1, fcd2 e fcd3
(Em. 1, p. 16). NBR 6122:2022 = NBR 6122:2022 + Emenda 1:2022 (que só altera J.9, N.9, O.9 e P.9;
numeração das cláusulas igual). NBR 8681:2025.
Unidades: MPa nas resistências, m e kN nos esforços.
"""
import contextvars as _cv
from math import sqrt, pi

from estructo.concreto import ancoragem as _anc
from estructo.normas import materiais_6118 as _mt

# Tabela 17.3: taxa mínima de armadura de flexão (%) por fck (MPa)
RHO_MIN = ((20, .150), (25, .150), (30, .150), (35, .164), (40, .179), (45, .194), (50, .208),
           (55, .211), (60, .219), (65, .226), (70, .233), (75, .239), (80, .245), (85, .251),
           (90, .256))

# Tabela 19.2: K em função de C1/C2
TABELA_K = ((.5, .45), (1., .60), (2., .70), (3., .80))

BITOLAS = (8., 10., 12.5, 16., 20., 25., 32.)      # mm
# Estructo (revisão de otimização, item 6): as bitolas disponíveis do escritório restringem as do app dentro de
# `with bitolas_permitidas(lista):` (o adaptador `sapatas.calculo`); fora dele, todas as BITOLAS, como no app.
_PERMITIDAS = _cv.ContextVar("estructo_sapatas_bitolas", default=None)


class bitolas_permitidas:
    def __init__(self, lista):
        self.lista = lista

    def __enter__(self):
        self._tok = _PERMITIDAS.set(self.lista)
        return self

    def __exit__(self, *exc):
        _PERMITIDAS.reset(self._tok)


def bitolas():
    """As BITOLAS do app restritas às permitidas (`ferros.filtrar`)."""
    from estructo.desenho import ferros
    return ferros.filtrar(BITOLAS, _PERMITIDAS.get())
ESPACAMENTO_MAX = .20     # m; 20.1: s ≤ 2h e ≤ 20 cm na armadura principal de lajes
DMAX_AGREGADO = .019      # m; brita 1, para o espaçamento livre mínimo (18.3.2.2)
NU_CONCRETO = .2          # 8.2.9
GAMMA_C_SIMPLES = 1.2   # concreto simples: γc = 1,2 × 1,4 (NBR 6118:2026, 24.5.2.1)
H0_MIN_TRAPEZOIDAL = .15  # m; prática de projeto: h0 ≥ máx(h/3; 15 cm) (Bastos, 2019, 1.6.2, eq. 1.3); não é prescrição da NBR
INCLINACAO_MAX_TRAPEZOIDAL = 30.  # °; faces até 30° concretadas sem fôrma superior (Bastos, 2019, 1.6.2)

FONTES = {
    'trapezoidal': 'Prática de projeto (não prescrição da NBR 6118, que é silente) de sapatas de faces inclinadas: h0 ≥ máx(h/3; 15 cm) e faces preferencialmente até 30° (talude natural do concreto fresco) sem fôrma superior (Bastos, Sapatas de fundação, 2019, 1.6.2, eq. 1.3, p. 18); d variável: seção retangular equivalente de mesma área (cortante) e d no contorno C′ (punção), a favor da segurança; na associada, plataforma envolvendo todos os pilares, rigidez (ACI 336.2R) com a espessura de mesma inércia da seção transversal e tração no topo fora da plataforma como concreto simples (NBR 6118:2026, 24.5.2.1 e 24.5.2.2, p. 204-205: γc = 1,2 × 1,4 e σctRd = 0,85·fctd)',
    'classificacao': 'NBR 6118:2026, 22.6.1 (h ≥ (a − ap)/3 nas duas direções, expressão de pilar centrado); com pilar fora do centro, pelo maior balanço real c_máx da face do pilar à borda: h ≥ 2·c_máx/3 (equivale a c ≤ 1,5h; Bastos, Sapatas de fundação; Campos, 2015), que coincide com a NBR no pilar centrado',
    'rigida': 'NBR 6118:2026, 22.6.2.2: flexão com tração uniforme na largura; cisalhamento por compressão diagonal (19.5.3.1), sem punção',
    'flexivel': 'NBR 6118:2026, 22.6.2.3: concentração da flexão junto ao pilar e punção; distribuição plana a verificar',
    'ceb70': 'CEB-70, seção S1 a 0,15·ap dentro do pilar, d ≤ 1,5c, menor armadura ≥ 1/5 da maior (Bastos, 2019, 1.6.5.1)',
    'flexao': 'NBR 6118:2026, 17.2.2 (diagrama retangular) e 14.6.4.3 (x/d)',
    'rho_min': 'NBR 6118:2026, 17.3.5.2.1: Tabela 17.3 (CA-50, γc = 1,4, γs = 1,15); fora desse domínio, As,mín pelo Md,mín = 0,8·W0·fctk,sup (fctk,sup = 1,3·fctm) na seção retangular com d = 0,8h (a hipótese que reproduz a tabela), com o mínimo absoluto de 0,15 %; aplicada sobre b·h na largura toda (Bastos); divergências: 0,67·ρmín na armadura positiva de lajes armadas em duas direções (NBR 6118:2026, Tabela 19.1, p. 160) e ACI 318-19, 7.6.1: 0,0018·b·h',
    'cortante_laje': 'NBR 6118:2026, 22.6.2.3 e 19.4.1, p. 160-161 (laje sem armadura transversal, VRd1; τRd limitado ao de fck = 60 MPa) com bw = largura total da sapata (sem estribos; com a armadura transversal ligada, os estribos seguem 19.4.2; Bastos, 2019, 1.6.8.1; Campos, 2015; ACI 318-19, 13.2.7.2, sem armadura mínima de cisalhamento em sapatas, a conferir); seção a d da face (ACI 318); divergência: CEB-70 usa a seção S2 a d/2 da face (Bastos, 2019, 1.6.5.3, p. 30), não verificada por Bastos nas sapatas rígidas',
    'estribos_laje': 'NBR 6118:2026, 19.4.2, p. 162 (laje com armadura para força cortante: critérios de 17.4.2; tensão no estribo ≤ 250 MPa até h = 15 cm e ≤ 435 MPa (fywd) acima de 35 cm, com interpolação linear), 17.4.2.2 (modelo I: VRd2, Vc = Vc0, Asw/s), 17.4.1.1.1 (Asw mínima) e 18.3.3.2 (espaçamentos longitudinal e entre ramos, aplicados à laje a favor da segurança); estribos da face do pilar até d além da última seção com VSd > VRd1 (prática adotada, a conferir); ramos da malha única de estribos, comum à punção, em grade regular sem estribos sobrepostos (prática adotada)',
    'armadura_puncao': 'NBR 6118:2026, 19.5.3.3 (τRd3 = 0,10·ke·(100ρfck)^(1/3) + 1,5·(d/sr)·Asw·fywd·sen α/(u·d); sr ≤ 0,75d; fywd ≤ 250 MPa nos estribos, aumentado pela 19.4.2 para h > 15 cm; preferência por três ou mais linhas, adotada como mínimo de três contornos), 19.5.3.4 (contorno C″ a 2d do último contorno, τSd ≤ τRd1), Figuras 19.8 e 19.9 (primeiro contorno ≤ 0,5d da face; espaçamento tangencial < 2d; no pilar retangular alinhado, distribuição retangular com contornos paralelos às faces e C″ a 2d do último retângulo, arranjo ortogonal como no EC2:2004, 6.4.5(4) e 9.4.3, prática adotada); detalhamento numa malha única de estribos com o cortante: grade regular s × s, s = sr ≤ 0,75d, primeira linha entre 5 cm e 0,5d das faces, Asw e τRd3 com os ramos do contorno mais pobre; C″ conjunto quando o C″ alcança outro pilar (prática adotada), as três verificações de 19.5.3.4 (C, C′ com armadura e C″) e 20.4 (estribos verticais, Ø ≤ h/20, contato dos cantos com as barras longitudinais), p. 162, 169, 170 e 176',
    'cortante_viga': 'NBR 6118:2026, 17.4.2.2 (modelo I) e 17.4.1.1.1 (armadura mínima)',
    'puncao_c': 'NBR 6118:2026, 19.5.3.1 (τRd2 = 0,27·αv·fcd no contorno C)',
    'puncao_c1': 'NBR 6118:2026, 19.5.2 e 19.5.3.2 (τRd1 no contorno C′ a 2d, reação do solo descontada, 19.5.2.1); pilar com face na borda da sapata: 19.5.2.3 (borda: u*, MSd1 = MSd − MSd* ≥ 0, K1 e K2) e 19.5.2.4 (canto: cada borda em separado), p. 164-166',
    'faixa': 'Faixa transversal sob o pilar com d/2 além das faces (Bastos, 2019, 1.12.2, Fig. 1.143)',
    'detalhe': 'NBR 6118:2026, 22.6.4.1.1: armadura uniforme, de face a face, com ganchos nas extremidades',
    'aci336': 'ACI 336.2R-88: vão entre pilares adjacentes ≤ 1,75/λ, λ = (kv·b/(4·Ec·I))^¼',
    'wood_armer': 'Wood (1968) e Armer (1968): momentos de dimensionamento de placas com Mxy',
    'steinbrenner': 'Steinbrenner (1934), na forma de Bowles (1996, eq. 5-16), superposição por camadas',
    'torcao': 'NBR 6122:2022, 6.2.1.1.2 (deslizamento: γm = 1,4, permanente favorável × 1/1,2): torção Mz resistida pelo atrito da base na área efetiva, Tu = Hu·r̄ (atrito plástico uniforme, r̄ = distância média ao centro), com interação linear H/Hu + |Mz|/Tu ≤ 1 (critério do programa, a favor da segurança)',
    'tracao_local': 'NBR 6118:2026, 22.6.4.1.2 (arranque), 9.4.2.3 (gancho a 90°) e 9.4.2.5 (α = 0,7 com gancho em tração): a tração do pilar desce pelas barras do arranque, ancoradas com o pé dobrado sobre a malha inferior; a área das barras é do projeto do pilar',
    'rotacao': 'Rotação ω da base rígida (NBR 6122:2022, 3.37 e Figura 1: «rotação ou desaprumo quando a estrutura se comporta como corpo rígido»; a norma não fixa limite) pela rigidez da base rígida no meio estratificado (matriz de flexibilidade de Steinbrenner; Poulos e Davis, 1974, cap. 7; confere com Bowles, 1996, eq. 5-19, e Gazetas, 1991); limite: critério do projeto (página Critérios; referência de desaprumo de Bjerrum, 1963: 1/250 visível em edifícios altos e rígidos)',
    'bielas': 'NBR 6118:2026, 22.3.1 (0,57 ≤ tg θ ≤ 2) e 22.3.2 (fcd1 = 0,85·αv2·fcd nós CCC; fcd2 = 0,60·αv2·fcd nós CTT; fcd3 = 0,72·αv2·fcd nós CCT); 22.6.3 (modelo biela-tirante); tirante pelo modelo de Blévot/Lebelle (Bastos, 2019, 1.6)',
    'contato': 'NBR 6118:2026, 21.2.1, p. 177: FRd = Ac0·fcd·√(Ac1/Ac0) ≤ 3,3·fcd·Ac0, Ac1 de mesma forma e mesmo centro de gravidade que Ac0, inscrito na área total Ac2 (a base, no mesmo plano de Ac0); Ac0 retangular com a proporção entre os lados considerada ≤ 2; os valores devem ser reduzidos se a carga não for uniformemente distribuída (a NBR não dá o método: aviso, sem redução); divergência: o EC2:2004, 6.7(3), também limita Ac1 pela altura (a1 ≤ ap + h), o que a NBR não faz (não aplicado); fretagem Rst ≈ 0,25·N·(1 − a0/a1) (Leonhardt e Mönnig, 1978, apud Campos, 2015, 9)',
    'ancoragem': 'NBR 6118:2026, 9.3.2.1 (fbd = η1·η2·η3·fctd; η1 pela Tabela 8.2 (8.3.2, p. 29): 1,00 CA-25; 2,25 CA-50; 1,00 CA-60), 9.4.2.4 (ℓb ≥ 25Ø), 9.4.2.5 (ℓb,nec = α·ℓb·As,calc/As,ef ≥ ℓb,mín); 9.4.2.3 e Tabela 9.1, p. 36-37 (gancho a 90°: ponta reta ≥ 8Ø, pino D por Ø e aço; barras lisas, CA-25: gancho semicircular obrigatório, 9.4.2.1 a) e 9.4.2.3, não detalhado: CA-25 não verificado); 22.6.4.1.1 (ganchos nas extremidades); CEB-70: com c > h a ancoragem conta da seção a h da face, com c ≤ h da face do pilar, perna vertical incluída, α = 1 (Bastos, 2019, 1.6.5.2; leitura adotada); verificação informativa, sem alterar o estado: α = 0,7 com gancho (9.4.2.5) e ℓb,nec medido só no trecho reto até o início do gancho — essa medida é interpretação de literatura (atribuída a Fusco, fora do acervo), não texto da NBR, que não diz de onde nem até onde se mede ℓb,nec com gancho',
    'arranque': 'NBR 6118:2026, 22.6.4.1.2: altura suficiente para ancorar a armadura de arranque dos pilares (Bastos, 2019, 1.6.5.4), no trecho reto h − c − Øx − Øy − 3,5·Øp; barras comprimidas retas (α = 1, 9.4.2.1) e, quando a flexão composta ou a tração do pilar traciona barras (σmín < 0 na seção bruta), barras tracionadas com o pé dobrado a 90° sobre a malha (α = 0,7, 9.4.2.3 e 9.4.2.5), sempre com As,calc/As,ef = 1',
    'fendilhamento': 'NBR 6118:2026, 22.6.4.1.1: barras com Ø ≥ 25 mm exigem verificação do fendilhamento em plano horizontal',
    'puncao_busca': 'Verificação complementar, não exigida pela NBR 6118 (19.5.3.2 só define C′ a 2d): busca do perímetro crítico a ≤ 2d em sapatas, τRd(a) = τRd1·2d/a e F(a) = N − ∫(q − g) dentro do contorno a (EC2:2004, 6.4.4(2); fib Model Code 2010, 7.3.5.3; a conferir); ensaios de sapatas compactas (Hegger; Simões et al.)',
    'puncao_grupo': 'Contorno C′ conjunto: envoltória convexa dos pilares próximos afastada 2d, com a carga e os momentos do grupo (prática para cargas próximas; fib Model Code 2010, 7.3.5.3 — não consultado nesta etapa)',
    'pilar_equivalente': 'Pilar girado, circular ou poligonal: retângulo equivalente alinhado aos eixos, de mesma área e mesmo centroide, com a proporção da caixa envolvente (ACI 318-19, 13.2.7.3 e 22.6.4.1.2, para pilares circulares e poligonais — não consultado nesta etapa); punção pelo contorno real (envoltória convexa)',
    'capacidade': 'Capacidade de carga: equação geral (Vesic, 1973; Hansen, 1970) com área efetiva de Meyerhof (Bowles, 1996, 4) — não consultados nesta etapa; segurança pela NBR 6122:2022, 6.2.1.1.1, Tabela 1, p. 17 (métodos analíticos: FSg = 3,00 ou γm = 2,15, sem minorar c e φ, nota b)',
    'deslizamento': 'NBR 6122:2022, 6.2.1.1.2, p. 17-18: parcela favorável do peso × 1/1,2, γm = 1,4 na resistência do solo, γf = 1,4 nas ações; atrito na base com δ = φ\' e adesão c\' na área efetiva',
}

# 22.3.2: resistência dos nós e bielas (fração de αv2·fcd)
FCD1, FCD2, FCD3 = .85, .60, .72
TG_BIELA = (.57, 2.)            # 22.3.1 (divergência: Lebelle/Bastos pedem d ≥ (a − ap)/4, tg θ ≥ 1)
FSG_ANALITICO, GAMMA_M_ANALITICO = 3., 2.15      # NBR 6122, Tabela 1
GAMMA_M_DESLIZAMENTO = 1.4                      # NBR 6122, 6.2.1.1.2
ETA1_NERVURADA = 2.25           # Tabela 8.2 (CA-50)
# 9.3.2.1: «η1 conforme a Tabela 8.2»; Tabela 8.2 (8.3.2, p. 29): CA-25 1,00; CA-50 2,25; CA-60 1,00
ETA1 = {f: _anc.ETA1[a] for a, f in _anc.FYK.items()}   # `concreto.ancoragem` (D-572: CA-60 entalhado)
CATEGORIA_ACO = {250.: 'CA-25', 500.: 'CA-50', 600.: 'CA-60'}
# Tabela 9.1: diâmetro do pino de dobramento dos ganchos, em Ø: (Ø < 20 mm, Ø ≥ 20 mm)
PINO_GANCHO = {250.: (4., 5.), 500.: (5., 8.), 600.: (6., None)}
PONTA_GANCHO_90 = 8.            # 9.4.2.3: gancho em ângulo reto, ponta reta ≥ 8Ø
# Tabela 9.2: diâmetro do pino de dobramento dos estribos, em Øt: (Øt ≤ 10, 10 < Øt < 20, Øt ≥ 20 mm)
PINO_ESTRIBO = {250.: (3., 4., 5.), 500.: (3., 5., 8.), 600.: (3., None, None)}
# 9.4.6.1: gancho dos estribos preferencialmente a 135° (45° interno), ponta reta 5Øt ≥ 5 cm
PONTA_GANCHO_ESTRIBO, PONTA_GANCHO_ESTRIBO_MIN = 5., .05
D_H_TABELA_17_3 = .8            # d/h que reproduz a Tabela 17.3 pelo Md,mín (conferido: ≤ 0,6 %)
RHO_MIN_ABSOLUTO = .0015        # 17.3.5.2.1


def _fyk_chave(fyk):
    return next((k for k in ETA1 if abs(fyk-k) < 1e-6), None)


def eta1(fyk):
    """η1 pela categoria do aço (9.3.2.1 e Tabela 8.2); None se fyk não é de CA-25, CA-50 ou CA-60."""
    k = _fyk_chave(fyk)
    return None if k is None else ETA1[k]


def pino_gancho(phi_mm, fyk):
    """Tabela 9.1: diâmetro do pino D (m) dos ganchos; None fora da tabela (aço desconhecido ou
    CA-60 com Ø ≥ 20 mm)."""
    k = _fyk_chave(fyk)
    if k is None:
        return None
    f = PINO_GANCHO[k][0 if phi_mm < 20 else 1]
    return None if f is None else f*phi_mm/1000


def pino_estribo(phi_t_mm, fyk=500.):
    """Tabela 9.2: diâmetro do pino D (m) dos estribos. Aço fora da tabela (fyk desconhecido ou
    CA-60 com Øt > 10 mm, que não é fabricado) → linha do CA-50."""
    k = _fyk_chave(fyk)
    i = 0 if phi_t_mm <= 10 else 1 if phi_t_mm < 20 else 2
    f = (PINO_ESTRIBO.get(k) or PINO_ESTRIBO[500.])[i] or PINO_ESTRIBO[500.][i]
    return f*phi_t_mm/1000


def gancho_estribo(phi_t_mm, fyk=500.):
    """Comprimento (m) de cada gancho do estribo fechado, além das medidas externas b × h: gancho a
    135° (45° interno), o preferencial da 9.4.6.1, com ponta reta 5Øt ≥ 5 cm, mais o arco da dobra
    no eixo da barra, (135/360)·π·(D + Øt), com o pino D da Tabela 9.2."""
    phi = phi_t_mm/1000
    ponta = max(PONTA_GANCHO_ESTRIBO*phi, PONTA_GANCHO_ESTRIBO_MIN)
    return ponta + 135/360*pi*(pino_estribo(phi_t_mm, fyk) + phi)


def perna_minima_gancho(phi_mm, fyk):
    """Perna externa mínima (m) da barra com gancho a 90° (9.4.2.3, Tabela 9.1): ponta reta 8Ø +
    D/2 + Ø (medida externa da perna, da face inferior da barra horizontal à ponta). None fora da tabela.
    Geometria do gancho a 90°, que a NBR não admite em barras lisas (CA-25: gancho semicircular,
    9.4.2.3); a verificação do CA-25 fica «Não verificado» em detalhamento.ancoragem_flexao."""
    D = pino_gancho(phi_mm, fyk)
    if D is None:
        return None
    phi = phi_mm/1000
    return PONTA_GANCHO_90*phi+D/2+phi


def tabela_17_3_aplicavel(fyk, gamma_c, gamma_s):
    return abs(fyk-500.) < 1e-6 and abs(gamma_c-1.4) < 1e-9 and abs(gamma_s-1.15) < 1e-9


def rho_min_md(fck, fyk, gamma_c, gamma_s, d_h=D_H_TABELA_17_3):
    """17.3.5.2.1: taxa mínima pelo Md,mín = 0,8·W0·fctk,sup (fctk,sup = 1,3·fctm), seção
    retangular b·h (W0 = b·h²/6) com d = d_h·h, diagrama retangular (17.2.2), com o mínimo
    absoluto de 0,15 %. Adimensional (As/(b·h))."""
    ac, lam = bloco(fck)
    fcd, fyd = fck/gamma_c*1000, fyk/gamma_s*1000
    m = .8/6*1.3*fctm(fck)*1000            # Md,mín/(b·h²), kPa
    d = d_h                                 # h = b = 1
    disc = d*d-2*m/(ac*fcd)
    lx = d-sqrt(disc)
    return max(m/(fyd*(d-lx/2)), RHO_MIN_ABSOLUTO)


def rho_min_material(fck, fyk, gamma_c, gamma_s):
    """Tabela 17.3 no seu domínio (CA-50, γc = 1,4, γs = 1,15); fora dele, pelo Md,mín."""
    if tabela_17_3_aplicavel(fyk, gamma_c, gamma_s):
        return rho_min(fck)
    return rho_min_md(fck, fyk, gamma_c, gamma_s)


def rho_min(fck):
    tab = RHO_MIN
    if fck <= tab[0][0]:
        return tab[0][1]/100
    for (f0, r0), (f1, r1) in zip(tab, tab[1:]):
        if fck <= f1:
            return (r0+(r1-r0)*(fck-f0)/(f1-f0))/100
    return tab[-1][1]/100


def coef_k(razao):
    if razao <= TABELA_K[0][0]:
        return TABELA_K[0][1]
    for (r0, k0), (r1, k1) in zip(TABELA_K, TABELA_K[1:]):
        if razao <= r1:
            return k0+(k1-k0)*(razao-r0)/(r1-r0)
    return TABELA_K[-1][1]


def bloco(fck):
    """αc e λ do diagrama retangular (17.2.2)."""
    if fck <= 50:
        return .85, .8
    return .85*(1-(fck-50)/200), .8-(fck-50)/400


def x_d_limite(fck):
    """14.6.4.3: x/d ≤ 0,45 até C50 e ≤ 0,35 acima."""
    return .45 if fck <= 50 else .35


def fctm(fck):
    """8.2.5, p. 23 (MPa): fct,m = 0,3·fck^(2/3) (fck ≤ 50) ou 2,12·ln[1 + 0,1·(fck + 8)] (fck > 50)."""
    return _anc.fctm(fck)                # ponto único, `concreto.ancoragem` (otimização, item 5)


def fctd(fck, gamma_c):
    """fctk,inf/γc, fctk,inf = 0,7·fctm (8.2.5)."""
    return .7*fctm(fck)/gamma_c


def ecs(fck, alpha_e=1.):
    """Módulo secante (8.2.8), MPa."""
    return _mt.ecs(fck, alpha_e)         # ponto único, `normas.materiais_6118` (otimização, item 5)


def area_barra(phi_mm):
    """m²"""
    return pi*(phi_mm/1000)**2/4


def alfa_v2(fck):
    """22.3.2 e 19.5.3.1: αv2 = 1 − fck/250."""
    return 1-fck/250


def fbd(fck, gamma_c, phi_mm, boa_aderencia=True, eta_1=ETA1_NERVURADA):
    """9.3.2.1 (MPa): η1 pela Tabela 8.2 (eta1(fyk): 1,00 CA-25, 2,25 CA-50, 1,00 CA-60), η2 = 1 (boa aderência) ou 0,7, η3 = 1 (Ø < 32 mm) ou (132 − Ø)/100."""
    return _anc.fbd_eta1(fck, phi_mm, eta_1, boa_aderencia, gamma_c)


def lb_basico(phi_mm, fyd_mpa, fbd_mpa):
    """9.4.2.4 (m): ℓb = (Ø/4)·(fyd/fbd) ≥ 25Ø."""
    phi = phi_mm/1000
    return max(phi/4*fyd_mpa/fbd_mpa, 25*phi)


def lb_necessario(lb, phi_mm, alfa, razao):
    """9.4.2.5 (m): ℓb,nec = α·ℓb·As,calc/As,ef ≥ ℓb,mín = máx(0,3ℓb; 10Ø; 100 mm)."""
    return max(alfa*lb*razao, .3*lb, 10*phi_mm/1000, .10)


GAMMA_W = 10.             # kN/m³, peso específico da água (valor usual de projeto)


def boa_aderencia(z_barra, h):
    """9.3.1: boa aderência para barras a até 30 cm da face inferior quando h < 60 cm, ou a
    pelo menos 30 cm abaixo da face superior quando h ≥ 60 cm (z a partir da face inferior)."""
    return z_barra <= .30+1e-12 if h < .60 else h-z_barra >= .30-1e-12

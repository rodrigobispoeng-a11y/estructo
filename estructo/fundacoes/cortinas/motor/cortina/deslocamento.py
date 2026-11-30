"""Deslocamento do topo da cortina em balanço (item 8.17; ESPECIFICACAO, Cálculo da cortina, item 9;
D-77, D-99; item 8.35 — P5 da especificação MELHORIAS_CORTINAS, D-147). Status (D-143 q.6, decisão do
engenheiro): δ ≤ limite → Atende; limite < δ ≤ 3·limite → Atende com aviso; δ > 3·limite → "Não atende
(ELS — deslocamento)", rebaixado a aviso pelo critério `deslocamento_nao_governa`. Cálculo puro, sem
Streamlit.
Unidades: kN, m, kPa; fck e E em MPa nas entradas de rigidez; EI em kN·m²; δ em m (mm na memória).

Convenções (as do item 8.7, `esforcos`): z para baixo a partir do topo do terreno contido (z = 0 =
topo da viga de coroamento); y > 0 = deslocamento para a escavação; p > 0 empurra para a escavação;
M(z) = ∫₀ᶻ p·(z − ζ) dζ (> 0 traciona a face do lado contido) ⇒ EI·y'' = +M, EI·y''' = V,
EI·y'''' = p − k·y (k = mola horizontal por metro de estaca, kN/m²). Por ESTACA ARMADA (larguras
do item 8.6: ESPACADA ativo s; JUSTAPOSTA s; SECANTE 2·s — D-68, D-70, D-89).

Carregamento de SERVIÇO (D-99 hip. 1): o mesmo do ELS-W (item 8.12, D-94): empuxo e água com
γf = 1, sobrecarga ψ1·q (combinação frequente, NBR 8681:2003; NBR 6118:2026, 11.8.3.1); pressões e
equilíbrios refeitos com essas cargas (não lineares em q).

Rigidez (D-77, D-99 hip. 3): EI = EI_fator·Ecs·Ic da estaca ARMADA (EI_fator dos Critérios, padrão
0,7 desde o item 8.29 — proposta do coordenador aceita pelo engenheiro, D-138, sem fonte GEO5;
0,4 até o 8.28). Analogias, não regras para estacas: NBR 6118, 15.7.3 (edição de 2014, a conferir
na de 2023: 0,4 vigas / 0,8 pilares; 0,7 para vigas e pilares com contraventamento só de vigas e
pilares e γz < 1,3); ACI 318-19, Tab. 6.6.3.1.1(a) — 0,70·Ig de pilares para cargas majoradas, e
1,4 vezes isso em serviço (6.6.3.2.2); Ic = π·D⁴/64 (secante: só a secundária, D-70);
NBR 6118:2026, 8.2.8: Eci = αE·5 600·√fck (fck ≤ 50 MPa) ou 21,5·10³·αE·(fck/10 + 1,25)^(1/3)
(50 < fck ≤ 90), αE = 0,7 (arenito, o menor — conservador) por padrão; Ecs = αi·Eci, αi = 0,8 + 0,2·fck/80 ≤ 1,0;
fck = o de cálculo LIMITADO pelo processo executivo (item 8.13, D-95; menor fck → menor E).

Método (a) — balanço engastado no ponto de rotação (D-77; D-99 hip. 2): engaste no ponto de rotação
z0 do equilíbrio-limite de SERVIÇO — o MAIS FUNDO entre o de passivo pleno (Fp = 1) e o de
projeto (Fp dos Critérios), adotado o maior δ — do método da ficha (regra 'maior': os dois
métodos, como a envoltória da D-90); M(z) do mesmo equilíbrio (exato,
`esforcos.curvas`); rotação nula em z0 e, pelo 2º teorema da área de momentos (Timoshenko & Gere,
*Mechanics of Materials*):  δ_a = (1/EI)·∫₀^z0 M(z)·z dz  (Gauss-Legendre de 3 pontos por trecho,
exato para o integrando de grau 4).

Método (b) — viga sobre apoio elástico (Winkler) por DIFERENÇAS FINITAS (D-99 hip. 4 a 7): estaca
do topo (z = 0) ao pé adotado, topo e pé livres; molas só abaixo do fundo de CÁLCULO z_f (com a
sobreescavação, D-76):
Escolha da mola por camada (item 8.35, P5; D-147), nesta ordem:
- `nh` ou `kh` INFORMADO na camada (ou no solo homogêneo) — prioridade sobre a correlação;
- argila mole (nh = 271 kN/m³) só por escolha explícita (`argila_mole` da camada) ou com φ' = 0 e
  su < 25 kPa (consistência mole, Terzaghi & Peck);
- φ' = 0 (não drenado, su = c' da camada — o modelo não tem campo su próprio): kh = 67·su/D;
- φ' > 0, COM OU SEM c': nh de Terzaghi pela compacidade de Meyerhof (abaixo). Até o 8.34 toda
  camada com c' > 0 recebia nh = 271 (regra mantida como `mola_coesivo` 'argila_mole' dos Critérios,
  só por escolha em Critérios; arquivos salvos antes do 8.35 recebem 'phi', decisão do engenheiro);
- solo com φ' > 0: k(z) = nh·(z − z_f) (Terzaghi, 1955, *Evaluation of coefficients of
  subgrade reaction*, Géotechnique 5(4); valores de nh para estacas em areia, 7/21/56 e 4/14/34
  t/ft³, em kN/m³ 2 200/6 600/17 600 seca ou úmida e 1 300/4 400/10 700 submersa — como reproduzidos
  no HK Code of Practice for Foundations e no GEO Publication 1/2006 — a conferir); a compacidade sai
  de φ' pela correlação de Meyerhof (1956) (φ' < 35° fofa/muito fofa; 35–40° média; ≥ 40° compacta),
  submersa abaixo do NA mais raso informado;
- argila mole: k(z) = nh·(z − z_f) com nh = 271 kN/m³ (argila mole normalmente adensada, limite
  inferior de Davisson & Prakash, 1963, como reproduzido em Tan, Gue & Fong, 2009, Tab. 1, após
  Prakash & Sharma, 1990 — a conferir), com aviso "molas de solo coesivo estimadas";
- φ' = 0 (não drenado, c = su ≥ 25 kPa): k constante = kh·D = 67·su (Davisson, 1970, *Lateral load
  capacity of piles*, HRR 333: kh = 67·su/B, mola por metro = kh·B) — a conferir; também com o aviso;
- kh informado: k = kh·D constante (kN/m² por metro de estaca); nh informado: k = nh·(z − z_f);
- mola por metro de ESTACA (nh·z' independe de B; nas justapostas/secantes a largura maior que D é
  ignorada — conservador);
- carga (item 8.37b, revisão 1 — D-153; até então D-99 hip. 5, só acima do fundo): ativo de
  serviço acima do fundo de cálculo + água líquida u_c − u_e em toda a estaca e, ABAIXO do fundo, as
  pressões iniciais dos dois lados: ativo do lado contido − K0·σ'v do lado escavado (K0 de Jaky,
  solo NA — conservador), parcela negativa desprezada (`carga_e_molas`);
- reação das molas limitada (patamar): para a escavação ≤ σp − σ0,e (passivo pleno do lado escavado
  menos a pressão inicial em repouso), para o lado contido ≤ (σp,c − σa,c) + (σ0,e − σa,e) (por
  estaca, Fp = 1) — molas elastoplásticas resolvidas por iteração de conjunto ativo; sem equilíbrio
  → aviso de mecanismo;
- MDF consistente com a energia: U = Σ ½·EI·((y_{i−1} − 2y_i + y_{i+1})/h²)²·h (nós internos;
  M = V = 0 nas pontas são as condições naturais) + Σ ½·k_i·y_i² − Σ f_i·y_i, com k_i = ∫k·N_i e
  f_i = ∫p·N_i exatos (Simpson nos sub-trechos lineares, N_i = funções-chapéu) — erro O(h²);
  momento aplicado no topo pelo trabalho −M0·y'(0), y'(0) ≈ (−3y₀ + 4y₁ − y₂)/(2h). Validação
  nos testes: Hetényi (1946), viga semi-infinita com k constante, y0 = 2Hβ/k + 2M0β²/k; Matlock &
  Reese (nh linear) recalculado por tiro.

Adotado (item 8.37e, decisão do engenheiro, D-155; `deslocamento_metodo` dos Critérios) δ = δ_b
(padrão 'viga_molas'; o (a) fica informativo) ou δ = máx(δ_a, δ_b) ('maior', a regra até o 8.37d);
limite = desloc_limite·H (padrão H/200, D-77) com H = altura de
escavação de projeto. Status (item 8.35; D-147, revê D-77/D-106): δ ≤ limite → Atende; até
3·limite → "Atende" com `aviso` True; acima de 3·limite → "Não atende (ELS — deslocamento)", ou
"Atende" com aviso se `deslocamento_nao_governa` (decisão registrada na memória). Sanidade: δ_b/δ_a > 5
→ aviso "modelos de deslocamento divergem — conferir molas".

Fases com apoios (P2, item 8.37b): o método (a) não se aplica (`metodo_a_aplicavel`); o
deslocamento vem da viga sobre molas com apoios (`apoios.analise_fase`, que reaproveita
`carga_e_molas`, `_nodal` e `_diag_molas` deste módulo; D-153).

Hipóteses e escolhas: docs/DUVIDAS.md D-77, D-99, D-147.
"""
import math

import numpy as np
from scipy.linalg import LinAlgError, solveh_banded

from estructo.fundacoes.cortinas.motor import dimensionamento as DM
from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
from estructo.fundacoes.cortinas.motor.cortina import largura as LG
from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
from estructo.fundacoes.cortinas.motor.cortina.pressoes import Diagrama
from estructo.fundacoes.cortinas.motor.empuxo import GAMMA_W as GAMMA_W_
from estructo.fundacoes.cortinas.motor import unidades as _U  # item 8.78b: textos no sistema da tela

ATENDE, NAO_ATENDE, NAO_VERIFICADO = EST.ATENDE, EST.NAO_ATENDE, EST.NAO_VERIFICADO
ELEMENTO = 'estaca'
VERIFICACAO = 'Deslocamento do topo (estimativa)'
TOL = 1e-9
FONTE = ('D-77, D-147 (estimativa; aviso até 3× o limite, Não atende acima; EI = fator·Ec·Ic, NBR 6118:2026 15.7.3 e 8.2.8); balanço '
         'engastado no ponto de rotação (área de momentos); viga sobre apoio elástico por '
         'diferenças finitas (Hetényi, 1946; nh de Terzaghi, 1955, por φ\' via Meyerhof, 1956; '
         'kh = 67·su de Davisson, 1970); D-99')
H_ALVO = 0.01            # m, passo alvo da malha do MDF
N_MIN, N_MAX = 400, 3000  # nº de elementos do MDF
ITER_MAX = 200

# Terzaghi (1955): nh (kN/m³) para estacas em areia — (seca/úmida, submersa) por compacidade
NH_TERZAGHI = {'fofa': (2200., 1300.), 'media': (6600., 4400.), 'compacta': (17600., 10700.)}
KH_DAVISSON = 67.        # Davisson (1970): kh·B = 67·su (kN/m², por metro de estaca)
# solo coesivo drenado (c' > 0): nh de argila mole normalmente adensada, limite inferior da faixa
# 271–543 kN/m³ de Davisson & Prakash (1963), como reproduzida em Tan, Gue & Fong (2009), Tab. 1
# (após Prakash & Sharma, 1990) — a conferir no original (D-99 hip. 4)
NH_COESIVO = 271.
SU_ARGILA_MOLE = 25.     # kPa: su < 25 → argila mole (Terzaghi & Peck, consistência "mole" 12–25 kPa; P5)
# item 8.35 (P5; D-143 q.6, decisão do engenheiro): acima de FATOR_NAO_ATENDE × limite → Não atende (ELS)
FATOR_NAO_ATENDE = 3.
RAZAO_DIVERGENCIA = 5.   # δ_b/δ_a acima disso → aviso de modelos divergentes (P5.3)
# item 8.37e (D-155, decisão do engenheiro): δ adotado — 'viga_molas' (só o método (b); o (a) fica
# informativo) ou 'maior' (máx(a; b), a regra até o 8.37d); `criteria['cortina']['deslocamento_metodo']`
METODOS = ('viga_molas', 'maior')
METODO_PADRAO = 'viga_molas'
# regra da mola em solo com φ' > 0 e c' > 0 (`criteria['cortina']['mola_coesivo']`): 'phi' (padrão do
# 8.35, nh por φ') ou 'argila_mole' (nh 271, a regra até o 8.34, só por escolha em Critérios)
MOLA_COESIVO = ('phi', 'argila_mole')
ALPHA_E_PADRAO = 0.7     # αE do arenito (NBR 6118:2026, 8.2.8): o menor, conservador (D-99 hip. 3)
A_CONFERIR = ("a conferir: nh de Terzaghi (1955) via HK Code of Practice for Foundations / GEO "
              "Publication 1/2006; compacidade por φ' de Meyerhof (1956); kh = 67·su de Davisson "
              "(1970); nh de argila mole de Davisson & Prakash (1963) via Tan, Gue & Fong (2009)")
AVISO_COESIVO = ("Molas de solo coesivo estimadas: abaixo do fundo há camada de argila mole (nh = 271 "
                 "kN/m³) ou não drenada (kh = 67·su/D), por valor bibliográfico conservador — a "
                 "conferir; informar kh ou nh da camada (Solo e cargas) por ensaio/correlação local "
                 "se o deslocamento importar (D-99, D-147).")
AVISO_DIVERGENCIA = ("Modelos de deslocamento divergem — conferir molas: δ da viga sobre molas (b) maior "
                     "que 5 vezes o do balanço no ponto de rotação (a) (D-147).")
ESTADO_ELS = 'Não atende (ELS — deslocamento)'
_GAUSS3 = ((-math.sqrt(.6), 5 / 9), (0., 8 / 9), (math.sqrt(.6), 5 / 9))


def _n(v, casas=2):
    return f'{v:.{casas}f}'.replace('.', ',')


def _mm(v, casas=1):
    return _n(v * 1000., casas)


# ============================================================================= rigidez
def modulo_elasticidade(fck, alpha_E=ALPHA_E_PADRAO):
    """NBR 6118:2026, 8.2.8 (MPa): Eci = αE·5 600·√fck (20 ≤ fck ≤ 50) ou
    21,5·10³·αE·(fck/10 + 1,25)^(1/3) (55 ≤ fck ≤ 90); αi = 0,8 + 0,2·fck/80 ≤ 1,0; Ecs = αi·Eci.
    αE: 1,2 basalto/diabásio, 1,0 granito/gnaisse, 0,9 calcário, 0,7 arenito (PADRÃO: o menor,
    conservador — D-99 hip. 3)."""
    if not fck > 0 or not alpha_E > 0:
        raise ValueError('fck e αE devem ser > 0.')
    if fck <= 50. + TOL:
        Eci = alpha_E * 5600. * math.sqrt(fck)
    else:
        Eci = 21.5e3 * alpha_E * (fck / 10. + 1.25) ** (1. / 3.)
    ai = min(0.8 + 0.2 * fck / 80., 1.0)
    return dict(Eci=Eci, alpha_i=ai, Ecs=ai * Eci, fck=float(fck), alpha_E=float(alpha_E))


def inercia_circular(D):
    """Ic = π·D⁴/64 (m⁴), seção bruta circular."""
    return math.pi * D ** 4 / 64.


def rigidez_estaca(D, fck, EI_fator=0.4, alpha_E=ALPHA_E_PADRAO):
    """EI = EI_fator·Ecs·Ic (kN·m²) da estaca armada (D-77; D-99 hip. 3)."""
    if not 0 < EI_fator <= 1:
        raise ValueError('Fator de redução de EI deve estar em (0; 1].')
    e = modulo_elasticidade(fck, alpha_E)
    Ic = inercia_circular(D)
    return dict(e, Ic=Ic, EI_fator=float(EI_fator), EI=EI_fator * e['Ecs'] * 1000. * Ic, D=float(D))


# ============================================================================= (a) balanço
def deslocamento_balanco(curvas, z0, EI, z_topo=0.):
    """Deslocamento de z_topo de um balanço engastado em z0 (tangente vertical da estaca em z0)
    com o diagrama M(z) de `curvas` (esforcos.Curvas): δ = (1/EI)·∫_{z_topo}^{z0} M(z)·(z − z_topo)
    dz (2º teorema da área de momentos). Integração exata por trecho (M cúbico; Gauss 3 pontos)."""
    if not EI > 0:
        raise ValueError('EI deve ser > 0.')
    tot = 0.
    for tr in curvas.trechos:
        a, b = max(tr[0], z_topo), min(tr[1], z0)
        if b <= a + 1e-14:
            continue
        m, r = (a + b) / 2., (b - a) / 2.
        for x, w in _GAUSS3:
            z = m + r * x
            tot += w * r * ES.Curvas._vm(tr, z)[1] * (z - z_topo)
    return tot / EI


# ============================================================================= molas
def _num_informado(v):
    return v is not None and v is not False


NU_SOLO = 0.3         # item 8.41c (D-157): ν fixo na conversão de E em Eoed


def kh_schmitt(E, EI_m, nu=NU_SOLO):
    """Módulo de reação horizontal (kN/m³) a partir de E (MPa) da camada e de EI (kN·m²/m) da parede: Eoed = E·(1 − ν)/((1 + ν)·(1 − 2ν)) (elasticidade,
    deformação lateral impedida); kh = 2,1·Eoed^(4/3)/EI^(1/3), com Eoed em kPa (Schmitt, 1995, Revue Française de Géotechnique 71; item 8.41c, D-157)."""
    if not E > 0 or not EI_m > 0:
        raise ValueError('Mola por E: E e EI devem ser > 0.')
    Eoed = E * 1000. * (1. - nu) / ((1. + nu) * (1. - 2. * nu))
    return 2.1 * Eoed ** (4. / 3.) / EI_m ** (1. / 3.)


def mola_solo(phi, c=0., submerso=False, D=None, nh=None, kh=None, argila_mole=False, regra='phi', E=None, EI_m=None):
    """Mola horizontal do solo abaixo do fundo (item 8.35, P5; D-147; antes D-99 hip. 4), nesta ordem:
    1. `nh` (kN/m³) ou `kh` (kN/m³) INFORMADO — prioridade sobre qualquer correlação (origem
       'informado'); kh → mola por metro k = kh·D (constante); nh → k = nh·(z − z_f);
    1a. `E` (MPa) informado (item 8.41c, D-157): kh de Schmitt com `EI_m` (kN·m²/m), k = kh·D, como o kh informado;
    2. argila mole por escolha explícita (`argila_mole`) → nh = 271 kN/m³ (Davisson & Prakash, 1963,
       via Tan, Gue & Fong, 2009, Tab. 1 — a conferir);
    3. φ' = 0 (não drenado; su = c, o modelo guarda a resistência não drenada no c da camada):
       su < 25 kPa → argila mole (nh 271; Terzaghi & Peck, consistência mole 12–25 kPa); senão
       kh = 67·su/D (Davisson, 1970) e k = kh·D = 67·su;
    4. `regra` 'argila_mole' (a regra até o 8.34, escolhida em Critérios) e c' > 0 → nh 271;
    5. φ' > 0, com ou sem c' → nh de Terzaghi (1955) pela compacidade de Meyerhof (1956) (φ' < 35°
       fofa; 35° ≤ φ' < 40° média; ≥ 40° compacta), seca/úmida ou submersa.
    Devolve {nh (kN/m³) ou None, k (kN/m², constante) ou None, kh (kN/m³) ou None, classe, coesivo
    (aviso de mola bibliográfica de argila), submerso, origem ('informado' | 'correlacao'), motivo,
    fonte}. Valores bibliográficos a conferir (A_CONFERIR)."""
    if regra not in MOLA_COESIVO:
        raise ValueError(f"Regra da mola em solo coesivo: {MOLA_COESIVO}.")
    sub = bool(submerso)
    inf_nh, inf_kh = _num_informado(nh), _num_informado(kh)
    if inf_nh and inf_kh:
        raise ValueError('Mola: informe nh OU kh da camada, não os dois.')
    if inf_nh:
        if not nh > 0:
            raise ValueError('Mola: nh informado deve ser > 0.')
        return dict(nh=float(nh), k=None, kh=None, classe='informado', coesivo=False, submerso=sub,
                    origem='informado', motivo='nh informado na camada',
                    fonte='informado pelo usuário (prioridade sobre a correlação; P5)')
    if inf_kh:
        if not kh > 0 or not (D or 0) > 0:
            raise ValueError('Mola: kh informado e D devem ser > 0.')
        return dict(nh=None, k=float(kh) * D, kh=float(kh), classe='informado', coesivo=False,
                    submerso=sub, origem='informado', motivo='kh informado na camada',
                    fonte='informado pelo usuário: k = kh·D (prioridade sobre a correlação; P5)')
    if _num_informado(E):
        if not (D or 0) > 0 or not (EI_m or 0) > 0:
            raise ValueError('Mola por E: D e EI devem ser > 0.')
        kh_ = kh_schmitt(E, EI_m)
        return dict(nh=None, k=kh_ * D, kh=kh_, E=float(E), classe='informado', coesivo=False, submerso=sub,
                    origem='informado', motivo='E informado na camada',
                    fonte='kh = 2,1·Eoed^(4/3)/EI^(1/3), Schmitt (1995), ν = 0,3 (prioridade sobre a correlação)')
    mole = dict(nh=NH_COESIVO, k=None, kh=None, classe='argila_mole', coesivo=True, submerso=sub,
                origem='correlacao',
                fonte='Davisson & Prakash (1963), argila mole NA, limite inferior (a conferir)')
    if argila_mole:
        return dict(mole, motivo='argila mole por escolha do usuário')
    if phi <= TOL:
        if not c > 0:
            raise ValueError("Mola: φ' = 0 exige su = c > 0.")
        if c < SU_ARGILA_MOLE - TOL:
            return dict(mole, motivo=f"φ' = 0 e su < {_n(_U.vt(SU_ARGILA_MOLE, 'pressao'), 0)} {_U.ut('pressao')} (argila mole)")
        kh_ = KH_DAVISSON * c / D if (D or 0) > 0 else None
        return dict(nh=None, k=KH_DAVISSON * c, kh=kh_, classe='nao_drenado', coesivo=True,
                    submerso=sub, origem='correlacao', motivo="φ' = 0 (não drenado, su = c)",
                    fonte='Davisson (1970): kh = 67·su/D (a conferir)')
    if regra == 'argila_mole' and c > TOL:
        return dict(mole, motivo="c' > 0 com a regra até o 8.34 (Critérios: argila mole)")
    classe = 'fofa' if phi < 35. - TOL else ('media' if phi < 40. - TOL else 'compacta')
    nh_ = NH_TERZAGHI[classe][1 if submerso else 0]
    return dict(nh=nh_, k=None, kh=None, classe=classe, coesivo=False, submerso=sub,
                origem='correlacao', motivo="φ' > 0" + (" (c' não muda a mola)" if c > TOL else ''),
                fonte="Terzaghi (1955) nh; compacidade por φ' (Meyerhof, 1956) (a conferir)")


def nh_solo(phi, c=0., submerso=False, regra='phi', D=None):
    """Compatibilidade (até o 8.34): `mola_solo` sem dado informado."""
    return mola_solo(phi, c, submerso, D=D, regra=regra)


def mola_informada(camada):
    """Dados de mola de uma camada / do solo homogêneo (dict do modelo): {nh, kh, argila_mole}."""
    return dict(nh=camada.get('nh'), kh=camada.get('kh'), argila_mole=bool(camada.get('argila_mole')), E=camada.get('E'))


def _diag_molas(perfil, z_f, L, z_w, D=None, regra='phi', EI_m=None):
    """Diagrama k(z) (kN/m²) de 0 a L: nulo acima de z_f; por camada (`mola_solo`, com o nh/kh
    informado da camada em perfil[i]['mola']), nh·(z − z_f) ou k constante, com a troca seca →
    submersa em z_w (None = sem NA). Devolve (Diagrama, [descrições por trecho])."""
    pts = [(0., 0.), (z_f, 0.)] if z_f > TOL else [(0., 0.)]
    desc = []
    cortes = sorted({z_f, L} | {k['z0'] for k in perfil if z_f < k['z0'] < L}
                    | {k['z1'] for k in perfil if z_f < k['z1'] < L}
                    | ({z_w} if z_w is not None and z_f < z_w < L else set()))
    for a, b in zip(cortes, cortes[1:]):
        if b - a <= TOL:
            continue
        m = (a + b) / 2.
        cam = next((k for k in perfil if k['z0'] - TOL <= m <= k['z1'] + TOL), perfil[-1])
        sub = z_w is not None and m > z_w
        d = mola_solo(cam['phi'], cam['c'], sub, D=D, regra=regra, EI_m=EI_m, **(cam.get('mola') or {}))
        if d['nh'] is not None:
            va, vb = d['nh'] * (a - z_f), d['nh'] * (b - z_f)
        else:
            va = vb = d['k']
        pts += [(a, va), (b, vb)]
        desc.append(dict(z1=a, z2=b, phi=cam['phi'], c=cam['c'], **d))
    return Diagrama.de_pontos(pts), desc


# ============================================================================= (b) Winkler (MDF)
def _janela(d, a, b):
    """Diagrama d restrito a [a, b], completado com zeros fora do domínio de d."""
    tr = list(d._recortes(max(a, d.z_ini), min(b, d.z_fim)))
    if d.z_ini > a + TOL:
        tr.insert(0, (a, d.z_ini, 0., 0.))
    if d.z_fim < b - TOL:
        tr.append((d.z_fim, b, 0., 0.))
    return Diagrama(tuple(tr))


def _reta_vetor(diag, a, b):
    """Versão vetorizada de `Diagrama._reta` (pressoes.py) para os sub-trechos [a_j, b_j]: o trecho
    de d que contém o ponto médio (busca binária e vizinhos i, i − 1, i + 1 com folga TOL, na mesma
    ordem e com a mesma aritmética de ponto flutuante da versão escalar). Item 8.36b."""
    tr = np.asarray(diag.trechos, dtype=float)
    z1, z2, v1, v2 = tr[:, 0], tr[:, 1], tr[:, 2], tr[:, 3]
    m = (a + b) / 2
    i = np.maximum(np.searchsorted(z1, m, side='right') - 1, 0)       # bisect.bisect_right
    nt = len(tr)
    j = np.full(len(m), -1)
    for cand in (i, i - 1, i + 1):
        ok = (j < 0) & (cand >= 0) & (cand < nt)
        cc = np.clip(cand, 0, nt - 1)
        ok &= (z1[cc] - TOL <= m) & (m <= z2[cc] + TOL)
        j = np.where(ok, cc, j)
    if np.any(j < 0):
        raise ValueError('Diagrama: intervalo fora do domínio.')
    z1, z2, v1, v2 = z1[j], z2[j], v1[j], v2[j]
    return v1 + (v2 - v1) * (a - z1) / (z2 - z1), v1 + (v2 - v1) * (b - z1) / (z2 - z1)


def _nodal(diag, zs):
    """f_i = ∫ d(z)·N_i(z) dz (N_i = chapéu na malha zs), exato: Simpson em cada sub-trecho em que d
    e N_i são lineares. Item 8.36b: vetorizado (numpy) com as MESMAS operações, na mesma ordem, da
    versão em laço (soma por nó na ordem dos sub-trechos, `np.bincount` sequencial) — resultado
    idêntico bit a bit."""
    zs = np.asarray(zs, dtype=float)
    N = len(zs)
    br = [z for z in diag.quebras() if zs[0] + TOL < z < zs[-1] - TOL]
    pts = np.unique(np.concatenate([zs, np.asarray(br, dtype=float)]))
    a, b = pts[:-1], pts[1:]
    sel = ~(b - a <= 1e-13)
    a, b = a[sel], b[sel]
    if not len(a):
        return np.zeros(N)
    m = (a + b) / 2.
    e = np.minimum(np.maximum(np.searchsorted(zs, m) - 1, 0), N - 2)
    za, h = zs[e], zs[e + 1] - zs[e]
    va, vb = _reta_vetor(diag, a, b)
    vm = (va + vb) / 2.
    w = (b - a) / 6.
    na, nm, nb = (a - za) / h, (m - za) / h, (b - za) / h
    fe = w * (va * (1 - na) + 4 * vm * (1 - nm) + vb * (1 - nb))
    fd = w * (va * na + 4 * vm * nm + vb * nb)
    # acumulação intercalada (e_k, e_k + 1) na ordem k dos sub-trechos — a mesma da versão em laço
    idx = np.empty(2 * len(e), dtype=np.intp)
    idx[0::2], idx[1::2] = e, e + 1
    val = np.empty(2 * len(e))
    val[0::2], val[1::2] = fe, fd
    return np.bincount(idx, weights=val, minlength=N).astype(float)


def viga_winkler(L, EI, p, k, P_topo=0., M_topo=0., n=None, r_lim_pos=None, r_lim_neg=None):
    """Viga de 0 a L (z para baixo), pontas livres, sobre molas k(z) (Diagrama, kN/m² por metro)
    com a carga distribuída p(z) (Diagrama, kN/m, > 0 para y > 0), força P_topo e momento M_topo
    no topo (convenção de `esforcos`: M_topo = H·e de uma força H a e acima do topo). Reação das
    molas limitada por r_lim_pos (para y > 0) e r_lim_neg (para y < 0) (Diagramas ≥ 0, None = sem
    limite). Diferenças finitas consistentes com a energia (cabeçalho), n elementos (padrão:
    passo ~1 cm, entre 400 e 3 000).
    Devolve {z, y, M, V, y_topo, rot_topo, n, h, convergiu, mecanismo, iteracoes, plastificados,
    mensagem}."""
    if not L > 0 or not EI > 0:
        raise ValueError('L e EI devem ser > 0.')
    n = int(n) if n is not None else int(min(max(math.ceil(L / H_ALVO), N_MIN), N_MAX))
    if n < 4:
        raise ValueError('Malha do MDF: ao menos 4 elementos.')
    zs = np.linspace(0., L, n + 1)
    h = L / n
    N = n + 1
    f = _nodal(_janela(p, 0., L), zs)
    f[0] += P_topo
    f[0] += 3. * M_topo / (2. * h)
    f[1] -= 4. * M_topo / (2. * h)
    f[2] += M_topo / (2. * h)
    ks = np.maximum(_nodal(_janela(k, 0., L), zs), 0.)
    rp = np.full(N, np.inf) if r_lim_pos is None else np.maximum(_nodal(_janela(r_lim_pos, 0., L), zs), 0.)
    rn = np.full(N, np.inf) if r_lim_neg is None else np.maximum(_nodal(_janela(r_lim_neg, 0., L), zs), 0.)
    c = EI / h ** 3
    d0 = np.full(N, 6.)
    d0[0] = d0[-1] = 1.
    d0[1] = d0[-2] = 5.
    d1 = np.full(N - 1, -4.)
    d1[0] = d1[-1] = -2.
    base = np.zeros((3, N))
    base[2] = c * d0
    base[1, 1:] = c * d1
    base[0, 2:] = c
    estado = np.zeros(N, dtype=int)        # 0 elástica; +1 patamar (y > 0); −1 patamar (y < 0)
    y = np.zeros(N)
    convergiu = mecanismo = False
    it = 0
    vistos = set()
    msg = ''
    for it in range(1, ITER_MAX + 1):
        el = (estado == 0) & (ks > 0)
        if np.count_nonzero(el) < 2:
            mecanismo, msg = True, ('Molas do solo todas no patamar: sem equilíbrio elástico '
                                    '(mecanismo) — o passivo não equilibra as cargas de serviço.')
            break
        ab = base.copy()
        ab[2] += np.where(estado == 0, ks, 0.)
        ff = f - np.where(estado == 1, rp, 0.) + np.where(estado == -1, rn, 0.)
        try:
            y = solveh_banded(ab, ff)
        except (LinAlgError, ValueError):
            mecanismo, msg = True, 'Sistema singular (mecanismo): sem molas suficientes.'
            break
        fe = ks * y
        novo = estado.copy()
        novo[(estado == 0) & (fe > rp)] = 1
        novo[(estado == 0) & (fe < -rn)] = -1
        novo[(estado == 1) & (fe < rp * (1 - 1e-9))] = 0
        novo[(estado == -1) & (fe > -rn * (1 - 1e-9))] = 0
        if np.array_equal(novo, estado):
            convergiu = True
            break
        chave = novo.tobytes()
        if chave in vistos:
            msg = 'Iteração das molas com patamar em ciclo (não convergiu).'
            break
        vistos.add(chave)
        estado = novo
    else:
        msg = 'Iteração das molas com patamar não convergiu.'
    M = np.zeros(N)
    M[1:-1] = EI * (y[:-2] - 2 * y[1:-1] + y[2:]) / h ** 2
    V = np.gradient(M, h)
    rot = (-3 * y[0] + 4 * y[1] - y[2]) / (2 * h)
    return dict(z=zs.tolist(), y=y.tolist(), M=M.tolist(), V=V.tolist(), y_topo=float(y[0]),
                rot_topo=float(rot), n=n, h=h, convergiu=convergiu, mecanismo=mecanismo,
                iteracoes=it, plastificados=int(np.count_nonzero(estado)), mensagem=msg)


# ============================================================================= trecho
def _check(estado, valor, limite, detalhe, memoria=None, **extra):
    return DM._check(ELEMENTO, VERIFICACAO, estado, valor, limite, detalhe, FONTE, memoria, **extra)


def status_deslocamento(delta, limite, nao_governa=False):
    """Status do deslocamento do topo (item 8.35, P5.4; D-143 q.6, decisão do engenheiro; D-147,
    revê D-77/D-106): δ ≤ limite → Atende; limite < δ ≤ FATOR_NAO_ATENDE·limite → Atende com aviso;
    δ > FATOR_NAO_ATENDE·limite → Não atende (ELS — deslocamento), ou Atende com aviso se o engenheiro
    marcou "deslocamento não governa" (`nao_governa_aplicado` True: a memória registra a decisão).
    Comparações com folga relativa de 1e-9 (δ = limite e δ = 3·limite exatos ficam do lado que atende).
    Devolve {estado, aviso, acima_3x, nao_governa_aplicado}."""
    tol = 1e-9 * max(abs(limite), 1e-12)
    acima = delta > limite + tol
    acima3 = delta > FATOR_NAO_ATENDE * limite + tol
    if acima3 and not nao_governa:
        return dict(estado=NAO_ATENDE, aviso=False, acima_3x=True, nao_governa_aplicado=False)
    return dict(estado=ATENDE, aviso=bool(acima), acima_3x=bool(acima3),
                nao_governa_aplicado=bool(acima3 and nao_governa))


def metodo_a_aplicavel(apoios=None):
    """Ponto de extensão do P5.5 (fases com apoios, item 8.37b): com apoios (laje, estronca, tirante)
    o deslocamento vem só da viga sobre molas com apoios — o balanço no ponto de rotação (a) não se
    aplica (item 8.37b: as fases com apoios usam `apoios.analise_fase`; o bloco `cortina.apoios` do
    trecho continua validado vazio — os apoios entram pelas fases)."""
    return not apoios


def _nao_verificado(msg, limite=None):
    ck = _check(NAO_VERIFICADO, None, limite, msg, [msg], aviso=False)
    return dict(estado=NAO_VERIFICADO, delta=None, limite=limite, aviso=False, avisos=[],
                checks=[ck], mensagem=msg, metodo_a=None, metodo_b=None, EI=None, divergem=False,
                nao_governa=False)


def _metodos(ficha):
    """Resultados por método calculados (FichaAdotada: completo/blum; FichaCortina: ela mesma)."""
    if hasattr(ficha, 'adotada'):
        return [r for r in (ficha.completo, ficha.blum) if r is not None]
    return [ficha]


def _metodo_a(ficha_s, EI):
    """Balanço no ponto de rotação (D-99 hip. 2): para cada método calculado, os equilíbrios de
    serviço com passivo pleno (Fp = 1) e de projeto (Fp dos Critérios); adotado o z0 MAIS FUNDO /
    maior δ (conservador)."""
    casos = []
    for r in _metodos(ficha_s):
        vistos = []
        for nome, e in (('pleno', getattr(r, 'eq_sem_fator', None)),
                        ('projeto', getattr(r, 'eq', None))):
            if e is None or isinstance(e, str) or any(e is x for x in vistos):
                continue
            vistos.append(e)
            cv = ES.curvas_equilibrio(e)       # = caso_equilibrio(nome, e).curvas (item 8.36b)
            casos.append(dict(metodo=r.metodo, equilibrio=nome, Fp=e.Fp, z0=e.z0, z_pe=e.z_pe,
                              delta=deslocamento_balanco(cv, e.z0, EI)))
    if not casos:
        return None
    gov = max(casos, key=lambda d: (d['delta'], d['z0']))
    return dict(delta=gov['delta'], metodo=gov['metodo'], equilibrio=gov['equilibrio'],
                Fp=gov['Fp'], z0=gov['z0'], casos=casos)


def repouso_escavado(pc):
    """Pressão INICIAL em repouso do lado escavado abaixo do fundo de cálculo, por metro:
    σ0,e(z) = K0·σ'v,e(z), K0 = 1 − sen φ' da camada (Jaky, 1944; solo normalmente adensado — o
    menor K0: hipótese conservadora para a carga líquida), σ'v,e medido do fundo de cálculo com a
    água do lado escavado — o mesmo σ'v do passivo: Kp·σ'v,e = σp − 2c'√Kp (`pressoes`, Das cap. 7),
    dividido pelo Kp da camada. Nulo acima de z_f. Item 8.37b (D-153)."""
    base = pc.passivo - pc.passivo_coesao
    trs = []
    for z1, z2, v1, v2 in base.trechos:
        m = (z1 + z2) / 2.
        if m <= pc.z_fundo + TOL:
            trs.append((z1, z2, 0., 0.))
            continue
        k = next((j for j, (a, b, _) in enumerate(pc.phi_camadas) if a - TOL <= m <= b + TOL),
                 len(pc.phi_camadas) - 1)
        k0 = pc.k0_camadas[k] if pc.k0_camadas else 1. - math.sin(math.radians(pc.phi_camadas[k][2]))   # item 8.75 (D-207)
        f = k0 / pc.Kp_camadas[k]
        trs.append((z1, z2, v1 * f, v2 * f))
    return Diagrama(tuple(trs))


def carga_e_molas(seg_s, larg, z_pe, agua_escavado=None):
    """Carga, molas e patamares da viga sobre molas por estaca armada (método (b) e viga com apoios
    do item 8.37b, `apoios`): pressões do trecho até z_pe + 1 m, por estaca (`larg`), molas por
    camada (`_diag_molas`; item 8.35, D-147).
    Carga (item 8.37b, revisão 1 — D-153; substitui a D-99 hip. 5, que só carregava acima do fundo):
    - acima do fundo de cálculo z_f: o empuxo do lado contido (da fase) + água líquida u_c − u_e;
    - abaixo de z_f: PRESSÕES INICIAIS dos dois lados — o empuxo do lado contido menos a pressão em
      repouso do lado escavado σ0,e = K0·σ'v,e (`repouso_escavado`), + água líquida; a parcela
      negativa (contido abaixo do repouso do lado escavado, em profundidade) é desprezada (do lado da
      segurança). Modelo de "molas com tensões iniciais" (Becci & Nova, 1987; CIRIA C580, 5.4).
    Patamares (D-99 hip. 6, revistos para as pressões iniciais), por estaca e com Fp = 1: para a
    escavação r ≤ σp,e − σ0,e (o lado escavado vai do repouso ao passivo; o contido mantém o empuxo,
    sem alívio — hipótese conservadora); para o lado contido r ≤ (σp,c − σa,c) + (σ0,e − σa,e).
    Larguras: o empuxo do lado contido e a pressão inicial do lado escavado na largura do ativo
    (s; SECANTE 2·s), os passivos nas do item 8.6.
    Devolve dict(pc, z_fundo, carga, lim_pos, lim_neg, molas (Diagrama k), desc, z_w, regra,
    sigma0_escavado)."""
    # agua_escavado: cenário da água do lado escavado da ficha de serviço (caso duplo, D-108)
    pcm = PR.pressoes_trecho(seg_s, z_max=z_pe + 1., agua_escavado=agua_escavado)
    pc = LG.por_estaca(pcm, larg)
    zf = pc.z_fundo
    L = z_pe
    agua = _janela(pc.u_contido - pc.u_escavado, 0., L)

    def baixo(d):                           # d restrito a [z_f, L], zeros de 0 a z_f
        return _janela(Diagrama(tuple(d._recortes(zf, L))), 0., L)

    zero = Diagrama.nulo(0., L)
    s0 = baixo(repouso_escavado(pcm) * float(larg['ativo']))
    liq = (baixo(pc.ativo) - s0).maximo(zero)
    carga = _janela(Diagrama(tuple(pc.ativo._recortes(0., zf))), 0., L) + liq + agua
    lim_pos = (baixo(pc.passivo) - s0).maximo(zero)
    lim_neg = (baixo(pc.passivo_contido) - baixo(pc.ativo) + s0
               - baixo(pc.ativo_escavado)).maximo(zero)
    zws = [z for z in (pc.z_w_contido, pc.z_w_escavado) if z is not None]
    z_w = min(zws) if zws else None
    # item 8.35 (P5; D-147): nh/kh informado e argila mole por camada (a última vai até o pé)
    camadas = PR.camadas_trecho(seg_s)
    if not seg_s['soil'].get('layers'):
        camadas[0].update(mola_informada(seg_s['soil']))
    perfil = PR._perfil(camadas, L)
    for k, cam in zip(perfil, camadas):
        k['mola'] = mola_informada(cam)
    regra = seg_s['criteria']['cortina'].get('mola_coesivo', 'phi')
    EI_m = None
    if any(k['mola'].get('E') is not None for k in perfil):     # item 8.41c (D-157): EI da estaca armada por metro de parede
        from estructo.fundacoes.cortinas.motor.cortina import processo as PRC
        c = seg_s['cortina']
        EI_m = rigidez_estaca(c['D'], PRC.parametros_estruturais(seg_s)['fck_calc'], seg_s['criteria']['cortina']['EI_fator'])['EI'] / float(larg['ativo'])
    kd, desc = _diag_molas(perfil, zf, L, z_w, D=seg_s['cortina']['D'], regra=regra, EI_m=EI_m)
    return dict(pc=pc, z_fundo=zf, carga=carga, lim_pos=lim_pos, lim_neg=lim_neg, molas=kd,
                desc=desc, z_w=z_w, regra=regra, sigma0_escavado=s0)


def lados_fase(seg_s, larg, z_pe, agua_escavado=None, patamar=True):
    """D-180, opção: pressões e molas dos dois lados para a viga com apoios, por estaca armada, a partir do repouso. Contido: σ0 = K0·(σ'v + q), K0 = 1 − sen φ' (Jaky, 1944), nunca abaixo do ativo; ativo da fase; passivo com o Kp da camada, pelo critério do passivo, e 2c'·√Kp(Rankine), na largura do passivo; mola kc em toda a altura, com o kh da camada. Escavado: como em `carga_e_molas`, só abaixo do fundo. Água líquida à parte, em `agua`."""
    pcm = PR.pressoes_trecho(seg_s, z_max=z_pe + 1., agua_escavado=agua_escavado)
    pc = LG.por_estaca(pcm, larg)
    zf, L, b, bp = pc.z_fundo, z_pe, float(larg['ativo']), float(larg['passivo'])
    camadas = PR.camadas_trecho(seg_s)
    if not seg_s['soil'].get('layers'):
        camadas[0].update(mola_informada(seg_s['soil']))
    perfil = PR._perfil(camadas, L)
    q = float(seg_s['soil'].get('q') or 0.)
    zw = pc.z_w_contido
    cortes = sorted({0., L, zf} | {float(k['z0']) for k in perfil if 0. < float(k['z0']) < L} | ({float(zw)} if zw is not None and 0. < float(zw) < L else set()))
    p0, pp = [], []
    sv = 0.
    for a, c_ in zip(cortes, cortes[1:]):
        k = next(x for x in perfil if float(x['z0']) - 1e-9 <= a < float(x['z1']) + 1e-9 and a + 1e-9 < float(x['z1']))
        sat = zw is not None and a >= float(zw) - 1e-9
        g = float(k.get('gamma_sat') or k['gamma']) - GAMMA_W_ if sat else float(k['gamma'])
        phi, co = float(k['phi']), float(k.get('c') or 0.)
        K0 = PR.k0_repouso(phi, co, k.get('nu'))                  # item 8.75 (D-207): mín(Jaky; ν/(1 − ν)) com c' > 0
        Kp = float(pcm.Kp_camadas[perfil.index(k)])
        tc = 2. * co * math.sqrt(PR.kp_rankine(phi))
        s1 = sv + g * (c_ - a)
        p0 += [(a, K0 * (sv + q) * b), (c_, K0 * (s1 + q) * b)]
        pp += [(a, (Kp * (sv + q) + tc) * bp), (c_, (Kp * (s1 + q) + tc) * bp)]
        sv = s1

    def baixo(d):
        return _janela(Diagrama(tuple(d._recortes(zf, L))), 0., L)
    sca = _janela(pc.ativo, 0., L)
    regra = seg_s['criteria']['cortina'].get('mola_coesivo', 'phi')
    z_ws = [z for z in (pc.z_w_contido, pc.z_w_escavado) if z is not None]
    z_w = min(z_ws) if z_ws else None
    for k, cam in zip(perfil, camadas):
        k['mola'] = mola_informada(cam)
    EI_m = None
    if any(k['mola'].get('E') is not None for k in perfil):
        from estructo.fundacoes.cortinas.motor.cortina import processo as PRC
        c = seg_s['cortina']
        EI_m = rigidez_estaca(c['D'], PRC.parametros_estruturais(seg_s)['fck_calc'], seg_s['criteria']['cortina']['EI_fator'])['EI'] / float(larg['ativo'])
    ke, _ = _diag_molas(perfil, zf, L, z_w, D=seg_s['cortina']['D'], regra=regra, EI_m=EI_m)
    kc, _ = _diag_molas(perfil, 0., L, z_w, D=seg_s['cortina']['D'], regra=regra, EI_m=EI_m)
    return dict(agua=_janela(pc.u_contido - pc.u_escavado, 0., L), sc0=Diagrama.de_pontos(p0).maximo(sca), sca=sca, scp=Diagrama.de_pontos(pp).maximo(sca), kc=_janela(kc, 0., L),
                se0=baixo(repouso_escavado(pcm) * b), sea=baixo(pc.ativo_escavado), sep=baixo(pc.passivo), ke=_janela(ke, 0., L), patamar=patamar)


def _metodo_b(seg_s, larg, z_pe, EI, n, agua_escavado=None):
    m = carga_e_molas(seg_s, larg, z_pe, agua_escavado)
    zf, L = m['z_fundo'], z_pe
    r = viga_winkler(L, EI, m['carga'], m['molas'], n=n, r_lim_pos=m['lim_pos'],
                     r_lim_neg=m['lim_neg'])
    return dict(delta=r['y_topo'] if r['convergiu'] else None, analise=r, molas=m['desc'],
                z_fundo=zf, z_pe=L, z_w=m['z_w'], falhas=[] if r['convergiu'] else [r['mensagem']],
                regra=m['regra'])


def deslocamento_trecho(segment, ficha=None, s=None, alpha_E=ALPHA_E_PADRAO, n=None, fck=None,
                        ficha_servico=None):
    """Deslocamento do topo de um trecho CORTINA validado (D-77, D-99): carregamento de serviço
    (q·ψ1), EI = EI_fator·Ecs·Ic (fck limitado do processo, item 8.13; `fck` dado substitui),
    métodos (a) balanço no ponto de rotação de serviço (o mais fundo entre Fp = 1 e o de projeto) e (b) Winkler por diferenças
    finitas até o pé ADOTADO (`ficha` do item 8.4/8.5 com as cargas de projeto; calculada se None);
    δ = δ_b (padrão, D-155) ou máx(δ_a, δ_b) (`deslocamento_metodo` 'maior') contra desloc_limite·H
    → status de `status_deslocamento` (item 8.35, D-147).
    `s` = espaçamento de cálculo (None = o informado, como `ficha_trecho`); `n` = elementos do MDF.
    Devolve {estado, delta, limite, aviso, avisos, checks, metodo_a, metodo_b, EI, rigidez,
    servico, mensagem}. `ficha_servico` = ficha das cargas de serviço (q·ψ1, mesmo `s`) já calculada
    (item 8.19 reaproveita a da fissuração); None = calculada aqui."""
    from estructo.fundacoes.cortinas.motor.cortina import fissuracao_circular as FC
    from estructo.fundacoes.cortinas.motor.cortina import processo as PRC
    c, cc = segment['cortina'], segment['criteria']['cortina']
    H = c['H']
    limite = cc['desloc_limite'] * H
    ficha = FI.ficha_trecho(segment, s=s) if ficha is None else ficha
    if getattr(ficha, 'eq', None) is None:
        return _nao_verificado('Deslocamento do topo não estimado: a ficha não tem equilíbrio ('
                               + str(ficha.estado).lower() + '). ' + ficha.mensagem, limite)
    z_pe = ficha.z_pe if ficha.z_pe is not None else ficha.eq.z_pe
    seg_s, psi1, q = FC._segmento_frequente(segment)
    if q <= 0:
        ficha_s = ficha
    else:
        ficha_s = FI.ficha_trecho(seg_s, s=s, blum_informativo=False) if ficha_servico is None else ficha_servico
    ficha_s = FI.caracteristica(ficha_s)    # EC7 DA1-C2: serviço com os parâmetros característicos (D-164)
    par = PRC.parametros_estruturais(segment, fck=fck)
    rig = rigidez_estaca(c['D'], par['fck_calc'], cc['EI_fator'], alpha_E)
    EI = rig['EI']
    s_calc = c['s'] if s is None else s
    larg = LG.larguras(c, s_calc, cc.get('passivo_3d'))
    # P5.5 (ponto de extensão, item 8.37b): fase com apoios → só a viga sobre molas com apoios
    ma = _metodo_a(ficha_s, EI) if metodo_a_aplicavel(c.get('apoios')) else None
    mb = _metodo_b(seg_s, larg, z_pe, EI, n, getattr(ficha_s, 'agua_escavado', None))
    servico = dict(psi1=psi1, q=q, q_freq=psi1 * q)
    # item 8.37e (D-155, decisão do engenheiro): padrão 'viga_molas' — δ só do método (b), o (a)
    # informativo; 'maior' = máx(a; b) (a regra até o 8.37d)
    so_b = cc.get('deslocamento_metodo', METODO_PADRAO) == 'viga_molas'
    deltas = [d for d in (None if so_b else (ma or {}).get('delta'), mb['delta']) if d is not None]
    if not deltas:
        msg = ('Deslocamento do topo não estimado: sem equilíbrio da viga sobre molas (método (b), '
               'o adotado; o balanço (a) é só informativo — D-155). ' if so_b else
               'Deslocamento do topo não estimado: sem equilíbrio de serviço e sem '
               'equilíbrio da viga sobre molas. ') + ' '.join(mb['falhas'])
        r = _nao_verificado(msg, limite)
        r.update(metodo_a=ma, metodo_b=mb, EI=EI, rigidez=rig, servico=servico)
        r['avisos'] = [msg]
        return r
    delta = max(deltas)
    nao_governa = bool(cc.get('deslocamento_nao_governa', False))
    st = status_deslocamento(delta, limite, nao_governa)
    aviso = st['aviso']
    # P5.3 (sanidade): δ_b/δ_a > 5 → modelos divergem
    da, db = (ma or {}).get('delta'), mb['delta']
    divergem = bool(da is not None and db is not None and da > TOL and db / da > RAZAO_DIVERGENCIA)
    avisos = []
    if mb['falhas']:
        avisos.append('Viga sobre molas: ' + ' '.join(dict.fromkeys(mb['falhas'])))
    if divergem:
        avisos.append(AVISO_DIVERGENCIA)
    coesivo = any(d.get('coesivo') for d in mb['molas'])
    if coesivo:
        avisos.append(_U.texto_fixo(AVISO_COESIVO))
    e_formula = ('αE·5 600·√fck' if rig['fck'] <= 50. + TOL
                 else '21,5·10³·αE·(fck/10 + 1,25)^(1/3) (fck > 50 MPa)')
    mem = [f"Hipótese (D-99 hip. 1): combinação FREQUENTE (NBR 8681; NBR 6118:2026, 11.8.3.1), "
           f"empuxo e água com γf = 1, q·ψ1 = {_n(_U.vt(q, 'pressao'), 2)}·{_n(psi1)} = {_n(_U.vt(psi1 * q, 'pressao'), 2)} {_U.ut('pressao')} — a rara "
           f"(q pleno) seria mais conservadora",
           f"EI = {_n(rig['EI_fator'])}·Ecs·Ic: fck = {_n(rig['fck'], 1)} MPa ({par['origem_fck']}, "
           f"item 8.13); Eci = {e_formula} = {_n(rig['Eci'], 0)} MPa (hipótese αE = {_n(alpha_E, 1)}"
           f"{', arenito — o menor, conservador' if abs(alpha_E - .7) < TOL else ''}; D-99); "
           f"αi = {_n(rig['alpha_i'], 3)}; Ecs = {_n(rig['Ecs'], 0)} MPa (NBR 6118:2026, 8.2.8); "
           f"Ic = π·D⁴/64 = {_n(rig['Ic'] * 1e4, 2)}·10⁻⁴ m⁴ (D = {_n(c['D'])} m"
           + (", só a secundária — D-70" if c['tipo'] == 'SECANTE' else '')
           + f"); EI = {_n(_U.vt(EI, 'EI'), _U.ct(0))} {_U.ut('EI')}/estaca (D-77)"]
    if ma is not None:
        for k in ma['casos']:
            eqn = 'de projeto' if k['equilibrio'] == 'projeto' else 'com passivo pleno'
            mem.append(f"(a) balanço engastado em z0 = {_n(k['z0'])} m (ponto de rotação do "
                       f"equilíbrio {eqn} de serviço, Fp = {_n(k['Fp'])}, {k['metodo']}): "
                       f"δ = (1/EI)·∫M·z dz = {_mm(k['delta'], 2)} mm")
        mem.append(f"(a) hipótese conservadora (D-99 hip. 2): adotado o z0 mais fundo / maior δ = "
                   f"{_mm(ma['delta'], 2)} mm ({ma['metodo']}, Fp = {_n(ma['Fp'])}, z0 = "
                   f"{_n(ma['z0'])} m)")
    else:
        mem.append('(a) sem equilíbrio de serviço: método (a) não calculado.')
    v = mb['analise']
    if v['convergiu']:
        mem.append(f"(b) viga sobre molas (Winkler, diferenças finitas), hipótese conservadora: ativo "
                   f"de serviço acima do fundo e, abaixo dele, as pressões iniciais dos dois lados (ativo "
                   f"do lado contido − K0·σ'v do lado escavado, K0 de Jaky e, com c' > 0, mín(Jaky; ν/(1 − ν)) — D-207; parcela negativa desprezada) "
                   f"+ água líquida em toda a estaca (D-153): y_topo = {_mm(v['y_topo'], 2)} mm ({v['n']} elementos, "
                   f"h = {_n(v['h'] * 100, 2)} cm; {v['plastificados']} nós no patamar passivo)")
    else:
        mem.append(f"(b) viga sobre molas: {v['mensagem']}")

    def _mola(d):
        faixa = f"z {_n(d['z1'])}–{_n(d['z2'])} m"
        if d['origem'] == 'informado':
            if d['nh'] is not None:
                return f"{faixa}: nh = {_n(_U.vt(d['nh'], 'peso_especifico'), _U.ct(0))} {_U.ut('peso_especifico')} (informado)"
            if d.get('E') is not None:
                return (f"{faixa}: E = {_n(d['E'], 1)} MPa → kh = {_n(_U.vt(d['kh'], 'peso_especifico'), _U.ct(0))} {_U.ut('peso_especifico')} (Schmitt, 1995; ν = 0,3); k = kh·D = {_n(_U.vt(d['k'], 'mola'), _U.ct(0))} {_U.ut('mola')} "
                        "(hipóteses da D-157: E não muda com a submersão e vale também sobre a escolha argila mole; k = kh·D por estaca, como o kh informado)")
            return (f"{faixa}: k = kh·D = {_n(_U.vt(d['kh'], 'peso_especifico'), _U.ct(0))}·{_n(c['D'])} = {_n(_U.vt(d['k'], 'mola'), _U.ct(0))} {_U.ut('mola')} "
                    "(kh informado)")
        if d['classe'] == 'nao_drenado':
            kh_txt = '' if d['kh'] is None else f"kh = 67·su/D = {_n(_U.vt(d['kh'], 'peso_especifico'), _U.ct(0))} {_U.ut('peso_especifico')}, "
            return (f"{faixa}: {kh_txt}k = kh·D = 67·su = {_n(_U.vt(d['k'], 'mola'), _U.ct(0))} {_U.ut('mola')} (correlação "
                    f"Davisson, não drenado, su = {_n(_U.vt(d['c'], 'pressao'), 0)} {_U.ut('pressao')})")
        if d['classe'] == 'argila_mole':
            return (f"{faixa}: nh = {_n(_U.vt(d['nh'], 'peso_especifico'), _U.ct(0))} {_U.ut('peso_especifico')} (correlação Davisson & Prakash, argila "
                    f"mole — {d['motivo']})")
        coes = f", c' = {_n(_U.vt(d['c'], 'pressao'), 0)} {_U.ut('pressao')} não muda a mola" if d['c'] > TOL else ''
        return (f"{faixa}: nh = {_n(_U.vt(d['nh'], 'peso_especifico'), _U.ct(0))} {_U.ut('peso_especifico')} (correlação Terzaghi/Meyerhof: {d['classe']}"
                f"{', submersa' if d['submerso'] else ''}, φ' = {_n(d['phi'], 0)}°{coes})")

    mem.append(f"Molas abaixo do fundo de cálculo z_f = {_n(mb['z_fundo'])} m até o pé "
               f"{_n(mb['z_pe'])} m (item 8.35, D-147; nh/kh informado tem prioridade): "
               f"{'; '.join(_mola(d) for d in mb['molas'])} — {A_CONFERIR}")
    if mb.get('regra') == 'argila_mole':
        mem.append(_U.texto_fixo("Hipótese conservadora (escolha em Critérios): camada "
                                 "com c' > 0 tratada como argila mole (nh = 271 kN/m³), a regra até o 8.34 (D-99); "
                                 "o padrão novo é nh por φ' (P5; D-147)."))
    if coesivo:
        mem.append(_U.texto_fixo(AVISO_COESIVO))
    if divergem:
        mem.append(f"{AVISO_DIVERGENCIA} δ_b/δ_a = {_n(db / da, 1)}.")
    f3 = _n(FATOR_NAO_ATENDE, 0)
    lim_txt = f"H/{_n(1 / cc['desloc_limite'], 0)}"
    adot = ('δ adotado = δ(b), viga sobre molas (padrão; decisão do engenheiro, D-155 — o balanço (a) '
            'é só informativo)' if so_b else 'δ adotado = máx(a; b) (escolha em Critérios)')
    mem.append(f"{adot} = {_mm(delta, 2)} mm; limite = {_n(cc['desloc_limite'], 4)}·H "
               f"= {_mm(limite, 1)} mm (H = {_n(H)} m; D-77); {f3}·limite = "
               f"{_mm(FATOR_NAO_ATENDE * limite, 1)} mm — status: Atende até o limite, aviso até "
               f"{f3}× o limite, acima {ESTADO_ELS} (decisão do engenheiro, D-147)")
    if st['estado'] == NAO_ATENDE:
        det = (f"{ESTADO_ELS}: δ ≈ {_mm(delta)} mm > {f3}·{_mm(limite)} = "
               f"{_mm(FATOR_NAO_ATENDE * limite)} mm ({f3}·{lim_txt}); rever D, s, ficha ou apoio "
               "(tirante/estronca), conferir as molas (Solo e cargas), ou marcar \"deslocamento não "
               "governa\" (Critérios) se não há vizinhos/redes")
        avisos.insert(0, det)
    elif st['nao_governa_aplicado']:
        det = (f"AVISO: deslocamento estimado do topo {_mm(delta)} mm > {f3}·{_mm(limite)} = "
               f"{_mm(FATOR_NAO_ATENDE * limite)} mm — rebaixado a aviso: deslocamento não governa "
               "(sem vizinhos/redes; decisão do engenheiro em Critérios)")
        mem.append("Decisão do engenheiro (Critérios): deslocamento não governa (sem vizinhos/redes) — "
                   f"δ > {f3}·limite rebaixado de {ESTADO_ELS} para aviso (D-147).")
        avisos.insert(0, det)
    elif aviso:
        det = (f"AVISO: deslocamento estimado do topo {_mm(delta)} mm > {_mm(limite)} mm "
               f"({lim_txt}), até {f3}× o limite — rever D, s, ficha ou apoio (tirante/estronca) se "
               "o deslocamento importar para vizinhos e redes (D-147).")
        avisos.insert(0, det)
    else:
        det = f"δ ≈ {_mm(delta)} mm ≤ {_mm(limite)} mm ({lim_txt}; estimativa — D-77)"
    ck = _check(st['estado'], delta, limite, det, mem, aviso=aviso,
                delta_a=da, delta_b=db, molas_coesivas=coesivo, divergem=divergem,
                nao_governa=st['nao_governa_aplicado'], limite_nao_atende=FATOR_NAO_ATENDE * limite)
    return dict(estado=st['estado'], delta=delta, limite=limite, aviso=aviso, avisos=avisos,
                checks=[ck], mensagem=det, metodo_a=ma, metodo_b=mb, EI=EI, rigidez=rig,
                servico=servico, parametros=par, molas_coesivas=coesivo, divergem=divergem,
                nao_governa=st['nao_governa_aplicado'], status=st)


def deslocamento_projeto(project, i, **kw):
    """Como `deslocamento_trecho`, com o espaçamento REAL do trecho (D-82, D-89)."""
    from estructo.fundacoes.cortinas.motor.cortina import geometria as G
    g = G.geometria_trecho(project, i)
    seg = project['segments'][i]
    return deslocamento_trecho(seg, ficha=FI.ficha_projeto(project, i), s=g['s'], **kw)

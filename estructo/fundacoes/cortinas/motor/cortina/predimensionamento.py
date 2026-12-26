"""Pré-dimensionamento da cortina de estacas em balanço (item 8.18; ESPECIFICACAO, Cálculo da
cortina, item 12; D-100 a D-104). Cálculo puro, sem Streamlit. Unidades: kN, m, kPa; Ø em mm.

Dado um trecho CORTINA validado (tipo, processo, solo, materiais e critérios escolhidos pelo
usuário), sugere o bloco `cortina` — D (e Dp nas secantes), s, armadura longitudinal, espiral, viga
de coroamento e, na ESPACADA com concreto projetado, a tela da vedação — e mostra a ficha que
resulta (itens 8.4/8.5). NADA é gravado no projeto: devolve um dict com o bloco sugerido e a
justificativa; `aplicar_sugestao` monta um projeto novo validado (a tela aplica no item 8.21, como
o botão "Pré-dimensionar" do muro, `murocalc.predimensionamento`).

Busca (D-100, hipóteses do programa — não normativas):
1. D: lista de diâmetros usuais do processo executivo (`DIAMETROS_PROCESSO`, prática de mercado,
   a conferir no catálogo da executora — D-100 hip. 1), em ordem CRESCENTE; adota-se o MENOR D
   para o qual existe um s que atende a todos os checks "resolvíveis" por D, s e armadura (abaixo).
2. s, para cada D (D-100 hip. 2):
   - ESPACADA: s = D + k·5 cm até s_máx = 3·D (prática; limite também da largura efetiva de
     Weißenbach ≤ s, item 8.10a) e, sem vedação, até D + vão livre admitido nos Critérios (D-69);
     adota-se o MAIOR s que atende;
   - JUSTAPOSTA: s = D + folga construtiva (padrão 2 cm, prática — D-100 hip. 3); com o
     comprimento real L do trecho (item 8.22a, D-118): s = L/piso(L/(D + folga)), para o s REAL
     (L/n_vãos, D-82) não ficar < D (estacas se cortando — achado D-117);
   - SECANTE: o MAIOR s (passo 1 cm) com e_pe = (D + Dp)/2 − s − 2·i·z_pé > 0 (item 8.15, D-97) e
     2·s ≥ max(D, Dp) (D-84); z_pé = profundidade do pé a partir da plataforma (ficha adotada) —
     nas secantes a ficha por estaca não depende de s (larguras 2·s nos dois lados, D-70), logo o
     limite é explícito.
   Hipótese de monotonia (D-100 hip. 4): os esforços por estaca, o vão da vedação e o vão livre
   crescem com s — se o menor s do intervalo não atende, o D não serve; senão busca-se por bisseção
   o maior s que atende. A conferência final é feita pelas funções dos itens 8.4–8.17 (oráculo).
3. Armadura da estaca (D-101): para cada Ø (10 a 32 mm, Ø ≤ D/8 e ≤ 4·Ø_espiral), o menor n com
   MRd(pior orientação) ≥ Md (bisseção em n — MRd cresce com n), subindo n enquanto o ELS-W da
   cortina permanente (item 8.12), a ductilidade (escoamento da barra mais tracionada, εs ≥ εyd —
   NBR 6118:2026, 17.2.2; item 8.30, D-139, no lugar do x/d da 14.6.4.3; não monótona em n — D-101
   hip. 2), o mínimo, o máximo ou o detalhamento (item 8.10, `secao_circular._avaliar`) não
   atendem. Adota-se a menor As (empate: menos barras). Só se propõem armaduras com
   Ø ≤ `phi_max_sugestao` (padrão 20 mm, D-141) e
   ρ = As/(π·D²/4) ≤ `rho_max_sugestao` dos Critérios (padrão 2 %, prática; decisão do engenheiro,
   item 8.30, D-139) — a verificação mantém o máximo normativo de 4 % (17.3.5.3.2).
4. Espiral (item 8.11): `cortante_circular.sugerir_espiral` com o Ø longitudinal escolhido; se o
   Ø da espiral muda, a armadura é refeita com o novo r_s (até 4 voltas — D-101 hip. 3).
5. Viga de coroamento (item 8.16; D-102): b = max(D, Dp) + 0,20 m (D-78) arredondado a 5 cm; h a
   partir de 0,60 m, subindo 5 cm até atender a ancoragem das barras da estaca, os demais checks
   e (item 8.25a, D-129) o arranque de 40·Øl da N2 do detalhamento (padrão FundaCalc, D-124) dentro
   do ℓ_disp da viga — Ø16: h ≥ 0,75 m; longitudinais mínimas iguais nas duas faces, estribos de menor consumo com o nº de ramos pelo
   st,máx, pele com h > 0,60 m.
6. Vedação de concreto projetado (ESPACADA; D-103): espessura e fck do usuário; tela de menor
   As/m que atende aos checks da laje (item 8.14) para o s em teste.
7. Ficha: sempre CALCULADA na sugestão (`ficha_modo` 'calculada'; D-104); valor reportado.
Checks NÃO resolvíveis por D/s/armadura (classe do concreto e cobrimento do processo, ficha sem
solução, ruptura hidráulica, arqueamento com vão admitido 0) não entram no critério da busca, mas
saem da reverificação final, na lista de falhas, com a sugestão do que mudar. Item 8.37e (decisão do
engenheiro em 2026-10-29, D-155): o deslocamento do topo SAIU do critério da busca
(`DESLOCAMENTO_NA_BUSCA` False — só na reverificação final); o mecanismo abaixo fica para reverter.
Até o 8.37e o deslocamento do
topo (item 8.17) ENTRAVA no critério da busca, desde o item 8.36a (D-152, dúvida 2, opção (a) —
decidido pelo engenheiro (Rodrigo) em 2026-10-28): o candidato só é aceito com δ ≤ 3 × limite (o
"Não atende (ELS — deslocamento)" do 8.35, D-147), salvo `deslocamento_nao_governa` ligado nos
Critérios (aí o deslocamento não restringe a busca). δ NÃO é monótono em s nem em D (contraexemplos
na D-152: no T1 do engenheiro δ sobe com D e, em D 1,20, cai com s; patamar e queda na espaçada com
concreto projetado) — por isso não entra na bisseção: para cada D, a bisseção acha o maior s que
atende aos DEMAIS checks (D-100 hip. 4, como antes) e, a partir dele, os s do intervalo são
varridos para baixo só com o MDF (a armadura e a viga não mudam δ: EI da seção bruta, D-99) até o
primeiro com δ ≤ 3 × limite; nenhum D é descartado por suposição de monotonia em D (a busca segue
para o D seguinte). Com o comprimento do trecho, δ (na busca e na reverificação) usa o s REAL
L/n_vãos (D-82), como a análise do projeto: por não ser monótono em s, o s informado (≥ s real) não
é a favor da segurança no deslocamento (ao contrário dos esforços, D-118). Ponto único de reversão: `DESLOCAMENTO_NA_BUSCA` (False = regra do 8.35,
deslocamento só na reverificação final). Se nenhum D até o maior da lista atende, devolve a MELHOR tentativa (menos
checks resolvíveis falhando; empate: maior D) com a lista do que falha.

API: `opcoes_padrao()`, `diametros_processo(processo)`, `sugerir_armadura_estaca(...)`,
`sugerir_viga(...)`, `reverificar(segment)`, `predimensionar(segment, opcoes)`,
`aplicar_sugestao(project, i, sugestao)`, `aplicar_ao_trocar(segment, comprimento=L)` (item 8.20a:
trecho que vira CORTINA com o bloco de fábrica recebe a sugestão — D-111), `predimensionar_trecho(
project, i)` (item 8.22a: com o comprimento real do trecho — s real conferido, D-118).
"""
import copy
import math
import time

from estructo.fundacoes.cortinas.motor import dimensionamento as DM
from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.armadura import area_por_metro
from estructo.fundacoes.cortinas.motor.cortina import cortante_circular as CC
from estructo.fundacoes.cortinas.motor.cortina import detalhamento as CD
from estructo.fundacoes.cortinas.motor.cortina import deslocamento as DS
from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
from estructo.fundacoes.cortinas.motor.cortina import fissuracao_circular as FC
from estructo.fundacoes.cortinas.motor.cortina import geometria as G
from estructo.fundacoes.cortinas.motor.cortina import hidraulica as HI
from estructo.fundacoes.cortinas.motor.cortina import processo as PRC
from estructo.fundacoes.cortinas.motor.cortina import secante as SE
from estructo.fundacoes.cortinas.motor.cortina import secao_circular as SC
from estructo.fundacoes.cortinas.motor.cortina import vedacao as VE
from estructo.fundacoes.cortinas.motor.cortina import viga_coroamento as VG

ATENDE, NAO_ATENDE = EST.ATENDE, EST.NAO_ATENDE
NAO_VERIFICADO, NAO_APLICAVEL = EST.NAO_VERIFICADO, EST.NAO_APLICAVEL
TOL = 1e-9

# D-100 hip. 1 — diâmetros usuais de estacas moldadas in loco por processo executivo (m). PRÁTICA de
# mercado brasileira (catálogos de executoras de hélice contínua e estacão; trado mecânico), NÃO
# normativa e a conferir com a executora; limitada a 1,20 m como pede o item 8.18. O estacão (fluido
# estabilizante, perfuratriz rotativa/clam-shell) começa em 0,60 m na prática.
DIAMETROS_PROCESSO = {
    'helice_continua': (.30, .40, .50, .60, .70, .80, 1.00, 1.20),
    'escavada_sem_fluido': (.30, .40, .50, .60, .70, .80, 1.00, 1.20),
    'estacao_fluido': (.60, .70, .80, 1.00, 1.20),
    # item 8.33 (D-145): tipos novos da Tab. 4 da NBR 6122:2022 — faixas usuais de mercado, NÃO
    # normativas, a conferir com a executora (o pré-dimensionamento da cortina parte de 0,30 m)
    'helice_deslocamento': (.30, .40, .50, .60),
    'trado_segmentado': (.30, .40, .50, .60),
    'trado_vazado_segmentado': (.30, .40, .50, .60),
    'strauss': (.30, .40, .50),
    'franki': (.40, .50, .60),
    'tubulao_nao_encamisado': (.80, 1.00, 1.20),
    'raiz': (.30, .40),
    'microestaca': (.30,),
}
FONTE_DIAMETROS = ('Prática de mercado (catálogos de executoras: hélice contínua e escavada 0,30 a '
                   '1,20 m; estacão a partir de 0,60 m) — não normativa, a conferir com a executora '
                   '(D-100)')
FOLGA_JUSTAPOSTA = .02        # m, s = D + 2 cm (prática; D-100 hip. 3)
S_MAX_RAZAO_ESPACADA = 3.     # s ≤ 3·D nas espaçadas (prática; D-100 hip. 2)
PASSO_S_ESPACADA = .05        # m
PASSO_S_SECANTE = .01         # m
PASSO_VIGA = .05              # m
VIGA_H_MAX = 2.00             # m, limite da busca da altura da viga (D-102)
VIGA_H_MIN = .60              # m, início da busca da altura da viga (D-78/D-102; independe do
#                               padrão de fábrica P.VIGA_H_PADRAO — 0,65 no 8.20a, 0,75 no 8.25a);
#                               desde o 8.25a a busca exige também ℓ_disp ≥ arranque da N2 (D-129)
BITOLAS_VIGA_LONG = (10., 12.5, 16., 20., 25.)
BITOLAS_VIGA_ESTRIBO = (5., 6.3, 8., 10., 12.5)
BITOLAS_VIGA_PELE = (8., 10., 12.5, 16.)
PASSOS_VIGA_ESTRIBO = tuple(round(.30 - .025 * k, 4) for k in range(11))   # 30 a 5 cm
BITOLAS_TELA = (5., 6.3, 8., 10., 12.5)
ESPACAMENTOS_TELA = (.20, .175, .15, .125, .10)
N_VOLTAS_ESPIRAL = 4
# item 8.30 (D-139): a busca da bitola para quando εs < (1 − 0,10)·εyd. εs(n) não é monótona (a pior
# orientação alterna com n par/ímpar); a maior SUBIDA relativa de εs com n observada na enumeração
# (γc 1,4/2,7/3,6; D 0,30 a 1,20; Ø10 a Ø32 com espiral Ø/4; n 6 a 40) foi 4,1 % — folga de 10 %.
EPS_FOLGA_PARADA = .10
# item 8.36a (D-152, dúvida 2, opção (a) — decidido pelo engenheiro (Rodrigo) em 2026-10-28): o
# deslocamento do topo (δ ≤ 3 × limite, D-147) entra no critério da busca, salvo
# `deslocamento_nao_governa`. PONTO ÚNICO DE REVERSÃO: False volta à regra do 8.35 (fora da busca).
# Item 8.37e (decisão do engenheiro em 2026-10-29, D-155): REVERTIDO — o deslocamento sai do critério
# da busca (fica só na reverificação final, como aviso/status); True volta ao 8.36a.
DESLOCAMENTO_NA_BUSCA = False


def _n(v, casas=2):
    return f'{v:.{casas}f}'.replace('.', ',')


def _phi_txt(phi):
    return f'{phi:g}'.replace('.', ',')


def _arred_cima(v, passo):
    return round(math.ceil(round(v / passo, 6)) * passo, 4)


def _arred_baixo(v, passo):
    return round(math.floor(round(v / passo, 6)) * passo, 4)


def opcoes_padrao():
    """Opções da busca (D-100 a D-104; editáveis): `diametros` None = lista do processo
    (`DIAMETROS_PROCESSO`); `folga_justaposta` 0,02 m; `s_max_razao` 3 (ESPACADA s ≤ 3·D);
    `passo_espacada` 0,05 m; `passo_secante` 0,01 m; `deslocamento` True (estimativa do item 8.17
    na reverificação final e, com `DESLOCAMENTO_NA_BUSCA`, no critério da busca — item 8.36a,
    D-152; False desliga os dois)."""
    return dict(diametros=None, folga_justaposta=FOLGA_JUSTAPOSTA,
                s_max_razao=S_MAX_RAZAO_ESPACADA, passo_espacada=PASSO_S_ESPACADA,
                passo_secante=PASSO_S_SECANTE, deslocamento=True)


def diametros_processo(processo):
    """Diâmetros usuais (m) do processo executivo (D-100 hip. 1)."""
    if processo not in DIAMETROS_PROCESSO:
        raise ValueError(f'processo executivo inválido: {processo!r}.')
    return DIAMETROS_PROCESSO[processo]


# comprimento do alinhamento do projeto de um trecho só, usado na validação quando o comprimento
# real não é informado (a validação não depende dele; o s real só é conferido com L — D-118)
L_VALIDACAO = 10.


def _projeto_unico(segment, L=None):
    L = L_VALIDACAO if L is None else L
    return dict(schema_version=P.SCHEMA_VERSION, format=P.FORMAT, name='pré-dimensionamento',
                author='', alignment=dict(vertices=[dict(x=0., y=0.), dict(x=float(L), y=0.)],
                                          closed=False),
                segments=[segment])


def validar_trecho(segment, L=None):
    """Cópia validada do trecho (ValueError se inválido); `L` = comprimento real do trecho (m) ou
    None."""
    return P.validate(_projeto_unico(copy.deepcopy(segment), L))['segments'][0]


def _comprimento(L):
    if L is None:
        return None
    if isinstance(L, bool) or not isinstance(L, (int, float)) or not math.isfinite(L) or L <= TOL:
        raise ValueError(f'comprimento do trecho deve ser > 0 (m): {L!r}.')
    return float(L)


def _s_real(L, s, tipo):
    """s real do trecho de comprimento L com o s informado (`geometria.distribuir`, D-82); s se L
    é None (sem conferência)."""
    return s if L is None else G.distribuir(L, s, tipo)['s']


def _ceil_s(v):
    """s informado = L/n arredondado PARA CIMA a 0,1 mm (D-118): teto(L/s) continua n (s >= L/n) e
    o s real é L/n exato."""
    return math.ceil(round(v * 1e4, 6)) / 1e4


# ============================================================================= armadura da estaca
def _atende_minima(As, D, n, phi, cobrimento, phi_espiral, fck, fyk, gamma_c, gamma_s,
                   fck_minimos=None):
    """As ≥ As,mín do item 8.10 (D-72: maior entre 0,4 %·Ac e o de flexão Md,mín = 0,8·W0·fctk,sup,
    ≥ 0,15 %·Ac). Atalho exato: se As,pilar = 0,4 %·Ac já dá MRd(pior orientação) ≥ Md,mín, o de
    flexão (a As que dá MRd = Md,mín) é ≤ As,pilar e As,mín = As,pilar (0,4 % > 0,15 %); senão usa
    `secao_circular.armadura_minima` (bisseção)."""
    Ac = SC.area_concreto(D)
    As_pilar = SC.RHO_MIN_PILAR * Ac
    if As < As_pilar - TOL:
        return False
    W0 = math.pi * D ** 3 / 32.
    Md_min = .8 * W0 * 1.3 * DM.fctm(fck if fck_minimos is None else fck_minimos) * 1000.
    if SC.mrd_pior(D, n, phi, cobrimento, phi_espiral, fck, fyk, gamma_c, gamma_s,
                   A_barra=As_pilar / n)['MRd'] >= Md_min:
        return True
    amin = SC.armadura_minima(D, n, phi, cobrimento, phi_espiral, fck, fyk, gamma_c, gamma_s,
                              fck_fct=fck_minimos)
    return As >= amin['As_min'] - TOL


def sugerir_armadura_estaca(Md, M_ser, D, cobrimento, phi_espiral, fck, gamma_c, fyk, gamma_s,
                            caa, fck_minimos=None, fck_fissuracao=None, bitolas=SC.BITOLAS,
                            n_max=SC.N_BARRAS_SUGESTAO_MAX, cache=None, rho_max=None,
                            s_execucao=None, phi_max=None):
    """Menor armadura n × Ø (menor As; empate: menos barras) que atende à flexão do item 8.10
    (MRd ≥ Md, ductilidade εs ≥ εyd — 17.2.2, D-139 —, mínima, máxima, detalhamento) E, com
    `M_ser` (cortina permanente; None = provisória), ao ELS-W do item 8.12 (wk ≤ limite da CAA) —
    D-101. Md e M_ser por estaca (kN·m). Para cada Ø: menor n com MRd ≥ Md por bisseção (MRd cresce
    com n), depois n sobe enquanto wk, ductilidade ou mínimo/detalhamento não atendem (εs não é
    monótona em n; a bitola para com εs < 0,9·εyd — `EPS_FOLGA_PARADA`). `rho_max` (critério
    `rho_max_sugestao`, D-139; None = só os 4 % normativos): ρ máximo da armadura PROPOSTA;
    `s_execucao` (m; critério `espacamento_livre_min_estaca`, D-140): espaçamento livre mínimo;
    `phi_max` (mm; critério `phi_max_sugestao`, D-141): bitola máxima proposta.
    Devolve (sugestão ou None, motivos) — motivos = conjunto de textos das restrições que barraram
    as bitolas."""
    Md = abs(Md)
    fck_fis = fck if fck_fissuracao is None else fck_fissuracao
    Ac = SC.area_concreto(D)
    wk_lim = DM.WK_LIMITE[caa]
    As_max = SC.armadura_maxima(D)
    if rho_max is not None:                     # limite da sugestão (D-139), ≤ o normativo
        As_max = min(As_max, rho_max * Ac)
    s_eixo_max = SC.espacamento_eixos_maximo(D)
    melhor, motivos = None, set()
    cache = {} if cache is None else cache      # MRd por (D, n, Ø, ...) — reaproveitado entre s
    for phi in bitolas:
        if phi > SC.PHI_MAX_RAZAO * D * 1000. + TOL or phi_espiral < phi / 4. - TOL:
            continue
        if phi_max is not None and phi > phi_max + TOL:
            continue                            # bitola máxima da sugestão (D-141)
        try:
            rs = SC.raio_barras(D, cobrimento, phi_espiral, phi)
        except ValueError:
            continue
        Ab = SC.area_barra(phi)
        s_livre = SC.espacamento_livre_minimo(phi, s_execucao=s_execucao)
        n_lo = max(SC.N_BARRAS_MIN, math.ceil(SC.RHO_MIN_PILAR * Ac / Ab - 1e-9),
                   math.ceil(2. * math.pi * rs / s_eixo_max - 1e-9))
        n_hi = min(n_max, math.floor(As_max / Ab + 1e-9))
        while n_hi >= n_lo and SC.espacamentos(D, n_hi, rs, phi)['livre'] < s_livre - TOL:
            n_hi -= 1
        if n_hi < n_lo:
            motivos.add(f'Ø{_phi_txt(phi)}: barras não cabem (espaçamentos/taxa)')
            continue
        if melhor is not None and n_lo * Ab >= melhor['As'] - 1e-12:
            continue
        def mrd(n, phi=phi):
            k = (D, n, phi, cobrimento, phi_espiral, fck, fyk, gamma_c, gamma_s)
            if k not in cache:
                cache[k] = SC.mrd_pior(D, n, phi, cobrimento, phi_espiral, fck, fyk, gamma_c,
                                       gamma_s)
            return cache[k]
        if mrd(n_hi)['MRd'] < Md - TOL:
            motivos.add('MRd insuficiente mesmo com o máximo de barras')
            continue
        lo, hi = n_lo, n_hi
        if mrd(lo)['MRd'] >= Md - TOL:
            hi = lo
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if mrd(mid)['MRd'] >= Md - TOL:
                hi = mid
            else:
                lo = mid
        for n in range(hi, n_hi + 1):
            if melhor is not None and n * Ab >= melhor['As'] - 1e-12:
                break
            r = mrd(n)
            if r['MRd'] < Md - TOL:
                continue
            if not r['escoa']:
                # domínio 4: a barra mais tracionada não escoa (17.2.2; D-139). εs NÃO é monótona
                # em n (pior orientação alterna com n par/ímpar) — segue para o próximo n e para a
                # bitola com εs < (1 − EPS_FOLGA_PARADA)·εyd
                motivos.add('ductilidade: barra mais tracionada sem escoar (domínio 4, 17.2.2)')
                if r['eps_s_min'] < (1. - EPS_FOLGA_PARADA) * r['eps_yd']:
                    break
                continue
            wk = None
            if M_ser is not None:
                rf = FC.verificar_fissuracao(M_ser, D, n, phi, cobrimento, phi_espiral, fck_fis,
                                             fyk, caa)
                wk = rf['wk']
                # item 8.36 (P6; D-152): σs > fyk → seção plastificada em serviço, sem wk
                if rf['regra'] == FC.REGRA_PLASTIFICADA:
                    motivos.add('fissuração (ELS-W): seção plastificada em serviço (σs > fyk)')
                    continue
                if wk > wk_lim + 1e-9:
                    motivos.add('fissuração (ELS-W) acima do limite da CAA')
                    continue
            As = n * Ab
            det_ok = all(ck['estado'] == ATENDE
                         for ck in SC.detalhamento(D, n, phi, cobrimento, phi_espiral,
                                                   s_execucao=s_execucao))
            if det_ok and As <= As_max + TOL and _atende_minima(
                    As, D, n, phi, cobrimento, phi_espiral, fck, fyk, gamma_c, gamma_s,
                    fck_minimos):
                melhor = dict(n=n, diameter=phi, As=As, MRd=r['MRd'], x_d=r['x_d_max'],
                              eps_s=r['eps_s_min'], eps_yd=r['eps_yd'], wk=wk,
                              wk_lim=wk_lim if M_ser is not None else None)
                break
            motivos.add('armadura mínima/detalhamento')
    return melhor, motivos


# ============================================================================= viga de coroamento
def _barras_face(As_min, b, c, phi_t, n_min=2, ramos=2, fyk=None):
    """Menor As (empate: menos barras) de uma camada com As ≥ As_min e livre ≥ máx(20 mm; Ø). Com `fyk`, o gancho do estribo não pode bater em barra ou ramo (item 8.46c)."""
    melhor = None
    for phi in BITOLAS_VIGA_LONG:
        Ab = VG.area_barras(1, phi)
        n = max(n_min, math.ceil(As_min / Ab - 1e-9))
        if VG.livre_barras(b, c, phi_t, n, phi, ramos) < max(VG.S_LIVRE_MIN, phi / 1000.) - TOL:
            continue
        if fyk is not None and VG.folga_gancho(b, c, phi_t, n, phi, ramos, VG.raio_gancho(phi_t, fyk)) < -TOL:
            continue
        if melhor is None or n * Ab < melhor['As'] - 1e-12:
            melhor = dict(n=n, diameter=phi, As=n * Ab)
    return melhor


def _estribo(b, h, c, phi_long, fck, fyk):
    """Estribo de menor consumo ramos·A/s (empate: maior passo) com Asw/s ≥ mínimo, s ≤ 0,6d ≤ 30 cm
    e nº de ramos pelo st ≤ d ≤ 80 cm (18.3.3.2; VSd = 0 — D-78, D-98)."""
    Asw_min, _ = VG.estribo_minimo(b, fck, fyk)
    melhor = None
    for pt in BITOLAS_VIGA_ESTRIBO:
        if pt > VG.PHI_T_MAX_B * b * 1000. + TOL:
            continue
        d = VG.altura_util(h, c, pt, phi_long)
        if d <= TOL:
            continue
        st_max = VG.espacamento_max_ramos(d)
        ramos = next((r for r in P.VIGA_RAMOS if VG.espacamento_ramos(b, c, pt, r) <= st_max + TOL), None)
        if ramos is None:            # nem 4 ramos atendem st,máx com esta bitola
            continue
        A = VG.area_barras(ramos, pt)
        for sp in PASSOS_VIGA_ESTRIBO:
            if sp > VG.espacamento_max_estribos(d) + TOL or A / sp < Asw_min - TOL:
                continue
            cons = A / sp
            if melhor is None or cons < melhor['consumo'] - 1e-12 or (
                    abs(cons - melhor['consumo']) <= 1e-12 and sp > melhor['spacing']):
                melhor = dict(diameter=pt, spacing=sp, ramos=ramos, consumo=cons)
            break                    # maior passo que atende para esta bitola
    return melhor


def _pele(b, h, c, phi_t, phi_long):
    As_min = VG.armadura_pele_minima(b, h)
    if As_min <= 0.:
        return dict(n=0, diameter=10.)
    z_inf = c + phi_t / 1000. + phi_long / 2000.
    z_sup = h - c - phi_t / 1000. - phi_long / 2000.
    melhor = None
    for phi in BITOLAS_VIGA_PELE:
        Ab = VG.area_barras(1, phi)
        n = max(1, math.ceil(As_min / Ab - 1e-9))
        while (z_sup - z_inf) / (n + 1) > VG.S_PELE_MAX + TOL:
            n += 1
        if melhor is None or n * Ab < melhor['As'] - 1e-12:
            melhor = dict(n=n, diameter=phi, As=n * Ab)
    return dict(n=melhor['n'], diameter=melhor['diameter'])


def sugerir_viga(D, D_max, estaca, materials, h_min=VIGA_H_MIN, h_max=VIGA_H_MAX):
    """Viga de coroamento (D-102): b = max(D, Dp) + 0,20 arredondado a 5 cm (D-78); h de `h_min`
    (0,60 m, D-78) em passos de 5 cm até atender a TODOS os checks do item 8.16
    (`viga_coroamento.verificar_viga`, ancoragem reta, ℓ_disp padrão): longitudinais mínimas iguais
    nas duas faces, estribos de menor consumo (ramos pelo st,máx) e pele com h > 0,60 m; desde o
    item 8.25a (D-129) também ℓ_disp ≥ arranque da N2 (`detalhamento.arranque_cm`, 40·Øl a 5 cm —
    padrão FundaCalc, D-124), para a cortina pré-dimensionada não nascer com a pendência do
    arranque (`res['arranque']` em m). `estaca` =
    bloco `armadura` (n, diameter, espiral, cobrimento). Devolve (viga {b, h, long_sup, long_inf,
    estribo, pele}, resultado de verificar_viga) — a última tentativa se nenhuma atende até h_max."""
    m = materials
    c = m['cover_soil']
    b = _arred_cima(max(D, D_max) + P.VIGA_FOLGA_PADRAO, PASSO_VIGA)
    viga = res = None
    arranque = CD.arranque_cm(estaca['diameter']) / 100.     # m (D-124, D-129)
    h = h_min
    while h <= h_max + TOL:
        As_min, _ = VG.armadura_minima_face(b, h, m['fck'], m['fyk'], m['gamma_c'], m['gamma_s'])
        est = None
        lon = _barras_face(As_min, b, c, 8.)
        if lon is not None:
            est = _estribo(b, h, c, lon['diameter'], m['fck'], m['fyk'])
        if lon is not None and est is not None:
            # 4 ramos: uma barra em cada canto dos dois estribos, ao menos 4 por face (D-165)
            n_min = 4 if est['ramos'] == 4 else 2
            lon = (_barras_face(As_min, b, c, est['diameter'], n_min, est['ramos'], m['fyk'])
                   or dict(lon, n=max(lon['n'], n_min)))
            bar = dict(n=lon['n'], diameter=lon['diameter'])
            viga = dict(b=b, h=round(h, 4), long_sup=dict(bar), long_inf=dict(bar),
                        estribo=dict(diameter=est['diameter'], spacing=est['spacing'],
                                     ramos=est['ramos']),
                        pele=_pele(b, h, c, est['diameter'], lon['diameter']))
            res = VG.verificar_viga(b, viga['h'], D, viga['long_sup'], viga['long_inf'],
                                    viga['estribo'], viga['pele'], estaca, m['fck'], m['fyk'],
                                    m['gamma_c'], m['gamma_s'], c, m['exposure_class'],
                                    D_max=D_max)
            res['arranque'] = arranque
            res['arranque_ok'] = res['ancoragem']['l_disp'] >= arranque - TOL
            if res['estado'] == ATENDE and res['arranque_ok']:
                return viga, res
        h = round(h + PASSO_VIGA, 4)
    # nenhuma altura até h_max comporta o arranque (D-129): a última tentativa não sai "Atende"
    if res is not None and not res['arranque_ok']:
        res['estado'] = NAO_ATENDE
    return viga, res


# ============================================================================= vedação (tela)
def _sugerir_tela(seg, ved):
    """Tela de menor As/m (empate: maior espaçamento) que atende aos checks da laje do item 8.14
    para o s do trecho (D-103); None se nenhuma atende. `ved` = verificar_vedacao do trecho."""
    lj = ved.get('laje')
    if lj is None:
        return None
    m, ve = seg['materials'], seg['cortina']['vedacao']
    melhor = None
    for phi in BITOLAS_TELA:
        for sp in ESPACAMENTOS_TELA:
            As = area_por_metro(phi, sp)
            if melhor is not None and As >= melhor['As'] - 1e-12:
                continue
            r = VE.dimensionar_laje(ved['p_d'], ved['l0_plano_medio'], ved['t_apoio'],
                                    ve['espessura'], dict(diameter=phi, spacing=sp), ve['fck'],
                                    m['fyk'], m['gamma_c'], m['gamma_s'], m['exposure_class'],
                                    p_ser=ved['p_ser'])
            if r['estado'] == ATENDE:
                melhor = dict(diameter=phi, spacing=sp, As=As)
    return melhor


# ============================================================================= candidato (D, s)
def _candidato(seg0, D, s, Dp=None):
    """Cópia do trecho com D, s (e Dp) — ficha calculada, viga com b ≥ max(D, Dp) provisória."""
    seg = copy.deepcopy(seg0)
    c = seg['cortina']
    c.update(D=D, s=round(s, 4), D_primaria=Dp, ficha_modo='calculada', ficha=None)
    Dm = max(D, Dp or D)
    c['viga']['b'] = max(c['viga']['b'], _arred_cima(Dm + P.VIGA_FOLGA_PADRAO, PASSO_VIGA))
    a = c['armadura']
    # a armadura informada tem de caber para a validação (a sugerida substitui depois)
    if D - 2 * (a['cobrimento'] + a['espiral']['diameter'] / 1000.) - a['diameter'] / 1000. <= TOL:
        a.update(diameter=10.)
        a['espiral']['diameter'] = max(5., a['espiral']['diameter'] if a['espiral']['diameter']
                                       <= 6.3 else 5.)
    return seg


def _avaliar_estaca(seg, ficha=None, cache=None):
    """Armadura, espiral e checks resolvíveis da estaca para o trecho candidato `seg`. Devolve
    {ok, falhas [texto], ficha, esf, M_ser, armadura, espiral, z_pe, ...}."""
    c, m = seg['cortina'], seg['materials']
    a = c['armadura']
    out = dict(ok=False, falhas=[], ficha=None, esf=None, Md=None, Vd=None, M_ser=None,
               armadura=None, espiral=None, z_pe=None, motivos=set())
    ficha = FI.ficha_trecho(seg, blum_informativo=False) if ficha is None else ficha
    out['ficha'] = ficha
    if ficha.eq is None or ficha.D_adotada is None:
        out['falhas'].append(f'Ficha sem solução: {ficha.mensagem}')
        return out
    out['z_pe'] = ficha.z_pe
    esf = ES.esforcos_trecho(seg, ficha=ficha)
    out['esf'] = esf
    if esf.estado != ATENDE or esf.estaca is None:
        out['falhas'].append('Esforços indisponíveis: ' + esf.mensagem)
        return out
    par = PRC.parametros_estruturais(seg)
    Md, Vd = esf.estaca['Md'], esf.estaca['Vd']
    out.update(Md=Md, Vd=Vd, parametros=par)
    M_ser = None
    if not c.get('provisoria'):
        sv = FC.momento_servico_trecho(seg, esf=esf, ficha=ficha)   # equilíbrio-limite (D-160)
        if sv['estado'] != ATENDE:
            out['falhas'].append('Momento de serviço indisponível: ' + sv['mensagem'])
            return out
        M_ser = sv['M_ser']
    out['M_ser'] = M_ser
    arm = esp = None
    # Ø inicial da espiral (D-101 hip. 3): o informado; se nenhuma armadura atende com ele, 5 mm
    # (maior r_s, Ø ≤ 20 mm) e 8 mm (Ø até 32 mm)
    for phi_t0 in dict.fromkeys((a['espiral']['diameter'], 5., 8.)):
        phi_t = phi_t0
        for _ in range(N_VOLTAS_ESPIRAL):
            arm, mot = sugerir_armadura_estaca(
                Md, M_ser, c['D'], a['cobrimento'], phi_t, par['fck_calc'], par['gamma_c_calc'],
                m['fyk'], m['gamma_s'], m['exposure_class'], fck_minimos=par['fck_minimos'],
                fck_fissuracao=par['fck_fissuracao'], cache=cache,
                rho_max=SC.rho_max_sugestao(seg), phi_max=SC.phi_max_sugestao(seg),
                s_execucao=SC.espacamento_livre_execucao(seg))
            out['motivos'] |= mot
            if arm is None:
                break
            phi_arm = phi_t
            esp = CC.sugerir_espiral(Vd, c['D'], arm['diameter'], a['cobrimento'],
                                     par['fck_calc'], m['fyk'], par['gamma_c_calc'], m['gamma_s'],
                                     fck_fct=par['fck_minimos'],
                                     s_execucao=SC.espacamento_livre_execucao(seg))   # D-142
            if esp is None or abs(esp['diameter'] - phi_t) <= TOL:
                break
            phi_t = esp['diameter']
        if arm is not None:
            break
    if arm is None:
        out['falhas'].append('Flexão/ELS-W: nenhuma armadura n × Ø atende ('
                             + '; '.join(sorted(out['motivos'])) + ')')
        return out
    out['armadura'] = arm
    if esp is None:
        out['falhas'].append('Cortante: nenhuma espiral atende (VSd > VRd2 ou mínimo/passo) — '
                             'aumentar D ou fck')
        return out
    if abs(esp['diameter'] - phi_arm) > TOL:
        out['falhas'].append('Armadura e espiral não convergiram (Ø da espiral alternando)')
        return out
    out['espiral'] = esp
    out['ok'] = True
    return out


def _aplicar_estaca(seg, av):
    a = seg['cortina']['armadura']
    a.update(n=av['armadura']['n'], diameter=av['armadura']['diameter'])
    a['espiral'] = dict(diameter=av['espiral']['diameter'], passo=av['espiral']['passo'])


def _passo_melhor_tentativa(seg, pt):
    """Passo da espiral da MELHOR TENTATIVA (só relatório): 5 cm (D-100 hip. 6) ou, com o espaçamento
    livre de execução ligado (D-142), o menor passo da lista com s − Ø_t ≥ o critério."""
    s_ex = SC.espacamento_livre_execucao(seg)
    if s_ex is None:
        return .05
    ok = [s for s in CC.PASSOS_SUGESTAO if s - pt / 1000. >= s_ex - TOL]
    return ok[0] if ok else CC.PASSOS_SUGESTAO[-1]


def _melhor_esforco(seg, av):
    """Armadura/espiral da MELHOR TENTATIVA quando nenhuma atende (só para o relatório): a armadura
    que cabe com o maior MRd (pior orientação) e a espiral de maior Asw/s com Ø_t ≥ Ø/4 e passo
    5 cm (D-100 hip. 6)."""
    c, m = seg['cortina'], seg['materials']
    a = c['armadura']
    par = av.get('parametros') or PRC.parametros_estruturais(seg)
    arm = av.get('armadura')
    if arm is None:
        best = None
        for phi_t in (5., 8.):
            for phi in SC.BITOLAS:
                if phi > SC.PHI_MAX_RAZAO * c['D'] * 1000. + TOL or phi_t < phi / 4. - TOL:
                    continue
                if phi > SC.phi_max_sugestao(seg) + TOL:                       # D-141
                    continue
                try:
                    rs = SC.raio_barras(c['D'], a['cobrimento'], phi_t, phi)
                except ValueError:
                    continue
                As_lim = min(SC.armadura_maxima(c['D']),
                             SC.rho_max_sugestao(seg) * SC.area_concreto(c['D']))   # D-139
                n = min(SC.N_BARRAS_SUGESTAO_MAX, math.floor(As_lim / SC.area_barra(phi) + 1e-9))
                while n >= SC.N_BARRAS_MIN and SC.espacamentos(c['D'], n, rs, phi)['livre'] < \
                        SC.espacamento_livre_minimo(
                            phi, s_execucao=SC.espacamento_livre_execucao(seg)) - TOL:
                    n -= 1
                if n < SC.N_BARRAS_MIN:
                    continue
                r = SC.mrd_pior(c['D'], n, phi, a['cobrimento'], phi_t, par['fck_calc'], m['fyk'],
                                par['gamma_c_calc'], m['gamma_s'])
                if best is None or r['MRd'] > best[0]:
                    best = (r['MRd'], n, phi, phi_t)
        if best is None:
            return
        a.update(n=best[1], diameter=best[2])
        a['espiral'] = dict(diameter=best[3], passo=_passo_melhor_tentativa(seg, best[3]))
    else:
        a.update(n=arm['n'], diameter=arm['diameter'])
    phi = a['diameter']
    esp = av.get('espiral')
    if esp is None:
        cand = [pt for pt in CC.BITOLAS_ESPIRAL if pt >= max(5., phi / 4.) - TOL]
        for pt in sorted(cand, reverse=True):
            try:
                SC.raio_barras(c['D'], a['cobrimento'], pt, phi)
            except ValueError:
                continue
            a['espiral'] = dict(diameter=pt, passo=_passo_melhor_tentativa(seg, pt))
            break
    else:
        a['espiral'] = dict(diameter=esp['diameter'], passo=esp['passo'])


def deslocamento_na_busca(seg, opc):
    """True se o deslocamento do topo restringe a busca (item 8.36a; D-152, opção (a), decidido
    pelo engenheiro (Rodrigo) em 2026-10-28): `DESLOCAMENTO_NA_BUSCA`, a estimativa ligada nas
    opções (`deslocamento`) e o critério `deslocamento_nao_governa` desligado (ligado, o "Não
    atende (ELS)" vira aviso — D-147 — e o deslocamento não restringe nada)."""
    return bool(DESLOCAMENTO_NA_BUSCA and opc.get('deslocamento', True)
                and not seg['criteria']['cortina'].get('deslocamento_nao_governa', False))


def _check_geometria(seg, L):
    """Check do espaçamento real (item 8.22a, D-118) do trecho candidato com comprimento L."""
    c = seg['cortina']
    dist = G.distribuir(L, c['s'], c['tipo'])
    D, Dp = G.diametros(c)
    return G.check_espacamento_real(c['tipo'], D, Dp, dist['s'], s_informado=c['s'], L=L,
                                    n_vaos=dist['n_vaos'])


def _avaliar(seg0, D, s, Dp, cache=None, L=None):
    """Avaliação completa de (D, s): estaca + secante + vedação (tela) e, na ESPACADA, a ficha
    (depende de s). Com L (comprimento real do trecho), confere também o s real (D-118); os
    esforços, a ficha, a vedação e a sobreposição usam o s INFORMADO (>= s real: a favor da
    segurança nas três tipologias — D-118). O deslocamento do topo NÃO é avaliado aqui (item 8.36a:
    a busca o confere à parte, `_delta_candidato`); `delta`/`falha_desl` são preenchidos por ela.
    Devolve {ok, falhas, seg (candidato com armadura/espiral/tela), estaca, delta, falha_desl, ...}."""
    seg = _candidato(seg0, D, s, Dp)
    av = _avaliar_estaca(seg, cache=cache)
    res = dict(D=D, s=round(s, 4), Dp=Dp, ok=False, falhas=list(av['falhas']), seg=seg, estaca=av,
               delta=None, falha_desl=False)
    c = seg['cortina']
    if L is not None:
        ck = _check_geometria(seg, L)
        if ck['estado'] != ATENDE:
            res['falhas'].insert(0, f"{ck['verificacao']}: {ck['detalhe']}")
    if c['tipo'] == 'ESPACADA' and av['ficha'] is not None:
        # na ESPACADA a ficha e a contraforça de Blum dependem de s (ativo em s, passivo em D ou
        # Weißenbach ≤ s): resolvíveis pela busca
        for ck in av['ficha'].checks:
            if ck['estado'] == NAO_ATENDE:
                res['falhas'].append(f"{ck['verificacao']}: {ck['detalhe']}")
    if not av['ok']:
        _melhor_esforco(seg, av)
        return res
    _aplicar_estaca(seg, av)
    if c['tipo'] == 'SECANTE':
        r = SE.verificar_secante(seg, ficha=av['ficha'])
        if r['estado'] != ATENDE:
            res['falhas'].append(f"Secante: sobreposição no pé e_pe = {_n(r['e_pe'] or 0., 3)} m ≤ 0")
    if c['tipo'] == 'ESPACADA':
        ve = VE.verificar_vedacao(seg)
        lim = P.vao_livre_admissivel(seg['criteria']['cortina'], c['D'])   # D-69, D-138
        for ck in ve['checks']:
            if ck['estado'] == NAO_ATENDE and ck['verificacao'] == VE.VERIF_ARQ and lim > TOL:
                res['falhas'].append(f"Vedação / arqueamento: {ck['detalhe']}")
        if c['vedacao']['tipo'] == 'concreto_projetado' and ve.get('laje') is not None:
            tela = _sugerir_tela(seg, ve)
            if tela is None:
                res['falhas'].append('Vedação de concreto projetado: nenhuma tela atende com a '
                                     f'espessura {_n(c["vedacao"]["espessura"])} m')
            else:
                c['vedacao']['barras'] = dict(diameter=tela['diameter'], spacing=tela['spacing'])
                res['tela'] = tela
    res['ok'] = not res['falhas']
    return res


def _delta_trecho(seg, L=None, blum_informativo=True):
    """δ do item 8.17 do trecho `seg` com o s de cálculo = s REAL L/n_vãos se L é dado (como a
    análise do projeto, `deslocamento_projeto`, D-82/D-89), senão o s informado. Item 8.36a
    (D-152): δ NÃO é monótono em s, então o s informado (≥ s real) não é a favor da segurança no
    deslocamento — ao contrário dos esforços (D-118)."""
    c = seg['cortina']
    s = None if L is None else G.distribuir(L, c['s'], c['tipo'])['s']
    fi = FI.ficha_trecho(seg, s=s, blum_informativo=blum_informativo)
    return DS.deslocamento_trecho(seg, ficha=fi, s=s)


def _delta_candidato(seg0, D, s, Dp, L=None, cache=None):
    """Deslocamento do topo (item 8.17) do candidato (D, s, Dp) SEM dimensionar a estaca: δ não
    depende da armadura nem da viga (EI = fator·Ecs·Ic da seção bruta, D-99); s de cálculo = s real
    com L (`_delta_trecho`). `cache` (dict) por (D, Dp, s de cálculo): com L, vários s informados
    dão o mesmo s real e o mesmo δ. Item 8.36a (D-152). Devolve o dict de `deslocamento_trecho`."""
    tipo = seg0['cortina']['tipo']
    k = (D, Dp, round(_s_real(L, s, tipo), 9))
    if cache is not None and k in cache:
        return cache[k]
    d = _delta_trecho(_candidato(seg0, D, s, Dp), L, blum_informativo=False)
    if cache is not None:
        cache[k] = d
    return d


def _falha_delta(d):
    """Texto da recusa pelo deslocamento (item 8.36a; D-147, D-152)."""
    return (f"Deslocamento do topo: δ ≈ {_n(d['delta'] * 1000., 1)} mm > "
            f"{_n(DS.FATOR_NAO_ATENDE, 0)} × limite = "
            f"{_n(DS.FATOR_NAO_ATENDE * d['limite'] * 1000., 1)} mm (ELS; D-147, D-152)")


def _delta_ok(d):
    """δ estimado e ≤ 3 × limite (estado do check diferente de "Não atende"; com δ não estimado —
    "Não verificado" — a busca não recusa, como na reverificação, D-147)."""
    return d['estado'] != NAO_ATENDE


# ============================================================================= reverificação
def reverificar(segment, deslocamento=True, comprimento=None):
    """Todos os checks da estaca do trecho CORTINA com as funções dos itens 8.4–8.17: ficha (e
    contraforça de Blum), ruptura hidráulica, processo executivo, flexão, cortante, fissuração,
    secante, vedação, viga e (aviso) deslocamento; com `comprimento` (m, o do trecho), também o
    espaçamento real (item 8.22a, D-118). Devolve {estado, checks [com 'origem'], falhas, avisos,
    ficha, esforcos, deslocamento}."""
    seg = segment
    c, m = seg['cortina'], seg['materials']
    a = c['armadura']
    ficha = FI.ficha_trecho(seg)
    checks, avisos = [], []

    def add(origem, cks):
        for ck in cks:
            checks.append(dict(ck, origem=origem))
    L = _comprimento(comprimento)
    if L is not None:
        add('geometria', [_check_geometria(seg, L)])
    add('ficha', ficha.checks)
    add('hidraulica', [HI.hidraulica_trecho(seg, ficha=ficha).check])
    pp = PRC.verificar_processo(seg)
    add('processo', pp['checks'])
    avisos += pp['avisos']
    esf = ES.esforcos_trecho(seg, ficha=ficha) if ficha.eq is not None else None
    if esf is not None and esf.estado == ATENDE and esf.estaca is not None:
        par = pp['parametros']
        # flexão sem a sugestão (a sugestão do 8.10 é cara e aqui não é usada)
        fl = SC.dimensionar_flexao(esf.estaca['Md'], c['D'], a['n'], a['diameter'],
                                   a['cobrimento'], a['espiral']['diameter'], par['fck_calc'],
                                   m['fyk'], par['gamma_c_calc'], m['gamma_s'], sugerir=False,
                                   fck_fct=par['fck_minimos'],
                                   s_execucao=SC.espacamento_livre_execucao(seg))
        add('flexao', fl['checks'])
        add('cortante', CC.cortante_trecho(seg, esf=esf)['checks'])
        add('fissuracao', FC.fissuracao_trecho(seg, esf=esf)['checks'])
    else:
        msg = 'Esforços indisponíveis (ficha sem equilíbrio): estaca não verificada.'
        add('flexao', [SC._check('Flexão — seção circular', NAO_VERIFICADO, None, None, msg,
                                 SC.FONTE_FLEXAO)])
    sec = SE.verificar_secante(seg, ficha=ficha)
    add('secante', sec['checks'])
    avisos += sec['avisos']
    ved = VE.verificar_vedacao(seg)
    add('vedacao', ved['checks'])
    avisos += ved['avisos']
    vg = VG.verificar_viga_trecho(seg)
    add('viga', vg['checks'])
    avisos += [x for x in vg['avisos'] if x != VG.AVISO_SEM_CARGA]
    desl = None
    if deslocamento and ficha.eq is not None:
        # item 8.36a (D-152): com o comprimento, δ com o s REAL (δ não é monótono em s)
        desl = (DS.deslocamento_trecho(seg, ficha=ficha) if L is None else _delta_trecho(seg, L))
        add('deslocamento', desl['checks'])
        avisos += desl['avisos']
    estado = EST.pior_estado(ck['estado'] for ck in checks)
    falhas = [f"{ck['origem']}: {ck['verificacao']} — {ck['detalhe']}" for ck in checks
              if ck['estado'] in (NAO_ATENDE, NAO_VERIFICADO)]
    return dict(estado=estado, checks=checks, falhas=falhas, avisos=list(dict.fromkeys(avisos)),
                ficha=ficha, esforcos=esf, deslocamento=desl)


# ============================================================================= busca
def _faixa_s(seg0, D, Dp, opc, z_pe=None, L=None):
    """Lista crescente de s candidatos para D (D-100 hip. 2) e nota. SECANTE precisa de z_pé.
    Com L (comprimento real do trecho, item 8.22a — D-118) o s real L/n_vãos (D-82) é conferido:
    - JUSTAPOSTA: n_vãos = piso(L/(D + folga)) (>= 1) e s = L/n_vãos (0,1 mm acima) → s real =
      s informado >= D + folga (a folga construtiva vale no s REAL);
    - ESPACADA: tira os s com s real <= D; SECANTE: tira os s com 2·s real < max(D, Dp) — o s real
      é monótono em s, logo a lista continua um intervalo (bisseção, D-100 hip. 4). Lista vazia
      depois do filtro: fica o 1º s (a falha sai no check do espaçamento real)."""
    lista, nota = _faixa_s_nominal(seg0, D, Dp, opc, z_pe, L)
    tipo = seg0['cortina']['tipo']
    if L is None or tipo == 'JUSTAPOSTA' or not lista:
        return lista, nota
    Dp_ = D if Dp is None or tipo != 'SECANTE' else Dp
    if tipo == 'ESPACADA':
        ok = [s for s in lista if _s_real(L, s, tipo) - D > TOL]
        nota += f"; s real = L/teto(L/s) > D com L = {_n(L)} m (D-118)"
    else:
        ok = [s for s in lista if 2. * _s_real(L, s, tipo) >= max(D, Dp_) - TOL]
        nota += f"; 2·s real >= max(D, Dp) com L = {_n(L)} m, nº de vãos par (D-85, D-118)"
    return (ok or lista[:1]), nota


def _faixa_s_nominal(seg0, D, Dp, opc, z_pe=None, L=None):
    c = seg0['cortina']
    tipo = c['tipo']
    if tipo == 'JUSTAPOSTA':
        f = opc['folga_justaposta']
        if L is None:
            return [round(D + f, 4)], (
                f"JUSTAPOSTA: s = D + folga {_n(f * 100, 0)} cm (prática, D-100)")
        n = max(1, math.floor(L / (D + f) + 1e-9))
        s = _ceil_s(L / n)
        return [s], (f"JUSTAPOSTA: s = L/piso(L/(D + folga)) = {_n(L)}/{n} = {_n(L / n, 3)} m "
                     f"(folga {_n(f * 100, 0)} cm no s real, prática D-100; L real do trecho, D-118)")
    if tipo == 'ESPACADA':
        p = opc['passo_espacada']
        s_max = opc['s_max_razao'] * D
        nota = f"ESPACADA: s de D + {_n(p * 100, 0)} cm até {_n(opc['s_max_razao'], 1)}·D"
        # vão admitido sem vedação do candidato D: absoluto ou fração de D (D-69, D-138)
        lim = P.vao_livre_admissivel(seg0['criteria']['cortina'], D)
        if c['vedacao']['tipo'] == 'nenhuma':
            s_max = min(s_max, D + lim)
            nota += f" e até D + vão livre admitido sem vedação ({_n(lim, 2)} m, D-69)"
        lista = []
        k = 1
        while D + k * p <= s_max + TOL:
            lista.append(round(D + k * p, 4))
            k += 1
        if not lista:
            # vão admitido < passo: o vão admitido (se > 0) ou o menor vão prático — melhor tentativa
            lista = [round(D + lim, 4)] if lim > TOL else [round(D + p, 4)]
            if lim <= TOL:
                nota += (' — sem vedação e vão admitido 0: nenhum s atende ao arqueamento; usado o '
                         f'menor vão prático ({_n(p * 100, 0)} cm) e indicada a vedação')
        return lista, nota
    # SECANTE
    p = opc['passo_secante']
    i = seg0['criteria']['cortina']['tolerancia_verticalidade']
    Dp_ = D if Dp is None else Dp
    s_lo = _arred_cima(max(D, Dp_) / 2., p)
    s_sup = (D + Dp_) / 2. - 2. * i * (z_pe or 0.)       # e_pe > 0 ⇔ s < s_sup (D-97)
    s_hi = _arred_baixo(s_sup - 1e-6, p)
    s_hi = min(s_hi, _arred_baixo((D + Dp_) / 2. - 1e-6, p))
    nota = (f"SECANTE: 2·s ≥ max(D, Dp) → s ≥ {_n(s_lo, 2)} m; e_pe > 0 com i = {_n(i * 100, 2)} % e "
            f"z_pé = {_n(z_pe or 0.)} m → s < (D + Dp)/2 − 2·i·z_pé = {_n(s_sup, 3)} m (D-97)")
    lista = []
    k = 0
    while s_lo + k * p <= s_hi + TOL:
        lista.append(round(s_lo + k * p, 4))
        k += 1
    return lista, nota


def _dp_sugerido(c, D):
    """Dp da primária (SECANTE; D-100 hip. 5): None se o usuário deixou None (= D); senão mantém a
    diferença Dp − D informada, no valor mais próximo da lista ≥ 0,30 m."""
    if c['tipo'] != 'SECANTE' or c.get('D_primaria') is None:
        return None
    alvo = D + (c['D_primaria'] - c['D'])
    lista = sorted(set(v for vs in DIAMETROS_PROCESSO.values() for v in vs))
    return min(lista, key=lambda v: (abs(v - alvo), -v))


def predimensionar(segment, opcoes=None, comprimento=None):
    """Pré-dimensionamento do trecho CORTINA validado (item 8.18). `opcoes` completa
    `opcoes_padrao()`. `comprimento` = comprimento REAL do trecho (m; item 8.22a, D-118): com ele
    a busca confere o s real L/n_vãos da distribuição em planta (D-82) — JUSTAPOSTA s real >= D +
    folga, ESPACADA s real > D, SECANTE 2·s real >= max(D, Dp) — e a reverificação traz o check
    "Geometria — espaçamento real"; None = sem conferência (só o trecho; use
    `predimensionar_trecho(project, i)`). A entrada não é alterada. Devolve {estado ('Atende' |
    'Não atende' | 'Não verificado'), atende, cortina (bloco sugerido completo), resumo {tipo, D,
    D_primaria, s, s_real, n_vaos, comprimento_trecho, ficha, comprimento, z_pe, Md, Vd, M_ser,
    armadura, espiral, viga, tela}, checks (reverificação, com 'origem'), falhas [texto], avisos,
    sugestoes, historico [texto pt-BR], tentativas [{D, s, ok, falhas}], opcoes, tempo (s)}."""
    t0 = time.perf_counter()
    opc = opcoes_padrao()
    opc.update(opcoes or {})
    L = _comprimento(comprimento)
    seg0 = validar_trecho(segment, L)
    if seg0.get('typology') != 'CORTINA':
        raise ValueError(f'Trecho {seg0.get("name", "")}: o pré-dimensionamento da cortina exige a '
                         'tipologia CORTINA.')
    c0 = seg0['cortina']
    tipo = c0['tipo']
    Ds = tuple(opc['diametros'] or diametros_processo(c0['processo']))
    if not Ds or any(not d > 0 for d in Ds):
        raise ValueError("opcoes['diametros']: lista de diâmetros > 0.")
    Ds = tuple(sorted(Ds))
    hist = [f"Trecho {seg0.get('name', '')}: cortina {tipo}, processo "
            f"{P.PROCESSOS_CORTINA[c0['processo']]}, H = {_n(c0['H'])} m; diâmetros em teste "
            f"{', '.join(_n(d) for d in Ds)} m ({FONTE_DIAMETROS}).",
            'Critério: menor D com algum s que atende a todos os checks resolvíveis da estaca '
            '(flexão com ductilidade, cortante, ELS-W se permanente, sobreposição das secantes, '
            'vedação); para esse D, o maior s (D-100).',
            (f'Comprimento real do trecho L = {_n(L)} m: s real = L/nº de vãos (D-82) conferido na '
             'busca (D-118).' if L is not None else
             'Pré-dimensionamento sem o comprimento do trecho: s real (L/nº de vãos, D-82) não '
             'conferido — vale o s informado (D-118).')]
    desl = deslocamento_na_busca(seg0, opc)
    if desl:
        hist.append('Deslocamento do topo NO critério da busca: δ ≤ 3 × limite (item 8.36a; D-152, '
                    'opção (a), decidido pelo engenheiro em 2026-10-28). δ não é monótono em s nem em '
                    'D: para cada D, varridos para baixo os s que atendem aos demais checks, a partir '
                    'do maior.')
    elif not opc.get('deslocamento', True):
        hist.append("Deslocamento do topo NÃO estimado (opção 'deslocamento' desligada): fora do "
                    'critério da busca e fora da reverificação final.')
    elif not DESLOCAMENTO_NA_BUSCA:
        hist.append('Deslocamento do topo FORA do critério da busca (regra do 8.35, D-147): só na '
                    'reverificação final.')
    else:
        hist.append('Deslocamento do topo FORA do critério da busca ("deslocamento não governa" '
                    'ligado em Critérios): só na reverificação final, como aviso (D-147).')
    tentativas, final, melhor_falha, vazios = [], None, None, []
    rej_desl = 0                   # candidatos que atendem aos demais checks recusados pelo δ
    cache_d = {}                   # δ por (D, Dp, s de cálculo) — item 8.36a
    cache = {}                     # MRd por (D, n, Ø, ...) — reaproveitado entre os s de um D
    for D in Ds:
        Dp = _dp_sugerido(c0, D)
        z_pe = None
        if tipo == 'SECANTE':
            f0 = FI.ficha_trecho(_candidato(seg0, D, max(D, Dp or D) / 2. + .01, Dp),
                                 blum_informativo=False)
            z_pe = f0.z_pe if f0.D_adotada is not None else None
            if z_pe is None:
                tentativas.append(dict(D=D, s=None, ok=False, falhas=['Ficha sem solução']))
                hist.append(f'D = {_n(D)} m: ficha sem solução.')
                continue
        lista, nota = _faixa_s(seg0, D, Dp, opc, z_pe, L)
        if not lista:
            # sem s possível: a estrutura nem é avaliada (só se for a melhor tentativa, no fim)
            s_try = _arred_cima(max(D, Dp or D) / 2., opc['passo_secante'])
            fal = f'Secante: nenhum s com e_pe > 0 e 2·s ≥ max(D, Dp) ({nota})'
            vazios.append((D, s_try, Dp, fal))
            tentativas.append(dict(D=D, s=s_try, ok=False, falhas=[fal]))
            hist.append(f'D = {_n(D)} m: {nota} — intervalo vazio.')
            continue
        r_lo = _avaliar(seg0, D, lista[0], Dp, cache, L)
        tentativas.append(dict(D=D, s=r_lo['s'], ok=r_lo['ok'], falhas=list(r_lo['falhas']),
                               delta=None))
        if not r_lo['ok']:
            hist.append(f"D = {_n(D)} m, s = {_n(r_lo['s'], 3)} m (menor s do intervalo; {nota}): "
                        f"não atende — {'; '.join(r_lo['falhas'])}.")
            melhor_falha = _melhor(melhor_falha, r_lo)
            continue
        # bisseção do maior s que atende aos DEMAIS checks (D-100 hip. 4)
        lo, hi, r_ok = 0, len(lista), r_lo
        while hi - lo > 1:
            mid = (lo + hi) // 2
            r = _avaliar(seg0, D, lista[mid], Dp, cache, L)
            tentativas.append(dict(D=D, s=r['s'], ok=r['ok'], falhas=list(r['falhas']),
                                   delta=None))
            if r['ok']:
                lo, r_ok = mid, r
            else:
                hi = mid
        if not desl:
            hist.append(f"D = {_n(D)} m: atende; {nota}; maior s que atende = {_n(r_ok['s'], 3)} m "
                        f"(bisseção em {len(lista)} valores).")
            final = r_ok
            break
        # item 8.36a (D-152): δ não é monótono em s — varre os s que atendem aos demais checks, do
        # maior para o menor, só com o MDF; o primeiro com δ ≤ 3 × limite é dimensionado
        achou, rec = None, []
        for j in range(lo, -1, -1):
            d = _delta_candidato(seg0, D, lista[j], Dp, L, cache_d)
            if not _delta_ok(d):
                rej_desl += 1
                rec.append((d['delta'], lista[j], d))
                tentativas.append(dict(D=D, s=round(lista[j], 4), ok=False,
                                       falhas=[_falha_delta(d)], delta=d['delta']))
                continue
            r = r_ok if j == lo else _avaliar(seg0, D, lista[j], Dp, cache, L)
            r = dict(r, delta=d['delta'])
            tentativas.append(dict(D=D, s=r['s'], ok=r['ok'], falhas=list(r['falhas']),
                                   delta=d['delta']))
            if r['ok']:
                achou = r
                break
            melhor_falha = _melhor(melhor_falha, r)      # hip. 4 violada neste s: segue varrendo
        if achou is not None:
            hist.append(f"D = {_n(D)} m: atende; {nota}; maior s que atende aos demais checks = "
                        f"{_n(r_ok['s'], 3)} m (bisseção em {len(lista)} valores); maior s com δ ≤ "
                        f"3 × limite = {_n(achou['s'], 3)} m (δ = {_n(achou['delta'] * 1000., 1)} mm, "
                        f"{len(rec) + 1} estimativas de δ).")
            final = achou
            break
        # nenhum s deste D atende ao δ: a melhor tentativa do D é o s de MENOR δ (avaliado no fim,
        # só se for a escolhida); a busca segue para o próximo D (sem suposição de monotonia em D)
        dmin, s_min, d_min = min(rec, key=lambda x: x[0])
        hist.append(f"D = {_n(D)} m: os s de {_n(lista[0], 3)} a {_n(r_ok['s'], 3)} m atendem aos "
                    f"demais checks, mas todos com δ > 3 × limite (menor δ = {_n(dmin * 1000., 1)} mm "
                    f"em s = {_n(s_min, 3)} m).")
        melhor_falha = _melhor(melhor_falha, dict(D=D, s=round(s_min, 4), Dp=Dp, ok=False,
                                                  falhas=[_falha_delta(d_min)], delta=dmin,
                                                  falha_desl=True, pendente=True))

    if final is None:
        hist.append('Nenhum D da lista atende a todos os checks resolvíveis: devolvida a melhor '
                    'tentativa (menos falhas; empate: maior D).')
        final = melhor_falha
        if final is None and vazios:              # todos sem s possível: o maior D
            D, s_try, Dp, fal = vazios[-1]
            final = _avaliar(seg0, D, s_try, Dp, cache, L)
            final = dict(final, ok=False, falhas=[fal] + final['falhas'])
        if final is None:
            raise ValueError('Pré-dimensionamento sem nenhuma tentativa avaliável (ficha sem '
                             'solução para todos os diâmetros).')
        if final.get('pendente'):                 # melhor tentativa recusada só pelo δ (8.36a)
            r = _avaliar(seg0, final['D'], final['s'], final['Dp'], cache, L)
            final = dict(r, ok=False, falhas=list(r['falhas']) + final['falhas'],
                         delta=final['delta'], falha_desl=True)
    # mensagem verdadeira (item 8.36a): sem solução, "nenhum D/s avaliado atende ao deslocamento" só
    # se TODOS os (D, s) avaliados na busca passam de 3 × limite — os ainda sem δ são estimados aqui
    todos_desl = False
    if desl and not final.get('ok', False) and rej_desl:
        todos_desl = True
        vistos = set()
        for tt in tentativas:
            if tt['s'] is None or (tt['D'], tt['s']) in vistos:
                continue
            vistos.add((tt['D'], tt['s']))
            # já estimados vêm do cache; os sem δ (recusados por outro check) são estimados agora
            d = _delta_candidato(seg0, tt['D'], tt['s'], _dp_sugerido(c0, tt['D']), L, cache_d)
            if tt.get('delta') is None:
                tt['delta'] = d['delta']
            if _delta_ok(d):
                todos_desl = False
                break
    seg = final['seg']
    av = final['estaca']
    # viga de coroamento com a armadura adotada (D-102)
    c = seg['cortina']
    Dmax = max(c['D'], c['D_primaria'] or c['D']) if tipo == 'SECANTE' else c['D']
    cv = P.cobrimento_viga(seg)
    viga, _ = sugerir_viga(c['D'], Dmax, c['armadura'], dict(seg['materials'], cover_soil=cv))
    if viga is not None:
        c['viga'] = dict(viga, cobrimento=cv)
    seg = validar_trecho(seg, L)
    rv = reverificar(seg, deslocamento=opc['deslocamento'], comprimento=L)
    estado = rv['estado']
    sug = _sugestoes(seg, rv, busca_desl=desl, encontrou=final.get('ok', False),
                     rej_desl=rej_desl, todos_desl=todos_desl)
    ficha = rv['ficha']
    a = seg['cortina']['armadura']
    resumo = dict(
        tipo=tipo, D=seg['cortina']['D'], D_primaria=seg['cortina']['D_primaria'],
        s=seg['cortina']['s'], comprimento_trecho=L, s_real=None, n_vaos=None,
        ficha=getattr(ficha, 'D_adotada', None), comprimento=getattr(ficha, 'comprimento', None),
        z_pe=getattr(ficha, 'z_pe', None), metodo_ficha=getattr(ficha, 'metodo_adotado', None),
        Md=av.get('Md'), Vd=av.get('Vd'), M_ser=av.get('M_ser'),
        armadura=f"{a['n']} Ø{_phi_txt(a['diameter'])}",
        espiral=f"Ø{_phi_txt(a['espiral']['diameter'])} c/{_n(a['espiral']['passo'] * 100, 1)}",
        viga=seg['cortina']['viga'], tela=final.get('tela'),
        deslocamento=None if rv['deslocamento'] is None else rv['deslocamento']['delta'])
    if L is not None:
        dist = G.distribuir(L, resumo['s'], tipo)
        resumo.update(s_real=dist['s'], n_vaos=dist['n_vaos'])
        hist.append(f"Espaçamento real no trecho: {_n(L)}/{dist['n_vaos']} = {_n(dist['s'], 3)} m "
                    f"({dist['n']} estacas; D-82).")
    if ficha is not None and ficha.D_adotada is not None:
        hist.append(f"Sugestão: D = {_n(resumo['D'])} m, s = {_n(resumo['s'], 3)} m, ficha "
                    f"{_n(resumo['ficha'])} m (comprimento {_n(resumo['comprimento'])} m, "
                    f"{resumo['metodo_ficha']}), {resumo['armadura']}, espiral {resumo['espiral']}, "
                    f"viga {_n(c['viga']['b'])} × {_n(c['viga']['h'])} m; estado: {estado}.")
    avisos = list(rv['avisos'])
    if c0.get('ficha_modo') == 'imposta':
        avisos.append('Ficha imposta no trecho: a sugestão usa a ficha CALCULADA (D-104); para manter '
                      'a imposta, aplique e reverifique.')
    dt = time.perf_counter() - t0
    hist.append(f'Tempo do pré-dimensionamento: {_n(dt, 2)} s.')
    return dict(estado=estado, atende=estado == ATENDE, cortina=copy.deepcopy(seg['cortina']),
                resumo=resumo, checks=rv['checks'], falhas=rv['falhas'], avisos=avisos,
                sugestoes=sug, historico=hist, tentativas=tentativas, opcoes=opc, tempo=dt,
                encontrou=final.get('ok', False), deslocamento_na_busca=desl)


def _melhor(atual, r):
    """Melhor tentativa entre as que falham: menos falhas; empate: maior D (D-100 hip. 6)."""
    if atual is None:
        return r
    return min((atual, r), key=lambda x: (len(x['falhas']), -x['D']))


def _sugestoes(seg, rv, busca_desl=False, encontrou=True, rej_desl=0, todos_desl=False):
    """Sugestões em texto para o que a busca não resolveu (nada é ligado sozinho). `busca_desl`:
    o deslocamento estava no critério da busca (item 8.36a); `encontrou`: a busca achou candidato;
    `rej_desl`: nº de candidatos que atendem aos demais checks recusados pelo δ; `todos_desl`: TODOS
    os (D, s) avaliados na busca têm δ > 3 × limite — só então sai "nenhum D/s/armadura avaliado
    atende ao deslocamento"; senão "nenhum candidato avaliado atende" (frases verdadeiras)."""
    out = []
    nomes = {ck['verificacao'] for ck in rv['checks'] if ck['estado'] == NAO_ATENDE}
    c = seg['cortina']
    if DS.VERIFICACAO in nomes:
        fim = ('conferir as molas do solo (nh/kh em Solo e cargas) ou, sem vizinhos/redes, marcar '
               '"deslocamento não governa" (Critérios).')
        if busca_desl and not encontrou and todos_desl:
            # item 8.36a (D-152): todos os (D, s) avaliados passam de 3 × limite
            out.append('Deslocamento do topo acima de 3 × o limite (Não atende — ELS): nenhum '
                       'D/s/armadura avaliado na busca atende ao deslocamento (todos acima de 3 × o '
                       'limite) — considerar apoio (tirante/estronca), ' + fim)
        elif busca_desl and not encontrou and rej_desl:
            # os que atendem aos demais checks passam de 3 × limite; outros (D, s) falham em outros
            out.append('Deslocamento do topo acima de 3 × o limite (Não atende — ELS): nenhum '
                       'candidato avaliado atende a todos os checks — os que atendem aos demais '
                       'ficam acima de 3 × o limite no deslocamento; considerar apoio '
                       '(tirante/estronca), ampliar a lista de diâmetros, ' + fim)
        elif busca_desl:
            out.append('Deslocamento do topo acima de 3 × o limite (Não atende — ELS) na melhor '
                       'tentativa: resolver antes os demais checks; se persistir, considerar apoio '
                       '(tirante/estronca), ' + fim)
        else:
            # regra do 8.35 (D-147; `DESLOCAMENTO_NA_BUSCA` False): fora do critério da busca
            out.append('Deslocamento do topo acima de 3 × o limite (Não atende — ELS), fora do '
                       'critério da busca: reduzir s ou aumentar D, prever apoio (tirante/estronca), '
                       + fim)
    if PRC.VERIF_CLASSE in nomes:
        out.append('Processo executivo: especificar o concreto da classe exigida pela Tab. 4 da '
                   'NBR 6122:2022 (Materiais).')
    if PRC.VERIF_COBRIMENTO in nomes:
        out.append('Processo executivo: aumentar o cobrimento da estaca (Tab. 7.2; 45 mm).')
    if VE.VERIF_ARQ in nomes:
        out.append('Vedação: o vão livre entre estacas excede o admitido sem vedação (Critérios, '
                   'D-69) — ligar a parede de concreto projetado ou usar JUSTAPOSTA/SECANTE.')
    if FI.NOME_ADOTADA in nomes or any(ck['origem'] == 'hidraulica' and ck['estado'] == NAO_ATENDE
                                       for ck in rv['checks']):
        out.append('Ficha/ruptura hidráulica: não dependem de D nem de s nas JUSTAPOSTA/SECANTE — '
                   'rever solo, NA, critérios ou considerar apoio (tirante/estronca, fase futura).')
    if any(ck['estado'] == NAO_ATENDE and ck['origem'] in ('flexao', 'cortante', 'fissuracao',
                                                           'secante')
           for ck in rv['checks']):
        out.append('Estaca: nenhum D da lista resolve — ampliar a lista de diâmetros (opção '
                   "'diametros'), aumentar o fck, mudar o tipo de cortina ou considerar apoio.")
    if c['tipo'] == 'SECANTE' and SE.VERIF in nomes:
        out.append('Secante: reduzir a tolerância de verticalidade (executora) ou aumentar D.')
    return out


def predimensionar_trecho(project, i, opcoes=None):
    """`predimensionar` do trecho i do projeto com o comprimento REAL do trecho
    (`project.comprimento_trecho`; item 8.22a, D-118)."""
    if not 0 <= i < len(project['segments']):
        raise IndexError(f'Trecho {i} inexistente.')
    return predimensionar(project['segments'][i], opcoes, comprimento=P.comprimento_trecho(project, i))


def aplicar_sugestao(project, i, sugestao):
    """Novo projeto validado com o bloco `cortina` da sugestão no trecho i (não altera `project`
    nem `sugestao`)."""
    p = P.validate(project)
    if not 0 <= i < len(p['segments']):
        raise IndexError(f'Trecho {i} inexistente.')
    p['segments'][i]['cortina'] = copy.deepcopy(sugestao['cortina'])
    return P.validate(p)


# ============================================================================= troca para CORTINA (8.20a)
def aplicar_ao_trocar(segment, opcoes=None, comprimento=None):
    """Item 8.20a (D-111): chamado por `murocalc.secao.trocar_tipologia` quando o trecho passa a
    CORTINA (já com `typology` = 'CORTINA'). Altera `segment` NO LUGAR e devolve {aplicado (bool),
    motivo ('editado' | 'aplicado' | 'sem_solucao' | 'erro'), mensagem (texto pt-BR), predim
    (resultado de `predimensionar` ou None)}:
    - bloco `cortina` já editado (`project.cortina_de_fabrica` False): nada muda (não sobrescreve
      dado do usuário);
    - bloco de fábrica: `predimensionar` com o solo, os materiais e os critérios do próprio trecho
      e, se informado, o `comprimento` real do trecho (item 8.22a: s real conferido — D-118);
      se a busca achou D/s/armadura que atendem aos checks resolvíveis (`encontrou`), grava D, Dp,
      s, armadura (n, Ø, espiral), viga e, se a sugestão trouxe tela, a tela da vedação (o resto do
      bloco — tipo, processo, H, vedação, ficha calculada, NA — fica como está). Os checks NÃO
      resolvíveis por D/s/armadura (arqueamento sem vedação com vão admitido 0, classe do concreto,
      ficha/ruptura hidráulica) não impedem a aplicação: vão na mensagem com as sugestões;
    - sem solução até o maior D (ou trecho que o pré-dimensionamento recusa): mantém os padrões e
      avisa."""
    nome = segment.get('name', '')
    c = segment['cortina']
    if not P.cortina_de_fabrica(c):
        return dict(aplicado=False, motivo='editado', predim=None,
                    mensagem=f'{nome}: o bloco da cortina já tinha dados editados — mantido sem '
                             'mudança (o pré-dimensionamento não sobrescreve; D-111).')
    try:
        r = predimensionar(segment, opcoes, comprimento=comprimento)
    except ValueError as exc:
        return dict(aplicado=False, motivo='erro', predim=None,
                    mensagem=f'{nome}: pré-dimensionamento da cortina não calculado ({exc}) — '
                             'mantidos os padrões de fábrica; revise na página Cortina (D-111).')
    if not r.get('encontrou'):
        fal = '; '.join(r['falhas'][:3]) + (' …' if len(r['falhas']) > 3 else '')
        return dict(aplicado=False, motivo='sem_solucao', predim=r,
                    mensagem=f'{nome}: o pré-dimensionamento não achou D, s e armadura que atendam '
                             f'(até D = {_n(max(t["D"] for t in r["tentativas"]))} m) — mantidos os '
                             f'padrões de fábrica, a revisar na página Cortina. A melhor tentativa '
                             f'(D = {_n(r["resumo"]["D"])} m) ainda falha em: {fal}. '
                             + ' '.join(r['sugestoes']) + ' (D-111)')
    s = r['cortina']
    c.update(D=s['D'], D_primaria=s['D_primaria'], s=s['s'])
    c['armadura'].update(n=s['armadura']['n'], diameter=s['armadura']['diameter'],
                         espiral=copy.deepcopy(s['armadura']['espiral']))
    c['viga'] = copy.deepcopy(s['viga'])
    rs = r['resumo']
    tela = rs.get('tela')
    if tela is not None:
        c['vedacao']['barras'] = dict(diameter=tela['diameter'], spacing=tela['spacing'])
    v = c['viga']
    txt = (f"{nome}: pré-dimensionamento da cortina aplicado (item 8.18; bloco ainda de fábrica) — "
           f"D {_n(c['D'])} m, s {_n(c['s'])} m, {rs['armadura']}, espiral {rs['espiral']}, viga "
           f"{_n(v['b'])} × {_n(v['h'])} m")
    if tela is not None:
        txt += f", tela Ø{_phi_txt(tela['diameter'])} c/{_n(tela['spacing'] * 100, 1)}"
    if rs.get('ficha') is not None:
        txt += f"; ficha calculada {_n(rs['ficha'])} m"
    txt += '.'
    if r['falhas']:
        # item 8.36a (D-152): a frase antiga ("ao que D, s e armadura não resolvem") era falsa quando
        # o s resolvia o deslocamento; o que sobra aqui é o que fica FORA do critério da busca
        txt += (' Ainda não atende ao que fica fora do critério da busca de D, s e armadura: '
                + '; '.join(r['falhas'][:3]) + (' …' if len(r['falhas']) > 3 else '') + '. '
                + ' '.join(r['sugestoes']))
    return dict(aplicado=True, motivo='aplicado', predim=r, mensagem=txt.strip() + ' (D-111)')

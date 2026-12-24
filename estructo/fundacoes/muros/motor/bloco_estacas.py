"""Base do muro como bloco corrido sobre duas linhas de estacas (item 6.2b) — cálculo puro.

Unidades: kN, m, kPa (MPa só nos textos); esforços POR METRO de muro (kN/m, kN·m/m); força por
estaca em kN; áreas de aço em m² (por metro na seção transversal; por linha na viga
longitudinal).

Convenções (CLAUDE.md; murocalc/esforcos.py; murocalc/estacas.py): x horizontal para o aterro, y
para cima, origem O na aresta inferior da base do lado externo. Ponta = [0, a]; fuste = [a, xt],
xt = a + t_base; talão = [xt, B] (só L-INT). Reações das estacas (compressão +) como forças
CONCENTRADAS para cima no eixo de cada linha (x_front, x_back), com o valor por metro F = P/s do
binário de `estacas.reacoes_binario` (mesmas combinações e fatores). M > 0 traciona a face
INFERIOR; V > 0 quando as forças para cima dominam o corpo livre (mesma convenção da base direta,
`esforcos.base_caso`).

SEÇÃO TRANSVERSAL — a base é uma viga (faixa de 1 m) apoiada nas duas linhas de estacas, com
balanços além das linhas. Cargas = as da base direta (`esforcos.preparar_base`): peso próprio da
base e do dente, solo sobre o talão (faixas de γ/γsat, D-30), sobrecarga sobre o talão, Ev do
empuxo no fim do talão, solo sobre a ponta (só onde desfavorável, D-53), subpressão (para cima,
fator da água); o momento e a cortante do fuste entram pelo nó fuste-base: as seções são
tomadas de FORA para dentro (ponta: corpo livre [0, x]; talão: corpo livre [x, B]), como os
consoles da base direta (Das, cap. 8; Bowles, cap. 12). Seções avaliadas: grade de 1 cm em cada
console mais as faces do fuste, os eixos e as faces das estacas (o máximo de M fica na face do
fuste ou entre a face e a estaca; Alonso, *Dimensionamento de Fundações Profundas*, cap. de
blocos). A cortante é a maior em módulo entre todas essas seções, dos dois lados de cada estaca
(sem redução na projeção da estaca — a favor da segurança, D-55).

CLASSIFICAÇÃO (NBR 6118:2026, 22.7.1, igual à das sapatas, 22.6.1): bloco rígido se
h ≥ (a_b − a_p)/3. Para o fuste excêntrico do muro em L usa-se o MAIOR balanço c_máx (da face do
fuste à borda): h ≥ 2·c_máx/3 (= (a_b − a_p)/3 do bloco simétrico com esse balanço; hipótese
conservadora — D-55).

BLOCO RÍGIDO (NBR 6118:2026, 22.7.2.1: bielas comprimidas e tirantes concentrados sobre as
estacas; sem ruína por tração diagonal) — modelo de biela e tirante de Blévot/Montoya por metro:
nó superior no centro da metade do fuste voltada para a estaca (x_N = a + t/4 do lado da ponta;
x_N = xt − t/4 do lado do talão, como o a_p/4 de Blévot), braço z = 0,85·d (Montoya, Meseguer &
Morán, *Hormigón Armado*, encepados rígidos; EHE-08, 58.4.1.2.1.1: Td = Nd·(v + 0,25a)/(0,85d)):
  Rst = M_S/z, M_S = momento (tração embaixo) na seção S (x = x_N), corpo livre de fora para
  dentro — para uma só reação R reproduz Td = R·(x_N − x_e)/(0,85d) de Montoya/EHE e o tirante
  de Blévot Nd·(2e − a_p)/(8d) com d → 0,85d;   As = Rst/fyd (NBR 6118:2026, 22.3.1)
  tg θ = z/|x_N − x_e|;   biela junto ao fuste: σ = R/((t/2)·1 m·sen²θ) ≤ fcd1 = 0,85·αv2·fcd
  (nó CCC); biela junto à estaca: σ = P/(A_e·sen²θ) ≤ fcd3 = 0,72·αv2·fcd (nó CCT, com o
  tirante ancorado); αv2 = 1 − fck/250 (NBR 6118:2026, 22.3.2). θ de Blévot (tg θ = d/l) fora
  de 45°–55° gera aviso (faixa ensaiada por Blévot & Frémy, 1967).
A face superior (balanços tracionados em cima) é dimensionada à flexão simples.

BLOCO FLEXÍVEL (NBR 6118:2026, 22.7.2.2: análise mais completa, com a punção; modelos de
cálculo em 22.7.3): flexão e cortante sem armadura transversal (19.4.1) nas faces críticas, como
a base direta (`dimensionamento._console_base`), e punção da estaca no bloco (19.5): contorno C
(face da estaca) τSd = P/(u0·d) ≤ τRd2 = 0,27·αv2·fcd e contorno C' (a 2d da face)
τSd = P/(u1·d) ≤ τRd1 = 0,13·k·(100·ρ·fck)^(1/3), k = 1 + √(20/d) ≤ 2; u1 = círculo de raio
Ø/2 + 2d descontado só o trecho além das faces livres do bloco (x = 0 e x = B; 19.5.2.3). O C'
não se aplica se a estaca está a menos de 2d da face do fuste (carga levada ao fuste por biela
direta, como a carga a ≤ 2d do apoio de 17.4.1.2.1) ou se o contorno não cabe no bloco (corta as
duas faces livres): vale então a cortante de viga (19.4.1) nas faces da estaca, sem a redução
a/(2d) — D-55. Estaca com o eixo sob o fuste transmite a reação direto ao fuste (sem punção).

DIREÇÃO LONGITUDINAL — cada linha de estacas, espaçadas de s, é uma viga contínua (faixa de
largura b = influência da linha: da borda à meia distância entre as linhas) sob a carga
uniforme q = F_d da linha (kN/m), apoiada nas estacas: envoltória da viga contínua de dois vãos
iguais (o pior caso dos coeficientes usuais de vigas contínuas com carga uniforme): M = q·s²/8
(= P·s/8; apoio interno, tração em cima; vale também, a favor da segurança, para a tração
embaixo no vão) e V = 0,625·q·s. Viga-parede se s/h < 3 (contínua, NBR 6118:2026, 22.4.1):
braço z = 0,2·(s + 1,5h) (1 ≤ s/h < 3) ou 0,5·s (s/h < 1) — Leonhardt & Mönnig, *Construções
de Concreto*, vol. 2 (recomendações CEB-FIP para vigas-parede contínuas) — e As = M/(z·fyd), se
maior que a da flexão simples. As,mín = ρmín·b·h (17.3.5.2.1). A rigidez do fuste (que torna o
conjunto muito mais rígido na direção longitudinal) é DESPREZADA (conservador — D-55). Armadura
corrida "C=COR" (item 6.3b, D-57): dimensionada para o As,nec INTEIRO (a distribuição da base
não é mais detalhada nas faces em estacas — D-57 item 3), bitola da base_bottom/base_top;
cortante com ρ1 dessa armadura. Pele: h > 60 cm → 0,10 %·b·h por face (17.3.5.2.3), como
pendência de detalhamento.

HIPÓTESES (docs/DUVIDAS.md D-53, D-55): reação do solo sob o bloco desprezada; H das estacas na
cabeça (y = 0) não entra na flexão do bloco; reação concentrada no eixo da estaca.
"""
import contextvars
import itertools
import math

from estructo.fundacoes.muros.motor import dimensionamento as _D
from estructo.fundacoes.muros.motor import empuxo as _E
from estructo.fundacoes.muros.motor import esforcos as _F
from estructo.fundacoes.muros.motor import estabilidade as _S
from estructo.fundacoes.muros.motor import estacas as _EST
from estructo.fundacoes.muros.motor import secao as _G
from estructo.fundacoes.muros.motor import unidades as _U  # item 8.78b: textos no sistema da tela

COMBINACOES = _F.COMBINACOES
Z_BRACO = .85              # z = 0,85·d (Montoya; EHE-08, 58.4.1.2.1.1)
K_FCD1, K_FCD3 = .85, .72  # NBR 6118:2026, 22.3.2: nós CCC e CCT
K_TRD2 = .27               # NBR 6118:2026, 19.5.3.1: τRd2 = 0,27·αv2·fcd
THETA_BLEVOT = (45., 55.)  # faixa ensaiada por Blévot & Frémy (1967), graus
PASSO_SECOES = .01         # m (grade das seções em cada console)
COEF_M_LONG = 1. / 8.      # viga contínua de dois vãos iguais: M apoio = q·s²/8
COEF_V_LONG = .625         # V = 0,625·q·s (mesma viga)
H_PELE = .60               # NBR 6118:2026, 17.3.5.2.3: pele em vigas com h > 60 cm
RHO_PELE = .001            # 0,10 % Ac,alma por face
_TOL = 1e-9
# item 8.67 (D-199): a base sobre estacas como bloco de coroamento — classificação literal de 22.7.1, rigidez longitudinal
# com bielas no lugar do modelo I, corridas e malha com espaçamento prático. Os testes com oráculos das hipóteses anteriores
# (D-55, D-193) desligam com a fixture `bloco_antes_867` (oráculos intactos)
MODELO_COROAMENTO = True

FONTE_RIGIDEZ = 'NBR 6118:2026, 22.7.1 (bloco rígido: h ≥ (a − ap)/3)'
FONTE_TIRANTE = ('NBR 6118:2026, 22.7.2.1 e 22.3.1; Montoya, Meseguer & Morán, Hormigón Armado '
                 '(encepados rígidos, z = 0,85d); EHE-08, 58.4.1.2.1.1; Blévot & Frémy (1967)')
FONTE_BIELA = ('NBR 6118:2026, 22.3.2 (fcd1 = 0,85·αv2·fcd nos nós CCC; fcd3 = 0,72·αv2·fcd nos '
               'nós CCT); Blévot & Frémy (1967): σ = R/(A·sen²θ)')
FONTE_PUNCAO = ('NBR 6118:2026, 22.7.2.2 (bloco flexível: verificar a punção), 19.5.3.1 (τRd2, '
                'contorno C) e 19.5.3.2 (τRd1, contorno C\'); 19.5.2.3 (borda livre)')
FONTE_LONG = ('Viga contínua sobre as estacas: M = q·s²/8, V = 0,625·q·s (dois vãos iguais); '
              'NBR 6118:2026, 22.4.1 (viga-parede: s/h < 3), 17.2.2, 17.3.5.2.1, 19.4.1; '
              'Leonhardt & Mönnig, vol. 2 (braço z de vigas-parede contínuas); armadura corrida '
              '(C=COR) complementar à distribuição, mesma bitola da base (item 6.3b, D-57)')


def _n(v, casas=2):
    return f'{v:.{casas}f}'.replace('.', ',')


# ============================================================================ núcleo (puro)
def alpha_v2(fck):
    """NBR 6118:2026, 22.3.2 (e 17.4.2.2): αv2 = 1 − fck/250 (fck em MPa)."""
    return 1. - fck / 250.


def classificar_bloco(h, B, a, t):
    """Bloco rígido ou flexível na direção transversal (NBR 6118:2026, 22.7.1: h ≥ (a − a_p)/3). Item 8.71 (D-199 d): a mais
    conservadora de (B − t)/3 e 2·c_máx/3. Como 2·c_máx ≥ a + (B − a − t) = B − t, na prática vale sempre 2·c_máx/3, o bloco
    simétrico pelo maior balanço da D-55; o máx fica explícito para a memória mostrar as duas leituras.
    Devolve {rigido, c_max, h_min, a_equivalente, criterio}."""
    # item 8.67 (D-199, decisão do engenheiro em 2026-11-03: a base sobre estacas é um bloco de coroamento): o critério
    # literal de 22.7.1, a = dimensão do bloco (B) e a_p = a do "pilar" (o fuste, t), no lugar do bloco simétrico
    # equivalente pelo maior balanço da D-55 (que levava a base de 0,60 m com o fuste na borda a "flexível")
    c = max(a, B - a - t, 0.)
    if not MODELO_COROAMENTO:                  # D-55 (antes do 8.67): bloco simétrico pelo maior balanço
        h_min = 2. * c / 3.
        return dict(rigido=h >= h_min - _TOL, c_max=c, h_min=h_min, a_equivalente=2. * c + t,
                    criterio=f'h = {_n(h)} m {"≥" if h >= h_min - _TOL else "<"} (a − ap)/3 = '
                             f'2·c_máx/3 = 2·{_n(c)}/3 = {_n(h_min, 3)} m (c_máx = maior balanço a '
                             'partir da face do fuste)')
    # item 8.71 (D-199 d, DECIDIDO pelo engenheiro em 2026-11-03: "ok" à recomendação): vale a MAIS conservadora das duas
    # leituras — a literal, (B − t)/3, e a do bloco simétrico pelo maior balanço, 2·c_máx/3 (D-55); com o fuste na borda a
    # literal deixava o bloco rígido com metade da altura
    h_lit, h_bal = (B - t) / 3., 2. * c / 3.
    h_min = max(h_lit, h_bal)
    return dict(rigido=h >= h_min - _TOL, c_max=c, h_min=h_min, a_equivalente=max(B, 2. * c + t),
                criterio=f'h = {_n(h)} m {"≥" if h >= h_min - _TOL else "<"} (a − ap)/3 = máx[(B − t)/3 = ({_n(B)} − {_n(t)})/3 '
                         f'= {_n(h_lit, 3)}; 2·c_máx/3 = 2·{_n(c)}/3 = {_n(h_bal, 3)}] = {_n(h_min, 3)} m (D-199 d: a mais '
                         'conservadora, c_máx = maior balanço a partir da face do fuste)')


def rigidez_longitudinal(h, s, D):
    """Item 8.67 (D-199): bloco rígido na direção longitudinal se h >= (a − a_p)/3 (NBR 6118:2026, 22.7.1), com a = s
    (distância entre os eixos das estacas da linha) e a_p = Ø da estaca."""
    h_min = (s - D) / 3.
    return dict(rigido=MODELO_COROAMENTO and h >= h_min - _TOL, h_min=h_min,
                criterio=f'h = {_n(h)} m {"≥" if h >= h_min - _TOL else "<"} (s − Ø)/3 = ({_n(s)} − {_n(D)})/3 = '
                         f'{_n(h_min, 3)} m')


def bielas_longitudinais(P, s, d, t, D, fck, gamma_c):
    """Item 8.67 (D-199): bielas da direção longitudinal do bloco rígido (Blévot; NBR 6118:2026, 22.3.2 e 22.7.2.1). A estaca
    recebe P (kN, ELU) da faixa do fuste de comprimento s centrada nela; cada metade, P/2, desce pela biela a partir do seu
    centro, a s/4 do eixo: l = s/4, z = 0,85·d, tg θ = z/l.
    - junto à estaca (nó CCT): σ = P/(A_e·sen²θ) ≤ fcd3 = 0,72·αv2·fcd;
    - junto ao fuste (nó CCC): σ = (P/2)/((t·s/2)·sen²θ) ≤ fcd1 = 0,85·αv2·fcd;
    h_min: a altura útil d que leva as duas tensões ao limite (para o aviso de aumentar a base)."""
    fcd = fck / gamma_c * 1000.
    av2 = alpha_v2(fck)
    f1, f3 = K_FCD1 * av2 * fcd, K_FCD3 * av2 * fcd
    A_e = math.pi * D * D / 4.
    l = s / 4.

    def tensoes(d_):
        z = Z_BRACO * d_
        tg = z / l
        s2 = tg * tg / (1. + tg * tg)
        return z, tg, s2, max(P, 0.) / (A_e * s2), max(P, 0.) / 2. / (t * s / 2. * s2)
    z, tg, s2, se, sf = tensoes(d)
    ok = se <= f3 + 1e-6 and sf <= f1 + 1e-6
    h_min = None
    if not ok:
        s2_nec = max(max(P, 0.) / (A_e * f3), max(P, 0.) / 2. / (t * s / 2. * f1))
        if s2_nec < 1.:
            h_min = math.sqrt(s2_nec / (1. - s2_nec)) * l / Z_BRACO
    mem = [f"P = {_n(_U.vt(P, 'forca'), _U.ct(2))} {_U.ut('forca')} por estaca (ELU); l = s/4 = {_n(l, 3)} m; z = 0,85·d = {_n(z, 3)} m; tg θ = z/l = {_n(tg, 3)} "
           f"(θ = {_n(math.degrees(math.atan(tg)), 1)}°), sen²θ = {_n(s2, 4)}",
           f"Junto à estaca: σ = P/(A·sen²θ) = {_n(se / 1000, 2)} MPa ≤? fcd3 = 0,72·αv2·fcd = {_n(f3 / 1000, 2)} MPa",
           f"Junto ao fuste: σ = (P/2)/((t·s/2)·sen²θ) = {_n(sf / 1000, 2)} MPa ≤? fcd1 = 0,85·αv2·fcd = {_n(f1 / 1000, 2)} MPa"]
    return dict(ok=ok, l=l, z=z, tan_theta=tg, sen2=s2, sigma_estaca=se, sigma_fuste=sf, fcd1=f1, fcd3=f3, h_min=h_min,
                memoria=mem)


def biela_tirante(M_S, R, P, l, d, t, D, fck, fyk, gamma_c, gamma_s):
    """Biela e tirante de um lado do bloco rígido, por metro (cabeçalho; Montoya/EHE-08; Blévot;
    NBR 6118:2026, 22.3).
    M_S: momento de cálculo na seção do nó (kN·m/m, tração embaixo); R: reação de cálculo da linha
    (kN/m); P: força de cálculo por estaca (kN); l: distância horizontal nó–eixo da estaca (m);
    d: altura útil (m); t: espessura do fuste (m); D: Ø da estaca (m).
    Devolve {z, Rst (kN/m), As (m²/m), l, tan_theta, theta, theta_blevot, sen2, sigma_fuste,
    sigma_estaca (kPa), fcd1, fcd3 (kPa), alpha_v2}."""
    z = Z_BRACO * d
    fcd = fck / gamma_c * 1000.
    fyd = fyk / gamma_s * 1000.
    av2 = alpha_v2(fck)
    Rst = max(M_S, 0.) / z
    if l > _TOL:
        tg = z / l
        sen2 = tg * tg / (1. + tg * tg)
        theta, theta_b = math.degrees(math.atan(tg)), math.degrees(math.atan(d / l))
    else:                                 # estaca sob o nó: compressão direta
        tg, sen2, theta, theta_b = math.inf, 1., 90., 90.
    A_e = math.pi * D * D / 4.
    return dict(z=z, Rst=Rst, As=Rst / fyd, l=l, tan_theta=tg, theta=theta, theta_blevot=theta_b,
                sen2=sen2, sigma_fuste=max(R, 0.) / (t / 2. * sen2),
                sigma_estaca=max(P, 0.) / (A_e * sen2), A_estaca=A_e,
                fcd1=K_FCD1 * av2 * fcd, fcd3=K_FCD3 * av2 * fcd, alpha_v2=av2, fyd=fyd)


def comprimento_arco(r, x_min, x_max):
    """Comprimento do círculo de raio r (centro no eixo da estaca) entre as retas x = x_min < 0 e
    x = x_max > 0 (faces livres do bloco): cada face a distância c < r corta o arco de ângulo
    2·acos(c/r) (geometria do círculo), que é descontado — o contorno C' sem o trecho além da
    borda livre (NBR 6118:2026, 19.5.2.3; a favor da segurança, sem os segmentos até a borda)."""
    u = 2. * math.pi * r
    for c in (-x_min, x_max):
        if c < r:
            u -= 2. * r * math.acos(max(c, 0.) / r)
    return max(u, 0.)


def puncao_estaca(P, D, d, x_borda0, x_borda1, a_v, rho_x, rho_y, fck, gamma_c):
    """Punção da estaca no bloco flexível (NBR 6118:2026, 22.7.2.2 e 19.5), P em kN (cálculo).
    x_borda0 < 0 < x_borda1: bordas LIVRES do bloco (faces x = 0 e x = B) relativas ao eixo da
    estaca (m); a_v: distância livre da face da estaca à face do fuste (m).
    C: u0 = π·Ø, τSd = P/(u0·d) ≤ τRd2 = 0,27·αv2·fcd (19.5.3.1).
    C' (raio Ø/2 + 2d): u1 = parte do círculo dentro do bloco, descontado só o trecho além das
    bordas livres (19.5.2.3); τSd = P/(u1·d) ≤ τRd1 = 0,13·k·(100ρfck)^(1/3), k = 1 + √(20/d)
    ≤ 2 (d em cm; limite adotado a favor da segurança — D-55), ρ = √(ρx·ρy) (19.5.3.2).
    O C' NÃO se aplica (D-55) se a estaca está a menos de 2d da face do fuste (a carga vai ao
    fuste por biela direta, como a carga a ≤ 2d do apoio da NBR 6118:2026, 17.4.1.2.1) ou se o
    contorno não cabe no bloco (corta as duas faces livres); nesse caso vale a cortante de viga
    junto à estaca. Tensões em kPa. Devolve {u0, tau_C, tau_Rd2, raio_C1, aplica_C1, motivo_C1,
    u1, tau_C1, tau_Rd1, k_tamanho, rho, c0, c1, a_v}."""
    fcd = fck / gamma_c * 1000.
    u0 = math.pi * D
    r = D / 2. + 2. * d
    c0, c1 = -x_borda0 - D / 2., x_borda1 - D / 2.
    rho = math.sqrt(max(rho_x, 0.) * max(rho_y, 0.))
    k = min(1. + math.sqrt(20. / (d * 100.)), 2.)
    trd1 = .13 * k * (100. * rho * fck) ** (1. / 3.) * 1000.
    motivo = None
    if a_v < 2. * d - _TOL:
        motivo = (f'estaca a {_n(a_v, 3)} m da face do fuste, menos que 2d = {_n(2. * d, 3)} m '
                  '(carga levada ao fuste por biela direta)')
    elif c0 < 2. * d - _TOL and c1 < 2. * d - _TOL:
        motivo = (f'contorno a 2d não cabe no bloco: faces livres a {_n(c0, 3)} e {_n(c1, 3)} m '
                  f'da face da estaca, menos que 2d = {_n(2. * d, 3)} m')
    u1 = comprimento_arco(r, x_borda0, x_borda1) if motivo is None else None
    if u1 is not None and u1 <= _TOL:
        motivo, u1 = 'contorno a 2d fora do bloco', None
    return dict(u0=u0, tau_C=P / (u0 * d), tau_Rd2=K_TRD2 * alpha_v2(fck) * fcd, raio_C1=r,
                aplica_C1=motivo is None, motivo_C1=motivo, u1=u1,
                tau_C1=None if u1 is None else P / (u1 * d), tau_Rd1=trd1, k_tamanho=k,
                rho=rho, c0=c0, c1=c1, a_v=a_v)


def afastamento_corridas(cs, fe, phi_c, phi_t, fyk):
    """Distância (m) do eixo da corrida "C=COR" à borda da faixa (item 6.3b, D-57): por dentro do
    estribo (c + Øe + Øc/2) e fora da DOBRA do U/da malha transversal de maior Ø `phi_t` (m): o
    eixo da corrida fica depois do início do trecho reto horizontal, x = c + Øe + Øt/2 + r com
    r = D/2 + Øt/2 o raio do eixo (pino D da Tab. 9.1 do aço fyk; 8Ø se fora da tabela) — assim
    a corrida (encostada à armadura transversal) não entra na curva."""
    from estructo.fundacoes.muros.motor import ancoragem as _A
    D = _A.pino_dobramento(phi_t * 1000., fyk)
    D = 8. * phi_t if D is None else D
    return max(cs + fe + phi_c / 2., cs + fe + phi_t / 2. + D / 2. + phi_t / 2.)


ESP_MIN_PRATICO = .10      # m: espaçamento mínimo prático entre barras de corrida, tirante e malha (item 8.67, D-199)


def _bitola_corrida(phi0, q, s, b, B, linha, hb, m, fe, ft, fck, fyk, gc, gs):
    """Item 8.67 (D-199): a menor bitola (de `project.BITOLAS`, a partir da da base) cujas corridas — n = ⌈As,nec/As1⌉ — cabem
    na faixa da linha com espaçamento >= ESP_MIN_PRATICO; nenhuma cabendo, a maior (o aviso sai do espaçamento)."""
    from estructo.fundacoes.muros.motor.trecho import BITOLAS
    if not MODELO_COROAMENTO:
        return phi0
    cands = [x for x in BITOLAS if x >= phi0 - 1e-9 and x <= 25. + 1e-9]
    for phi in cands:
        d_ = hb - m['cover_soil'] - fe - ft - phi / 2000.
        vl = viga_longitudinal(q, s, b, hb, d_, fck, fyk, gc, gs)
        if vl['As_calc'] is None:
            continue
        x0, x1 = faixa_corridas(linha, b, B, afastamento_corridas(m['cover_soil'], fe, phi / 1000., ft, fyk))
        n = max(1, int(math.ceil(vl['As_nec'] / (math.pi * (phi / 1000.) ** 2 / 4.) - 1e-9)))
        if n == 1 or (x1 - x0) / (n - 1) >= ESP_MIN_PRATICO - 1e-9:
            return phi
    return cands[-1] if cands else phi0


# Estructo (24/12/2026, decisão do Eng. Rodrigo: «enxugar as corridas»): dentro de `corridas_enxutas(bitolas)` a corrida é a
# de menor aço que atende, em vez do Ø da base no espaçamento da distribuição (item 6.3b). Fora dele, a regra do MuroCalc.
_ENXUTAS = contextvars.ContextVar('estructo_corridas_enxutas', default=None)
PHI_MIN_CORRIDA = 8.          # mm
S_MAX_CORRIDA = .20           # m
FOLGA_MASSA_CORRIDA = .05     # até 5 % a mais que o menor aço, a de maior espaçamento (menos barras)


class corridas_enxutas:
    """`with corridas_enxutas(bitolas):` as corridas da viga longitudinal com o menor aço, nas Ø da lista."""
    def __init__(self, bitolas):
        self.bitolas = tuple(sorted(float(b) for b in bitolas))

    def __enter__(self):
        self._tok = _ENXUTAS.set(self.bitolas)
        return self

    def __exit__(self, *exc):
        _ENXUTAS.reset(self._tok)
        return False


def _corrida_enxuta(bitolas, phi0, q, s, b, B, linha, hb, m, fe, ft, D, s_dist, fck, fyk, gc, gs):
    """(Ø, n, passo) da corrida de menor aço da faixa: passo em cm inteiro, de ESP_MIN_PRATICO a 20 cm, As ≥ As,nec e, no
    bloco flexível na direção longitudinal, VRd1 (ρ1 da corrida) ≥ V. Quando nenhuma dá o VRd1, vale a corrida do MuroCalc
    (Ø `phi0` com `s_dist`) se ela der; senão o cortante fica com os estribos e a corrida só com o As,nec. None: nenhuma."""
    rigido = rigidez_longitudinal(hb, s, D)['rigido']

    def opcao(phi, passo_max):
        d = hb - m['cover_soil'] - fe - ft - phi / 2000.
        vl = viga_longitudinal(q, s, b, hb, d, fck, fyk, gc, gs)
        x0, x1 = faixa_corridas(linha, b, B, afastamento_corridas(m['cover_soil'], fe, phi / 1000., ft, fyk))
        if vl['As_calc'] is None or x1 <= x0:
            return None
        a1 = math.pi * (phi / 1000.) ** 2 / 4.
        n = max(2, int(math.ceil(vl['As_nec'] / a1 - 1e-9)), int(math.ceil((x1 - x0) / passo_max - 1e-9)) + 1)
        passo = math.floor((x1 - x0) / (n - 1) * 100. + 1e-6) / 100.
        if passo < ESP_MIN_PRATICO - 1e-9:
            return None
        n = int(math.floor((x1 - x0) / passo + 1e-9)) + 1
        V = cortante_calculo(vl['V'], q, D, d)[0]
        ok = rigido or V <= _D.vrd1_laje(d, n * a1, fck, gc, bw=b)['VRd1'] + 1e-9
        return dict(phi=phi, n=n, passo=passo, area=n * a1, ok=ok)

    ops = [o for o in (opcao(phi, S_MAX_CORRIDA) for phi in bitolas if PHI_MIN_CORRIDA - 1e-9 <= phi <= 25. + 1e-9) if o]
    bons = [o for o in ops if o['ok']]
    if not bons:
        antiga = opcao(phi0, s_dist)
        bons = [antiga] if antiga and antiga['ok'] else ops
    if not bons:
        return None
    menor = min(o['area'] for o in bons)
    o = max((o for o in bons if o['area'] <= menor * (1. + FOLGA_MASSA_CORRIDA)), key=lambda o: (o['passo'], -o['area']))
    return o['phi'], o['n'], o['passo']


def faixa_corridas(linha, b, B, a):
    """Extremos x (m) dos eixos das corridas "C=COR" na faixa de influência da linha: a da frente
    vai de 0 a b e a do tardoz de B − b a B; cada borda recua `a` (`afastamento_corridas`)."""
    ini = 0. if linha == 'frente' else B - b
    return ini + a, ini + b - a


def estribos_modelo_I(VSd, bw, d, fck, fyk, gamma_c, gamma_s):
    """Item 8.59 (D-193): estribos verticais pelo modelo I da NBR 6118:2026, 17.4.2.2 (flexão simples, σcp = 0):
        VRd2 = 0,27·αv2·fcd·bw·d, αv2 = 1 − fck/250;
        Vc = Vc0 = 0,6·fctd·bw·d;  Vsw = VSd − Vc;  Asw/s = Vsw/(0,9·d·fywd), fywd = fyk/γs ≤ 435 MPa;
        mínimo Asw/s ≥ 0,2·fct,m/fywk·bw (17.4.1.1.1).
    kN, m, MPa. Devolve {VRd2, Vc, Asw_s (m²/m), Asw_s_min, resolve (VSd ≤ VRd2), texto}."""
    fcd = fck / gamma_c * 1000.
    av2 = 1. - fck / 250.
    VRd2 = .27 * av2 * fcd * bw * d
    Vc = .6 * _D.fctd(min(fck, 60.), gamma_c) * 1000. * bw * d
    fywd = min(fyk / gamma_s, 435.) * 1000.
    Asw = max(VSd - Vc, 0.) / (.9 * d * fywd)
    Asw_min = .2 * _D.fctm(fck) / fyk * bw
    nec = max(Asw, Asw_min)
    resolve = VSd <= VRd2 + 1e-9
    texto = (f"Com estribos (modelo I, NBR 6118:2026, 17.4.2.2): VSd = {_n(_U.vt(VSd, 'forca'), _U.ct(2))} ≤ VRd2 = {_n(_U.vt(VRd2, 'forca'), _U.ct(2))} {_U.ut('forca')}; Vc = {_n(_U.vt(Vc, 'forca'), _U.ct(2))} {_U.ut('forca')}; "
             f"Asw/s ≥ {_D._cm2(nec)} cm²/m na faixa de {_n(bw)} m (cálculo {_D._cm2(Asw)}, mínimo {_D._cm2(Asw_min)}). "
             "" if resolve else
             f"Nem com estribos: VSd = {_n(_U.vt(VSd, 'forca'), _U.ct(2))} > VRd2 = {_n(_U.vt(VRd2, 'forca'), _U.ct(2))} {_U.ut('forca')} (biela, 17.4.2.2): aumentar h ou a largura.")
    return dict(VRd2=VRd2, Vc=Vc, Asw_s=Asw, Asw_s_min=Asw_min, resolve=resolve, texto=texto)


# ---------------------------------------------------------------- estribos do bloco (item 8.60, D-193)
RAMOS_MAX = 16


def estribo_bloco(r):
    """Estribo adotado no bloco: `reinforcement['bloco_estribo']` {diameter (mm), spacing (m), ramos}; sem ele, o de antes do
    8.60 (D-57): Ø e espaçamento da distribuição, 2 ramos."""
    e = r.get('bloco_estribo')
    if e:
        return dict(diameter=float(e['diameter']), spacing=float(e['spacing']), ramos=int(e.get('ramos', 2)))
    return dict(diameter=float(r['distribution']['diameter']), spacing=float(r['distribution']['spacing']), ramos=2)


def estribo_cabe(B, hb, cs, phi_mm, ramos, fyk):
    """O estribo fechado (externo) e os internos cabem no bloco com o pino da Tab. 9.2 e os ganchos a 90° de 9.4.6.1, como
    desenha `detalhamento._estribo_fechado`: largura ≥ 4·r, altura − perna ≥ 2·r e, nos internos, distância entre ramos ≥ 4·r
    (r = raio do eixo). Mesma regra no cálculo, no automático e no desenho (revisão do 8.60)."""
    from estructo.fundacoes.muros.motor import ancoragem as A_
    phi = phi_mm / 1000.
    D_ = A_.pino_estribo(phi_mm, fyk)
    if D_ is None:
        D_ = A_.pino_dobramento(phi_mm, fyk) or 8. * phi
    rr = D_ / 2. + phi / 2.
    leg = A_.perna_gancho_estribo(phi_mm, '90')
    x0, x1 = cs + phi / 2., B - cs - phi / 2.
    y0, y1 = cs + phi / 2., hb - cs - phi / 2.
    if x1 - x0 < 4. * rr or y1 - y0 - leg < 2. * rr:
        return False
    return ramos == 2 or (x1 - x0) / (ramos - 1) >= 4. * rr


def pernas_estribo(B, cs, phi, ramos):
    """Posições x (m) dos ramos verticais, igualmente espaçados de cobrimento a cobrimento na largura B do bloco (o estribo
    externo leva os dois das pontas; os internos, os pares do meio)."""
    x0, x1 = cs + phi / 2., B - cs - phi / 2.
    return [x0 + k * (x1 - x0) / (ramos - 1) for k in range(ramos)]


def verificar_estribos(VSd, bw, d, fck, fyk, gamma_c, gamma_s, phi_mm, s, n_ramos_faixa, st):
    """Cortante com estribos verticais, NBR 6118:2026, modelo I (17.4.2.2), flexão simples:
        VRd2 = 0,27·αv2·fcd·bw·d, αv2 = 1 − fck/250;
        VRd3 = Vc + Vsw, Vc = Vc0 = 0,6·fctd·bw·d, Vsw = (Asw/s)·0,9·d·fywd, fywd = fyk/γs ≤ 435 MPa;
        Asw/s ≥ 0,2·fct,m/fywk·bw (17.4.1.1.1);
        s ≤ 0,6d ≤ 30 cm se VSd ≤ 0,67·VRd2, senão 0,3d ≤ 20 cm (18.3.3.2);
        st (entre ramos) ≤ d ≤ 80 cm se VSd ≤ 0,20·VRd2, senão 0,6d ≤ 35 cm (18.3.3.2).
    Asw = n_ramos_faixa·π·Ø²/4 (ramos dentro da faixa bw da linha). kN, m, MPa. Devolve os valores e `ok`."""
    fcd = fck / gamma_c * 1000.
    VRd2 = .27 * (1. - fck / 250.) * fcd * bw * d
    Vc = .6 * _D.fctd(min(fck, 60.), gamma_c) * 1000. * bw * d
    fywd = min(fyk / gamma_s, 435.) * 1000.
    A1 = math.pi * (phi_mm / 1000.) ** 2 / 4.
    Asw_s = n_ramos_faixa * A1 / s
    Asw_calc = max(VSd - Vc, 0.) / (.9 * d * fywd)
    Asw_min = .2 * _D.fctm(fck) / fyk * bw
    VRd3 = Vc + Asw_s * .9 * d * fywd
    s_max = min(.6 * d, .30) if VSd <= .67 * VRd2 else min(.3 * d, .20)
    st_max = min(d, .80) if VSd <= .20 * VRd2 else min(.6 * d, .35)
    falhas = []
    if VSd > VRd2 + 1e-9:
        falhas.append(f"VSd = {_n(_U.vt(VSd, 'forca'), _U.ct(2))} > VRd2 = {_n(_U.vt(VRd2, 'forca'), _U.ct(2))} {_U.ut('forca')} (biela): aumentar h ou a largura")
    if VSd > VRd3 + 1e-9:
        falhas.append(f"VSd = {_n(_U.vt(VSd, 'forca'), _U.ct(2))} > VRd3 = {_n(_U.vt(VRd3, 'forca'), _U.ct(2))} {_U.ut('forca')}")
    if Asw_s < Asw_min - 1e-12:
        falhas.append(f"Asw/s = {_D._cm2(Asw_s)} < mínimo {_D._cm2(Asw_min)} cm²/m")
    if s > s_max + 1e-9:
        falhas.append(f"s = {_n(s * 100, 1)} > s,máx = {_n(s_max * 100, 1)} cm")
    if st > st_max + 1e-9:
        falhas.append(f"distância entre ramos {_n(st * 100, 1)} > {_n(st_max * 100, 1)} cm")
    nec = max(Asw_calc, Asw_min)
    memoria = [f"Com estribos (modelo I, NBR 6118:2026, 17.4.2.2): {n_ramos_faixa} ramos Ø{_n(phi_mm, 1)} c/ {_n(s * 100, 1)} cm na faixa de "
               f"{_n(bw)} m: Asw/s = {_D._cm2(Asw_s)} cm²/m (necessário {_D._cm2(nec)}: cálculo {_D._cm2(Asw_calc)}, mínimo {_D._cm2(Asw_min)})",
               f"VRd2 = 0,27·αv2·fcd·bw·d = {_n(_U.vt(VRd2, 'forca'), _U.ct(2))} {_U.ut('forca')}; Vc = 0,6·fctd·bw·d = {_n(_U.vt(Vc, 'forca'), _U.ct(2))} {_U.ut('forca')}; VRd3 = Vc + (Asw/s)·0,9·d·fywd = {_n(_U.vt(VRd3, 'forca'), _U.ct(2))} {_U.ut('forca')}",
               f"s,máx = {_n(s_max * 100, 1)} cm e distância entre ramos ≤ {_n(st_max * 100, 1)} cm (18.3.3.2); adotados {_n(s * 100, 1)} e "
               f"{_n(st * 100, 1)} cm"]
    return dict(VRd2=VRd2, Vc=Vc, VRd3=VRd3, Asw_s=Asw_s, Asw_s_nec=nec, Asw_s_min=Asw_min, s_max=s_max, st_max=st_max,
                ok=not falhas, falhas=falhas, memoria=memoria)


def altura_sem_estribos(VSd, bw, h, d, As, fck, gamma_c, passo=.01, a_mais=2.):
    """Item 8.59: menor h (a cada 1 cm, até h + a_mais) com VRd1 ≥ VSd, mantidos as corridas e o cobrimento até o eixo delas
    (d = h − (h0 − d0)); VSd mantido (estimativa). None se não alcança."""
    folga = h - d
    n = int(round(a_mais / passo))
    for k in range(n + 1):
        hh = h + k * passo
        if _D.vrd1_laje(hh - folga, max(As, 1e-12), fck, gamma_c, bw=bw)['VRd1'] >= VSd - 1e-9:
            return round(hh, 4)
    return None


# pedido de 05/11/2026 (D-218): cortante da viga longitudinal pelo apoio direto da NBR 6118:2026, 17.4.1.2.1 — a parcela da
# carga distribuída é tomada constante entre a estaca e a seção a d/2 da face dela (VRd1, VRd3 e Asw); a biela (VRd2) com o
# cortante na face. False = o cortante no eixo da estaca em tudo (o de antes; fixture `cortante_eixo_antes_218` dos testes)
CORTANTE_D2 = True


def cortante_calculo(V_eixo, q, D, d):
    """(V_calc, V_face) da viga longitudinal sobre a linha de estacas, apoio direto (NBR 6118:2026, 17.4.1.2.1 a):
    V_face = V_eixo − q·D/2 (face da estaca) e V_calc = V_eixo − q·(D/2 + d/2) (seção a d/2 da face), nunca negativos.
    Com CORTANTE_D2 = False, os dois são V_eixo (o de antes)."""
    if not CORTANTE_D2:
        return V_eixo, V_eixo
    return max(V_eixo - q * (D / 2. + d / 2.), 0.), max(V_eixo - q * D / 2., 0.)


def viga_longitudinal(q, s, b, h, d, fck, fyk, gamma_c, gamma_s):
    """Viga longitudinal sobre uma linha de estacas (cabeçalho): q (kN/m, cálculo), s (m), faixa
    b × h (m), d (m). M = q·s²/8, V = 0,625·q·s; viga-parede se s/h < 3 (22.4.1).
    Devolve {M, V, P, flexao, As_flexao, viga_parede, l_h, z_vp, As_vp, As_calc, As_min, As_nec}
    (áreas em m² na faixa)."""
    M, V = COEF_M_LONG * q * s * s, COEF_V_LONG * q * s
    fl = _D.flexao_simples(M, b, d, fck, fyk, gamma_c, gamma_s)
    fyd = fyk / gamma_s * 1000.
    lh = s / h
    vp = lh < 3.
    z_vp = As_vp = None
    if vp:
        z_vp = .2 * (s + 1.5 * h) if lh >= 1. else .5 * s
        As_vp = M / (z_vp * fyd)
    As_fl = fl['As']
    if As_fl is None:
        As_calc = None
    else:
        As_calc = max(As_fl, As_vp or 0.)
    As_min = _D.rho_min(fck, fyk, gamma_c, gamma_s) * b * h
    return dict(M=M, V=V, P=q * s, flexao=fl, As_flexao=As_fl, viga_parede=vp, l_h=lh, z_vp=z_vp,
                As_vp=As_vp, As_calc=As_calc, As_min=As_min,
                As_nec=None if As_calc is None else max(As_calc, As_min))


# ============================================================================ cargas da base
def _clip_x(pts, x_lim, lado):
    """Parte do polígono com x ≤ x_lim (lado 'esq') ou x ≥ x_lim ('dir') — Sutherland–Hodgman
    (estabilidade._recortar)."""
    if not pts:
        return []

    def corte(p, q_):
        t = (x_lim - p[0]) / (q_[0] - p[0])
        return (x_lim, p[1] + t * (q_[1] - p[1]))
    dentro = (lambda p: p[0] <= x_lim) if lado == 'esq' else (lambda p: p[0] >= x_lim)
    out = _S._recortar([(float(x), float(y)) for x, y in pts], dentro, corte)
    if len(out) < 3 or _G.area_assinada(out) <= 1e-12:
        return []
    return out


def pecas_base(segment, dados):
    """Cargas sobre a base por grupo de ações (características), na forma que permite cortar o
    corpo livre em qualquer x: {'tipo': 'faixa' (w kN/m², x0, x1) | 'poligono' (pts, γ) |
    'ponto' (F, x) | 'linear' (u0, u1 em x = 0 e B, PARA CIMA), 'grupo', 'nome'}. Mesmas cargas
    dos consoles de `esforcos.preparar_base` (mais o solo sobre a ponta, D-53); F > 0 para baixo."""
    sec, so, tip = segment['section'], segment['soil'], segment['typology']
    B, a, tb, hb = sec['B'], sec['a'], sec['t_base'], sec['base_height']
    gc = segment['materials']['concrete_weight']
    emp, emp0 = dados['empuxo'], dados['empuxo_sem_sobrecarga']
    out = [dict(tipo='faixa', w=gc * hb, x0=0., x1=B, grupo=_F.G_CONCRETO,
                nome='Peso próprio da base')]
    key = sec.get('key') or {}
    if key.get('enabled'):
        out.append(dict(tipo='faixa', w=gc * key['height'], x0=key['position'],
                        x1=key['position'] + key['width'], grupo=_F.G_CONCRETO,
                        nome='Peso próprio do dente'))
    xt = a + tb
    if tip == 'L-INT':
        na, _ = _E.na_de_calculo(segment)
        talao = _G.poligonos_solo(sec, tip, so).get('solo_talao')
        if talao is not None:
            for y0, y1, gam, rot, _sat in _S._faixas_solo(so, na):
                pts = _S.recortar_faixa(talao['pontos'], y0, y1)
                pts = _clip_x(pts, xt, 'dir') if pts else []
                if pts:
                    out.append(dict(tipo='poligono', pts=pts, gamma=gam, grupo=_F.G_SOLO,
                                    nome='Solo sobre o talão' + (f' ({rot.strip()})'
                                                                 if rot.strip() else '')))
        q = so.get('q') or 0.
        xq = max(_E._x_face(sec, max(so['h_soil'], hb)), xt)
        if q > 0 and B - xq > 1e-12:
            out.append(dict(tipo='faixa', w=q, x0=xq, x1=B, grupo=_F.G_Q_VERTICAL,
                            nome='Sobrecarga sobre o talão'))
        ag = emp['agua']
        for g, V, x, nome in ((_F.G_EMPUXO, emp0['Ev'], emp0['x_ap'], 'Ev do empuxo do solo'),
                              (_F.G_Q_EMPUXO, emp['Ev'] - emp0['Ev'], emp['x_ap'],
                               'Ev do empuxo da sobrecarga'),
                              (_F.G_AGUA, ag['Uv'], ag['x_ap'], 'Uv da água')):
            if abs(V) > 1e-12 and x >= xt - 1e-9:
                out.append(dict(tipo='ponto', F=V, x=x, grupo=g, nome=nome))
    ponta = _G.poligonos_solo(sec, tip, so).get('solo_ponta')
    if ponta is not None:
        out.append(dict(tipo='poligono', pts=ponta['pontos'], gamma=so['gamma'],
                        grupo=_EST.G_SOLO_PONTA, nome='Solo sobre a ponta'))
    sp = dados['subpressao']
    if sp['U'] > 1e-12:
        out.append(dict(tipo='linear', u0=_S._u_em(sp, 0.), u1=_S._u_em(sp, B), B=B,
                        grupo=_F.G_AGUA, nome='Subpressão'))
    return out


def _resultante(p, xs, lado):
    """(F, x̄) da parte da peça dentro do corpo livre [0, xs] ('esq') ou [xs, B] ('dir'); F > 0
    para baixo (subpressão: negativa)."""
    t = p['tipo']
    if t == 'faixa':
        x0, x1 = (p['x0'], min(p['x1'], xs)) if lado == 'esq' else (max(p['x0'], xs), p['x1'])
        L = x1 - x0
        return (p['w'] * L, (x0 + x1) / 2.) if L > 1e-12 else (0., xs)
    if t == 'poligono':
        pts = _clip_x(p['pts'], xs, lado)
        if not pts:
            return 0., xs
        w = _S.peso_poligono(pts, p['gamma'])
        return w['V'], w['x']
    if t == 'ponto':
        dentro = p['x'] < xs - 1e-12 if lado == 'esq' else p['x'] > xs + 1e-12
        return (p['F'], p['x']) if dentro else (0., xs)
    # 'linear' (subpressão, para cima): u(x) = u0 + (u1 − u0)·x/B; Simpson (exato para linear)
    x0, x1 = (0., xs) if lado == 'esq' else (xs, p['B'])
    L = x1 - x0
    if L <= 1e-12:
        return 0., xs

    def u(x):
        return p['u0'] + (p['u1'] - p['u0']) * x / p['B']
    xm = (x0 + x1) / 2.
    F = L / 6. * (u(x0) + 4. * u(xm) + u(x1))
    Fx = L / 6. * (u(x0) * x0 + 4. * u(xm) * xm + u(x1) * x1)
    return -F, (Fx / F if F > 1e-12 else xm)


def contribuicoes_secao(pecas, xs, lado):
    """{grupo: (M, V)} das cargas (características, fator 1) no corpo livre da seção xs:
    M = −Σ F·braço, V = −Σ F (F > 0 para baixo; braço = |x̄ − xs|) — convenção de
    `esforcos.base_caso` (M > 0 traciona a face inferior)."""
    out = {}
    for p in pecas:
        F, xc = _resultante(p, xs, lado)
        if abs(F) <= 1e-15:
            continue
        m, v = out.get(p['grupo'], (0., 0.))
        out[p['grupo']] = (m - F * abs(xc - xs), v - F)
    return out


def esforco_secao(pecas, reacoes, fatores, xs, lado):
    """(M, V) de cálculo na seção xs, corpo livre 'esq' ([0, xs]) ou 'dir' ([xs, B]).
    reacoes: [(F (kN/m, para cima +), x)]; fatores: {grupo: γ} (ausente = 0).
    M = Σ R·braço − Σ γ·F·braço;  V = Σ R − Σ γ·F (estática do corpo livre; Beer & Johnston)."""
    M = V = 0.
    for g, (m, v) in contribuicoes_secao(pecas, xs, lado).items():
        M += fatores.get(g, 0.) * m
        V += fatores.get(g, 0.) * v
    for F, x in reacoes:
        if (lado == 'esq' and x < xs - 1e-12) or (lado == 'dir' and x > xs + 1e-12):
            M += F * abs(xs - x)
            V += F
    return M, V


# ============================================================================ trecho
def _secoes_console(x0, x1, extras):
    n = max(2, int(math.ceil((x1 - x0) / PASSO_SECOES - 1e-9)) + 1)
    xs = {round(x0 + (x1 - x0) * i / (n - 1), 10) for i in range(n)}
    xs.update(round(x, 10) for x in extras if x0 - 1e-12 <= x <= x1 + 1e-12)
    return sorted(xs)


def _pecas_cunha(segment, pecas):
    """Item 8.72 (D-204, hipótese a confirmar): as peças da variante da cunha — o solo do talão
    recortado pela cunha (`estacas.recorte_cunha`) e sem a sobrecarga do talão; as demais iguais."""
    recortar = _EST.recorte_cunha(segment)[0]
    out = []
    for p in pecas:
        if p['grupo'] == _F.G_Q_VERTICAL:
            continue
        if p['grupo'] == _F.G_SOLO and p['tipo'] == 'poligono':
            pts = recortar(p['pts'])
            if pts:
                out.append(dict(p, pts=pts, nome=p['nome'] + ' — cunha'))
            continue
        out.append(p)
    return out


def _casos(acoes, est, criteria, comb, variante=_EST.VARIANTE_BLOCO):
    """Casos da combinação: produto dos fatores possíveis dos grupos presentes (como
    `estacas.casos_binario`, para as 4 combinações de `esforcos`). Cada caso leva a `variante`."""
    fp = _F.fatores_possiveis(criteria, comb)
    gs = _EST._presentes(acoes)
    out = []
    for fs, topo in itertools.product(itertools.product(*(fp[_EST._NATUREZA[g]] for g in gs)),
                                      _F.topo_resultantes(acoes.get('topo'), fp)):          # D-2721
        fat = dict(zip(gs, fs))
        N, M, H = _F.resultantes_caso(acoes['grupos'], acoes['U'], acoes['M_U'], fat)
        N, M = N + topo[0], M + topo[1]
        r = _EST.reacoes_binario(N, M, est['x_front'], est['x_back'], est['s_front'],
                                 est['s_back'], H=H)
        out.append(dict(fatores=fat, N=N, M_O=M, H=H, F_front=r['F_front'],
                        F_back=r['F_back'], P_front=r['P_front'], P_back=r['P_back'],
                        variante=variante))
    return out


def esforcos_bloco(segment, subpressao='linear'):
    """Esforços da base como bloco sobre as duas linhas de estacas, nas 4 combinações de
    `esforcos` (ELU, RARA, FREQUENTE, QUASE_PERMANENTE).

    Devolve {estacas (geometria de `estacas.dados_estacas`), classificacao
    (`classificar_bloco`), dados (`esforcos.preparar_base`), pecas, consoles {ponta, talao?:
    {x0, x1, face, lado, secoes, linhas (eixos de estacas no console), x_no}}, combinacoes
    {nome: {casos, ponta, talao}} (envoltórias {M_max, caso_M_max, x_M_max, M_min, caso_M_min,
    x_M_min, V, caso_V, x_V} no formato de `esforcos.esforcos_base`), no (ELU: M_S por console),
    linhas {frente, tardoz: {x, s, F_max, F_min, P_max, P_min (ELU), console}}, secoes_criticas
    (ELU), hipoteses}."""
    est = _EST.dados_estacas(segment)
    acoes = _EST.acoes_trecho(segment, subpressao)
    dados = acoes['dados']
    sec = segment['section']
    B, a, tb, hb = sec['B'], sec['a'], sec['t_base'], sec['base_height']
    xt = a + tb
    D = est['diametro']
    pecas = pecas_base(segment, dados)
    # item 8.72 (D-204, hipótese a confirmar): a envoltória do bloco também com a variante da
    # cunha do talão sem q (a mesma das estacas, D-203)
    cunha = _EST.cunha_talao(segment) if _EST.ENVOLTORIA_CUNHA else None
    acoes_c = None if cunha is None else _EST._acoes_cunha(acoes, cunha)
    pecas_c = None if cunha is None else _pecas_cunha(segment, pecas)
    cls = classificar_bloco(hb, B, a, tb)
    eixos = dict(frente=est['x_front'], tardoz=est['x_back'])
    espac = dict(frente=est['s_front'], tardoz=est['s_back'])

    def console_da(x):
        if x < a - _TOL:
            return 'ponta'
        if x > xt + _TOL and segment['typology'] == 'L-INT':
            return 'talao'
        return None                                   # sob o fuste
    consoles = {}
    defs = []
    if a > 1e-9:
        defs.append(('ponta', 0., a, a, 'esq', a + tb / 4.))
    if segment['typology'] == 'L-INT' and B - xt > 1e-9:
        defs.append(('talao', xt, B, xt, 'dir', xt - tb / 4.))
    for nome, x0, x1, face, lado, xno in defs:
        extras = [face]
        for x in eixos.values():
            extras += [x, x - D / 2., x + D / 2.]
        secs = _secoes_console(x0, x1, extras)
        contrib = {_EST.VARIANTE_BLOCO: [contribuicoes_secao(pecas, x, lado) for x in secs]}
        contrib_no = {_EST.VARIANTE_BLOCO: contribuicoes_secao(pecas, xno, lado)}
        if pecas_c is not None:
            contrib[_EST.VARIANTE_CUNHA] = [contribuicoes_secao(pecas_c, x, lado) for x in secs]
            contrib_no[_EST.VARIANTE_CUNHA] = contribuicoes_secao(pecas_c, xno, lado)
        consoles[nome] = dict(x0=x0, x1=x1, face=face, lado=lado, secoes=secs, x_no=xno,
                              linhas=[k for k, x in eixos.items() if console_da(x) == nome],
                              _contrib=contrib, _contrib_no=contrib_no)

    def momento(contrib, fat, reac, xs, lado):
        M = V = 0.
        for g, (m, v) in contrib.items():
            M += fat.get(g, 0.) * m
            V += fat.get(g, 0.) * v
        for F, x in reac:
            if (lado == 'esq' and x < xs - 1e-12) or (lado == 'dir' and x > xs + 1e-12):
                M += F * abs(xs - x)
                V += F
        return M, V

    combs = {}
    no = {}
    for comb in COMBINACOES:
        casos = _casos(acoes, est, segment['criteria'], comb)
        if acoes_c is not None:
            casos += _casos(acoes_c, est, segment['criteria'], comb, _EST.VARIANTE_CUNHA)
        env = {}
        for nome, c in consoles.items():
            Mmax = (-math.inf, None, None)
            Mmin = (math.inf, None, None)
            Vabs = (0., None, None, 0.)
            M_no = []
            for i, k in enumerate(casos):
                reac = [(k['F_front'], eixos['frente']), (k['F_back'], eixos['tardoz'])]
                for xs, ct in zip(c['secoes'], c['_contrib'][k['variante']]):
                    M, V = momento(ct, k['fatores'], reac, xs, c['lado'])
                    if M > Mmax[0]:
                        Mmax = (M, i, xs)
                    if M < Mmin[0]:
                        Mmin = (M, i, xs)
                    if abs(V) > abs(Vabs[3]) + 1e-12:
                        Vabs = (abs(V), i, xs, V)
                if comb == 'ELU':
                    M_no.append(momento(c['_contrib_no'][k['variante']], k['fatores'], reac,
                                        c['x_no'], c['lado'])[0])
            env[nome] = dict(M_max=Mmax[0], caso_M_max=Mmax[1], x_M_max=Mmax[2],
                             M_min=Mmin[0], caso_M_min=Mmin[1], x_M_min=Mmin[2],
                             V=Vabs[3], caso_V=Vabs[1], x_V=Vabs[2])
            if comb == 'ELU':
                im = max(range(len(M_no)), key=lambda j: M_no[j])
                no[nome] = dict(x=c['x_no'], M_S=M_no[im], caso=im)
        combs[comb] = dict(casos=casos, ponta=env.get('ponta'), talao=env.get('talao'))

    elu = combs['ELU']['casos']
    linhas = {}
    for k, campo in (('frente', 'front'), ('tardoz', 'back')):
        Fs = [c[f'F_{campo}'] for c in elu]
        Ps = [c[f'P_{campo}'] for c in elu]
        linhas[k] = dict(x=eixos[k], s=espac[k], F_max=max(Fs), F_min=min(Fs), P_max=max(Ps),
                         P_min=min(Ps), console=console_da(eixos[k]))

    # seções críticas (ELU): faces do fuste, eixos e faces das estacas, nós do modelo rígido
    crit = []
    for nome, c in consoles.items():
        pts = [(c['face'], 'face do fuste')]
        for k, x in eixos.items():
            txt = 'da frente' if k == 'frente' else 'do tardoz'
            pts += [(x, f'eixo da linha {txt}'), (x - D / 2., f'face da estaca {txt}'),
                    (x + D / 2., f'face da estaca {txt}')]
        for x, rot in pts:
            if not (c['x0'] - 1e-12 <= x <= c['x1'] + 1e-12):
                continue
            ct = {_EST.VARIANTE_BLOCO: contribuicoes_secao(pecas, x, c['lado'])}
            if pecas_c is not None:
                ct[_EST.VARIANTE_CUNHA] = contribuicoes_secao(pecas_c, x, c['lado'])
            Ms, Vs = [], []
            for k in elu:
                reac = [(k['F_front'], eixos['frente']), (k['F_back'], eixos['tardoz'])]
                m, v = momento(ct[k['variante']], k['fatores'], reac, x, c['lado'])
                Ms.append(m)
                Vs.append(v)
            crit.append(dict(console=nome, x=x, rotulo=rot, M_max=max(Ms), M_min=min(Ms),
                             V=max(Vs, key=abs)))
    crit.sort(key=lambda s_: s_['x'])
    for c in consoles.values():
        c.pop('_contrib')
        c.pop('_contrib_no')
    hip = [f"Base como bloco sobre as duas linhas de estacas: seção transversal = viga apoiada "
           f"nas linhas (x = {_n(est['x_front'])} e {_n(est['x_back'])} m), com as reações do "
           'binário em cada combinação; seções de fora para dentro (ponta e talão), grade de 1 cm '
           'mais faces do fuste, eixos e faces das estacas (D-55)',
           'Reação da estaca concentrada no eixo; cortante sem redução junto à estaca; H das '
           'estacas na cabeça e reação do solo sob o bloco desprezados (D-53, D-55)',
           f"Bloco {'rígido' if cls['rigido'] else 'flexível'}: {cls['criterio']} "
           '(NBR 6118:2026, 22.7.1; maior balanço do fuste excêntrico — D-55)']
    if cunha is not None:
        hip.append('Envoltória com a variante do solo só da cunha do talão e sem a sobrecarga do '
                   'talão, a mesma das estacas (D-203); no bloco, hipótese a confirmar (D-204)')
    return dict(estacas=est, classificacao=cls, dados=dados, pecas=pecas, consoles=consoles,
                combinacoes=combs, no=no, linhas=linhas, secoes_criticas=crit, hipoteses=hip)


# ============================================================================ dimensionamento
def _check(verificacao, estado, valor, limite, detalhe, fonte, memoria, **extra):
    return _D._check('bloco', verificacao, estado, valor, limite, detalhe, fonte, memoria, **extra)


def tirantes(segment, bl, d_inf):
    """Tirante de cada console do bloco rígido com estaca no console (ELU): {console: dict de
    `biela_tirante` + {linha, x_no, x_estaca, M_S, R, P}}. Linhas sem compressão não formam
    biela; console sem tração embaixo na seção do nó (M_S ≤ 0) não tem tirante e é
    dimensionado à flexão e à cortante como no bloco flexível (a favor da segurança)."""
    m, sec = segment['materials'], segment['section']
    out = {}
    for nome, c in bl['consoles'].items():
        cand = [k for k in c['linhas'] if bl['linhas'][k]['F_max'] > _TOL]
        if not cand or bl['no'][nome]['M_S'] <= _TOL:
            continue
        # a linha que comprime mais governa a biela; o tirante sai do M_S do console
        k = max(cand, key=lambda j: bl['linhas'][j]['F_max'])
        ln = bl['linhas'][k]
        l = abs(c['x_no'] - ln['x'])
        r = biela_tirante(bl['no'][nome]['M_S'], ln['F_max'], ln['P_max'], l, d_inf,
                          sec['t_base'], bl['estacas']['diametro'], m['fck'], m['fyk'],
                          m['gamma_c'], m['gamma_s'])
        r.update(linha=k, x_no=c['x_no'], x_estaca=ln['x'], M_S=bl['no'][nome]['M_S'],
                 R=ln['F_max'], P=ln['P_max'])
        out[nome] = r
    return out


_ROT_LINHA = dict(frente='linha da frente', tardoz='linha do tardoz')
_ROT_CONSOLE = dict(ponta='ponta', talao='talão')


def dimensionar_bloco(segment, bl, d_inf, d_sup, checks, avisos, pendencias):
    """Verificações próprias do bloco (elemento 'bloco'): no rígido, bielas junto ao fuste e
    junto às estacas (22.3.2); no flexível, punção da estaca (19.5); nos dois, a viga
    longitudinal sobre cada linha de estacas (flexão e cortante). Acrescenta os checks e devolve
    {classificacao, tirantes, bielas, puncao, longitudinal}. A flexão/tirante e a cortante da
    seção transversal ficam nos elementos 'ponta' e 'talão' (dimensionamento._console_base)."""
    m, r, sec = segment['materials'], segment['reinforcement'], segment['section']
    fck, fyk, gc, gs = m['fck'], m['fyk'], m['gamma_c'], m['gamma_s']
    hb, B = sec['base_height'], sec['B']
    cls = bl['classificacao']
    est = bl['estacas']
    D = est['diametro']
    txt_cls = (f"Bloco {'RÍGIDO' if cls['rigido'] else 'FLEXÍVEL'} (NBR 6118:2026, 22.7.1): "
               f"{cls['criterio']}")
    out = dict(classificacao=cls, tirantes={}, bielas=[], puncao=[], longitudinal=[])
    if MODELO_COROAMENTO and not cls['rigido']:
        # item 8.71 (D-199 d): bloco FLEXÍVEL — entre os feixes fica a malha com a As,mín de laje, ρmín·b·h (NBR 6118:2026,
        # 17.3.5.2.1). Para o espaçamento prático >= ESP_MIN_PRATICO (10 cm, D-199 b) a barra da face superior precisa de
        # As1 >= As,mín·0,10 m; senão a malha fica densa demais (o caso do pedido de 2026-11-03: Ø8 a 5,5 cm). Verificação da
        # face superior: a armadura automática (8.59) a vê e escolhe o Ø; informada, Não atende com o Ø que resolve
        from estructo.fundacoes.muros.motor import trecho as _P
        mn_ = _D.rho_min(fck, fyk, gc, gs) * hb
        phi_t = r['base_top']['diameter']
        A1_ = math.pi * (phi_t / 1000.) ** 2 / 4.
        ok_ = A1_ / mn_ >= ESP_MIN_PRATICO - 1e-9
        bom = next((b_ for b_ in _P.BITOLAS if math.pi * (b_ / 1000.) ** 2 / 4. / mn_ >= ESP_MIN_PRATICO - 1e-9), None)
        checks.append(_check('Detalhamento (Ø, espaçamento, As máx.) — face superior: malha do bloco flexível', _D._estado(ok_),
                             A1_ / mn_, ESP_MIN_PRATICO,
                             f"As,mín = ρmín·b·h = {_D._cm2(mn_)} cm²/m; com Ø{_n(phi_t, 1)} o espaçamento seria "
                             f"{_n(A1_ / mn_ * 100, 1)} cm {'≥' if ok_ else '<'} {_n(ESP_MIN_PRATICO * 100, 0)} cm"
                             + ('' if ok_ or bom is None else f" — usar Ø ≥ {_n(bom, 1)} na face superior"),
                             'NBR 6118:2026, 17.3.5.2.1 e 22.7.1; D-199 d',
                             [f"Bloco flexível: malha entre os feixes com As,mín = {_D._cm2(mn_)} cm²/m; s = As1/As,mín >= "
                              f"{_n(ESP_MIN_PRATICO * 100, 0)} cm (prática de execução, D-199 b); a malha tem o próprio número de barras, por "
                              'isso a verificação é do Ø, não da As por metro da face']))
    # ------------------------------------------------------------------ rígido: bielas
    if cls['rigido']:
        tir = tirantes(segment, bl, d_inf)
        out['tirantes'] = tir
        for nome, t in tir.items():
            out['bielas'].append(dict(console=nome, **t))
            lo, hi = THETA_BLEVOT
            if not lo - 1e-6 <= t['theta_blevot'] <= hi + 1e-6:
                avisos.append(f"Bloco rígido, {_ROT_CONSOLE[nome]}: biela com θ = "
                              f"{_n(t['theta_blevot'], 1)}° (tg θ = d/l) fora da faixa de 45° a "
                              '55° ensaiada por Blévot — rever a altura do bloco ou a posição das '
                              'estacas.')
        # estacas sem biela inclinada (sob o fuste ou em console sem tirante): compressão
        # direta no nó da estaca (θ = 90°)
        com_biela = {t['linha'] for t in tir.values()}
        for k, ln in bl['linhas'].items():
            if k not in com_biela and ln['F_max'] > _TOL:
                t = biela_tirante(0., ln['F_max'], ln['P_max'], 0., d_inf, sec['t_base'], D,
                                  fck, fyk, gc, gs)
                t.update(linha=k, x_estaca=ln['x'], R=ln['F_max'], P=ln['P_max'], M_S=0.)
                out['bielas'].append(dict(console=None, **t))
        if out['bielas']:
            fu = [b for b in out['bielas'] if b['console'] is not None]
            if fu:
                g = max(fu, key=lambda b: b['sigma_fuste'] / b['fcd1'])
                ok = g['sigma_fuste'] <= g['fcd1'] + 1e-6
                mem = [txt_cls,
                       f"Lado da {_ROT_CONSOLE[g['console']]}, {_ROT_LINHA[g['linha']]}: R = "
                       f"{_n(_U.vt(g['R'], 'forca_m'), _U.ct(2))} {_U.ut('forca_m')} (ELU); nó no fuste em x = {_n(g['x_no'], 3)} m, estaca "
                       f"em x = {_n(g['x_estaca'], 3)} m, l = {_n(g['l'], 3)} m",
                       f"z = 0,85·d = 0,85·{_n(d_inf * 100, 2)} = {_n(g['z'] * 100, 2)} cm; tg θ = "
                       f"z/l = {_n(g['tan_theta'], 4)} (θ = {_n(g['theta'], 1)}°; Blévot, d/l: "
                       f"{_n(g['theta_blevot'], 1)}°)",
                       f"σ = R/((t/2)·sen²θ) = {_n(_U.vt(g['R'], 'forca_m'), _U.ct(2))}/({_n(sec['t_base'] / 2, 3)}·"
                       f"{_n(g['sen2'], 4)}) = {_n(g['sigma_fuste'] / 1000, 2)} MPa ≤? fcd1 = "
                       f"0,85·αv2·fcd = {_n(g['fcd1'] / 1000, 2)} MPa (αv2 = "
                       f"{_n(g['alpha_v2'], 3)})"]
                checks.append(_check('Biela junto ao fuste (bloco rígido)', _D._estado(ok),
                                     g['sigma_fuste'], g['fcd1'],
                                     f"σ = {_n(g['sigma_fuste'] / 1000, 2)} ≤? "
                                     f"{_n(g['fcd1'] / 1000, 2)} MPa", FONTE_BIELA, mem,
                                     theta=g['theta']))
            g = max(out['bielas'], key=lambda b: b['sigma_estaca'] / b['fcd3'])
            ok = g['sigma_estaca'] <= g['fcd3'] + 1e-6
            mem = [txt_cls,
                   f"{_ROT_LINHA[g['linha']].capitalize()}: P = {_n(_U.vt(g['P'], 'forca'), _U.ct(2))} {_U.ut('forca')} por estaca (ELU), "
                   f"Ø {_n(D)} m, A = {_n(g['A_estaca'], 4)} m²; "
                   + ('compressão direta na cabeça da estaca, θ = 90°' if g['console'] is None
                      else f"θ = {_n(g['theta'], 1)}°, sen²θ = {_n(g['sen2'], 4)}"),
                   f"σ = P/(A·sen²θ) = {_n(g['sigma_estaca'] / 1000, 2)} MPa ≤? fcd3 = "
                   f"0,72·αv2·fcd = {_n(g['fcd3'] / 1000, 2)} MPa (nó com tirante ancorado)"]
            checks.append(_check('Biela junto à estaca (bloco rígido)', _D._estado(ok),
                                 g['sigma_estaca'], g['fcd3'],
                                 f"σ = {_n(g['sigma_estaca'] / 1000, 2)} ≤? "
                                 f"{_n(g['fcd3'] / 1000, 2)} MPa", FONTE_BIELA, mem))
        # a ancoragem do tirante a partir da face interna das estacas, com gancho nas duas
        # pontas (22.7.4), é verificada no detalhamento (item 6.3b: feixe em U) e vira
        # pendência de lá se não couber
    # ------------------------------------------------------------------ flexível: punção
    else:
        As_x = min(_D._as(r['base_top']), _D._as(r['base_bottom']))
        As_y = _D._as(r['distribution'])
        d = min(d_inf, d_sup)
        face = dict(ponta=sec['a'], talao=sec['a'] + sec['t_base'])
        for k, ln in bl['linhas'].items():
            if ln['console'] is None or ln['P_max'] <= _TOL:
                continue
            a_v = abs(ln['x'] - face[ln['console']]) - D / 2.
            p = puncao_estaca(ln['P_max'], D, d, -ln['x'], B - ln['x'], a_v, As_x / d, As_y / d,
                              fck, gc)
            p.update(linha=k, P=ln['P_max'], d=d)
            out['puncao'].append(p)
        if out['puncao']:
            g = max(out['puncao'], key=lambda p: p['tau_C'] / p['tau_Rd2'])
            ok = g['tau_C'] <= g['tau_Rd2'] + 1e-6
            checks.append(_check(
                'Punção da estaca — contorno C (bloco flexível)', _D._estado(ok), g['tau_C'],
                g['tau_Rd2'], f"τSd = {_n(g['tau_C'] / 1000, 3)} ≤? τRd2 = "
                f"{_n(g['tau_Rd2'] / 1000, 3)} MPa", FONTE_PUNCAO,
                [txt_cls,
                 f"{_ROT_LINHA[g['linha']].capitalize()}: P = {_n(_U.vt(g['P'], 'forca'), _U.ct(2))} {_U.ut('forca')} (ELU); u0 = π·Ø = "
                 f"{_n(g['u0'], 3)} m; d = {_n(g['d'] * 100, 2)} cm",
                 f"τSd = P/(u0·d) = {_n(g['tau_C'] / 1000, 3)} MPa ≤? τRd2 = 0,27·αv2·fcd = "
                 f"{_n(g['tau_Rd2'] / 1000, 3)} MPa"]))
            com = [p for p in out['puncao'] if p['aplica_C1']]
            if com:
                g = max(com, key=lambda p: p['tau_C1'] / p['tau_Rd1'])
                ok = g['tau_C1'] <= g['tau_Rd1'] + 1e-6
                checks.append(_check(
                    "Punção da estaca — contorno C' (bloco flexível)", _D._estado(ok),
                    g['tau_C1'], g['tau_Rd1'], f"τSd = {_n(g['tau_C1'] / 1000, 3)} ≤? τRd1 = "
                    f"{_n(g['tau_Rd1'] / 1000, 3)} MPa", FONTE_PUNCAO,
                    [txt_cls,
                     f"{_ROT_LINHA[g['linha']].capitalize()}: P = {_n(_U.vt(g['P'], 'forca'), _U.ct(2))} {_U.ut('forca')} (ELU); contorno a "
                     f"2d: raio Ø/2 + 2d = {_n(g['raio_C1'], 3)} m; u1 = {_n(g['u1'], 3)} m (sem o "
                     'trecho além das faces livres do bloco, 19.5.2.3)',
                     f"ρ = √(ρx·ρy) = {_n(g['rho'], 5)} (menor armadura transversal e a de "
                     f"distribuição — D-55); k = 1 + √(20/d) ≤ 2: {_n(g['k_tamanho'], 3)}",
                     f"τSd = P/(u1·d) = {_n(g['tau_C1'] / 1000, 3)} MPa ≤? τRd1 = 0,13·k·"
                     f"(100ρfck)^(1/3) = {_n(g['tau_Rd1'] / 1000, 3)} MPa"]))
            sem = [p for p in out['puncao'] if not p['aplica_C1']]
            if sem:
                # C' não se aplica: cortante de viga (19.4.1, faixa de 1 m) nas seções das faces
                # da estaca, envoltória ELU de bloco_estacas.esforcos_bloco (D-55)
                As1 = min(_D._as(r['base_top']), _D._as(r['base_bottom']))
                v = _D.vrd1_laje(d, As1, fck, gc)
                cand = []
                for p in sem:
                    txt = 'da frente' if p['linha'] == 'frente' else 'do tardoz'
                    secs = [c for c in bl['secoes_criticas']
                            if c['rotulo'] == f'face da estaca {txt}']
                    if secs:
                        c = max(secs, key=lambda c_: abs(c_['V']))
                        cand.append((abs(c['V']), c['x'], p))
                if cand:
                    Vd, xv, p = max(cand, key=lambda t: t[0])
                    ok = Vd <= v['VRd1'] + 1e-9
                    checks.append(_check(
                        "Cortante junto à estaca (contorno C' não se aplica)", _D._estado(ok), Vd,
                        v['VRd1'], f"VSd = {_n(_U.vt(Vd, 'forca_m'), _U.ct(2))} ≤? VRd1 = {_n(_U.vt(v['VRd1'], 'forca_m'), _U.ct(2))} {_U.ut('forca_m')} (x = "
                        f"{_n(xv, 3)} m)", FONTE_PUNCAO + '; 19.4.1; 17.4.1.2.1 (carga a ≤ 2d do '
                        'apoio)',
                        [txt_cls,
                         f"{_ROT_LINHA[p['linha']].capitalize()}: verificação no contorno C' não se "
                         f"aplica — {p['motivo_C1']} (D-55)",
                         f"Cortante de viga na face da estaca (x = {_n(xv, 3)} m), envoltória ELU, "
                         f"sem a redução a/(2d): VSd = {_n(_U.vt(Vd, 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}",
                         f"VRd1 = τRd·k·(1,2 + 40ρ1)·b·d com d = {_n(d * 100, 2)} cm, ρ1 = "
                         f"{_n(v['rho1'], 5)}, k = {_n(v['k'], 3)}: {_n(_U.vt(v['VRd1'], 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}"],
                        Vd=Vd, VRd1=v['VRd1']))
        for k, ln in bl['linhas'].items():
            if ln['console'] is None:
                avisos.append(f"Bloco flexível: {_ROT_LINHA[k]} com o eixo sob o fuste — a reação "
                              'vai direto ao fuste, sem punção da laje do bloco (D-55).')
    # ------------------------------------------------------------------ longitudinal
    # d da viga: camadas de fora para dentro (item 6.3b, D-57): cobrimento, estribo fechado (Ø da
    # distribuição), armadura transversal (feixe/malha, a maior das duas faces — a favor da
    # segurança) e, sobre ela, a corrida C=COR (cruzam-se encostadas); eixo da corrida a
    # c + Øe + Øt + Øc/2 da face
    phi_cor = r['base_bottom']['diameter']
    est_b = estribo_bloco(r)                      # item 8.60: o estribo do bloco tem Ø próprio (antes, o da distribuição)
    fe = est_b['diameter'] / 1000.
    ft = max(r['base_bottom']['diameter'], r['base_top']['diameter']) / 1000.
    d_l = hb - m['cover_soil'] - fe - ft - phi_cor / 2000.
    a_cor = afastamento_corridas(m['cover_soil'], fe, phi_cor / 1000., ft, fyk)
    xm = (est['x_front'] + est['x_back']) / 2.
    phi_base = phi_cor
    for k, ln in bl['linhas'].items():
        b = xm if k == 'frente' else B - xm
        q = max(ln['F_max'], -ln['F_min'], 0.)
        # item 8.67 (D-199): a bitola da corrida parte da da base e sobe até as barras caberem na faixa com espaçamento
        # >= ESP_MIN_PRATICO (10 cm); antes, a bitola da base fixa dava 14 Ø8 a 4,5 cm, inexequível
        phi_cor = _bitola_corrida(phi_base, q, ln['s'], b, B, k, hb, m, fe, ft, fck, fyk, gc, gs)
        enxuta = None if _ENXUTAS.get() is None else _corrida_enxuta(
            _ENXUTAS.get(), phi_cor, q, ln['s'], b, B, k, hb, m, fe, ft, D, r['distribution']['spacing'], fck, fyk, gc, gs)
        if enxuta:
            phi_cor = enxuta[0]
        d_l = hb - m['cover_soil'] - fe - ft - phi_cor / 2000.
        a_cor = afastamento_corridas(m['cover_soil'], fe, phi_cor / 1000., ft, fyk)
        vl = viga_longitudinal(q, ln['s'], b, hb, d_l, fck, fyk, gc, gs)
        rot = _ROT_LINHA[k]
        mem = [f"Viga contínua sobre as estacas da {rot}: q = F_d = {_n(_U.vt(q, 'forca_m'), _U.ct(2))} {_U.ut('forca_m')} (ELU), s = "
               f"{_n(ln['s'])} m, faixa b = {_n(b)} m × h = {_n(hb)} m, d = {_n(d_l * 100, 2)} cm "
               '(rigidez do fuste desprezada — D-55)',
               f"M = q·s²/8 = {_n(_U.vt(vl['M'], 'momento'), _U.ct(2))} {_U.ut('momento')} (sobre as estacas, tração em cima; adotado também "
               f"no vão, tração embaixo); s/h = {_n(vl['l_h'])}"
               + (' < 3 → viga-parede (22.4.1)' if vl['viga_parede'] else ' ≥ 3 → viga')]
        # armadura corrida sobre a linha ("C=COR", item 6.3b, D-57): a viga longitudinal NÃO
        # conta a distribuição da base (que não é detalhada nas faces em estacas — o estribo e
        # as corridas a substituem): as corridas são dimensionadas para o As,nec INTEIRO, com
        # a bitola da base_bottom, e no mínimo com o espaçamento da distribuição
        # (reinforcement.distribution.spacing) na faixa; As_fornecida_total >= As,nec por
        # construção (arredondamento para cima) — Atende/Não atende (Não atende só se M passar
        # do momento máximo do bloco comprimido).
        area_cor = math.pi * (phi_cor / 1000.) ** 2 / 4.
        if vl['As_calc'] is None:
            mem.append('M acima do momento máximo do bloco comprimido: faixa insuficiente')
            estado = _D.NAO_ATENDE
            n_cor, As_total = 0, 0.
        else:
            mem.append(f"Flexão simples: As = {_D._cm2(vl['As_flexao'])} cm²"
                       + (f"; viga-parede: z = {_n(vl['z_vp'], 3)} m, As = M/(z·fyd) = "
                          f"{_D._cm2(vl['As_vp'])} cm²" if vl['viga_parede'] else ''))
            mem.append(f"As,mín = ρmín·b·h = {_D._cm2(vl['As_min'])} cm²; As,nec = "
                       f"{_D._cm2(vl['As_nec'])} cm² por face (superior sobre as estacas e "
                       'inferior no vão)')
            x0c, x1c = faixa_corridas(k, b, B, a_cor)
            n_as = max(1, int(math.ceil(vl['As_nec'] / area_cor - 1e-9)))
            s_esp = enxuta[2] if enxuta else r['distribution']['spacing']
            n_esp = int(math.floor((x1c - x0c) / s_esp + 1e-9)) + 1 if enxuta else \
                int(math.ceil((x1c - x0c) / s_esp - 1e-9)) + 1
            n_cor = max(n_as, n_esp)
            vl['passo_corrida'] = enxuta[2] if enxuta else None
            vl.update(n_por_as=n_as, n_por_espacamento=n_esp, x0_corrida=x0c, x1_corrida=x1c)
            As_total = n_cor * area_cor
            mem.append(f"{n_cor} barra(s) corrida(s) Ø{_n(phi_cor, 1)} (C=COR) = máx(⌈As,nec/As1⌉ "
                       f"= {n_as}; " + (f"largura útil {_n(x1c - x0c, 3)} m c/ {_n(s_esp * 100, 0)} cm: {n_esp}" if enxuta else
                                        f"⌈largura útil {_n(x1c - x0c, 3)} m / s_dist {_n(s_esp)} m⌉ + 1 = {n_esp}")
                       + f"), na faixa de "
                       f"{_n(b)} m, em cada face — As,fornecida = {_D._cm2(As_total)} cm²")
            estado = _D.ATENDE if As_total >= vl['As_nec'] - 1e-12 else _D.NAO_ATENDE
        As_ef = As_total                      # ρ1 do cortante pelas corridas (item 6.3b/D-57)
        cort = _D.vrd1_laje(d_l, max(As_ef, 1e-12), fck, gc, bw=b)
        vl.update(linha=k, q=q, s=ln['s'], b=b, d=d_l, VRd1=cort['VRd1'], cortante=cort,
                  phi_corrida=phi_cor, n_barras_corrida=n_cor, As_fornecida_total=As_total)
        out['longitudinal'].append(vl)
        checks.append(_check(f'Viga longitudinal sobre a {rot} — flexão', estado, vl['As_nec'],
                             As_total, (f"As,nec = {_D._cm2(vl['As_nec'])} ≤? As,ef = "
                                        f"{_D._cm2(As_total)} cm² por face"
                                        if vl['As_nec'] is not None else 'Faixa insuficiente'),
                             FONTE_LONG, mem, As_nec=vl['As_nec'], As_fornecida=As_total,
                             M=vl['M']))
        # item 8.67 (D-199, pedido do engenheiro em 2026-11-03: "deveria ser similar ao de um bloco de coroamento"): na
        # direção longitudinal o bloco é RÍGIDO se h >= (s − Ø)/3 (22.7.1, com a = s entre eixos e a_p = Ø da estaca);
        # então a carga vai às estacas por bielas (22.7.2.1, sem tração diagonal): a cortante é verificada nas bielas, e o
        # estribo do bloco é só construtivo (2 ramos), sem o modelo I de muitos ramos do 8.60 (D-193 substituída)
        rig_l = rigidez_longitudinal(hb, ln['s'], D)
        vl['rigido_longitudinal'] = rig_l['rigido']
        if rig_l['rigido']:
            bi = bielas_longitudinais(ln['P_max'], ln['s'], d_l, sec['t_base'], D, fck, gc)
            vl['bielas'] = bi
            okb = bi['ok']
            memb = [f"Longitudinal: {rig_l['criterio']} → bloco rígido (NBR 6118:2026, 22.7.1); a carga do fuste vai às "
                    'estacas por bielas (22.7.2.1), sem armadura de cisalhamento calculada; estribos só construtivos (D-199)'] \
                + bi['memoria']
            if not okb:
                h_nec = math.ceil((bi['h_min'] + m['cover_soil'] + fe + ft + phi_cor / 2000.) * 100. - 1e-6)
                no_ = ' e '.join(x for x, falha in (('junto à estaca', bi['sigma_estaca'] > bi['fcd3'] + 1e-6),
                                                    ('junto ao fuste', bi['sigma_fuste'] > bi['fcd1'] + 1e-6)) if falha)
                pendencias.append(f"Bloco sobre a {rot}: biela {no_} acima do limite — aumentar a altura da base "
                                  f"de {_n(hb * 100, 0)} para ≥ {h_nec} cm (ou estaca de Ø maior) (D-199)"
                                  if bi['h_min'] is not None else f"Bloco sobre a {rot}: biela {no_} acima do limite (D-199)")
            th_ = math.degrees(math.atan(bi['tan_theta']))
            if not 45. - 1e-9 <= th_ <= 55. + 1e-9:
                # Blévot (ensaios; Fusco, "Técnica de armar as estruturas de concreto", cap. de blocos): 45° ≤ θ ≤ 55°
                pendencias.append(f"Bloco sobre a {rot}: biela a {_n(th_, 1)}°, fora da faixa de 45° a 55° dos ensaios de Blévot "
                                  "(modelo de bielas aplicado mesmo assim; a confirmar, D-199)")
            checks.append(_check(f'Viga longitudinal sobre a {rot} — bielas (bloco rígido)', _D._estado(okb),
                                 bi['sigma_estaca'], bi['fcd3'],
                                 f"σ estaca = {_n(bi['sigma_estaca'] / 1000, 2)} ≤? {_n(bi['fcd3'] / 1000, 2)} MPa; "
                                 f"σ fuste = {_n(bi['sigma_fuste'] / 1000, 2)} ≤? {_n(bi['fcd1'] / 1000, 2)} MPa",
                                 FONTE_BIELA, memb, Vd=vl['V'], VRd1=cort['VRd1']))
            if hb > H_PELE + 1e-9:
                pendencias.append(f"Bloco com h = {_n(hb)} m > 0,60 m: armadura de pele de 0,10 %·b·h "
                                  f"= {_D._cm2(RHO_PELE * b * hb)} cm² por face lateral na faixa da "
                                  f"{rot} (NBR 6118:2026, 17.3.5.2.3).")
            continue
        V_calc, V_face = cortante_calculo(vl['V'], q, D, d_l)
        if CORTANTE_D2:
            vl.update(V_calc=V_calc, V_face=V_face)
        okv = V_calc <= cort['VRd1'] + 1e-9
        memv = [f"V = 0,625·q·s = {_n(_U.vt(vl['V'], 'forca'), _U.ct(2))} {_U.ut('forca')} (viga contínua de dois vãos"
                + (", no eixo da estaca)" if CORTANTE_D2 else ")")]
        if CORTANTE_D2:
            memv.append(f"Apoio direto (NBR 6118:2026, 17.4.1.2.1 a): V na seção a d/2 da face da estaca = V − q·(Ø/2 + d/2) = "
                        f"{_n(_U.vt(vl['V'], 'forca'), _U.ct(2))} − {_n(_U.vt(q, 'forca_m'), _U.ct(2))}·({_n(D / 2., 3)} + {_n(d_l / 2., 3)}) = "
                        f"{_n(_U.vt(V_calc, 'forca'), _U.ct(2))} {_U.ut('forca')}; na face, para a biela: {_n(_U.vt(V_face, 'forca'), _U.ct(2))} "
                        f"{_U.ut('forca')} (D-218)")
        memv += [
                f"VRd1 = τRd·k·(1,2 + 40ρ1)·b·d com b = {_n(b)} m, ρ1 = {_n(cort['rho1'], 5)} "
                f"(corridas C=COR), k = {_n(cort['k'], 3)}: {_n(_U.vt(cort['VRd1'], 'forca'), _U.ct(2))} {_U.ut('forca')}"]
        detalhe_v, lim_v, extra_v = f"VSd = {_n(_U.vt(V_calc, 'forca'), _U.ct(2))} ≤? VRd1 = {_n(_U.vt(cort['VRd1'], 'forca'), _U.ct(2))} {_U.ut('forca')}", cort['VRd1'], {}
        if not okv:
            # item 8.60 (D-193, decisão do Eng. Rodrigo em 03/11/2026): acima de VRd1, os estribos do bloco pelo modelo I
            # (17.4.2.2); antes do 8.60 o bloco não tinha estribo dimensionado e a verificação ficava em Não atende
            memv.append('VSd > VRd1 (19.4.1, sem armadura transversal): verificação com os estribos do bloco')
            xs = pernas_estribo(B, m['cover_soil'], fe, est_b['ramos'])
            na_faixa = sum(1 for x in xs if (x <= xm + 1e-9) == (k == 'frente'))
            st = (xs[-1] - xs[0]) / (len(xs) - 1)
            if vl['viga_parede']:          # s/h < 3: viga-parede (22.4), fora do modelo I
                okv = False
                memv.append('Viga-parede (s/h < 3, NBR 6118:2026, 22.4): o modelo I de estribos não se aplica.')
            elif not estribo_cabe(B, hb, m['cover_soil'], est_b['diameter'], est_b['ramos'], fyk):
                okv = False
                memv.append(f"Estribo Ø{_n(est_b['diameter'], 1)} com {est_b['ramos']} ramos não cabe no bloco (pino e ganchos, "
                            "9.4.6.1 e Tab. 9.2): menos ramos, Ø menor ou h maior")
            else:
                ve = verificar_estribos(V_calc, b, d_l, fck, fyk, gc, gs, est_b['diameter'], est_b['spacing'], na_faixa, st)
                okv = ve['ok'] and V_face <= ve['VRd2'] + 1e-9          # biela com o cortante na face (17.4.1.2.1)
                memv += ve['memoria'] + ve['falhas']
                if V_face > ve['VRd2'] + 1e-9:
                    memv.append(f"Biela: V na face {_n(_U.vt(V_face, 'forca'), _U.ct(2))} > VRd2 = {_n(_U.vt(ve['VRd2'], 'forca'), _U.ct(2))} {_U.ut('forca')}")
                vl['estribos'] = dict(ve, ramos_faixa=na_faixa, st=st)
                detalhe_v = (f"VSd = {_n(_U.vt(V_calc, 'forca'), _U.ct(2))} ≤? VRd3 = {_n(_U.vt(ve['VRd3'], 'forca'), _U.ct(2))} e VRd2 = {_n(_U.vt(ve['VRd2'], 'forca'), _U.ct(2))} {_U.ut('forca')}; Asw/s = "
                             f"{_D._cm2(ve['Asw_s'])} ≥? {_D._cm2(ve['Asw_s_nec'])} cm²/m")
                lim_v = min(ve['VRd3'], ve['VRd2'])
                extra_v = dict(VRd2=ve['VRd2'], VRd3=ve['VRd3'], Asw_s=ve['Asw_s'], Asw_s_nec=ve['Asw_s_nec'])
            if not okv:
                h_nec = altura_sem_estribos(V_calc, b, hb, d_l, As_ef, fck, gc)
                memv.append(f"Sem estribos: h ≥ {_n(h_nec)} m para VRd1 ≥ VSd, com as mesmas corridas (estimativa: VSd mantido)."
                            if h_nec is not None else 'Sem estribos, nem com h 2 m maior o VRd1 alcança o VSd.')
                pendencias.append(f"Viga longitudinal sobre a {rot}: estribos insuficientes ({'; '.join(memv[-2:])})")
        checks.append(_check(f'Viga longitudinal sobre a {rot} — cortante', _D._estado(okv),
                             V_calc, lim_v, detalhe_v, FONTE_LONG + ('; 17.4.1.2.1' if CORTANTE_D2 else '') + '; 17.4.2.2; 18.3.3.2', memv, Vd=V_calc,
                             VRd1=cort['VRd1'], **extra_v))
        if hb > H_PELE + 1e-9:
            pendencias.append(f"Bloco com h = {_n(hb)} m > 0,60 m: armadura de pele de 0,10 %·b·h "
                              f"= {_D._cm2(RHO_PELE * b * hb)} cm² por face lateral na faixa da "
                              f"{rot} (NBR 6118:2026, 17.3.5.2.3).")
    return out

"""Larguras de cálculo por estaca armada aplicadas aos diagramas de pressão (item 8.6) e largura
efetiva do passivo das ESPACADAS por Weißenbach (item 8.10a). Cálculo puro, sem Streamlit.
Unidades: m; pressões por estaca em kN/m (kN por metro de profundidade, numa estaca armada); forças
por estaca em kN.

Referências e hipóteses:
- ESPECIFICACAO, "Cortina de estacas moldadas in loco", Cálculo item 2; `geometria.largura_calculo`;
- D-68 (ESPACADA): ativo na largura s em toda a altura (arqueamento leva o empuxo do vão à
  estaca); passivo na largura D (`passivo_3d` 'nenhum', a hipótese conservadora original) ou na
  largura efetiva de Weißenbach limitada a s (`passivo_3d` 'weissenbach', padrão por decisão do
  engenheiro em 2026-10-27 — item 8.10a, ver abaixo);
- D-70 (SECANTE): primárias fora da resistência — 2·s por secundária nos dois lados;
  JUSTAPOSTA: s nos dois lados (o `passivo_3d` não se aplica a elas);
- Bowles, J. E., *Foundation Analysis and Design*, 5ª ed., cap. 13 (estacas espaçadas — *soldier
  piles*: pressão ativa sobre o espaçamento e passiva sobre a largura efetiva da estaca);
- D-89: ESPACADA com as larguras pelo PAPEL da pressão — tudo que é ATIVO (lado contido acima e
  abaixo do fundo; lado escavado abaixo do ponto de rotação) na largura s e o PASSIVO do lado
  contido abaixo do ponto de rotação na largura min(D, s) (sem ganho 3D, conservador — item
  8.10a); o passivo do lado escavado em min(D, s) ou, com Weißenbach, na largura efetiva b_e(t)
  <= s; água como DIFERENÇA LÍQUIDA (u_c − u_e) na largura s em toda a estaca (NA igual dos dois
  lados → zero; desnível inteiro na largura maior).

PASSIVO DIANTE DE UMA SUPERFÍCIE ESTREITA (Weißenbach; `FONTE_WEISSENBACH`): resistência de atrito
de UMA estaca de largura b (= D, EAB R 102: "diâmetro da estaca concretada") até a profundidade t
abaixo do fundo, em solo de peso específico γ e coeficiente passivo K:
  E_R(t) = ½·γ·K·t²·b_R(t),                         (Weißenbach & Hettler, Gl. 2.6-8)
  b >= b_kr = 0,3·t (superfície "larga"):  b_R = b + b_sR,  b_sR = 0,6·tan φ'·t
  b <  b_kr (superfície "estreita"):       b_R = (b_kr + 0,6·tan φ'·t)·√(b/b_kr)
(a forma estreita é a da Tab. 13.4 de Weißenbach & Hettler: ω_R = 1,826·K_R·(0,30 + 0,60·tan φ')·
√f_t, f_t = b/t, 1,826 = 1/√0,3, com E_R = ½·γ·ω_R·t³; as duas formas de b_R e de E_R coincidem
em b = 0,3·t — as larguras de PRESSÃO abaixo, não).
A PRESSÃO por estaca a uma profundidade t é e*(t) = dE_R/dt (Weißenbach & Hettler, Gl. 2.6-1:
e* = 1,25·γ·ω_R(b/t)·t²); dividida pela pressão plana γ·K·t dá a LARGURA DE PRESSÃO
  larga (b >= 0,3·t):    b_e,L(t) = b + 0,9·tan φ'·t
  estreita (b < 0,3·t):  b_e,E(t) = 1,25·(0,30 + 0,60·tan φ')·√(b·t/0,3)
ADOTADO (conservador, revisão do 8.10a; D-89 hip. 8h): no ramo estreito b_e = min(b_e,L; b_e,E) —
o ramo estreito daria ganho mesmo com φ' = 0 (o termo 0,30 não depende de φ') e, com φ' < 26,57°,
b_e saltaria PARA CIMA na troca de ramo (φ' 0, b 0,6: de 0,60 a 0,75 em t = 2); com o min não há
salto para cima (com φ' >= 26,57° o ramo estreito é o menor e o salto, pequeno, é para baixo) e com
φ' = 0 não há ganho (b_e = b). E é ESSA largura (função de t = z − z_f) que multiplica a pressão
passiva σp(z) do lado escavado; com φ' >= 26,57° ∫σp·b_e dt = E_R(t) exatamente no solo homogêneo
seco (com φ' menor, ∫ <= E_R). Limite (EAB R 14 §1: o menor entre
o passivo das estacas isoladas e o da parede contínua; Frilo DC-Baugrube: "a largura efetiva não
passa do espaçamento a"): b_e <= s ponto a ponto (o min ponto a ponto dá resultante <= os dois
valores — conservador). Hipóteses (D-68, D-89, item 8.10a):
  - só a parcela de ATRITO (K·σ'v) ganha a largura; a parcela de c' (2c'√Kp) fica em min(D, s)
    (a EAB R 14 manda reduzir à metade a parcela 3D de coesão; não creditada — conservador);
  - K = o Kp do passivo de cálculo (Rankine δ = 0, = K_R(δp = 0) de Weißenbach, "movimento vertical
    não impedido", Tab. 13.4-3 — conservador; ou o Coulomb δ <= φ'/3 da D-79);
  - φ' = o MENOR φ' das camadas entre o fundo de cálculo e a profundidade (conservador; a Frilo usa
    a média); com água, σ'v com γ' (a forma em t vale para σ'v ∝ t; estratificado = aproximação);
  - o fator de redução da conversão parabólica→triangular (f_ω, −15 % da EAB R 25) não se aplica:
    a distribuição parabólica é usada como está; o Fp/γ da ficha (D-66) é a segurança.
DISCRETIZAÇÃO: σp·b_e é quadrático (larga) ou ∝ t^1,5 (estreita) — o `Diagrama` é linear por
trechos; o produto é amostrado em subtrechos de passo h = max(0,01 m; 1 %·t) até b_e atingir s
(daí em diante é linear, sem subdivisão). Erro relativo da resultante < 1e-4 (cordas de uma função
convexa: o erro é a favor da resistência, desprezível — testado contra E_R fechado).

A pressão líquida por estaca armada passa a ser (convenção de `pressoes`, > 0 para a escavação):
  p_sup = b_a·σa + b_wc·u_c − b_p(z)·σp/Fp − b_we·u_e;
  p_inv = b_p·σp_contido/Fp + b_wc·u_c − b_a·σa_escavado − b_we·u_e.
Com b_a = b_p = b_wc = b_we = b (JUSTAPOSTA, SECANTE) o equilíbrio fica multiplicado por b e a
ficha não muda (as raízes de ΣH = 0 e ΣM = 0 não dependem de um fator comum); com a ESPACADA sem
ganho 3D (seca ou com água, b_wc = b_we = s) equivale ao problema por metro com
Kp_ef = Kp·min(D, s)/s, multiplicado por s.
Conversão por metro de cortina: valor por estaca ÷ espaçamento entre ARMADAS (s; SECANTE 2·s).
"""
import math
from dataclasses import replace

from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import geometria as G
from estructo.fundacoes.cortinas.motor.cortina.pressoes import Diagrama

TOL = 1e-9
PASSIVO_3D = P.PASSIVO_3D                  # ('weissenbach', 'nenhum') — D-68, D-89, item 8.10a
PASSIVO_3D_PADRAO = 'weissenbach'          # decisão do engenheiro em 2026-10-27
# fonte única do passivo 3D (a memória do item 8.23 cita esta constante)
FONTE_WEISSENBACH = (
    'Weißenbach, A., "Der Erdwiderstand vor schmalen Druckflächen", Die Bautechnik (1961/1962), e '
    'Baugruben, Teil II (Ernst & Sohn, 1975); Weißenbach, A. & Hettler, A., Baugruben — '
    'Berechnungsverfahren, 2ª ed. (Ernst & Sohn, 2011), seç. 2.6 (Gl. 2.6-1, 2.6-8) e Tab. 13.4; '
    'EAB — Empfehlungen des Arbeitskreises Baugruben (DGGT), 5ª ed. alemã = Recommendations on '
    'Excavations, 3ª ed. (Ernst & Sohn, 2014), EB/R 14 §1 (remete a Weißenbach; menor entre '
    'estacas isoladas e parede contínua) e R 102 (b = diâmetro da estaca concretada). Expressão '
    'transcrita de fontes secundárias (cópia do livro de Weißenbach & Hettler; manual Frilo '
    'DC-Baugrube, 2024, "Nachweis für schmale Druckflächen"; HTW Dresden, Übung 17) — A CONFERIR '
    'no original de Weißenbach/na EAB (D-68, D-89)')
B_KR = 0.3                 # largura crítica b_kr = 0,3·t (Weißenbach)
C_SR = 0.6                 # ideelle Ersatzbreite do atrito b_sR = 0,6·tan φ'·t (Weißenbach)
H_MIN, H_FRAC = 0.01, 0.01  # passo da discretização de σp·b_e (m; fração de t)


def largura_resultante_weissenbach(b, t, phi):
    """Largura b_R(t) tal que a resistência de atrito de UMA estaca de largura b até a
    profundidade t (abaixo do fundo) seja E_R = ½·γ·K·t²·b_R (Weißenbach; `FONTE_WEISSENBACH`):
    b >= 0,3·t: b_R = b + 0,6·tan φ'·t; b < 0,3·t: b_R = (0,3·t + 0,6·tan φ'·t)·√(b/(0,3·t)).
    Sem o limite de s. t <= 0: b."""
    if not b > 0:
        raise ValueError('Largura da estaca deve ser > 0.')
    if t <= TOL:
        return float(b)
    tg = math.tan(math.radians(phi))
    bkr = B_KR * t
    if b >= bkr:
        return b + C_SR * tg * t
    return (bkr + C_SR * tg * t) * math.sqrt(b / bkr)


def largura_pressao_weissenbach(b, t, phi):
    """Largura de PRESSÃO b_e(t) = (dE_R/dt)/(γ·K·t) (Weißenbach & Hettler, Gl. 2.6-1: a pressão
    por estaca é a derivada da resistência E_R(t)):
    b >= 0,3·t: b_e = b + 0,9·tan φ'·t  [d/dt(½t²(b + 0,6·tan φ'·t))/t];
    b <  0,3·t: b_e = min(b + 0,9·tan φ'·t; 1,25·(0,30 + 0,60·tan φ')·√(b·t/0,3))
    [o 2º termo = d/dt(½·(0,3 + 0,6·tan φ')·√(b/0,3)·t^2,5)/t; o min com o ramo largo é a hipótese
    conservadora da revisão do 8.10a (D-89 hip. 8h): sem ganho com φ' = 0 e sem salto para cima na
    troca de ramo]. Sem o limite de s. t <= 0 ou tan φ' = 0: b."""
    if not b > 0:
        raise ValueError('Largura da estaca deve ser > 0.')
    if t <= TOL:
        return float(b)
    tg = math.tan(math.radians(phi))
    larga = b + 1.5 * C_SR * tg * t
    if b >= B_KR * t or tg <= TOL:
        return larga
    return min(larga, 1.25 * (B_KR + C_SR * tg) * math.sqrt(b * t / B_KR))


def larguras(cortina, s, passivo_3d=None):
    """Larguras de cálculo (m) por estaca armada com o espaçamento s eixo a eixo (o real do trecho,
    `geometria.distribuir`, ou o informado — D-89). Devolve dict: tipo, D, s, ativo, passivo,
    agua_contido, agua_escavado, espacamento_armadas (s; SECANTE 2·s — D-70), passivo_limitado e
    passivo_3d ('weissenbach' ou 'nenhum'; só vale na ESPACADA com D < s — nas outras fica
    'nenhum'). `passivo` é a largura BASE do passivo, min(D, s); com 'weissenbach' o passivo do
    lado escavado usa a largura efetiva variável com a profundidade (`largura_passivo`), <= s.
    passivo_3d None = o padrão (`PASSIVO_3D_PADRAO`, decisão do engenheiro — item 8.10a)."""
    if not s > TOL:
        raise ValueError('Espaçamento eixo a eixo deve ser > 0.')
    modo = PASSIVO_3D_PADRAO if passivo_3d is None else passivo_3d
    if modo not in PASSIVO_3D:
        raise ValueError("Ganho 3D do passivo deve ser 'weissenbach' ou 'nenhum' (D-68, D-89).")
    tipo = cortina['tipo']
    b = G.largura_calculo(cortina, s)          # D-68, D-70
    esp = 2 * s if tipo == 'SECANTE' else s
    ba = float(b['ativo'])
    # largura favorável nunca maior que a desfavorável (D-89 hip. 7): na ESPACADA com o s real
    # ajustado < D (estacas que passam a se cortar, aviso do 8.2) o passivo fica em min(D, s) — sem
    # isso Kp_ef = Kp·D/s > Kp (contra a segurança)
    bp = min(float(b['passivo']), ba)
    limitado = bp < float(b['passivo']) - TOL
    # Weißenbach só na ESPACADA e só se houver folga entre D e s (item 8.10a)
    modo = modo if tipo == 'ESPACADA' and bp < ba - TOL else 'nenhum'
    # água (D-89 hip. 2, revisão): DIFERENÇA LÍQUIDA u_c − u_e na largura desfavorável (s; SECANTE
    # 2·s) em toda a estaca — as duas águas com a mesma largura: NA igual dos dois lados → zero
    return dict(tipo=tipo, D=cortina['D'], s=float(s), ativo=ba, passivo=bp, agua_contido=ba,
                agua_escavado=ba, espacamento_armadas=float(esp), passivo_limitado=limitado,
                passivo_3d=modo)


def largura_passivo(larg, t, phi):
    """Largura do passivo do LADO ESCAVADO por estaca armada à profundidade t abaixo do fundo de
    cálculo: com 'weissenbach', min(b_e(t), s) com b = D (`largura_pressao_weissenbach`); senão a
    base min(D, s) (D-68, D-89, item 8.10a)."""
    bp = larg['passivo']
    if larg.get('passivo_3d', 'nenhum') != 'weissenbach' or t <= TOL:
        return bp
    return min(max(largura_pressao_weissenbach(larg['D'], t, phi), bp), larg['ativo'])


def _phi_min(phi_camadas, zf, z):
    """Menor φ' das camadas entre zf e z (conservador; item 8.10a)."""
    vals = [ph for z0, z1, ph in phi_camadas if z0 < z - TOL and z1 > zf + TOL]
    return min(vals) if vals else phi_camadas[-1][2]


def _corte_s(larg, phi):
    """Profundidades t em que b_e(t) atinge s nos dois ramos (larga e estreita) — quebras."""
    D, s = larg['D'], larg['ativo']
    tg = math.tan(math.radians(phi))
    out = [B_KR * (s / (1.25 * (B_KR + C_SR * tg))) ** 2 / D]
    if tg > TOL:
        out.append((s - D) / (1.5 * C_SR * tg))
    return [x for x in out if x > TOL]


def passivo_weissenbach(pc, larg):
    """Diagrama do passivo do lado escavado POR ESTACA com a largura efetiva de Weißenbach
    (`largura_passivo`): parcela de atrito (σp − 2c'√Kp) × b_e(t) e parcela de c' × min(D, s),
    t = z − z_f. Amostrado em trechos lineares (passo max(H_MIN; H_FRAC·t)) onde b_e < s; onde
    b_e = s o produto já é linear (um trecho). Ver o cabeçalho do módulo (discretização e erro)."""
    if pc.passivo_coesao is None or not pc.phi_camadas:
        raise ValueError("Weißenbach: as pressões precisam da parcela de coesão e do perfil de φ' "
                         "(use pressoes.pressoes).")
    zf, D, s, bp = pc.z_fundo, larg['D'], larg['ativo'], larg['passivo']
    atrito = pc.passivo - pc.passivo_coesao
    coes = pc.passivo_coesao
    # quebras grossas: as do atrito e da coesão, interfaces das camadas, mudança de ramo
    # (b = 0,3·t) e os pontos em que b_e atinge s com cada φ' possível
    zs = set(atrito.quebras()) | set(coes.quebras())
    zs |= {z for z0, z1, _ in pc.phi_camadas for z in (z0, z1)}
    zs.add(zf + D / B_KR)
    for ph in {ph for _, _, ph in pc.phi_camadas}:
        zs |= {zf + tc for tc in _corte_s(larg, ph)}
    z_ini, z_fim = atrito.z_ini, atrito.z_fim
    grossas = []
    for z in sorted(z for z in zs if z_ini - TOL <= z <= z_fim + TOL):
        z = min(max(z, z_ini), z_fim)
        if not grossas or z - grossas[-1] > 1e-7:
            grossas.append(z)
    if z_fim - grossas[-1] > 0:
        grossas.append(z_fim)
    else:
        grossas[-1] = z_fim
    out = []
    for a, b in zip(grossas, grossas[1:]):
        (fa, fb), (ca, cb) = atrito._reta(a, b), coes._reta(a, b)
        if b <= zf + TOL:
            out.append((a, b, (fa + ca) * bp, (fb + cb) * bp))
            continue
        m = (a + b) / 2
        tg = math.tan(math.radians(_phi_min(pc.phi_camadas, zf, m)))
        estreita = D < B_KR * (m - zf)

        def w(z, tg=tg, estreita=estreita):
            tt = z - zf
            if tt <= TOL:
                return bp
            be = D + 1.5 * C_SR * tg * tt                       # ramo largo
            if estreita:                                         # min dos ramos (D-89 hip. 8h)
                be = min(be, 1.25 * (B_KR + C_SR * tg) * math.sqrt(D * tt / B_KR))
            return min(max(be, bp), s)

        if w(a) >= s - TOL:                 # b_e já em s: o produto é linear
            out.append((a, b, fa * s + ca * bp, fb * s + cb * bp))
            continue
        f = lambda z: fa + (fb - fa) * (z - a) / (b - a)
        c = lambda z: ca + (cb - ca) * (z - a) / (b - a)
        z1 = a
        while z1 < b - 1e-12:
            z2 = min(z1 + max(H_MIN, H_FRAC * (z1 - zf)), b)
            if b - z2 < 1e-7:
                z2 = b
            out.append((z1, z2, f(z1) * w(z1) + c(z1) * bp, f(z2) * w(z2) + c(z2) * bp))
            z1 = z2
    return Diagrama(tuple(out))


def por_estaca(pc, larg):
    """`PressoesCortina` por metro → por estaca armada (D-68, D-70, D-89, item 8.10a): ativo
    (contido) e ativo do lado escavado × b_ativo; passivo (escavado) × b_passivo ou, na ESPACADA
    com 'weissenbach', × a largura efetiva b_e(z − z_f) <= s (`passivo_weissenbach`); passivo do
    lado contido × b_passivo (sem ganho 3D, conservador); água do lado contido × b_agua_contido e
    do lado escavado × b_agua_escavado. Os diagramas passam a kN/m por estaca; `largura` guarda as
    larguras (para a conversão por metro e para refazer as pressões nos esforços)."""
    if getattr(pc, 'largura', None) is not None:
        raise ValueError('As pressões já estão por estaca.')
    ba, bp = larg['ativo'], larg['passivo']
    bwc, bwe = larg['agua_contido'], larg['agua_escavado']
    if min(ba, bp, bwc, bwe) <= TOL:
        raise ValueError('Larguras de cálculo devem ser > 0.')
    w3d = larg.get('passivo_3d', 'nenhum') == 'weissenbach'
    hip = list(pc.hipoteses)
    if larg['tipo'] == 'ESPACADA' and w3d:
        hip.append(f'ESPACADA, por estaca armada (D-68, D-89, item 8.10a): ativo (contido, e '
                   f'escavado abaixo do ponto de rotação) e água líquida (u_c − u_e) na largura '
                   f's = {larg["s"]:.3f} m; passivo do lado escavado na LARGURA EFETIVA DE '
                   f'WEISSENBACH b_e(t) (t abaixo do fundo de cálculo; b = D = {larg["D"]:.3f} m: '
                   "b >= 0,3·t → b + 0,9·tg φ'·t; b < 0,3·t → o menor entre esse e "
                   "1,25·(0,30 + 0,60·tg φ')·√(b·t/0,3); φ' = 0 → sem ganho), "
                   "limitada a s, só na parcela de atrito (c' em D); passivo do lado contido abaixo "
                   'do ponto de rotação em D, sem ganho (conservador). Decisão do engenheiro em '
                   f'2026-10-27. Fonte: {FONTE_WEISSENBACH}.')
    elif larg['tipo'] == 'ESPACADA':
        hip.append(f'ESPACADA, por estaca armada (D-68, D-89): ativo (contido, e escavado abaixo do '
                   f'ponto de rotação) e água líquida (u_c − u_e) na largura s = {larg["s"]:.3f} m; '
                   f'passivo (escavado, e contido abaixo do ponto de rotação) na largura '
                   f'{bp:.3f} m (D, sem ganho tridimensional'
                   + (f'; limitado a s porque s < D = {larg["D"]:.3f} m' if larg.get('passivo_limitado')
                      else '') + '; conservador; Bowles, cap. 13).')
    else:
        hip.append(f'{larg["tipo"]}, por estaca armada: largura {ba:.3f} m nos dois lados '
                   f'({"2·s, primárias fora da resistência — D-70" if larg["tipo"] == "SECANTE" else "s"}); '
                   f'a ficha é a mesma do cálculo por metro.')
    mul = lambda d, k: None if d is None else d * k
    passivo = passivo_weissenbach(pc, larg) if w3d else pc.passivo * bp
    return replace(pc, ativo=pc.ativo * ba, passivo=passivo,
                   u_contido=pc.u_contido * bwc, u_escavado=pc.u_escavado * bwe,
                   passivo_contido=mul(pc.passivo_contido, bp),
                   ativo_escavado=mul(pc.ativo_escavado, ba),
                   passivo_coesao=mul(pc.passivo_coesao, bp),
                   hipoteses=tuple(hip), largura=dict(larg))


def por_metro(valor, larg):
    """Valor por estaca armada → por metro de cortina: ÷ espaçamento entre armadas (s; SECANTE
    2·s). `larg` None (já por metro): devolve o próprio valor. Aceita número ou `Diagrama`."""
    if valor is None or larg is None:
        return valor
    return valor * (1. / larg['espacamento_armadas'])

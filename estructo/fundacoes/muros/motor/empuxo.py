"""Empuxo ativo de Rankine e de Coulomb com sobrecarga (item 4.1) — cálculo puro, sem Streamlit.

Unidades: kN, m, kPa, graus (as funções de coeficiente e de diagrama são homogêneas: com γ em
pcf e H em ft o empuxo sai em lb/ft — usado nos testes com exemplos publicados em unidades US).

Referências:
- Rankine (1857); Das, B. M., *Principles of Foundation Engineering*, 7ª ed. (Cengage, 2011),
  cap. 7 (pressão lateral de terra: Rankine com terrapleno inclinado, Coulomb, sobrecarga,
  coesão e fenda de tração) e cap. 8 (muros de arrimo: plano vertical virtual pelo fim do
  talão para muros de flexão; Coulomb na face do muro de gravidade, Exemplo 8.2);
- Bowles, J. E., *Foundation Analysis and Design* (McGraw-Hill), cap. de pressão lateral de
  terra (tabela de Ka de Rankine para terrapleno inclinado; fórmula geral de Coulomb);
- Moliterno, A., *Caderno de Muros de Arrimo* (Blucher) e Marchetti, O., *Muros de Arrimo*
  (Blucher): empuxo no plano vertical pelo fim da sapata nos muros de flexão;
- NBR 11682 (estruturas de contenção): o empuxo ativo é ação permanente das verificações de
  estabilidade; o método (Rankine/Coulomb) é escolha do projetista (Critérios de cálculo).

Convenções (murocalc/project.py, murocalc/secao.py):
- seção: x horizontal apontando para o aterro, y vertical para cima, origem na aresta inferior
  da base do lado externo; alturas (h_solo, NA) a partir da face inferior da base (D-01);
- ângulos (graus): φ' atrito interno; δ atrito solo-muro; β inclinação do terrapleno (> 0 sobe
  para o lado do aterro); θ inclinação do plano de empuxo com a VERTICAL, convenção de Das:
  θ > 0 quando o plano, subindo, se afasta do aterro (o pé do plano fica mais para dentro do
  aterro que o topo — é a face do aterro do fuste trapezoidal de secao.py, D-08);
- diagrama: z = profundidade VERTICAL a partir do topo do plano de empuxo; σ(z) = pressão por
  unidade de altura vertical (kPa), de modo que E = ∫σ dz (forma de Das: Pa = ½·Ka·γ·H²);
  σ atua com inclinação ω abaixo da horizontal, empurrando o muro para fora do aterro (−x) e
  para baixo (−y): σh = σ·cos ω, σv = σ·sin ω;
- momentos em torno da origem (aresta externa inferior da base), estabilizantes positivos:
  Eh tomba (M = −Eh·y), Ev estabiliza (M = +Ev·x).

Plano de empuxo por tipologia e método (`plano_empuxo`; hipóteses em docs/DUVIDAS.md D-28):

    L-INT (Rankine ou Coulomb)          L-EXT Rankine            L-EXT Coulomb
           terrapleno β                     terrapleno β              terrapleno β
        ________/ ← y_s(B) = H'          ____/ ← H'               ____/
       |   |   /:                       |  /:                    |  /
       |   |  / :  plano virtual         | / :  plano virtual     | /  face real (da base do
       |   | /  :  vertical x = B        |/  :  vertical x = B    |/   pé (B,0) ao ponto da face
       |   |/   :  (Das cap. 8)          |   :  pelo pé da face   |    na cota h_solo); θ ≥ 0
    ___|   |____:                    ____|   :                ____|
    |____________|                   |_______|                |_______|
    0            B                   0       B                0       B

- Rankine (L-INT e L-EXT): plano vertical x = B, de y = 0 até a superfície, altura
      H' = h_solo + (B − x_s)·tg β,   x_s = x da face do aterro do fuste na cota max(h_solo, h)
  (o terrapleno parte da face do fuste na cota h_solo e sobe com tg β até x = B — D-09 e
  secao.poligonos_solo). Inclinação do empuxo: ω = β no plano virtual solo-solo (L-INT; Das,
  cap. 8: Pv = Pa·sen β, Ph = Pa·cos β); em L-EXT o plano é a própria face (ou passa pelo pé
  dela) e o atrito mobilizável é δ: ω = min(β, δ) (conservador: menor Ev, maior Eh — D-28).
- Coulomb L-EXT: face real do aterro, do pé (B, 0) ao ponto da face na cota h_solo; θ = 0 no
  fuste prismático, θ = atan((B − x_face(h_solo))/h_solo) no trapezoidal (reta que liga o pé ao
  topo do contato; a cunha de solo entre essa reta e a face inclinada é desprezada como peso,
  D-08); δ do usuário; ω = θ + δ (Das, Exemplo 8.2: Ph = Pa·cos(θ + δ)).
- Coulomb L-INT: plano virtual vertical x = B (θ = 0) como no Rankine, com
  δ_plano = min(δ, β) — atrito solo-solo não maior que o do terrapleno (conservador; com
  δ_plano = β o Coulomb reproduz exatamente o Rankine — D-28).

Sobrecarga uniforme q (kPa) por unidade de área em PROJEÇÃO HORIZONTAL, cobrindo todo o
terrapleno. Equivale a uma camada de solo de altura vertical h_eq = q/γ (Das, cap. 7,
"surcharge"); no plano de empuxo vira a parcela uniforme
      σ_q = Ka·q_eq,  q_eq = q·cos β·cos θ / cos(θ − β)
(cunha de Coulomb com a carga q·(projeção horizontal do topo da cunha): a razão carga/peso não
depende do ângulo de ruptura, logo Pa = Ka·(½γH² + q_eq·H) — Das, cap. 7, γ_eq = γ +
[sen β_D / sen(β_D + α)]·(2q/H)·cos α, com β_D = 90° − θ e α = β). Com θ = 0: q_eq = q
(plano vertical, Rankine ou Coulomb): σ_q = Ka·q.

Coesão c' (só Rankine com β = 0; opção `coesao=True`): σ = Ka·(γz + q) − 2c'·√Ka (Das, cap. 7,
Rankine em solo c'–φ'), sem tração: σ = 0 acima da fenda de tração
      z_c = (2c'/√Ka − q)/γ    (= 2c'/(γ·√Ka) sem sobrecarga).
PADRÃO: coesão DESPREZADA (c' = 0 no empuxo) — conservador; a fenda pode encher de água e a
coesão do aterro compactado não é garantida ao longo da vida útil (docs/DUVIDAS.md D-28).

Água (item 4.2; Das, cap. 7, "Rankine active pressure — submerged backfill"; Murthy,
*Geotechnical Engineering*, Marcel Dekker, 2003, cap. 11, Exemplos 11.2, 11.3 e 11.9):
- NA `nivel_agua` = altura do NA acima do pé do plano de empuxo (= acima da face inferior da
  base, D-01; o pé do plano está sempre em y = 0). Abaixo do NA o solo pesa γ' = γsat − γw na
  tensão vertical EFETIVA σ'v; o empuxo do solo é Ka·σ'v (Ka sobre a efetiva) e a pressão da
  água u = γw·(z − z_w) é somada SEM Ka (parcela separada `agua`).
- γw = 10 kN/m³ (padrão, `GAMMA_W`): peso específico da água adotado no Brasil (NBR 6120:2019,
  pesos específicos de materiais: água 10 kN/m³). Os livros estrangeiros usam 9,81 kN/m³ — os
  testes passam `gamma_w=9.81` para reproduzi-los. 10 é a favor da segurança: a pressão total
  Ka·γ'·z + γw·z cresce com γw porque (1 − Ka) > 0 (docs/DUVIDAS.md D-29).
- A água age normal ao plano (sem atrito): no plano vertical é horizontal; na face inclinada
  (θ ≠ 0) a resultante tem componente vertical para baixo Uv = Uh·tg θ (água sobre a face).
- Fenda de tração com coesão: com `agua_na_fenda=True` (padrão, conservador — D-29) a fenda
  aberta a partir da superfície fica cheia d'água: u = γw·z de 0 a z_c (horizontal).

Camadas (item 4.2; Das, cap. 7, "Rankine active pressure — layered backfill"; Murthy, Ex.
11.11): lista do topo para baixo {thickness, gamma, gamma_sat, phi, c}; Ka próprio por camada
(Rankine: ka_rankine(φ'_k, β); Coulomb: ka_coulomb(φ'_k, δ, β, θ) — aproximação usual, a cunha de
Coulomb não tem solução fechada em solo estratificado — D-29). σ'v é contínua na interface e a
pressão Ka_k·σ'v é DESCONTÍNUA: o diagrama tem dois pontos com o mesmo z (o de cima e o de
baixo). Na função de baixo nível a última camada vai até o pé do plano (H); na seção
(`empuxo_secao`) as espessuras são medidas na face do fuste a partir de h_solo (interfaces
horizontais; soma = h_solo, validado em project.py) e a parte do plano acima de h_solo (terrapleno
inclinado) pertence à 1ª camada.

Subpressão sob a base (`subpressao_base`): preparada aqui, usada na estabilidade (item 4.4).
NA de cálculo em função da drenagem (`na_de_calculo`): regra conservadora de D-13.
"""
import math

from estructo.fundacoes.muros.motor import unidades as _U  # item 8.78b: textos no sistema da tela

METODOS = ('Rankine', 'Coulomb')
_TOL = 1e-12
# peso específico da água (kN/m³): 10 — NBR 6120:2019 (pesos específicos de materiais); D-29
GAMMA_W = 10.


def _rad(g):
    return math.radians(g)


# ----------------------------------------------------------------------------- coeficientes
def ka_rankine(phi, beta=0.):
    """Ka de Rankine para terrapleno inclinado β, empuxo paralelo ao terrapleno, no plano vertical
    (Das, Principles of Foundation Engineering, 7ª ed., cap. 7; Bowles, Foundation Analysis and
    Design, tabela de Ka de Rankine para terrapleno inclinado):
        Ka = cos β · (cos β − √(cos²β − cos²φ')) / (cos β + √(cos²β − cos²φ'))
    β = 0: Ka = (1 − sen φ')/(1 + sen φ') = tg²(45° − φ'/2). Exige 0 <= β <= φ' < 90°."""
    if not 0 <= phi < 90:
        raise ValueError("φ' deve estar em [0°, 90°).")
    if not 0 <= beta <= phi + 1e-9:
        raise ValueError("Rankine: a inclinação do terrapleno β deve estar entre 0 e φ'.")
    cb, cf = math.cos(_rad(beta)), math.cos(_rad(phi))
    raiz = math.sqrt(max(cb * cb - cf * cf, 0.))
    return cb * (cb - raiz) / (cb + raiz)


def ka_coulomb(phi, delta=0., beta=0., theta=0.):
    """Ka de Coulomb (cunha plana com atrito solo-muro δ), forma de Das (Principles of Foundation
    Engineering, 7ª ed., cap. 7, "Coulomb's active pressure"; mesma expressão em Bowles com o
    ângulo da face medido da horizontal = 90° − θ):
        Ka = cos²(φ' − θ) / { cos²θ · cos(δ + θ) ·
             [1 + √( sen(δ + φ')·sen(φ' − β) / (cos(δ + θ)·cos(θ − β)) )]² }
    θ = inclinação da face com a vertical (convenção do módulo); β = terrapleno.
    θ = δ = β = 0: Ka = tg²(45° − φ'/2). θ = 0 e δ = β: igual ao Rankine com β."""
    if not 0 <= phi < 90:
        raise ValueError("φ' deve estar em [0°, 90°).")
    if not 0 <= delta <= phi + 1e-9:
        raise ValueError("Coulomb: δ deve estar entre 0 e φ'.")
    if not 0 <= beta <= phi + 1e-9:
        raise ValueError("Coulomb: a inclinação do terrapleno β deve estar entre 0 e φ'.")
    if not -45 < theta < 60:
        raise ValueError('Coulomb: inclinação da face θ fora do domínio usual (−45° a 60°).')
    f, d, b, t = (_rad(v) for v in (phi, delta, beta, theta))
    cdt = math.cos(d + t)
    if cdt <= 0:
        raise ValueError('Coulomb: δ + θ deve ser menor que 90°.')
    raiz = math.sqrt(max(math.sin(d + f) * math.sin(f - b), 0.) / (cdt * math.cos(t - b)))
    return math.cos(f - t) ** 2 / (math.cos(t) ** 2 * cdt * (1. + raiz) ** 2)


def sobrecarga_equivalente(q, beta=0., theta=0.):
    """q_eq (kPa) que, multiplicada por Ka, dá a pressão uniforme da sobrecarga q (por área em
    projeção horizontal) no plano de empuxo (cabeçalho do módulo; Das, cap. 7):
        q_eq = q·cos β·cos θ / cos(θ − β)       (θ = 0: q_eq = q)."""
    if q < 0:
        raise ValueError('A sobrecarga q deve ser >= 0.')
    b, t = _rad(beta), _rad(theta)
    return q * math.cos(b) * math.cos(t) / math.cos(t - b)


def profundidade_fenda(gamma, ka, c, q=0.):
    """Profundidade da fenda de tração z_c (m) do Rankine em solo c'–φ' (Das, cap. 7):
    σ(z) = Ka·(γz + q) − 2c'·√Ka = 0  →  z_c = (2c'/√Ka − q)/γ, nunca negativa."""
    if c <= 0:
        return 0.
    return max((2. * c / math.sqrt(ka) - q) / gamma, 0.)



# ----------------------------------------------------------------------------- diagrama
def _integrar(pontos):
    """Resultante e profundidade do centro de pressão de um diagrama linear por trechos
    [(z, σ)], z não decrescente (pontos duplos nas descontinuidades têm Δz = 0): em cada trapézio
    F = (σ₁ + σ₂)/2·Δz, centroide a Δz·(σ₁ + 2σ₂)/(3(σ₁ + σ₂)) abaixo de z₁ (Beer & Johnston,
    centroide do trapézio)."""
    E = Mz = 0.
    for (z1, s1), (z2, s2) in zip(pontos, pontos[1:]):
        dz = z2 - z1
        F = (s1 + s2) / 2. * dz
        if F > 0:
            Mz += F * (z1 + dz * (s1 + 2. * s2) / (3. * (s1 + s2)))
        E += F
    return E, (Mz / E if E > 0 else 0.)


def _camadas_no_plano(H, gamma, gamma_sat, phi, c, camadas):
    """[{z0, z1, gamma, gamma_sat, phi, c}] ao longo do plano (z do topo). Sem camadas: uma só,
    com os dados homogêneos. Com camadas: espessuras em sequência; a última vai até H."""
    if not camadas:
        return [dict(z0=0., z1=H, gamma=gamma, gamma_sat=gamma_sat, phi=phi, c=c)]
    out, z = [], 0.
    for i, k in enumerate(camadas):
        if z >= H - _TOL:
            break
        z1 = H if i == len(camadas) - 1 else min(z + k['thickness'], H)
        if k['thickness'] <= 0 and i < len(camadas) - 1:
            raise ValueError('Camadas: espessura deve ser > 0.')
        out.append(dict(z0=z, z1=z1, gamma=k['gamma'], gamma_sat=k.get('gamma_sat'),
                        phi=k['phi'], c=k.get('c') or 0.))
        z = z1
    return out


def empuxo_ativo(gamma, phi, H, q=0., metodo='Rankine', beta=0., delta=0., theta=0.,
                 inclinacao=None, c=0., coesao=False, nivel_agua=None, gamma_sat=None,
                 gamma_w=None, camadas=None, agua_na_fenda=True, mefp=0.):
    """Empuxo ativo num plano de altura vertical H, com sobrecarga uniforme q, NA e camadas.

    metodo 'Rankine': plano vertical (θ = 0), Ka = ka_rankine(φ', β), inclinação padrão ω = β.
    metodo 'Coulomb': Ka = ka_coulomb(φ', δ, β, θ), inclinação padrão ω = θ + δ (Das, Ex. 8.2).
    `inclinacao` (graus) substitui ω (ex. L-EXT Rankine: min(β, δ) — D-28).
    coesao=True: considera c' (só Rankine com β = 0) com fenda de tração; agua_na_fenda=True
    (padrão) enche a fenda d'água (D-29); agua_na_fenda='nao_drenadas' (item 8.74, D-206, a regra
    da cortina, D-163) só a enche nas camadas com φ' = 0, a partir do topo da primeira delas.
    mefp (kPa/m; item 8.74, D-206): pressão mínima de fluido equivalente k_min·z nas camadas com
    c' > 0, em envoltória ponto a ponto com o solo e a água na fenda: σa + u_fenda = máx[σa,ef +
    u_fenda; k_min·z] (CIRIA C580; a mesma da cortina, D-76, D-144); 0 = sem.
    nivel_agua: altura do NA acima do pé do plano (0 <= NA <= H); exige γsat (da camada).
    gamma_w: peso específico da água (padrão GAMMA_W = 10 kN/m³; D-29).
    camadas: [{thickness, gamma, gamma_sat, phi, c}] do topo para baixo (a última vai até H);
    se informadas, substituem gamma, gamma_sat, phi e c.

    Devolve dict: metodo, Ka (da 1ª camada), Ka_camadas, H, beta, delta, theta, inclinacao (ω),
    q, q_eq, c, coesao, z_c (fenda a partir da superfície), nivel_agua, z_w (profundidade do NA),
    gamma_w;
    pontos [{z, sigma, sigma_h, sigma_v}] — empuxo do SOLO (efetivo), com pontos duplos nas
    descontinuidades; E, Eh, Ev, z_ap, y_ap (= H − z_ap) do solo;
    agua: {pontos [{z, u}], U, Uh, Uv, z_ap, y_ap} (U = 0 sem NA nem fenda d'água);
    total: {Eh, Ev, y_ap (altura da resultante HORIZONTAL acima do pé)};
    parcelas {solo, sobrecarga} e reducao_coesao só para solo homogêneo seco (senão None); parcelas_gerais {solo,
    sobrecarga} (E e y acima do pé) também com NA e camadas, sem coesão no empuxo (senão None) — item 8.65."""
    if metodo not in METODOS:
        raise ValueError('Método de empuxo deve ser Rankine ou Coulomb.')
    if H <= 0:
        raise ValueError('Empuxo: exige H > 0.')
    if q < 0 or c < 0:
        raise ValueError('Empuxo: exige q >= 0 e c >= 0.')
    gw = GAMMA_W if gamma_w is None else gamma_w
    if metodo == 'Rankine' and abs(theta) > 1e-9:
        raise ValueError('Rankine: o plano de empuxo é vertical (θ = 0); use Coulomb na face '
                         'inclinada.')
    cam = _camadas_no_plano(H, gamma, gamma_sat, phi, c, camadas)
    for k in cam:
        if not k['gamma'] > 0:
            raise ValueError('Empuxo: exige γ > 0.')
        k['Ka'] = (ka_rankine(k['phi'], beta) if metodo == 'Rankine'
                   else ka_coulomb(k['phi'], delta, beta, theta))
    if metodo == 'Rankine':
        omega = beta if inclinacao is None else inclinacao
    else:
        omega = theta + delta if inclinacao is None else inclinacao
    usa_c = coesao and any(k['c'] > 0 for k in cam)
    if usa_c and (metodo != 'Rankine' or abs(beta) > 1e-9):
        raise ValueError("Coesão no empuxo só está implementada para Rankine com terrapleno "
                         "horizontal (β = 0); use coesão desprezada (padrão, conservador — D-28).")
    # NA: z_w = profundidade do NA a partir do topo do plano
    if nivel_agua is not None:
        if not -1e-9 <= nivel_agua <= H + 1e-9:
            raise ValueError("O nível d'água deve ficar entre o pé e o topo do plano de empuxo.")
        z_w = H - min(max(nivel_agua, 0.), H)
        if H - z_w <= _TOL:                     # NA no pé do plano (D-2750): sem camada submersa de espessura nula, que
            z_w = H                             # tirava o último ponto do diagrama e exigia γsat sem haver água
        for k in cam:
            if k['z1'] > z_w + _TOL and not (k['gamma_sat'] or 0) > 0:
                raise ValueError("Abaixo do nível d'água informe γsat (da camada).")
            if k['gamma_sat'] is not None and k['z1'] > z_w + _TOL and k['gamma_sat'] <= gw:
                raise ValueError('γsat deve ser maior que γw (γ\' = γsat − γw > 0).')
    else:
        z_w = math.inf
    q_eq = sobrecarga_equivalente(q, beta, theta)

    # pontos de quebra: interfaces e NA; σ'v linear entre eles
    # Das, cap. 7: σ'v = q + Σγ·Δz (γ acima do NA, γ' = γsat − γw abaixo); σ'a = Ka·σ'v − 2c'√Ka
    pts = []
    sv = q_eq                                   # σ'v no topo do trecho corrente
    for k in cam:
        sub = [k['z0']] + ([z_w] if k['z0'] < z_w < k['z1'] else []) + [k['z1']]
        ka, ck = k['Ka'], (k['c'] if usa_c else 0.)
        red = 2. * ck * math.sqrt(ka)
        for za, zb in zip(sub, sub[1:]):
            g = k['gamma'] if za < z_w - _TOL else k['gamma_sat'] - gw
            sa, sb = ka * sv - red, ka * (sv + g * (zb - za)) - red
            seg = [(za, sa)]
            if sa * sb < 0:                     # cruza zero: fenda de tração (Das, cap. 7)
                seg.append((za + (zb - za) * sa / (sa - sb), 0.))
            seg.append((zb, sb))
            pts += [(z, max(s, 0.)) for z, s in seg]
            sv += g * (zb - za)
    # remove duplicatas consecutivas idênticas (mesmo z e mesmo σ)
    lim = [pts[0]]
    for p in pts[1:]:
        if abs(p[0] - lim[-1][0]) > _TOL or abs(p[1] - lim[-1][1]) > 1e-12:
            lim.append(p)
    pts = lim
    E, z_ap = _integrar(pts)
    w = _rad(omega)

    # fenda de tração a partir da superfície (primeiro trecho com σ = 0)
    zc = 0.
    if usa_c:
        for (z1, s1), (z2, s2) in zip(pts, pts[1:]):
            if s1 > 0 or s2 > 0:
                break
            zc = z2
    # água: γw·(z − z_w) abaixo do NA (Das, cap. 7); com fenda cheia d'água (D-29), γw·z de 0
    # a z_c — só quando o NA está abaixo do fundo da fenda (NA dentro da fenda: vale o NA)
    agua = []
    if usa_c and agua_na_fenda == 'nao_drenadas':
        # item 8.74 (D-206; a regra da cortina, D-163): água só nas zonas de tração dentro das camadas com φ' = 0, a partir
        # do topo de cada uma; as zonas vêm do diagrama SEM a sobrecarga (a fenda maior — a q pode faltar; revisão do 8.74)
        pts0 = pts if q_eq <= 0 else empuxo_ativo(gamma, phi, H, 0., metodo, beta, delta, theta, inclinacao, c, True,
                                                  None, gamma_sat, gamma_w, camadas, False)['pontos']
        pts0 = [(x['z'], x['sigma']) for x in pts0] if q_eq > 0 else pts0
        zonas, z_ini = [], None
        for (za, sa), (zb, sb) in zip(pts0, pts0[1:]):
            nulo = sa <= 1e-12 and sb <= 1e-12 and zb - za > _TOL
            if nulo and z_ini is None:
                z_ini = za
            if not nulo and z_ini is not None and zb - za > _TOL:
                zonas.append((z_ini, za))
                z_ini = None
        if z_ini is not None:
            zonas.append((z_ini, pts0[-1][0]))
        for k in cam:
            if k['phi'] > 0.:
                continue
            for a, b in zonas:
                a2, b2 = max(a, k['z0']), min(b, k['z1'], z_w)
                if b2 - a2 > _TOL:
                    agua += ([(0., 0.)] if not agua and a2 > _TOL else []) + [(a2, 0.), (b2, gw * (b2 - a2)), (b2, 0.)]
    elif usa_c and agua_na_fenda and zc > _TOL and z_w >= zc - _TOL:
        agua = [(0., 0.), (zc, gw * zc), (zc, 0.)]
    if usa_c and mefp and mefp > 0:
        pts = _envoltoria_mefp(pts, cam, float(mefp), agua)
        lim = [pts[0]]
        for p in pts[1:]:
            if abs(p[0] - lim[-1][0]) > _TOL or abs(p[1] - lim[-1][1]) > 1e-12:
                lim.append(p)
        pts = lim
        E, z_ap = _integrar(pts)
    if z_w < H - _TOL:
        agua += ([] if agua else [(0., 0.)]) + [(z_w, 0.), (H, gw * (H - z_w))]
    U, zu = _integrar(agua) if agua else (0., 0.)
    tt = math.tan(_rad(theta))
    Uh, Uv = U, U * tt                          # água normal ao plano (sem atrito)
    Eh, Ev = E * math.cos(w), E * math.sin(w)
    Ht = Eh + Uh
    y_tot = ((Eh * (H - z_ap) + Uh * (H - zu)) / Ht) if Ht > 0 else 0.

    homog_seco = not camadas and z_w == math.inf
    ka0 = cam[0]['Ka']
    # item 8.65: Es e Eq também com NA e camadas (sem coesão no empuxo): a sobrecarga soma Ka_i·q em cada camada (σ'v = q +
    # Σγ·Δz, Das, cap. 7), constante na camada; Es = E − Eq, com o momento de E em torno do pé. Só para o desenho e a tela
    gerais = None
    if not usa_c:
        Eq_g = sum(k['Ka'] * q_eq * (min(k['z1'], H) - k['z0']) for k in cam if k['z0'] < H)
        Mq = sum(k['Ka'] * q_eq * (min(k['z1'], H) ** 2 - k['z0'] ** 2) / 2. for k in cam if k['z0'] < H)  # em torno do topo
        Es_g = E - Eq_g
        y_q = H - Mq / Eq_g if Eq_g > 0 else 0.
        y_s = (E * (H - z_ap) - Eq_g * y_q) / Es_g if Es_g > 1e-12 else 0.
        gerais = dict(solo=dict(E=Es_g, y=y_s), sobrecarga=dict(E=Eq_g, y=y_q))
    E_s, E_q = ka0 * cam[0]['gamma'] * H * H / 2., ka0 * q_eq * H
    return dict(
        metodo=metodo, Ka=ka0, Ka_camadas=[k['Ka'] for k in cam], H=H, beta=beta, delta=delta,
        theta=theta, inclinacao=omega, q=q, q_eq=q_eq, c=c, coesao=usa_c, z_c=zc,
        nivel_agua=nivel_agua, z_w=(z_w if z_w != math.inf else None), gamma_w=gw,
        pontos=[dict(z=z, sigma=s, sigma_h=s * math.cos(w), sigma_v=s * math.sin(w)) for z, s in pts],
        E=E, Eh=Eh, Ev=Ev, z_ap=z_ap, y_ap=H - z_ap,
        agua=dict(pontos=[dict(z=z, u=u) for z, u in agua], U=U, Uh=Uh, Uv=Uv, z_ap=zu,
                  y_ap=(H - zu) if U > 0 else 0.),
        total=dict(Eh=Ht, Ev=Ev + Uv, y_ap=y_tot),
        parcelas=(dict(solo=dict(E=E_s, y=H / 3.), sobrecarga=dict(E=E_q, y=H / 2.))
                  if homog_seco else None),
        reducao_coesao=(E - E_s - E_q) if homog_seco else None,
        parcelas_gerais=gerais)


def _u_em(agua, z):
    """u (kPa) da fenda à profundidade z (diagrama [(z, u)] com pontos duplos; 0 fora)."""
    for (z1, u1), (z2, u2) in zip(agua, agua[1:]):
        if z1 - _TOL <= z <= z2 + _TOL and z2 - z1 > _TOL:
            return u1 + (u2 - u1) * (z - z1) / (z2 - z1)
    return 0.


def _envoltoria_mefp(pts, cam, kmin, agua):
    """Item 8.74 (D-206): σ = máx(σ; k_min·z − u_fenda) nas camadas com c' > 0, ponto a ponto, com o cruzamento inserido
    em cada trecho linear e pontos duplos onde o limite salta (fim da coluna d'água da fenda; revisão do 8.74)."""
    quebras = sorted({z for z, _ in agua} | {k['z0'] for k in cam} | {k['z1'] for k in cam})
    base = [pts[0]]
    for (z1, s1), (z2, s2) in zip(pts, pts[1:]):
        for zq in quebras:
            if z1 + _TOL < zq < z2 - _TOL:
                base.append((zq, s1 + (s2 - s1) * (zq - z1) / (z2 - z1)))
        base.append((z2, s2))
    out = []
    for (z1, s1), (z2, s2) in zip(base, base[1:]):
        if z2 - z1 <= _TOL:                      # salto vertical do diagrama: os dois pontos ficam
            continue
        zm = (z1 + z2) / 2.
        k = next(x for x in cam if x['z0'] - _TOL <= zm <= x['z1'] + _TOL)
        if not k['c'] > 0:
            out += [(z1, s1), (z2, s2)]
            continue
        u1, u2 = _u_em(agua, z1 + 1e-9), _u_em(agua, z2 - 1e-9)     # u da fenda, linear dentro do trecho
        l1, l2 = kmin * z1 - u1, kmin * z2 - u2
        d1, d2 = s1 - l1, s2 - l2
        out.append((z1, max(s1, l1)))
        if d1 * d2 < -1e-18:
            zx = z1 + (z2 - z1) * d1 / (d1 - d2)
            out.append((zx, s1 + (s2 - s1) * (zx - z1) / (z2 - z1)))
        out.append((z2, max(s2, l2)))
    return out


# ----------------------------------------------------------------------------- subpressão
def subpressao_base(B, na_tardoz, na_frente=None, gamma_w=None, distribuicao='linear'):
    """Subpressão (kPa) na face inferior da base, de x = 0 (ponta, lado livre) a x = B (lado do
    aterro); usada na estabilidade (item 4.4). Alturas de NA medidas acima da face inferior da
    base (D-01). Pressões nas bordas: u_B = γw·max(na_tardoz, 0), u_0 = γw·max(na_frente, 0)
    (None = sem água à frente → u_0 = 0).
    distribuicao 'linear' (padrão): variação linear entre as bordas (perda de carga uniforme sob
    a base — Das, cap. de muros de arrimo/barragens de gravidade; Bowles): sem NA à frente fica
    TRIANGULAR de u_B a 0; com NA à frente, trapezoidal.
    'retangular': u = max(u_0, u_B) em toda a base (base sobre camada impermeável, sem saída na
    ponta) — mais conservadora; escolha final no item 4.4 (D-29).
    Devolve {pontos [(x, u)], U (kN/m, para cima), x_ap (m, a partir de x = 0), u_0, u_B}."""
    gw = GAMMA_W if gamma_w is None else gamma_w
    uB = gw * max(na_tardoz or 0., 0.)
    u0 = gw * max(na_frente or 0., 0.)
    if distribuicao == 'retangular':
        u0 = uB = max(u0, uB)
    elif distribuicao != 'linear':
        raise ValueError("Subpressão: distribuição 'linear' ou 'retangular'.")
    U = (u0 + uB) / 2. * B
    # centroide do trapézio a partir de x = 0 (Beer & Johnston)
    x = B * (u0 + 2. * uB) / (3. * (u0 + uB)) if U > 0 else B / 2.
    return dict(pontos=[(0., u0), (B, uB)], U=U, x_ap=x, u_0=u0, u_B=uB)


# ----------------------------------------------------------------------------- NA de cálculo
def drenagem_efetiva(segment):
    """Drenagem considerada eficaz para rebaixar o NA (D-13): dreno no tardoz ligado E ao menos
    uma saída (barbacãs ou dreno de fundo) ligada."""
    d = segment['drainage']
    return bool(d['back_drain']['enabled']
                and (d['weep_holes']['enabled'] or d['bottom_drain']['enabled']))


def na_de_calculo(segment):
    """NA de cálculo (m acima da face inferior da base) e o motivo — regra CONSERVADORA de
    docs/DUVIDAS.md D-13 (a confirmar pelo engenheiro):
    - drenagem eficaz (`drenagem_efetiva`): vale o NA informado em Solo e cargas (ou nenhum);
    - sem drenagem eficaz (sem dreno no tardoz, ou sem barbacãs e sem dreno de fundo): o aterro
      pode saturar — NA = h_solo, mesmo que o usuário tenha informado NA mais baixo ou nenhum
      (em `empuxo_secao` NA >= h_solo = terrapleno saturado até o topo do plano H', β > 0).
    Devolve (na | None, motivo)."""
    so = segment['soil']
    na = so.get('water_level')
    if drenagem_efetiva(segment):
        return na, ('NA informado (drenagem eficaz)' if na is not None
                    else 'sem NA (drenagem eficaz e NA não informado)')
    return so['h_soil'], ('sem drenagem eficaz (dreno no tardoz com barbacãs ou dreno de fundo): '
                          'NA = h solo, aterro saturado — D-13')


# ----------------------------------------------------------------------------- seção do trecho
def _x_face(section, y):
    """x da face do aterro do fuste na cota y, limitada ao fuste (h <= y <= h_muro); abaixo do
    topo da base vale o pé do fuste (a + t_base). Interpolação linear de secao.x_face_aterro
    (hipótese D-08: só a face do aterro é inclinada)."""
    H, tt, tb, hb, a = (section[k] for k in ('wall_height', 't_top', 't_base', 'base_height', 'a'))
    y = min(max(y, hb), H)
    return a + tb - (tb - tt) * (y - hb) / (H - hb)


def plano_empuxo(section, typology, soil, metodo, prolongamento=0.):
    """Plano onde o empuxo ativo é calculado (ver o cabeçalho e D-28). Devolve dict:
    tipo ('virtual' | 'face'), descricao, x_pe, y_pe (= 0), x_topo, y_topo, H (altura vertical),
    theta (graus, convenção de Das), beta, delta (δ usado no Ka), inclinacao (ω, graus).
    `prolongamento` (m, item 4.4a, D-31): o pé do plano desce até y = −prolongamento (fundo do
    dente de deslizamento) — H cresce desse valor; no Coulomb do L-EXT a reta passa a ligar
    (B, −prolongamento) ao ponto da face na cota h_solo. 0 (padrão) = plano do 4.1."""
    if prolongamento < 0:
        raise ValueError('O prolongamento do plano de empuxo deve ser >= 0.')
    dp = float(prolongamento)
    if metodo not in METODOS:
        raise ValueError('Método de empuxo deve ser Rankine ou Coulomb.')
    if typology not in ('L-INT', 'L-EXT'):
        raise ValueError('Tipologia deve ser L-INT ou L-EXT.')
    B = section['B']
    hs, beta, delta = soil['h_soil'], soil.get('beta') or 0., soil.get('delta') or 0.
    # terrapleno: parte da face do fuste na cota h_solo e sobe com tg β (D-09, secao.py)
    x_s = _x_face(section, hs)
    y_B = hs + (B - x_s) * math.tan(_rad(beta))
    if metodo == 'Coulomb' and typology == 'L-EXT':
        x_t = x_s if hs > section['base_height'] else B
        theta = math.degrees(math.atan2(B - x_t, hs + dp))
        return dict(tipo='face', descricao='face do aterro do fuste (Coulomb, δ do usuário)',
                    x_pe=B, y_pe=-dp, x_topo=x_t, y_topo=hs, H=hs + dp, theta=theta, beta=beta,
                    delta=delta, inclinacao=theta + delta)
    if metodo == 'Rankine':
        omega = beta if typology == 'L-INT' else min(beta, delta)
        d_calc = omega
        desc = ('plano vertical virtual pelo fim do talão (Rankine, empuxo paralelo ao terrapleno)'
                if typology == 'L-INT' else
                'plano vertical pelo pé da face do aterro (Rankine, inclinação min(β, δ))')
    else:
        d_calc = min(delta, beta)
        omega = d_calc
        desc = 'plano vertical virtual pelo fim do talão (Coulomb, δ = min(δ, β))'
    if dp > 0:
        desc += f', prolongado até o fundo do dente (y = −{dp:g} m)'
    return dict(tipo='virtual' if typology == 'L-INT' else 'face', descricao=desc, x_pe=B,
                y_pe=-dp, x_topo=B, y_topo=y_B, H=y_B + dp, theta=0., beta=beta, delta=d_calc,
                inclinacao=omega)




_DO_SOLO = object()


def camadas_no_plano(soil, H, prolongamento=0.):
    """Camadas do trecho (soil.layers, espessuras medidas na face do fuste a partir de h_solo,
    interfaces horizontais) convertidas para o plano de altura H: a parte do plano acima de
    h_solo (terrapleno inclinado) pertence à 1ª camada; a parte abaixo da face inferior da base
    (`prolongamento` até o fundo do dente) pertence à última (a última camada vai até H).
    Sem camadas: None (solo homogêneo)."""
    layers = soil.get('layers') or []
    if not layers:
        return None
    extra = max(H - prolongamento - soil['h_soil'], 0.)
    out = [dict(k) for k in layers]
    out[0]['thickness'] = out[0]['thickness'] + extra
    return out


def empuxo_secao(section, typology, soil, metodo='Rankine', coesao=False, nivel_agua=_DO_SOLO,
                 gamma_w=None, agua_na_fenda=True, prolongamento=0., mefp=0.):
    """Empuxo ativo de um trecho na seção: `empuxo_ativo` no plano de `plano_empuxo`, com NA
    (`nivel_agua`, padrão = soil.water_level; acima da face inferior da base) e camadas
    (soil.layers). Acrescenta: plano, x_ap/y_ap_secao (solo), agua.x_ap/agua.y_ap_secao, e os
    momentos em torno da origem (estabilizantes +) do solo + água:
    M_tomb = Eh·y + Uh·y_u (>= 0), M_estab = Ev·x + Uv·x_u (>= 0), M = M_estab − M_tomb,
    M_agua (parcela da água em M). Cada ponto dos diagramas ganha (x, y) na seção.
    `prolongamento` (m): plano até o fundo do dente (ver plano_empuxo); o NA continua medido da
    face inferior da base (no plano vira NA + prolongamento); devolvido em `prolongamento`."""
    pl = plano_empuxo(section, typology, soil, metodo, prolongamento)
    na = soil.get('water_level') if nivel_agua is _DO_SOLO else nivel_agua
    if na is not None and na >= soil['h_soil'] - 1e-9:
        # NA na superfície junto ao fuste (h_solo) = terrapleno SATURADO: com β > 0 o plano vai
        # até H' > h_solo e o NA acompanha a superfície até o topo do plano (sem faixa seca no
        # topo — conservador; D-13/D-29). Vale também para o NA de `na_de_calculo` sem drenagem.
        na = pl['H']
    elif na is not None:
        na = min(na + prolongamento, pl['H'])     # NA acima do pé do plano
    r = empuxo_ativo(soil['gamma'], soil['phi'], pl['H'], soil.get('q') or 0., metodo,
                     beta=pl['beta'], delta=pl['delta'], theta=pl['theta'],
                     inclinacao=pl['inclinacao'], c=soil.get('c') or 0., coesao=coesao,
                     nivel_agua=na, gamma_sat=soil.get('gamma_sat'), gamma_w=gamma_w,
                     camadas=camadas_no_plano(soil, pl['H'], prolongamento),
                     agua_na_fenda=agua_na_fenda, mefp=mefp)

    def xy(z):             # ponto do plano à profundidade vertical z do topo
        f = z / pl['H']
        return pl['x_topo'] + (pl['x_pe'] - pl['x_topo']) * f, pl['y_topo'] - z

    for p in r['pontos'] + r['agua']['pontos']:
        p['x'], p['y'] = xy(p['z'])
    x_ap, y_ap = xy(r['z_ap'])
    ag = r['agua']
    ag['x_ap'], ag['y_ap_secao'] = xy(ag['z_ap']) if ag['U'] > 0 else (pl['x_pe'], 0.)
    M_agua = ag['Uv'] * ag['x_ap'] - ag['Uh'] * ag['y_ap_secao']
    r.update(plano=pl, x_ap=x_ap, y_ap_secao=y_ap, prolongamento=float(prolongamento),
             M_tomb=r['Eh'] * y_ap + ag['Uh'] * ag['y_ap_secao'],
             M_estab=r['Ev'] * x_ap + ag['Uv'] * ag['x_ap'], M_agua=M_agua)
    r['M'] = r['M_estab'] - r['M_tomb']
    return r


COESAO_MURO_874 = True     # False = c' fora do ativo do muro em L, como antes do 8.74 (fixture dos testes)


def coesao_do_trecho(segment):
    """Item 8.74 (D-206): (coesao, mefp, agua_na_fenda, motivo) do muro em L pelos Critérios — c' no ativo por padrão
    (`coesao_ativo_muro`), com a MEFP `mefp_muro` (kPa/m) e água na fenda só nas camadas com φ' = 0 (as regras da
    cortina, D-144, D-163). Só Rankine com terrapleno horizontal (β = 0): fora disso, c' desprezado com o motivo."""
    cr = segment['criteria']
    if not (COESAO_MURO_874 and cr.get('coesao_ativo_muro', True)):
        return False, 0., True, "c' desprezado no empuxo ativo (Critérios)"
    so = segment['soil']
    if not any((k.get('c') or 0.) > 0 for k in (so.get('layers') or [so])):
        return False, 0., True, None                     # sem c' no aterro: nada a dizer (revisão do 8.74)
    if cr['method'] != 'Rankine' or abs(segment['soil'].get('beta') or 0.) > 1e-9:
        return False, 0., True, "c' desprezado no empuxo ativo: só há c' no ativo com Rankine e terrapleno horizontal (β = 0)"
    return True, float(cr.get('mefp_muro') or 0.), 'nao_drenadas',         f"c' do aterro considerado no empuxo ativo (D-206), com a pressão mínima {_U.gt(cr.get('mefp_muro') or 0, 'gradiente')}·z {_U.ut('pressao')} nas camadas com c' > 0 e água na fenda só nas camadas com φ' = 0"


def empuxo_trecho(segment, coesao=None, gamma_w=None, agua_na_fenda=None, prolongamento=0.):
    """Atalho para um trecho validado por project.validate: método de Critérios de cálculo e NA
    de cálculo de `na_de_calculo` (regra conservadora de D-13). Devolve também `na_motivo` e
    `coesao_motivo`. `coesao` None = a dos Critérios (`coesao_do_trecho`, item 8.74, D-206), com a
    MEFP e a regra da água na fenda deles; True/False força (sem MEFP, como antes).
    Sem drenagem eficaz e sem γsat informado: ValueError pedindo γsat (nada é inventado)."""
    na, motivo = na_de_calculo(segment)
    so = segment['soil']
    if na is not None and so.get('gamma_sat') is None and not so.get('layers'):
        raise ValueError(f"Informe γsat em Solo e cargas: {motivo}.")
    if coesao is None:
        coesao, mefp, ag, cm = coesao_do_trecho(segment)
        agua_na_fenda = ag if agua_na_fenda is None else agua_na_fenda
    else:
        mefp, cm = 0., "c' " + ('considerado' if coesao else 'desprezado') + ' no empuxo ativo'
        agua_na_fenda = True if agua_na_fenda is None else agua_na_fenda
    r = empuxo_secao(segment['section'], segment['typology'], so,
                     segment['criteria']['method'], coesao, nivel_agua=na, gamma_w=gamma_w,
                     agua_na_fenda=agua_na_fenda, prolongamento=prolongamento, mefp=mefp)
    r['na_motivo'] = motivo
    r['coesao_motivo'] = cm
    return r

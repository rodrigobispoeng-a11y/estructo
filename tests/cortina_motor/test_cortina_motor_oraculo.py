"""Item 8.40a — oráculo permanente da cortina em balanço (auditoria de 2026-11). O oráculo é um solver próprio,
escrito aqui e SEM importar `murocalc`: quadratura (scipy.integrate.quad), raiz (scipy.optimize.brentq) e Kp por
cunha plana numérica. O programa só é importado dentro das funções de comparação (`_app`, `app`, `test_programa_*`).

Modelo do oráculo (Das, Principles of Foundation Engineering, 7ª ed., cap. 7 e 9; Bowles, Foundation Analysis and
Design, 5ª ed., cap. 13; Padfield & Mair, CIRIA 104), z do topo do terreno contido, por metro de cortina:
- σa = Ka·(σ'v + q), Ka de Rankine, c' fora do ativo; MEFP máx(σa; 5·z) em camada com c' > 0 (CIRIA C580);
- σp = Kp·σ'v,e + 2c'·√Kp(Rankine); Kp = componente horizontal de Coulomb com δ = φ'/3, pela cunha plana;
- p_sup = σa + u_c − σp/Fp − u_e; p_inv = σp,contido(sem q)/Fp + u_c − σa,e − u_e;
- método completo: p = p_sup + Δ·(z − z_t)/h de z_t = pé − h ao pé, com Δ = p_inv(pé) − p_sup(pé); ΣH = 0 e
  ΣM(pé) = 0: h = −2F/Δ e g(pé) = M + 2F²/(3Δ) = 0;
- Blum: ΣM(z0) = 0 com p_sup e pé = H + 1,2·(z0 − H);
- Mk no primeiro cortante nulo abaixo do fundo; Vk = máx|V| do equilíbrio completo.

Valores esperados: tabela da auditoria de 2026-11 (padrões do app, δ do solo 20°, JUSTAPOSTA D = s = 0,40 m), do
solver independente daquela auditoria, sem arquivo próprio: este teste é o seu registro permanente; o fechamento de
Das em argila (φ' = 0) é conferido à parte pela fórmula fechada. A MEFP tem caso próprio, em que ela governa, com a
conta polinomial à mão em `mefp_a_mao`. Oráculo e programa adotam as mesmas hipóteses de modelo (água sem percolação,
passivo do lado contido sem q): a concordância confere a conta, não valida essas hipóteses.
"""
import math

import pytest
from scipy.integrate import quad
from scipy.optimize import brentq, minimize_scalar

TOL_REL = 0.005                   # 0,5 %
GAMMA_W = 10.
MEFP = 5.                         # kPa/m (CIRIA C580)


# ----------------------------------------------------------------------------- coeficientes
def ka_rankine(phi):
    return math.tan(math.radians(45 - phi / 2)) ** 2


def kp_rankine(phi):
    return math.tan(math.radians(45 + phi / 2)) ** 2


def kp_cunha(phi, delta):
    """Componente horizontal de Kp por cunha plana, parede vertical e terreno horizontal. Equilíbrio da cunha com
    a superfície a α da horizontal: P·cos δ = R·sen(α + φ) e R·cos(α + φ) = W + P·sen δ, W = ½γH²·cotg α; logo
    Kp(α) = cotg α·tg(α + φ)/(cos δ − sen δ·tg(α + φ)), e o passivo é o MÍNIMO em α (Coulomb)."""
    f, d = math.radians(phi), math.radians(delta)
    if phi == 0:
        return 1.
    def kp(a):
        t = math.tan(a + f)
        return (1 / math.tan(a)) * t / (math.cos(d) - math.sin(d) * t)
    # teto do domínio: denominador > 0 ⇔ tg(α + φ) < cotg δ ⇔ α < 90° − φ − δ
    r = minimize_scalar(kp, bounds=(1e-3, math.pi / 2 - f - d - 1e-3), method='bounded', options=dict(xatol=1e-9))
    return r.fun * math.cos(d)


# ----------------------------------------------------------------------------- perfil
class Perfil:
    """camadas: [(z_base, γ, γsat, φ', c')], a última prolongada até o pé. zw_c, zw_e: NA de cada lado (None =
    sem água). `das`: c' no ativo, sem MEFP, sem água na fenda, Rankine no passivo (fechamento de Das).
    Domínio do oráculo: com NA do lado contido acima do fundo, o NA do lado escavado tem de estar no fundo ou acima
    (escavação inundada); sem ele ou abaixo do fundo, o programa calcula dois cenários (D-108), não modelados aqui."""

    def __init__(self, H, camadas, q=0., zw_c=None, zw_e=None, das=False):
        assert zw_c is None or zw_c >= H or (zw_e is not None and zw_e <= H), 'caso duplo da água fora do oráculo'
        self.H, self.camadas, self.q, self.zw_c, self.zw_e, self.das = H, camadas, q, zw_c, zw_e, das
        self.pontos = sorted({H, *[k[0] for k in camadas[:-1]], *[z for z in (zw_c, zw_e) if z is not None]})
        self.Kp = [kp_rankine(k[3]) if das else kp_cunha(k[3], k[3] / 3) for k in camadas]

    def _i(self, z):
        return next((i for i, k in enumerate(self.camadas[:-1]) if z < k[0]), len(self.camadas) - 1)

    def sv(self, z, z_ini, zw):
        """σ' vertical em z, de z_ini para baixo, com a água em zw (γ' = γsat − γw abaixo do NA)."""
        tot, a = 0., z_ini
        cortes = sorted({k[0] for k in self.camadas[:-1] if z_ini < k[0] < z} | ({zw} if zw and z_ini < zw < z else set()))
        for b in cortes + [z]:
            if b > a:
                k = self.camadas[self._i((a + b) / 2)]
                sub = zw is not None and (a + b) / 2 > zw
                tot += ((k[2] - GAMMA_W) if sub else k[1]) * (b - a)
            a = b
        return tot

    def u(self, z, zw):
        return GAMMA_W * (z - zw) if zw is not None and z > zw else 0.

    def sa_contido(self, z):
        i = self._i(z)
        k = self.camadas[i]
        s = ka_rankine(k[3]) * (self.sv(z, 0., self.zw_c) + self.q)
        if self.das:
            return max(s - 2 * k[4] * math.sqrt(ka_rankine(k[3])), 0.)
        return max(s, MEFP * z) if k[4] > 0 else s

    def sa_escavado(self, z):
        k = self.camadas[self._i(z)]
        s = ka_rankine(k[3]) * self.sv(z, self.H, self.zw_e)
        if self.das:
            return max(s - 2 * k[4] * math.sqrt(ka_rankine(k[3])), 0.)
        return max(s, MEFP * (z - self.H)) if k[4] > 0 else s

    def _sp(self, z, sv):
        i = self._i(z)
        return self.Kp[i] * sv + 2 * self.camadas[i][4] * math.sqrt(kp_rankine(self.camadas[i][3]))

    def p_sup(self, z, Fp):
        p = self.sa_contido(z) + self.u(z, self.zw_c) - self.u(z, self.zw_e)
        if z > self.H:
            p -= self._sp(z, self.sv(z, self.H, self.zw_e)) / Fp
        return p

    def p_inv(self, z, Fp):
        return (self._sp(z, self.sv(z, 0., self.zw_c)) / Fp + self.u(z, self.zw_c) - self.sa_escavado(z)
                - self.u(z, self.zw_e))

    def integrais(self, f, a, b):
        """(∫f dz, ∫f·z dz) com as quebras do perfil como pontos da quadratura."""
        pts = [x for x in self.pontos if a < x < b]
        return tuple(sum(quad(g, u, v, limit=100)[0] for u, v in zip([a] + pts, pts + [b]))
                     for g in (f, lambda z: f(z) * z))


def _primeira_raiz(g, a, b, n=400):
    """Primeira troca + → − de g em (a, b), com raiz refinada por brentq."""
    x0, g0 = a, g(a)
    for i in range(1, n + 1):
        x1 = a + (b - a) * i / n
        g1 = g(x1)
        if g0 > 0 >= g1:
            return brentq(g, x0, x1, xtol=1e-9)
        x0, g0 = x1, g1
    raise AssertionError('sem raiz no intervalo')


def completo(pf, Fp):
    """Pé pelo método completo: F = ∫p_sup, M = ∫p_sup·(pé − z), Δ = p_inv − p_sup no pé."""
    H = pf.H
    sup = lambda z: pf.p_sup(z, Fp)

    def g(zp):
        F, I = pf.integrais(sup, 0., zp)
        D = pf.p_inv(zp, Fp) - sup(zp)
        if F >= 0 or D <= 0:
            return 1.
        return zp * F - I + 2 * F * F / (3 * D)
    zp = _primeira_raiz(g, H + 1e-6, H + 6 * H)
    F = pf.integrais(sup, 0., zp)[0]
    D = pf.p_inv(zp, Fp) - sup(zp)
    h = -2 * F / D
    return dict(zp=zp, zt=zp - h, h=h, D=D)


def blum(pf, Fp, fator=1.2):
    sup = lambda z: pf.p_sup(z, Fp)

    def m(z0):
        F, I = pf.integrais(sup, 0., z0)
        return z0 * F - I
    z0 = _primeira_raiz(m, pf.H + 1e-6, pf.H + 6 * pf.H)
    return pf.H + fator * (z0 - pf.H)


def mk(pf, Fp):
    """Momento máximo no primeiro cortante nulo abaixo do fundo, com p_sup (regra de Das)."""
    sup = lambda z: pf.p_sup(z, Fp)
    v = lambda z: pf.integrais(sup, 0., z)[0]
    z = _primeira_raiz(v, pf.H + 1e-6, pf.H + 6 * pf.H)
    F, I = pf.integrais(sup, 0., z)
    return z * F - I


def vk(pf, Fp):
    """Máx|V| do equilíbrio completo: V(z) = ∫p, varrido com p linear por trechos entre pontos próximos."""
    e = completo(pf, Fp)
    def p(z):
        s = pf.p_sup(z, Fp)
        return s + e['D'] * (z - e['zt']) / e['h'] if z > e['zt'] else s
    pts = sorted({*[x for x in pf.pontos if x < e['zp']], e['zt']})
    zs = sorted({*pts, *[e['zp'] * i / 1600 for i in range(1, 1601)]})
    V, a, melhor = 0., 0., 0.
    for b in zs:
        V += quad(p, a, b)[0]
        melhor = max(melhor, abs(V))
        a = b
    return melhor


def residuos(pf, Fp):
    """ΣH e ΣM(pé) do equilíbrio completo, por quadratura direta da pressão final."""
    e = completo(pf, Fp)
    p = lambda z: pf.p_sup(z, Fp) + (e['D'] * (z - e['zt']) / e['h'] if z > e['zt'] else 0.)
    F = sum(quad(p, u, v, limit=200)[0] for u, v in zip([0., *[x for x in pf.pontos if x < e['zt']], e['zt']],
                                                        [*[x for x in pf.pontos if x < e['zt']], e['zt'], e['zp']]))
    M = sum(quad(lambda z: p(z) * (e['zp'] - z), u, v, limit=200)[0]
            for u, v in zip([0., *[x for x in pf.pontos if x < e['zt']], e['zt']],
                            [*[x for x in pf.pontos if x < e['zt']], e['zt'], e['zp']]))
    return F, M


def _uma(gamma, phi, c=0., gsat=None):
    return (math.inf, gamma, gsat, phi, c)


# ordem: ficha completo / ficha Blum / Mk Fp 1 / Mk Fp 1,5 / Vk Fp 1 (tabela da auditoria)
CASOS = {
    'C1': (dict(H=3., camadas=[_uma(18., 30.)], q=0.), (3.213, 3.553, 52.94, 63.92, 76.18)),
    'C2': (dict(H=4., camadas=[_uma(18., 30.)], q=10.), (4.866, 5.356, 179.80, 217.66, 169.01)),
    'C3': (dict(H=5., camadas=[_uma(19., 34.)], q=20.), (4.959, 5.463, 315.98, 365.48, 277.50)),
    'C4': (dict(H=3.5, camadas=[(2., 17., None, 28., 0.), _uma(19., 33.)], q=10.),
           (3.551, 3.899, 107.30, 124.05, 130.33)),
    'C5': (dict(H=4., camadas=[_uma(18., 25., 10.)], q=20.), (6.295, 6.873, 272.35, 355.68, 197.22)),
    'C6': (dict(H=4., camadas=[(4., 17., None, 22., 15.), _uma(19., 32.)], q=15.),
           (4.967, 5.402, 259.71, 303.81, 222.98)),
    'C7': (dict(H=4., camadas=[_uma(18., 30., 0., 20.)], q=10., zw_c=2., zw_e=4.),
           (8.674, None, 356.18, 509.18, 223.69)),
    'C8': (dict(H=4., camadas=[(3., 17., 19., 28., 0.), _uma(19., 33., 0., 21.)], q=10., zw_c=1., zw_e=4.),
           (7.740, None, 384.36, 520.88, 251.67)),
}
FP = 1.5


@pytest.fixture(scope='module')
def oraculo():
    out = {}
    for nome, (d, _) in CASOS.items():
        pf = Perfil(**d)
        out[nome] = dict(D_c=completo(pf, FP)['zp'] - d['H'], D_b=blum(pf, FP) - d['H'], Mk1=mk(pf, 1.),
                         Mk15=mk(pf, FP), Vk1=vk(pf, 1.))
    return out


def _app(d, delta=20., **crit):
    """Trecho CORTINA do programa com os padrões atuais, salvo c' fora do ativo por escrito (é a hipótese da tabela; o padrão novo
    tem oráculo próprio em `test_cortina_coesao_padrao_841a.py`), JUSTAPOSTA D = s = 0,40 m, δ do solo = 20° (argila com
    φ' = 0 só com δ = 0, regra da validação)."""
    from estructo.fundacoes.cortinas.motor import project as P
    p = P.example()
    s = p['segments'][0]
    s['typology'] = 'CORTINA'
    s['section']['wall_height'] = max(s['section']['wall_height'], d['H'])
    so = s['soil']
    so.update(q=d.get('q', 0.), delta=delta, beta=0., gamma=d['camadas'][0][1], gamma_sat=d['camadas'][0][2],
              phi=d['camadas'][0][3], c=d['camadas'][0][4], water_level=None, h_soil=s['section']['wall_height'])
    if len(d['camadas']) > 1:
        ks = d['camadas']
        # a primeira interface + a última camada, cuja espessura o programa ignora (prolongada até o pé, D-86)
        s['section']['wall_height'] = so['h_soil'] = ks[0][0] + 1.
        so['layers'] = [dict(thickness=ks[0][0], gamma=ks[0][1], gamma_sat=ks[0][2], phi=ks[0][3], c=ks[0][4]),
                        dict(thickness=1., gamma=ks[1][1], gamma_sat=ks[1][2], phi=ks[1][3], c=ks[1][4])]
    else:
        so['layers'] = []
    s['cortina'].update(tipo='JUSTAPOSTA', D=.40, s=.40, H=d['H'], ficha_modo='calculada')
    topo = P.cota_topo_cortina(s)
    s['cortina']['na_contido'] = None if d.get('zw_c') is None else topo - d['zw_c']
    s['cortina']['na_escavado'] = None if d.get('zw_e') is None else topo - d['zw_e']
    s['criteria']['cortina'].update(metodo_ficha='completo', **{'coesao_ativo': False, **crit})
    return P.validate(p)['segments'][0]


@pytest.fixture(scope='module')
def app():
    from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
    from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
    out = {}
    for nome, (d, _) in CASOS.items():
        s = _app(d)
        fi = FI.ficha_trecho(s)
        es = ES.esforcos_trecho(s, ficha=fi, origem='A')
        esp = fi.largura['espacamento_armadas']
        pleno, proj = es.caso('pleno'), es.caso('projeto')
        blum_ = fi.blum_informativo
        out[nome] = dict(D_c=fi.D_adotada, D_b=None if blum_ is None else blum_.D_necessaria, Mk1=pleno.Mk / esp,
                         Mk15=proj.Mk / esp, Vk1=pleno.Vk / esp)
    return out


CHAVES = ('D_c', 'D_b', 'Mk1', 'Mk15', 'Vk1')
PARES = [(n, k, i) for n in CASOS for i, k in enumerate(CHAVES) if CASOS[n][1][i] is not None]


@pytest.mark.parametrize('nome, chave, i', PARES)
def test_oraculo_confere_a_tabela(oraculo, nome, chave, i):
    assert oraculo[nome][chave] == pytest.approx(CASOS[nome][1][i], rel=TOL_REL)


@pytest.mark.parametrize('nome, chave, i', PARES)
def test_programa_confere_a_tabela(app, nome, chave, i):
    assert app[nome][chave] == pytest.approx(CASOS[nome][1][i], rel=TOL_REL)


@pytest.mark.parametrize('nome, chave, i', PARES)
def test_programa_confere_o_oraculo(app, oraculo, nome, chave, i):
    assert app[nome][chave] == pytest.approx(oraculo[nome][chave], rel=TOL_REL)


# ----------------------------------------------------------------------------- Das, φ' = 0
def das_fechada(c, H=4., gamma=18., phi=30.):
    """Das, 7ª ed., cap. 9, cortina em argila: D²·[4c − σ] − 2·D·P1 − P1·(P1 + 12·c·z̄1)/(σ + 2c) = 0, com
    σ = γ·H e P1 = ½·Ka·γ·H², z̄1 = H/3 acima do fundo."""
    s = gamma * H
    P1 = .5 * ka_rankine(phi) * gamma * H * H
    zb = H / 3
    a, b, k = 4 * c - s, -2 * P1, -P1 * (P1 + 12 * c * zb) / (s + 2 * c)
    return (-b + math.sqrt(b * b - 4 * a * k)) / (2 * a)


DAS = [(30., 3.239), (40., 2.307), (60., 1.873)]


def _das(c):
    # γ da argila adotado = o da areia, 18 kN/m³: só pesa onde o ativo do lado escavado está zerado
    return dict(H=4., camadas=[(4., 18., None, 30., 0.), _uma(18., 0., c)], q=0., das=True)


def test_kp_da_cunha_confere_a_formula_de_coulomb():
    f, d = math.radians(30.), math.radians(10.)
    fec = math.cos(f) ** 2 / (math.cos(d) * (1 - math.sqrt(math.sin(f + d) * math.sin(f) / math.cos(d))) ** 2)
    assert kp_cunha(30., 10.) == pytest.approx(fec * math.cos(d), rel=1e-6)
    assert kp_cunha(30., 0.) == pytest.approx(3., rel=1e-6)


def test_formula_fechada_de_das_a_mao():
    # D² − 2D − 4 = 0 → D = 1 + √5 = 3,236 m (c = 30, P1 = 48, z̄1 = 4/3, σ = 72)
    assert das_fechada(30.) == pytest.approx(1 + math.sqrt(5), rel=1e-12)


@pytest.mark.parametrize('c, D', DAS)
def test_oraculo_das(c, D):
    assert completo(Perfil(**_das(c)), 1.)['zp'] - 4. == pytest.approx(D, rel=TOL_REL)


def test_oraculo_das_fechada_sem_corte_do_ativo():
    """c = 30 kPa: σ = 72 > 2c, o ativo da argila não é cortado e vale a fórmula de Das (os 3 mm vêm só do ativo
    de tração zerado do lado escavado). Com c = 40 e 60 kPa, σ < 2c: Das conta o ativo negativo e o oráculo o
    zera, por isso a fórmula fechada deixa de valer lá."""
    assert completo(Perfil(**_das(30.)), 1.)['zp'] - 4. == pytest.approx(das_fechada(30.), rel=TOL_REL)


@pytest.mark.parametrize('c, D', DAS)
def test_programa_das(c, D):
    from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
    s = _app(_das(c), delta=0., Fp=1., mefp=False, coesao_ativo=True, z_fenda_max='sem_agua',
             delta_passivo='rankine')
    assert FI.ficha_trecho(s).D_adotada == pytest.approx(D, rel=TOL_REL)


# ----------------------------------------------------------------------------- MEFP governando
MEFP_D = dict(H=4., camadas=[_uma(18., 40., 5.)], q=0.)     # Ka·γ = 0,2174·18 = 3,91 < 5 kPa/m: a MEFP governa


def mefp_a_mao(Fp, H=4., gamma=18., phi=40., c=5.):
    """φ' 40°, c' 5 kPa, sem q: acima de z = 0, σa = 5·z; abaixo do fundo, com y = z − H, p_sup = 5·z − A·y − B,
    A = Kp·γ/Fp, B = 2c·√Kp(Rankine)/Fp, e σa,e = 5·y. Kp pela fórmula fechada de Coulomb (δ = φ'/3), não pela cunha.
    Polinômios à mão, sem quadratura:
      F = 5·z²/2 − A·y²/2 − B·y;   M(pé) = 5·z³/6 − A·y³/6 − B·y²/2;
      Δ = [Kp·γ·z/Fp + B − 5·y] − [5·z − A·y − B];   g = M + 2F²/(3Δ) = 0.
    Mk: V = 0 → 5·z²/2 = A·y²/2 + B·y, em y (2º grau)."""
    f, d = math.radians(phi), math.radians(phi / 3)
    Kp = math.cos(f) ** 2 / (math.cos(d) * (1 - math.sqrt(math.sin(f + d) * math.sin(f) / math.cos(d))) ** 2)
    Kp *= math.cos(d)
    A = Kp * gamma / Fp
    B = 2 * c * math.sqrt(kp_rankine(phi)) / Fp

    def g(z):
        y = z - H
        F = 5 * z * z / 2 - A * y * y / 2 - B * y
        M = 5 * z ** 3 / 6 - A * y ** 3 / 6 - B * y * y / 2
        Dl = Kp * gamma * z / Fp + B - 5 * y - (5 * z - A * y - B)
        return 1. if F >= 0 else M + 2 * F * F / (3 * Dl)
    # 2º grau em y: (A − 5)·y²/2 + (B − 5·H)·y − 5·H²/2 = 0
    a, b, k = (A - 5) / 2, B - 5 * H, -5 * H * H / 2
    y = (-b + math.sqrt(b * b - 4 * a * k)) / (2 * a)
    z = H + y
    return dict(D=_primeira_raiz(g, H + 1e-6, 7 * H) - H, Mk=5 * z ** 3 / 6 - A * y ** 3 / 6 - B * y * y / 2)


def test_mefp_governa_de_fato():
    # Ka·γ < 5 kPa/m: o caso exercita a MEFP dos dois lados
    assert ka_rankine(40.) * 18. < MEFP
    com = Perfil(**MEFP_D)
    assert com.sa_contido(2.) == pytest.approx(MEFP * 2.)
    assert com.sa_escavado(6.) == pytest.approx(MEFP * 2.)


@pytest.mark.parametrize('Fp', [1., FP])
def test_oraculo_mefp_confere_a_mao(Fp):
    m, pf = mefp_a_mao(Fp), Perfil(**MEFP_D)
    assert completo(pf, Fp)['zp'] - 4. == pytest.approx(m['D'], rel=1e-5)
    assert mk(pf, Fp) == pytest.approx(m['Mk'], rel=1e-5)


def test_programa_mefp_confere_a_mao():
    from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
    from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
    s = _app(MEFP_D)
    fi = FI.ficha_trecho(s)
    es = ES.esforcos_trecho(s, ficha=fi, origem='A')
    esp = fi.largura['espacamento_armadas']
    assert fi.D_adotada == pytest.approx(mefp_a_mao(FP)['D'], rel=TOL_REL)
    assert es.caso('projeto').Mk / esp == pytest.approx(mefp_a_mao(FP)['Mk'], rel=TOL_REL)
    assert es.caso('pleno').Mk / esp == pytest.approx(mefp_a_mao(1.)['Mk'], rel=TOL_REL)


def test_programa_mefp_nos_dois_lados_em_um_ponto():
    """A MEFP do lado escavado quase não pesa na ficha (0,03 %): conferida direto na pressão, à mão, sem passar por D."""
    from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
    pc = PR.pressoes_trecho(_app(MEFP_D), z_max=20.)
    assert pc.ativo.valor(2.) == pytest.approx(5. * 2.)
    assert pc.ativo_escavado.valor(6.) == pytest.approx(5. * (6. - 4.))


def test_oraculo_recusa_o_caso_duplo_da_agua():
    with pytest.raises(AssertionError, match='caso duplo'):
        Perfil(4., [_uma(18., 30., 0., 20.)], zw_c=2.)
    with pytest.raises(AssertionError, match='caso duplo'):
        Perfil(4., [_uma(18., 30., 0., 20.)], zw_c=2., zw_e=5.)


# ----------------------------------------------------------------------------- escavação inundada
@pytest.mark.parametrize('zw', [dict(zw_c=2., zw_e=2.), dict(zw_c=1., zw_e=3.)])
def test_na_do_lado_escavado_acima_do_fundo(zw):
    """u_e também age acima do fundo. NA iguais nos dois lados: a água se cancela em toda a estaca, conferido à mão:
    p_sup(z) acima do NA e abaixo dele não têm termo de água."""
    from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
    from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
    d = dict(H=4., camadas=[_uma(18., 30., 0., 20.)], q=10., **zw)
    pf = Perfil(**d)
    if zw['zw_c'] == zw['zw_e']:
        assert pf.u(3., pf.zw_c) - pf.u(3., pf.zw_e) == 0.
        assert pf.p_sup(3., 1.) == pytest.approx(ka_rankine(30.) * (10. + 18. * 2. + 10. * 1.))
    s = _app(d)
    fi = FI.ficha_trecho(s)
    es = ES.esforcos_trecho(s, ficha=fi, origem='A')
    esp = fi.largura['espacamento_armadas']
    assert fi.D_adotada == pytest.approx(completo(pf, FP)['zp'] - 4., rel=TOL_REL)
    assert es.caso('pleno').Mk / esp == pytest.approx(mk(pf, 1.), rel=TOL_REL)
    assert es.caso('pleno').Vk / esp == pytest.approx(vk(pf, 1.), rel=TOL_REL)


# ----------------------------------------------------------------------------- invariantes do oráculo
def test_areia_seca_sem_q_escala_com_h():
    """Sem q, areia seca: dobrar H dobra D e multiplica M por 8 (análise dimensional; pressões lineares em z)."""
    a, b = Perfil(3., [_uma(18., 30.)]), Perfil(6., [_uma(18., 30.)])
    assert completo(b, FP)['zp'] - 6. == pytest.approx(2 * (completo(a, FP)['zp'] - 3.), rel=1e-6)
    assert mk(b, FP) == pytest.approx(8 * mk(a, FP), rel=1e-6)


def test_camadas_iguais_valem_o_homogeneo():
    a = Perfil(4., [_uma(18., 30.)], q=10.)
    b = Perfil(4., [(2., 18., None, 30., 0.), (6., 18., None, 30., 0.), _uma(18., 30.)], q=10.)
    assert completo(a, FP)['zp'] == pytest.approx(completo(b, FP)['zp'], rel=1e-6)
    assert mk(a, FP) == pytest.approx(mk(b, FP), rel=1e-6)


@pytest.mark.parametrize('nome', [n for n in CASOS if CASOS[n][1][1] is not None])
def test_blum_nao_fica_abaixo_do_completo(oraculo, nome):
    assert oraculo[nome]['D_b'] >= oraculo[nome]['D_c']


@pytest.mark.parametrize('nome', list(CASOS))
def test_residuos_do_equilibrio(nome):
    F, M = residuos(Perfil(**CASOS[nome][0]), FP)
    assert abs(F) < 1e-5 and abs(M) < 1e-4

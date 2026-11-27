"""Diagramas de pressão dos dois lados da cortina em balanço (item 8.3). Cálculo puro, sem
Streamlit. Unidades: kN, m, kPa, graus. Tudo POR METRO de cortina; a conversão para a largura de
cálculo por estaca armada é `largura.por_estaca` (item 8.6; D-68, D-70, D-89).

Referências:
- Das, B. M., *Principles of Foundation Engineering*, 7ª ed. (Cengage, 2011), cap. 7 (Rankine
  ativo e passivo com c': σa = Ka·σ'v − 2c'√Ka, σp = Kp·σ'v + 2c'√Kp; fenda de tração; Coulomb
  ativo e passivo) e cap. 9 (cortina em balanço: pressão líquida, ponto de pressão nula
  a = σ'2/(γ'(Kp − Ka)) abaixo do fundo; água tratada como hidrostática);
- Bowles, J. E., *Foundation Analysis and Design*, 5ª ed., cap. 11 (pressão lateral) e cap. 13
  (cortinas: pressão líquida ativa − passiva por trechos);
- Gaba, A. R. et al., CIRIA C580 (2003): sobreescavação não prevista ΔH = 10 % de H ≤ 0,5 m e
  pressão mínima de fluido equivalente (MEFP) de 5 kN/m³ nos solos coesivos (D-76);
- Padfield, C. J. & Mair, R. J., CIRIA Report 104 (1984): fator Fp sobre o passivo (D-66, D-86).

Convenções (D-83, D-86):
- z = profundidade a partir do TOPO DO TERRENO CONTIDO (cota base_level + H), positiva para baixo;
  cota(z) = topo − z;
- fundo de cálculo z_f = H + ΔH (sobreescavação, D-76); o passivo existe só abaixo de z_f;
- pressões HORIZONTAIS (kPa) por metro de cortina: σa (ativo efetivo do lado contido, ao longo de
  toda a estaca, acima e abaixo do fundo), σp (passivo efetivo do lado escavado, abaixo de z_f),
  u_contido e u_escavado (água, hidrostática sem percolação — D-75); no trecho, o NA do lado
  escavado ADOTADO segue `na_escavado_calculo` (item 8.19a, D-108: com NA do lado contido acima
  do fundo de cálculo e, do lado escavado, sem NA ou NA abaixo do fundo, caso duplo — água no
  fundo de cálculo × seco/NA rebaixado, adotado o que governa a ficha);
- pressão líquida p(z) = σa + u_contido − σp/Fp − u_escavado (> 0 empurra a cortina para a
  escavação);
- terreno horizontal dos dois lados (β = 0 — exigido no trecho CORTINA); sobrecarga q só do lado
  contido; interfaces das camadas horizontais e iguais dos dois lados; a última camada se prolonga
  até o pé (D-86).

Representação: `Diagrama` = função linear por trechos de z (com descontinuidades nas interfaces),
com integrais, momentos e raízes EXATOS (fórmulas fechadas por trapézio), para os itens 8.4, 8.5 e
8.7.
"""
import bisect
import math
from dataclasses import dataclass, field, replace
from functools import cached_property

from estructo.fundacoes.cortinas.motor import empuxo as E
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import unidades as _U  # item 8.78b: textos no sistema da tela

TOL = 1e-9
PASSIVO = P.DELTA_PASSIVO          # ('rankine', 'coulomb_phi3') — D-79


# ----------------------------------------------------------------------------- diagrama
@dataclass(frozen=True)
class Diagrama:
    """Função linear por trechos: `trechos` = ((z1, z2, v1, v2), ...) contíguos (z2 de um = z1 do
    seguinte), z1 < z2. Descontinuidades: v2 de um trecho ≠ v1 do seguinte."""
    trechos: tuple

    # --- construção
    @staticmethod
    def de_pontos(pontos):
        """[(z, v)] com z não decrescente; dois pontos com o mesmo z = descontinuidade."""
        tr = []
        for (za, va), (zb, vb) in zip(pontos, pontos[1:]):
            if zb < za - TOL:
                raise ValueError('Diagrama: z deve ser não decrescente.')
            if zb - za > TOL:
                tr.append((float(za), float(zb), float(va), float(vb)))
        if not tr:
            raise ValueError('Diagrama: ao menos um trecho de comprimento > 0.')
        return Diagrama(tuple(tr))

    @staticmethod
    def nulo(z0, z1):
        return Diagrama(((float(z0), float(z1), 0., 0.),))

    @property
    def z_ini(self):
        return self.trechos[0][0]

    @property
    def z_fim(self):
        return self.trechos[-1][1]

    def quebras(self):
        return [self.z_ini] + [t[1] for t in self.trechos]

    def pontos(self):
        """[(z, v)] para desenho, com pontos duplos nas descontinuidades."""
        out = [(self.trechos[0][0], self.trechos[0][2])]
        for z1, z2, v1, v2 in self.trechos:
            if abs(v1 - out[-1][1]) > 1e-12:
                out.append((z1, v1))
            out.append((z2, v2))
        return out

    # --- aritmética (quebras = união das quebras dos dois diagramas)
    @cached_property
    def _inicios(self):
        return [t[0] for t in self.trechos]

    def _reta(self, a, b):
        """Valores (v(a), v(b)) da reta do trecho que contém o intervalo [a, b] (busca binária:
        os diagramas do passivo de Weißenbach têm muitos trechos — item 8.10a)."""
        m = (a + b) / 2
        i = max(bisect.bisect_right(self._inicios, m) - 1, 0)
        for j in (i, i - 1, i + 1):
            if 0 <= j < len(self.trechos):
                z1, z2, v1, v2 = self.trechos[j]
                if z1 - TOL <= m <= z2 + TOL:
                    f = lambda z: v1 + (v2 - v1) * (z - z1) / (z2 - z1)
                    return f(a), f(b)
        raise ValueError('Diagrama: intervalo fora do domínio.')

    def _combinar(self, outro, f):
        if abs(self.z_ini - outro.z_ini) > 1e-6 or abs(self.z_fim - outro.z_fim) > 1e-6:
            raise ValueError('Diagramas com domínios diferentes.')
        zs = []
        for z in sorted(set(self.quebras()) | set(outro.quebras())):
            if not zs or z - zs[-1] > TOL:
                zs.append(z)
        out = []
        for a, b in zip(zs, zs[1:]):
            (p1, p2), (q1, q2) = self._reta(a, b), outro._reta(a, b)
            out.append((a, b, f(p1, q1), f(p2, q2)))
        return Diagrama(tuple(out))

    def __add__(self, outro):
        return self._combinar(outro, lambda x, y: x + y)

    def __sub__(self, outro):
        return self._combinar(outro, lambda x, y: x - y)

    def __mul__(self, k):
        return Diagrama(tuple((z1, z2, v1 * k, v2 * k) for z1, z2, v1, v2 in self.trechos))

    __rmul__ = __mul__

    def maximo(self, outro):
        """max(self, outro) ponto a ponto, com a quebra no cruzamento dentro de cada trecho."""
        base = self - outro
        out = []
        for (z1, z2, d1, d2) in base.trechos:
            (p1, p2), (q1, q2) = self._reta(z1, z2), outro._reta(z1, z2)
            if d1 * d2 < 0:
                zc = z1 + (z2 - z1) * d1 / (d1 - d2)
                vc = p1 + (p2 - p1) * (zc - z1) / (z2 - z1)
                out += [(z1, zc, max(p1, q1), vc), (zc, z2, vc, max(p2, q2))]
            else:
                out.append((z1, z2, max(p1, q1), max(p2, q2)))
        return Diagrama(tuple(out))

    # --- avaliação
    def _checar(self, z):
        if not self.z_ini - 1e-9 <= z <= self.z_fim + 1e-9:
            raise ValueError(f'z = {z:.3f} m fora do diagrama ({self.z_ini:.3f} a {self.z_fim:.3f} m).')

    def valor(self, z, lado='abaixo'):
        """Valor em z; numa descontinuidade, `lado` 'acima' (limite por cima, z → z⁻) ou
        'abaixo' (z → z⁺)."""
        self._checar(z)
        tr = self.trechos
        if lado == 'acima':
            esc = next((t for t in tr if t[0] + TOL < z <= t[1] + TOL), tr[0])
        else:
            esc = next((t for t in tr if t[0] - TOL <= z < t[1] - TOL), tr[-1])
        z1, z2, v1, v2 = esc
        return v1 + (v2 - v1) * (min(max(z, z1), z2) - z1) / (z2 - z1)

    def _recortes(self, a, b):
        a = self.z_ini if a is None else a
        b = self.z_fim if b is None else b
        self._checar(a); self._checar(b)
        for z1, z2, v1, v2 in self.trechos:
            lo, hi = max(z1, a), min(z2, b)
            if hi - lo > TOL:
                f = lambda z: v1 + (v2 - v1) * (z - z1) / (z2 - z1)
                yield lo, hi, f(lo), f(hi)

    def resultante(self, a=None, b=None):
        """∫ v dz de a a b (kN/m): Σ (v1 + v2)/2·Δz (trapézio exato em trecho linear)."""
        return sum((v1 + v2) / 2 * (z2 - z1) for z1, z2, v1, v2 in self._recortes(a, b))

    def integral_z(self, a=None, b=None):
        """∫ v·z dz de a a b (kN·m/m): em trecho linear, Δz·[v1(2z1 + z2) + v2(z1 + 2z2)]/6
        (integral exata de um polinômio de 2º grau; vale com troca de sinal no trecho)."""
        return sum((z2 - z1) * (v1 * (2 * z1 + z2) + v2 * (z1 + 2 * z2)) / 6
                   for z1, z2, v1, v2 in self._recortes(a, b))

    def momento(self, z_ref, a=None, b=None):
        """Momento em torno do ponto à profundidade z_ref das pressões entre a e b (padrão: do
        início até z_ref): M = ∫ v·(z_ref − z) dz (kN·m/m; > 0 quando a pressão positiva está
        ACIMA de z_ref — braço positivo para cima)."""
        b = min(z_ref, self.z_fim) if b is None else b
        return z_ref * self.resultante(a, b) - self.integral_z(a, b)

    def centroide(self, a=None, b=None):
        """Profundidade da resultante (∫v·z/∫v); None se a resultante for nula."""
        R = self.resultante(a, b)
        return self.integral_z(a, b) / R if abs(R) > 1e-12 else None

    def raizes(self, a=None):
        """Profundidades (a partir de `a`) onde o diagrama troca de sinal: dentro de um trecho
        (interpolação linear) ou num salto que passa por zero (devolve o z do salto). Trechos
        nulos entre valores de sinais opostos: devolve o início do trecho nulo. Toques em zero sem
        troca de sinal não entram."""
        a = self.z_ini if a is None else a
        self._checar(a)
        pts = [(a, self.valor(a, 'abaixo'))] + [p for p in self.pontos() if p[0] > a + TOL]
        out, ult, zero_ini = [], None, None
        for (za, va), (zb, vb) in zip(pts, pts[1:]):
            if abs(va) > 1e-12:
                ult, zero_ini = va, None
            elif zero_ini is None:
                zero_ini = za
            if ult is None or abs(vb) <= 1e-12:
                continue
            if ult * vb < 0:
                if abs(va) > 1e-12:
                    out.append(za if zb - za <= TOL else za + (zb - za) * va / (va - vb))
                else:
                    out.append(zero_ini)
            ult = vb if abs(vb) > 1e-12 else ult
        return out


# ----------------------------------------------------------------------------- coeficientes
def kp_rankine(phi):
    """Kp de Rankine, terreno horizontal, parede lisa (Das, cap. 7):
    Kp = (1 + sen φ')/(1 − sen φ') = tg²(45° + φ'/2)."""
    if not 0 <= phi < 90:
        raise ValueError("φ' deve estar em [0°, 90°).")
    s = math.sin(math.radians(phi))
    return (1 + s) / (1 - s)


def kp_coulomb(phi, delta):
    """Kp de Coulomb, face vertical (θ = 0) e terreno horizontal (β = 0) (Das, 7ª ed., cap. 7,
    "Coulomb's passive earth pressure"):
        Kp = cos²φ' / {cos δ·[1 − √(sen(φ' + δ)·sen φ' / cos δ)]²}.
    Empuxo inclinado de δ; a componente horizontal é Kp·cos δ. δ = 0: igual ao Rankine."""
    if not 0 <= phi < 90:
        raise ValueError("φ' deve estar em [0°, 90°).")
    if not 0 <= delta <= phi + 1e-9:
        raise ValueError('Coulomb passivo: δ entre 0 e φ\'.')
    f, d = math.radians(phi), math.radians(delta)
    raiz = math.sqrt(math.sin(f + d) * math.sin(f) / math.cos(d))
    if raiz >= 1 - 1e-12:
        raise ValueError('Coulomb passivo: δ grande demais (Kp ilimitado).')
    return math.cos(f) ** 2 / (math.cos(d) * (1 - raiz) ** 2)


EMPUXOS_CONTIDO = P.TIPOS_EMPUXO_FASE      # ('ativo', 'repouso', 'intermediario') — item 8.37a


def k0_jaky(phi):
    """Coeficiente de empuxo em repouso K0 = 1 − sen φ' (Jaky, 1944; solo normalmente adensado,
    terreno horizontal — NBR 11682 e MELHORIAS_CORTINAS P2.3: parede rígida travada)."""
    if not 0 <= phi < 90:
        raise ValueError("φ' deve estar em [0°, 90°).")
    return 1. - math.sin(math.radians(phi))


K0_COESIVO_875 = True    # False = só Jaky, como antes do 8.75 (fixture dos testes)
NU_PADRAO = 0.30         # item 8.75 (D-207): ν padrão da camada, editável


def k0_repouso(phi, c=0., nu=None):
    """Item 8.75 (D-207, decisão do engenheiro de 2026-11-04): K0 do repouso nas molas da cortina. Camada com c' > 0:
    K0 = mín(1 − sen φ' (Jaky, 1944); ν/(1 − ν)) — o segundo, da teoria da elasticidade para deformação lateral nula
    (σh/σv = ν/(1 − ν); Poulos & Davis, *Elastic Solutions for Soil and Rock Mechanics*, 1974; Das, *Principles of
    Geotechnical Engineering*, cap. de empuxo em repouso); o menor dá a pressão inicial menor e esforços maiores, a favor
    da segurança (é o modelo do GEO5 para solo coesivo, conferido na validação, docs/validacao-geo5/caso8-comparacao.md).
    Areia (c' = 0): Jaky. `nu` None = NU_PADRAO."""
    kj = k0_jaky(phi)
    if not (K0_COESIVO_875 and (c or 0.) > 0):
        return kj
    v = NU_PADRAO if nu is None else float(nu)
    return min(kj, v / (1. - v))


def k_contido(phi, empuxo='ativo', ka=None):
    """Coeficiente horizontal do lado CONTIDO por tipo de empuxo da fase (item 8.37a; P2.3):
    'ativo' → Ka (o dado, ou Rankine com β = 0 — Das, cap. 7); 'repouso' → K0 = 1 − sen φ' (Jaky);
    'intermediario' → (Ka + K0)/2 (MELHORIAS_CORTINAS P2.3)."""
    if empuxo not in EMPUXOS_CONTIDO:
        raise ValueError("Tipo de empuxo da fase: 'ativo', 'repouso' ou 'intermediario' (P2.3).")
    ka = E.ka_rankine(phi) if ka is None else ka
    if empuxo == 'ativo':
        return ka
    k0 = k0_jaky(phi)
    return k0 if empuxo == 'repouso' else (ka + k0) / 2.


def sobreescavacao(H, ligada=True, fracao=0.10, maximo=0.50):
    """Sobreescavação não prevista ΔH = min(fração·H, máximo) (CIRIA C580; D-76); 0 se desligada."""
    if not ligada:
        return 0.
    return min(fracao * H, maximo)


# ----------------------------------------------------------------------------- perfil
def _perfil(camadas, z_max):
    """Camadas [{thickness, gamma, gamma_sat, phi, c}] do topo para baixo → trechos
    [{z0, z1, ...}]; a ÚLTIMA camada vai até z_max, qualquer que seja a espessura informada (D-86).
    Uma só camada: solo homogêneo (thickness ignorada)."""
    if not camadas:
        raise ValueError('Informe ao menos uma camada (ou o solo homogêneo).')
    out, z = [], 0.
    for i, k in enumerate(camadas):
        ult = i == len(camadas) - 1
        if not ult and not (k.get('thickness') or 0) > 0:
            raise ValueError('Camadas: espessura deve ser > 0.')
        if not k['gamma'] > 0:
            raise ValueError('Camadas: γ deve ser > 0.')
        if (k.get('c') or 0) < 0:
            raise ValueError("Camadas: c' deve ser >= 0.")
        z1 = z_max if ult else min(z + k['thickness'], z_max)
        out.append(dict(z0=z, z1=z1, gamma=k['gamma'], gamma_sat=k.get('gamma_sat'),
                        phi=k['phi'], c=k.get('c') or 0., nu=k.get('nu')))     # nu: item 8.75 (D-207)
        z = z1
        if z >= z_max - TOL:
            break
    return out


def _gamma_ef(k, za, z_w, gw):
    """Peso específico para σ'v no trecho que começa em za: γ acima do NA, γ' = γsat − γw abaixo
    (Das, cap. 7, "submerged backfill")."""
    if za < z_w - TOL:
        return k['gamma']
    gs = k.get('gamma_sat')
    if not (gs or 0) > 0:
        raise ValueError("Abaixo do nível d'água informe γsat (da camada).")
    if gs <= gw:
        raise ValueError("γsat deve ser maior que γw (γ' = γsat − γw > 0).")
    return gs - gw


def _segmentos(perfil, z_ini, z_w, extra):
    """Sub-trechos [(za, zb, camada)] de z_ini a z_max cortados nas interfaces, no NA e em
    `extra` (outras quebras)."""
    out = []
    for k in perfil:
        a, b = max(k['z0'], z_ini), k['z1']
        if b - a <= TOL:
            continue
        cortes = sorted({a, b} | {z for z in [z_w, *extra] if a + TOL < z < b - TOL})
        out += [(za, zb, k) for za, zb in zip(cortes, cortes[1:])]
    return out


def _u(z_w, z_max, gw):
    """Água hidrostática u = γw·(z − z_w) abaixo do NA, de 0 a z_max (Das, cap. 7 e 9; D-75)."""
    if z_w is None or z_w >= z_max - TOL:
        return Diagrama.nulo(0., z_max)
    if z_w <= TOL:
        return Diagrama.de_pontos([(0., gw * (0. - z_w)), (z_max, gw * (z_max - z_w))])
    return Diagrama.de_pontos([(0., 0.), (z_w, 0.), (z_max, gw * (z_max - z_w))])


def _cortar_max(trs, g):
    """max(trecho linear, g(z) linear) por trechos: devolve trechos com a quebra no cruzamento.
    trs = [(z1, z2, v1, v2, aplica)]; g = função linear; só onde `aplica`."""
    out = []
    for z1, z2, v1, v2, ap in trs:
        if not ap:
            out.append((z1, z2, v1, v2)); continue
        g1, g2 = g(z1), g(z2)
        d1, d2 = v1 - g1, v2 - g2
        if d1 * d2 < 0:
            zc = z1 + (z2 - z1) * d1 / (d1 - d2)
            vc = g(zc)
            out.append((z1, zc, max(v1, g1), vc))
            out.append((zc, z2, vc, max(v2, g2)))
        else:
            out.append((z1, z2, max(v1, g1), max(v2, g2)))
    return out


def _dividir(trs, cortes):
    """Corta os trechos [(z1, z2, v1, v2, aplica)] nas profundidades `cortes` internas (valor por
    interpolação linear) — para que outro diagrama seja linear dentro de cada trecho."""
    out = []
    for z1, z2, v1, v2, ap in trs:
        zs = [z1] + sorted(z for z in cortes if z1 + TOL < z < z2 - TOL) + [z2]
        f = lambda z: v1 + (v2 - v1) * (z - z1) / (z2 - z1)
        out += [(a, b, f(a), f(b), ap) for a, b in zip(zs, zs[1:])]
    return out


def _cortar_max_diag(trs, d):
    """max(trecho linear, d(z)) com d um `Diagrama` LINEAR dentro de cada trecho (cortar antes com
    `_dividir` nas quebras de d), com a quebra no cruzamento; só onde `aplica`."""
    out = []
    for z1, z2, v1, v2, ap in trs:
        if not ap:
            out.append((z1, z2, v1, v2)); continue
        g1, g2 = d._reta(z1, z2)
        d1, d2 = v1 - g1, v2 - g2
        if d1 * d2 < 0:
            zc = z1 + (z2 - z1) * d1 / (d1 - d2)
            vc = g1 + (g2 - g1) * (zc - z1) / (z2 - z1)
            out += [(z1, zc, max(v1, g1), vc), (zc, z2, vc, max(v2, g2))]
        else:
            out.append((z1, z2, max(v1, g1), max(v2, g2)))
    return out


def _sem_tracao(trs):
    """Zera a tração (σ < 0) cortando no zero do trecho (fenda de tração; Das, cap. 7)."""
    out = []
    for z1, z2, v1, v2, ap in trs:
        if v1 * v2 < 0:
            zc = z1 + (z2 - z1) * v1 / (v1 - v2)
            out += [(z1, zc, max(v1, 0.), 0., ap), (zc, z2, 0., max(v2, 0.), ap)]
        else:
            out.append((z1, z2, max(v1, 0.), max(v2, 0.), ap))
    return out


# ----------------------------------------------------------------------------- resultado
@dataclass(frozen=True)
class PressoesCortina:
    """Diagramas por metro de cortina (convenções no cabeçalho do módulo)."""
    H: float
    delta_H: float
    z_fundo: float
    z_max: float
    ativo: Diagrama
    passivo: Diagrama
    u_contido: Diagrama
    u_escavado: Diagrama
    Ka_camadas: tuple
    Kp_camadas: tuple
    delta_passivo: tuple
    fendas: tuple
    quebras: tuple
    z_w_contido: object = None
    z_w_escavado: object = None
    cota_topo: float = 0.
    hipoteses: tuple = field(default_factory=tuple)
    # inversão abaixo do ponto de rotação (item 8.4; D-87): passivo do lado CONTIDO e ativo do lado
    # ESCAVADO, só abaixo do fundo de cálculo z_f (nulos acima)
    passivo_contido: object = None
    ativo_escavado: object = None
    # larguras de cálculo por estaca armada (item 8.6; `largura.por_estaca`): None = por metro de
    # cortina; dict = diagramas em kN/m POR ESTACA (D-68, D-70, D-89)
    largura: object = None
    # item 8.10a (Weißenbach, D-68/D-89): parcela de c' do passivo do lado escavado (2c'√Kp, sem
    # ganho 3D) e o perfil ((z0, z1, φ'), ...) — para a largura efetiva variável com a profundidade
    passivo_coesao: object = None
    phi_camadas: tuple = field(default_factory=tuple)
    k0_camadas: tuple = field(default_factory=tuple)      # item 8.75 (D-207): K0 do repouso por camada
    # item 8.19a (D-108): origem do nível d'água ADOTADO do lado escavado (`z_w_escavado`) —
    # 'sem' (sem água), 'informado' (NA informado), 'fundo' (água no fundo de cálculo), 'seco'
    # (caso duplo sem NA do lado escavado, cenário sem água); e o NA
    # informado pelo usuário (None = não informado). `pressoes` puro usa o z_w_escavado dado
    # ('informado'/'sem'); `pressoes_trecho` aplica a regra de `na_escavado_calculo`.
    agua_escavado: object = None
    z_w_escavado_informado: object = None
    # item 8.32 (P1; D-144): z_c = fim da primeira zona de tração do ativo (None sem fenda); limite
    # da água de fenda (None = até o fim de cada zona, 'ate_zc'; 0 = sem água); trechos com água de
    # fenda ((z_ini, z_fim_agua), ...); MEFP efetiva neste perfil; k_min (kPa/m); termo da
    # envoltória σa = máx[máx(σa,ef; 0) + u_fenda; k_min·z] que governa por faixa ((z1, z2, termo),
    # termo 'solo' | 'agua_fenda' | 'k_min' | 'nulo'); modo do critério `z_fenda_max`
    z_c: object = None
    z_fenda_lim: object = None
    fendas_agua: tuple = field(default_factory=tuple)
    mefp_ativa: bool = False
    k_min: float = 0.
    governa: tuple = field(default_factory=tuple)
    z_fenda_modo: object = None
    # item 8.37a (P2; D-153): tipo de empuxo do lado contido da fase ('ativo' | 'repouso' |
    # 'intermediario'), coeficientes horizontais do lado contido por camada e fração de c' no ativo
    empuxo: str = 'ativo'
    K_contido_camadas: tuple = field(default_factory=tuple)
    fracao_coesao: float = 1.

    @property
    def unidade_forca(self):
        """Unidade das resultantes: 'kN/m' (por metro de cortina) ou 'kN/estaca' (item 8.6)."""
        return 'kN/m' if self.largura is None else 'kN/estaca'

    def passivo_reduzido(self, Fp=1.):
        """Passivo reduzido pelo fator Fp (D-66): σp/Fp — a parcela de c' também é dividida por Fp
        (fator sobre a PRESSÃO passiva, Padfield & Mair, CIRIA 104; conservador — D-86)."""
        if Fp < 1:
            raise ValueError('Fp deve ser >= 1.')
        return self.passivo * (1. / Fp)

    def empurra(self):
        """σa + u_contido (lado contido)."""
        return self.ativo + self.u_contido

    def resiste(self, Fp=1.):
        """σp/Fp + u_escavado (lado escavado)."""
        return self.passivo_reduzido(Fp) + self.u_escavado

    def liquida(self, Fp=1.):
        """Pressão líquida p = σa + u_contido − σp/Fp − u_escavado (> 0 para a escavação)."""
        return self.empurra() - self.resiste(Fp)

    def liquida_inversa(self, Fp=1.):
        """Pressão líquida INVERTIDA, abaixo do ponto de rotação (item 8.4; Das, cap. 9, σ'7 do
        método completo; Bowles, cap. 13): p_inv = σp_contido/Fp + u_contido − σa_escavado −
        u_escavado (> 0 empurra a cortina para a escavação, como em `liquida`). Fp divide também o
        passivo do lado contido (D-87)."""
        if Fp < 1:
            raise ValueError('Fp deve ser >= 1.')
        return (self.passivo_contido * (1. / Fp) + self.u_contido - self.ativo_escavado
                - self.u_escavado)

    def zero_liquida(self, Fp=1.):
        """Primeira profundidade ABAIXO DO FUNDO de cálculo em que a pressão líquida troca de
        sinal (positiva → negativa): ponto 'a' de Das, cap. 9. None se não houver até z_max."""
        liq = self.liquida(Fp)
        if liq.valor(self.z_fundo, 'abaixo') <= 0:
            return self.z_fundo
        r = liq.raizes(self.z_fundo)
        return r[0] if r else None

    def cota(self, z):
        """Cota absoluta da profundidade z (cota_topo − z)."""
        return self.cota_topo - z


# ----------------------------------------------------------------------------- cálculo
PHI_QUASE_ZERO = 5.    # graus: só dispara um aviso de conferência; sem norma, decisão do engenheiro (D-163)


FATOR_MIN_SIGMA = .2      # D-172: mínimo 0,20·σz (EAB; coeficiente padrão do GEO5, Manual 4)


def termo_c_ativo(phi, delta=0., metodo='Rankine'):
    """Coeficiente de c' no ativo horizontal: σa = Ka·σ'v − c'·Kac. Rankine: Kac = 2·√Ka (Das, cap. 7). Coulomb (item 8.46d): cunha com coesão no plano de ruptura e sem adesão na parede,
    Kac = 2·cos φ'·cos δ/(1 + sen(φ' + δ)), do mínimo de 1/[sen θ·cos(θ − φ' − δ)], que é 2/(1 + sen(φ' + δ)); com δ = 0, volta a 2·√Ka. δ limitado a φ', como no Ka."""
    if metodo == 'Rankine':
        return 2. * math.sqrt(E.ka_rankine(phi))
    f, d = math.radians(phi), math.radians(min(delta, phi))
    return 2. * math.cos(f) * math.cos(d) / (1. + math.sin(f + d))


def pressoes(H,camadas, q=0., metodo='Rankine', delta=0., passivo='rankine', delta_H=0.,
             z_w_contido=None, z_w_escavado=None, mefp=True, mefp_gamma=5., coesao_ativo=False,
             agua_na_fenda=True, gamma_w=None, z_max=None, cota_topo=0., z_fenda_max=None,
             empuxo='ativo', fracao_coesao=1., fenda_camadas='todas'):
    """Diagramas de pressão dos dois lados da cortina (por metro).

    Item 8.37a (P2 da especificação MELHORIAS_CORTINAS; D-153): `empuxo` = tipo de empuxo do lado
    CONTIDO da fase — 'ativo' (padrão; Rankine/Coulomb como abaixo), 'repouso' (K0 = 1 − sen φ',
    Jaky 1944) ou 'intermediario' ((Ka + K0)/2), por camada (`k_contido`); em repouso e
    intermediário o c' é DESPREZADO no lado contido (hipótese conservadora, D-153). O passivo, a
    inversão abaixo do ponto de rotação e o ativo do lado escavado não mudam nesta função (nas
    fases, `verificacao.segmento_fase` desliga `coesao_ativo`, o que tira o c' também do ativo do
    lado escavado — D-153 hip. 3). `fracao_coesao`
    (0 a 1): fração de c' no ativo quando `coesao_ativo` (c'_fase = fração·c'; P2.4 — fração 1 =
    integral, o comportamento anterior).

    H: altura de escavação (m); camadas: [{thickness, gamma, gamma_sat, phi, c}] do topo para
    baixo (a última se prolonga até z_max; uma só = homogêneo); q: sobrecarga no lado contido
    (kPa); metodo do ATIVO 'Rankine' ou 'Coulomb' (δ = `delta`, componente horizontal Ka·cos δ);
    passivo 'rankine' (δ = 0) ou 'coulomb_phi3' (δ = min(delta, φ'/3) por camada, componente
    horizontal Kp·cos δ — D-79); delta_H: sobreescavação (m; ver `sobreescavacao`);
    z_w_contido / z_w_escavado: profundidade do NA de cada lado a partir do topo (None = sem NA);
    mefp: pressão mínima de fluido equivalente k_min·z (k_min = mefp_gamma, kPa/m, gradiente
    absoluto — CIRIA C580; D-76, D-86, D-144): 'se_coesivo' (padrão; decisão do engenheiro, D-143
    q.3, leitura literal) e True (arquivos antigos) = nas camadas com c' > 0, com ou sem c' no ativo;
    False = desligada.
    Lado contido pela ENVOLTÓRIA ponto a ponto do P1 (item 8.32):
        σa + u_fenda = máx[ máx(Ka·(q + σ'v) − 2c'·√Ka; 0) + u_fenda(z) ; k_min·z ],
    guardada como σa = máx(σa,ef; k_min·z − u_fenda) e u_contido = máx(u_NA; u_fenda); coesao_ativo:
    considera c' no ATIVO (critério do trecho, ligado por padrão, D-163; False = desprezado; parcela de c' em `termo_c_ativo`, Rankine
    ou Coulomb, item 8.46d); o c' do PASSIVO é sempre considerado;
    agua_na_fenda: toda zona de tração do ativo (no topo ou no meio do perfil, abaixo de uma
    interface) é fenda cheia d'água, u = γw·(z − z_início) até o fim da zona, combinada com o NA
    pelo maior valor (D-29, D-86); z_fenda_max: profundidade máxima da água de fenda (m, do topo;
    None = até o fim de cada zona de tração, comportamento até o 8.31; abaixo dele só o NA — P1,
    D-144); fenda_camadas: 'nao_drenadas' = água só na parte da zona em camada com φ' = 0, a coluna
    a partir do topo dessa parte (item 8.41d, decisão do engenheiro, D-163; `pressoes_trecho` usa o
    critério do trecho, com esse padrão), 'todas' = em toda a zona; gamma_w (padrão
    10, NBR 6120 — D-29); z_max: profundidade até onde os diagramas vão (padrão 4·z_fundo).
    """
    if not H > 0:
        raise ValueError('Cortina: exige H > 0.')
    if q < 0 or delta_H < 0:
        raise ValueError('Cortina: exige q >= 0 e sobreescavação >= 0.')
    if metodo not in E.METODOS:
        raise ValueError('Método do empuxo ativo deve ser Rankine ou Coulomb.')
    if passivo not in PASSIVO:
        raise ValueError("Passivo deve ser rankine (δ = 0) ou coulomb_phi3 (δ <= φ'/3) (D-79).")
    if not any(mefp is m or (isinstance(m, str) and mefp == m) for m in P.MEFP_MODOS):
        raise ValueError("MEFP: True, False ou 'se_coesivo' (D-144).")
    if mefp and mefp_gamma < 0:
        raise ValueError('MEFP: γ equivalente deve ser >= 0.')
    if z_fenda_max is not None and z_fenda_max < 0:
        raise ValueError('Profundidade máxima da água na fenda deve ser >= 0.')
    if empuxo not in EMPUXOS_CONTIDO:
        raise ValueError("Tipo de empuxo do lado contido: 'ativo', 'repouso' ou 'intermediario' "
                         "(item 8.37a, P2.3).")
    if fenda_camadas not in P.AGUA_FENDA_CAMADAS:
        raise ValueError("Água na fenda: 'nao_drenadas' ou 'todas' (item 8.41d).")
    if not 0. <= fracao_coesao <= 1.:
        raise ValueError("Fração de c' no ativo deve estar entre 0 e 1 (item 8.37a, P2.4).")
    gw = E.GAMMA_W if gamma_w is None else gamma_w
    zf = H + delta_H
    z_max = 4. * zf if z_max is None else float(z_max)
    if z_max <= zf + TOL:
        raise ValueError(f'z_max ({z_max:.3f} m) deve passar do fundo de cálculo ({zf:.3f} m).')
    zwc = math.inf if z_w_contido is None else max(float(z_w_contido), 0.)
    zwe = math.inf if z_w_escavado is None else max(float(z_w_escavado), 0.)
    perfil = _perfil(camadas, z_max)
    hip = []

    # coeficientes por camada (componentes horizontais)
    for k in perfil:
        if metodo == 'Rankine':
            k['Ka'] = E.ka_rankine(k['phi'])                       # Das cap. 7, β = 0
        else:
            dl = min(delta, k['phi'])
            k['Ka'] = E.ka_coulomb(k['phi'], dl) * math.cos(math.radians(dl))   # Das cap. 7
        k['Kac'] = termo_c_ativo(k['phi'], delta, metodo)
        if passivo == 'rankine':
            k['dp'] = 0.
            k['Kp'] = kp_rankine(k['phi'])
        else:
            k['dp'] = min(delta, k['phi'] / 3.)                    # D-79
            k['Kp'] = kp_coulomb(k['phi'], k['dp']) * math.cos(math.radians(k['dp']))
        # termo de c' do passivo com o Kp de Rankine (o menor; conservador — D-86)
        k['Kp_raiz'] = math.sqrt(kp_rankine(k['phi']))
        # item 8.37a (P2.3): coeficiente do lado CONTIDO da fase (ativo = o próprio Ka, bit a bit)
        k['Kc'] = k_contido(k['phi'], empuxo, k['Ka'])
    usa_c_ativo = coesao_ativo
    if coesao_ativo and metodo == 'Coulomb' and any(k['c'] > 0 for k in perfil):
        hip.append("Coulomb com c' no empuxo ativo: σa = Ka·cos δ·σ'v − 2c'·cos φ'·cos δ/(1 + sen(φ' + δ)), cunha de Coulomb com coesão no plano de ruptura e "
                   "sem adesão na parede; as parcelas do peso e de c' tomadas cada uma na sua pior cunha, do lado da segurança (item 8.46d).")
    # P2.3/D-153: em repouso/intermediário o c' do lado contido é desprezado (conservador)
    usa_c_contido = usa_c_ativo and empuxo == 'ativo'
    if empuxo != 'ativo':
        rot = ("repouso K0 = 1 − sen φ' (Jaky, 1944)" if empuxo == 'repouso' else
               "intermediário K = (Ka + K0)/2, K0 = 1 − sen φ' (Jaky, 1944)")
        hip.append(f"Empuxo do lado contido em {rot} — fase travada (MELHORIAS_CORTINAS P2.3; "
                   f"D-153); c' desprezado no lado contido e, nas fases (`segmento_fase`, "
                   f"D-153 hip. 3), também no ativo do lado escavado (conservador).")
    if usa_c_contido and fracao_coesao < 1.:
        hip.append(f"c' no ativo reduzido a {_txt(fracao_coesao)}·c' (critério de coesão da fase, "
                   f"MELHORIAS_CORTINAS P2.4; D-153).")

    # --- ativo (lado contido): σ'v = q + Σγ·Δz; σa = Ka·σ'v − 2c'√Ka >= 0 (Das, cap. 7);
    # item 8.37a: K = Kc da fase (Ka, K0 ou (Ka + K0)/2) e c'_fase = fração·c' (P2.3, P2.4)
    trs, sv = [], q
    min_sigma = []                     # D-172: 0,20·σz, efetivo e sem a sobrecarga
    for za, zb, k in _segmentos(perfil, 0., zwc, [zf]):
        g = _gamma_ef(k, za, zwc, gw)
        red = fracao_coesao * k['c'] * k['Kac'] if usa_c_contido else 0.
        trs.append((za, zb, k['Kc'] * sv - red, k['Kc'] * (sv + g * (zb - za)) - red, k['c'] > 0))
        min_sigma.append((za, zb, FATOR_MIN_SIGMA * (sv - q), FATOR_MIN_SIGMA * (sv - q + g * (zb - za))))
        sv += g * (zb - za)
    trs = _sem_tracao(trs)
    # fendas (zonas de tração, σa zerado): trechos contíguos com σa = 0 de comprimento > 0, no
    # topo OU no meio do perfil (camada coesiva abaixo de areia: zona a partir da interface) — D-86
    fendas = []
    if usa_c_contido:
        for z1, z2, v1, v2, ap in trs:
            if abs(v1) < 1e-12 and abs(v2) < 1e-12:
                if fendas and abs(fendas[-1][1] - z1) < TOL:
                    fendas[-1][1] = z2
                else:
                    fendas.append([z1, z2])
    fendas = [tuple(f) for f in fendas if f[1] - f[0] > TOL]
    # água das fendas (D-29, D-86; P1 do item 8.32, D-144): u = γw·(z − z_ini) de z_ini até
    # min(z_fim, z_fenda_max) de cada zona de tração, sem água abaixo (vale só o NA informado)
    fendas_agua = []
    if agua_na_fenda:
        for z_ini, z_fim in fendas:
            z_ag = z_fim if z_fenda_max is None else min(z_fim, float(z_fenda_max))
            partes = [(z_ini, z_ag)] if fenda_camadas == 'todas' else [
                (max(z_ini, k['z0']), min(z_ag, k['z1'])) for k in perfil if k['phi'] <= 0.]
            for a, b in partes:
                if b - a <= TOL:
                    continue
                if fendas_agua and abs(fendas_agua[-1][1] - a) < TOL:      # camadas φ' = 0 contíguas: uma coluna só
                    fendas_agua[-1] = (fendas_agua[-1][0], b)
                else:
                    fendas_agua.append((a, b))
    pts = [(0., 0.)]
    for z_ini, z_ag in fendas_agua:
        pts += [(z_ini, 0.), (z_ag, gw * (z_ag - z_ini)), (z_ag, 0.)]
    pts.append((z_max, 0.))
    u_f = Diagrama.de_pontos(pts) if fendas_agua else Diagrama.nulo(0., z_max)
    # MEFP efetiva (D-144): 'se_coesivo' e True → camadas com c' > 0 (com ou sem c' no ativo)
    por_sigma = mefp == P.MEFP_SIGMA
    mefp_on = mefp is True or mefp == 'se_coesivo' or por_sigma
    mefp_on = mefp_on and any(k['c'] > 0 for k in perfil)
    # envoltória ponto a ponto (P1.4; CIRIA C580): σa + u_fenda = máx[σa,ef + u_fenda; k_min·z], com
    # σa,ef >= 0 já cortado; guardada como σa = máx(σa,ef; k_min·z − u_fenda) nas camadas com c' > 0
    trs = _dividir(trs, u_f.quebras())
    ef = Diagrama(tuple(t[:4] for t in trs))
    if mefp_on and por_sigma:
        # D-172: mínimo 0,20·σz (EAB; GEO5, Manual 4); 3,80 = 0,20 × 19 kPa na tabela do Caso GEO5-A, com σz efetivo e sem a sobrecarga
        min_d = Diagrama(tuple(min_sigma)) - u_f
        trs = _dividir(trs, min_d.quebras())
        ativo_trs = _cortar_max_diag(trs, min_d)
        hip.append(f"Empuxo mínimo 0,20·σz nas camadas com c' > 0, com σz efetivo e sem a sobrecarga (opção de Critérios, D-172): σa + u_fenda = máx[máx(Ka·(q + σ'v) − c'·Kac; 0) + u_fenda; 0,20·σ'v].")
    elif mefp_on:
        lim_d = Diagrama.de_pontos([(0., 0.), (z_max, mefp_gamma * z_max)]) - u_f
        ativo_trs = _cortar_max_diag(trs, lim_d)
        hip.append(f"Pressão mínima de fluido equivalente k_min·z = {_U.gt(mefp_gamma, 'gradiente')}·z ({_U.ut('pressao')}) nas camadas "
                   f"com c' > 0, em envoltória ponto a ponto com o solo e a água na fenda: σa + u_fenda "
                   f"= máx[máx(Ka·(q + σ'v) − 2c'·√Ka; 0) + u_fenda; k_min·z] (CIRIA C580; D-76, D-86, "
                   f"D-144).")
    else:
        ativo_trs = [t[:4] for t in trs]
    ativo = Diagrama(tuple(ativo_trs))
    # termo da envoltória que governa por faixa (memória; D-144)
    governa = []
    for z1, z2, v1, v2 in ativo.trechos:
        m = (z1 + z2) / 2
        va, ve, vu = (v1 + v2) / 2, ef.valor(m), u_f.valor(m)
        termo = ('k_min' if mefp_on and va > ve + 1e-9 else 'agua_fenda' if vu > 1e-9
                 else 'solo' if va > 1e-9 else 'nulo')
        if governa and governa[-1][2] == termo and abs(governa[-1][1] - z1) < TOL:
            governa[-1][1] = z2
        else:
            governa.append([z1, z2, termo])

    # --- passivo (lado escavado, abaixo de z_f): σ'v = Σγ·Δz a partir de z_f;
    # σp = Kp·σ'v + 2c'√Kp (Das, cap. 7; Rankine c'–φ')
    ptrs = [(0., zf, 0., 0.)]
    ctrs = [(0., zf, 0., 0.)]          # só a parcela 2c'√Kp (item 8.10a: fica sem ganho 3D)
    sv = 0.
    for za, zb, k in _segmentos(perfil, zf, zwe, []):
        g = _gamma_ef(k, za, zwe, gw)
        cterm = 2. * k['c'] * k['Kp_raiz']
        ptrs.append((za, zb, k['Kp'] * sv + cterm, k['Kp'] * (sv + g * (zb - za)) + cterm))
        ctrs.append((za, zb, cterm, cterm))
        sv += g * (zb - za)
    passivo_d = Diagrama(tuple(ptrs))
    passivo_cd = Diagrama(tuple(ctrs))

    # --- inversão abaixo do ponto de rotação (item 8.4; Das, cap. 9, σ'7 = Kp·σ'v,contido −
    # Ka·σ'v,escavado no pé; Bowles, cap. 13). Só abaixo de z_f. D-87:
    # passivo do lado CONTIDO: σp_c = Kp·σ'v,c + 2c'√Kp com σ'v,c SEM a sobrecarga q (ação
    # variável favorável não considerada nas combinações — NBR 8681:2003; conservador);
    pctrs = [(0., zf, 0., 0.)]
    sv = 0.
    for za, zb, k in _segmentos(perfil, 0., zwc, [zf]):
        g = _gamma_ef(k, za, zwc, gw)
        if za >= zf - TOL:
            cterm = 2. * k['c'] * k['Kp_raiz']
            pctrs.append((za, zb, k['Kp'] * sv + cterm, k['Kp'] * (sv + g * (zb - za)) + cterm))
        sv += g * (zb - za)
    passivo_c = Diagrama(tuple(pctrs))
    # ativo do lado ESCAVADO: σa_e = Ka·σ'v,e (− parcela de c' só com `coesao_ativo`), sem
    # tração, com a MEFP medida do fundo de cálculo nas camadas com c' > 0 (o mesmo Ka do lado
    # contido; subtrair mais ativo é conservador)
    atrs, sv = [], 0.
    min_e = []
    for za, zb, k in _segmentos(perfil, zf, zwe, []):
        g = _gamma_ef(k, za, zwe, gw)
        red = fracao_coesao * k['c'] * k['Kac'] if usa_c_ativo else 0.
        atrs.append((za, zb, k['Ka'] * sv - red, k['Ka'] * (sv + g * (zb - za)) - red, k['c'] > 0))
        min_e.append((za, zb, FATOR_MIN_SIGMA * sv, FATOR_MIN_SIGMA * (sv + g * (zb - za))))
        sv += g * (zb - za)
    atrs = _sem_tracao(atrs)
    if mefp_on and por_sigma:
        atrs = _cortar_max_diag(atrs, Diagrama(tuple(min_e)))
    else:
        atrs = (_cortar_max(atrs, lambda z: mefp_gamma * (z - zf)) if mefp_on
                else [t[:4] for t in atrs])
    ativo_e = Diagrama(((0., zf, 0., 0.),) + tuple(atrs))

    # --- água (hidrostática dos dois lados, sem percolação — D-75)
    u_c = _u(None if zwc == math.inf else zwc, z_max, gw)
    if fendas_agua:
        # água de fenda (D-29, D-86, D-144) com o NA: vale o maior dos dois ponto a ponto
        # (conservador); abaixo do limite da fenda, só o NA
        u_c = u_c.maximo(u_f)
        lim = ('até o fim de cada zona de tração' if z_fenda_max is None else
               f'até z = {_txt(float(z_fenda_max))} m, sem água de fenda abaixo')
        onde = 'do ativo' if fenda_camadas == 'todas' else "em camada com φ' = 0 (nas camadas com φ' > 0, sem água na fenda)"
        hip.append(f"Zonas de tração {onde} tratadas como fendas com água, {lim} (D-29, D-86, "
                   f"D-144).")
    elif fendas and usa_c_contido and (fenda_camadas == 'todas' or (z_fenda_max is not None and z_fenda_max <= 0)):
        hip.append("Zonas de tração do ativo sem água na fenda (critério de Critérios; D-144)"
                   + ('.' if mefp_on else
                      "; sem pressão mínima de fluido equivalente, o empuxo ativo é nulo nelas "
                      "(a CIRIA C580 recomenda σa ≥ 5·z nos solos coesivos)."))
    if fendas and usa_c_contido and fenda_camadas != 'todas' and (z_fenda_max is None or z_fenda_max > 0):
        na_zona = [k for k in perfil if any(min(b, k['z1']) - max(a, k['z0']) > TOL for a, b in fendas)]
        if any(k['phi'] > 0 for k in na_zona):
            hip.append("Zonas de tração em camada com φ' > 0, sem água na fenda (decisão do engenheiro; D-29, D-86, D-144)"
                       + ('; vale a pressão mínima de fluido equivalente.' if mefp_on else
                          "; sem pressão mínima de fluido equivalente, o empuxo ativo é nulo nelas "
                          "(a CIRIA C580 recomenda σa ≥ 5·z nos solos coesivos)."))
        if any(all(abs(a - z_ini) > TOL for a, _ in fendas) for z_ini, _ in fendas_agua):
            hip.append("Coluna d'água da fenda a partir do topo da camada com φ' = 0, não do início da zona de tração, "
                       "por decisão do engenheiro.")
        for k in na_zona:
            if 0. < k['phi'] < PHI_QUASE_ZERO:
                hip.append(f"Camada com φ' = {str(round(k['phi'], 2)).replace('.', ',')}° tratada como drenada, sem água na fenda; com φ' = 0 exato, a fenda ficaria cheia "
                           f"e o resultado salta: conferir o parâmetro (aviso abaixo de {PHI_QUASE_ZERO:g}°, por decisão do engenheiro).")
    u_e = _u(None if zwe == math.inf else zwe, z_max, gw)

    quebras = sorted({round(z, 9) for d in (ativo, passivo_d, u_c, u_e) for z in d.quebras()})
    return PressoesCortina(
        H=float(H), delta_H=float(delta_H), z_fundo=zf, z_max=z_max, ativo=ativo,
        passivo=passivo_d, u_contido=u_c, u_escavado=u_e,
        Ka_camadas=tuple(k['Ka'] for k in perfil), Kp_camadas=tuple(k['Kp'] for k in perfil),
        delta_passivo=tuple(k['dp'] for k in perfil), fendas=tuple(fendas),
        quebras=tuple(quebras),
        z_w_contido=None if zwc == math.inf else zwc,
        z_w_escavado=None if zwe == math.inf else zwe,
        cota_topo=float(cota_topo), hipoteses=tuple(hip),
        passivo_contido=passivo_c, ativo_escavado=ativo_e, passivo_coesao=passivo_cd,
        phi_camadas=tuple((k['z0'], k['z1'], float(k['phi'])) for k in perfil),
        k0_camadas=tuple(k0_repouso(float(k['phi']), k.get('c') or 0., k.get('nu')) for k in perfil),
        agua_escavado='sem' if zwe == math.inf else 'informado',
        z_w_escavado_informado=None if zwe == math.inf else zwe,
        z_c=fendas[0][1] if fendas else None,
        z_fenda_lim=None if z_fenda_max is None else float(z_fenda_max),
        fendas_agua=tuple(fendas_agua), mefp_ativa=bool(mefp_on),
        k_min=float(mefp_gamma) if mefp_on and not por_sigma else 0.,
        governa=tuple(tuple(g) for g in governa), empuxo=empuxo,
        K_contido_camadas=tuple(k['Kc'] for k in perfil), fracao_coesao=float(fracao_coesao))


# ----------------------------------------------------------------------------- trecho
def camadas_trecho(segment):
    """Camadas do trecho CORTINA para o perfil abaixo do fundo (D-86, hip. 1): soil.layers (a
    última se prolonga até o pé, em `_perfil`) com o γsat do bloco solo como padrão da camada sem
    γsat; sem camadas, o solo homogêneo de Solo e cargas. Cópias (não altera o trecho)."""
    so = segment['soil']
    camadas = so.get('layers') or [dict(thickness=None, gamma=so['gamma'],
                                        gamma_sat=so.get('gamma_sat'), phi=so['phi'],
                                        c=so.get('c') or 0., nu=so.get('nu'))]
    camadas = [dict(k) for k in camadas]
    if so.get('layers') and so.get('gamma_sat') is not None:
        for k in camadas:              # γsat do bloco solo como padrão da camada sem γsat
            if k.get('gamma_sat') is None:
                k['gamma_sat'] = so['gamma_sat']
    return camadas


AGUA_ESCAVADO = ('fundo', 'informado', 'seco')     # cenários dos casos duplos (D-108)


def na_escavado_calculo(z_w_contido, z_w_escavado, z_fundo, cenario=None):
    """Nível d'água ADOTADO do lado escavado (item 8.19a; D-108; o 8.8/D-91 usa água no fundo).

    Profundidades do topo do terreno contido (None = sem NA); z_fundo = fundo de CÁLCULO H + ΔH.
    - sem NA do lado contido, ou NA do lado contido no fundo de cálculo ou abaixo dele: o NA
      do lado escavado como informado (None = sem água) — nada muda (D-86 hip. 8);
    - NA do lado contido ACIMA do fundo de cálculo e NA do lado escavado acima do fundo (ou no
      fundo): como informado (escavação inundada);
    - NA do lado contido ACIMA do fundo de cálculo e, do lado escavado, sem NA ou NA abaixo do
      fundo: CASO DUPLO — nenhum cenário é sempre o mais conservador. Abaixo do fundo, a
      resistência com água no fundo menos a resistência com o lado escavado seco é
      (z − z_f)·[γw − Kp/Fp·(γ − γ')]: a água no fundo dá MENOS resistência só se
      Kp/Fp·(γ − γ') > γw (φ' alto); com Kp/Fp·(γ − γ') < γw (φ' baixo) o seco governa. Cenários:
        sem NA do lado escavado: 'fundo' (água no fundo de cálculo, z = z_f → u_e = γw·(z − z_f)
          e γ' no σ'v do lado escavado — escavação drenada, como no 8.8) × 'seco' (sem água do lado
          escavado; fisicamente um LIMITE — lado escavado seco com o contido saturado);
        NA abaixo do fundo (rebaixamento por poços, não modelado): 'fundo' × 'informado' (o NA
          rebaixado).
      A ficha calcula os dois e adota o que governa (`ficha.ficha_trecho`); sem `cenario`, 'fundo'.
    Devolve dict(z, origem ('sem' | 'informado' | 'fundo' | 'seco'), duplo (bool), cenario,
    cenarios (os dois do caso duplo, ou ()))."""
    zc = None if z_w_contido is None else max(float(z_w_contido), 0.)
    ze = None if z_w_escavado is None else max(float(z_w_escavado), 0.)
    zf = float(z_fundo)
    if cenario is not None and cenario not in AGUA_ESCAVADO:
        raise ValueError("Cenário da água do lado escavado: 'fundo', 'informado' ou 'seco' "
                         "(D-108).")
    if zc is None or zc >= zf - TOL:
        return dict(z=ze, origem='sem' if ze is None else 'informado', duplo=False, cenario=None,
                    cenarios=())
    if ze is not None and ze <= zf + TOL:
        return dict(z=ze, origem='informado', duplo=False, cenario=None, cenarios=())
    outro = 'seco' if ze is None else 'informado'
    cen = cenario or 'fundo'
    if cen not in ('fundo', outro):
        raise ValueError(f"Cenário '{cen}' não se aplica: os cenários deste caso são 'fundo' e "
                         f"'{outro}' (D-108).")
    return dict(z=zf if cen == 'fundo' else ze, origem=cen, duplo=True, cenario=cen,
                cenarios=('fundo', outro))


def caso_duplo_trecho(segment):
    """`na_escavado_calculo` de um trecho CORTINA validado (cotas → z, fundo de cálculo)."""
    c, cc = segment['cortina'], segment['criteria']['cortina']
    H = c['H']
    zf = H + sobreescavacao(H, cc['sobreescavacao'], cc['sobreescavacao_fracao'],
                            cc['sobreescavacao_max'])
    topo = P.cota_topo_cortina(segment)
    zw = lambda cota: None if cota is None else topo - cota
    return na_escavado_calculo(zw(c.get('na_contido')), zw(c.get('na_escavado')), zf)


def _txt(v):
    return f'{v:.2f}'.replace('.', ',')


def interfaces_camadas(segment, z_pe=None):
    """Profundidades (m, do topo do terreno contido) das interfaces entre as camadas do trecho, só acima de `z_pe` se dado (item 8.42)."""
    zs, z = [], 0.
    for k in (segment['soil'].get('layers') or [])[:-1]:
        z += k['thickness']
        if z_pe is None or z < z_pe - TOL:
            zs.append(z)
    return zs


def resumo_camadas(segment, z_pe=None):
    """Camadas do trecho para a tela e a Memória (item 8.42): nome (vazio, sem nome), z0, cota_topo, cota_base (None na última, que vai até o pé, se `z_pe` não é dado),
    phi, Ka e Kp; as que começam abaixo de `z_pe` ficam de fora."""
    topo = P.cota_topo_cortina(segment)
    H = segment['cortina']['H']
    layers = segment['soil'].get('layers') or [{}]
    # z_max além de todas as camadas: `phi_camadas` para em z_max, e a sondagem pode ir além de 4·H
    pc = pressoes_trecho(segment, z_max=max(4. * H, (z_pe or 0.) + 1., sum(k.get('thickness', 0.) for k in layers) + 1.))
    z, out = 0., []
    for i, k in enumerate(layers):
        if z_pe is not None and z >= z_pe - TOL:
            break
        z1 = None if i == len(layers) - 1 else z + k['thickness']
        if z_pe is not None and (z1 is None or z1 > z_pe):
            z1 = z_pe
        out.append(dict(nome=k.get('name') or '', numero=i + 1, z0=z, z1=z1, cota_topo=topo - z, cota_base=None if z1 is None else topo - z1,
                        phi=pc.phi_camadas[i][2], Ka=pc.Ka_camadas[i], Kp=pc.Kp_camadas[i]))
        if z1 is None:
            break
        z = z1
    return out


def limite_fenda(cc, H, delta_H):
    """Profundidade máxima da água nas fendas de tração do ativo (m, do topo do terreno contido) pelo
    critério `z_fenda_max` (item 8.32, P1 da especificação MELHORIAS_CORTINAS; D-144):
    - 'ate_zc' → None (toda a zona de tração, até z_c; comportamento até o 8.31);
    - 'ate_H' → fundo de CÁLCULO H + ΔH (a água fica em min(z_c, H + ΔH); leitura da linha T1-B da
      especificação, "fundo de cálculo (6,70 m)" — com o fundo de projeto H o T1-B sai 4 % a 7 %
      abaixo do oráculo, D-144);
    - 'valor' → `z_fenda_max_valor`;
    - 'sem_agua' → 0 (sem água na fenda).
    Bloco sem o campo (só em chamadas diretas; o validate preenche 'ate_H'): 'ate_H' (D-151)."""
    modo = cc.get('z_fenda_max', 'ate_H')
    if modo == 'ate_zc':
        return None
    if modo == 'ate_H':
        return float(H) + float(delta_H)
    if modo == 'valor':
        return float(cc['z_fenda_max_valor'])
    if modo == 'sem_agua':
        return 0.
    raise ValueError(f"z_fenda_max: {modo!r} não é 'ate_zc', 'ate_H', 'valor' nem 'sem_agua'.")


def pressoes_trecho(segment, z_max=None, gamma_w=None, agua_na_fenda=True, agua_escavado=None):
    """Diagramas de um trecho CORTINA validado por project.validate: H, NA (cotas → z = topo −
    cota, D-83) e Critérios (método do ativo, sobreescavação, MEFP, passivo, c' do ativo —
    D-76, D-79, D-86).
    Camadas de soil.layers com a última prolongada até o pé (D-86); sem camadas, o solo
    homogêneo de Solo e cargas. Exige terreno horizontal (β = 0).
    Água do lado escavado pela regra de `na_escavado_calculo` (item 8.19a, D-108);
    `agua_escavado` escolhe o cenário do caso duplo ('fundo', 'seco' ou 'informado')."""
    if segment.get('typology') != 'CORTINA':
        raise ValueError(f'Trecho {segment.get("name", "")}: os diagramas da cortina exigem a '
                         f'tipologia CORTINA.')
    so, c = segment['soil'], segment['cortina']
    if abs(so.get('beta') or 0.) > TOL:
        raise ValueError('Cortina: terreno contido inclinado (β ≠ 0) não implementado nesta versão '
                         '— use β = 0.')
    cc = segment['criteria']['cortina']
    H = c['H']
    topo = P.cota_topo_cortina(segment)
    dH = sobreescavacao(H, cc['sobreescavacao'], cc['sobreescavacao_fracao'],
                        cc['sobreescavacao_max'])
    camadas = camadas_trecho(segment)
    zw = lambda cota: None if cota is None else topo - cota
    zc, ze_inf = zw(c.get('na_contido')), zw(c.get('na_escavado'))
    zf = H + dH
    agua = na_escavado_calculo(zc, ze_inf, zf, agua_escavado)
    # item 8.37a (D-153): trecho DERIVADO de uma fase (`verificacao`, chave interna `_fase`) — tipo
    # de empuxo do lado contido e fração de c' no ativo; trecho sem fase: ativo, fração 1 (o atual)
    fase = segment.get('_fase') or {}
    pc = pressoes(H, camadas, q=so.get('q') or 0., metodo=segment['criteria']['method'],
                  delta=so.get('delta') or 0., passivo=cc['delta_passivo'], delta_H=dH,
                  z_w_contido=zc, z_w_escavado=agua['z'],
                  mefp=cc['mefp'], mefp_gamma=cc['mefp_gamma'],
                  coesao_ativo=cc.get('coesao_ativo', False),
                  agua_na_fenda=agua_na_fenda, gamma_w=gamma_w, z_max=z_max, cota_topo=topo,
                  z_fenda_max=limite_fenda(cc, H, dH),
                  fenda_camadas=cc.get('agua_fenda_camadas', 'nao_drenadas'),
                  empuxo=fase.get('tipo_empuxo') or 'ativo',
                  fracao_coesao=fase.get('fracao_ativo', 1.))
    ze_inf = None if ze_inf is None else max(float(ze_inf), 0.)
    hip = list(pc.hipoteses)
    if agua['duplo']:
        txt = {'fundo': f"água do lado escavado no fundo de cálculo (z = {_txt(zf)} m; escavação "
                        f"drenada, como na ruptura hidráulica, D-91): u_e = γw·(z − z_f) e γ' = "
                        f"γsat − γw no σ'v do lado escavado",
               'seco': 'lado escavado sem água (cenário-limite)',
               'informado': ('NA do lado escavado rebaixado como informado (z = '
                             + ('' if ze_inf is None else _txt(ze_inf)) + ' m)')
               }[agua['cenario']]
        situ = ('sem NA do lado escavado' if ze_inf is None else
                f'NA do lado escavado informado ABAIXO do fundo (z = {_txt(ze_inf)} m; rebaixamento '
                f'por poços, não modelado)')
        hip.append(f"Água do lado escavado (D-108, item 8.19a): NA do lado contido a z = "
                   f"{_txt(zc)} m (acima do fundo de cálculo z_f = {_txt(zf)} m) e {situ}. "
                   f"Cenário desta análise: {txt}. A ficha calcula os dois cenários "
                   f"({' × '.join(agua['cenarios'])}) e adota o que governa; os esforços fazem a "
                   f"envoltória.")
    return replace(pc, hipoteses=tuple(hip), agua_escavado=agua['origem'],
                   z_w_escavado_informado=ze_inf, z_fenda_modo=cc.get('z_fenda_max', 'ate_H'))

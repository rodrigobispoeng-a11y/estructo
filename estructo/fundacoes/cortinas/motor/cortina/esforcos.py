"""Esforços na estaca da cortina em balanço (item 8.7): M(z) e V(z) ao longo de toda a estaca, por
estaca armada e por metro de cortina; Mmáx no ponto de cortante nulo, Vmáx; valores de cálculo com
γf (D-67, D-90). Cálculo puro, sem Streamlit. Unidades: kN, m, kPa.

Referências:
- Das, B. M., *Principles of Foundation Engineering*, 7ª ed. (Cengage, 2011), cap. 9, "Cantilever
  sheet piling penetrating sandy soil": momento máximo no ponto de cortante nulo, a z' abaixo do
  ponto de pressão nula, P = ½·z'²·(Kp − Ka)·γ' e Mmáx = P·(z̄ + z') − [½·γ'·z'²·(Kp − Ka)]·z'/3;
- Bowles, J. E., *Foundation Analysis and Design*, 5ª ed., cap. 13 (diagramas de cortante e momento
  da cortina em balanço por integração da pressão líquida);
- Padfield, C. J. & Mair, R. J., CIRIA Report 104 (1984) e Gaba et al., CIRIA C580 (2003): momentos
  com o passivo reduzido (Fp) × com o passivo pleno (D-67);
- NBR 8681:2003 e NBR 6118:2026, 11.7 e Tab. 11.1 (γf das ações; Md = γf·Mk, Vd = γf·Vk — D-67).

Convenções (D-83, D-86, D-87):
- z = profundidade a partir do topo do terreno contido, para baixo (z = 0 no topo; a viga de
  coroamento e o trecho acima do arrasamento recebem a mesma pressão — o diagrama começa em 0);
- p(z) > 0 empurra a estaca para a escavação (convenção de `pressoes`);
- V(z) = ∫₀ᶻ p(ζ) dζ + Σ forças concentradas acima de z (> 0: para a escavação);
- M(z) = ∫₀ᶻ p(ζ)·(z − ζ) dζ + Σ F_i·(z − z_i) (> 0 traciona a face do lado CONTIDO — balanço
  empurrado para a escavação);
- exatos por trechos: em cada trecho linear de p (p = p1 + k·t, t = z − z1),
  V = V1 + p1·t + k·t²/2 e M = M1 + V1·t + p1·t²/2 + k·t³/6;
- topo livre: V(0) = M(0) = 0; equilíbrio (ΣH = 0, ΣM = 0) ⇔ V(pé) = M(pé) = 0.

Modelos (o equilíbrio adotado em `ficha`, já POR ESTACA ARMADA quando vem de `ficha_trecho`/
`ficha_projeto` — a largura NÃO é reaplicada aqui):
- método completo: a pressão líquida final do equilíbrio (`Equilibrio.liquida`, com a transição
  linear ou o degrau abaixo do ponto de rotação) até o pé do equilíbrio;
- Blum simplificado: a pressão líquida p_sup acima de z0 e a CONTRAFORÇA C concentrada em z0 (V
  salta de −C para 0); abaixo de z0 pressão nula (o acréscimo de 20 % só mobiliza C) → V = M = 0 de
  z0 ao pé. M(z0) = ΣM(z0) = 0 por construção (Hachich et al.; CIRIA 104; D-88).
- abaixo do pé do equilíbrio, até o pé ADOTADO (mais longo: γ da ficha, regra 'maior'), pressão
  nula (V = M = 0) — o modelo de equilíbrio-limite não atribui pressão a esse comprimento.

D-67 (Mk e Vk; D-90 detalha):
- (a) 'projeto': o equilíbrio de projeto (passivo /Fp; no modo γ da ficha, Fp = 1);
- (b) passivo PLENO (Fp = 1) com a ficha ADOTADA:
  (b1) 'pleno': o equilíbrio-limite com Fp = 1 do mesmo método (`eq_sem_fator`): o Mmáx fica acima
       do início da inversão, onde a pressão é p_sup(Fp = 1) — não depende do pé (regra de Das);
  (b2) 'pleno_pe_fixo' (com as pressões `pc`): pé FIXO no adotado, p_sup(Fp = 1) acima de z_t e,
       de z_t ao pé, o triângulo de inversão com o valor no pé Δ' <= Δ = p_inv(pé) − p_sup(pé)
       escolhido para fechar ΣH E ΣM: Δ'·h/2 = −F, Δ'·h²/6 = −M_pé → h = 3·M_pé/F,
       Δ' = −2F/h (F = ∫₀^pé p_sup, M_pé = ∫₀^pé p_sup·(pé − z)); estaticamente admissível
       (Δ' <= Δ ⇔ pé adotado >= pé do equilíbrio com Fp = 1). Forma linear (Das) mesmo com a
       inversão 'degrau' (com o pé fixo o degrau não tem incógnita para fechar ΣM).
       SÓ INFORMATIVO (revisão do 8.7; de novo desde o 8.40b, D-158): não é limite superior — é a
       distribuição admissível mínima, que cresce sem limite com o pé (em estaca longa põe a transição
       logo abaixo do fundo) e penalizaria a ficha longa imposta; não governa Mk nem Vk.
  Regra 'maior' (D-65) com os dois métodos calculados: (a) e (b1) também do método NÃO adotado
  ('projeto_completo'/'pleno_completo' ou 'projeto_blum'/'pleno_blum') — envoltória dos dois
  métodos (a C de Blum e o cortante do completo entram em Vk mesmo com o outro adotado).
  Mk = máximo de |M| entre os casos (a) e (b1) (dos métodos calculados); Vk idem (podem governar
  casos diferentes).
- Md = γf·Mk, Vd = γf·Vk (NBR 8681; NBR 6118:2026, Tab. 11.1).

Item 8.34 (P4 da especificação MELHORIAS_CORTINAS; D-146) — origem de Mk/Vk, critério
`criteria['cortina']['origem_Mk_Vk']` (a FICHA continua do equilíbrio com Fp em todas):
- 'A' (comportamento até o 8.33; arquivos salvos sem a chave): Mk, Vk = máx(|M|, |V|) entre (a) e
  (b1), como acima; Md = γf·Mk, Vd = γf·Vk;
- 'B' (padrão, decisão do engenheiro, D-143 q.4; regra revista no item 8.40b, D-158, que revisa a D-146, decidida
  pelo engenheiro em 2026-11-01): passivo PLENO, sem o Fp (CIRIA C580: o equilíbrio com o passivo reduzido
  não é um estado real e superestima os momentos; com o γf, dupla majoração). Mk e Vk = máximos do equilíbrio-
  limite com Fp = 1 dos métodos e cenários calculados, os casos (b1); Md = γf·Mk, Vd = γf·Vk. Só informativos:
  o pé fixo (b2) e a viga sobre molas com as cargas CARACTERÍSTICAS na ficha adotada (`caso_viga`), com aviso
  quando o M da viga passa o do (b1) em mais de 5 % (`aviso_viga`);
- 'C' (fatorada nas ações, equivalente ao EC7 DA1-C1 — EN 1997-1:2004, 2.4.7.3.4.2 e A.3: A1 nas
  ações, M1 = R1 = 1,0): AÇÕES × γf e o passivo pleno sem fator (`fatorar_acoes`): empuxo ativo de terra
  (lado contido e, abaixo do ponto de rotação, do lado escavado — já com a sobrecarga, a coesão, a fenda e
  a MEFP) e água dos DOIS lados (fonte única, EN 1997-1, 2.4.2(9)P, nota: γ único sobre a água líquida)
  × γf; passivo dos dois lados × 1,0. γf = o γf único dos Critérios (`gamma_f_trecho`: maior entre γ do
  empuxo, γ da sobrecarga com q > 0 e γ da água com NA/fenda — NBR 8681:2003; padrões 1,4), não os 1,35/1,5
  do EC7. Os esforços já saem de cálculo: Md e Vd = máximos dos equilíbrios-limite com as pressões fatoradas
  e Fp = 1 (`FI.equilibrio`/`FI.equilibrio_blum` sobre `fatorar_acoes(pc)`, mesmo método e inversão do
  (b1)), sem o pé fixo (8.40b, D-158); γf NÃO é reaplicado; Mk e Vk mostrados = Md/γf e Vd/γf (equivalentes,
  para os diagramas e a memória).
- Com o pé adotado mais curto que o do equilíbrio-limite com Fp = 1, ou sem as pressões `pc`: B e C caem na
  opção A (hipótese conservadora, D-146), com a nota nas hipóteses.
- O momento de SERVIÇO (ELS) NÃO segue a origem do ELU: é sempre o equilíbrio-limite com Fp = 1 nas
  cargas da combinação frequente (item 8.40b2, D-160, revê a D-152; a D-152 revê a D-94 hip. 1 e a nota
  da D-146 "ELS pela opção A"); ver `fissuracao_circular`.
As três opções são sempre calculadas (`EsforcosCortina.opcoes`): a memória mostra a adotada e,
como linhas informativas, o Md das outras duas.
"""
import math
from dataclasses import dataclass, field, replace

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
from estructo.fundacoes.cortinas.motor.cortina import largura as LG
from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
from estructo.fundacoes.cortinas.motor.cortina.pressoes import Diagrama
from estructo.fundacoes.cortinas.motor import unidades as _U  # item 8.78b: textos no sistema da tela

ATENDE, NAO_VERIFICADO = EST.ATENDE, EST.NAO_VERIFICADO
TOL = 1e-9
PASSO = 0.10                     # m, espaçamento máximo dos pontos das listas z, V, M
NOMES_CASOS = {
    'projeto': 'equilíbrio de projeto (passivo /Fp)',
    'pleno': 'passivo pleno (Fp = 1), equilíbrio-limite do método',
    'pleno_pe_fixo': 'passivo pleno (Fp = 1) com o pé adotado fixo',
    'projeto_completo': 'equilíbrio de projeto do método completo (não adotado)',
    'pleno_completo': 'passivo pleno (Fp = 1) do método completo (não adotado)',
    'projeto_blum': 'equilíbrio de projeto de Blum (não adotado)',
    'pleno_blum': 'passivo pleno (Fp = 1) de Blum (não adotado)',
    # caso duplo da água do lado escavado (D-108): o cenário que não governa a ficha
    'projeto_completo_agua': 'equilíbrio de projeto do método completo, outro cenário de água '
                             'do lado escavado',
    'pleno_completo_agua': 'passivo pleno (Fp = 1) do método completo, outro cenário de água do '
                           'lado escavado',
    'projeto_blum_agua': 'equilíbrio de projeto de Blum, outro cenário de água do lado escavado',
    'pleno_blum_agua': 'passivo pleno (Fp = 1) de Blum, outro cenário de água do lado escavado',
    # item 8.34 (P4; D-146): casos de pé fixo (só informativos no ELU, D-158)
    'pleno_pe_fixo_agua': 'passivo pleno (Fp = 1) com o pé adotado fixo, outro cenário de água do '
                          'lado escavado',
    'fatorado_pe_fixo': 'ações × γf e passivo pleno com o pé adotado fixo (EC7 DA1-C1)',
    # item 8.40b (D-158): viga sobre molas com as cargas características na ficha adotada
    'viga_molas': 'viga sobre molas, cargas características, ficha adotada',
    'viga_molas_agua': 'viga sobre molas, cargas características, ficha adotada, outro cenário de água do '
                       'lado escavado',
    # item 8.36 (P6; D-152): pé fixo da combinação frequente, só informativo desde o 8.40b2 (D-160)
    'servico_pe_fixo': 'passivo pleno (Fp = 1) com o pé adotado fixo, combinação frequente',
    'servico_pe_fixo_agua': 'passivo pleno (Fp = 1) com o pé adotado fixo, combinação frequente, '
                            'outro cenário de água do lado escavado',
    'fatorado_pe_fixo_agua': 'ações × γf e passivo pleno com o pé adotado fixo, outro cenário de '
                             'água do lado escavado',
    # opção C, envoltória do cortante (decisão do engenheiro 2026-10-28 01:20Z para B, D-146)
    'ec7_c2_completo': "EC7 DA1-C2: φd, c'd, qd, Fp = 1, sem γf, método completo",
    'ec7_c2_blum': "EC7 DA1-C2: φd, c'd, qd, Fp = 1, sem γf, Blum",
    'ec7_c2_completo_agua': "EC7 DA1-C2: φd, c'd, qd, Fp = 1, sem γf, método completo, outro cenário de água do lado escavado",
    'ec7_c2_blum_agua': "EC7 DA1-C2: φd, c'd, qd, Fp = 1, sem γf, Blum, outro cenário de água do lado escavado",
    'fatorado_limite_completo': 'ações × γf e passivo pleno, equilíbrio-limite do método completo',
    'fatorado_limite_blum': 'ações × γf e passivo pleno, equilíbrio-limite de Blum',
    'fatorado_limite_completo_agua': 'ações × γf e passivo pleno, equilíbrio-limite do método '
                                     'completo, outro cenário de água do lado escavado',
    'fatorado_limite_blum_agua': 'ações × γf e passivo pleno, equilíbrio-limite de Blum, outro '
                                 'cenário de água do lado escavado',
}
# item 8.34 (P4; D-146) e 8.40b (D-158): origem de Mk/Vk — A máx(Fp; pleno), B passivo pleno pelo equilíbrio-
# limite (padrão), C ações × γf com passivo pleno (EC7 DA1-C1)
ORIGENS = ('A', 'B', 'C')
NOMES_ORIGEM = {
    'A': 'A — maior entre o equilíbrio com Fp e o passivo pleno',
    'B': 'B — passivo pleno (Fp = 1), equilíbrio-limite',
    'C': 'C — ações × γf e passivo pleno, equilíbrio-limite (EC7 DA1-C1)',
}
CASOS_B = ('pleno_pe_fixo', 'pleno_pe_fixo_agua')     # pé fixo: só informativo (D-158, D-160)
CASOS_VIGA = ('viga_molas', 'viga_molas_agua')        # item 8.40b (D-158): só informativos, com aviso
FATOR_AVISO_VIGA = 1.05                               # M da viga > 1,05·M do (b1) → aviso (D-158)
CASOS_C = ('fatorado_pe_fixo', 'fatorado_pe_fixo_agua')
CASOS_C_LIMITE = ('fatorado_limite_completo', 'fatorado_limite_blum', 'fatorado_limite_completo_agua',
                  'fatorado_limite_blum_agua')     # Md e Vd da C (D-158)
CASOS_EC7_C2 = ('ec7_c2_completo', 'ec7_c2_blum', 'ec7_c2_completo_agua', 'ec7_c2_blum_agua')    # item 8.41b (D-164)
INFORMATIVOS = CASOS_B + CASOS_C + CASOS_C_LIMITE + CASOS_VIGA + CASOS_EC7_C2   # fora da opção A (D-90 hip. 5; D-146; D-158)


def _n(v, casas=2):
    return f'{v:.{casas}f}'.replace('.', ',')


# ----------------------------------------------------------------------------- curvas exatas
@dataclass(frozen=True)
class Curvas:
    """V(z) e M(z) exatos de uma pressão linear por trechos com forças concentradas.
    `trechos` = ((z1, z2, p1, p2, V1, M1), ...), com V1 e M1 logo abaixo de z1 (já com a força
    concentrada em z1, se houver); `forcas` = ((z, F), ...)."""
    trechos: tuple
    forcas: tuple = ()

    @property
    def z_ini(self):
        return self.trechos[0][0]

    @property
    def z_fim(self):
        return self.trechos[-1][1]

    @staticmethod
    def _vm(tr, z):
        z1, z2, p1, p2, V1, M1 = tr
        t = min(max(z - z1, 0.), z2 - z1)
        k = (p2 - p1) / (z2 - z1)
        return (V1 + p1 * t + k * t * t / 2,
                M1 + V1 * t + p1 * t * t / 2 + k * t ** 3 / 6)

    def _trecho(self, z, lado):
        tr = self.trechos
        if lado == 'acima':
            return next((t for t in tr if t[0] + TOL < z <= t[1] + TOL), tr[0])
        return next((t for t in tr if t[0] - TOL <= z < t[1] - TOL), tr[-1])

    def V(self, z, lado='abaixo'):
        """Cortante em z (kN/m ou kN/estaca); numa força concentrada, `lado` 'acima' (z⁻) ou
        'abaixo' (z⁺). No fim, 'abaixo' inclui uma força concentrada no próprio pé."""
        v = self._vm(self._trecho(z, lado), z)[0]
        if lado == 'abaixo' and z >= self.z_fim - TOL:
            v += sum(F for zf, F in self.forcas if abs(zf - self.z_fim) <= TOL)
        return v

    def M(self, z):
        """Momento em z (contínuo)."""
        return self._vm(self._trecho(z, 'abaixo'), z)[1]

    # --- pontos notáveis
    def raizes_V(self):
        """Profundidades em que V troca de sinal: dentro dos trechos (raiz da quadrática) e nas
        forças concentradas em que o salto passa por zero."""
        out = []
        for z1, z2, p1, p2, V1, M1 in self.trechos:
            L = z2 - z1
            a, b, c = (p2 - p1) / L / 2, p1, V1
            for t in _raizes_quad(a, b, c, L):
                va = self.V(z1 + max(t - 1e-7, 0.), 'abaixo')
                vb = self.V(z1 + min(t + 1e-7, L), 'abaixo')
                if va * vb < 0:
                    out.append(z1 + t)
        for zf, F in self.forcas:
            va, vb = self.V(zf, 'acima'), self.V(zf, 'abaixo')
            if va * vb < 0 or (abs(vb) < 1e-9 and abs(va) > 1e-9):
                out.append(zf)
        return sorted(out)

    def candidatos_V(self):
        """[(z, V)]: extremos de V — pontas dos trechos (os dois lados das forças) e pontos de
        pressão nula dentro dos trechos (V' = p = 0)."""
        out = []
        for tr in self.trechos:
            z1, z2, p1, p2, V1, M1 = tr
            out.append((z1, V1))
            out.append((z2, self._vm(tr, z2)[0]))
            if p1 * p2 < 0:
                zr = z1 + (z2 - z1) * p1 / (p1 - p2)
                out.append((zr, self._vm(tr, zr)[0]))
        for zf, F in self.forcas:
            out += [(zf, self.V(zf, 'acima')), (zf, self.V(zf, 'abaixo'))]
        return out

    def candidatos_M(self):
        """[(z, M)]: extremos de M — raízes de V (cortante nulo) e pontas."""
        zs = [self.z_ini, self.z_fim] + [t[1] for t in self.trechos] + self.raizes_V()
        return [(z, self.M(z)) for z in zs]

    def pontos(self, passo=PASSO, extras=()):
        """Listas (z, V, M) para desenho e memória: quebras, forças (z repetido com V antes e
        depois do salto), pontos notáveis e subdivisões <= passo."""
        zs = set()
        for z1, z2, *_ in self.trechos:
            n = max(1, math.ceil((z2 - z1) / passo - 1e-9))
            zs.update(z1 + (z2 - z1) * i / n for i in range(n + 1))
        zs.update(self.raizes_V())
        zs.update(z for z, _ in self.candidatos_V())
        zs.update(z for z in extras if self.z_ini - TOL <= z <= self.z_fim + TOL)
        lista = []
        for z in sorted(zs):
            if lista and z - lista[-1] <= 1e-9:
                continue
            lista.append(z)
        zf_forcas = [zf for zf, _ in self.forcas]
        Z, V, M = [], [], []
        for z in lista:
            if any(abs(z - zf) <= TOL for zf in zf_forcas):
                Z += [z, z]
                V += [self.V(z, 'acima'), self.V(z, 'abaixo')]
                M += [self.M(z)] * 2
            else:
                Z.append(z)
                V.append(self.V(z, 'abaixo'))
                M.append(self.M(z))
        return Z, V, M


def _raizes_quad(a, b, c, L):
    """Raízes de a·t² + b·t + c = 0 em [0, L]."""
    esc = max(abs(a) * L * L, abs(b) * L, abs(c), 1e-30)
    if abs(a) * L * L <= 1e-12 * esc:
        if abs(b) * L <= 1e-12 * esc:
            return []
        ts = [-c / b]
    else:
        d = b * b - 4 * a * c
        if d < 0:
            if d > -1e-12 * b * b:
                d = 0.
            else:
                return []
        r = math.sqrt(d)
        # forma estável (evita cancelamento)
        q = -(b + math.copysign(r, b)) / 2
        ts = [q / a, c / q] if q != 0 else [0.]
    return sorted({min(max(t, 0.), L) for t in ts if -1e-9 * max(L, 1) <= t <= L * (1 + 1e-9)})


def curvas(liquida, forcas=(), z_fim=None):
    """Integra a pressão líquida `liquida` (Diagrama de 0 ao fim) com forças concentradas
    `forcas` = [(z, F)] (F > 0 para a escavação) → `Curvas`. z_fim > fim do diagrama: prolonga
    com pressão nula (abaixo do pé do equilíbrio). O topo é livre (V = M = 0 em z_ini)."""
    d = liquida
    if z_fim is not None and z_fim > d.z_fim + TOL:
        d = Diagrama(d.trechos + ((d.z_fim, float(z_fim), 0., 0.),))
    forcas = tuple((float(z), float(F)) for z, F in forcas)
    for z, _ in forcas:
        if not d.z_ini - TOL <= z <= d.z_fim + TOL:
            raise ValueError(f'Força concentrada em z = {z:.3f} m fora da estaca.')
    # divide os trechos nas forças internas
    cortes = sorted(z for z, _ in forcas if d.z_ini + TOL < z < d.z_fim - TOL)
    trs = []
    for z1, z2, v1, v2 in d.trechos:
        pts = [z1] + [z for z in cortes if z1 + TOL < z < z2 - TOL] + [z2]
        for a, b in zip(pts, pts[1:]):
            f = lambda z: v1 + (v2 - v1) * (z - z1) / (z2 - z1)
            trs.append((a, b, f(a), f(b)))
    out, V, M = [], 0., 0.
    for z1, z2, p1, p2 in trs:
        V += sum(F for zf, F in forcas if abs(zf - z1) <= TOL)
        tr = (z1, z2, p1, p2, V, M)
        out.append(tr)
        V, M = Curvas._vm(tr, z2)
    return Curvas(tuple(out), forcas)


# ----------------------------------------------------------------------------- casos
@dataclass(frozen=True)
class CasoEsforcos:
    """Esforços de um equilíbrio (na unidade da ficha: por estaca armada ou por metro).
    Mmax/Vmax com sinal (o de maior módulo); Mk = |Mmax|, Vk = |Vmax|."""
    nome: str
    descricao: str
    Fp: float
    z_pe: float                 # fim do diagrama (pé do equilíbrio ou o adotado, o maior)
    curvas: Curvas
    z: tuple
    V: tuple
    M: tuple
    Mmax: float
    z_Mmax: float
    Vmax: float
    z_Vmax: float
    Vmax_acima: float           # max |V| de 0 a z_Mmax
    Vmax_abaixo: float          # max |V| de z_Mmax ao pé
    V_pe: float                 # V logo abaixo do pé (≈ 0: ΣH)
    M_pe: float                 # M no pé (≈ 0: ΣM)
    forcas: tuple = ()
    nota: str = ''
    molas_correlacao: bool = False   # viga sobre molas (D-158): alguma mola veio de correlação

    @property
    def Mk(self):
        return abs(self.Mmax)

    @property
    def Vk(self):
        return abs(self.Vmax)


def caso(nome, liquida, forcas=(), z_fim=None, Fp=1., descricao=None, nota='', passo=PASSO):
    """Esforços de uma pressão líquida (com forças concentradas) → `CasoEsforcos`."""
    c = curvas(liquida, forcas, z_fim)
    cm = c.candidatos_M()
    zM, Mm = max(cm, key=lambda t: (abs(t[1]), -t[0]))
    cv = c.candidatos_V()
    zV, Vm = max(cv, key=lambda t: (abs(t[1]), -t[0]))
    acima = [abs(v) for z, v in cv if z <= zM + TOL]
    abaixo = [abs(v) for z, v in cv if z >= zM - TOL]
    Z, V, M = c.pontos(passo, extras=(zM, zV))
    return CasoEsforcos(nome=nome, descricao=descricao or NOMES_CASOS.get(nome, nome), Fp=Fp,
                        z_pe=c.z_fim, curvas=c, z=tuple(Z), V=tuple(V), M=tuple(M), Mmax=Mm,
                        z_Mmax=zM, Vmax=Vm, z_Vmax=zV, Vmax_acima=max(acima, default=0.),
                        Vmax_abaixo=max(abaixo, default=0.), V_pe=c.V(c.z_fim, 'abaixo'),
                        M_pe=c.M(c.z_fim), forcas=tuple(forcas), nota=nota)


def caso_equilibrio(nome, eq, z_fim=None, passo=PASSO):
    """`CasoEsforcos` de um `ficha.Equilibrio` (completo: a pressão líquida final até o pé) ou
    `ficha.EquilibrioBlum` (p_sup até z0 + contraforça C concentrada em z0 e pressão nula abaixo)."""
    if isinstance(eq, FI.EquilibrioBlum):
        zf = max(eq.z_pe, eq.z0) if z_fim is None else max(z_fim, eq.z0)
        nota = (f'Blum: contraforça C = {_n(_U.vt(eq.C, 'forca'), _U.ct(1))} concentrada em z0 = {_n(eq.z0)} m (V salta '
                f'de −C a 0); pressão nula de z0 ao pé (D-88, D-90).')
        return caso(nome, eq.liquida, forcas=((eq.z0, eq.C),), z_fim=zf, Fp=eq.Fp, nota=nota,
                    passo=passo)
    zf = eq.z_pe if z_fim is None else max(z_fim, eq.z_pe)
    return caso(nome, eq.liquida, z_fim=zf, Fp=eq.Fp, passo=passo)


def curvas_equilibrio(eq, z_fim=None):
    """Só as `Curvas` de `caso_equilibrio(…, eq, z_fim).curvas` (mesmos dados, mesma conta), sem os
    pontos de desenho nem os extremos — item 8.36b (deslocamento do topo, método (a), D-99)."""
    if isinstance(eq, FI.EquilibrioBlum):
        zf = max(eq.z_pe, eq.z0) if z_fim is None else max(z_fim, eq.z0)
        return curvas(eq.liquida, ((eq.z0, eq.C),), zf)
    zf = eq.z_pe if z_fim is None else max(z_fim, eq.z_pe)
    return curvas(eq.liquida, (), zf)


@dataclass(frozen=True)
class PeFixo:
    """Distribuição com o pé fixo e passivo pleno (Fp) acima da transição (D-67 (b2), D-90)."""
    z_pe: float
    z_t: float
    h: float
    delta: float                # Δ' adotado no pé
    delta_max: float            # Δ = p_inv(pé) − p_sup(pé) (mobilização plena)
    liquida: Diagrama
    residuo_H: float
    residuo_M: float


def equilibrio_pe_fixo(pc, z_pe, Fp=1.):
    """Pé fixo em z_pe, p_sup(Fp) de 0 ao pé e o triângulo de inversão de z_t = z_pe − h ao pé com
    o valor Δ' no pé, h e Δ' de ΣH = 0 e ΣM(pé) = 0 (ver cabeçalho, (b2)):
        F + Δ'·h/2 = 0 e M_pé + Δ'·h²/6 = 0 → h = 3·M_pé/F, Δ' = −2F/h.
    None se não for admissível: F >= 0 ou M_pé >= 0 (pé curto demais para o passivo pleno),
    Δ' > Δ (mobilização acima da plena) ou z_t acima do fundo de cálculo."""
    sup, inv = FI._diagramas(pc, Fp)
    if not pc.z_fundo + TOL < z_pe <= pc.z_max + TOL:
        return None
    F = sup.resultante(0., z_pe)
    Mp = sup.momento(z_pe, 0., z_pe)
    if not (F < 0 and Mp < 0):
        return None
    h = 3 * Mp / F
    dlt = -2 * F / h
    dmax = inv.valor(z_pe, 'acima') - sup.valor(z_pe, 'acima')
    if h > z_pe - pc.z_fundo + 1e-9 or dlt > dmax * (1 + 1e-9):
        return None
    zt = z_pe - h
    tri = Diagrama.de_pontos([(0., 0.), (zt, 0.), (z_pe, dlt)])
    liq = FI._recorte(sup, z_pe) + tri
    return PeFixo(z_pe=z_pe, z_t=zt, h=h, delta=dlt, delta_max=dmax, liquida=liq,
                  residuo_H=liq.resultante(), residuo_M=liq.momento(z_pe, 0., z_pe))


def fatorar_acoes(pc, gamma_f):
    """Pressões da opção C (item 8.34, P4; D-146): AÇÕES × γf e resistências sem fator, como no
    EC7 DA1-C1 (EN 1997-1:2004, 2.4.7.3.4.2; A1 nas ações, M1 e R1 = 1,0 — parâmetros do solo
    característicos). Fatorados por γf: o empuxo ativo do lado contido (`ativo`: terra, sobrecarga,
    coesão, fenda e MEFP, tudo o que empurra) e do lado escavado abaixo do ponto de rotação
    (`ativo_escavado`), e a água dos DOIS lados (`u_contido`, `u_escavado` — fonte única, EN
    1997-1, 2.4.2(9)P, nota: o γ vai sobre a água líquida u_c − u_e). Sem fator: o passivo dos dois
    lados (`passivo`, `passivo_contido`; resistência favorável). γf = o γf único dos Critérios (NBR
    8681:2003; NBR 6118:2026, Tab. 11.1 — `gamma_f_trecho`)."""
    g = float(gamma_f)
    mul = lambda d: None if d is None else d * g
    return replace(pc, ativo=pc.ativo * g, ativo_escavado=mul(pc.ativo_escavado),
                   u_contido=pc.u_contido * g, u_escavado=pc.u_escavado * g)


# ----------------------------------------------------------------------------- resultado
@dataclass(frozen=True)
class EsforcosCortina:
    """Esforços da estaca da cortina (D-67, D-90). `unidade` 'estaca' (ficha por estaca armada,
    item 8.6) ou 'metro'. Os dicts `estaca` (None se a ficha for por metro) e `metro` têm: z, V, M
    (listas do caso que governa M), V_caso_V (lista V do caso que governa V), Mk, Vk, Md, Vd,
    Vk_acima, Vk_abaixo (kN·m e kN por estaca; kN·m/m e kN/m por metro)."""
    estado: str
    mensagem: str
    unidade: object
    gamma_f: float
    espacamento_armadas: object
    casos: tuple
    caso_M: object
    caso_V: object
    z_Mmax: object
    z_Vmax: object
    estaca: object
    metro: object
    metodo: object = None
    hipoteses: tuple = field(default_factory=tuple)
    # item 8.34 (P4; D-146): opção adotada ('A' | 'B' | 'C') e as três opções calculadas —
    # {op: dict(caso_M, caso_V, z_Mmax, z_Vmax, Mk, Vk, Md, Vd, Md_metro, Vd_metro, fallback, nota)},
    # na unidade da ficha (por estaca armada se `unidade` = 'estaca')
    origem: str = 'A'
    opcoes: dict = field(default_factory=dict)
    # item 8.36 (P6; D-152): pé ADOTADO (z, m do topo) — informativos do serviço (D-160)
    z_pe: object = None
    # item 8.40b (D-158): texto do aviso quando o M da viga sobre molas passa o do equilíbrio-limite em mais de 5 %
    aviso_viga: object = None

    def caso(self, nome):
        return next((c for c in self.casos if c.nome == nome), None)

    @property
    def Mk(self):
        """Mk na unidade da ficha (por estaca se `unidade` = 'estaca')."""
        return self._base('Mk')

    @property
    def Vk(self):
        return self._base('Vk')

    @property
    def Md(self):
        return self._base('Md')

    @property
    def Vd(self):
        return self._base('Vd')

    def _base(self, k):
        d = self.estaca if self.unidade == 'estaca' else self.metro
        return None if d is None else d[k]


def _vazio(msg, gamma_f, metodo, hip, origem='A'):
    return EsforcosCortina(estado=NAO_VERIFICADO, mensagem=msg, unidade=None, gamma_f=gamma_f,
                           espacamento_armadas=None, casos=(), caso_M=None, caso_V=None,
                           z_Mmax=None, z_Vmax=None, estaca=None, metro=None, metodo=metodo,
                           hipoteses=tuple(hip), origem=origem)


def _caso_pe_fixo(nome, pc, z_pe, passo, rotulo):
    """`CasoEsforcos` do pé fixo com passivo pleno (D-67 (b2), D-90) sobre as pressões `pc`
    (características ou ações × γf; só informativo no ELU, D-158) ou None sem distribuição admissível."""
    pf = equilibrio_pe_fixo(pc, z_pe, 1.)
    if pf is None:
        return None
    nota = (f'Pé fixo {_n(pf.z_pe)} m, Fp = 1 acima de z_t = {_n(pf.z_t)} m; triângulo de '
            f'inversão com Δ\' = {_n(_U.vt(pf.delta, 'forca_m'), _U.ct(1))} <= Δ = {_n(_U.vt(pf.delta_max, 'forca_m'), _U.ct(1))} '
            f'(mobilização {_n(100 * pf.delta / pf.delta_max, 0)} %) fechando ΣH e ΣM '
            f'(D-90). {rotulo}')
    return caso(nome, pf.liquida, z_fim=pf.z_pe, Fp=1., nota=nota, passo=passo)


def caso_viga(segment, ficha, z_pe, agua_escavado=None, sufixo='', passo=PASSO):
    """Item 8.40b (D-158): M e V da viga sobre molas (`deslocamento.viga_winkler`; Hetényi, 1946; molas e patamares
    de `deslocamento.carga_e_molas`) com as cargas CARACTERÍSTICAS do trecho na ficha adotada, por estaca armada, como
    `CasoEsforcos` (`curvas` None: M e V saem da malha do MDF). None sem largura, sem pé abaixo do fundo ou sem
    equilíbrio da viga. Import local: `deslocamento` importa este módulo."""
    from estructo.fundacoes.cortinas.motor.cortina import deslocamento as DS
    from estructo.fundacoes.cortinas.motor.cortina import processo as PRC
    if ficha.largura is None:
        return None
    c, cc = segment['cortina'], segment['criteria']['cortina']
    rig = DS.rigidez_estaca(c['D'], PRC.parametros_estruturais(segment)['fck_calc'], cc['EI_fator'])
    m = DS.carga_e_molas(segment, ficha.largura, z_pe, agua_escavado)
    if not z_pe > m['z_fundo'] + TOL:
        return None
    r = DS.viga_winkler(z_pe, rig['EI'], m['carga'], m['molas'], r_lim_pos=m['lim_pos'], r_lim_neg=m['lim_neg'])
    if not r['convergiu']:
        return None
    z, V, M = r['z'], r['V'], r['M']
    iM = max(range(len(M)), key=lambda i: abs(M[i]))
    iV = max(range(len(V)), key=lambda i: abs(V[i]))
    k = max(int(passo / r['h'] + 1e-9), 1)
    ids = sorted(set(range(0, len(z), k)) | {iM, iV, len(z) - 1})
    return CasoEsforcos(nome='viga_molas' + sufixo, descricao=NOMES_CASOS['viga_molas' + sufixo], Fp=1., z_pe=z_pe,
                        curvas=None, z=tuple(z[i] for i in ids), V=tuple(V[i] for i in ids),
                        M=tuple(M[i] for i in ids), Mmax=M[iM], z_Mmax=z[iM], Vmax=V[iV], z_Vmax=z[iV],
                        Vmax_acima=max(abs(v) for v in V[:iM + 1]), Vmax_abaixo=max(abs(v) for v in V[iM:]),
                        V_pe=0., M_pe=0.,      # pontas livres: condições naturais do MDF (`viga_winkler`)
                        nota=f"Viga sobre molas: {r['n']} elementos, {r['plastificados']} nós no patamar (D-158).",
                        molas_correlacao=any(d['origem'] == 'correlacao' for d in m['desc']))


def esforcos(ficha, gamma_f=1.4, pc=None, passo=PASSO, origem='A', pc_alt=None, viga=()):
    """Esforços M(z), V(z) da estaca a partir do equilíbrio adotado (`FichaAdotada` de
    `ficha_trecho`/`ficha_projeto`, ou `FichaCortina` de `ficha_completa`/`ficha_blum`), na
    unidade da ficha (por estaca armada se `ficha.largura`; a largura NÃO é reaplicada) e por
    metro (÷ espaçamento entre armadas, s; SECANTE 2·s — D-70).

    origem (item 8.34, P4; D-146; D-158; o padrão da FUNÇÃO é 'A' — o dos Critérios vem de
    `esforcos_trecho`):
    - 'A' (D-67/D-90): Mk = max|M| entre (a) o equilíbrio de projeto e (b1) o equilíbrio com
      passivo pleno (Fp = 1) — com a regra 'maior', dos DOIS métodos calculados; Vk idem;
      Md = γf·Mk, Vd = γf·Vk;
    - 'B' (8.40b, D-158): máximos dos casos (b1); Md = γf·Mk, Vd = γf·Vk. A `viga` (casos de `caso_viga`,
      dados por `esforcos_trecho`) só informa e dá o aviso `aviso_viga`;
    - 'C' (8.40b, D-158): equilíbrios-limite com as ações × γf (`fatorar_acoes`; EC7 DA1-C1), com
      `pc`; Md = max|M| sem novo γf; Mk = Md/γf (equivalente).
    B e C sem `pc` ou com o pé adotado mais curto que o do equilíbrio-limite com Fp = 1 → opção A (conservador,
    nota nas hipóteses). O pé fixo (com `pc` e `pc_alt`) só informa. As três opções ficam em `opcoes`.
    gamma_f: γf (`esforcos_trecho` tira dos Critérios)."""
    if not gamma_f >= 1:
        raise ValueError('γf deve ser >= 1.')
    ficha = FI.caracteristica(ficha)        # EC7 DA1-C2: esforços com os parâmetros característicos (D-164)
    if origem not in ORIGENS:
        raise ValueError("Origem de Mk/Vk deve ser 'A', 'B' ou 'C' (D-146).")
    metodo = getattr(ficha, 'metodo_adotado', None) or getattr(ficha, 'metodo', None)
    larg = ficha.largura
    hip = []
    eq = ficha.eq
    if eq is None:
        msg = ('Esforços não calculados: a ficha não tem equilíbrio (' + ficha.estado.lower()
               + '). ' + ficha.mensagem)
        return _vazio(msg, gamma_f, metodo, hip, origem)
    for p_ in (pc, pc_alt):
        if p_ is not None and (p_.largura is None) != (larg is None):
            raise ValueError('As pressões `pc` devem estar na mesma unidade da ficha (por estaca '
                             'ou por metro).')
    z_pe_ad = ficha.z_pe if ficha.z_pe is not None else eq.z_pe
    casos = [caso_equilibrio('projeto', eq, z_fim=z_pe_ad, passo=passo)]
    if eq.z_pe > z_pe_ad + 1e-6:
        hip.append(f'O pé do equilíbrio de projeto ({_n(eq.z_pe)} m) passa do pé adotado '
                   f'({_n(z_pe_ad)} m, ficha imposta insuficiente): o diagrama vai até o pé do '
                   'equilíbrio (D-90).')
    eq1 = ficha.eq_sem_fator
    if eq1 is not None and eq1 is not eq:
        casos.append(caso_equilibrio('pleno', eq1, z_fim=z_pe_ad, passo=passo))
    elif eq1 is not None:
        modo = 'opção EC7 DA1-C2' if ficha.seguranca == P.SEGURANCA_EC7 else 'modo γ da ficha'
        hip.append(f'Equilíbrio de projeto já com o passivo pleno (Fp = 1; {modo}): '
                   'casos (a) e (b1) coincidem (D-67).')
    adotado = getattr(ficha, 'adotada', None)
    if getattr(ficha, 'metodo', None) == 'maior' and adotado is not None:
        for outro in (ficha.completo, ficha.blum):
            if outro is None or outro is adotado or outro.eq is None:
                continue
            nm = outro.metodo
            casos.append(caso_equilibrio(f'projeto_{nm}', outro.eq, z_fim=z_pe_ad, passo=passo))
            e1 = outro.eq_sem_fator
            if e1 is not None and e1 is not outro.eq:
                casos.append(caso_equilibrio(f'pleno_{nm}', e1, z_fim=z_pe_ad, passo=passo))
            hip.append(f"Regra 'maior' (D-65): Mk e Vk também com os equilíbrios do método não "
                       f"adotado ({nm}) — envoltória dos dois métodos (D-90).")
    alt = getattr(ficha, 'alternativa', None)
    if alt is not None:
        # caso duplo da água do lado escavado (D-108): os equilíbrios (a) e (b1) dos métodos
        # calculados no OUTRO cenário também entram na envoltória de Mk e Vk (conservador)
        n0 = len(casos)
        for r in (alt.completo, alt.blum):
            if r is None or r.eq is None:
                continue
            casos.append(caso_equilibrio(f'projeto_{r.metodo}_agua', r.eq,
                                         z_fim=max(z_pe_ad, r.eq.z_pe), passo=passo))
            if r.eq_sem_fator is not None and r.eq_sem_fator is not r.eq:
                casos.append(caso_equilibrio(f'pleno_{r.metodo}_agua', r.eq_sem_fator,
                                             z_fim=max(z_pe_ad, r.eq_sem_fator.z_pe),
                                             passo=passo))
        if len(casos) > n0:
            hip.append('Água do lado escavado (D-108): Mk e Vk também com os equilíbrios do '
                       'cenário que não governa a ficha — envoltória dos dois cenários.')
    # casos de pé fixo (só informativos, 8.40b e 8.40b2, D-158 e D-160), no cenário de água que governa a ficha e, no caso duplo, também no outro (D-108)
    rot_b = 'Só informativo no ELU (D-158): não governa Mk nem Vk.'
    rot_c = (f'Só informativo (D-158): ações × γf = {_n(gamma_f)}, passivo sem fator (EC7 DA1-C1); '
             'valores de cálculo.')
    if pc is not None:
        for sufixo, p_ in (('', pc), ('_agua', pc_alt)):
            if p_ is None:
                continue
            cb = _caso_pe_fixo('pleno_pe_fixo' + sufixo, p_, z_pe_ad, passo, rot_b)
            cc_ = _caso_pe_fixo('fatorado_pe_fixo' + sufixo, fatorar_acoes(p_, gamma_f),
                                z_pe_ad, passo, rot_c)
            casos += [x for x in (cb, cc_) if x is not None]
            if cb is None and not sufixo:
                hip.append('Passivo pleno com o pé adotado fixo (D-67 (b2)): sem distribuição '
                           'admissível (pé adotado acima do pé de equilíbrio com Fp = 1, ou '
                           'transição acima do fundo) — caso não considerado (D-90).')
    # opção C: equilíbrios-limite com as ações × γf e Fp = 1, do mesmo método e inversão dos (b1)
    # (8.40b, D-158: Md e Vd da C, sem o pé fixo). Com Fp < γf o pé fatorado passa do pé adotado: o Md segue
    # dele (Mmáx acima da transição, regra de Das), sem cair na opção A
    if pc is not None:
        lims = []
        if eq1 is not None:
            lims.append((eq1, pc, ''))
        if getattr(ficha, 'metodo', None) == 'maior' and adotado is not None:
            lims += [(o.eq_sem_fator, pc, '') for o in (ficha.completo, ficha.blum)
                     if o is not None and o is not adotado and o.eq_sem_fator is not None]
        if alt is not None and pc_alt is not None:
            lims += [(r.eq_sem_fator, pc_alt, '_agua') for r in (alt.completo, alt.blum)
                     if r is not None and r.eq_sem_fator is not None]
        feitos = set()
        for e1, p_, suf in lims:
            blum = isinstance(e1, FI.EquilibrioBlum)
            nome = f"fatorado_limite_{'blum' if blum else 'completo'}{suf}"
            if nome in feitos:
                continue
            pf = fatorar_acoes(p_, gamma_f)
            ef = (FI.equilibrio_blum(pf, 1., e1.fator) if blum
                  else FI.equilibrio(pf, 1., e1.inversao))
            if isinstance(ef, (FI.Equilibrio, FI.EquilibrioBlum)):
                feitos.add(nome)
                casos.append(caso_equilibrio(nome, ef, z_fim=max(z_pe_ad, ef.z_pe), passo=passo))
    casos += list(viga)
    # item 8.41b (D-164, decisão do engenheiro): na opção EC7, Md e Vd também do equilíbrio-limite com os parâmetros de cálculo, sem γf
    fc = getattr(ficha, 'ficha_calculo', None)
    casos_c2 = []
    if fc is not None:
        for fa, suf in ((fc, ''), (fc.alternativa, '_agua')):
            for r in () if fa is None else (fa.completo, fa.blum):
                if r is not None and r.eq is not None:
                    casos_c2.append(caso_equilibrio(f'ec7_c2_{r.metodo}{suf}', r.eq, z_fim=max(z_pe_ad, r.eq.z_pe), passo=passo))
        casos += casos_c2
    M_c2 = max((c.Mk for c in casos_c2), default=0.)
    z_c2 = max(casos_c2, key=lambda c: c.Mk).z_Mmax if casos_c2 else None
    V_c2 = max((c.Vk for c in casos_c2), default=0.)
    gov_a = [c for c in casos if c.nome not in INFORMATIVOS]
    # item 8.40b (D-158): sem as pressões ou com o pé adotado mais curto que o do equilíbrio-limite com Fp = 1,
    # B e C caem na opção A (conservador, D-146)
    curto_b = pc is None or eq1 is None or eq1.z_pe > z_pe_ad + 1e-6
    gov_b = [] if curto_b else [c for c in gov_a if abs(c.Fp - 1.) < 1e-12]
    gov_c = [] if curto_b else [c for c in casos if c.nome in CASOS_C_LIMITE]
    esp = larg['espacamento_armadas'] if larg is not None else None
    k_m = 1. / esp if larg is not None else 1.

    def _opcao(op):
        """Opção op (na unidade da ficha) com os casos que a governam."""
        gov = {'A': gov_a, 'B': gov_b, 'C': gov_c}[op]
        fallback = not gov
        if fallback:
            gov = gov_a
        gov_v = list(gov)
        cM = max(gov, key=lambda c: c.Mk)
        cV = max(gov_v, key=lambda c: c.Vk)
        fatorado = op == 'C' and not fallback
        # A e B: Md = γf·Mk; C: os casos já são de cálculo (Md = max|M|; Mk = Md/γf)
        ek, ed = (1. / gamma_f, 1.) if fatorado else (1., gamma_f)
        nota = ''
        if fallback:
            nota = ((f'Opção {op} com o pé adotado mais curto que o do equilíbrio-limite' if pc is not None
                     else f'Opção {op} sem as pressões')
                    + ': Mk/Vk pela opção A (conservador, D-146)'
                    + ('; Md = γf·Mk(A).' if op == 'C' else '.'))
        return dict(origem=op, gov=gov, gov_v=gov_v, cM=cM, cV=cV, ek=ek, ed=ed, fallback=fallback,
                    fatorado=fatorado, nota=nota,
                    caso_M=cM.nome, caso_V=cV.nome, z_Mmax=cM.z_Mmax, z_Vmax=cV.z_Vmax,
                    Mk=cM.Mk * ek, Vk=cV.Vk * ek, Md=max(cM.Mk * ed, M_c2), Vd=max(cV.Vk * ed, V_c2),
                    Md_metro=max(cM.Mk * ed, M_c2) * k_m, Vd_metro=max(cV.Vk * ed, V_c2) * k_m)

    calc = {op: _opcao(op) for op in ORIGENS}
    ad = calc[origem]
    cM, cV, gov, gov_v, ek = ad['cM'], ad['cV'], ad['gov'], ad['gov_v'], ad['ek']
    opcoes = {op: {k: v for k, v in d.items() if k not in ('gov', 'gov_v', 'cM', 'cV', 'ek', 'ed')}
              for op, d in calc.items()}

    def _dados(k):
        f = k * ek            # C: diagramas e Mk/Vk = valores de cálculo ÷ γf (equivalentes)
        return dict(z_Md=z_c2 if M_c2 > cM.Mk * ad['ed'] else cM.z_Mmax,
                    z=list(cM.z), V=[v * f for v in cM.V], M=[m * f for m in cM.M],
                    V_caso_V=[v * f for v in cV.V], z_caso_V=list(cV.z),
                    Mk=ad['Mk'] * k, Vk=ad['Vk'] * k, Md=ad['Md'] * k, Vd=ad['Vd'] * k,
                    Mmax=cM.Mmax * f, Vmax=cV.Vmax * f,
                    Vk_acima=max(c.Vmax_acima for c in gov_v) * f,
                    Vk_abaixo=max(c.Vmax_abaixo for c in gov_v) * f)

    estaca = _dados(1.) if larg is not None else None
    metro = _dados(1. / esp) if larg is not None else _dados(1.)
    un = 'estaca' if larg is not None else 'metro'
    gM, gV = ('momento_estaca', 'forca_estaca') if larg is not None else ('momento_m', 'forca_m')
    uM, uV = _U.ut(gM), _U.ut(gV)          # item 8.78b: no sistema dos textos
    hip.append('Esforços por integração exata da pressão líquida do equilíbrio adotado: V(z) = ∫p, '
               'M(z) = ∫p·(z − ζ); M > 0 traciona a face do lado contido (Das, cap. 9; Bowles, '
               'cap. 13).')
    ref = f'γf = {_n(gamma_f)} (NBR 8681; NBR 6118:2026, Tab. 11.1; D-90)'
    if origem == 'A' or ad['fallback']:
        hip.append('Hipótese adotada para Mk/Vk (opção A; D-67, D-146): maiores entre o equilíbrio '
                   'de projeto (passivo /Fp) e o passivo pleno (Fp = 1) com a ficha adotada '
                   '(equilíbrio-limite do método); o caso de pé fixo não governa; Md = γf·Mk, '
                   f'Vd = γf·Vk, {ref}.')
        if ad['fallback']:
            hip.append(ad['nota'])
    elif origem == 'B':
        hip.append('Hipótese adotada para Mk/Vk (opção B; D-146): equilíbrio-limite com o passivo '
                   'pleno (Fp = 1); a viga sobre molas e o pé fixo só informam; a ficha continua do equilíbrio '
                   f'com Fp; Md = γf·Mk, Vd = γf·Vk, {ref}.')
    else:
        hip.append('Hipótese adotada para Mk/Vk (opção C; D-146): ações × γf (empuxo de terra com '
                   'a sobrecarga, água dos dois lados) e passivo pleno sem fator, pelo equilíbrio-limite '
                   '(equivalente ao EC7 DA1-C1); o pé fixo só informa; Md e Vd saem fatorados, sem '
                   f'novo γf; Mk = Md/γf e Vk = Vd/γf (equivalentes); {ref}.')
        if any(c.z_pe > z_pe_ad + 1e-6 for c in gov if not c.nome.endswith('_agua')):
            fora = [nome for nome, z in (('Md', cM.z_Mmax), ('Vd', cV.z_Vmax)) if z > z_pe_ad + 1e-6]
            hip.append(f'Opção C: ficha adotada mais curta que a do equilíbrio com as ações × γf (pé adotado em z = '
                       f'{_n(z_pe_ad)} m): o diagrama vai além da estaca; '
                       + (f"{' e '.join(fora)} de seção abaixo do pé adotado (lado da segurança)." if fora
                          else 'Mmáx e Vmáx ficam dentro dela.'))
    if casos_c2:
        hip.append(f"Opção EC7 DA1-C2 (decisão do engenheiro): Md = máx(valor da origem; M com φd, c'd, qd, Fp = 1, sem γf = {_n(_U.vt(M_c2, gM), _U.ct(1))} {uM}); "
                   f'Vd = máx(valor da origem; V de C2 = {_n(_U.vt(V_c2, gV), _U.ct(1))} {uV}).')
    if casos_c2:
        hip = [h.replace('Md = γf·Mk', 'Md = máx(γf·Mk; M de C2)').replace('Vd = γf·Vk', 'Vd = máx(γf·Vk; V de C2)')
               .replace('sem novo γf', 'sem novo γf, ou M e V de C2, se maiores').replace('Mk = Md/γf', 'Mk = Md da opção C/γf')
               .replace('Vk = Vd/γf', 'Vk = Vd da opção C/γf') for h in hip]
    if larg is not None:
        hip.append(f'Por estaca armada (larguras do item 8.6); por metro = ÷ {esp:.3f} m entre '
                   'armadas (s; nas secantes, 2·s — D-70).')
    msg = (f'Origem de Mk/Vk: {NOMES_ORIGEM[origem]}'
           + (' (pé adotado curto: opção A)' if ad['fallback'] else '') + '. '
           f'Mk = {_n(_U.vt(ad["Mk"], gM), _U.ct(1))} {uM} em z = {_n(cM.z_Mmax)} m ({cM.descricao}); Vk = '
           f'{_n(_U.vt(ad["Vk"], gV), _U.ct(1))} {uV} em z = {_n(cV.z_Vmax)} m ({cV.descricao}); γf = {_n(gamma_f)}: '
           f'Md = {_n(_U.vt(ad["Md"], gM), _U.ct(1))}, Vd = {_n(_U.vt(ad["Vd"], gV), _U.ct(1))}.')
    if larg is not None:
        msg += f' Por metro: Md = {_n(_U.vt(metro["Md"], 'momento_m'), _U.ct(1))} {_U.ut('momento_m')}, Vd = {_n(_U.vt(metro["Vd"], 'forca_m'), _U.ct(1))} {_U.ut('forca_m')}.'
    # item 8.40b (D-158): viga sobre molas acima do equilíbrio-limite (só na opção B efetiva)
    aviso_viga = None
    cv_viga = max((c for c in casos if c.nome in CASOS_VIGA), key=lambda c: c.Mk, default=None)
    if origem == 'B' and not ad['fallback'] and cv_viga is not None and cv_viga.Mk > FATOR_AVISO_VIGA * cM.Mk:
        molas = 'molas por correlação (D-157)' if cv_viga.molas_correlacao else 'molas informadas'
        aviso_viga = (f'A viga sobre molas dá M {_n(100 * (cv_viga.Mk / cM.Mk - 1), 0)} % maior que o equilíbrio-limite '
                      f'com Fp = 1 ({_n(_U.vt(cv_viga.Mk, gM), _U.ct(1))} × {_n(_U.vt(cM.Mk, gM), _U.ct(1))} {uM}); {molas}. Mk não muda (decisão do '
                      'engenheiro, D-158).')
    return EsforcosCortina(estado=ATENDE, mensagem=msg, unidade=un, gamma_f=gamma_f,
                           espacamento_armadas=esp, casos=tuple(casos), caso_M=cM.nome,
                           caso_V=cV.nome, z_Mmax=cM.z_Mmax, z_Vmax=cV.z_Vmax, estaca=estaca,
                           metro=metro, metodo=metodo,
                           hipoteses=tuple(ficha.hipoteses) + tuple(hip), origem=origem,
                           opcoes=opcoes, z_pe=z_pe_ad, aviso_viga=aviso_viga)


# ----------------------------------------------------------------------------- trecho
def gamma_f_trecho(segment, pc=None):
    """γf único sobre os esforços característicos da estaca (D-67, D-90): o maior entre o γ do
    empuxo de terra (`gamma_earth`) e, se presentes, o da sobrecarga (`gamma_q`, q > 0) e o da
    água (`gamma_water`, com NA ou água de fenda) — Critérios do trecho, NBR 8681:2003 e NBR
    6118:2026, Tab. 11.1 (padrões 1,4).
    Item 8.37a (P2.5; D-153): no trecho DERIVADO de uma fase (`_fase`) com γf informado, vale o γf
    da fase (construção 1,3 / final 1,4 — NBR 6118:2026, Tab. 11.1; NBR 8681:2003). Na fase FINAL
    (situação permanente) o γf nunca fica abaixo do dos Critérios: vale o maior dos dois (revisão 2
    do 8.37a; D-153 hip. 5)."""
    fase = segment.get('_fase') or {}
    gf = fase.get('gamma_f')
    if gf is not None:
        if fase.get('final'):
            base = {k: v for k, v in segment.items() if k != '_fase'}
            return max(float(gf), gamma_f_trecho(base, pc))
        return float(gf)
    cr = segment['criteria']
    g = cr['gamma_earth']
    if (segment['soil'].get('q') or 0.) > 0:
        g = max(g, cr['gamma_q'])
    tem_agua = (segment['cortina'].get('na_contido') is not None
                or segment['cortina'].get('na_escavado') is not None
                or (pc is not None and bool(pc.fendas_agua)))
    if tem_agua:
        g = max(g, cr['gamma_water'])
    return float(g)


def origem_trecho(segment):
    """Origem de Mk/Vk dos Critérios (item 8.34, P4; D-146): 'A' | 'B' | 'C'. Bloco sem a chave
    (só fora do `validate`) → 'A', o comportamento até o 8.33."""
    return segment['criteria']['cortina'].get('origem_Mk_Vk', 'A')


def _pressoes_para(segment, ficha, agua_escavado=False, z_ate=None):
    """Pressões na unidade da ficha até o pé; `agua_escavado` False = o cenário da ficha (D-108);
    `z_ate` (m): profundidade que as pressões têm de cobrir além do pé da ficha (item 8.36: o pé
    adotado do projeto nos informativos do serviço, D-160)."""
    zf_fim = max(ficha.z_pe or 0., getattr(ficha.eq, 'z_pe', 0.) or 0., z_ate or 0.)
    cc = segment['criteria']['cortina']
    H = segment['cortina']['H']
    zf = H + PR.sobreescavacao(H, cc['sobreescavacao'], cc['sobreescavacao_fracao'],
                               cc['sobreescavacao_max'])
    # mesmo cenário da água do lado escavado da ficha (caso duplo, D-108)
    agua = getattr(ficha, 'agua_escavado', None) if agua_escavado is False else agua_escavado
    pc = PR.pressoes_trecho(segment, z_max=max(4. * zf, zf_fim + 1.), agua_escavado=agua)
    return pc if ficha.largura is None else LG.por_estaca(pc, ficha.largura)


def _pressoes_alternativa(segment, ficha, z_ate=None):
    """Pressões do OUTRO cenário de água do lado escavado no caso duplo (D-108), para os casos de
    pé fixo (item 8.34, informativos, D-158 e D-160); None fora do caso duplo."""
    cen = getattr(ficha, 'agua_escavado', None)
    if getattr(ficha, 'alternativa', None) is None or cen is None:
        return None
    outros = [c for c in PR.caso_duplo_trecho(segment).get('cenarios') or () if c != cen]
    return _pressoes_para(segment, ficha, outros[0], z_ate=z_ate) if outros else None


def esforcos_trecho(segment, ficha=None, passo=PASSO, origem=None, **kw):
    """Esforços de um trecho CORTINA validado: a ficha de `ficha_trecho` (ou a dada), as pressões
    na mesma unidade (casos de pé fixo; no caso duplo de água, também as do outro cenário), γf dos
    Critérios (`gamma_f_trecho`) e a origem de Mk/Vk dos Critérios (`origem_trecho`; `origem`
    sobrepõe — item 8.34, D-146), e a viga sobre molas informativa (`caso_viga`, 8.40b). kw → ficha_trecho."""
    ficha = FI.caracteristica(FI.ficha_trecho(segment, **kw) if ficha is None else ficha)
    pc = _pressoes_para(segment, ficha) if ficha.eq is not None else None
    pc_alt = _pressoes_alternativa(segment, ficha) if ficha.eq is not None else None
    viga = []
    if ficha.eq is not None:
        # item 8.40b (D-158): viga sobre molas (informativa) com as cargas características, no pé adotado; no caso duplo, nos dois
        # cenários de água do lado escavado (D-108)
        z_pe = ficha.z_pe if ficha.z_pe is not None else ficha.eq.z_pe
        cen = getattr(ficha, 'agua_escavado', None)
        outros = [c for c in PR.caso_duplo_trecho(segment).get('cenarios') or () if c != cen]
        cs = [caso_viga(segment, ficha, z_pe, cen, passo=passo)]
        if getattr(ficha, 'alternativa', None) is not None and cen is not None and outros:
            cs.append(caso_viga(segment, ficha, z_pe, outros[0], '_agua', passo))
        viga = [c for c in cs if c is not None]
    return esforcos(ficha, gamma_f_trecho(segment, pc), pc=pc, passo=passo,
                    origem=origem_trecho(segment) if origem is None else origem, pc_alt=pc_alt, viga=viga)


def esforcos_projeto(project, i, passo=PASSO, origem=None, **kw):
    """Esforços do trecho CORTINA i com o espaçamento REAL (`ficha.ficha_projeto` — D-82, D-89)."""
    seg = project['segments'][i]
    return esforcos_trecho(seg, ficha=FI.ficha_projeto(project, i, **kw), passo=passo,
                           origem=origem)

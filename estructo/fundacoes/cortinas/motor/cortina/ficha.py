"""Ficha da cortina em balanço pelo MÉTODO COMPLETO (item 8.4) e por BLUM SIMPLIFICADO, com a regra
de adoção entre os dois (item 8.5; D-65, D-88). Cálculo puro, sem Streamlit.
Unidades: kN, m, kPa. As funções de equilíbrio valem para pressões POR METRO de cortina ou POR
ESTACA ARMADA (`largura.por_estaca`, item 8.6): o equilíbrio é o mesmo, só a unidade das
resultantes muda (kN/m ou kN/estaca). `ficha_trecho`/`ficha_projeto` trabalham por estaca armada,
com as larguras de cálculo por tipo (D-68, D-70, D-89), e convertem por metro (÷ espaçamento entre
armadas: s; SECANTE 2·s).

Referências:
- Das, B. M., *Principles of Foundation Engineering*, 7ª ed. (Cengage, 2011), cap. 9, "Cantilever
  sheet piling penetrating sandy soil" (equação de 4º grau em L4, Ex. 9.1) e "... penetrating
  clay": cortina engastada no solo (*fixed earth support*); pressão líquida do lado contido para
  o escavado até perto do pé e, abaixo do ponto de rotação, a pressão invertida (passivo do lado
  contido − ativo do lado escavado, σ'7 no pé), com a transição LINEAR entre as duas numa altura
  z' acima do pé; equilíbrio ΣH = 0 e ΣM(pé) = 0;
- Bowles, J. E., *Foundation Analysis and Design*, 5ª ed., cap. 13 (cortinas em balanço: mesmo
  diagrama, solução por tentativas);
- Padfield, C. J. & Mair, R. J., CIRIA Report 104 (1984): fator Fp sobre o passivo e diagrama de
  rotação rígida (inversão em DEGRAU no ponto de rotação) (D-66, D-87).

Convenções (D-83, D-86, D-87):
- z = profundidade a partir do topo do terreno contido, para baixo; fundo de PROJETO z = H; fundo
  de CÁLCULO z_f = H + ΔH (sobreescavação, D-76);
- p_sup(z) = σa + u_c − σp/Fp − u_e (pressão líquida "de cima", `PressoesCortina.liquida`);
  p_inv(z) = σp_contido/Fp + u_c − σa_escavado − u_e (invertida, `liquida_inversa`); > 0 empurra
  para a escavação;
- inversão 'linear' (padrão; Das/Bowles): p = p_sup até z_t = z_pé − h e, de z_t ao pé,
  p = p_sup + Δ·(z − z_t)/h, Δ = p_inv(z_pé) − p_sup(z_pé) (em solo homogêneo é a reta de Das
  entre o diagrama de cima e σ'7 no pé). ΣH: F + Δh/2 = 0 → h = −2F/Δ; ΣM(pé): M + Δh²/6 = 0
  → g(z_pé) = M + 2F²/(3Δ) = 0, com F = ∫p_sup e M = ∫p_sup·(z_pé − z) de 0 ao pé;
- inversão 'degrau' (rotação rígida; CIRIA 104): p = p_sup acima de z0 e p_inv abaixo; ΣH dá z0
  para cada z_pé e ΣM(pé) = 0 dá o pé;
- z0 = ponto de rotação = onde a pressão líquida final passa de negativa a positiva (no 'degrau',
  o salto); R = resultante da pressão líquida abaixo de z0 (força concentrada no pé, > 0);
- ficha reportada D = z_pé − H (do fundo de PROJETO; inclui a sobreescavação ΔH);
- segurança (D-66): 'Fp' → equilíbrio com o passivo (dos dois lados) /Fp, D = z_pé(Fp) − H;
  'gamma_ficha' → equilíbrio com Fp = 1 e D = γ·(z_pé(1) − H) (γ sobre a ficha medida do fundo de
  projeto, incluindo ΔH — a maior das leituras, conservadora; D-87).

Blum simplificado (item 8.5; Hachich et al., *Fundações: Teoria e Prática*, 2ª ed.; Padfield &
Mair, CIRIA 104; Bowles, cap. 13): contraforça C concentrada no ponto de rotação z0, z0 de
ΣM(z0) = 0 com p_sup acima, C = ΣH, pé = H + 1,2·(z0 − H) (o 1,2 também sobre ΔH, conservador);
mesma segurança e mesma ficha do fundo de projeto; com γ, D = γ·(pé de Blum com Fp = 1 − H);
check próprio "Contraforça de Blum": contrapressão disponível de z0 ao pé >= C (D-88). Regra de adoção
`criteria['cortina']['metodo_ficha']`: 'completo' (padrão desde o item 8.29, decisão do engenheiro —
D-138; Blum calculado como INFORMATIVO, sem governar), 'maior' (maior ficha, ou menor FS com ficha
imposta; padrão até o 8.28) ou 'blum' — `ficha_trecho` devolve `FichaAdotada` com os resultados.
"""
import bisect
import copy
import math
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import unidades as _U
from estructo.fundacoes.cortinas.motor.cortina import geometria as G
from estructo.fundacoes.cortinas.motor.cortina import largura as LG
from estructo.fundacoes.cortinas.motor.cortina import memo as MM
from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
from estructo.fundacoes.cortinas.motor.cortina.pressoes import Diagrama

ATENDE, NAO_ATENDE, NAO_VERIFICADO = EST.ATENDE, EST.NAO_ATENDE, EST.NAO_VERIFICADO
INVERSOES = ('linear', 'degrau')
SEGURANCAS = ('Fp', 'gamma_ficha')      # D-66; a opção EC7 (D-164) resolve em `ficha_trecho`, com Fp = 1
FP_MIN, FP_MAX = 0.2, 50.               # faixa de busca do FS obtido com ficha imposta (D-87)
N_GRADE = 400                           # pontos da varredura do pé (raiz isolada e refinada)
NOME = 'Ficha da cortina (método completo)'
FONTE = ('Das, Principles of Foundation Engineering, 7ª ed., cap. 9 (cortina em balanço, método '
         'completo); Bowles, Foundation Analysis and Design, 5ª ed., cap. 13; Padfield & Mair, '
         'CIRIA 104 (Fp); D-65, D-66, D-87')
NOME_BLUM = 'Ficha da cortina (Blum simplificado)'
FONTE_BLUM = ('Hachich et al., Fundações: Teoria e Prática, 2ª ed. (estruturas de contenção, '
              'método de Blum); Padfield & Mair, CIRIA 104 (método simplificado); Bowles, '
              'Foundation Analysis and Design, 5ª ed., cap. 13; D-65, D-66, D-88')
NOME_ADOTADA = 'Ficha da cortina'
# item 8.38 (MELHORIAS_CORTINAS P7.4; decisão do engenheiro D-143 q.8; D-154): frase ÚNICA da definição
# do ponto de rotação z0, usada em toda a memória (ficha e deslocamento). Por construção (`_equilibrio`,
# `blum`): z0 = onde a pressão líquida final passa de negativa a positiva — dV/dz = p = 0, o extremo
# do cortante do equilíbrio (no degrau, o salto; no Blum, o ponto da contraforça C)
FRASE_Z0 = ('Ponto de rotação z0: em toda esta memória, o ponto de cortante máximo do equilíbrio-limite '
            'considerado — a profundidade, abaixo do fundo de cálculo, em que a pressão líquida passa de '
            'negativa a positiva (na inversão em degrau, o salto; no Blum simplificado, o ponto da '
            'contraforça C) —, e não o início da transição linear das pressões.')
NOME_CONTRAFORCA = 'Contraforça de Blum'
FATOR_BLUM = 1.2                        # acréscimo de 20 % de Blum (Hachich et al.; CIRIA 104)

# mensagem da ficha sem empuxo líquido (também identifica o caso no aviso da verificação, item 8.32)
MSG_SEM_EMPUXO = ('A pressão líquida não empurra a cortina para a escavação: o equilíbrio em balanço não pede ficha nem se aplica '
                  '(a cabeça tende a ir para o lado contido). '
                  'Uma camada fraca mais funda, que volte a empurrar, não entra nesta conclusão: conferir à parte. '
                  'Ficha mínima construtiva a definir pelo engenheiro.')


def _n(v, casas=2):
    return f'{v:.{casas}f}'.replace('.', ',')


_G_UN = {'kN/m': 'forca_m', 'kN/estaca': 'forca_estaca'}     # `Pressoes.unidade_forca` → grandeza (item 8.78b)


def _nu(v, un, casas=1):
    """Força da ficha (na unidade `un` do cálculo, 'kN/m' ou 'kN/estaca') no sistema dos textos, com a unidade."""
    g = _G_UN[un]
    return f'{_n(_U.vt(v, g), _U.ct(casas))} {_U.ut(g)}'


# ----------------------------------------------------------------------------- integrais rápidas
class _Acumulado:
    """∫v dz e ∫v·z dz de 0 a z de um `Diagrama` (exatos por trapézio, como em Diagrama), com
    acumulados por trecho para avaliar muitas profundidades na varredura."""

    def __init__(self, d):
        self.d = d
        self.z1 = [t[0] for t in d.trechos]
        self.F, self.I = [0.], [0.]
        for z1, z2, v1, v2 in d.trechos:
            self.F.append(self.F[-1] + (v1 + v2) / 2 * (z2 - z1))
            self.I.append(self.I[-1] + (z2 - z1) * (v1 * (2 * z1 + z2) + v2 * (z1 + 2 * z2)) / 6)

    def __call__(self, z):
        """(F(z), I(z)) de 0 a z."""
        i = max(bisect.bisect_right(self.z1, z) - 1, 0)
        z1, z2, v1, v2 = self.d.trechos[i]
        b = min(max(z, z1), z2)
        vb = v1 + (v2 - v1) * (b - z1) / (z2 - z1)
        F = self.F[i] + (v1 + vb) / 2 * (b - z1)
        I = self.I[i] + (b - z1) * (v1 * (2 * z1 + b) + vb * (z1 + 2 * b)) / 6
        return F, I

    def vetor(self, z):
        """`__call__` para um vetor de profundidades (numpy), com a mesma aritmética de ponto
        flutuante (item 8.36b: varredura do pé sem laço Python)."""
        tr = np.asarray(self.d.trechos, dtype=float)
        i = np.maximum(np.searchsorted(np.asarray(self.z1), z, side='right') - 1, 0)
        z1, z2, v1, v2 = tr[i, 0], tr[i, 1], tr[i, 2], tr[i, 3]
        b = np.minimum(np.maximum(z, z1), z2)
        vb = v1 + (v2 - v1) * (b - z1) / (z2 - z1)
        F = np.asarray(self.F)[i] + (v1 + vb) / 2 * (b - z1)
        I = np.asarray(self.I)[i] + (b - z1) * (v1 * (2 * z1 + b) + vb * (z1 + 2 * b)) / 6
        return F, I


def _valor_acima_vetor(d, z):
    """`Diagrama.valor(z, 'acima')` para um vetor z (mesma escolha de trecho e mesma aritmética).
    None se algum z cai fora do diagrama (a versão escalar levantaria erro: quem chama volta ao
    laço, que só avalia até a primeira raiz). Item 8.36b."""
    if np.any(z < d.z_ini - 1e-9) or np.any(z > d.z_fim + 1e-9):
        return None
    tr = np.asarray(d.trechos, dtype=float)
    cond = (tr[None, :, 0] + PR.TOL < z[:, None]) & (z[:, None] <= tr[None, :, 1] + PR.TOL)
    i = np.where(cond.any(axis=1), cond.argmax(axis=1), 0)
    z1, z2, v1, v2 = tr[i, 0], tr[i, 1], tr[i, 2], tr[i, 3]
    return v1 + (v2 - v1) * (np.minimum(np.maximum(z, z1), z2) - z1) / (z2 - z1)


def _primeira_raiz_grade(gs):
    """Índice do primeiro valor <= 0 da grade (None se não há)."""
    k = np.flatnonzero(gs <= 0)
    return int(k[0]) if len(k) else None


def _diagramas(pc, Fp):
    """(p_sup, p_inv) com o passivo dos dois lados dividido por Fp (D-66, D-87). Fp > 0 (abaixo de
    1 só na busca do FS obtido com ficha imposta)."""
    if pc.passivo_contido is None or pc.ativo_escavado is None:
        raise ValueError('Ficha: as pressões precisam da inversão (passivo do lado contido e ativo '
                         'do lado escavado) — use pressoes.pressoes.')
    if not Fp > 0:
        raise ValueError('Fp deve ser > 0.')
    sup = pc.ativo + pc.u_contido - pc.passivo * (1. / Fp) - pc.u_escavado
    inv = pc.passivo_contido * (1. / Fp) + pc.u_contido - pc.ativo_escavado - pc.u_escavado
    return sup, inv


def _brent(f, a, b, fa=None, fb=None, tol=1e-10, it=200):
    """Raiz de f em [a, b] com f(a)·f(b) <= 0 (bisseção + secante segura: scipy.optimize.brentq
    não aceita funções com salto; aqui as funções saltam nas interfaces das camadas)."""
    fa = f(a) if fa is None else fa
    fb = f(b) if fb is None else fb
    if fa == 0:
        return a
    if fb == 0:
        return b
    for _ in range(it):
        m = (a + b) / 2
        if b - a < tol:
            break
        fm = f(m)
        if fm == 0:
            return m
        if (fa < 0) == (fm < 0):
            a, fa = m, fm
        else:
            b, fb = m, fm
    return (a + b) / 2


# ----------------------------------------------------------------------------- equilíbrio
@dataclass(frozen=True)
class Equilibrio:
    """Equilíbrio-limite da cortina em balanço para um Fp (por metro)."""
    Fp: float
    inversao: str
    z_pe: float          # pé do equilíbrio (m, do topo do terreno contido)
    z_t: float           # início da inversão (linear: início da transição; degrau: = z0)
    z0: float            # ponto de rotação (pressão líquida final − → +)
    h: float             # altura da transição (linear; 0 no degrau)
    R: float             # resultante abaixo de z0 (kN/m, > 0, para a escavação)
    F_acima: float       # resultante da pressão líquida de 0 a z0 (kN/m, = −R)
    liquida: Diagrama    # pressão líquida final de 0 ao pé (para os esforços, item 8.7)
    residuo_H: float
    residuo_M: float
    pes_salto: tuple = None   # D-168: (pé linear na interface, pé em degrau) quando g salta na interface; governa o maior


def _g_linear_vetor(A, sup, inv, zs):
    """g de `_linear` numa grade zs (numpy), mesma aritmética; None se algum ponto cai fora dos
    diagramas (quem chama usa o g escalar). Item 8.36b."""
    F, I = A.vetor(zs)
    vi, vs = _valor_acima_vetor(inv, zs), _valor_acima_vetor(sup, zs)
    if vi is None or vs is None:
        return None
    D = vi - vs
    ok = (F < 0) & (D > 0)
    with np.errstate(divide='ignore', invalid='ignore', over='ignore'):
        val = zs * F - I + 2 * F * F / (3 * D)
    return np.where(ok, val, 1.)


def _linear(pc, sup, inv, z_lim):
    """Pé pela transição linear (Das/Bowles): primeira raiz de g = M + 2F²/(3Δ) abaixo de z_f com
    F < 0 e Δ > 0. None se não houver até z_lim."""
    zf = pc.z_fundo
    A = _Acumulado(sup)

    def g(zp):
        F, I = A(zp)
        if F >= 0:
            return 1.                     # resultante ainda para a escavação: falta ficha
        D = inv.valor(zp, 'acima') - sup.valor(zp, 'acima')
        if D <= 0:
            return 1.                     # sem inversão possível (Kp/Fp <= Ka)
        return zp * F - I + 2 * F * F / (3 * D)

    zs = [zf + (z_lim - zf) * i / N_GRADE for i in range(1, N_GRADE + 1)]
    ant = zf + 1e-6
    gant = g(ant)
    if gant <= 0:
        return 'sem_empuxo'
    # item 8.36b: a varredura avalia g na grade inteira de uma vez (mesmas operações; o laço abaixo
    # só percorre a grade já calculada) — volta ao g escalar se algum ponto cai fora do diagrama
    gs = _g_linear_vetor(A, sup, inv, np.asarray(zs))
    if gs is not None:
        k = _primeira_raiz_grade(gs)
        if k is None:
            return None
        if k > 0:
            ant = zs[k - 1]
            gant = g(ant)
        zs = zs[k:]
    for z in zs:
        gz = g(z)
        if gz <= 0:
            zp = _brent(g, ant, z, gant, gz)
            F, I = A(zp)
            D = inv.valor(zp, 'acima') - sup.valor(zp, 'acima')
            # item 8.45c: g salta de +1 (F >= 0) ao momento no ponto de F = 0. Negativo ali, não há raiz de ΣM = 0, e a bisseção só achou o salto:
            # a cabeça tende a ir para o lado contido e o equilíbrio em balanço não se aplica, como `gant <= 0` acima (e sem número, D-167)
            if abs(g(zp)) > 1e-3:
                if abs(F) < 1e-3:
                    return 'sem_empuxo'
                # D-168: Δ salta numa interface de solo fraco sobre forte, e g salta sem raiz; `equilibrio` compara a transição fechada na interface com o degrau
                return 'salto', zp
            if not (F < 0 and D > 0):
                return None
            h = -2 * F / D
            if h > zp - zf + 1e-9:
                return None
            return zp, zp - h, h, D
        ant, gant = z, gz
    return None


def _degrau(pc, sup, inv, z_lim):
    """Pé pela inversão em degrau (rotação rígida, CIRIA 104): para cada pé, z0 por ΣH = 0
    (monótona: dΦ/dz0 = p_sup − p_inv < 0) e o pé por ΣM(pé) = 0."""
    zf = pc.z_fundo
    A, B = _Acumulado(sup), _Acumulado(inv)

    def z0_de(zp):
        Fb = B(zp)[0]
        phi = lambda z0: A(z0)[0] + Fb - B(z0)[0]
        fa, fb = phi(zf), phi(zp)
        if fb >= 0:
            return None                   # nem com tudo de cima a resultante reverte
        if fa <= 0:
            return zf
        return _brent(phi, zf, zp, fa, fb)

    def G(zp):
        z0 = z0_de(zp)
        if z0 is None:
            return 1., None
        Fa, Ia = A(z0)
        Fb0, Ib0 = B(z0)
        Fb, Ib = B(zp)
        return zp * Fa - Ia + zp * (Fb - Fb0) - (Ib - Ib0), z0

    zs = [zf + (z_lim - zf) * i / N_GRADE for i in range(1, N_GRADE + 1)]
    ant = zf + 1e-6
    gant = G(ant)[0]
    if gant <= 0:
        return 'sem_empuxo'
    for z in zs:
        gz = G(z)[0]
        if gz <= 0:
            zp = _brent(lambda x: G(x)[0], ant, z, gant, gz)
            z0 = G(zp)[1]
            # item 8.45c: mesmo salto de `_linear` (sem raiz de ΣM = 0)
            return (zp, z0) if z0 is not None and abs(G(zp)[0]) < 1e-3 else 'sem_empuxo'
        ant, gant = z, gz
    return None


def _recorte(d, b):
    """Diagrama d de z_ini a b."""
    return Diagrama(tuple(d._recortes(None, b)))


def _linear_na_interface(pc, sup, zp):
    """Transição linear fechada com o pé na interface (D-168): o Δ que zera g fica entre o da camada fraca e o da forte. ΣH: h = −2F/Δ; ΣM: M + 2F²/(3Δ) = 0, logo Δ = −2F²/(3M) (Das, cap. 9; Bowles, cap. 13).
    None se não fecha."""
    F, I = _Acumulado(sup)(zp)
    M = zp * F - I
    if not (F < 0 and M < 0):
        return None
    D = -2 * F * F / (3 * M)
    h = -2 * F / D
    return None if h > zp - pc.z_fundo + 1e-9 else (zp, zp - h, h, D)


def _eq_linear(Fp, sup, zp, zt, h, D, **extra):
    tri = Diagrama.de_pontos([(0., 0.), (zt, 0.), (zp, D)])
    liq = _recorte(sup, zp) + tri
    # ponto de rotação: primeira troca de sinal − → + a partir de z_t
    z0 = next((z for z in liq.raizes(zt) if liq.valor(min(z + 1e-7, zp)) > 0), zt)
    return Equilibrio(Fp=Fp, inversao='linear', z_pe=zp, z_t=zt, z0=z0, h=h, R=liq.resultante(z0, zp), F_acima=liq.resultante(0., z0), liquida=liq,
                      residuo_H=liq.resultante(), residuo_M=liq.momento(zp, 0., zp), **extra)


def equilibrio(pc, Fp=1., inversao='linear', z_lim=None):
    """Equilíbrio-limite (ΣH = 0 e ΣM = 0) da cortina em balanço com o passivo /Fp.
    Devolve `Equilibrio`, 'sem_empuxo' (pressão líquida já não empurra no fundo: ficha nula pelo
    equilíbrio) ou None (sem solução até z_lim = pc.z_max: a pressão líquida não reverte o
    bastante — ficha 'infinita')."""
    if inversao not in INVERSOES:
        raise ValueError("Inversão deve ser 'linear' (Das/Bowles) ou 'degrau' (rotação rígida).")
    z_lim = pc.z_max if z_lim is None else min(z_lim, pc.z_max)
    sup, inv = _diagramas(pc, Fp)
    if inversao == 'linear':
        r = _linear(pc, sup, inv, z_lim)
        if isinstance(r, tuple) and r[0] == 'salto':
            # D-168, decisão do engenheiro em 02/11/2026: o maior pé entre a transição fechada na interface e o degrau, com os esforços do método que governa
            lin = _linear_na_interface(pc, sup, r[1])
            deg = equilibrio(pc, Fp, 'degrau')      # sem z_lim: com ficha imposta, o degrau mais fundo tem de reprovar (D-168)
            tem_deg = isinstance(deg, Equilibrio)
            if lin is None:
                return replace(deg, pes_salto=(None, deg.z_pe)) if tem_deg else deg
            pes = (lin[0], deg.z_pe if tem_deg else None)
            return replace(deg, pes_salto=pes) if tem_deg and deg.z_pe > lin[0] else _eq_linear(Fp, sup, *lin, pes_salto=pes)
        if r is None or r == 'sem_empuxo':
            return r
        return _eq_linear(Fp, sup, *r)
    r = _degrau(pc, sup, inv, z_lim)
    if r is None or r == 'sem_empuxo':
        return r
    zp, z0 = r
    zt, h = z0, 0.
    cima, baixo = _recorte(sup, zp), _recorte(inv, zp)
    mascara = Diagrama.de_pontos([(0., 1.), (z0, 1.), (z0, 0.), (zp, 0.)])
    liq = _produto(cima, mascara) + _produto(baixo, Diagrama.de_pontos(
        [(0., 0.), (z0, 0.), (z0, 1.), (zp, 1.)]))
    R = liq.resultante(z0, zp)
    F_acima = liq.resultante(0., z0)
    return Equilibrio(Fp=Fp, inversao=inversao, z_pe=zp, z_t=zt, z0=z0, h=h, R=R,
                      F_acima=F_acima, liquida=liq, residuo_H=liq.resultante(),
                      residuo_M=liq.momento(zp, 0., zp))


def _produto(d, mascara):
    """d × máscara 0/1 constante por trechos (para montar o degrau)."""
    return d._combinar(mascara, lambda x, y: x * y)


# ----------------------------------------------------------------------------- Blum simplificado
@dataclass(frozen=True)
class EquilibrioBlum:
    """Equilíbrio de Blum simplificado para um Fp (por metro; item 8.5, D-65, D-88).

    Hachich et al., *Fundações: Teoria e Prática*, 2ª ed., cap. de estruturas de contenção (método
    de Blum); Padfield & Mair, CIRIA Report 104 (1984), método simplificado; Bowles, *Foundation
    Analysis and Design*, 5ª ed., cap. 13: as pressões abaixo do ponto de rotação são trocadas por
    uma CONTRAFORÇA concentrada C no ponto de rotação z0; acima de z0 vale a pressão líquida
    p_sup = σa + u_c − σp/Fp − u_e;
      ΣM(z0) = ∫₀^z0 p_sup·(z0 − z) dz = 0  → z0 (equação em z0; cúbica em solo homogêneo);
      ΣH = 0 → C = −∫₀^z0 p_sup dz (> 0, para a escavação, como R do método completo);
      pé = H + fator·(z0 − H), fator = 1,2 (acréscimo de 20 % de Blum para mobilizar C), medido
      do fundo de PROJETO — o 1,2 também sobre a sobreescavação ΔH (conservador; D-88)."""
    Fp: float
    fator: float
    z0: float            # ponto de rotação / ponto de aplicação de C (m, do topo)
    t0: float            # z0 − z_f (m)
    z_pe: float          # H + fator·(z0 − H)
    C: float             # contraforça (kN/m, > 0)
    F_acima: float       # ∫ p_sup de 0 a z0 (= −C)
    C_disponivel: float  # ∫ p_inv/Fp de z0 ao pé (contrapressão disponível no acréscimo)
    liquida: Diagrama    # p_sup de 0 a z0 (C concentrada em z0 fica fora do diagrama)
    residuo_M: float     # ΣM em z0 (≈ 0)
    inversao: str = 'blum'
    h: float = 0.

    @property
    def R(self):
        return self.C

    @property
    def z_t(self):
        return self.z0


def equilibrio_blum(pc, Fp=1., fator=1.2, z_lim=None):
    """Blum simplificado (ver `EquilibrioBlum`). z0 = primeira raiz (+ → −) de
    M(z0) = z0·F(z0) − I(z0) abaixo do fundo de cálculo, com o pé (H + fator·(z0 − H)) até z_lim.
    Devolve `EquilibrioBlum`, 'sem_empuxo' (M(z_f) <= 0: a pressão acima do fundo não tomba a
    cortina) ou None (sem raiz até z_lim: ficha 'infinita')."""
    if not fator >= 1:
        raise ValueError('Fator de Blum deve ser >= 1.')
    z_lim = pc.z_max if z_lim is None else min(z_lim, pc.z_max)
    sup, inv = _diagramas(pc, Fp)
    zf = pc.z_fundo
    A = _Acumulado(sup)

    def M(z0):
        F, I = A(z0)
        return z0 * F - I

    H = pc.H
    z0_lim = H + (z_lim - H) / fator
    z_ini = zf
    if M(zf) <= 0:
        # item 8.45c: M' = F: com F > 0 no fundo, M ainda sobe até F = 0; só sem empuxo se M não fica positivo aí (a mesma condição de `_linear`)
        if A(zf)[0] <= 0 or z0_lim <= zf:
            return 'sem_empuxo'
        zg = zf + (z0_lim - zf) * np.arange(1, N_GRADE + 1) / N_GRADE
        k = _primeira_raiz_grade(A.vetor(zg)[0])
        if k is None:
            return None
        ini = zf if k == 0 else float(zg[k - 1])
        z_ini = _brent(lambda z: A(z)[0], ini, float(zg[k]), A(ini)[0], A(float(zg[k]))[0])
        if M(z_ini) <= 1e-9:
            return 'sem_empuxo'
    ant, mant = z_ini, M(z_ini)
    z0 = None
    i0 = 1
    if z0_lim > z_ini:
        # item 8.36b: M na grade inteira de uma vez (mesma aritmética); o laço começa na primeira
        # raiz da grade
        ii = np.arange(1, N_GRADE + 1)
        zg = z_ini + (z0_lim - z_ini) * ii / N_GRADE
        Fg, Ig = A.vetor(zg)
        k = _primeira_raiz_grade(zg * Fg - Ig)
        i0 = N_GRADE + 1 if k is None else k + 1
        if i0 > 1:
            ant = z_ini + (z0_lim - z_ini) * (i0 - 1) / N_GRADE
            mant = M(ant)
    for i in range(i0, N_GRADE + 1 if z0_lim > z_ini else 1):
        z = z_ini + (z0_lim - z_ini) * i / N_GRADE
        mz = M(z)
        if mz <= 0:
            z0 = _brent(M, ant, z, mant, mz)
            break
        ant, mant = z, mz
    if z0 is None:
        return None
    F = A(z0)[0]
    if not F < 0:
        return None
    zp = H + fator * (z0 - H)
    return EquilibrioBlum(Fp=Fp, fator=fator, z0=z0, t0=z0 - zf, z_pe=zp, C=-F, F_acima=F,
                          C_disponivel=inv.resultante(z0, zp) if zp > z0 + 1e-12 else 0.,
                          liquida=_recorte(sup, z0), residuo_M=M(z0))


# ----------------------------------------------------------------------------- resultado
@dataclass(frozen=True)
class FichaCortina:
    """Ficha da cortina em balanço por um método (completo ou Blum; por metro). Profundidades a
    partir do topo do terreno contido; fichas D medidas do fundo de PROJETO (z = H)."""
    estado: str
    mensagem: str
    seguranca: str
    Fp: float                   # Fp do equilíbrio de projeto (1 no modo gamma_ficha)
    gamma_ficha: float          # γ aplicado (1 no modo Fp)
    inversao: object            # completo: 'linear'/'degrau'; Blum: 'blum'
    H: float
    delta_H: float
    z_fundo: float
    D_sem_fator: object         # ficha do equilíbrio com Fp = 1 (m)
    D_necessaria: object        # ficha de projeto (com Fp ou γ) (m)
    D_adotada: object           # = D_necessaria (calculada) ou a imposta (m)
    z_pe: object                # pé adotado = H + D_adotada
    comprimento: object         # z_pe − z_cabeca (cabeça da estaca no arrasamento)
    z_cabeca: float
    eq: object                  # Equilibrio/EquilibrioBlum de projeto (Fp, ou Fp = 1 no modo γ)
    eq_sem_fator: object        # idem com Fp = 1
    FS_obtido: object = None    # ficha imposta: Fp ou γ obtido
    FS_exigido: object = None
    eq_imposta: object = None   # ficha imposta no modo Fp: equilíbrio com o Fp obtido
    check: dict = field(default_factory=dict)
    hipoteses: tuple = field(default_factory=tuple)
    metodo: str = 'completo'    # 'completo' ou 'blum' (D-65)
    check_contraforca: object = None   # Blum: "Contraforça de Blum" (D-88); completo: None
    largura: object = None      # None = por metro; dict de `largura.larguras` = por estaca (8.6)

    @property
    def por_estaca(self):
        """True se R, C e os diagramas de `eq` estão por estaca armada (item 8.6)."""
        return self.largura is not None

    def por_metro(self, valor):
        """Valor (número ou Diagrama) por estaca armada → por metro de cortina: ÷ espaçamento
        entre armadas (s; SECANTE 2·s — D-70). Já por metro: o próprio valor."""
        return LG.por_metro(valor, self.largura)

    @property
    def R_por_metro(self):
        """R (completo) ou C (Blum) por metro de cortina (kN/m)."""
        return self.por_metro(self.R)

    @property
    def checks(self):
        """Checks no formato de `checks`: a ficha e, em Blum, a contraforça."""
        return [self.check] + ([self.check_contraforca] if self.check_contraforca else [])

    @property
    def z0(self):
        return self.eq.z0 if self.eq else None

    @property
    def R(self):
        return self.eq.R if self.eq else None


def _detalhe_eq(eq, H, un='kN/m'):
    return (f'ponto de rotação z0 = {_n(eq.z0)} m ({_n(eq.z0 - H)} m abaixo do fundo), pé de '
            f'equilíbrio a {_n(eq.z_pe - H)} m do fundo, R (abaixo de z0) = {_nu(eq.R, un)}')


def _detalhe_blum(eq, H, un='kN/m'):
    txt = (f'ponto de rotação z0 = {_n(eq.z0)} m ({_n(eq.z0 - H)} m abaixo do fundo), pé = '
           f'H + {_n(eq.fator)}·(z0 − H) a {_n(eq.z_pe - H)} m do fundo (t0 = z0 − z_f = '
           f'{_n(eq.t0)} m), contraforça C = {_nu(eq.C, un)}')
    return txt


def _validar(seguranca, Fp, gamma_ficha, ficha_imposta):
    if seguranca not in SEGURANCAS:
        raise ValueError("Segurança da ficha deve ser 'Fp' ou 'gamma_ficha' (D-66).")
    if seguranca == 'Fp' and not Fp >= 1:
        raise ValueError('Fp deve ser >= 1.')
    if seguranca == 'gamma_ficha' and not gamma_ficha >= 1:
        raise ValueError('γ da ficha deve ser >= 1.')
    if ficha_imposta is not None and not ficha_imposta > 0:
        raise ValueError('Ficha imposta deve ser > 0.')


def _ficha(pc, seguranca, Fp, gamma_ficha, ficha_imposta, z_cabeca, *, metodo, inversao, eq_fn,
           fs_fn, detalhe, nome, fonte, hip_metodo, contraforca=None):
    """Núcleo comum dos dois métodos (D-66, D-87, D-88): eq_fn(Fp) → equilíbrio ('sem_empuxo',
    None ou objeto com z_pe/z0/R); fs_fn(zp_imp) → (Fp obtido, equilíbrio); contraforca(eq, pé)
    → check da contraforça de Blum (o estado final é o pior entre a ficha e a contraforça)."""
    H, zf = pc.H, pc.z_fundo
    Fp_eq = Fp if seguranca == 'Fp' else 1.
    g = gamma_ficha if seguranca == 'gamma_ficha' else 1.
    exigido = Fp if seguranca == 'Fp' else gamma_ficha
    hip = list(pc.hipoteses)
    hip.append('Ficha medida do fundo de PROJETO (H); o equilíbrio usa o fundo de cálculo H + ΔH '
               f'(ΔH = {_n(pc.delta_H)} m, sobreescavação — D-76, D-87).')
    if seguranca == 'gamma_ficha':
        hip.append(f'γ = {_n(g)} aplicado à ficha do equilíbrio com Fp = 1 medida do fundo de '
                   + ('projeto, incluindo ΔH (conservador — D-87).' if pc.delta_H > 1e-9
                      else 'projeto (D-87).'))
    else:
        hip.append(f'Passivo dos dois lados (escavado e, abaixo do ponto de rotação, contido) '
                   f'dividido por Fp = {_n(Fp)} (D-66, D-86, D-87).')
    hip += hip_metodo
    base = dict(seguranca=seguranca, Fp=Fp_eq, gamma_ficha=g, inversao=inversao, H=H,
                delta_H=pc.delta_H, z_fundo=zf, z_cabeca=float(z_cabeca), hipoteses=tuple(hip),
                FS_exigido=exigido if ficha_imposta is not None else None, metodo=metodo,
                largura=pc.largura)
    un = pc.unidade_forca
    lim = f'{_n(pc.z_max - H)} m abaixo do fundo'

    eq1 = eq_fn(1.)
    eq = eq1 if Fp_eq == 1. else eq_fn(Fp_eq)

    def _ck(estado, valor, limite, detalhe_):
        return EST._check(nome, estado, valor, limite, detalhe_, fonte)

    imp_z = dict(D_adotada=ficha_imposta,
                 z_pe=None if ficha_imposta is None else H + ficha_imposta,
                 comprimento=None if ficha_imposta is None else H + ficha_imposta - z_cabeca)
    if eq == 'sem_empuxo' or eq1 == 'sem_empuxo':
        msg = MSG_SEM_EMPUXO
        return FichaCortina(estado=NAO_VERIFICADO, mensagem=msg, D_sem_fator=None,
                            D_necessaria=None, eq=None, eq_sem_fator=None,
                            check=_ck(NAO_VERIFICADO, None, None, msg), **imp_z, **base)
    if eq is None:
        msg = (f'Sem equilíbrio em balanço até {lim} (Fp = {_n(Fp_eq)}): a pressão líquida não '
               'reverte o bastante abaixo do fundo (ficha "infinita"). Rever o solo, o Fp ou usar '
               'apoio (tirante/estronca).')
        D1 = None if eq1 is None else eq1.z_pe - H
        return FichaCortina(estado=NAO_ATENDE, mensagem=msg, D_sem_fator=D1, D_necessaria=None,
                            eq=None, eq_sem_fator=eq1 if eq1 else None, FS_obtido=None,
                            check=_ck(NAO_ATENDE, None, exigido, msg), **imp_z, **base)

    if eq1 is None:
        # item 8.45c: a ficha e os esforços pedem os dois equilíbrios, com o fator e com Fp = 1: sem o segundo, sem número, e não quebra
        msg = (f'Sem equilíbrio com Fp = 1 até {lim}: a ficha e os esforços não têm resultado. Rever o solo e os níveis d\'água.')
        return FichaCortina(estado=NAO_VERIFICADO, mensagem=msg, D_sem_fator=None,
                            D_necessaria=None, eq=None, eq_sem_fator=None,
                            check=_ck(NAO_VERIFICADO, None, None, msg), **imp_z, **base)

    for q in [x for x in ((eq,) if eq1 is eq else (eq, eq1)) if getattr(x, 'pes_salto', None)]:
        zl, zd = q.pes_salto
        base['hipoteses'] += (f"Pé numa interface de solo fraco sobre solo forte, sem raiz com a transição linear comum (Fp = {_n(q.Fp)}): adotado o maior pé entre a transição linear fechada na interface "
                              f"({'não fecha' if zl is None else _n(zl) + ' m'}) e a inversão em degrau, rotação rígida, CIRIA 104 ({'sem solução' if zd is None else _n(zd) + ' m'}). "
                              f"Governou {'o degrau' if q.inversao == 'degrau' else 'a transição linear'}, com os esforços desse método (D-168, decisão do engenheiro).",)
    D1 = eq1.z_pe - H
    D_nec = g * (eq.z_pe - H)      # Fp: γ = 1 e eq com Fp; γ: eq = eq1
    if ficha_imposta is None:
        msg = (f'Ficha de projeto D = {_n(D_nec)} m (do fundo de projeto; Fp = {_n(Fp_eq)}, '
               f'γ = {_n(g)}); sem fator D = {_n(D1)} m; ' + detalhe(eq, H, un) + '.')
        zp = H + D_nec
        # contraforça: pé do equilíbrio SEM o γ (no modo γ, eq = eq1) — conservador (D-88)
        ckc = contraforca(eq, eq.z_pe) if contraforca else None
        estado = EST.pior_estado([ATENDE] + ([ckc['estado']] if ckc else []))
        if ckc:
            msg += ' ' + ckc['detalhe']
        return FichaCortina(estado=estado, mensagem=msg, D_sem_fator=D1, D_necessaria=D_nec,
                            D_adotada=D_nec, z_pe=zp, comprimento=zp - z_cabeca, eq=eq,
                            eq_sem_fator=eq1, check=_ck(ATENDE, D_nec, None, msg),
                            check_contraforca=ckc, **base)

    # --- ficha imposta → FS obtido
    zp_imp = H + ficha_imposta
    eq_imp = None
    if seguranca == 'gamma_ficha':
        FS = ficha_imposta / D1 if D1 > 0 else math.inf
        txt = (f'γ obtido = D imposta / D(Fp = 1) = {_n(ficha_imposta)}/{_n(D1)} = {_n(FS)}')
    elif zp_imp <= zf + 1e-9:
        FS = 0.
        txt = (f'ficha imposta {_n(ficha_imposta)} m não passa do fundo de cálculo '
               f'(ΔH = {_n(pc.delta_H)} m): FS obtido nulo')
    else:
        FS, eq_imp = fs_fn(zp_imp)
        sinal = '> ' if FS >= FP_MAX else ('< ' if FS <= FP_MIN else '')
        txt = f'Fp obtido (equilíbrio-limite com o pé imposto) = {sinal}{_n(FS)}'
    ok = FS >= exigido - 1e-6
    msg = (f'Ficha imposta D = {_n(ficha_imposta)} m: {txt}; exigido {_n(exigido)} '
           f'({"Fp" if seguranca == "Fp" else "γ"}). Ficha necessária D = {_n(D_nec)} m.')
    estado = ATENDE if ok else NAO_ATENDE
    ckc = None
    if contraforca:
        # equilíbrio de PROJETO (Fp exigido; no modo γ, Fp = 1), pé = o imposto sem passar do pé
        # desse equilíbrio: o comprimento excedente não é creditado (conservador, D-88)
        ckc = contraforca(eq, min(zp_imp, eq.z_pe))
        msg += ' ' + ckc['detalhe']
    estado_f = EST.pior_estado([estado] + ([ckc['estado']] if ckc else []))
    return FichaCortina(estado=estado_f, mensagem=msg, D_sem_fator=D1, D_necessaria=D_nec,
                        D_adotada=ficha_imposta, z_pe=zp_imp, comprimento=zp_imp - z_cabeca,
                        eq=eq, eq_sem_fator=eq1, FS_obtido=FS, eq_imposta=eq_imp,
                        check=_ck(estado, FS, exigido, msg), check_contraforca=ckc, **base)


def ficha_completa(pc, seguranca='Fp', Fp=2.0, gamma_ficha=1.4, ficha_imposta=None,
                   inversao='linear', z_cabeca=0.):
    """Ficha da cortina em balanço pelo método completo (por metro) a partir das pressões `pc`
    (`pressoes.pressoes`, com z_max = limite da busca do pé).

    seguranca 'Fp' (passivo /Fp; o argumento vale 2,0, o padrão dos Critérios é 1,5 desde o 8.29 —
    D-138) ou 'gamma_ficha' (ficha com Fp = 1 × γ, padrão 1,4)
    (D-66); ficha_imposta: comprimento D (m, do fundo de projeto) → FS obtido × exigido; z_cabeca:
    profundidade da cabeça da estaca (arrasamento) para o comprimento total.
    Nunca levanta exceção por falta de solução: devolve o estado e a mensagem."""
    _validar(seguranca, Fp, gamma_ficha, ficha_imposta)
    if inversao not in INVERSOES:
        raise ValueError("Inversão deve ser 'linear' (Das/Bowles) ou 'degrau' (rotação rígida).")
    if inversao == 'linear':
        hm = ['Inversão abaixo do ponto de rotação com transição linear até o pé (Das, cap. 9; '
              'Bowles, cap. 13).']
    else:
        hm = ['Inversão em degrau no ponto de rotação (rotação rígida; CIRIA 104).']
    return _ficha(pc, seguranca, Fp, gamma_ficha, ficha_imposta, z_cabeca, metodo='completo',
                  inversao=inversao, eq_fn=lambda f: equilibrio(pc, f, inversao),
                  fs_fn=lambda zp: fs_ficha_imposta(pc, zp, inversao), detalhe=_detalhe_eq,
                  nome=NOME, fonte=FONTE, hip_metodo=hm)


def ficha_blum(pc, seguranca='Fp', Fp=2.0, gamma_ficha=1.4, ficha_imposta=None, z_cabeca=0.,
               fator=None):
    """Ficha da cortina em balanço por Blum simplificado (por metro; item 8.5; ver
    `EquilibrioBlum`). Mesma segurança (D-66) e mesma convenção da ficha (do fundo de projeto,
    D-87) do método completo (D-88):
    - 'Fp': passivo /Fp, D = fator·(z0(Fp) − H) (o 1,2 também sobre ΔH, D-88);
    - 'gamma_ficha': D = γ·fator·(z0(Fp = 1) − H) — γ sobre a ficha de Blum JÁ com o
      acréscimo de 20 % (o 1,2 é parte do método, substitui a zona invertida; o γ é a segurança;
      a outra leitura, γ no lugar do 1,2, daria ficha menor — D-88);
    - ficha imposta: 'Fp' → Fp que leva o pé de Blum ao pé imposto; 'gamma_ficha' → γ = D imposta
      / D(Fp = 1).
    - check "Contraforça de Blum" (D-88): C disponível = ∫ p_inv/Fp de z0 ao pé (passivo do lado
      contido − ativo do lado escavado ± água, D-87) >= C → Atende; senão Não atende (o estado do
      resultado é o pior entre a ficha e a contraforça). Sempre no equilíbrio de projeto (Fp
      exigido; no modo γ, Fp = 1) com o pé desse equilíbrio (sem γ); ficha imposta mais curta
      limita o pé, mais longa não é creditada (conservador).
    fator: acréscimo de Blum (padrão FATOR_BLUM = 1,2). Nunca levanta exceção por falta de
    solução: devolve o estado e a mensagem."""
    fator = FATOR_BLUM if fator is None else fator
    _validar(seguranca, Fp, gamma_ficha, ficha_imposta)
    if not fator >= 1:
        raise ValueError('Fator de Blum deve ser >= 1.')
    # o trecho "também sobre a sobreescavação" só quando há ΔH (sobreescavação desligada → ΔH = 0)
    sob = ', o acréscimo também sobre a sobreescavação (conservador)' if pc.delta_H > 1e-9 else ''
    hm = [f'Blum simplificado: pressões abaixo do ponto de rotação trocadas pela contraforça C '
          f'concentrada em z0 (ΣM(z0) = 0, C = ΣH); pé = H + {_n(fator)}·(z0 − H){sob}; '
          'contraforça verificada contra a '
          'contrapressão disponível de z0 ao pé (Hachich et al., Fundações: Teoria e Prática; '
          'Padfield & Mair, CIRIA 104; Bowles, cap. 13; D-88).']

    def contraforca(e, pe):
        Cd = _diagramas(pc, e.Fp)[1].resultante(e.z0, pe) if pe > e.z0 + 1e-12 else 0.
        ok = Cd >= e.C - 1e-6
        un = pc.unidade_forca
        det = (f'Contraforça de Blum: C = {_nu(e.C, un)} em z0 = {_n(e.z0)} m; contrapressão '
               f'disponível de z0 ao pé ({_n(pe)} m, Fp = {_n(e.Fp)}) = {_nu(Cd, un)}'
               + ('.' if ok else ' < C: NÃO ATENDE — o acréscimo de Blum não mobiliza C; usar '
                  'o método completo ou aumentar a ficha (D-88).'))
        return EST._check(NOME_CONTRAFORCA, ATENDE if ok else NAO_ATENDE, Cd, e.C, det,
                          FONTE_BLUM)

    return _ficha(pc, seguranca, Fp, gamma_ficha, ficha_imposta, z_cabeca, metodo='blum',
                  inversao='blum', eq_fn=lambda f: equilibrio_blum(pc, f, fator),
                  fs_fn=lambda zp: fs_blum_imposta(pc, zp, fator), detalhe=_detalhe_blum,
                  nome=NOME_BLUM, fonte=FONTE_BLUM, hip_metodo=hm, contraforca=contraforca)


def _fs_imposta(eq_fn, zp_imp):
    """Fp que leva ao equilíbrio-limite com o pé em zp_imp (D-87): bisseção em Fp sobre o pé de
    equilíbrio z_pé(Fp), crescente com Fp (menos passivo → mais ficha). Faixa [FP_MIN, FP_MAX];
    Fp < 1 = nem o passivo pleno equilibra. eq_fn(Fp, z_lim). Devolve (Fp, equilíbrio ou None)."""

    def basta(Fp):
        e = eq_fn(Fp, zp_imp)
        if e == 'sem_empuxo':
            return True, None
        return (e is not None and e.z_pe <= zp_imp + 1e-9), e

    ok_hi, e_hi = basta(FP_MAX)
    if ok_hi:
        return FP_MAX, e_hi
    ok_lo, e_lo = basta(FP_MIN)
    if not ok_lo:
        return FP_MIN, None
    lo, hi, e_ok = FP_MIN, FP_MAX, e_lo
    for _ in range(60):
        if hi - lo < 1e-7 * hi:
            break
        m = math.sqrt(lo * hi) if hi / lo > 4 else (lo + hi) / 2
        ok, e = basta(m)
        if ok:
            lo, e_ok = m, e
        else:
            hi = m
    return lo, e_ok


def fs_ficha_imposta(pc, zp_imp, inversao='linear'):
    """Fp obtido com o pé imposto pelo método completo (D-87). Devolve (Fp, Equilibrio ou None)."""
    return _fs_imposta(lambda Fp, zl: equilibrio(pc, Fp, inversao, z_lim=zl), zp_imp)


def fs_blum_imposta(pc, zp_imp, fator=None):
    """Fp obtido com o pé imposto por Blum (H + fator·(z0(Fp) − H) = zp_imp; D-88)."""
    fator = FATOR_BLUM if fator is None else fator
    return _fs_imposta(lambda Fp, zl: equilibrio_blum(pc, Fp, fator, z_lim=zl), zp_imp)


# ----------------------------------------------------------------------------- regra de adoção
@dataclass(frozen=True)
class FichaAdotada:
    """Ficha adotada pela regra de `criteria['cortina']['metodo_ficha']` (D-65): 'completo' (padrão
    desde o item 8.29, D-138), 'maior' (calcula os dois e adota a MAIOR ficha — com ficha imposta,
    o MENOR FS obtido) ou 'blum'. Guarda os resultados que GOVERNAM (`completo`, `blum`; o não
    calculado fica None — são eles que entram na envoltória dos esforços e no deslocamento) e, na
    regra 'completo', o Blum calculado só como INFORMATIVO em `blum_informativo` (memória, tela e
    texto do check; não governa, não entra nos esforços nem no deslocamento, e a contraforça fica
    "Não aplicável" — D-138); os demais atributos (D_necessaria, D_adotada, z_pe, comprimento,
    FS_obtido, eq, z0, R, ...) são os do método adotado (`adotada`)."""
    metodo: str
    metodo_adotado: str
    adotada: FichaCortina
    completo: object
    blum: object
    estado: str
    mensagem: str
    check: dict
    hipoteses: tuple
    check_contraforca: object = None   # Blum calculado: reprova só se Blum for o adotado (D-88)
    # item 8.19a (D-108): cenário da água do lado escavado no caso duplo (NA do lado contido acima
    # do fundo de cálculo e, do lado escavado, sem NA ou NA abaixo do fundo) — 'fundo', 'seco' ou
    # 'informado' (o adotado, que governa); None fora do caso duplo. `alternativa` = a
    # FichaAdotada do outro cenário (entra na envoltória dos esforços, D-90/D-108).
    agua_escavado: object = None
    alternativa: object = None
    # item 8.29 (D-138): na regra 'completo', o resultado de Blum calculado à parte, só informativo
    blum_informativo: object = None
    blum_informativo_erro: object = None   # texto da falha do Blum informativo (não derruba a ficha)
    # item 8.41b (D-164), opção EC7 DA1-C2: ficha dos característicos no pé adotado, para esforços e serviço (`caracteristica`);
    # True = este resultado vem dos parâmetros de cálculo (`_segmento_ec7`)
    base_caracteristica: object = None
    parametros_calculo: bool = False
    ficha_calculo: object = None        # a ficha com os parâmetros de cálculo, para o Md e o Vd de C2 (`esforcos`)

    @property
    def checks(self):
        """Checks no formato de `checks`: a ficha adotada e, se Blum foi calculado, a contraforça."""
        return [self.check] + ([self.check_contraforca] if self.check_contraforca else [])

    def __getattr__(self, nome):
        if nome.startswith('_'):
            raise AttributeError(nome)
        return getattr(object.__getattribute__(self, 'adotada'), nome)


def _governa(rs, imposta):
    """Resultado que governa entre os calculados (D-65, D-88): sem solução ('infinita') primeiro;
    com ficha imposta, o menor FS obtido; calculada, a maior ficha; sem número → o primeiro."""
    sem = [r for r in rs if r.estado == NAO_ATENDE and r.eq is None]
    if sem:
        return sem[0]
    if imposta:
        com = [r for r in rs if r.FS_obtido is not None]
        if com:
            return min(com, key=lambda r: r.FS_obtido)
    else:
        com = [r for r in rs if r.D_necessaria is not None]
        if com:
            return max(com, key=lambda r: r.D_necessaria)
    return rs[0]


def _resumo(r):
    if r.D_necessaria is None:
        return r.estado.lower()
    txt = f'D = {_n(r.D_necessaria)} m'
    if r.FS_obtido is not None:
        txt += f', FS obtido = {_n(r.FS_obtido)}'
    return txt


_NOME_METODO = {'completo': 'método completo', 'blum': 'Blum simplificado'}


def adotar_ficha(completo=None, blum=None, metodo='maior'):
    """Aplica a regra de adoção (D-65) a fichas já calculadas (`ficha_completa`/`ficha_blum`,
    com a mesma ficha imposta ou ambas calculadas). Na regra 'completo', um `blum` dado vira
    INFORMATIVO (item 8.29, D-138): fica em `blum_informativo`, aparece no texto do check da ficha
    e a contraforça de Blum vai como "Não aplicável" (só faz sentido quando Blum governa, D-88)."""
    if metodo not in P.METODOS_FICHA:
        raise ValueError("Método da ficha deve ser 'maior', 'completo' ou 'blum' (D-65).")
    informativo = None
    if metodo == 'completo':
        if completo is None:
            raise ValueError("Método 'completo' exige o resultado do método completo.")
        informativo, blum, rs = blum, None, [completo]
    elif metodo == 'blum':
        if blum is None:
            raise ValueError("Método 'blum' exige o resultado de Blum.")
        completo, rs = None, [blum]
    else:
        if completo is None or blum is None:
            raise ValueError("Método 'maior' exige os dois resultados.")
        rs = [completo, blum]
    imposta = rs[0].FS_exigido is not None
    ad = _governa(rs, imposta)
    hip = list(dict.fromkeys(h for r in rs for h in r.hipoteses))
    if metodo == 'maior':
        regra = 'o menor FS obtido' if imposta else 'a maior ficha'
        hip.append("Regra de adoção 'maior' (D-65): calculados o método completo e Blum "
                   f'simplificado; adotado {regra} (conservador).')
        msg = (f'Adotado: {_NOME_METODO[ad.metodo]} ({regra}, regra "maior" — D-65). '
               f'Completo: {_resumo(completo)}; Blum: {_resumo(blum)}. {ad.mensagem}')
    elif metodo == 'completo':
        # padrão desde o item 8.29 (decisão do engenheiro, D-138): Blum só informativo
        hip.append('Ficha pelo método completo (regra de Critérios; padrão por decisão do engenheiro — '
                   'D-65, D-138)' + ('; Blum simplificado calculado só como informativo, sem governar.'
                                     if informativo is not None and not isinstance(informativo, str)
                                     else '.'))
        msg = f'Método completo: {ad.mensagem}'
        if isinstance(informativo, str):
            msg += f' Blum informativo não calculado: {informativo}.'
        elif informativo is not None:
            msg += f' Blum simplificado (informativo, não governa): {_resumo(informativo)}.'
    else:
        hip.append(f'Ficha pelo {_NOME_METODO[metodo]} (escolha em Critérios, D-65).')
        msg = f'{_NOME_METODO[metodo][0].upper()}{_NOME_METODO[metodo][1:]}: {ad.mensagem}'
    ck = EST._check(NOME_ADOTADA, ad.check['estado'], ad.check.get('valor'), ad.check.get('limite'), msg,
                    FONTE if ad.metodo == 'completo' else FONTE_BLUM)
    ckc = blum.check_contraforca if blum is not None else None
    if ckc and ad.metodo != 'blum':
        ckc = dict(ckc, estado=EST.NAO_APLICAVEL,
                   detalhe='Blum não governa (adotado o método completo, regra "maior" — D-65); '
                           + ckc['detalhe'])
    falha_informativo = informativo if isinstance(informativo, str) else None
    if falha_informativo is not None:
        informativo = None
    if informativo is not None and informativo.check_contraforca:
        # regra 'completo' (D-138): a contraforça só faz sentido quando Blum governa (D-88) — fica
        # "Não aplicável", com os números de Blum no detalhe, como na regra 'maior' com o completo
        ki = informativo.check_contraforca
        ckc = dict(ki, estado=EST.NAO_APLICAVEL,
                   detalhe='Blum só informativo (regra "completo" de Critérios — D-65, D-138); '
                           + ki['detalhe'])
    return FichaAdotada(metodo=metodo, metodo_adotado=ad.metodo, adotada=ad, completo=completo,
                        blum=blum, estado=ad.estado, mensagem=msg, check=ck, hipoteses=tuple(hip),
                        check_contraforca=ckc, blum_informativo=informativo,
                        blum_informativo_erro=falha_informativo)


# ----------------------------------------------------------------------------- trecho
def _busca(segment, calc, imp, fatores_z_max, larg=None, agua_escavado=None):
    """Calcula com z_max = fator·z_f, ampliando enquanto não houver equilíbrio (D-87); com `larg`,
    as pressões vão por estaca armada (`largura.por_estaca`, item 8.6); `agua_escavado` = cenário
    do caso duplo da água do lado escavado (D-108)."""
    c = segment['cortina']
    cc = segment['criteria']['cortina']
    H = c['H']
    zf_aprox = H + PR.sobreescavacao(H, cc['sobreescavacao'], cc['sobreescavacao_fracao'],
                                     cc['sobreescavacao_max'])
    r = None
    for f in fatores_z_max:
        z_max = f * zf_aprox
        if imp is not None:
            z_max = max(z_max, H + imp + 1.)
        pc = PR.pressoes_trecho(segment, z_max=z_max, agua_escavado=agua_escavado)
        if larg is not None:
            pc = LG.por_estaca(pc, larg)
        r = calc(pc)
        if r.eq is not None or r.estado == NAO_VERIFICADO:
            break
    return r


def _segmento_ec7(segment):
    """Parâmetros de cálculo do EC7 DA1-C2 (EN 1997-1:2004, Tab. A.3 e A.4; 2.4.6.2): φd = atan(tg φ'/1,25) e c'/1,25 em todas as
    camadas, dos dois lados; δd = atan(tg δ/1,25); q × 1,3. γ e água sem fator (A2: permanente 1,0). O δ do passivo sai de φd."""
    s = copy.deepcopy(segment)
    so = s['soil']
    reduz = lambda ang: math.degrees(math.atan(math.tan(math.radians(ang)) / P.EC7_C2_GAMMA_M))
    for k in (so.get('layers') or []) + [so]:
        k['phi'] = reduz(k['phi'])
        k['c'] = (k.get('c') or 0.) / P.EC7_C2_GAMMA_M
    so['delta'] = reduz(so.get('delta') or 0.)
    so['q'] = (so.get('q') or 0.) * P.EC7_C2_GAMMA_Q
    return s


def _com_adotada(fa, **campos):
    """`fa` com a ficha adotada alterada, mantendo `completo`/`blum` iguais a ela por identidade (`esforcos`: "método não adotado")."""
    ad = replace(fa.adotada, **campos)
    outros = {k: (ad if getattr(fa, k) is fa.adotada else getattr(fa, k)) for k in ('completo', 'blum')}
    return replace(fa, adotada=ad, **outros)


def caracteristica(ficha):
    """Ficha cujo equilíbrio dá esforços e serviço: na opção EC7 DA1-C2, a dos parâmetros característicos, com o pé adotado (D-164)."""
    base = getattr(ficha, 'base_caracteristica', None)
    return ficha if base is None else base


def _ficha_ec7(segment, **kw):
    """Opção 'EC7_DA1_C2' (item 8.41b, D-164). Calcula a ficha com os parâmetros de cálculo (`fd`) e com os característicos (`fk`), ambas com
    Fp = 1, e adota a que governa (`_governa`, D-65): reduzir c' encurta a fenda e tira água, e `fd` pode ficar abaixo de `fk`. O resultado
    é o da ficha que governa, inteiro (método, z0, R e textos); `base_caracteristica` guarda `fk` no pé adotado, para Mk, Vk e serviço;
    `ficha_calculo` guarda `fd`, para Md = máx(γf·Mk; M de C2) e Vd idem (`esforcos`)."""
    k = copy.deepcopy(segment)
    k['criteria']['cortina'].update(seguranca='Fp', Fp=1.)
    fd, fk = ficha_trecho(_segmento_ec7(k), **kw), ficha_trecho(k, **kw)
    gov = _governa([fd, fk], fd.FS_exigido is not None)
    txt = (f"EC7 DA1-C2 (tg φ' e c' ÷ {_n(P.EC7_C2_GAMMA_M)}, q × {_n(P.EC7_C2_GAMMA_Q)}, δ do passivo de φd, Fp = 1; "
           'EN 1997-1:2004, Anexo A)')
    hip = [f'Ficha pela opção {txt}; Mk e Vk com os parâmetros característicos, no equilíbrio-limite com Fp = 1.']
    base = None
    if gov is fk:
        hip.append("A ficha com os parâmetros característicos e Fp = 1 governa: reduzir c' encurtou a zona de tração com água (hipótese conservadora).")
        msg = f"{txt}: governa o equilíbrio com os parâmetros característicos. {fk.mensagem}"
    else:
        msg = f'{txt}: {fd.mensagem}'
        if fk.eq is None:
            if fd.eq is not None:
                hip.append('Sem empuxo líquido com os parâmetros característicos: equilíbrio e esforços com os parâmetros de cálculo (hipótese conservadora).')
        else:
            msg += f' Com os parâmetros característicos, Fp = 1: D = {_n(fk.D_necessaria)} m.'
            base = replace(_com_adotada(fk, seguranca=P.SEGURANCA_EC7, D_adotada=fd.D_adotada, z_pe=fd.z_pe, comprimento=fd.comprimento),
                           ficha_calculo=fd if fd.eq is not None else None)
    r = _com_adotada(gov, seguranca=P.SEGURANCA_EC7, mensagem=msg)
    return replace(r, mensagem=msg, check=dict(gov.check, detalhe=msg), hipoteses=gov.hipoteses + tuple(hip),
                   base_caracteristica=base, parametros_calculo=gov is fd, ficha_calculo=fd if fd.eq is not None else None)


def ficha_trecho(segment, inversao='linear', fatores_z_max=(4., 8., 16., 32.), metodo=None,
                 s=None, blum_informativo=True):
    # resultado imutável, e a ficha não lê a armadura
    return MM.calcular('ficha', [MM.sem_armadura(segment), inversao, fatores_z_max, metodo, s, blum_informativo],
                       lambda: _ficha_trecho(segment, inversao, fatores_z_max, metodo, s, blum_informativo))


def _ficha_trecho(segment, inversao='linear', fatores_z_max=(4., 8., 16., 32.), metodo=None,
                  s=None, blum_informativo=True):
    """Ficha de um trecho CORTINA validado pela regra de `criteria['cortina']['metodo_ficha']`
    (D-65; `metodo` sobrepõe): 'completo' (padrão dos Critérios desde o 8.29, D-138); 'maior'
    calcula o método completo e Blum e adota a maior
    ficha (ficha imposta: o menor FS obtido); 'blum' só Blum. Critérios: segurança, Fp, γ
    (D-66); sobreescavação etc. via `pressoes_trecho`; ficha calculada/imposta do bloco cortina.
    Busca o pé até z_max = fator·z_f, aumentando o fator enquanto não houver equilíbrio (D-87).
    Comprimento da estaca do arrasamento (`project.cota_arrasamento`) ao pé.

    POR ESTACA ARMADA (item 8.6): as pressões levam as larguras de cálculo do tipo
    (`largura.larguras`: ESPACADA ativo s / passivo D, ou a largura efetiva de Weißenbach <= s com
    `criteria['cortina']['passivo_3d']` 'weissenbach' (padrão — item 8.10a) — D-68, D-89;
    JUSTAPOSTA s; SECANTE 2·s — D-70) com o espaçamento `s` (padrão: o INFORMADO no bloco cortina, >= o real ajustado do trecho
    — conservador na ESPACADA, indiferente nas outras; o real vem de `ficha_projeto` — D-89).
    R, C e os diagramas de `eq` ficam em kN/estaca e kN/m por estaca; `por_metro(valor)` e
    `R_por_metro` convertem (÷ espaçamento entre armadas); `largura` guarda as larguras.
    Regra 'completo' (padrão desde o item 8.29, D-138): com `blum_informativo` (padrão True) Blum
    também é calculado, só INFORMATIVO (`FichaAdotada.blum_informativo`); False dispensa a conta
    (ficha de serviço do deslocamento e buscas do pré-dimensionamento, que só usam o que governa).
    Devolve `FichaAdotada` (com os resultados para a memória)."""
    c = segment['cortina']
    cc = segment['criteria']['cortina']
    if cc['seguranca'] == P.SEGURANCA_EC7:
        return _ficha_ec7(segment, inversao=inversao, fatores_z_max=fatores_z_max, metodo=metodo, s=s,
                          blum_informativo=blum_informativo)
    metodo = cc.get('metodo_ficha', 'maior') if metodo is None else metodo
    if metodo not in P.METODOS_FICHA:
        raise ValueError("Método da ficha deve ser 'maior', 'completo' ou 'blum' (D-65).")
    imp = c['ficha'] if c.get('ficha_modo') == 'imposta' else None
    topo = P.cota_topo_cortina(segment)
    z_cab = topo - P.cota_arrasamento(segment)
    # passivo 3D das ESPACADAS (Weißenbach limitado a s, padrão; ou nenhum) — item 8.10a
    larg = LG.larguras(c, c['s'] if s is None else s, cc.get('passivo_3d'))
    kw = dict(seguranca=cc['seguranca'], Fp=cc['Fp'], gamma_ficha=cc['gamma_ficha'],
              ficha_imposta=imp, z_cabeca=z_cab)

    def calcular(agua):
        rc = rb = None
        if metodo in ('maior', 'completo'):
            rc = _busca(segment, lambda pc: ficha_completa(pc, inversao=inversao, **kw), imp,
                        fatores_z_max, larg, agua)
        if metodo in ('maior', 'blum'):
            rb = _busca(segment, lambda pc: ficha_blum(pc, **kw), imp, fatores_z_max, larg, agua)
        elif blum_informativo:
            # regra 'completo' (D-138): Blum só informativo — QUALQUER falha dele não derruba a
            # ficha; vira o texto "Blum informativo não calculado: …" no check e na memória
            try:
                rb = _busca(segment, lambda pc: ficha_blum(pc, **kw), imp, fatores_z_max, larg, agua)
            except Exception as exc:          # noqa: BLE001 — informativo, nunca governa
                rb = f'{type(exc).__name__}: {exc}'
        return adotar_ficha(rc, rb, metodo)

    origem = ('informado no trecho (>= o real ajustado; conservador na ESPACADA — D-89)'
              if s is None else 'real do trecho (D-82)')
    extra = (f'Espaçamento de cálculo s = {larg["s"]:.3f} m, {origem}; resultados por estaca '
             f'armada e por metro (÷ {larg["espacamento_armadas"]:.3f} m entre armadas) — item '
             f'8.6.',)
    duplo = PR.caso_duplo_trecho(segment)
    if not duplo['duplo']:
        r = calcular(None)
        return replace(r, hipoteses=r.hipoteses + extra)
    # caso duplo da água do lado escavado (D-108): NA do lado contido acima do fundo de cálculo e,
    # do lado escavado, sem NA ('fundo' × 'seco') ou NA abaixo do fundo ('fundo' × 'informado').
    # Nenhum dos dois é sempre o que governa (a resistência muda em (z − z_f)·[γw − Kp/Fp·(γ − γ')])
    # → calcula os dois e adota o que governa pela mesma regra da adoção entre métodos (D-65): sem
    # solução primeiro; ficha imposta, o menor FS; calculada, a maior ficha
    c1, c2 = duplo['cenarios']
    r1, r2 = calcular(c1), calcular(c2)
    gov = _governa([r1, r2], r1.FS_exigido is not None)
    cen, alt = (c1, r2) if gov is r1 else (c2, r1)
    nomes = {'fundo': 'água no fundo de cálculo (como na ruptura hidráulica, D-91)',
             'seco': 'lado escavado seco (cenário-limite)',
             'informado': 'NA do lado escavado rebaixado como informado'}
    hip = (gov.hipoteses + extra
           + (f"Água do lado escavado (D-108): calculados os dois cenários; {nomes[c1]}: "
              f"{_resumo(r1)}; {nomes[c2]}: {_resumo(r2)}. Adotado o que governa ({nomes[cen]}: "
              f"{'menor FS' if r1.FS_exigido is not None else 'maior ficha'}); o outro entra na "
              f"envoltória dos esforços.",))
    msg = f'Água do lado escavado: {nomes[cen]} (governa, D-108). {gov.mensagem}'
    return replace(gov, hipoteses=hip, mensagem=msg, check=dict(gov.check, detalhe=msg),
                   agua_escavado=cen, alternativa=alt)


def ficha_projeto(project, i, **kw):
    """Ficha do trecho CORTINA i de um projeto validado com o espaçamento REAL do trecho
    (`geometria.geometria_trecho`: s = L/n_vãos <= s informado — D-82) nas larguras de cálculo
    (item 8.6). kw: os de `ficha_trecho` (inversao, fatores_z_max, metodo)."""
    g = G.geometria_trecho(project, i)
    return ficha_trecho(project['segments'][i], s=g['s'], **kw)

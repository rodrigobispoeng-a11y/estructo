"""Item 8.34 — P4 da especificação `docs/MELHORIAS_CORTINAS.md`: origem de Mk/Vk (`origem_Mk_Vk`) e
majoração (Fp × γf). Decisão do engenheiro (D-143 q.4): padrão B; A e C informativos na memória (D-146).

ORÁCULO 1 — a especificação (seção P4, "Aceitação"): "T1 com hipóteses atuais: opção A → Mk = 531,9
kN·m; opção B → Mk = 468,9 kN·m" (por estaca), tolerância ±2 % em M (seção "Casos de teste"). Entrada:
o projeto T1 do engenheiro, `tests/dados/t1_melhorias_cortina.json`, com z_fenda_max 'ate_zc' (as
"hipóteses atuais", o T1-A, como no 8.31). Também da especificação: "No T1: 745 contra 656 kN·m
(−12 %)" = Md(A) = 1,4·531,9 = 744,7 e Md(B) = 1,4·468,9 = 656,5.

ORÁCULO 2 — cálculo à mão (opção C não tem oráculo na especificação). Caso pequeno, por metro: areia
seca γ = 18 kN/m³, φ' = 30°, c' = 0, q = 0, H = 5 m, sem água, Rankine (Ka = 1/3, Kp = 3), sem
sobreescavação; ficha pelo método completo com Fp = 1,5; γf = 1,4.
  Pressão líquida acima do ponto de rotação, com o passivo dividido por F (Das, 7ª ed., cap. 9,
  "Cantilever sheet piling penetrating sandy soil": Mmáx no ponto de cortante nulo):
      p(z) = γ·Ka·z − γ·(Kp/F)·(z − H)        (z > H; acima do fundo só o ativo)
  Cortante nulo a y abaixo do fundo: ½γKa(H + y)² = ½γ(Kp/F)y²  →  y = H·√Ka/(√(Kp/F) − √Ka).
  M(y) = γKa(H + y)³/6 − γ(Kp/F)y³/6 = (H + y)³ − 3·(Kp/F)·y³   (γKa/6 = 1; γ/6 = 3).
  (B) F = 1: √3 = 1,73205, √Ka = 0,57735 → y = 2,88675/1,15470 = 2,50000 m;
      Mk = 7,5³ − 9·2,5³ = 421,875 − 140,625 = 281,25 kN·m/m → Md(B) = 1,4·281,25 = 393,75.
  (A) F = Fp = 1,5 (governa o equilíbrio de projeto): Kp/F = 2, √2 = 1,41421 →
      y = 2,88675/0,83686 = 3,44949 m; Mk = 8,44949³ − 6·3,44949³ = 603,242 − 246,272 = 356,97
      → Md(A) = 1,4·356,97 = 499,76.
  (C) ações × 1,4 e passivo pleno: p_C(z) = 1,4·6z − 54(z − 5) (z > 5).
      Cortante nulo: 1,4·3·(5 + y)² = 27y² → √4,2·(5 + y) = √27·y → 2,04939(5 + y) = 5,19615y
      → y = 10,24695/3,14676 = 3,25635 m; z = 8,25635 m;
      Md(C) = 1,4·(5 + y)³ − 9·y³ = 1,4·562,813 − 9·34,5297 = 787,938 − 310,767 = 477,17 kN·m/m.
      (O mesmo que 1,4 × o Mmáx com passivo /1,4: o γf nas ações equivale a dividir o passivo por γf
      e majorar o resultado — por isso, com γf ≤ Fp, Md(B) ≤ Md(C) ≤ Md(A): 393,75 ≤ 477,17 ≤ 499,76.)
  O pé fixo é o da ficha com Fp = 1,5, mais longo que os pés de equilíbrio com F = 1 e F = 1,4, e o
  Mmáx fica acima da transição (regra de Das): o pé fixo não muda o Mmáx (D-90 hip. 4).
"""
import copy
import json
from pathlib import Path

import pytest

from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
from estructo.fundacoes.cortinas.motor.cortina import verificacao as V

ARQ = Path(__file__).parent / 'dados' / 't1_melhorias_cortina.json'
ESPEC = .02


def _t1(**crit):
    raw = json.loads(ARQ.read_text(encoding='utf-8'))
    p = copy.deepcopy(raw)
    p['segments'][0]['criteria']['cortina'].update(dict(dict(z_fenda_max='ate_zc'), **crit))
    return P.validate(p)


@pytest.fixture(scope='module')
def t1():
    return {op: V.calcular_base(_t1(origem_Mk_Vk=op), 0) for op in 'ABC'}


# ----------------------------------------------------------------------------- oráculo 1: T1
@pytest.mark.parametrize('op, Mk', [('A', 531.9), ('B', 468.9)])
def test_t1_mk_por_origem(t1, op, Mk):
    e = t1[op]['esforcos']
    assert e.origem == op
    assert e.Mk == pytest.approx(Mk, rel=ESPEC)
    assert e.Md == pytest.approx(1.4 * e.Mk, rel=1e-12)           # Md = γf·Mk em A e B
    assert e.gamma_f == pytest.approx(1.4)


def test_t1_md_da_especificacao(t1):
    # "745 contra 656 kN·m (−12 %)"
    assert t1['A']['esforcos'].Md == pytest.approx(745., rel=ESPEC)
    assert t1['B']['esforcos'].Md == pytest.approx(656., rel=ESPEC)


def test_t1_caso_que_governa_e_vk_da_mesma_origem(t1):
    a, b, c = (t1[k]['esforcos'] for k in 'ABC')
    assert a.caso_M == 'projeto' and a.caso_V in ('projeto', 'pleno')
    # item 8.40b (D-158): Mk e Vk do equilíbrio-limite com Fp = 1; na C, com as ações fatoradas
    assert b.caso_M == 'pleno' and b.caso_V == 'pleno'
    assert c.caso_M == 'fatorado_limite_completo' and c.caso_V == 'fatorado_limite_completo'
    assert c.Vd == pytest.approx(c.casos[[x.nome for x in c.casos].index(c.caso_V)].Vk,
                                 rel=1e-12)                                      # sem novo γf
    assert a.Vk == pytest.approx(max(a.caso('projeto').Vk, a.caso('pleno').Vk), rel=1e-12)


def test_t1_ficha_nao_muda_com_a_origem(t1):
    D = [t1[k]['ficha'].adotada.D_adotada for k in 'ABC']
    assert D[0] == pytest.approx(5.064, abs=1e-3)
    assert D[1] == D[0] and D[2] == D[0]


def test_t1_opcoes_calculadas_sempre_e_iguais(t1):
    """As três opções saem em todas as escolhas (memória informativa), com os mesmos números."""
    for k in 'ABC':
        o = t1[k]['esforcos'].opcoes
        for op in 'ABC':
            assert o[op]['Md'] == pytest.approx(t1[op]['esforcos'].Md, rel=1e-12)
    o = t1['A']['esforcos'].opcoes
    # propriedade (γf = 1,4 <= Fp = 1,5): Md(B) <= Md(C) <= Md(A)
    assert o['B']['Md'] < o['C']['Md'] < o['A']['Md']
    # C: γf não é reaplicado; Mk mostrado = Md/γf
    assert o['C']['Mk'] == pytest.approx(o['C']['Md'] / 1.4, rel=1e-12)
    assert not any(o[op]['fallback'] for op in 'ABC')


def test_t1_servico_nao_muda_com_a_origem(t1):
    """ELS fica para o 8.36 (P6): o M de serviço continua pela opção A."""
    from estructo.fundacoes.cortinas.motor.cortina import fissuracao_circular as FC
    ms = [FC._servico(t1[k]['esforcos_servico'], t1[k]['psi1'], t1[k]['q'])['M_ser'] for k in 'ABC']
    assert ms[1] == pytest.approx(ms[0], rel=1e-12) and ms[2] == pytest.approx(ms[0], rel=1e-12)


def test_t1_arquivo_salvo_sem_a_chave_recebe_o_padrao_B():
    """Item 8.35a (decisão do engenheiro, 2026-10-28: os projetos anteriores eram testes; D-151, revê a
    migração da D-146): o arquivo sem `origem_Mk_Vk` recebe o padrão ATUAL 'B', sem aviso. Com
    z_fenda_max 'ate_zc' fixado (as "hipóteses atuais" do oráculo 1): Mk = 468,9 kN·m (oráculo B)."""
    raw = json.loads(ARQ.read_text(encoding='utf-8'))
    assert 'origem_Mk_Vk' not in raw['segments'][0]['criteria']['cortina']
    p = P.validate(copy.deepcopy(raw))
    assert p['segments'][0]['criteria']['cortina']['origem_Mk_Vk'] == 'B'
    q = copy.deepcopy(raw)
    q['segments'][0]['criteria']['cortina']['z_fenda_max'] = 'ate_zc'
    assert V.calcular_base(P.validate(q), 0)['esforcos'].Mk == pytest.approx(468.9, rel=ESPEC)
    # valor gravado continua valendo: 'A' explícito → 531,9 (oráculo A)
    assert V.calcular_base(_t1(origem_Mk_Vk='A'), 0)['esforcos'].Mk == pytest.approx(531.9, rel=ESPEC)


def test_padrao_novo_e_restaurar_sao_B():
    assert P.new_criteria_cortina()['origem_Mk_Vk'] == 'B'
    p = P.validate(P.example())
    assert all(s['criteria']['cortina']['origem_Mk_Vk'] == 'B' for s in p['segments'])
    from estructo.fundacoes.cortinas.motor.cortina import entradas as EN
    seg = copy.deepcopy(p['segments'][1])
    seg['criteria']['cortina']['origem_Mk_Vk'] = 'A'
    EN.restaurar_criterios(seg)
    assert seg['criteria']['cortina']['origem_Mk_Vk'] == 'B'


def test_validacao_da_origem():
    p = P.example()
    p['segments'][1]['criteria']['cortina']['origem_Mk_Vk'] = 'D'
    with pytest.raises(ValueError, match='origem_Mk_Vk'):
        P.validate(p)


# ----------------------------------------------------------------------------- oráculo 2: à mão
AREIA = dict(thickness=5., gamma=18., gamma_sat=None, phi=30., c=0.)


@pytest.fixture(scope='module')
def pequeno():
    pc = PR.pressoes(5., [AREIA], z_max=40.)
    f = FI.ficha_completa(pc, seguranca='Fp', Fp=1.5)
    return pc, f, {op: ES.esforcos(f, gamma_f=1.4, pc=pc, origem=op) for op in 'ABC'}


@pytest.mark.parametrize('op, Md, z', [('B', 393.75, 7.5), ('A', 499.76, 8.44949),
                                       ('C', 477.17, 8.25635)])
def test_areia_md_a_mao(pequeno, op, Md, z):
    e = pequeno[2][op]
    assert e.Md == pytest.approx(Md, rel=1e-3)
    assert e.z_Mmax == pytest.approx(z, abs=2e-3)


def test_areia_c_entre_b_e_a_e_sem_dupla_majoracao(pequeno):
    a, b, c = (pequeno[2][k] for k in 'ABC')
    assert b.Md < c.Md < a.Md
    assert c.Md == pytest.approx(c.caso('fatorado_pe_fixo').Mk, rel=1e-12)
    assert c.Mk == pytest.approx(c.Md / 1.4, rel=1e-12)
    # equivalência: ações × γf = passivo /γf, majorado por γf (Das, a fórmula fechada do cabeçalho)
    y = 5 * (1 / 3) ** .5 / ((3 / 1.4) ** .5 - (1 / 3) ** .5)
    assert c.Md == pytest.approx(1.4 * ((5 + y) ** 3 - 3 * (3 / 1.4) * y ** 3), rel=1e-6)


def test_areia_pressoes_fatoradas(pequeno):
    pc = pequeno[0]
    pf = ES.fatorar_acoes(pc, 1.4)
    for z in (2., 5., 9.):
        assert pf.ativo.valor(z) == pytest.approx(1.4 * pc.ativo.valor(z), rel=1e-12)
        assert pf.passivo.valor(z) == pytest.approx(pc.passivo.valor(z), rel=1e-12)   # sem fator
    assert pf.passivo_contido.valor(9.) == pytest.approx(pc.passivo_contido.valor(9.), rel=1e-12)
    assert pf.ativo_escavado.valor(9.) == pytest.approx(1.4 * pc.ativo_escavado.valor(9.), rel=1e-12)


def test_areia_ficha_igual_e_equilibrio_dos_casos(pequeno):
    pc, f, es = pequeno
    for op in 'ABC':
        x = es[op].caso({'A': 'projeto', 'B': 'pleno_pe_fixo', 'C': 'fatorado_pe_fixo'}[op])
        assert abs(x.V_pe) < 1e-6 and abs(x.M_pe) < 1e-5            # ΣH = ΣM = 0
        assert x.z_pe == pytest.approx(f.z_pe, rel=1e-12)            # mesmo pé (a ficha não muda)


def test_sem_pe_fixo_admissivel_b_e_c_caem_na_A():
    """Ficha imposta mais curta que o equilíbrio com Fp = 1: sem pé fixo → opção A (D-146)."""
    pc = PR.pressoes(5., [AREIA], z_max=40.)
    f = FI.ficha_completa(pc, seguranca='Fp', Fp=1.5, ficha_imposta=3.0)
    a = ES.esforcos(f, gamma_f=1.4, pc=pc, origem='A')
    for op in 'BC':
        e = ES.esforcos(f, gamma_f=1.4, pc=pc, origem=op)
        assert e.opcoes[op]['fallback']
        assert e.Md == pytest.approx(a.Md, rel=1e-12) and e.Vd == pytest.approx(a.Vd, rel=1e-12)
        assert any('pela opção A (conservador' in h for h in e.hipoteses)


def test_sem_pressoes_b_cai_na_A():
    pc = PR.pressoes(5., [AREIA], z_max=40.)
    f = FI.ficha_completa(pc, seguranca='Fp', Fp=1.5)
    e = ES.esforcos(f, gamma_f=1.4, origem='B')
    assert e.opcoes['B']['fallback'] and e.caso_M == 'projeto'


# ----------------------------------------------------------------------------- memória
def test_memoria_registra_a_adotada_e_as_outras_informativas():
    from estructo.fundacoes.cortinas.motor import memoria_cortina as MC
    from estructo.fundacoes.cortinas.motor.cortina import verificacao as VE
    p = _t1(origem_Mk_Vk='B')
    r = VE.analisar_cortina(p, 0)
    blocos = MC._esforcos(r)
    tx = json.dumps(blocos, ensure_ascii=False)
    assert 'Hipótese adotada (origem de Mk/Vk)' in tx and 'B — passivo pleno (Fp = 1)' in tx
    assert 'Informativo: Md pela opção A' in tx and 'Informativo: Md pela opção C' in tx
    assert 'Informativo: Md pela opção B' not in tx
    assert '744,6' in tx and '726,3' in tx                      # Md de A e C, informativos
    # item 8.40b (D-158): a linha da B diz que Mk e Vk vêm do equilíbrio-limite
    assert 'Mk, Vk = máximos do equilíbrio-limite com Fp = 1' in tx
    assert 'B — passivo pleno (Fp = 1), equilíbrio-limite' in tx
    # linhas da opção C na tabela de casos: valores de cálculo, marcados
    assert 'ações × γf e passivo pleno com o pé adotado fixo (EC7 DA1-C1) (de cálculo)' in tx
    assert 'passivo pleno (Fp = 1) com o pé adotado fixo (de cálculo)' not in tx


# ----------------------------------------------------------------------------- decisão 01:20Z (Vk)
# Decisão do engenheiro (2026-10-28 01:20Z, D-146 dúvida 2), revista no item 8.40b (D-158): com B, Mk e Vk do
# equilíbrio-limite com Fp = 1 (oráculo 468,9 inalterado). C: o mesmo com as ações × γf.
def _limite_fp1(e):
    """Casos de equilíbrio-limite com Fp = 1 (b1) da opção A."""
    return [c for c in e.casos if c.nome not in ES.INFORMATIVOS and abs(c.Fp - 1.) < 1e-12]


def test_t1_b_vk_envoltoria_com_o_limite_fp1(t1):
    b = t1['B']['esforcos']
    assert b.Mk == pytest.approx(468.9, rel=ESPEC) and b.caso_M == 'pleno'
    lim = _limite_fp1(b)
    assert lim and b.Vk == pytest.approx(max(c.Vk for c in lim), rel=1e-12)
    assert b.Vk >= b.caso('pleno_pe_fixo').Vk - 1e-9
    # T1: o limite com Fp = 1 governa o cortante (365,45 kN, o "pleno" da opção A)
    assert b.caso_V == 'pleno' and b.Vk == pytest.approx(365.45, abs=.05)
    assert b.Vd == pytest.approx(1.4 * b.Vk, rel=1e-12)


def test_t1_c_vd_envoltoria_fatorada(t1):
    c = t1['C']['esforcos']
    assert c.caso_M == 'fatorado_limite_completo'
    vs = [x.Vk for x in c.casos if x.nome.startswith('fatorado_limite')]
    assert vs and c.Vd == pytest.approx(max(vs), rel=1e-12)
    assert c.Vd >= c.caso('fatorado_pe_fixo').Vk - 1e-9


def test_t2_exemplo_b_vk_envoltoria():
    from estructo.fundacoes.cortinas.motor import secao as S
    p = P.example()
    s = p['segments'][1]
    S.trocar_tipologia(s, 'CORTINA', comprimento=P.comprimento_trecho(p, 1))
    p = P.validate(p)
    b = V.calcular_base(p, 1)['esforcos']
    assert b.origem == 'B' and b.caso_M == 'pleno'
    lim = _limite_fp1(b)
    assert lim and b.Vk >= max(c.Vk for c in lim) - 1e-9 and b.Vk >= b.caso('pleno_pe_fixo').Vk - 1e-9


def test_areia_b_vk_envoltoria_e_mk_a_mao(pequeno):
    b = pequeno[2]['B']
    assert b.Md == pytest.approx(393.75, rel=1e-3)                     # Mk do equilíbrio-limite (à mão)
    assert b.Vk == pytest.approx(max(b.caso('pleno_pe_fixo').Vk, b.caso('pleno').Vk), rel=1e-12)
    # equilíbrio-limite com Fp = 1 (Das): R = cortante na base do triângulo; o pleno é o limite
    assert b.Vk >= b.caso('pleno').Vk - 1e-9
    c = pequeno[2]['C']
    assert c.Vd >= c.caso('fatorado_pe_fixo').Vk - 1e-9
    # equivalência do cabeçalho também no limite: limite fatorado = 1,4 × limite com passivo /1,4
    eq14 = FI.equilibrio(pequeno[0], 1.4)
    lim14 = ES.caso_equilibrio('x', eq14)
    assert c.caso('fatorado_limite_completo').Vk == pytest.approx(1.4 * lim14.Vk, rel=1e-6)

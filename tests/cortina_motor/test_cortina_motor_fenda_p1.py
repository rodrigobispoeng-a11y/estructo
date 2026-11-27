"""Item 8.32 — P1 da especificação `docs/MELHORIAS_CORTINAS.md`: fendas de tração com água
(`z_fenda_max`), pressão mínima de fluido equivalente (MEFP, modo 'se_coesivo'), envoltória ponto a
ponto do lado contido e trava de coerência (D-144).

ORÁCULO INDEPENDENTE 1 — tabela "Caso T1 — dados comuns" da especificação (verificação à mão do
engenheiro, Eng. Rodrigo de Almeida Bispo, 27/10/2026), tolerância ±2 % em ficha e Mk:

    | Caso | Hipótese no lado contido                         | D Fp1,5 | D Fp1,0 | Mk Fp1,5 | Mk Fp1,0 |
    | T1-A | fenda d'água até z_c = 9,53 m                    | 5,06    | 4,00    | 532      | 469      |
    | T1-B | fenda d'água até o fundo de CÁLCULO (6,70 m)     | 4,34    | 3,58    | 472      | 440      |
    | T1-C | sem água na fenda + fluido mínimo 5 kPa/m        | 3,40    | 2,77    | 220      | 206      |
    | T1-D | sem água na fenda, sem mínimo                    | sem empuxo líquido | ≈ 0 | ≈ 0  |
    | T1-E | c' = 0 no ativo, sem água na fenda               | 3,54    | 2,87    | 244      | 228      |
    Trava: em T1-A, Mk(A) > Mk(E) → aviso.

Entrada: o projeto do engenheiro `tests/dados/t1_melhorias_cortina.json` (H 6,20; ΔH 0,50; γ 21;
φ' 38°; c' 50; q 5; coesão no ativo; MEFP gravada False), mudando SÓ os critérios de cada caso.

Leitura da linha T1-B (D-144): o texto do P1.1 diz "min(z_c, H) (fundo de projeto)", mas a linha
T1-B diz "fundo de cálculo (6,70 m)" = H + ΔH = 6,20 + 0,50. Conferido antes de codificar, com a
água da fenda cortada em cada profundidade e o resto igual: até 6,70 m → 4,351 / 3,592 m e
472,2 / 440,3 kN·m (todos < 0,4 % do oráculo); até 6,20 m → 4,164 / 3,454 m e 438,8 / 414,2 kN·m
(−4,1 % / −3,5 % e −7,0 % / −5,9 %: fora de ±2 %). Logo 'ate_H' = min(z_c, H + ΔH). A linha T1-B
NÃO tem o fluido mínimo (com ele abaixo de 6,70 m: 4,687 m e 496,8 kN·m, +8 % / +5 %) — o teste
grava `mefp` False como no arquivo do engenheiro.

T1-D (sem empuxo líquido): o que o app faz — a ficha fica "Não verificado" com a mensagem "o
equilíbrio não pede ficha. Ficha mínima construtiva a definir pelo engenheiro"; os esforços não são
calculados (Mk None = "≈ 0" da tabela, sem número inventado); a trava não avisa (não há Mk).

ORÁCULO INDEPENDENTE 2 — cálculo manual da envoltória por metro (lado contido), T1:
    Ka = tg²(45° − 19°) = tg² 26° = 0,48773² = 0,237883; √Ka = 0,48773;
    σa,ef(z) = Ka·(q + γ·z) − 2c'·√Ka = 0,237883·(5 + 21·z) − 2·50·0,48773
             = 1,18942 + 4,99555·z − 48,7733  → zero em z_c = 47,5839/4,99555 = 9,5253 m;
    u_fenda(z) = γw·z = 10·z até z_lim (z ≤ z_c), 0 abaixo; k_min = 5 kPa/m (CIRIA C580);
    σa(z) = máx[ máx(σa,ef; 0) + u_fenda ; k_min·z ]  (P1.4).
  'ate_H' (z_lim = 6,70), MEFP ligada:
    z = 3,00: máx(0 + 30; 15) = 30 kPa (água governa); z = 6,70⁻: máx(67; 33,5) = 67 kPa;
    z = 6,70⁺: máx(0 + 0; 33,5) = 33,5 kPa (k_min governa); z = 8,00: máx(0; 40) = 40 kPa;
    z = 10,0: σa,ef = 1,18942 + 49,9555 − 48,7733 = 2,3716 → máx(2,37; 50) = 50 kPa.
  'sem_agua', MEFP ligada: z = 3,00 → 15 kPa; z = 6,00 → 30 kPa.
  'ate_zc' sem MEFP (o T1-A): z = 9,00 → u = 90 kPa (σa,ef = 0).
  'valor' 4,00 m sem MEFP: z = 3,00 → 30 kPa; z = 4,00⁻ → 40; z = 5,00 → 0.
"""
import copy
import json
import math
from pathlib import Path

import pytest

from estructo.fundacoes.cortinas.motor import memoria as M
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
from estructo.fundacoes.cortinas.motor.cortina import verificacao as V

ARQ = Path(__file__).parent / 'dados' / 't1_melhorias_cortina.json'
TOL = .02

AVISO = "hipótese de fenda governa acima do caso sem coesão — rever z_fenda_max"

# critérios de cada caso (o resto = arquivo do engenheiro)
CASOS = {
    'A': dict(z_fenda_max='ate_zc', mefp=False),
    'B': dict(z_fenda_max='ate_H', mefp=False),
    'C': dict(z_fenda_max='sem_agua', mefp=True),
    'D': dict(z_fenda_max='sem_agua', mefp=False),
    'E': dict(z_fenda_max='sem_agua', mefp=False, coesao_ativo=False),
}
ORACULO = {           # (D Fp 1,5; D Fp 1,0; Mk Fp 1,5; Mk Fp 1,0)
    'A': (5.06, 4.00, 532., 469.),
    'B': (4.34, 3.58, 472., 440.),
    'C': (3.40, 2.77, 220., 206.),
    'E': (3.54, 2.87, 244., 228.),
}


# origem de Mk/Vk fixada em 'A' (a dos valores da tabela T1, até o 8.33): desde o 8.35a (D-151) o
# arquivo do engenheiro, sem a chave, abre com o padrão atual 'B'; o oráculo não muda
ORIGEM_DO_ORACULO = dict(origem_Mk_Vk='A')


def _raw(**crit):
    p = copy.deepcopy(json.loads(ARQ.read_text(encoding='utf-8')))
    p['segments'][0]['criteria']['cortina'].update(dict(ORIGEM_DO_ORACULO, **crit))
    return p


def _projeto(**crit):
    return P.validate(_raw(**crit))


@pytest.fixture(scope='module')
def bases():
    out = {}
    for k, crit in CASOS.items():
        for Fp in (1.5, 1.0):
            out[k, Fp] = V.calcular_base(_projeto(Fp=Fp, **crit), 0)
    return out


# ----------------------------------------------------------------------------- critério
def test_padroes_novos_e_validacao():
    cc = P.new_criteria_cortina()
    assert cc['z_fenda_max'] == 'ate_H' and cc['z_fenda_max_valor'] is None
    assert cc['mefp'] == 'se_coesivo' and cc['mefp_gamma'] == 5.0   # literal: camadas com c' > 0
    for v in P.Z_FENDA_MAX:
        crit = dict(z_fenda_max=v)
        if v == 'valor':
            crit['z_fenda_max_valor'] = 4.
        _projeto(**crit)
    for mefp in (True, False, 'se_coesivo'):
        _projeto(mefp=mefp)
    for ruim in (dict(z_fenda_max='x'), dict(z_fenda_max='valor'),
                 dict(z_fenda_max='valor', z_fenda_max_valor=0.),
                 dict(z_fenda_max='valor', z_fenda_max_valor=-1.), dict(mefp='sim'), dict(mefp=1)):
        with pytest.raises(ValueError):
            _projeto(**ruim)


def test_arquivo_antigo_recebe_o_padrao_atual_ate_H():
    """Item 8.35a (decisão do engenheiro, 2026-10-28: "os projetos anteriores foram apenas testes";
    D-151, revê a migração da D-144): o arquivo do engenheiro tem o bloco criteria['cortina'] gravado
    antes do 8.32, sem `z_fenda_max` → recebe o padrão ATUAL 'ate_H', sem aviso; o `mefp` False gravado
    continua valendo. Com a origem 'A' fixada, abre como o T1-B (oráculo 4,34 m / 472 kN·m, ±2 %)."""
    raw = json.loads(ARQ.read_text(encoding='utf-8'))
    assert 'z_fenda_max' not in raw['segments'][0]['criteria']['cortina']
    p = P.validate(copy.deepcopy(raw))
    cc = p['segments'][0]['criteria']['cortina']
    assert cc['z_fenda_max'] == 'ate_H' and cc['mefp'] is False
    assert P.validate(p)['segments'][0]['criteria']['cortina']['z_fenda_max'] == 'ate_H'
    raw['segments'][0]['criteria']['cortina'].update(ORIGEM_DO_ORACULO)
    b = V.calcular_base(P.validate(raw), 0)
    D15, _, M15, _ = ORACULO['B']
    assert b['ficha'].adotada.D_adotada == pytest.approx(D15, rel=TOL)
    assert b['esforcos'].Mk == pytest.approx(M15, rel=TOL)
    # sem aviso de migração na verificação nem na memória
    import estructo.fundacoes.cortinas.motor.memoria_cortina  # noqa: F401
    tx = ' '.join(M.textos(M.memoria_trecho(p, 0))) + ' '.join(
        V.verificar_cortina(None, None, base=V.calcular_base(p, 0))['avisos'])
    assert 'migra' not in tx.lower() and 'arquivo antigo' not in tx.lower()


def test_valor_gravado_ate_zc_continua_valendo():
    """Valor gravado explicitamente pelo usuário não muda (D-151): 'ate_zc' + origem 'A' → T1-A
    (ficha 5,064 m e Mk 531,9 kN·m, valores do app no 8.31; oráculo 5,06 / 532)."""
    p = _projeto(z_fenda_max='ate_zc')
    assert p['segments'][0]['criteria']['cortina']['z_fenda_max'] == 'ate_zc'
    b = V.calcular_base(p, 0)
    assert b['ficha'].adotada.D_adotada == pytest.approx(5.064, abs=1e-3)
    assert b['esforcos'].Mk == pytest.approx(531.9, abs=.1)
    assert b['ficha'].adotada.D_adotada == pytest.approx(5.06, rel=TOL)


def test_bloco_novo_recebe_o_padrao_ate_H():
    """Bloco criado agora (trecho novo, `new_criteria_cortina`, "Restaurar padrões") → 'ate_H'."""
    from estructo.fundacoes.cortinas.motor.cortina import entradas as EN
    p = P.example()
    p['segments'][1]['typology'] = 'CORTINA'
    p = P.validate(p)
    assert all(s['criteria']['cortina']['z_fenda_max'] == 'ate_H' for s in p['segments'])
    assert P.new_criteria()['cortina']['z_fenda_max'] == 'ate_H'
    seg = _projeto(z_fenda_max='ate_zc')['segments'][0]       # valor gravado
    assert seg['criteria']['cortina']['z_fenda_max'] == 'ate_zc'
    EN.restaurar_criterios(seg)
    assert seg['criteria']['cortina']['z_fenda_max'] == 'ate_H'
    assert seg['criteria']['cortina']['mefp'] == 'se_coesivo'


def test_limite_da_fenda_por_opcao():
    """z_lim da água de fenda: 'ate_zc' sem limite; 'ate_H' = fundo de CÁLCULO H + ΔH = 6,70 m
    (leitura da linha T1-B, D-144); 'valor' = o informado; 'sem_agua' = 0."""
    seg = _projeto()['segments'][0]
    cc = seg['criteria']['cortina']
    f = lambda **k: PR.limite_fenda(dict(cc, **k), 6.2, .5)
    assert f(z_fenda_max='ate_zc') is None
    assert f(z_fenda_max='ate_H') == pytest.approx(6.70, abs=1e-12)
    assert f(z_fenda_max='valor', z_fenda_max_valor=4.) == pytest.approx(4.)
    assert f(z_fenda_max='sem_agua') == 0.


# ----------------------------------------------------------------------------- envoltória (manual)
def _pc(**crit):
    return PR.pressoes_trecho(_projeto(**crit)['segments'][0], z_max=12.)


def _tot(pc, z, lado='abaixo'):
    return pc.empurra().valor(z, lado)


def test_envoltoria_ate_H_com_mefp():
    pc = _pc(z_fenda_max='ate_H', mefp=True)
    assert pc.z_c == pytest.approx(9.5253, abs=1e-3)
    assert pc.z_fenda_lim == pytest.approx(6.70)
    assert _tot(pc, 3.) == pytest.approx(30., abs=1e-6)
    assert _tot(pc, 6.7, 'acima') == pytest.approx(67., abs=1e-6)
    assert _tot(pc, 6.7, 'abaixo') == pytest.approx(33.5, abs=1e-6)
    assert _tot(pc, 8.) == pytest.approx(40., abs=1e-6)
    assert _tot(pc, 10.) == pytest.approx(50., abs=1e-6)
    # o termo que governa por faixa (memória): água até 6,70; k_min·z de 6,70 em diante
    gov = [(round(a, 2), round(b, 2), t) for a, b, t in pc.governa if a < 12.]
    assert gov[0][2] == 'agua_fenda' and gov[0][:2] == (0., 6.7)
    assert gov[1][2] == 'k_min' and gov[1][0] == 6.7


def test_envoltoria_sem_agua_com_mefp_e_ate_zc_sem_mefp():
    pc = _pc(z_fenda_max='sem_agua', mefp=True)
    assert _tot(pc, 3.) == pytest.approx(15., abs=1e-6)
    assert _tot(pc, 6.) == pytest.approx(30., abs=1e-6)
    assert all(t == 'k_min' for a, b, t in pc.governa if b <= 9.5)
    pa = _pc(z_fenda_max='ate_zc', mefp=False)
    assert _tot(pa, 9.) == pytest.approx(90., abs=1e-6)
    pv = _pc(z_fenda_max='valor', z_fenda_max_valor=4., mefp=False)
    assert _tot(pv, 3.) == pytest.approx(30., abs=1e-6)
    assert _tot(pv, 4., 'acima') == pytest.approx(40., abs=1e-6)
    assert _tot(pv, 5.) == pytest.approx(0., abs=1e-9)


def test_mefp_se_coesivo_literal_em_toda_camada_com_coesao():
    """'se_coesivo' (padrão novo; D-143 q.3 lido LITERALMENTE, "ligada só com c' > 0"; D-144, revisão
    do 8.32): MEFP nas camadas com c' > 0, com OU sem c' no ativo — mesmo efeito de True.
    Oráculo manual, c' desprezado no ativo, solo φ' 38°, γ 18, c' 10, q 0, sem água:
      Ka·γ = 0,237883·18 = 4,28189 kPa/m < k_min = 5 kPa/m → σa = 5·z;
      z = 4: máx(17,128; 20) = 20 kPa; z = 6: 30; z = 8: 40 (sem MEFP: 17,128 / 25,691 / 34,255).
    T1 (γ 21): Ka·(5 + 21z) = 1,18942 + 4,99555·z > 5·z até z = 297 m → o solo governa (z = 4:
    21,171 kPa) mesmo com a MEFP ligada."""
    cam = [dict(thickness=None, gamma=18., gamma_sat=None, phi=38., c=10.)]
    kw = dict(H=4., camadas=cam, q=0., coesao_ativo=False, z_max=12.)
    lig = PR.pressoes(mefp='se_coesivo', **kw)
    des = PR.pressoes(mefp=False, **kw)
    tru = PR.pressoes(mefp=True, **kw)
    for z, v in ((4., 20.), (6., 30.), (8., 40.)):
        assert lig.empurra().valor(z) == pytest.approx(v, abs=1e-6)
        assert tru.empurra().valor(z) == pytest.approx(v, abs=1e-6)
        assert des.empurra().valor(z) == pytest.approx(4.281894 * z, abs=1e-3)
    assert lig.mefp_ativa and not des.mefp_ativa
    # sem camada coesiva, 'se_coesivo' não atua
    areia = PR.pressoes(H=4., camadas=[dict(cam[0], c=0.)], q=0., mefp='se_coesivo', z_max=12.)
    assert not areia.mefp_ativa
    # T1 com c' desprezado no ativo: MEFP ativa, mas o solo governa
    t1 = _pc(z_fenda_max='sem_agua', mefp='se_coesivo', coesao_ativo=False)
    assert t1.mefp_ativa and _tot(t1, 4.) == pytest.approx(1.18942 + 4.99555 * 4, abs=1e-3)


def test_padroes_novos_combinados_no_t1():
    """Registro (não oráculo: combinação que não é linha da tabela T1): 'ate_H' + 'se_coesivo', c' no
    ativo → água até 6,70 m e 5·z abaixo; ficha 4,70 / 3,78 m e Mk 497 / 453 kN·m, com o aviso da
    trava (referência c' = 0 no ativo: 244 / 228)."""
    for Fp, D, Mk in ((1.5, 4.697, 496.8), (1.0, 3.783, 452.7)):
        b = V.calcular_base(_projeto(Fp=Fp, z_fenda_max='ate_H', mefp='se_coesivo'), 0)
        assert b['ficha'].adotada.D_adotada == pytest.approx(D, abs=2e-3)
        assert b['esforcos'].Mk == pytest.approx(Mk, abs=.2)
        assert b['trava_fenda']['aviso'] is True


def test_mefp_com_fenda_e_envoltoria_nao_soma():
    """N1 da revisão (D-144; P1.4): arquivo antigo com `mefp` True e c' no ativo, fenda até z_c. Antes
    do 8.32 a MEFP era somada à água da fenda (ficha 6,507 m, Mk 960,1 kN·m — registro do app no 8.31
    com esses critérios); agora é envoltória: σa + u = máx(10·z; 5·z) = 10·z na fenda, isto é, o
    mesmo diagrama do T1-A (sem MEFP) até z_c → ficha 5,06 m e Mk 532 (oráculo T1-A, ±2 %)."""
    import estructo.fundacoes.cortinas.motor.memoria_cortina  # noqa: F401
    p = _projeto(z_fenda_max='ate_zc', mefp=True)
    b = V.calcular_base(p, 0)
    assert b['ficha'].adotada.D_adotada == pytest.approx(5.06, rel=TOL)
    assert b['esforcos'].Mk == pytest.approx(532., rel=TOL)
    assert b['ficha'].adotada.D_adotada < 6.507 and b['esforcos'].Mk < 960.1
    tx = ' '.join(M.textos(M.memoria_trecho(p, 0)))
    assert 'a pressão mínima é envoltória da água de fenda, não soma — ver CHANGELOG' in tx
    tx = ' '.join(M.textos(M.memoria_trecho(_projeto(z_fenda_max='sem_agua', mefp=True), 0)))
    assert 'não soma' not in tx


# ----------------------------------------------------------------------------- T1-A..E
@pytest.mark.parametrize('caso', ['A', 'B', 'C', 'E'])
def test_t1_ficha_e_momento(bases, caso):
    D15, D10, M15, M10 = ORACULO[caso]
    for Fp, D, Mk in ((1.5, D15, M15), (1.0, D10, M10)):
        b = bases[caso, Fp]
        assert b['ficha'].adotada.D_adotada == pytest.approx(D, rel=TOL), (caso, Fp)
        assert b['esforcos'].Mk == pytest.approx(Mk, rel=TOL), (caso, Fp)


def test_t1d_sem_empuxo_liquido(bases):
    for Fp in (1.5, 1.0):
        b = bases['D', Fp]
        fi = b['ficha']
        assert fi.estado == 'Não verificado'
        assert fi.D_adotada is None
        assert 'não pede ficha' in fi.mensagem and 'Ficha mínima construtiva' in fi.mensagem
        assert b['esforcos'].Mk is None
        assert not (b['trava_fenda'] or {}).get('aviso')
        # N2 da revisão: aviso explícito, sem reprovar
        g = V.verificar_cortina(None, None, base=b)
        assert V.AVISO_SEM_EMPUXO in g['avisos']
        assert V.AVISO_SEM_EMPUXO.startswith('sem empuxo líquido: o equilíbrio não pede ficha')
        assert 'CIRIA C580, 5 kPa/m' in V.AVISO_SEM_EMPUXO
    # nos casos com empuxo o aviso não aparece
    assert V.AVISO_SEM_EMPUXO not in V.verificar_cortina(None, None, base=bases['C', 1.5])['avisos']


# ----------------------------------------------------------------------------- trava
def test_trava_avisa_em_A_e_nao_em_C(bases):
    tA = bases['A', 1.5]['trava_fenda']
    assert tA['aviso'] is True
    assert tA['Mk'] == pytest.approx(532., rel=TOL) and tA['Mk_ref'] == pytest.approx(244., rel=TOL)
    assert tA['D_ref'] == pytest.approx(3.54, rel=TOL)
    tC = bases['C', 1.5]['trava_fenda']
    assert tC['aviso'] is False and tC['Mk_ref'] == pytest.approx(244., rel=TOL)
    # sem c' no ativo a trava não se aplica
    assert bases['E', 1.5]['trava_fenda'] is None
    gA = V.verificar_cortina(None, None, base=bases['A', 1.5])
    gC = V.verificar_cortina(None, None, base=bases['C', 1.5])
    assert any(AVISO in a for a in gA['avisos'])
    assert not any(AVISO in a for a in gC['avisos'])
    # o aviso não reprova (D-106): o estado geotécnico não muda por ele
    assert all(AVISO not in (k.get('detalhe') or '') for k in gA['checks'])


# ----------------------------------------------------------------------------- memória
def _texto_secao(t, titulo):
    sec = next(x for x in t['secoes'] if x['titulo'] == titulo)
    return '\n'.join(M.textos({'secoes': [sec]}))


def test_memoria_mostra_zc_limite_termo_e_comparativo():
    import estructo.fundacoes.cortinas.motor.memoria_cortina  # noqa: F401 — registra a memória da cortina
    p = _projeto(z_fenda_max='ate_H', mefp=True)
    t = M.memoria_trecho(p, 0)
    tx = _texto_secao(t, 'Pressões de terra e água')
    assert 'z_c = 9,53 m' in tx
    assert 'Hipótese adotada' in tx
    assert 'z_fenda_max = 6,70 m' in tx and 'fundo de cálculo' in tx
    assert 'k_min·z' in tx and "água na fenda" in tx
    assert "c' = 0 no ativo, sem água na fenda" in tx
    # quadro comparativo: ficha e Mk da hipótese adotada e do caso c' = 0 sem fenda (3,54 m; 244)
    tab = next(b for s in t['secoes'] if s['titulo'] == 'Pressões de terra e água'
               for b in s['blocos'] if b['tipo'] == 'tabela' and b['colunas'][0] == 'Caso')
    assert len(tab['linhas']) == 2
    assert tab['linhas'][0][0].startswith('(a) Hipótese adotada')
    assert tab['linhas'][1][0].startswith("(b) c' = 0")
    tc = _texto_secao(t, 'Critérios adotados')
    assert 'Fendas de tração com água' in tc and 'fundo de cálculo' in tc
    # a fenda limitada (padrão novo, menos água que até z_c) nunca se diz conservadora (D-144)
    fen = [x for x in t['hipoteses_obra'] if 'até o fundo de cálculo' in x]
    assert fen and all(x.startswith(M.PREFIXO_NEUTRA) for x in fen), fen
    assert not any(x.count('Hipótese adotada') > 1 for x in t['hipoteses_obra'])


def test_memoria_aviso_da_trava_no_caso_A():
    import estructo.fundacoes.cortinas.motor.memoria_cortina  # noqa: F401
    t = M.memoria_trecho(_projeto(z_fenda_max='ate_zc', mefp=False), 0)
    assert AVISO in '\n'.join(M.textos(t))
    t = M.memoria_trecho(_projeto(z_fenda_max='sem_agua', mefp=True), 0)
    assert AVISO not in '\n'.join(M.textos(t))

"""Item 8.35a — arquivos antigos abrem com os padrões ATUAIS (D-151).

Decisão do engenheiro (Rodrigo, 2026-10-28 02:39Z, confirmada com "sim"): "os projetos anteriores
foram apenas testes". Regra: arquivo antigo não tem compatibilidade de comportamento; critério
ausente recebe o padrão atual (`new_criteria_cortina`, via `_merge`), sem aviso de migração; valor
gravado explicitamente pelo usuário continua valendo. Revê as migrações da D-144 (`z_fenda_max`
ausente → 'ate_zc') e da D-146 (`origem_Mk_Vk` ausente → 'A').

Entrada: o projeto do engenheiro `tests/dados/t1_melhorias_cortina.json`, aberto COMO ESTÁ (bloco
criteria['cortina'] gravado no 8.29, sem `z_fenda_max`, `origem_Mk_Vk`, `mola_coesivo`,
`deslocamento_nao_governa`; `mefp` False e Fp 1,5 gravados).

ORÁCULOS INDEPENDENTES (especificação `docs/MELHORIAS_CORTINAS.md`, verificação à mão do engenheiro,
27/10/2026; tolerância ±2 % em ficha e M, "ordem de grandeza" no deslocamento):
  - padrões atuais → 'ate_H' (fenda d'água até o fundo de cálculo H + ΔH = 6,20 + 0,50 = 6,70 m), sem
    MEFP (gravada False) = linha T1-B da tabela "Caso T1 — dados comuns":
        ficha com Fp 1,5 = 4,34 m;  Mk com Fp 1,0 = 440 kN·m/estaca.
  - origem 'B' (P4, D-146): Mk do passivo PLENO (Fp = 1) com a ficha adotada e o pé fixo; o Mmáx fica
    acima do ponto de rotação, onde o pé fixo não altera o diagrama (regra de Das, 7ª ed., cap. 9;
    D-90 hip. 4) → Mk(B) = Mmáx do equilíbrio com F = 1 = coluna "Mk Fp1,0" da linha T1-B = 440.
    Md = γf·Mk = 1,4·440 = 616 kN·m.
  - deslocamento (P5, "Aceitação"): T1 sem kh informado, mola por φ' 38° → "na ordem de 200 a 250 mm,
    status 'Não atende (ELS)'" (hipótese A); tolerância de ordem de grandeza: 100 a 500 mm. Limite
    3·H/200 = 3·31 = 93 mm < δ → Não atende (ELS — deslocamento).
  - Vk: sem oráculo na especificação para T1-B com origem B — só registro do app.

Registro do app (8.35a): ficha 4,351 m, Mk 440,3, Md 616,4, Vk 361,7 kN (Vd 506,4), δ 301,4 mm,
estado geotécnico "Não atende" (só pelo deslocamento; a ficha atende).
"""
import copy
import json
from pathlib import Path

import pytest

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import memoria as M
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import verificacao as V

ARQ = Path(__file__).parent / 'dados' / 't1_melhorias_cortina.json'
TOL = .02


def _raw():
    return json.loads(ARQ.read_text(encoding='utf-8'))


@pytest.fixture(scope='module')
def t1():
    p = P.validate(copy.deepcopy(_raw()))
    b = V.calcular_base(p, 0)
    return p, b, V.verificar_cortina(None, None, base=b)


def test_arquivo_do_engenheiro_recebe_os_padroes_atuais(t1):
    raw = _raw()['segments'][0]['criteria']['cortina']
    for k in ('z_fenda_max', 'origem_Mk_Vk', 'mola_coesivo', 'deslocamento_nao_governa'):
        assert k not in raw
    p, _, _ = t1
    cc = p['segments'][0]['criteria']['cortina']
    pad = P.new_criteria_cortina()
    assert (cc['z_fenda_max'], cc['origem_Mk_Vk'], cc['mola_coesivo']) == ('ate_H', 'B', 'phi')
    assert cc['deslocamento_nao_governa'] is False
    # todo critério ausente = padrão atual; os gravados continuam valendo
    for k, v in pad.items():
        assert cc[k] == (raw[k] if k in raw else v), k
    assert cc['mefp'] is False and cc['Fp'] == 1.5
    # idempotente: reabrir não muda nada
    assert P.validate(copy.deepcopy(p))['segments'][0]['criteria']['cortina'] == cc


def test_t1_aberto_direto_ficha_esforcos_e_deslocamento(t1):
    _, b, g = t1
    assert b['ficha'].adotada.D_adotada == pytest.approx(4.34, rel=TOL)       # oráculo T1-B, Fp 1,5
    e = b['esforcos']
    assert e.origem == 'B' and e.unidade == 'estaca'
    assert e.Mk == pytest.approx(440., rel=TOL)                               # oráculo T1-B, Fp 1,0
    assert e.Md == pytest.approx(1.4 * 440., rel=TOL)
    d = g['deslocamento']
    # a faixa 100–500 mm é a ordem de grandeza da hipótese A da especificação (200–250 mm), aplicada aqui a
    # 'ate_H'/'B' só como plausibilidade; o que se sustenta por si é δ ≫ 3·H/200 = 93 mm → Não atende
    assert 0.100 <= d['delta'] <= 0.500 and d['limite'] == pytest.approx(6.20 / 200)
    assert d['estado'] == EST.NAO_ATENDE and g['estado'] == EST.NAO_ATENDE
    # registro do app (não oráculo)
    assert b['ficha'].adotada.D_adotada == pytest.approx(4.351, abs=2e-3)
    assert e.Mk == pytest.approx(440.3, abs=.2) and e.Md == pytest.approx(616.4, abs=.3)
    assert e.Vk == pytest.approx(361.7, abs=.2)
    # item 8.37b rev. 1 (D-153): método (b) com as pressões iniciais abaixo do fundo — antes 301,4 mm
    assert d['delta'] * 1000. == pytest.approx(302.8, abs=1.)


def test_sem_aviso_de_migracao(t1):
    import estructo.fundacoes.cortinas.motor.memoria_cortina  # noqa: F401 — registra a memória da cortina
    p, _, g = t1
    tx = (' '.join(M.textos(M.memoria_trecho(p, 0))) + ' '.join(g['avisos'])).lower()
    assert 'migra' not in tx and 'arquivo antigo' not in tx and 'arquivo salvo' not in tx


def test_valor_gravado_continua_valendo():
    q = _raw()
    q['segments'][0]['criteria']['cortina'].update(z_fenda_max='ate_zc', origem_Mk_Vk='A',
                                                    mola_coesivo='argila_mole')
    cc = P.validate(q)['segments'][0]['criteria']['cortina']
    assert (cc['z_fenda_max'], cc['origem_Mk_Vk'], cc['mola_coesivo']) == ('ate_zc', 'A', 'argila_mole')


def test_constantes_de_migracao_removidas():
    assert not hasattr(P, 'Z_FENDA_MAX_MIGRACAO')
    assert not hasattr(P, 'ORIGEM_MK_VK_MIGRACAO')
    assert not hasattr(P, 'MOLA_COESIVO_MIGRACAO')

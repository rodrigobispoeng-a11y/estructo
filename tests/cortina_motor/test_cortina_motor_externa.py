"""Item 8.9: estabilidade global e ruptura de fundo em argila da cortina como VERIFICAÇÃO EXTERNA
(ESPECIFICACAO, Cálculo da cortina, item 11; padrão D-62; D-81; limitações da D-91).

O programa NÃO calcula nada aqui: o oráculo é de COMPOSIÇÃO e de TEXTO, escrito antes do código a
partir da exigência (ESPECIFICACAO item 11) e das decisões D-62, D-81 e D-91 (docs/DUVIDAS.md):

1. Todo trecho CORTINA tem a verificação externa, no formato de `estabilidade.estabilidade_global`
   (verificacao, estado "Verificação externa", valor None, limite None, detalhe, fonte, memoria,
   externa=True) — mesmo sem dado (bloco da cortina incompleto, critérios ausentes): a função não
   depende de nenhum cálculo (ficha, pressões) que possa falhar (padrão D-62).
2. Fica fora do pior estado (`pior_estado` ignora o estado próprio): somada ao check da ruptura
   hidráulica do mesmo trecho, o pior estado é o da hidráulica.
3. Texto próprio da cortina: estabilidade global do conjunto cortina + maciço; NBR 11682:2009 e
   NBR 9061 (segurança de escavação a céu aberto); FS mínimo da NBR 11682 para o nível de
   segurança da obra definido pelo responsável técnico, SEM valor numérico (D-62); ruptura de fundo
   em argila mole (Bjerrum-Eide) e análise não drenada (cu) não calculadas — a v1 usa só
   parâmetros drenados (D-81).
4. Limitações da ruptura hidráulica (D-91, "Limitações": escavação estreita com duas paredes,
   camada pouco permeável no fundo, anisotropia → rede de fluxo / Marsland / CIRIA C580) SÓ
   quando o NA do lado contido fica acima do fundo de CÁLCULO (mesma condição de aplicabilidade da
   ruptura hidráulica, item 8.8). Conta à mão no trecho de teste (exemplo virado CORTINA, como em
   tests/test_cortina_hidraulica.py): fundo cota 0, H 3 → topo cota 3; ΔH = min(0,10·3; 0,50) =
   0,30 → fundo de cálculo z_f = 3,30 (cota −0,30).
   - NA contido cota 2 → z = 1,0 < 3,3 → com limitações;
   - NA contido cota −0,2 → z = 3,2 < 3,3 (abaixo do fundo de projeto, acima do de cálculo) → com;
   - NA contido cota −0,5 → z = 3,5 ≥ 3,3 → sem; sem NA contido → sem.
   - sobreescavação desligada: z_f = 3,0; NA cota −0,2 (z 3,2) → sem.
5. Nenhuma referência interna nos textos (regex INTERNO dos testes de memória).
"""
import re

import pytest

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import externa as EX
from estructo.fundacoes.cortinas.motor.cortina import hidraulica as HI

INTERNO = re.compile(r"D-\d|docs/|ROADMAP|DUVIDAS")
FS_NUMERICO = re.compile(r"FS\s*(?:mínimo\s*)?(?:=|≥|>=)\s*\d")
LIMITACOES = ("duas paredes", "pouco permeável", "anisotropia", "rede de fluxo", "Marsland",
              "CIRIA C580")


def _trecho(crit=None, **kw):
    p = P.example()
    s = p['segments'][0]
    s['typology'] = 'CORTINA'
    s['soil']['gamma_sat'] = 20.
    s['criteria']['cortina'].update(crit or {})
    s['cortina'].update(tipo='JUSTAPOSTA', s=0.60, ficha_modo='imposta', ficha=8.)
    s['cortina'].update(kw)
    return P.validate(p)['segments'][0]


def _tx(c):
    return " ".join(c['memoria']) + " " + c['detalhe'] + " " + c['fonte']


def _confere(c):
    assert c['verificacao'] == EX.NOME
    assert c['estado'] == EST.VERIFICACAO_EXTERNA
    assert c['valor'] is None and c['limite'] is None and c['externa'] is True
    assert set(c) >= {'verificacao', 'estado', 'valor', 'limite', 'detalhe', 'fonte', 'memoria'}
    assert "NBR 11682:2009" in c['fonte'] and "NBR 9061" in c['fonte']
    tx = _tx(c)
    for termo in ("não calcula", "estabilidade global", "cortina", "maciço",
                  "estabilidade de taludes", "Bishop", "NBR 11682", "NBR 9061",
                  "escavação a céu aberto", "nível de segurança", "responsável técnico",
                  "argila mole", "Bjerrum-Eide", "não drenada", "drenada cu", "drenados"):
        assert termo in tx, termo
    assert not FS_NUMERICO.search(tx), FS_NUMERICO.search(tx)
    assert not INTERNO.search(tx), INTERNO.search(tx)


@pytest.mark.parametrize("kw", [dict(), dict(na_contido=2.), dict(na_contido=2., na_escavado=1.),
                                dict(ficha_modo='calculada', ficha=None)],
                         ids=["sem_na", "na_contido", "dois_na", "ficha_calculada"])
def test_formato_e_texto(kw):
    _confere(EX.estabilidade_externa_cortina(_trecho(**kw)))


def test_fora_do_pior_estado():
    s = _trecho(na_contido=2., crit=dict(fs_hidraulica=8.))     # hidráulica Não atende (8.8)
    ext = EX.estabilidade_externa_cortina(s)
    hid = HI.hidraulica_trecho(s)
    assert hid.estado == EST.NAO_ATENDE
    assert EST.pior_estado([hid.estado, ext['estado']]) == EST.NAO_ATENDE
    assert EST.pior_estado([ext['estado']]) == EST.ATENDE
    assert EST.pior_estado([EST.NAO_APLICAVEL, ext['estado']]) == EST.pior_estado([EST.NAO_APLICAVEL])
    s2 = _trecho()
    assert EST.pior_estado([HI.hidraulica_trecho(s2).estado,
                            EX.estabilidade_externa_cortina(s2)['estado']]) == \
        EST.pior_estado([HI.hidraulica_trecho(s2).estado])


@pytest.mark.parametrize("na, crit, tem", [
    (2., None, True), (-0.2, None, True), (-0.5, None, False), (None, None, False),
    (-0.2, dict(sobreescavacao=False), False), (2., dict(sobreescavacao=False), True)],
    ids=["na_cota2", "entre_fundos", "abaixo_calculo", "sem_na", "sem_dh_entre", "sem_dh_na2"])
def test_limitacoes_hidraulicas_condicionais_ao_na(na, crit, tem):
    c = EX.estabilidade_externa_cortina(_trecho(crit=crit, na_contido=na))
    tx = _tx(c)
    for termo in LIMITACOES:
        assert (termo in tx) is tem, termo
    # aplicabilidade coerente com a ruptura hidráulica do 8.8
    hid = HI.hidraulica_trecho(_trecho(crit=crit, na_contido=na))
    assert (hid.estado != EST.NAO_APLICAVEL) is tem


def test_agua_no_texto():
    com = " ".join(EX.estabilidade_externa_cortina(_trecho(na_contido=2.))['memoria'])
    sem = " ".join(EX.estabilidade_externa_cortina(_trecho())['memoria'])
    assert "nível d'água informado" in com
    assert "lençol freático" in sem and "sem NA informado" in sem


@pytest.mark.parametrize("seg", [
    dict(typology='CORTINA'),
    dict(typology='CORTINA', cortina=dict(na_contido=2.)),
    dict(typology='CORTINA', base_level=0., cortina=dict(H=None, na_contido=2.), criteria={}),
    dict(typology='CORTINA', base_level=0., cortina=dict(H=3., na_contido='x')),
], ids=["vazio", "sem_H", "H_none", "na_invalido"])
def test_trecho_sem_dado_mantem_o_aviso(seg):
    c = EX.estabilidade_externa_cortina(seg)
    _confere(c)


def test_trecho_sem_dado_com_na_lista_as_limitacoes():
    """Sem fundo calculável e com NA contido informado: limitações listadas (conservador)."""
    c = EX.estabilidade_externa_cortina(dict(typology='CORTINA', cortina=dict(na_contido=2.)))
    assert all(t in _tx(c) for t in LIMITACOES)


def test_exige_cortina():
    with pytest.raises(ValueError):
        EX.estabilidade_externa_cortina(P.validate(P.example())['segments'][0])


# item 8.37e (D-155): oráculos com os padrões anteriores (Rankine, sobreescavação, 75 mm, permanente,
# retangular com 0,9, N = 0, δ = máx(a; b), δ na busca) — `conftest.padroes_antes_837e`
pytestmark = pytest.mark.usefixtures("padroes_antes_837e")

"""Item 8.37a (P2 da especificação `docs/MELHORIAS_CORTINAS.md`; D-143 q.5, D-153): situações de
projeto da cortina — lista `fases` do trecho, empuxo por fase (ativo / repouso / intermediário),
coesão por fase (integral / fração / zero), γf por fase, envoltória entre as fases e o fallback do
item 8 da especificação. Fases COM apoios: viga sobre molas com apoios (item 8.37b; até o 8.37a
ficavam "Não verificado" — os testes dessas fases foram revistos no 8.37b, D-153).

ORÁCULOS (cálculo manual, independente do código):

1. Coeficientes (φ' = 30°, sen 30° = 0,5):
   K0 = 1 − sen φ' = 1 − 0,5 = 0,5 (Jaky, 1944; NBR 11682 — empuxo em repouso);
   Ka (Rankine, β = 0) = (1 − sen φ')/(1 + sen φ') = 0,5/1,5 = 1/3 = 0,333333;
   intermediário Ki = (Ka + K0)/2 = (0,333333 + 0,5)/2 = 0,416667 (MELHORIAS_CORTINAS, P2.3).

2. Pressão numa camada homogênea (γ = 18 kN/m³, φ' = 30°, c' = 0, q = 10 kPa, sem água):
   σ'v(z) = q + γ·z → σ'v(0) = 10 kPa; σ'v(3) = 10 + 54 = 64 kPa.
   Repouso:       σ0(0) = 0,5·10 = 5,0 kPa;     σ0(3) = 0,5·64 = 32,0 kPa;
                  E0 (0 a 3 m) = (5 + 32)/2·3 = 55,5 kN/m.
   Intermediário: σi(0) = 0,416667·10 = 4,1667 kPa; σi(3) = 0,416667·64 = 26,6667 kPa;
                  Ei = (4,1667 + 26,6667)/2·3 = 46,25 kN/m.
   Ativo:         σa(3) = 64/3 = 21,3333 kPa.

3. Coesão fração 0,5 (γ = 18, φ' = 30°, c' = 10 kPa, q = 10 kPa, Rankine, sem água na fenda, sem
   pressão mínima): c'_fase = 0,5·10 = 5 kPa; 2·c'_fase·√Ka = 2·5·0,577350 = 5,773503 kPa.
   σa(z) = Ka·(q + γz) − 2·c'_fase·√Ka = 3,333333 + 6z − 5,773503 = 6z − 2,440169 (≥ 0):
   σa(2) = 12 − 2,440169 = 9,559831 kPa; σa(4) = 24 − 2,440169 = 21,559831 kPa;
   zona de tração (fenda) até z_c = 2,440169/6 = 0,406695 m.
   Com c' integral (fração 1): 6z − 11,547005 + 3,333333 = 6z − 8,213672 → z_c = 1,368945 m.

4. γf por fase (NBR 6118:2026, Tab. 11.1; NBR 8681:2003 — combinação de construção 1,3,
   normal 1,4; MELHORIAS_CORTINAS P2.5): Md = γf·Mk em cada fase; envoltória = a fase de maior Md
   (P2.9); com fase de construção em balanço e fase final, o aviso exato do fallback do P2.8.

5. Fase padrão: arquivo sem `fases` = UMA fase "balanço" = exatamente a análise atual (as mesmas
   funções, mesmo trecho) — a fase explícita equivalente (cota = H, ativo, coesão e γf "dos
   Critérios") passa pelo caminho das fases e tem de dar os MESMOS números (bit a bit).
"""
import copy
import json
import math

import pytest

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import memoria_cortina as MC
from estructo.fundacoes.cortinas.motor.cortina import detalhamento as DC
from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
from estructo.fundacoes.cortinas.motor.cortina import verificacao as VC

AVISO_FALLBACK = 'momento do balanço parcialmente incorporado — análise por etapas não realizada'


# ----------------------------------------------------------------------------- projetos
def _unico(seg):
    return dict(schema_version=P.SCHEMA_VERSION, format=P.FORMAT, name='cortina 8.37a', author='',
                alignment=dict(vertices=[dict(x=0., y=0.), dict(x=10., y=0.)], closed=False),
                segments=[seg])


def _seg_cortina(fases=None, **crit):
    seg = copy.deepcopy(P.example()['segments'][0])
    seg['typology'] = 'CORTINA'
    seg['criteria']['cortina'].update(crit)
    if fases is not None:
        seg['cortina']['fases'] = fases
    return seg


def _proj(fases=None, **crit):
    return P.validate(_unico(_seg_cortina(fases, **crit)))


CAMADA = [dict(thickness=None, gamma=18., gamma_sat=None, phi=30., c=0.)]


# ----------------------------------------------------------------------------- 1. coeficientes
def test_k0_jaky_e_intermediario_a_mao():
    assert PR.k0_jaky(30.) == pytest.approx(0.5, rel=1e-12)
    assert PR.k_contido(30., 'repouso') == pytest.approx(0.5, rel=1e-12)
    assert PR.k_contido(30., 'intermediario') == pytest.approx(0.416667, rel=1e-5)
    assert PR.k_contido(30., 'ativo') == pytest.approx(1 / 3, rel=1e-12)
    with pytest.raises(ValueError):
        PR.k_contido(30., 'passivo')


# ----------------------------------------------------------------------------- 2. pressões
@pytest.mark.parametrize('empuxo, s0, s3, E', [
    ('repouso', 5.0, 32.0, 55.5),
    ('intermediario', 4.16667, 26.66667, 46.25),
    ('ativo', 10 / 3, 21.33333, (10 / 3 + 64 / 3) / 2 * 3),
])
def test_pressao_por_tipo_de_empuxo_camada_homogenea(empuxo, s0, s3, E):
    pc = PR.pressoes(3., CAMADA, q=10., mefp=False, z_max=12., empuxo=empuxo)
    assert pc.ativo.valor(0.) == pytest.approx(s0, rel=1e-4)
    assert pc.ativo.valor(3., 'acima') == pytest.approx(s3, rel=1e-4)
    assert pc.ativo.resultante(0., 3.) == pytest.approx(E, rel=1e-4)
    assert pc.empuxo == empuxo
    # o passivo e o ativo do lado escavado não mudam com o tipo de empuxo do lado contido
    ref = PR.pressoes(3., CAMADA, q=10., mefp=False, z_max=12.)
    assert pc.passivo == ref.passivo and pc.ativo_escavado == ref.ativo_escavado


def test_repouso_despreza_coesao_conservador():
    cam = [dict(CAMADA[0], c=10.)]
    pc = PR.pressoes(3., cam, q=10., mefp=False, z_max=12., empuxo='repouso', coesao_ativo=True,
                     agua_na_fenda=False)
    assert pc.ativo.valor(0.) == pytest.approx(5.0, rel=1e-9)        # 0,5·10, sem −2c'√K0
    assert not pc.fendas


# ----------------------------------------------------------------------------- 3. coesão fração
def test_coesao_fracao_meio_a_mao():
    cam = [dict(CAMADA[0], c=10.)]
    pc = PR.pressoes(4., cam, q=10., mefp=False, z_max=16., coesao_ativo=True,
                     agua_na_fenda=False, fracao_coesao=0.5)
    assert pc.ativo.valor(2.) == pytest.approx(9.559831, rel=1e-5)
    assert pc.ativo.valor(4., 'acima') == pytest.approx(21.559831, rel=1e-5)
    assert pc.z_c == pytest.approx(0.406695, rel=1e-4)
    integral = PR.pressoes(4., cam, q=10., mefp=False, z_max=16., coesao_ativo=True,
                           agua_na_fenda=False)
    assert integral.z_c == pytest.approx(1.368945, rel=1e-4)
    # fração 1 = o comportamento anterior, bit a bit
    f1 = PR.pressoes(4., cam, q=10., mefp=False, z_max=16., coesao_ativo=True,
                     agua_na_fenda=False, fracao_coesao=1.0)
    assert f1.ativo == integral.ativo


# ----------------------------------------------------------------------------- normalização
def test_sem_fases_nao_cria_a_chave_e_fases_efetivas_padrao():
    p = _proj()
    assert 'fases' not in p['segments'][0]['cortina']
    fs = P.fases_trecho(p['segments'][0])
    assert len(fs) == 1 and fs[0]['nome'] == 'balanço' and fs[0]['final'] is True
    assert fs[0]['cota_escavacao'] is None and fs[0]['apoios'] == []
    assert fs[0]['tipo_empuxo'] == 'ativo'
    assert fs[0]['criterio_coesao'] is None and fs[0]['gamma_f'] is None


@pytest.mark.usefixtures('fases_coesao_antes_876')     # item 8.76 (D-208): oráculo com os padrões de antes
def test_padroes_das_fases_novas():
    p = _proj([dict(nome='construção', cota_escavacao=2.0), dict(nome='final')])
    a, b = p['segments'][0]['cortina']['fases']
    # construção: c' fração 0,5, γf 1,3, ELS só aviso (não obrigatório); final: c' zero, γf NÃO
    # informado (= o dos Critérios, nunca rebaixado — revisão 1 do 8.37a), ELS obrigatório
    assert (a['final'], a['criterio_coesao'], a['fracao_coesao'], a['gamma_f'],
            a['verificar_ELS']) == (False, 'fracao', 0.5, 1.3, False)
    assert (b['final'], b['criterio_coesao'], b['gamma_f'], b['verificar_ELS']) == \
        (True, 'zero', None, True)
    assert a['tipo_empuxo'] == b['tipo_empuxo'] == 'ativo'
    assert a['apoios'] == b['apoios'] == [] and b['cota_escavacao'] is None
    # ida e volta JSON
    assert P.loads(P.dumps(p)) == p


@pytest.mark.parametrize('fase, trecho_msg', [
    (dict(nome='x', tipo_empuxo='passivo'), 'tipo_empuxo'),
    (dict(nome='x', criterio_coesao='metade'), 'criterio_coesao'),
    (dict(nome='x', criterio_coesao='fracao', fracao_coesao=1.5), 'fracao_coesao'),
    (dict(nome='x', gamma_f=0.9), 'gamma_f'),
    (dict(nome='x', cota_escavacao=3.5), 'cota_escavacao'),
    (dict(nome='x', cota_escavacao=0.), 'cota_escavacao'),
    (dict(nome='x', verificar_ELS=False), 'ELS'),          # única fase = final: ELS obrigatório
    (dict(nome='', ), 'nome'),
    (dict(nome='x', apoios=[dict(cota=1., tipo='ancora')]), 'tipo'),
    (dict(nome='x', apoios=[dict(cota=1., tipo='estronca')]), 'rigidez'),
    (dict(nome='x', apoios=[dict(cota=4., tipo='laje')]), 'cota'),
    (dict(nome='x', apoios=[dict(cota=1., tipo='laje', pre_carga=10.)]), 'pre_carga'),
    (dict(nome='x', apoios=[dict(cota=1., tipo='tirante', rigidez=5e3, pre_carga=-1.)]),
     'pre_carga'),
])
def test_fase_invalida_rejeitada(fase, trecho_msg):
    with pytest.raises(ValueError, match=trecho_msg):
        _proj([fase])


def test_duas_finais_e_nomes_repetidos_rejeitados():
    with pytest.raises(ValueError, match='final'):
        _proj([dict(nome='a', final=True), dict(nome='b', final=True)])
    with pytest.raises(ValueError, match='nome'):
        _proj([dict(nome='a'), dict(nome='a')])
    with pytest.raises(ValueError, match='fases'):
        _proj('balanço')


def test_apoios_normalizados():
    p = _proj([dict(nome='final', apoios=[dict(cota=0., tipo='laje'),
                                          dict(cota=1.5, tipo='tirante', rigidez=8000.)])])
    ap = p['segments'][0]['cortina']['fases'][0]['apoios']
    assert ap[0] == dict(cota=0., tipo='laje', rigidez=None, pre_carga=None)
    assert ap[1] == dict(cota=1.5, tipo='tirante', rigidez=8000., pre_carga=0.)
    assert P.loads(P.dumps(p)) == p


# ----------------------------------------------------------------------------- 5. fase padrão
def test_sem_fases_resumo_com_a_fase_padrao():
    p = _proj()
    r = VC.analisar_cortina(p, 0)
    rs = r['resumo']
    assert [f['nome'] for f in rs['fases']] == ['balanço']
    f = rs['fases'][0]
    assert f['Md'] == rs['Md'] and f['Vd'] == rs['Vd'] and f['ficha'] == rs['ficha']
    q = rs['quadro_fases']
    assert q['governa_M'] == q['governa_V'] == q['governa_ficha'] == 'balanço'
    assert q['aviso_fallback'] is None and q['nao_verificadas'] == []
    assert AVISO_FALLBACK not in ' '.join(r['geotecnia']['avisos'])


def test_fase_explicita_equivalente_ao_padrao_bit_a_bit():
    p0 = _proj()
    p1 = _proj([dict(nome='balanço', tipo_empuxo='ativo', criterio_coesao=None, gamma_f=None)])
    r0, r1 = VC.analisar_cortina(p0, 0), VC.analisar_cortina(p1, 0)
    for k in ('Mk', 'Md', 'Vk', 'Vd', 'ficha', 'z_pe', 'comprimento'):
        assert r1['resumo'][k] == r0['resumo'][k], k
    assert ([c['estado'] for c in r1['geotecnia']['checks']]
            == [c['estado'] for c in r0['geotecnia']['checks']])
    assert ([c['estado'] for c in r1['estrutura']['checks']]
            == [c['estado'] for c in r0['estrutura']['checks']])


# ----------------------------------------------------------------------------- 4. envoltória
def test_duas_fases_sem_apoios_envoltoria_e_gamma_f():
    fases = [dict(nome='parcial', cota_escavacao=2.0, criterio_coesao='zero', gamma_f=1.3),
             dict(nome='total', criterio_coesao='zero', gamma_f=1.4)]
    p = _proj(fases)
    r = VC.analisar_cortina(p, 0)
    rs = r['resumo']
    fa, fb = rs['fases']
    assert fa['calculada'] and fb['calculada']
    # Md = γf·Mk em cada fase (NBR 6118 Tab. 11.1 / NBR 8681)
    assert fa['Md'] == pytest.approx(1.3 * fa['Mk'], rel=1e-9)
    assert fb['Md'] == pytest.approx(1.4 * fb['Mk'], rel=1e-9)
    assert fa['gamma_f'] == 1.3 and fb['gamma_f'] == 1.4
    # escavação parcial (2 m) tem momento menor que a total (3 m), mesmo empuxo
    assert fa['Mk'] < fb['Mk']
    q = rs['quadro_fases']
    assert q['governa_M'] == 'total' and q['Md'] == fb['Md'] == rs['Md']
    assert q['Vd'] == max(fa['Vd'], fb['Vd'])
    assert q['governa_V'] == ('total' if fb['Vd'] >= fa['Vd'] else 'parcial')
    # ficha: a maior exigida (pé mais fundo); a outra fase verificada com o mesmo pé
    assert q['governa_ficha'] == 'total'
    assert fa['z_pe'] == pytest.approx(fb['z_pe'], abs=1e-6) == pytest.approx(q['z_pe'], abs=1e-6)
    # a fase "total" (= trecho, coesão zero = Critérios, γf 1,4 = Critérios) reproduz a análise sem
    # fases
    r0 = VC.analisar_cortina(_proj(), 0)['resumo']
    assert fb['Mk'] == r0['Mk'] and fb['Md'] == r0['Md'] and fb['ficha'] == r0['ficha']
    # fase de construção em balanço + fase final → fallback do P2.8 com o aviso exato
    assert q['aviso_fallback'] == AVISO_FALLBACK
    assert AVISO_FALLBACK in r['geotecnia']['avisos']
    assert rs['estado_fases'] == EST.pior_estado([fa['estado'], fb['estado']])


def test_envoltoria_escolhe_a_fase_de_maior_md():
    # mesma escavação; construção em repouso (K0 = 0,5 > Ka = 1/3) governa M mesmo com γf menor?
    # Md_c = 1,3·Mk(K0) e Md_f = 1,4·Mk(Ka): com K0/Ka = 1,5 > 1,4/1,3 → construção governa
    fases = [dict(nome='construção', tipo_empuxo='repouso', criterio_coesao='zero', gamma_f=1.3),
             dict(nome='final', tipo_empuxo='ativo', criterio_coesao='zero', gamma_f=1.4)]
    r = VC.analisar_cortina(_proj(fases), 0)
    fc, ff = r['resumo']['fases']
    assert fc['Md'] > ff['Md']
    q = r['resumo']['quadro_fases']
    assert q['governa_M'] == 'construção' and q['Md'] == fc['Md']
    assert r['resumo']['Md'] == fc['Md']
    assert q['governa_ficha'] == 'construção'


# ----------------------------------------------------------------------------- fases com apoios
def test_fase_com_apoios_calculada_e_estado_global():
    # até o 8.37a a fase com apoios ficava "Não verificado"; no 8.37b ela é a viga sobre molas com
    # apoios (D-153) e entra na envoltória
    fases = [dict(nome='balanço', cota_escavacao=2.0),
             dict(nome='final', apoios=[dict(cota=0., tipo='laje'), dict(cota=1.5, tipo='laje')])]
    r = VC.analisar_cortina(_proj(fases), 0)
    rs = r['resumo']
    fb, ff = rs['fases']
    assert fb['calculada'] and ff['calculada']
    assert ff['Md'] is not None and 'viga sobre molas com apoios' in ff['mensagem']
    assert ff['estado'] != EST.NAO_VERIFICADO
    assert rs['quadro_fases']['nao_verificadas'] == []
    assert not [c for c in r['geotecnia']['checks'] + r['estrutura']['checks']
                if c['estado'] == EST.NAO_VERIFICADO and c.get('fase') == 'final']
    # o estado global é o pior entre as fases
    assert rs['estado_fases'] == EST.pior_estado([fb['estado'], ff['estado']])
    # fallback (fase de construção em balanço + final) e nota da sequência executiva (P2.10).
    # Item 8.37c (D-153): com a análise por etapas feita (padrão) o aviso do fallback sai; ele
    # continua na análise independente (fallback do P2.8)
    assert rs['quadro_fases']['etapas'] is True
    assert AVISO_FALLBACK not in r['geotecnia']['avisos']
    ri = VC.analisar_cortina(_proj(fases), 0, etapas=False)
    assert AVISO_FALLBACK in ri['geotecnia']['avisos']
    nota = [a for a in r['geotecnia']['avisos']
            if a.startswith('sequência executiva é hipótese de projeto: escavar até')]
    assert len(nota) == 1
    assert '3,00 m' in nota[0] and 'laje' in nota[0] and '1,50 m' in nota[0]
    q = rs['quadro_fases']
    assert q['Md'] == max(fb['Md'], ff['Md'])
    assert q['governa_M'] == ('final' if ff['Md'] > fb['Md'] else 'balanço')


def test_resumo_serializavel():
    fases = [dict(nome='parcial', cota_escavacao=2.0),
             dict(nome='final', apoios=[dict(cota=0., tipo='laje')])]
    rs = VC.analisar_cortina(_proj(fases), 0)['resumo']
    json.dumps(rs['fases'], allow_nan=False)
    json.dumps(rs['quadro_fases'], allow_nan=False)
    assert all(not isinstance(v, float) or math.isfinite(v)
               for f in rs['fases'] for v in f.values())


# ----------------------------------------------------------------------------- revisão 1 do 8.37a
def test_fase_final_tem_de_ir_ate_H():
    # H = 3 m: fase final a 1,0 m deixaria a escavação completa sem análise (Md 12,9 × 178,2)
    with pytest.raises(ValueError, match='final'):
        _proj([dict(nome='final', cota_escavacao=1.0)])
    with pytest.raises(ValueError, match='final'):
        _proj([dict(nome='c', cota_escavacao=1.0), dict(nome='f', cota_escavacao=2.0)])
    # nenhuma fase além de H
    with pytest.raises(ValueError, match='cota_escavacao'):
        _proj([dict(nome='c', cota_escavacao=3.2), dict(nome='f')])
    # final = H explícito aceito
    p = _proj([dict(nome='c', cota_escavacao=1.0), dict(nome='f', cota_escavacao=3.0)])
    assert p['segments'][0]['cortina']['fases'][1]['cota_escavacao'] == 3.0


def _caso_repouso():
    return _proj([dict(nome='construção', tipo_empuxo='repouso', criterio_coesao='zero',
                       gamma_f=1.3),
                  dict(nome='final', tipo_empuxo='ativo', criterio_coesao='zero', gamma_f=1.4)])


def test_detalhamento_usa_o_pe_da_envoltoria():
    p = _caso_repouso()
    q = VC.analisar_cortina(p, 0)['resumo']['quadro_fases']
    t = DC.contexto(p)['trechos'][0]
    # oráculo: pé do desenho = pé da envoltória (fase em repouso); comprimento = z_pé − z_cabeça
    assert t['ficha'].z_pe == pytest.approx(q['z_pe'], abs=1e-9)
    assert t['comprimento'] == pytest.approx(q['z_pe'] - t['z_cabeca'], abs=1e-9)
    assert t['fase_pe'] == 'construção' and 'envoltória' in t['aviso_fases']
    # sem fases: o caminho de sempre (a ficha do trecho com o s real), sem `fase_pe`
    p0 = _proj()
    t0 = DC.contexto(p0)['trechos'][0]
    fi0 = FI.ficha_trecho(p0['segments'][0], s=t0['geometria']['s'])
    assert t0['ficha'].z_pe == fi0.z_pe and t0['comprimento'] == fi0.comprimento
    assert t0['fase_pe'] is None
    assert t['ficha'].z_pe > t0['ficha'].z_pe


def test_gamma_f_da_final_herda_criterios_e_construcao_avisa():
    seg = _seg_cortina([dict(nome='construção', cota_escavacao=2.0), dict(nome='final')])
    seg['criteria']['gamma_earth'] = 1.5
    p = P.validate(_unico(seg))
    assert p['segments'][0]['cortina']['fases'][1]['gamma_f'] is None
    r = VC.analisar_cortina(p, 0)
    fc, ff = r['resumo']['fases']
    # final: γf dos Critérios = máx(γ_earth 1,5; γ_q 1,4) = 1,5 (nunca rebaixado)
    assert ff['gamma_f'] == 1.5 and ff['Md'] == pytest.approx(1.5 * ff['Mk'], rel=1e-9)
    # construção: 1,3 (P2.5) mantido, com aviso por ficar abaixo dos Critérios
    assert fc['gamma_f'] == 1.3 and fc['gamma_f_criterios'] == 1.5
    av = [a for a in r['estrutura']['avisos'] if a.startswith('γf da fase "construção"')]
    assert len(av) == 1 and '1,30' in av[0] and '1,50' in av[0]
    # γf da fase igual ao dos Critérios: sem aviso
    r2 = VC.analisar_cortina(_proj([dict(nome='c', cota_escavacao=2.0, gamma_f=1.4),
                                    dict(nome='f')]), 0)
    assert not [a for a in r2['estrutura']['avisos'] if a.startswith('γf da fase')]


def test_fase_sem_solucao_governa_a_ficha():
    # JUSTAPOSTA (mesma largura dos dois lados), φ' 30°, Fp = 6,5: Kp/Fp = 3/6,5 = 0,4615 — maior
    # que Ka = 1/3 (a pressão líquida do ativo reverte: há pé) e menor que K0 = 0,5 (em repouso a
    # pressão líquida abaixo do fundo cresce sem reverter: sem equilíbrio, Das cap. 9) → a fase em
    # repouso governa a ficha (Não atende) e a outra NÃO é refeita com pé imposto
    seg = _seg_cortina([dict(nome='final', final=True, criterio_coesao='zero'),
                        dict(nome='repouso', tipo_empuxo='repouso', criterio_coesao='zero')],
                       Fp=6.5)
    seg['cortina'].update(tipo='JUSTAPOSTA', s=0.6)
    r = VC.analisar_cortina(P.validate(_unico(seg)), 0)
    ff, fr = r['resumo']['fases']
    assert fr['D_necessaria'] is None and fr['estado'] == EST.NAO_ATENDE
    assert ff['D_necessaria'] is not None and not ff['pe_envoltoria']
    assert r['resumo']['quadro_fases']['governa_ficha'] == 'repouso'
    assert r['geotecnia']['estado'] == EST.NAO_ATENDE


def test_intermediario_com_coulomb_a_mao():
    # Coulomb ativo, φ' 30°, δ 20°, parede vertical, β = 0 (Das, 7ª ed., cap. 7):
    # Ka = cos²φ / {cos δ·[1 + √(sen(φ+δ)·sen φ / cos δ)]²}
    #    = 0,75 / {0,939693·[1 + √(0,766044·0,5/0,939693)]²} = 0,75/(0,939693·2,684482) = 0,297314;
    # horizontal Ka·cos δ = 0,279390; K0 = 0,5; Ki = (0,279390 + 0,5)/2 = 0,389695;
    # σi(0) = 0,389695·10 = 3,89695 kPa; σi(3) = 0,389695·(10 + 18·3) = 24,9405 kPa
    pc = PR.pressoes(3., CAMADA, q=10., metodo='Coulomb', delta=20., mefp=False, z_max=12.,
                     empuxo='intermediario')
    assert pc.K_contido_camadas[0] == pytest.approx(0.389695, rel=1e-5)
    assert pc.ativo.valor(0.) == pytest.approx(3.89695, rel=1e-5)
    assert pc.ativo.valor(3., 'acima') == pytest.approx(24.9405, rel=1e-5)


def test_fase_refeita_com_o_pe_da_envoltoria_fs_obtido():
    fases = [dict(nome='parcial', cota_escavacao=2.0, criterio_coesao='zero', gamma_f=1.3),
             dict(nome='total', criterio_coesao='zero', gamma_f=1.4)]
    r = VC.analisar_cortina(_proj(fases), 0)
    fa = r['resumo']['fases'][0]
    assert fa['pe_envoltoria'] and 'pé da envoltória' in fa['mensagem']
    ck = [c for c in r['geotecnia']['checks']
          if c.get('fase') == 'parcial' and c['verificacao'].startswith('Ficha da cortina')]
    assert len(ck) == 1
    ck = ck[0]
    # ficha imposta (pé da envoltória): FS obtido >= Fp exigido (1,5) → Atende
    assert ck['estado'] == EST.ATENDE and 'imposta' in ck['detalhe']
    assert ck['limite'] == pytest.approx(1.5) and ck['valor'] >= ck['limite']


def test_memoria_identifica_as_fases():
    p = _caso_repouso()
    r = VC.analisar_cortina(p, 0)
    nota = r['resumo']['nota_fases']
    assert 'Md da envoltória (fase "construção")' in nota
    assert 'diagramas' in nota and 'fase "final"' in nota
    assert r['resumo']['fase_portadora'] == 'final'
    mem = MC.memoria_trecho_cortina(p, 0)
    txt = json.dumps(mem['secoes'], ensure_ascii=False)
    # item 8.37d (revisão): a nota sai UMA vez (seção das pressões); esforços e hipóteses remetem a ela
    assert txt.count('Md da envoltória (fase \\"construção\\")') == 1


def test_gamma_f_informado_na_final_abaixo_dos_criterios_vale_o_maior():
    # revisão 2 do 8.37a (D-153 hip. 5): fase final com γf = 1,4 informado e Critérios 1,5 → na
    # situação permanente vale máx(1,4; 1,5) = 1,5 (NBR 8681), com aviso próprio da fase final
    seg = _seg_cortina([dict(nome='c', cota_escavacao=2.0), dict(nome='f', gamma_f=1.4)])
    seg['criteria']['gamma_earth'] = 1.5
    r = VC.analisar_cortina(P.validate(_unico(seg)), 0)
    ff = r['resumo']['fases'][1]
    assert ff['Md'] == pytest.approx(1.5 * ff['Mk'], rel=1e-9)
    av = [a for a in r['estrutura']['avisos'] if a.startswith('γf informado na fase final "f"')]
    assert len(av) == 1 and '1,40' in av[0] and '1,50' in av[0]
    assert not [a for a in r['estrutura']['avisos']
                if a.startswith('γf da fase "f"') and 'transitória' in a]


def test_desenho_igual_a_analise_tambem_com_pe_mais_raso():
    # revisão 2 do 8.37a: com coesão integral na final (c' = 10, Critérios sem c' no ativo) o pé da
    # envoltória fica ACIMA do pé do trecho como informado; o desenho segue a análise (= memória)
    seg = _seg_cortina([dict(nome='c', cota_escavacao=2.0),
                        dict(nome='f', criterio_coesao='integral')])
    so = seg['soil']
    for l in (so.get('layers') or [so]):
        l['c'] = 10.
    p = P.validate(_unico(seg))
    rs = VC.analisar_cortina(p, 0)['resumo']
    t = DC.contexto(p)['trechos'][0]
    sem = copy.deepcopy(p)
    sem['segments'][0]['cortina'].pop('fases')
    z_trecho = FI.ficha_trecho(sem['segments'][0], s=t['geometria']['s']).z_pe
    assert rs['z_pe'] < z_trecho - 0.1               # caso de fato mais raso
    assert t['ficha'].z_pe == pytest.approx(rs['z_pe'], abs=1e-9)
    assert t['comprimento'] == pytest.approx(rs['comprimento'], abs=1e-9)


def test_fase_com_apoios_desenho_igual_a_analise():
    # revisão 2 do 8.37a: com a final com laje NÃO verificada o desenho ficava no pé do trecho como
    # informado, com o aviso de pé provisório. 8.37b (D-153): a fase com apoios é calculada com o
    # pé da envoltória das fases em balanço (abaixo do fundo de cálculo dela, 3,3 m) → desenho =
    # análise, sem o aviso
    seg = _seg_cortina([dict(nome='c', cota_escavacao=2.0),
                        dict(nome='f', apoios=[dict(cota=0., tipo='laje')])])
    p = P.validate(_unico(seg))
    r = VC.analisar_cortina(p, 0)
    t = DC.contexto(p)['trechos'][0]
    fc, ff = r['resumo']['fases']
    env = VC.pe_envoltoria_fases(p, 0, s=t['geometria']['s'])
    assert env is not None and env['z_pe'] > VC.z_fundo_fase(seg, p['segments'][0]['cortina']['fases'][1])
    assert ff['calculada'] and ff['z_pe'] == pytest.approx(env['z_pe'], abs=1e-9)
    assert t['ficha'].z_pe == pytest.approx(env['z_pe'], abs=1e-9)
    assert VC.AVISO_PE_PROVISORIO not in r['geotecnia']['avisos']


# item 8.37e (D-155): oráculos com os padrões anteriores (Rankine, sobreescavação, 75 mm, permanente,
# retangular com 0,9, N = 0, δ = máx(a; b), δ na busca) — `conftest.padroes_antes_837e`
pytestmark = pytest.mark.usefixtures("padroes_antes_837e")

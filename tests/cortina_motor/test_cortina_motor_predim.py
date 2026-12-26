"""Item 8.18: pré-dimensionamento da cortina (D, s, armadura, espiral, viga, ficha) — D-100 a D-104.

ORÁCULO PRINCIPAL (propriedade): o bloco `cortina` sugerido, APLICADO ao trecho
(`aplicar_sugestao`, que valida o projeto) e REVERIFICADO com as funções públicas dos itens
8.4–8.17 (ficha_trecho, esforcos_trecho, flexao_trecho, cortante_trecho, fissuracao_trecho,
verificar_secante, verificar_vedacao, verificar_viga_trecho, verificar_processo), atende a todos os
checks de ELU/ELS da estaca — com o s INFORMADO (sugerido) e com o s REAL da geometria (8.2).

ORÁCULO À MÃO (fronteira): areia φ' = 30°, γ = 18 kN/m³, c' = 0, H = 3 m, q = 0, sem água, sem
sobreescavação (critério desligado), Rankine (Ka = 1/3, Kp = 3), Fp = 2 nos dois lados, regra
'maior' (D-65), hélice contínua CAA II (C30, γc 2,7 — D-95), JUSTAPOSTA s = D + 0,02 (D-100).
  Pressão líquida por metro acima do ponto de rotação (Das, cap. 9): p = Ka·γ·z = 6z (z ≤ 3);
  abaixo do fundo p_sup = 6z − (Kp/Fp)·γ·(z − 3) = 6z − 27(z − 3).
  Cortante nulo: V = 3z² − 13,5(z − 3)² = 0 ⇒ z/(z − 3) = √4,5 = 2,121320 ⇒
  z = 3·2,121320/1,121320 = 5,675417 m (acima do início da inversão do completo, z_t = 6,94 m, e
  acima do z0 de Blum, 7,61 m — os dois métodos dão o mesmo Mmáx).
  M = z³ − 4,5(z − 3)³ = 182,8072 − 4,5·19,15025 = 96,6311 kN·m/m. Com Fp = 1 (caso D-67 b1):
  z/(z − 3) = 3 ⇒ z = 4,5, M = 91,125 − 9·3,375 = 60,75 < 96,63 ⇒ Mk = 96,6311·s por estaca;
  γf = 1,4 (só empuxo) ⇒ Md = 135,284·s. M_ser (frequente, q = 0): até o 8.35 = Mk (D-94 hip. 1);
  desde o 8.40b2 (D-160) = o equilíbrio-limite com Fp = 1 acima: 60,75·s. Do 8.36 ao 8.40a (D-152) era o
  passivo PLENO com o pé adotado fixo (L = 8,530262, abaixo), hoje só informativo, refeito à
  mão: p = 6z (z ≤ 3), 6z − 54(z − 3) (z > 3); F = 3L² − 27a² = −607,4664, M_pé = L³ − 9a³ =
  −901,5201 (a = L − 3); h = 3·M_pé/F = 4,452197; Δ' = −2F/h = 272,8839; z_t = L − h = 4,078065;
  V = 3z² − 27(z − 3)² + Δ'(z − z_t)²/(2h) = 0 em z = 4,70369 → M = z³ − 9(z − 3)³ +
  Δ'(z − z_t)³/(6h) = 62,0636 kN·m/m (conta repetida em
  `test_cortina_fissuracao_p6`, oráculo (4b)).
  Ficha (Blum governa, D-88): z0³ − 4,5(z0 − 3)³ = 0 ⇒ z0/(z0 − 3) = 4,5^(1/3) = 1,650964 ⇒
  z0 = 7,608552 m; pé = 3 + 1,2·(z0 − 3) = 8,530262 m; ficha = 5,530262 m.
  D = 0,30 (s = 0,32): Md = 1,4·96,6311·0,32 = 43,29 kN·m/estaca. D = 0,40 (s = 0,42): Md = 56,82.
  D = 0,50 (s = 0,52): Md = 70,35 kN·m/estaca.
  Fronteira (item 8.30, D-139 — ductilidade pelo escoamento da barra mais tracionada, εs ≥ εyd,
  NBR 6118:2026, 17.2.2, no lugar do x/d ≤ 0,45): em D 0,30 NENHUMA armadura (Ø 10 a 32, n 6 a 40,
  espiral Ø 5 a 12,5) dá MRd ≥ 43,29 com εs ≥ εyd e detalhamento (a de maior MRd, 9 Ø20 com
  espiral Ø5, dá 43,98 kN·m mas fica no domínio 4, εs 1,76 ‰ < 2,07 ‰) — enumeração exaustiva
  independente da busca, com as funções do 8.10 (que têm oráculos próprios); em D 0,40 a armadura
  sugerida dá MRd ≥ 56,82 com a barra mais tracionada escoando. Logo o menor D da lista é 0,40.
  ANTES do 8.30 (x/d ≤ 0,45) o menor D era 0,50: em D 0,40 nenhuma armadura tinha MRd ≥ 56,82 com
  x/d ≤ 0,45 — fato mantido no teste como informação.
  Com os critérios PADRÃO do 8.30 (ρ ≤ 2 % na sugestão, D-139; espaçamento livre ≥ 100 mm, D-140) o
  menor D volta a 0,50: em D 0,40 o espaçamento de 100 mm só admite 6 Ø10/6 Ø12,5 (contas no
  teste); a fronteira em D 0,40 acima vale com os dois limites desligados.
  SECANTE (mesma areia, D = Dp = 0,50, i = 1 %): e_pe = (D + Dp)/2 − s − 2·i·z_pé =
  0,50 − s − 0,02·8,530262 > 0 ⇒ s < 0,329395 m; 2·s ≥ 0,50 ⇒ s ≥ 0,25 m.
"""
import copy
import math

import pytest

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import cortante_circular as CC
from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
from estructo.fundacoes.cortinas.motor.cortina import fissuracao_circular as FC
from estructo.fundacoes.cortinas.motor.cortina import predimensionamento as PD
from estructo.fundacoes.cortinas.motor.cortina import processo as PRC
from estructo.fundacoes.cortinas.motor.cortina import secante as SE
from estructo.fundacoes.cortinas.motor.cortina import secao_circular as SC
from estructo.fundacoes.cortinas.motor.cortina import vedacao as VE
from estructo.fundacoes.cortinas.motor.cortina import viga_coroamento as VG

OK = (EST.ATENDE, EST.NAO_APLICAVEL)
M_POR_METRO = 96.6311        # kN·m/m (à mão, cabeçalho)
M_SER_POR_METRO = 60.75      # kN·m/m (à mão, cabeçalho — equilíbrio-limite com Fp = 1, item 8.40b2, D-160)
Z_PE = 8.530262              # m (Blum, Fp = 2)


def _ap(v, ref, rel=.02):
    return abs(v - ref) <= rel * abs(ref)


def _projeto(tipo='JUSTAPOSTA', s=.60, q=0., sobre=False, H=3., vedacao=None, cortina=None,
             **cc):
    p = P.example()
    seg = p['segments'][0]
    seg['typology'] = 'CORTINA'
    seg['criteria']['cortina'] = P.new_criteria_cortina_anterior()  # 8.29 (D-138): critérios anteriores fixados; oráculo intacto
    seg['criteria']['cortina']['origem_Mk_Vk'] = 'A'   # 8.34 (D-146): Mk = máx(Fp; pleno) do cabeçalho; oráculo intacto
    # 8.35 (D-147): δ > 3·limite passou a "Não atende (ELS)" e o deslocamento fica fora da busca; a
    # entrada antiga ("aviso, não reprova", D-77) é fixada pela chave "não governa"; oráculo intacto.
    # 8.36a (D-152): MANTIDA — os oráculos à mão deste arquivo (fronteira de D pela ductilidade,
    # s máximo da secante por e_pe e da espaçada) são da busca SEM o deslocamento; sem a chave o
    # deslocamento recusa D 0,40 e os s máximos. A busca com o deslocamento (padrão) é testada nos
    # mesmos cenários em `test_cortina_predim_deslocamento` (propriedade δ ≤ 3·limite)
    seg['criteria']['cortina']['deslocamento_nao_governa'] = True
    seg['cortina'].update(tipo=tipo, s=s, H=H)
    seg['cortina'].update(cortina or {})
    if vedacao:
        seg['cortina']['vedacao'].update(vedacao)
    seg['soil']['q'] = q
    seg['criteria']['cortina']['sobreescavacao'] = sobre
    seg['criteria']['cortina'].update(cc)
    return P.validate(p)


def _checks_publicos(seg, s=None, project=None, i=0):
    """Reverificação com as funções públicas dos itens 8.4–8.17 (oráculo da propriedade)."""
    out = []
    if project is None:
        fi = FI.ficha_trecho(seg)
        esf = ES.esforcos_trecho(seg, ficha=fi)
        out += [('flexao', c) for c in SC.flexao_trecho(seg, esf=esf)['checks']]
        out += [('cortante', c) for c in CC.cortante_trecho(seg, esf=esf)['checks']]
        out += [('fissuracao', c) for c in FC.fissuracao_trecho(seg, esf=esf)['checks']]
        out += [('secante', c) for c in SE.verificar_secante(seg, ficha=fi)['checks']]
        out += [('vedacao', c) for c in VE.verificar_vedacao(seg)['checks']]
    else:                                   # s REAL da geometria (8.2)
        fi = FI.ficha_projeto(project, i)
        esf = ES.esforcos_projeto(project, i)
        out += [('flexao', c) for c in SC.flexao_trecho(seg, esf=esf)['checks']]
        out += [('cortante', c) for c in CC.cortante_trecho(seg, esf=esf)['checks']]
        out += [('fissuracao', c) for c in FC.fissuracao_projeto(project, i)['checks']]
        out += [('secante', c) for c in SE.secante_projeto(project, i, ficha=fi)['checks']]
        out += [('vedacao', c) for c in VE.vedacao_projeto(project, i)['checks']]
    out += [('ficha', c) for c in fi.checks]
    out += [('viga', c) for c in VG.verificar_viga_trecho(seg)['checks']]
    out += [('processo', c) for c in PRC.verificar_processo(seg)['checks']]
    return out


CASOS = {
    'justaposta_areia': dict(tipo='JUSTAPOSTA'),
    'secante_areia': dict(tipo='SECANTE', s=.45),
    'espacada_vao_04': dict(tipo='ESPACADA', s=1.0, vao_livre_sem_vedacao=.40),
    'espacada_concreto_projetado': dict(tipo='ESPACADA', s=1.0,
                                        vedacao=dict(tipo='concreto_projetado')),
    'justaposta_q_sobre_H45': dict(tipo='JUSTAPOSTA', H=4.5, q=10., sobre=True),
    # item 8.30 (D-141): com Ø ≤ 20 na sugestão este caso não tem solução até D 1,20 (ELS-W; teste
    # próprio abaixo) — o cenário de propriedade passou a Ø ≤ 25 mm (critério editável)
    'secante_q_sobre_H5': dict(tipo='SECANTE', s=.45, H=5., q=10., sobre=True,
                               phi_max_sugestao=25.),
    'justaposta_provisoria': dict(tipo='JUSTAPOSTA', cortina=dict(provisoria=True)),
    'secante_dp_maior': dict(tipo='SECANTE', s=.45, cortina=dict(D_primaria=.70)),
}

_CACHE = {}


def _predim(nome):
    if nome not in _CACHE:
        p = _projeto(**CASOS[nome])
        r = PD.predimensionar(p['segments'][0])
        _CACHE[nome] = (p, r)
    return _CACHE[nome]


# ============================================================================= propriedade
@pytest.mark.parametrize('nome', sorted(CASOS))
def test_sugestao_aplicada_atende_a_todos_os_checks(nome):
    p, r = _predim(nome)
    assert r['encontrou'] and r['estado'] == EST.ATENDE and r['atende'], r['falhas']
    p2 = PD.aplicar_sugestao(p, 0, r)               # valida o projeto (bloco sugerido válido)
    seg = p2['segments'][0]
    assert seg['cortina'] == r['cortina']
    ruins = [(o, c['verificacao'], c['estado'], c['detalhe']) for o, c in _checks_publicos(seg)
             if c['estado'] not in OK]
    assert not ruins
    # com o s REAL da geometria (≤ o informado; D-82)
    ruins = [(o, c['verificacao'], c['estado'], c['detalhe'])
             for o, c in _checks_publicos(seg, project=p2) if c['estado'] not in OK]
    assert not ruins
    # a reverificação interna é a mesma conta
    assert all(c['estado'] in OK for c in r['checks'])
    assert r['tempo'] < 5.


@pytest.mark.parametrize('nome', sorted(CASOS))
def test_nao_altera_a_entrada_e_e_repetivel(nome):
    p, r = _predim(nome)
    seg = copy.deepcopy(p['segments'][0])
    r2 = PD.predimensionar(seg)
    assert seg == p['segments'][0]
    assert r2['cortina'] == r['cortina']


# ============================================================================= fronteira à mão
def _enumerar(D, Md, criterio, s_execucao=None, rho_max=None):
    """Toda n × Ø (Ø 10 a 32 ≤ D/8, n 6 a 40, espiral Ø 5 a 12,5 com Ø ≤ 4·Ø_esp) com detalhamento
    atendido (com o mínimo de execução `s_execucao`, D-140), As ≥ 0,4 %·Ac, ρ ≤ `rho_max` (D-139)
    e MRd ≥ Md que passa no `criterio`(mrd_pior) — independente da busca."""
    achou = []
    Ac = math.pi * D * D / 4
    for pt in (5., 6.3, 8., 10., 12.5):
        for phi in SC.BITOLAS:
            if phi > D / 8 * 1000 or pt < phi / 4:
                continue
            try:
                SC.raio_barras(D, .075, pt, phi)
            except ValueError:
                continue
            for n in range(6, 41):
                As = n * math.pi * (phi / 1000) ** 2 / 4
                if rho_max is not None and As > rho_max * Ac + 1e-12:
                    continue
                det = SC.detalhamento(D, n, phi, .075, pt, s_execucao=s_execucao)
                if any(c['estado'] != EST.ATENDE for c in det):
                    continue
                m = SC.mrd_pior(D, n, phi, .075, pt, 30., 500., 2.7, 1.15)
                if m['MRd'] >= Md and criterio(m):
                    achou.append((pt, phi, n))
    return achou


def test_justaposta_areia_D_minimo_e_fronteira_a_mao():
    """Item 8.30 com os critérios PADRÃO (ρ ≤ 2 % na sugestão — D-139 —, espaçamento livre ≥ 100 mm
    — D-140): o menor D volta a ser 0,50. Em D 0,40 (c 0,075) o espaçamento de 100 mm só deixa
    6 Ø10 (livre = 2·0,115·sen 30° − 0,010 = 0,105 m, mas As = 4,71 cm² < 0,4 %·Ac = 5,03) e
    6 Ø12,5 (espiral Ø5: r_s = 0,11375, livre = 0,11375 − 0,0125 = 0,10125 m; 6 Ø16 já dá 0,112 −
    0,016 = 0,096 < 0,100) — e nenhuma delas chega a Md = 56,82 com a barra escoando."""
    p, r = _predim('justaposta_areia')
    R = r['resumo']
    assert R['D'] == pytest.approx(.50) and R['s'] == pytest.approx(.52)
    assert _ap(R['ficha'], Z_PE - 3.) and _ap(R['z_pe'], Z_PE)
    Md40, Md50 = 1.4 * M_POR_METRO * .42, 1.4 * M_POR_METRO * .52
    # 8.40b2 (D-160): M_ser do equilíbrio-limite com passivo pleno (antes, pé fixo; até o 8.35, = Mk)
    assert _ap(R['Md'], Md50) and _ap(R['M_ser'], M_SER_POR_METRO * .52)
    a = r['cortina']['armadura']
    mr = SC.mrd_pior(.50, a['n'], a['diameter'], a['cobrimento'], a['espiral']['diameter'],
                     30., 500., 2.7, 1.15)
    assert mr['MRd'] >= Md50 * (1 - 1e-6) and mr['escoa']
    rho = a['n'] * (a['diameter'] / 1000) ** 2 / .50 ** 2         # n·Ø²/D²
    assert rho <= .02 + 1e-12
    rs = .25 - a['cobrimento'] - a['espiral']['diameter'] / 1000 - a['diameter'] / 2000
    livre = 2 * rs * math.sin(math.pi / a['n']) - a['diameter'] / 1000
    assert livre >= .100 - 1e-9
    # D 0,40: enumeração exaustiva com os dois limites → nenhuma armadura
    assert not _enumerar(.40, Md40, lambda m: m['escoa'], s_execucao=.10, rho_max=.02)
    assert _ap(2 * .115 * math.sin(math.pi / 6) - .010, .105, 1e-9)
    t40 = [t for t in r['tentativas'] if t['D'] == pytest.approx(.40)]
    assert t40 and not any(t['ok'] for t in t40)
    # o Md do módulo nos D 0,30, 0,40 e 0,50 confere com a mão
    for D, s, Md in ((.30, .32, 1.4 * M_POR_METRO * .32), (.40, .42, Md40), (.50, .52, Md50)):
        seg = PD._candidato(PD.validar_trecho(p['segments'][0]), D, s, None)
        assert _ap(ES.esforcos_trecho(seg).estaca['Md'], Md)


def test_justaposta_areia_sem_os_limites_da_sugestao_D_040():
    """Os dois limites desligados (ρ da sugestão 4 % = o normativo; espaçamento só pela regra de
    pilar): volta a fronteira do 8.30 só com a ductilidade — D 0,40 (s 0,42), 16 Ø10."""
    p = _projeto(tipo='JUSTAPOSTA', rho_max_sugestao=.04, espacamento_livre_min_estaca=None)
    r = PD.predimensionar(p['segments'][0])
    R = r['resumo']
    assert R['D'] == pytest.approx(.40) and R['s'] == pytest.approx(.42)
    a = r['cortina']['armadura']
    assert (a['n'], a['diameter']) == (16, 10.)
    Md40 = 1.4 * M_POR_METRO * .42
    mr = SC.mrd_pior(.40, a['n'], a['diameter'], a['cobrimento'], a['espiral']['diameter'],
                     30., 500., 2.7, 1.15)
    assert mr['MRd'] >= Md40 * (1 - 1e-6) and mr['escoa']
    # D anterior (0,30; s 0,32): Md à mão e enumeração exaustiva sem solução de flexão + ductilidade
    Md30 = 1.4 * M_POR_METRO * .32
    assert _ap(Md30, 43.29, 1e-3)
    t30 = [t for t in r['tentativas'] if t['D'] == pytest.approx(.30)]
    assert t30 and not any(t['ok'] for t in t30)
    assert not _enumerar(.30, Md30, lambda m: m['escoa'])
    # a de maior MRd em D 0,30 passa do Md mas não escoa (domínio 4): 9 Ø20, espiral Ø5
    m = SC.mrd_pior(.30, 9, 20., .075, 5., 30., 500., 2.7, 1.15)
    assert m['MRd'] >= Md30 and not m['escoa'] and m['dominio_ductil'] == 4
    # informação: com o critério ANTERIOR (x/d ≤ 0,45) D 0,40 não teria solução
    assert not _enumerar(.40, Md40, lambda m: m['x_d_max'] <= .45)


@pytest.mark.parametrize('nome', sorted(CASOS))
def test_sugestao_respeita_rho_2_e_espacamento_100(nome):
    """Item 8.30 (D-139, D-140, D-141): toda sugestão tem ρ = n·Ø²/D² ≤ 2 %, espaçamento livre
    (corda entre faces) ≥ 100 mm e Ø ≤ 20 mm."""
    p, r = _predim(nome)
    c = r['cortina']
    a = c['armadura']
    D, phi, n = c['D'], a['diameter'] / 1000, a['n']
    phi_max = p['segments'][0]['criteria']['cortina']['phi_max_sugestao']
    assert n * phi ** 2 / D ** 2 <= .02 + 1e-12
    rs = D / 2 - a['cobrimento'] - a['espiral']['diameter'] / 1000 - phi / 2
    assert 2 * rs * math.sin(math.pi / n) - phi >= .100 - 1e-9
    assert a['diameter'] <= phi_max and (phi_max == 20. or nome == 'secante_q_sobre_H5')
    # D-142: livre entre voltas da espiral ≥ 100 mm
    assert a['espiral']['passo'] - a['espiral']['diameter'] / 1000 >= .100 - 1e-9


def test_secante_H5_sem_solucao_com_phi_20():
    """Item 8.30 (D-141): Ø ≤ 20, ρ ≤ 2 % e livre ≥ 100 mm — até o 8.35 a secante H 5 m, q 10 NÃO
    tinha solução até D 1,20 (sobrava o ELS-W, com o M de serviço do equilíbrio com Fp — D-94 hip. 1).
    Item 8.36 (P6; D-152): o M de serviço passou ao passivo pleno com o pé adotado (menor) e o ELS-W
    deixa de barrar — passa a haver solução com Ø ≤ 20: D 1,20, 26 Ø20 (valor do app, regressão; não
    há entrada que reproduza a regra antiga, removida pela especificação). A sugestão é reverificada
    pela propriedade do cabeçalho (funções públicas dos itens 8.4–8.17) e pelos limites do 8.30."""
    p = _projeto(tipo='SECANTE', s=.45, H=5., q=10., sobre=True)
    r = PD.predimensionar(p['segments'][0])
    assert r['encontrou'] and r['atende'], r['falhas']
    c = r['cortina']
    a = c['armadura']
    assert (c['D'], a['n'], a['diameter']) == (1.20, 26, 20.)
    assert a['diameter'] <= 20. and a['n'] * (a['diameter'] / 1000) ** 2 / c['D'] ** 2 <= .02 + 1e-12
    seg = PD.aplicar_sugestao(p, 0, r)['segments'][0]
    ruins = [(o, k['verificacao'], k['estado']) for o, k in _checks_publicos(seg)
             if k['estado'] not in OK]
    assert not ruins


def test_secante_respeita_e_pe_positivo_e_s_maximo():
    p, r = _predim('secante_areia')
    c = r['cortina']
    D, s = c['D'], c['s']
    Dp = D if c['D_primaria'] is None else c['D_primaria']
    assert 2 * s >= max(D, Dp) - 1e-9
    e_pe_mao = (D + Dp) / 2 - s - 2 * .01 * Z_PE
    assert e_pe_mao > 0
    seg = PD.aplicar_sugestao(p, 0, r)['segments'][0]
    sec = SE.verificar_secante(seg)
    assert sec['estado'] == EST.ATENDE and _ap(sec['e_pe'], e_pe_mao, 1e-3)
    # s é o maior: s + 1 cm não atende (estrutura ou sobreposição)
    r2 = PD._avaliar(PD.validar_trecho(p['segments'][0]), D, s + .01, c['D_primaria'])
    assert not r2['ok']
    # o intervalo de s do D adotado: s < (D + Dp)/2 − 2·i·z_pé (à mão)
    lista, _ = PD._faixa_s(PD.validar_trecho(p['segments'][0]), D, c['D_primaria'],
                           PD.opcoes_padrao(), Z_PE)
    assert lista[0] == pytest.approx(math.ceil(max(D, Dp) / 2 * 100 - 1e-6) / 100)
    assert lista[-1] < (D + Dp) / 2 - 2 * .01 * Z_PE
    assert lista[-1] + .01 >= (D + Dp) / 2 - 2 * .01 * Z_PE - 1e-9


def test_secante_D_pequeno_sem_sobreposicao_no_pe():
    """D = 0,30: s ≥ 0,15 e s < 0,30 − 0,02·8,53 = 0,129 → intervalo vazio (à mão)."""
    p, r = _predim('secante_areia')
    t30 = [t for t in r['tentativas'] if t['D'] == pytest.approx(.30)]
    assert t30 and not t30[0]['ok'] and 'e_pe' in t30[0]['falhas'][0]


def test_secante_dp_maior_mantem_a_diferenca():
    p, r = _predim('secante_dp_maior')
    c = r['cortina']
    assert c['D_primaria'] == pytest.approx(c['D'] + .10)


def test_provisoria_nao_exige_els_w_e_nao_aumenta_D():
    _, rp = _predim('justaposta_provisoria')
    _, r = _predim('justaposta_areia')
    assert rp['resumo']['D'] <= r['resumo']['D'] and rp['resumo']['M_ser'] is None


def test_espacada_s_maximo_e_limites():
    p, r = _predim('espacada_vao_04')
    c = r['cortina']
    assert c['s'] <= c['D'] + .40 + 1e-9 and c['s'] <= 3 * c['D'] + 1e-9 and c['s'] > c['D']
    if c['s'] + .05 <= c['D'] + .40 + 1e-9:
        r2 = PD._avaliar(PD.validar_trecho(p['segments'][0]), c['D'], c['s'] + .05, None)
        assert not r2['ok']


def test_espacada_concreto_projetado_sugere_tela_que_atende():
    p, r = _predim('espacada_concreto_projetado')
    t = r['resumo']['tela']
    assert t is not None
    assert r['cortina']['vedacao']['barras'] == dict(diameter=t['diameter'], spacing=t['spacing'])
    seg = PD.aplicar_sugestao(p, 0, r)['segments'][0]
    assert VE.verificar_vedacao(seg)['estado'] == EST.ATENDE


def test_espacada_sem_vedacao_vao_zero_avisa_vedacao():
    p = _projeto(tipo='ESPACADA', s=1.0)
    r = PD.predimensionar(p['segments'][0])
    assert r['estado'] == EST.NAO_ATENDE
    assert any(VE.VERIF_ARQ in f for f in r['falhas'])
    assert any('concreto projetado' in s for s in r['sugestoes'])
    c = r['cortina']
    assert c['s'] == pytest.approx(c['D'] + .05)          # menor vão prático (D-100 hip. 2)
    # a estaca em si atende (só o arqueamento falha)
    assert all(ck['estado'] in OK for ck in r['checks'] if ck['origem'] != 'vedacao')


# ============================================================================= sem solução
def test_sem_solucao_ate_1_20_devolve_falhas():
    p = _projeto(tipo='JUSTAPOSTA', H=8., q=10., sobre=True)
    r = PD.predimensionar(p['segments'][0])
    assert not r['encontrou'] and r['estado'] == EST.NAO_ATENDE and r['falhas']
    assert r['resumo']['D'] == pytest.approx(1.20)
    assert {t['D'] for t in r['tentativas']} == set(PD.diametros_processo('helice_continua'))
    assert r['sugestoes'] and r['tempo'] < 5.
    PD.aplicar_sugestao(p, 0, r)                           # bloco válido mesmo sem solução


def test_lista_de_diametros_curta_sem_solucao():
    p = _projeto(tipo='JUSTAPOSTA')
    r = PD.predimensionar(p['segments'][0], dict(diametros=(.30, .40)))
    assert not r['encontrou'] and r['resumo']['D'] == pytest.approx(.40)
    assert any(f.startswith('flexao') for f in r['falhas'])


# ============================================================================= partes
def test_viga_sugerida_atende_e_ancora_as_barras():
    p, r = _predim('justaposta_q_sobre_H45')
    v = r['cortina']['viga']
    D = r['cortina']['D']
    assert v['b'] == pytest.approx(math.ceil(round((D + .20) / .05, 6)) * .05)
    seg = PD.aplicar_sugestao(p, 0, r)['segments'][0]
    rv = VG.verificar_viga_trecho(seg)
    assert rv['estado'] == EST.ATENDE
    assert v['h'] >= rv['ancoragem']['h_min'] - 1e-9
    assert (v['pele']['n'] > 0) == (v['h'] > .60 + 1e-9)


def test_armadura_estaca_menor_area_por_enumeracao():
    """A sugestão de sugerir_armadura_estaca é a de menor As entre todas as n × Ø (n 6–40) que
    atendem a flexão do 8.10 (dimensionar_flexao) e o ELS-W do 8.12 — enumeração exaustiva."""
    D, c, pt = .50, .075, 5.
    Md, Ms = 70.35, 50.25
    sug, _ = PD.sugerir_armadura_estaca(Md, Ms, D, c, pt, 30., 2.7, 500., 1.15, 'II', 30., 30.)
    assert sug is not None
    menor = None
    for phi in SC.BITOLAS:
        if phi > D / 8 * 1000 or pt < phi / 4:
            continue
        for n in range(6, 41):
            f = SC.dimensionar_flexao(Md, D, n, phi, c, pt, 30., 500., 2.7, 1.15, sugerir=False,
                                      fck_fct=30.)
            if f['estado'] != EST.ATENDE:
                continue
            w = FC.verificar_fissuracao(Ms, D, n, phi, c, pt, 30., 500., 'II')
            if w['estado'] != EST.ATENDE:
                continue
            As = n * SC.area_barra(phi)
            if menor is None or As < menor[0] - 1e-12:
                menor = (As, n, phi)
    assert menor is not None
    assert sug['As'] == pytest.approx(menor[0]) and (sug['n'], sug['diameter']) == menor[1:]


def test_diametros_por_processo_e_validacao():
    assert PD.diametros_processo('estacao_fluido')[0] == pytest.approx(.60)
    assert max(PD.diametros_processo('helice_continua')) == pytest.approx(1.20)
    with pytest.raises(ValueError):
        PD.diametros_processo('cravada')
    p = P.example()
    with pytest.raises(ValueError):
        PD.predimensionar(p['segments'][0])                # não é CORTINA


def test_ficha_imposta_vira_calculada_com_aviso():
    p = _projeto(tipo='JUSTAPOSTA', cortina=dict(ficha_modo='imposta', ficha=6.0))
    r = PD.predimensionar(p['segments'][0])
    assert r['cortina']['ficha_modo'] == 'calculada' and r['cortina']['ficha'] is None
    assert any('imposta' in a for a in r['avisos'])


# item 8.37e (D-155): oráculos com os padrões anteriores (Rankine, sobreescavação, 75 mm, permanente,
# retangular com 0,9, N = 0, δ = máx(a; b), δ na busca) — `conftest.padroes_antes_837e`
pytestmark = pytest.mark.usefixtures("padroes_antes_837e")

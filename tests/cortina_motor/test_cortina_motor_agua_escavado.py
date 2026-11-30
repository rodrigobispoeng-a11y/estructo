"""Item 8.19a: água do lado escavado coerente com o lado contido (D-108; D-86 hip. 8; D-91).

Regra (`pressoes.na_escavado_calculo`, aplicada em `pressoes_trecho` — ficha, esforços,
fissuração, deslocamento e verificação herdam): NA do lado contido ACIMA do fundo de cálculo
z_f = H + ΔH e, do lado escavado, SEM NA → caso duplo 'fundo' (água no fundo de cálculo, como a
ruptura hidráulica do 8.8, D-91: u_e = γw·(z − z_f) e γ' = γsat − γw no σ'v do lado escavado) ×
'seco' (cenário-limite, como antes do 8.19a); NA do lado escavado ABAIXO do fundo → caso duplo
'fundo' × 'informado'. A ficha calcula os dois cenários e adota o que governa (maior ficha / menor
FS); os esforços fazem a envoltória dos dois. Sem NA do lado contido (ou com ele no fundo ou abaixo):
nada muda. NA do lado escavado informado acima do fundo: como informado.

ORÁCULOS À MÃO (γw = 10 kN/m³; Rankine; areia c' = 0 → sem MEFP; Ka = 1/3, Kp = 3 para φ' = 30°):

(A) Caso do revisor — trecho 'secante_na' do item 8.19 (SECANTE D 0,60, s 0,45 → s real 0,417 m;
    largura 2·s igual nos dois lados → a ficha é a do cálculo por metro, D-89 hip. 3), H = 3 m,
    ΔH = 0,30 m → z_f = 3,30 m; γ = 18, γsat = 20 (γ' = 10); NA do lado contido a z = 1 m; sem NA do
    lado escavado; Fp = 2; Blum (equilíbrio de projeto, Fp = 2).
    Pressão líquida p_sup(z) = σa + u_c − σp/Fp − u_e, com a = (q + 8)/3:
      [0; 1]:     σ'v = q + 18z            → p = q/3 + 6z
      [1; 3,3]:   σ'v = q + 18 + 10(z − 1) → p = (q + 8)/3 + (10/3)z + 10(z − 1)
                                             = a − 10 + (40/3)z          (p(3,3) = a + 34)
      [3,3; z0]:  NOVO: σp/Fp = 3·10·t/2 = 15t e u_e = 10t (t = z − 3,3)
                                          → p = (a + 34) − (15 + 10 − 10/3)t = (a + 34) − (35/3)t
                  ANTIGO (lado escavado seco): σp/Fp = 3·18·t/2 = 27t, u_e = 0
                                          → p = (a + 34) − (27 − 10/3 − 10)t = (a + 34) − (41/3)t
    ΣM(z0) = 0 (Blum), z0 = 3,3 + T:
      trecho [0; 1]:   F_A = q/3 + 3;            ∫z·p = q/6 + 2
      trecho [1; 3,3]: F_B = 2,3a + 42,9333;     ∫z·p = 4,945a + 105,8256
        (∫p = (a − 10)·2,3 + (40/3)(3,3² − 1)/2; ∫z·p = (a − 10)(3,3² − 1)/2 + (40/3)(3,3³ − 1)/3)
      trecho [3,3; z0]: ∫p·(z0 − z) = (a + 34)T²/2 − k·T³/6, k = 35/3 (novo) ou 41/3 (antigo)
      M(z0) = (F_A + F_B)(3,3 + T) − (∫z·p)_A+B + (a + 34)T²/2 − k·T³/6 = 0.
    (A1) SERVIÇO (combinação frequente q·ψ1 = 10·0,7 = 7 kPa → a = 5): F_A + F_B = 59,7667;
         ∫z·p = 133,7172 → 63,5128 + 59,7667T + 19,5T² − (k/6)T³ = 0:
         NOVO  (k/6 = 1,94444): T = 12,660 (f(12,66) = +0,08; f(12,67) = −3,7) → z0 = 15,96 m;
         ANTIGO (k/6 = 2,27778): T = 11,140 (f(11,14) = +0,30)               → z0 = 14,44 m.
         (o revisor achou 15,97 m; a conta refeita dá 15,960 — diferença < 0,1 %.)
    (A2) PROJETO (q = 10 kPa → a = 6): F_A + F_B = 63,0667; ∫z·p = 139,1622 →
         68,958 + 63,0667T + 20T² − 1,94444T³ = 0: f(12,99) = +0,92, f(13,00) = −3,1 →
         T = 12,992 → z0 = 16,29 m; ficha de Blum D = 1,2·(z0 − H) = 1,2·13,292 = 15,95 m.

(B) Areia, NA do lado contido NO TOPO (z = 0), sem NA do lado escavado, H = 4, sem sobreescavação
    (z_f = 4), q = 0, γ = 18, γsat = 20:
    z = 2 (acima do fundo): σ'v = 10·2 = 20 → σa = 20/3 = 6,667; u_c = 20; σp = 0; u_e = 0.
    z = 6 (2 m abaixo do fundo): σ'v,c = 60 → σa = 20; u_c = 60;
         lado escavado NOVO: σ'v,e = 10·2 = 20 → σp = 3·20 = 60; u_e = 10·2 = 20;
                             ativo do lado escavado = 20/3 = 6,667;
         (ANTIGO, seco: σ'v,e = 18·2 = 36 → σp = 108, u_e = 0, ativo escavado 12);
         passivo do lado contido (σ'v sem q, D-87) = 3·60 = 180 (não muda);
         pressão líquida com Fp = 1: 20 + 60 − 60 − 20 = 0.

(C) Sem NA do lado contido, ou com ele abaixo do fundo, ou com NA do lado escavado informado acima
    do fundo: os diagramas de `pressoes_trecho` são IDÊNTICOS aos de `pressoes` com os NA literais
    (o comportamento anterior).

(D) Casos duplos — SINAL DO EFEITO À MÃO. Abaixo do fundo (e, com NA rebaixado, até z_e), na mesma
    camada, a resistência do lado escavado acima do ponto de rotação (σp/Fp + u_e) vale:
      água no fundo: Kp/Fp·γ'·t + γw·t;   seco (ou NA rebaixado, acima dele): Kp/Fp·γ·t  (t = z − z_f)
      → resistência_fundo − resistência_seco = t·[γw − Kp/Fp·(γ − γ')].
    Critério: Kp/Fp·(γ − γ') > γw → a água no fundo resiste MENOS → governa 'fundo';
              Kp/Fp·(γ − γ') < γw → o seco (ou o NA rebaixado) resiste menos → governa 'seco'
              ('informado').  (Fp = 2; γw = 10.)
    - φ' 30°, γ 18, γsat 20: Kp/Fp = 1,5; γ − γ' = 8 → 12 > 10 → governa 'fundo';
    - φ' 20°, γ 18, γsat 22: Kp = (1 + sen 20°)/(1 − sen 20°) = 2,040 → Kp/Fp = 1,020; γ − γ' = 6 →
      6,12 < 10 → governa 'seco' (sem NA) / 'informado' (NA rebaixado a z = 6 m);
    - φ' 25°, γ 18, γsat 22: Kp = 2,464 → 1,232·6 = 7,39 < 10 → governa 'seco'.
    Na inversão (abaixo do ponto de rotação) a água no fundo subtrai mais (γw·t + Ka·γ'·t contra
    Ka·γ·t), o que reforça 'fundo': com o sinal a favor de 'fundo' os dois efeitos concordam; com o
    sinal a favor de 'seco', o cálculo (composição) confirma que o 'seco' governa.
    Números do cálculo (JUSTAPOSTA, NA contido z = 1 m, q = 0; regra 'maior', Blum governa):
    φ' 20: seco 69,80 m × fundo 29,32 m; φ' 25: seco 23,96 × fundo 18,50; φ' 30: fundo 14,60 ×
    seco 12,89. Composição: a ficha adotada = a maior das duas calculadas em separado com
    `pressoes_trecho(..., agua_escavado=cenário)`.
"""
import copy

import pytest

from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import deslocamento as DS
from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
from estructo.fundacoes.cortinas.motor.cortina import fissuracao_circular as FC
from estructo.fundacoes.cortinas.motor.cortina import geometria as G
from estructo.fundacoes.cortinas.motor.cortina import hidraulica as HI
from estructo.fundacoes.cortinas.motor.cortina import largura as LG
from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
from estructo.fundacoes.cortinas.motor.cortina import verificacao as VC


def _ap(a, b, rel=0.02, abs_=1e-6):
    return abs(a - b) <= max(abs_, rel * abs(b))


def _unico(seg):
    return dict(schema_version=P.SCHEMA_VERSION, format=P.FORMAT, name='cortina 8.19a', author='',
                alignment=dict(vertices=[dict(x=0., y=0.), dict(x=10., y=0.)], closed=False),
                segments=[seg])


def _cortina(z_na_contido=None, z_na_escavado=None, **kw):
    """Projeto de um trecho CORTINA a partir do exemplo; NA dados como PROFUNDIDADE z a partir do
    topo do terreno contido (convertidos para cota)."""
    seg = copy.deepcopy(P.example()['segments'][0])
    seg['typology'] = 'CORTINA'
    seg['criteria']['cortina'] = P.new_criteria_cortina_anterior()  # 8.29 (D-138): critérios anteriores fixados; oráculo intacto
    c = seg['cortina']
    soil = kw.pop('soil', {})
    crit = kw.pop('crit', {})
    c.update(kw)
    seg['soil'].update(soil)
    seg['criteria']['cortina'].update(crit)
    topo = P.cota_topo_cortina(seg)
    if z_na_contido is not None:
        c['na_contido'] = topo - z_na_contido
    if z_na_escavado is not None:
        c['na_escavado'] = topo - z_na_escavado
    return P.validate(_unico(seg))


def _revisor():
    """Trecho 'secante_na' do item 8.19 (NA do lado contido na cota 2 = z 1 m)."""
    return _cortina(z_na_contido=1., tipo='SECANTE', s=.45, soil=dict(gamma_sat=20.))


def _areia_topo(**kw):
    return _cortina(z_na_contido=0., H=4., soil=dict(gamma=18., gamma_sat=20., phi=30., c=0., q=0.),
                    crit=dict(sobreescavacao=False), **kw)


def _literal(seg, z_max):
    """`pressoes` com os NA LITERAIS do trecho (o comportamento antes do 8.19a)."""
    so, c, cc = seg['soil'], seg['cortina'], seg['criteria']['cortina']
    H = c['H']
    topo = P.cota_topo_cortina(seg)
    zw = lambda cota: None if cota is None else topo - cota
    dH = PR.sobreescavacao(H, cc['sobreescavacao'], cc['sobreescavacao_fracao'],
                           cc['sobreescavacao_max'])
    return PR.pressoes(H, PR.camadas_trecho(seg), q=so.get('q') or 0.,
                       metodo=seg['criteria']['method'], delta=so.get('delta') or 0.,
                       passivo=cc['delta_passivo'], delta_H=dH,
                       z_w_contido=zw(c.get('na_contido')), z_w_escavado=zw(c.get('na_escavado')),
                       mefp=cc['mefp'], mefp_gamma=cc['mefp_gamma'],
                       coesao_ativo=cc.get('coesao_ativo', False), z_max=z_max, cota_topo=topo)


def _mesmos(d1, d2):
    assert len(d1.trechos) == len(d2.trechos)
    for t1, t2 in zip(d1.trechos, d2.trechos):
        assert all(abs(a - b) < 1e-9 for a, b in zip(t1, t2))


# ----------------------------------------------------------------------------- regra
@pytest.mark.parametrize('zc, ze, esperado, duplo', [
    (None, None, (None, 'sem'), False),        # sem NA nenhum
    (None, 5., (5., 'informado'), False),      # só NA do lado escavado: como informado
    (4., None, (None, 'sem'), False),          # NA contido abaixo do fundo (3,3): nada muda
    (3.3, None, (None, 'sem'), False),         # NA contido no fundo: nada muda
    (1., None, (3.3, 'fundo'), True),          # D-108: caso duplo 'fundo' × 'seco'
    (1., 2., (2., 'informado'), False),        # escavação inundada
    (1., 3.3, (3.3, 'informado'), False),      # NA do lado escavado no fundo
    (1., 5., (3.3, 'fundo'), True),            # caso duplo, cenário padrão = o do 8.8
])
def test_regra_na_escavado(zc, ze, esperado, duplo):
    r = PR.na_escavado_calculo(zc, ze, 3.3)
    assert (r['z'], r['origem']) == esperado and r['duplo'] is duplo


def test_regra_caso_duplo_cenarios():
    r = PR.na_escavado_calculo(1., 5., 3.3, 'informado')
    assert r['z'] == 5. and r['cenarios'] == ('fundo', 'informado')
    assert PR.na_escavado_calculo(1., 5., 3.3, 'fundo')['z'] == 3.3
    r = PR.na_escavado_calculo(1., None, 3.3, 'seco')
    assert r['z'] is None and r['origem'] == 'seco' and r['cenarios'] == ('fundo', 'seco')
    assert PR.na_escavado_calculo(1., None, 3.3)['z'] == 3.3
    for zc, ze, cen in ((1., 5., 'qualquer'), (1., None, 'informado'), (1., 5., 'seco')):
        with pytest.raises(ValueError):
            PR.na_escavado_calculo(zc, ze, 3.3, cen)
    # fora do caso duplo o cenário é ignorado
    assert PR.na_escavado_calculo(None, None, 3.3, 'fundo')['z'] is None


# ----------------------------------------------------------------------------- (B) pressões
def test_areia_na_no_topo_pressoes_a_mao():
    seg = _areia_topo()['segments'][0]
    pc = PR.pressoes_trecho(seg, z_max=20.)
    assert pc.z_fundo == 4. and pc.z_w_contido == 0.
    assert pc.agua_escavado == 'fundo' and pc.z_w_escavado == 4.
    assert pc.z_w_escavado_informado is None
    # z = 2 (acima do fundo)
    assert _ap(pc.ativo.valor(2.), 20. / 3) and _ap(pc.u_contido.valor(2.), 20.)
    assert pc.passivo.valor(2.) == 0. and pc.u_escavado.valor(2.) == 0.
    # z = 6 (2 m abaixo do fundo)
    assert _ap(pc.ativo.valor(6.), 20.) and _ap(pc.u_contido.valor(6.), 60.)
    assert _ap(pc.passivo.valor(6.), 60.) and _ap(pc.u_escavado.valor(6.), 20.)
    assert _ap(pc.ativo_escavado.valor(6.), 20. / 3)
    assert _ap(pc.passivo_contido.valor(6.), 180.)
    assert abs(pc.liquida(1.).valor(6.)) < 1e-9
    assert any('D-108' in h for h in pc.hipoteses)
    # antes (literal, lado escavado seco): σp 108, u_e 0, ativo escavado 12
    ant = _literal(seg, 20.)
    assert _ap(ant.passivo.valor(6.), 108.) and ant.u_escavado.valor(6.) == 0.
    assert _ap(ant.ativo_escavado.valor(6.), 12.)


# ----------------------------------------------------------------------------- (C) inalterados
@pytest.mark.parametrize('kw', [
    dict(),                                    # sem NA
    dict(z_na_contido=3.3),                    # NA contido no fundo de cálculo
    dict(z_na_contido=5.),                     # NA contido abaixo do fundo
    dict(z_na_escavado=4.),                    # só NA do lado escavado
    dict(z_na_contido=1., z_na_escavado=2.),   # NA do lado escavado informado acima do fundo
    dict(z_na_contido=1., z_na_escavado=3.3),  # NA do lado escavado no fundo
], ids=['sem_na', 'contido_no_fundo', 'contido_abaixo', 'so_escavado', 'escavado_acima',
        'escavado_no_fundo'])
def test_inalterado(kw):
    seg = _cortina(soil=dict(gamma_sat=20.), **kw)['segments'][0]
    novo, ant = PR.pressoes_trecho(seg, z_max=20.), _literal(seg, 20.)
    for nome in ('ativo', 'passivo', 'u_contido', 'u_escavado', 'passivo_contido',
                 'ativo_escavado'):
        _mesmos(getattr(novo, nome), getattr(ant, nome))
    assert novo.agua_escavado == ('sem' if 'z_na_escavado' not in kw else 'informado')
    f = FI.ficha_trecho(seg)
    assert f.agua_escavado is None and f.alternativa is None


# ----------------------------------------------------------------------------- (A) revisor
def test_caso_do_revisor_blum_servico():
    p = _revisor()
    seg = p['segments'][0]
    s = G.geometria_trecho(p, 0)['s']
    seg_s, psi1, q = FC._segmento_frequente(seg)
    assert _ap(psi1 * q, 7.)
    f = FI.ficha_trecho(seg_s, s=s)
    assert f.blum.eq.Fp == 2.
    assert _ap(f.blum.eq.z0, 15.960, rel=0.005)                 # (A1) novo, à mão
    # antes (lado escavado seco) — a mesma conta à mão dá 14,44 m
    larg = LG.larguras(seg_s['cortina'], s, seg_s['criteria']['cortina'].get('passivo_3d'))
    ant = LG.por_estaca(_literal(seg_s, 40.), larg)
    eb = FI.equilibrio_blum(ant, 2.)
    assert _ap(eb.z0, 14.440, rel=0.005)


def test_caso_do_revisor_blum_projeto():
    p = _revisor()
    f = FI.ficha_projeto(p, 0)
    assert _ap(f.blum.eq.z0, 16.292, rel=0.005)                 # (A2)
    assert _ap(f.blum.D_necessaria, 15.95, rel=0.005)
    assert f.metodo_adotado == 'blum' and _ap(f.D_necessaria, 15.95, rel=0.005)
    assert any('D-108' in h for h in f.hipoteses)
    # caso duplo 'fundo' × 'seco': φ' 30, γ 18, γsat 20 → (D) governa 'fundo'; o seco é o antigo
    # (z0 de projeto 14,73 m → D = 1,2·(14,73 − 3) = 14,08 m)
    assert any('NA do lado contido a z = 1,00 m (acima do fundo de cálculo z_f = 3,30 m)' in h
               for h in f.hipoteses)
    assert not any('Hipótese conservadora (D-108' in h for h in f.hipoteses)
    assert f.agua_escavado == 'fundo' and f.alternativa.blum is not None
    assert _ap(f.alternativa.blum.eq.z0, 14.73, rel=0.005)
    assert _ap(f.alternativa.D_necessaria, 1.2 * (f.alternativa.blum.eq.z0 - 3.), rel=1e-6)


def test_revisor_heranca_esforcos_deslocamento_verificacao():
    """Esforços, deslocamento e verificação usam as pressões/equilíbrios com a água no fundo."""
    p = _revisor()
    seg = p['segments'][0]
    s = G.geometria_trecho(p, 0)['s']
    f = FI.ficha_projeto(p, 0)
    esf = ES.esforcos_trecho(seg, ficha=f)
    pc = ES._pressoes_para(seg, f)
    assert pc.agua_escavado == 'fundo' and pc.u_escavado.valor(5.3) > 0.
    # Blum: M(z0) = 0 por construção e o caso de projeto vai até o pé adotado
    cp = esf.caso('projeto')
    assert abs(cp.curvas.M(f.blum.eq.z0)) < 1e-6 * max(1., esf.Mk)
    # deslocamento: o z0 mais fundo (serviço) é o de Blum com Fp = 2, (A1) = 15,96 m
    d = DS.deslocamento_trecho(seg, ficha=f, s=s)
    assert _ap(d['metodo_a']['z0'], 15.960, rel=0.005)
    # verificação: a ficha composta é a mesma
    v = VC.verificar_cortina(p, 0)
    assert _ap(v['ficha'].D_necessaria, f.D_necessaria, rel=1e-9)
    # ruptura hidráulica (8.8) não muda: água no fundo como antes
    h = HI.hidraulica_projeto(p, 0)
    assert _ap(h.z_saida, 3.3) and _ap(h.delta_h, 2.3)


# ----------------------------------------------------------------------------- (D) caso duplo
@pytest.mark.parametrize('phi, gsat, ze, governa, D_gov, D_alt', [
    (30., 20., None, 'fundo', 14.60, 12.89),       # à mão: 1,5·8 = 12 > 10
    (20., 22., None, 'seco', 69.80, 29.32),        # à mão: 1,02·6 = 6,1 < 10
    (25., 22., None, 'seco', 23.96, 18.50),        # à mão: 1,232·6 = 7,4 < 10
    (30., 20., 6., 'fundo', 14.60, 13.56),         # NA rebaixado a 6 m
    (20., 22., 6., 'informado', 34.22, 29.32),     # NA rebaixado a 6 m (obs. 9: fixado)
], ids=['seco_phi30', 'seco_phi20', 'seco_phi25', 'rebaixado_phi30', 'rebaixado_phi20'])
def test_caso_duplo_adota_o_que_governa(phi, gsat, ze, governa, D_gov, D_alt):
    p = _cortina(z_na_contido=1., z_na_escavado=ze, tipo='JUSTAPOSTA', s=.62,
                 soil=dict(q=0., gamma=18., gamma_sat=gsat, phi=phi, c=0.))
    seg = p['segments'][0]
    # sinal do efeito à mão (D): γw − Kp/Fp·(γ − γ') > 0 → o seco/rebaixado resiste menos
    Kp = PR.kp_rankine(phi)
    sinal = 10. - Kp / 2. * (18. - (gsat - 10.))
    assert (governa == 'fundo') == (sinal < 0)
    f = FI.ficha_trecho(seg)
    duplo = PR.caso_duplo_trecho(seg)
    assert duplo['duplo'] and duplo['cenarios'] == ('fundo', 'seco' if ze is None else 'informado')
    # composição: cada cenário em separado pelas funções puras do 8.4/8.5
    cc = seg['criteria']['cortina']
    larg = LG.larguras(seg['cortina'], seg['cortina']['s'], cc.get('passivo_3d'))
    kw = dict(seguranca=cc['seguranca'], Fp=cc['Fp'], gamma_ficha=cc['gamma_ficha'])
    D = {}
    for cen in duplo['cenarios']:
        pc = LG.por_estaca(PR.pressoes_trecho(seg, z_max=120., agua_escavado=cen), larg)
        assert pc.agua_escavado == cen
        assert pc.z_w_escavado == {'fundo': 3.3, 'seco': None, 'informado': ze}[cen]
        D[cen] = max(FI.ficha_completa(pc, **kw).D_necessaria, FI.ficha_blum(pc, **kw).D_necessaria)
    assert max(D, key=D.get) == governa
    assert f.agua_escavado == governa
    assert _ap(f.D_necessaria, D[governa], rel=1e-6) and _ap(f.D_necessaria, D_gov, rel=0.005)
    outro = [k for k in D if k != governa][0]
    assert f.alternativa is not None and f.alternativa.agua_escavado is None
    assert _ap(f.alternativa.D_necessaria, D[outro], rel=1e-6)
    assert _ap(f.alternativa.D_necessaria, D_alt, rel=0.005)
    assert 'D-108' in f.check['detalhe']
    # esforços: envoltória com o outro cenário
    # 8.34 (D-146): envoltória da D-108 conferida com a opção A de Mk fixada (oráculo intacto)
    esf = ES.esforcos_trecho(seg, ficha=f, origem='A')
    nomes = {c.nome for c in esf.casos}
    assert {'projeto_completo_agua', 'projeto_blum_agua'} <= nomes
    esf_alt = ES.esforcos(f.alternativa, esf.gamma_f)
    assert esf.Mk >= esf_alt.Mk - 1e-9 and esf.Vk >= esf_alt.Vk - 1e-9
    # ruptura hidráulica (8.8): água no fundo (sem NA ou NA abaixo do fundo), inalterada
    h = HI.hidraulica_trecho(seg, ficha=f)
    assert _ap(h.z_saida, 3.3)


def test_caso_duplo_ficha_imposta_menor_fs():
    p = _cortina(z_na_contido=1., z_na_escavado=6., tipo='JUSTAPOSTA', s=.62, ficha_modo='imposta',
                 ficha=9., soil=dict(q=0., gamma=18., gamma_sat=20., phi=30., c=0.))
    seg = p['segments'][0]
    f = FI.ficha_trecho(seg)
    # ficha imposta: governa o MENOR FS obtido (mesma regra da adoção entre métodos, D-65);
    # φ' 30°, γ 18, γsat 20: à mão (D) o cenário 'fundo' resiste menos → menor FS
    assert f.FS_obtido <= f.alternativa.FS_obtido + 1e-9
    assert f.agua_escavado == 'fundo'

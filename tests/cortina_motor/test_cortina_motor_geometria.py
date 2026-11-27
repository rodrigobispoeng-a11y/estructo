"""Item 8.2: geometria em planta da cortina de estacas (murocalc/cortina/geometria.py).

Oráculos independentes — contas À MÃO, escritas ANTES do código (geometria analítica; regras
D-82, D-68, D-70 e D-85 de docs/DUVIDAS.md). Tolerância relativa 1e-4 nas contas fechadas.

1) Distribuição ao longo do trecho (D-82): primeira estaca no início, última no fim, espaçamento
   ajustado PARA BAIXO (<= s informado) para fechar o comprimento:
      n_vãos = teto(L/s);  s_real = L/n_vãos;  n_estacas = n_vãos + 1.
   a) L = 10,00, s = 1,00 → L/s = 10 (exato) → 10 vãos, s_real = 1,00, 11 estacas em
      t = 0, 1, 2, …, 10.
   b) L = 10,30, s = 1,00 → L/s = 10,3 → teto 11 vãos → s_real = 10,30/11 = 0,93636 m,
      12 estacas; a última em t = 11·0,93636 = 10,30.
   c) SECANTE (D-85: SECUNDÁRIA armada nas duas extremidades → nº de vãos PAR, alternância
      S P S P … S): n_vãos = 2·teto(L/(2s)).
      L = 9,00, s = 0,45 → L/(2s) = 10 (exato) → 20 vãos, s_real = 0,45, 21 estacas
      (11 secundárias nos índices pares 0, 2, …, 20; 10 primárias nos ímpares).
      L = 10,00, s = 0,45 → L/(2s) = 11,11 → teto 12 → 24 vãos → s_real = 10/24 = 0,41667 m,
      25 estacas (13 secundárias, 12 primárias).
   d) coordenadas: trecho (10; 0) → (10; 6), s = 1,00: estaca de estação t em (10; t).

2) Lente de dois círculos IGUAIS r = 0,30 (D = 0,60) com d = 0,45 entre centros:
      A = 2r²·acos(d/2r) − (d/2)·√(4r² − d²)
      acos(0,45/0,60) = acos(0,75) = 0,722734 rad;  2r² = 0,18 → 0,18·0,722734 = 0,130092
      √(4·0,09 − 0,2025) = √0,1575 = 0,396863;  (0,45/2)·0,396863 = 0,089294
      A = 0,130092 − 0,089294 = 0,040798 m².
   Corda comum (espessura na junta): t = 2·√(r² − (d/2)²) = 2·√(0,09 − 0,050625)
      = 2·√0,039375 = 2·0,198431 = 0,396863 m.
   Sobreposição: e = (0,60 + 0,60)/2 − 0,45 = 0,15 m.

3) Círculos de raios DIFERENTES r1 = 0,40 (D = 0,80), r2 = 0,30 (Dp = 0,60), d = 0,60:
      e = (0,80 + 0,60)/2 − 0,60 = 0,10 m
      distância do centro 1 à corda: a1 = (d² + r1² − r2²)/(2d) = (0,36 + 0,16 − 0,09)/1,2 = 0,358333
      a2 = d − a1 = 0,241667
      meia corda h = √(r1² − a1²) = √(0,16 − 0,128403) = √0,031597 = 0,177756 → corda 0,355512 m
      (conferência pelo círculo 2: r2² − a2² = 0,09 − 0,058403 = 0,031597, igual)
      lente A = r1²·acos(a1/r1) + r2²·acos(a2/r2) − d·h
              = 0,16·acos(0,895833) + 0,09·acos(0,805556) − 0,6·0,177756
              = 0,16·0,460496 + 0,09·0,634184 − 0,106654
              = 0,073679 + 0,057077 − 0,106654 = 0,024102 m².
   Sem contato (d >= r1 + r2): corda 0 e lente 0. Um círculo dentro do outro: erro.

4) Áreas em planta (concreto sem contar a sobreposição duas vezes — 8.24):
   seção D 0,60: π·0,60²/4 = π·0,09 = 0,282743 m².
   ESPACADA D 0,60, s 1,00: por metro = 0,282743/1,00 = 0,282743 m²/m.
   SECANTE D = Dp = 0,60, s 0,45: período 2s = 0,90 m com 1 secundária + 1 primária − 2 lentes:
      (2·0,282743 − 2·0,040798)/0,90 = (0,565487 − 0,081596)/0,90 = 0,537657 m²/m.
   SECANTE D 0,80, Dp 0,60, s 0,60: (0,502655 + 0,282743 − 2·0,024102)/1,20
      = (0,785398 − 0,048204)/1,20 = 0,614328 m²/m.
   Trecho SECANTE L 9,00, s 0,45, D 0,60 (21 estacas, 20 lentes):
      21·0,282743 − 20·0,040798 = 5,937610 − 0,815961 = 5,121649 m².

5) Largura de cálculo por estaca armada (D-68, D-70), com o s REAL do trecho:
   ESPACADA D 0,60, s 1,00 → ativo 1,00, passivo 0,60 (D, sem ganho 3D);
   ESPACADA L 10,30 → ativo 0,93636 (s ajustado), passivo 0,60;
   JUSTAPOSTA s 0,62 em L 6,20 (L/s = 10 exato) → 0,62 / 0,62;
   SECANTE s 0,45 em L 9,00 → 2·0,45 = 0,90 nos dois lados.
   Vão livre ESPACADA: s − D = 1,00 − 0,60 = 0,40; folga JUSTAPOSTA 0,62 − 0,60 = 0,02.

6) Canto (D-82): polilinha aberta (0;0) → (10;0) → (10;6) → (13;10) do exemplo, T1 e T2 CORTINA
   ESPACADA s 1,00, T3 continua L-INT:
      T1: 11 estacas, T2: L 6 → 6 vãos → 7 estacas; canto (10;0) comum → 11 + 7 − 1 = 17 estacas.
      Numeração: P1 (0;0) … P11 (10;0) no T1; P12 (10;1) … P17 (10;6) no T2; P11 nos dois.
      Vértice (10;6): T2 (cortina) encontra T3 (muro em L) → aviso, sem estaca compartilhada.
      Área total em planta = 17·0,282743 = 4,806637 m².
   Polilinha FECHADA (0;0) (10;0) (10;6) (0;6), os 4 trechos CORTINA s 1,00:
      11 + 7 + 11 + 7 = 36 estacas por trecho − 4 cantos = 32 = perímetro 32/1,00 ✓.
      P1 em (0;0) é também a última estaca do último trecho (fechamento).

7) Canto agudo: (0;0) → (10;0) → (0;2), D 0,60, s 1,00. T2: L = √(100 + 4) = 10,198 → 11 vãos,
   s_real = 0,92709. 1ª estaca do T2 após o canto: (10;0) + 0,92709·(−0,98058; 0,19612)
   = (9,0909; 0,18182); penúltima do T1 em (9;0): distância √(0,0909² + 0,18182²) = 0,2033 m
   < D = 0,60 → aviso de estacas que se cortam no canto.

8) Espaçamento ajustado que muda o tipo (D-85): JUSTAPOSTA D 0,60, s 0,62, L 10,00 → teto(16,13)
   = 17 vãos → s_real = 0,58824 < D → aviso (as estacas passariam a se cortar).

9) Vizinha DENTRO da estaca de canto (D-85, hip. 3 e 4): exemplo com T1 SECANTE D 0,60, s 0,45
   (L 10 → 24 vãos de 0,41667, 25 estacas P1…P25) e T2 ESPACADA D 1,50, s 2,00 (L 6 → 3 vãos de
   2,00, 4 estacas); canto (10;0) = P25 com o maior D = 1,50 → 25 + 4 − 1 = 28 estacas.
   P24 (primária D 0,60) a d = 0,41667 de P25: |r1 − r2| = 0,75 − 0,30 = 0,45 >= d → P24 inteira
   dentro de P25: interseção = π·0,30² = 0,282743 m² (o círculo menor), com aviso.
   Áreas: 24·0,282743 + 4·(π·1,50²/4 = 1,767146) = 6,785840 + 7,068583 = 13,854424 m².
   Lentes T1 (P1–P2 … P23–P24, 23 pares, r 0,30, d 0,41667):
      acos(0,41667/0,60) = acos(0,694444) = 0,803150; 0,18·0,803150 = 0,144567;
      √(0,36 − 0,173611) = √0,186389 = 0,431728; 0,208333·0,431728 = 0,089943;
      lente = 0,144567 − 0,089943 = 0,054624 → 23·0,054624 = 1,256352.
   Lentes T2: P25–P26 a 2,00 >= 0,75 + 0,75 → 0.
   Área total = 13,854424 − 1,256352 − 0,282743 = 12,315329 m².
"""
import math

import pytest

from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import geometria as G

REL = 1e-4


def _cortina(**kw):
    c = P.new_cortina()
    c.update(kw)
    return c


def _proj(vertices, closed, tipologias, **cortina):
    """Projeto com a polilinha dada e um trecho por segmento; `tipologias` por trecho."""
    p = P.example()
    p['alignment'] = dict(vertices=[dict(x=float(x), y=float(y)) for x, y in vertices], closed=closed)
    segs = []
    for k, tip in enumerate(tipologias):
        s = P.new_segment(f'T{k + 1}')
        s['typology'] = tip
        s['cortina'].update(cortina)
        segs.append(s)
    p['segments'] = segs
    return P.validate(p)


# ----------------------------------------------------------------------------- distribuição (D-82)
def test_distribuicao_exata():
    d = G.distribuir(10.0, 1.0, 'ESPACADA')
    assert d['n_vaos'] == 10 and d['n'] == 11
    assert d['s'] == pytest.approx(1.0, rel=REL)
    assert d['estacoes'] == pytest.approx([float(k) for k in range(11)], rel=REL, abs=1e-9)


def test_distribuicao_ajustada_para_baixo():
    d = G.distribuir(10.30, 1.0, 'ESPACADA')
    assert d['n_vaos'] == 11 and d['n'] == 12
    assert d['s'] == pytest.approx(0.93636, rel=REL)
    assert d['estacoes'][-1] == pytest.approx(10.30, rel=REL)
    assert d['s'] <= 1.0


def test_distribuicao_secante_par_com_secundarias_nas_pontas():
    d = G.distribuir(9.0, 0.45, 'SECANTE')
    assert d['n_vaos'] == 20 and d['n'] == 21
    assert d['s'] == pytest.approx(0.45, rel=REL)
    tipos = G.tipos_estacas(d['n'], 'SECANTE')
    assert tipos[0] == tipos[-1] == 'secundaria'
    assert tipos.count('secundaria') == 11 and tipos.count('primaria') == 10
    assert all(tipos[k] == ('secundaria' if k % 2 == 0 else 'primaria') for k in range(21))

    d = G.distribuir(10.0, 0.45, 'SECANTE')
    assert d['n_vaos'] == 24 and d['n'] == 25
    assert d['s'] == pytest.approx(0.41667, rel=REL)
    tipos = G.tipos_estacas(d['n'], 'SECANTE')
    assert tipos.count('secundaria') == 13 and tipos.count('primaria') == 12


def test_tipos_nao_secante_todas_armadas():
    assert G.tipos_estacas(5, 'ESPACADA') == ['armada'] * 5
    assert G.tipos_estacas(3, 'JUSTAPOSTA') == ['armada'] * 3


def test_distribuicao_recusa_dados_invalidos():
    with pytest.raises(ValueError):
        G.distribuir(0.0, 1.0, 'ESPACADA')
    with pytest.raises(ValueError):
        G.distribuir(10.0, 0.0, 'ESPACADA')


# ----------------------------------------------------------------------------- lente, corda, áreas
def test_lente_e_corda_raios_iguais():
    assert G.area_lente(0.30, 0.30, 0.45) == pytest.approx(0.040798, rel=REL)
    assert G.corda_comum(0.30, 0.30, 0.45) == pytest.approx(0.396863, rel=REL)
    assert G.sobreposicao(0.60, 0.60, 0.45) == pytest.approx(0.15, rel=REL)


def test_lente_e_corda_raios_diferentes():
    assert G.corda_comum(0.40, 0.30, 0.60) == pytest.approx(0.355512, rel=REL)
    assert G.corda_comum(0.30, 0.40, 0.60) == pytest.approx(0.355512, rel=REL)   # simetria
    assert G.area_lente(0.40, 0.30, 0.60) == pytest.approx(0.024102, rel=REL)
    assert G.area_lente(0.30, 0.40, 0.60) == pytest.approx(0.024102, rel=REL)
    assert G.sobreposicao(0.80, 0.60, 0.60) == pytest.approx(0.10, rel=REL)


def test_sem_contato_e_contido():
    assert G.area_lente(0.30, 0.30, 0.60) == 0.0           # tangentes
    assert G.corda_comum(0.30, 0.30, 0.70) == 0.0          # afastados
    with pytest.raises(ValueError):
        G.area_lente(0.40, 0.10, 0.20)                     # um dentro do outro


def test_area_secao_e_por_metro():
    assert G.area_secao(0.60) == pytest.approx(0.282743, rel=REL)
    assert G.area_liquida_por_metro(_cortina(tipo='ESPACADA', D=0.60), 1.00) == pytest.approx(0.282743, rel=REL)
    assert G.area_liquida_por_metro(_cortina(tipo='SECANTE', D=0.60), 0.45) == pytest.approx(0.537657, rel=REL)
    assert G.area_liquida_por_metro(_cortina(tipo='SECANTE', D=0.80, D_primaria=0.60), 0.60) == \
        pytest.approx(0.614328, rel=REL)


# ----------------------------------------------------------------------------- largura de cálculo
def test_largura_calculo():
    assert G.largura_calculo(_cortina(tipo='ESPACADA', D=0.60), 1.00) == pytest.approx(
        dict(ativo=1.00, passivo=0.60), rel=REL)
    assert G.largura_calculo(_cortina(tipo='ESPACADA', D=0.60), 0.93636) == pytest.approx(
        dict(ativo=0.93636, passivo=0.60), rel=REL)
    assert G.largura_calculo(_cortina(tipo='JUSTAPOSTA', D=0.60, s=0.62), 0.62) == pytest.approx(
        dict(ativo=0.62, passivo=0.62), rel=REL)
    assert G.largura_calculo(_cortina(tipo='SECANTE', D=0.60, s=0.45), 0.45) == pytest.approx(
        dict(ativo=0.90, passivo=0.90), rel=REL)


# ----------------------------------------------------------------------------- trecho
def test_trecho_espacado_ajustado():
    p = _proj([(0, 0), (10.30, 0)], False, ['CORTINA'], tipo='ESPACADA', D=0.60, s=1.00)
    g = G.geometria_trecho(p, 0)
    assert g['n'] == 12 and g['s'] == pytest.approx(0.93636, rel=REL)
    assert g['s_informado'] == 1.00
    assert g['largura'] == pytest.approx(dict(ativo=0.93636, passivo=0.60), rel=REL)
    assert g['vao_livre'] == pytest.approx(0.93636 - 0.60, rel=REL)
    assert g['n_armadas'] == 12 and g['n_primarias'] == 0
    assert g['avisos'] == []


def test_trecho_coordenadas_e_estacoes():
    p = _proj([(10, 0), (10, 6)], False, ['CORTINA'], tipo='ESPACADA', D=0.60, s=1.00)
    g = G.geometria_trecho(p, 0)
    assert g['n'] == 7
    for k, e in enumerate(g['estacas']):
        assert e['t'] == pytest.approx(k, abs=1e-9)
        assert (e['x'], e['y']) == pytest.approx((10.0, float(k)), abs=1e-9)
        assert e['tipo'] == 'armada' and e['armada'] and e['D'] == 0.60


def test_trecho_secante_completo():
    p = _proj([(0, 0), (9, 0)], False, ['CORTINA'], tipo='SECANTE', D=0.60, s=0.45)
    g = G.geometria_trecho(p, 0)
    assert g['n'] == 21 and g['n_armadas'] == 11 and g['n_primarias'] == 10
    assert g['largura'] == pytest.approx(dict(ativo=0.90, passivo=0.90), rel=REL)
    assert g['sobreposicao'] == pytest.approx(0.15, rel=REL)
    assert g['espessura_junta'] == pytest.approx(0.396863, rel=REL)
    assert g['area_lente'] == pytest.approx(0.040798, rel=REL)
    assert g['area_planta'] == pytest.approx(5.121649, rel=REL)
    assert g['area_por_metro'] == pytest.approx(0.537657, rel=REL)
    assert g['estacas'][0]['tipo'] == g['estacas'][-1]['tipo'] == 'secundaria'
    assert g['estacas'][1]['tipo'] == 'primaria' and not g['estacas'][1]['armada']


def test_trecho_secante_diametros_diferentes():
    p = _proj([(0, 0), (6, 0)], False, ['CORTINA'], tipo='SECANTE', D=0.80, D_primaria=0.60, s=0.60,
              viga=dict(P.new_cortina()['viga'], b=1.0))
    g = G.geometria_trecho(p, 0)
    # L/(2s) = 5 exato → 10 vãos, s 0,60, 11 estacas
    assert g['n'] == 11 and g['s'] == pytest.approx(0.60, rel=REL)
    assert [e['D'] for e in g['estacas'][:3]] == [0.80, 0.60, 0.80]
    assert g['sobreposicao'] == pytest.approx(0.10, rel=REL)
    assert g['espessura_junta'] == pytest.approx(0.355512, rel=REL)
    assert g['area_lente'] == pytest.approx(0.024102, rel=REL)


def test_trecho_justaposta_folga_e_aviso_do_ajuste():
    p = _proj([(0, 0), (6.2, 0)], False, ['CORTINA'], tipo='JUSTAPOSTA', D=0.60, s=0.62)
    g = G.geometria_trecho(p, 0)
    assert g['folga'] == pytest.approx(0.02, rel=REL)
    assert g['avisos'] == []
    p = _proj([(0, 0), (10, 0)], False, ['CORTINA'], tipo='JUSTAPOSTA', D=0.60, s=0.62)
    g = G.geometria_trecho(p, 0)
    assert g['n_vaos'] == 17 and g['s'] == pytest.approx(0.58824, rel=REL)
    assert any('justapost' in a.lower() for a in g['avisos'])


def test_trecho_nao_cortina_recusado():
    p = P.validate(P.example())
    with pytest.raises(ValueError):
        G.geometria_trecho(p, 0)


# ----------------------------------------------------------------------------- projeto e cantos
def test_canto_aberto_e_encontro_com_muro():
    p = P.example()
    for s in p['segments'][:2]:
        s['typology'] = 'CORTINA'
    p = P.validate(p)
    pl = G.planta_cortina(p)
    assert len(pl['estacas']) == 17
    rot = {e['rotulo']: e for e in pl['estacas']}
    assert (rot['P1']['x'], rot['P1']['y']) == pytest.approx((0, 0), abs=1e-9)
    assert (rot['P11']['x'], rot['P11']['y']) == pytest.approx((10, 0), abs=1e-9)
    assert (rot['P12']['x'], rot['P12']['y']) == pytest.approx((10, 1), abs=1e-9)
    assert (rot['P17']['x'], rot['P17']['y']) == pytest.approx((10, 6), abs=1e-9)
    assert sorted(rot['P11']['trechos']) == [0, 1]
    assert pl['trechos'][0] == list(range(1, 12))
    assert pl['trechos'][1] == list(range(11, 18))
    assert 2 not in pl['trechos']
    assert pl['area_planta'] == pytest.approx(4.806637, rel=REL)
    avisos = ' '.join(pl['avisos']).lower()
    assert 'muro em l' in avisos and 't3' in avisos


def test_canto_polilinha_fechada():
    p = _proj([(0, 0), (10, 0), (10, 6), (0, 6)], True, ['CORTINA'] * 4, tipo='ESPACADA', D=0.60, s=1.00)
    pl = G.planta_cortina(p)
    assert len(pl['estacas']) == 32
    assert pl['trechos'][3][-1] == 1 == pl['trechos'][0][0]
    rot = {e['rotulo']: e for e in pl['estacas']}
    assert sorted(rot['P1']['trechos']) == [0, 3]
    assert len({(round(e['x'], 6), round(e['y'], 6)) for e in pl['estacas']}) == 32
    assert pl['avisos'] == []


def test_canto_agudo_avisa_estacas_que_se_cortam():
    p = _proj([(0, 0), (10, 0), (0, 2)], False, ['CORTINA'] * 2, tipo='ESPACADA', D=0.60, s=1.00)
    pl = G.planta_cortina(p)
    assert any('se cortam' in a for a in pl['avisos'])
    g = G.geometria_trecho(p, 1)
    assert g['s'] == pytest.approx(math.hypot(10, 2) / 11, rel=REL)
    assert (g['estacas'][1]['x'], g['estacas'][1]['y']) == pytest.approx((9.0909, 0.18182), abs=1e-4)


def test_canto_tipos_ou_diametros_diferentes():
    p = P.example()
    p['segments'][0]['typology'] = 'CORTINA'
    p['segments'][0]['cortina'].update(tipo='SECANTE', D=0.60, s=0.45)
    p['segments'][1]['typology'] = 'CORTINA'
    p['segments'][1]['cortina'].update(tipo='ESPACADA', D=0.80, s=1.20,
                                       viga=dict(P.new_cortina()['viga'], b=1.0))
    p = P.validate(p)
    pl = G.planta_cortina(p)
    canto = [e for e in pl['estacas'] if len(e['trechos']) == 2]
    assert len(canto) == 1
    assert canto[0]['D'] == 0.80 and canto[0]['armada']
    assert any('diâmetro' in a for a in pl['avisos'])


def test_canto_vizinha_dentro_da_estaca_de_canto():
    p = P.example()
    p['segments'][0]['typology'] = 'CORTINA'
    p['segments'][0]['cortina'].update(tipo='SECANTE', D=0.60, s=0.45)
    p['segments'][1]['typology'] = 'CORTINA'
    p['segments'][1]['cortina'].update(tipo='ESPACADA', D=1.50, s=2.00,
                                       viga=dict(P.new_cortina()['viga'], b=1.70))
    p = P.validate(p)
    pl = G.planta_cortina(p)                     # não pode levantar ValueError
    assert len(pl['estacas']) == 28
    rot = {e['rotulo']: e for e in pl['estacas']}
    assert rot['P25']['D'] == 1.50 and sorted(rot['P25']['trechos']) == [0, 1]
    assert pl['area_planta'] == pytest.approx(12.315329, rel=REL)
    assert any('P24' in a and 'dentro' in a and 'P25' in a for a in pl['avisos'])
    with pytest.raises(ValueError):              # a função pura continua recusando
        G.area_lente(0.30, 0.75, 10 / 24)

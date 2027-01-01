"""MET.22b: as chapas de nó típicas dos contraventamentos e o corte das barras das tesouras na fabricação."""
import copy
import math

import numpy as np
import pytest

from estructo.aco import fabricacao as fb
from estructo.aco import nos_tipicos as nt
from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_nos as mn
from estructo.modelo import Criterio
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import perfis_metalicos as pf
from tests.test_macros_metalicas_met20d import _completo, _galpao, _tesoura


def _com(p, e, chave, valor):
    chave = "metalicas_detalhe_" + chave
    return [c for c in p.criterios if c.chave != chave] + [Criterio(chave, valor, "edifício", e.id)]


@pytest.fixture(scope="module")
def obra():
    p, e, *_ = _completo()
    return p, e, fb.fabricacao(e, p.criterios)


def _marca(f, nome):
    return next(m for m in f.marcas if m.marca == nome)


def _vertices(c) -> np.ndarray:
    """mm, no edifício, os cantos da barra cortada."""
    from estructo.aco.conjuntos_soldados import faces_do_perfil
    return np.array([c.ponto(*q) for fa in faces_do_perfil(c) for q in fa], float)


# --- a tesoura -------------------------------------------------------------------------------------------------------
def test_barras_da_alma_cortadas_na_face_dos_banzos(obra):
    """Tesoura de 12 m, 0,50 m no apoio e 10 % de inclinação, painéis de 1,50 m, banzos U 150 (75 mm do eixo até a face). À mão:
    o eixo do montante tem h - 75 - 75/cos α; a ponta mais comprida, mais meia largura · tg α (50,8 da cantoneira, 152 do W 150 × 22,5)."""
    _p, _e, f = obra
    x = _marca(f, "TS.1").peca
    corte = {k: round(c.comprimento, 1) for k, c in x.perfis}
    tg = 0.1
    cos = 1 / math.sqrt(1 + tg ** 2)
    for i, (h, larg) in enumerate(((500, 152.0), (650, 50.8), (800, 50.8), (950, 50.8), (1100, 50.8))):
        assert corte[f"M{i + 1}"] == pytest.approx(h - 75 - 75 / cos + larg / 2 * tg, abs=0.5)
    # a diagonal D4, do nó superior (4,5; 0,95) ao inferior (6; 0): em cada ponta desconta 75/sen do ângulo com o banzo e soma 25,4/tg dele
    embaixo = math.atan(950 / 1500)
    em_cima = embaixo + math.atan(tg)
    livre = math.hypot(1500, 950) - 75 / math.sin(embaixo) - 75 / math.sin(em_cima) + 25.4 / math.tan(embaixo) + 25.4 / math.tan(em_cima)
    assert corte["D4"] == pytest.approx(livre, abs=0.5) and livre == pytest.approx(1586, abs=0.5)
    # os banzos não mudam: 6 m de vão com 10 %, e 12 m
    assert corte["BS1"] == pytest.approx(6000 / cos, abs=0.1) and corte["BI1"] == pytest.approx(12000, abs=0.1)


def _de_banzos_paralelos(trelicado, altura, onde):
    p, e = _galpao()
    _tesoura(e, contorno=cj.PARALELOS, trelicado=trelicado, altura=altura)
    f = fb.fabricacao(e, _com(p, e, "no_trelica", onde))
    return {b.id: b for b in e.barras_metalicas}, f, _marca(f, "TS.1").peca


def test_diagonal_do_k_cortada_na_face_do_montante():
    """Painel de 1,50 m e 1,20 m de altura: a diagonal vai do meio do montante, a 0,60 m, ao nó do banzo, com tg θ = 0,6/1,5. Desconta 75/sen θ no banzo
    U 150 e 76/cos θ no montante W 150 × 22,5 (152 de largura), e soma meia aba da cantoneira de 50,8 em cada corte: 25,4/tg θ e 25,4·tg θ."""
    _m, f, x = _de_banzos_paralelos("K", 1.2, nt.NO_BANZO)
    o = math.atan(0.6 / 1.5)
    a_mao = math.hypot(1500, 600) - 75 / math.sin(o) - 76 / math.cos(o) + 25.4 / math.tan(o) + 25.4 * math.tan(o)
    corte = {k: c.comprimento for k, c in x.perfis}
    assert corte["D1"] == pytest.approx(corte["D2"]) and corte["D1"] == pytest.approx(a_mao, abs=0.5) and a_mao == pytest.approx(1405.4, abs=0.1)
    assert not any("sem a chapa" in a for a in f.avisos)


def test_no_do_meio_do_k_na_cantoneira_leva_chapa_encostada_no_montante():
    """No montante de cantoneira de 50,8 × 4,76, a 25,4 mm do eixo à borda, as duas diagonais se cruzariam. A chapa encosta na aba dele, por dentro à
    direita (4,76 da borda) e por fora à esquerda; com chapa em todos os nós, o montante fica de lado nela, que o atravessa até a outra borda."""
    meio = 1500 * np.arange(1, 8)
    _m, _f, x = _de_banzos_paralelos("K", 1.2, nt.NO_BANZO)
    faixas = sorted((v[:, 0].min(), v[:, 0].max()) for v in map(_pontos, x.chapas))
    assert len(faixas) == 6                                  # M2 a M4 e M6 a M8; no M5 nenhuma diagonal chega ao meio
    assert [f[0] for f in faixas[:3]] == pytest.approx(meio[:3] - 25.4 + 4.76, abs=0.1)
    assert [f[1] for f in faixas[3:]] == pytest.approx(meio[4:] - 25.4, abs=0.1)
    m, _f, x = _de_banzos_paralelos("K", 1.2, nt.EM_TODOS)
    for c in (c for _k, c in x.perfis if m[c.elemento_id].funcao == "Montante" and 0 < m[c.elemento_id].inicio[0] < 12 and m[c.elemento_id].inicio[0] != 6):
        v = _vertices(c)
        no_no = [q for q in map(_pontos, x.chapas) if abs(q[:, 2].mean() - 6600) < 50 and q[:, 0].min() < v[:, 0].min() + 0.1 and q[:, 0].max() > v[:, 0].max() - 0.1]
        assert len(no_no) == 1
        y = no_no[0][:, 1]
        assert min(abs(v[:, 1].min() - y.max()), abs(v[:, 1].max() - y.min())) < 0.1               # face com face


def _pontos(c) -> np.ndarray:
    """mm, no edifício, os cantos das duas faces da chapa."""
    return np.concatenate(c.faces)


@pytest.mark.parametrize("altura", [0.5, 1.2])
@pytest.mark.parametrize("onde", [nt.NO_BANZO, nt.EM_TODOS])
def test_diagonais_do_x_uma_de_cada_lado_da_tesoura(altura, onde):
    """Cada par encosta no plano da tesoura (y = 0) pelos dois lados ou, com chapa em alguma ponta, deixa entre si a espessura dela."""
    m, f, x = _de_banzos_paralelos("X", altura, onde)
    ds = [_vertices(c)[:, 1] for _k, c in x.perfis if m[c.elemento_id].funcao == "Diagonal"]
    assert x.cruzadas and len(ds) == 16
    for a, b in zip(ds[::2], ds[1::2]):
        a, b = sorted((a, b), key=np.mean)
        assert a.max() <= 0.01 and b.min() >= -0.01
        assert min(abs(b.min() - a.max() - t) for t in (0.0, 9.525)) < 0.05
    assert not any("sem a chapa" in a or "se cruzam" in a for a in f.avisos)


@pytest.mark.parametrize("trelicado, altura, painel", [("K", 0.45, 1.5), ("K", 0.4, 1.0), ("Warren", 2.5, 1.0)])
def test_barra_com_uma_ponta_sem_no_nao_entorta(trelicado, altura, painel):
    """Onde a chapa não cabe numa das pontas, ela acompanha o deslocamento da outra: a barra continua paralela à do modelo."""
    p, e = _galpao()
    _tesoura(e, contorno=cj.PARALELOS, trelicado=trelicado, altura=altura, painel=painel)
    m = {b.id: b for b in e.barras_metalicas}
    f = fb.fabricacao(e, p.criterios)
    assert any("sem a chapa de nó típica" in a for a in f.avisos)
    for _k, c in _marca(f, "TS.1").peca.perfis:
        d = np.subtract(m[c.elemento_id].fim, m[c.elemento_id].inicio)
        assert abs(float(np.array(c.origem[1]) @ d) / np.linalg.norm(d)) == pytest.approx(1.0, abs=1e-6)


def _dentro(c, X) -> np.ndarray:
    """Dos pontos `X` (mm), quais estão no aço da barra cortada, a mais de 0,5 mm da face. Sem a conta do código: a seção e os dois cortes."""
    from shapely import contains_xy
    from shapely.geometry import Polygon
    from estructo.modelo import perfis_metalicos as pf
    q = (X - np.array(c.origem[0], float)) @ np.array(c.origem[1:], float).T
    secao = Polygon([(1000 * u, 1000 * v) for u, v in pf.contorno(pf.perfil(c.perfil))]).buffer(-0.5)
    return contains_xy(secao, q[:, 1], q[:, 2]) & _entre_os_cortes(c, q)


def _entre_os_cortes(c, q) -> np.ndarray:
    from estructo.modelo import perfis_metalicos as pf
    secao = 1000 * np.array(pf.contorno(pf.perfil(c.perfil)), float)
    ok = np.ones(len(q), bool)
    for k, s in enumerate((c.s0, c.s1)):
        n = c.pontas[k] if c.pontas else ()
        g = -np.array(n[1:], float) / n[0] if n else np.zeros(2)
        limite = s + q[:, 1:] @ g - ((secao @ g).min() if k == 0 else (secao @ g).max())
        ok &= (q[:, 0] > limite + 0.5) if k == 0 else (q[:, 0] < limite - 0.5)
    return ok


def _amostra(c) -> np.ndarray:
    """mm, no edifício, pontos no aço da barra a cada 6 mm ao longo dela e 2 mm na seção."""
    from shapely import contains_xy
    from shapely.geometry import Polygon
    from estructo.modelo import perfis_metalicos as pf
    secao = Polygon([(1000 * u, 1000 * v) for u, v in pf.contorno(pf.perfil(c.perfil))]).buffer(-0.5)
    x0, y0, x1, y1 = secao.bounds
    uv = np.array([(x, y) for x in np.arange(x0, x1, 2.0) for y in np.arange(y0, y1, 2.0)])
    uv = uv[contains_xy(secao, uv[:, 0], uv[:, 1])]
    s = np.arange(c.s0, c.s1, 6.0)
    q = np.column_stack([np.repeat(s, len(uv)), np.tile(uv, (len(s), 1))])
    q = q[_entre_os_cortes(c, q)]
    return np.array(c.origem[0], float) + q @ np.array(c.origem[1:], float)


@pytest.mark.parametrize("trelicado, altura", [("K", 0.5), ("K", 1.2), ("K", 2.0), ("K", 3.0), ("X", 1.2), ("X", 2.0)])
@pytest.mark.parametrize("onde", [nt.NO_BANZO, nt.EM_TODOS])
def test_barras_da_tesoura_nao_se_atravessam(trelicado, altura, onde):
    import itertools
    _m, _f, x = _de_banzos_paralelos(trelicado, altura, onde)
    barras = [(k, c, _vertices(c)) for k, c in x.perfis]
    batem = []
    for (ka, a, va), (kb, b, vb) in itertools.combinations(barras, 2):
        if (va.max(0) > vb.min(0) + 0.5).all() and (vb.max(0) > va.min(0) + 0.5).all():
            fina = a if a.comprimento * np.ptp(va[:, 1]) < b.comprimento * np.ptp(vb[:, 1]) else b
            if _dentro(b if fina is a else a, _amostra(fina)).any():
                batem.append((ka, kb))
    assert batem == []


def test_montante_da_ponta_do_k_encosta_na_chapa_do_meio():
    """Tesoura em K de 2 m com chapa em todos os nós: o W 150 da ponta sai do plano, e a chapa do meio passa por trás dele de borda a borda."""
    _m, _f, x = _de_banzos_paralelos("K", 2.0, nt.EM_TODOS)
    corte = dict(x.perfis)
    for k, eixo in (("M1", 0.0), ("M9", 12000.0)):
        v = _vertices(corte[k])
        meio = next(q for q in map(_pontos, x.chapas) if abs(q[:, 2].mean() - 7000) < 50 and q[:, 0].min() < eixo + 76 and q[:, 0].max() > eixo - 76)
        assert meio[:, 0].min() < v[:, 0].min() + 0.1 and meio[:, 0].max() > v[:, 0].max() - 0.1
        assert min(abs(v[:, 1].min() - meio[:, 1].max()), abs(v[:, 1].max() - meio[:, 1].min())) < 0.1


def test_diagonal_quase_paralela_ao_banzo_fica_reta_e_sai_no_aviso():
    """Tesoura em K de 0,40 m: 0,20 em 1,50 m, 7,6°. A ponta no banzo fica no eixo do nó, com o motivo certo, e a barra não entorta."""
    m, f, x = _de_banzos_paralelos("K", 0.4, nt.NO_BANZO)
    assert any("corre quase paralela ao banzo" in a for a in f.avisos) and not any("não chega" in a for a in f.avisos)
    for _k, c in x.perfis:
        d = np.subtract(m[c.elemento_id].fim, m[c.elemento_id].inicio)
        assert abs(float(np.array(c.origem[1]) @ d) / np.linalg.norm(d)) == pytest.approx(1.0, abs=1e-6)


def test_diagonal_rasa_leva_chapa_no_banzo():
    """Tesoura em K de 0,50 m: 0,25 em 1,50 m, 9,5° com o banzo. O corte sairia no esquadro (abaixo de 17,5°), dentro dele."""
    m, f, x = _de_banzos_paralelos("K", 0.5, nt.NO_BANZO)
    assert not any("sem a chapa" in a for a in f.avisos)
    for _k, c in x.perfis:
        if m[c.elemento_id].funcao == "Diagonal":
            v = _vertices(c)[:, 2]
            assert v.min() > 6000 + 74.9 and v.max() < 6500 - 74.9


def test_peso_da_tesoura_e_o_das_barras_cortadas(obra):
    _p, _e, f = obra
    x = _marca(f, "TS.1").peca
    from estructo.modelo import perfis_metalicos as pf
    barras = sum(pf.perfil(c.perfil).massa * c.comprimento / 1000 for _k, c in x.perfis)
    assert x.peso == pytest.approx(barras + sum(c.chapa.peso for c in x.chapas))
    assert len(x.chapas) == 4                                # as do contraventamento da cobertura


@pytest.mark.parametrize("trelicado", ["Pratt", "Howe", "Warren", "X", "K"])
@pytest.mark.parametrize("onde", [nt.NO_BANZO, nt.EM_TODOS])
def test_barra_cortada_nao_fica_torta_nem_entra_no_banzo(trelicado, onde):
    p, e = _galpao()
    _tesoura(e, contorno=cj.PARALELOS, trelicado=trelicado, altura_apoio=1.0)
    f = fb.fabricacao(e, _com(p, e, "no_trelica", onde))
    modelo = {b.id: b for b in e.barras_metalicas}
    for m in f.marcas:
        if not isinstance(m.peca, fb.Trelica):
            continue
        z0, z1 = (min(b.inicio[2] for _k, b in m.peca.barras), max(b.fim[2] for _k, b in m.peca.barras))
        for _k, c in m.peca.perfis:
            b = modelo[c.elemento_id]
            d = np.array(b.fim, float) - np.array(b.inicio, float)
            assert abs(float(np.array(c.origem[1]) @ d) / np.linalg.norm(d)) == pytest.approx(1.0, abs=1e-6)          # paralela à do modelo
            if not b.funcao.startswith("Banzo") and not c.eixo_a_eixo:
                v = _vertices(c)
                assert v[:, 2].min() > 1000 * z0 + 74.9 and v[:, 2].max() < 1000 * z1 - 74.9


# --- os contraventamentos --------------------------------------------------------------------------------------------
def test_contraventamento_vertical_cabe_entre_os_pilares(obra):
    """O X entre os pilares, a 5 m um do outro e com 6 m de altura: √(5² + 6²) = 7,810 m de eixo a eixo."""
    _p, _e, f = obra
    m = _marca(f, "CV.1")
    c = m.peca
    assert m.quantidade == 4 and not c.eixo_a_eixo
    assert c.comprimento < math.hypot(5000, 6000) - 2 * 123 / (5000 / math.hypot(5000, 6000))          # as mesas do HP 250, a 123 mm do eixo
    v = _vertices(c)
    assert v[:, 1].min() > 123 + 9.9 and v[:, 1].max() < 5000 - 123 - 9.9                               # 10 mm de folga
    assert v[:, 2].max() < 6000 - 200                                                                   # sob a viga W 200
    assert v[:, 2].min() > 50 + 25                                                                      # em cima do grout e da chapa de base


def test_furos_da_ponta(obra):
    """Dois parafusos de 3/4" (19,05 mm): passo 3·d = 57,2, em múltiplo de 5 mm, 60; borda mínima da NBR 8800:2024, 6.3.11.1, 1,25·d = 24 na aba
    de 63,5 mm, com o furo no meio dela. E o do cruzamento, no meio do vão: (2,5; 2,9875) m no X dos pilares, que vai do topo da chapa de base, a 75 mm, ao eixo da W 200, a 5,90 m, e (3,0; 2,5) m em planta no da cobertura."""
    _p, _e, f = obra
    for nome, eixos, meio in (("CC.1", (0, 1), (3000, 2500)), ("CV.1", (1, 2), (2500, 2987.5))):
        c = _marca(f, nome).peca
        s = sorted(x.s for x in c.furos)
        assert len(s) == 5 and s[1] - s[0] == pytest.approx(60) and s[4] - s[3] == pytest.approx(60)
        assert s[0] >= 24 and c.comprimento - s[4] == pytest.approx(s[0], abs=0.01)
        q = sorted(c.furos, key=lambda x: x.s)[2]
        onde = c.ponto(q.s, q.u, q.v)
        assert [onde[i] for i in eixos] == pytest.approx(meio, abs=1.0)


def test_as_duas_barras_do_x_ficam_uma_de_cada_lado_da_chapa(obra):
    p, e, _f = obra
    cena = md.montar(e, p.criterios).cena
    for eixo in (0.0, 12000.0):
        ns = [n for n in mc.nos(cena) if n.tipo == mc.DE_BARRA and abs(n.ponto[0] - eixo) < 1 and n.apoio.elemento != fb.TRELICA]
        assert len(ns) == 4
        meios = {}
        for n in ns:
            v = n.vigas[0]
            meios.setdefault(id(v), []).append(float(np.mean([c.caixa[0][0] + c.caixa[1][0] for c in v.corpos]) / 2 - eixo))
        assert len(meios) == 2
        a, b = (x[0] for x in meios.values())
        assert a * b < 0                                     # em x, a normal do plano do X


def test_nos_iguais_dos_contraventamentos_tem_o_mesmo_nome(obra):
    """Cobertura: dois vãos, duas águas e quatro nós em cada X, 16 nós. As águas se espelham e os dois vãos se repetem: 4 nomes de 4."""
    p, e, _f = obra
    cena = md.montar(e, p.criterios).cena
    ns = [n for n in mc.nos(cena) if n.tipo == mc.DE_BARRA]
    na_cobertura = mn.tipos([n for n in ns if n.apoio.elemento == fb.TRELICA])
    assert [(t.quantidade, t.espelhados) for t in na_cobertura] == [(4, 2)] * 4
    no_pilar = mn.tipos([n for n in ns if n.apoio.elemento != fb.TRELICA])
    assert [t.quantidade for t in no_pilar] == [4, 4]        # os do pé e os do topo
    assert all(len(n.chapas) == 1 and len(n.parafusos) == 2 for n in ns)


def test_calco_no_cruzamento_do_x(obra):
    """Seis X no galpão, quatro na cobertura e dois entre os pilares: seis calços da espessura da chapa de nó e um parafuso em cada um."""
    p, e, f = obra
    cena = md.montar(e, p.criterios).cena
    ns = [n for n in mc.nos(cena) if n.tipo == mc.CRUZAMENTO]
    assert len(ns) == 6 and all(len(n.parafusos) == 1 and len(n.chapas) == 1 for n in ns)
    ts = mn.tipos(ns)
    assert sorted((t.quantidade, t.espelhados) for t in ts) == [(2, 0), (4, 2)]
    # no X entre os pilares, as faces das duas cantoneiras encostam nas do calço, uma de cada lado
    no = next(n for n in ns if abs(n.ponto[2] - 2987.5) < 1)
    c = no.chapas[0]
    assert c.caixa[1][0] - c.caixa[0][0] == pytest.approx(9.5, abs=0.03)
    faixas = sorted((float(q.caixa[0][0]), float(q.caixa[1][0])) for q in no.vigas)
    assert len(faixas) == 2 and faixas[0][1] == pytest.approx(c.caixa[0][0], abs=0.01) and faixas[1][0] == pytest.approx(c.caixa[1][0], abs=0.01)


def test_pilar_com_chapa_de_no_continua_com_a_base(obra):
    p, e, f = obra
    cena = md.montar(e, p.criterios).cena
    assert sum(any(p.prefixo == fb.BASE for p in x.partes) for x in f.absorvidos) == 4 and len(cena.chumbadores) == 8 * 4


# --- o modelo e os critérios -----------------------------------------------------------------------------------------
def test_a_fabricacao_nao_muda_o_modelo(obra):
    p, _e, _f = obra
    e = copy.deepcopy(p.edificios[0])
    antes = copy.deepcopy(e)
    fb.fabricacao(e, p.criterios)
    for campo in ("barras_metalicas", "ligacoes_metalicas", "pilares", "chapas_metalicas", "parafusos_metalicos", "soldas_metalicas"):
        assert getattr(e, campo, None) == getattr(antes, campo, None)


def test_contraventamento_vai_para_o_corte_cnc(obra):
    from estructo.aplicacoes import exportar_cnc as ec
    p, e, f = obra
    xs = {x.marca: x for x in ec.linhas(e, p.criterios, f)}
    assert xs["CV.1"].peca.comprimento == pytest.approx(_marca(f, "CV.1").peca.comprimento, abs=0.05) and len(xs["CV.1"].peca.furos) == 5
    assert xs["ch1"].quantidade == 4 and len(xs["ch1"].peca.furos) == 2
    assert xs["TS.1"].peca is None and ec.TRELICA in xs["TS.1"].avisos


def test_ponta_sem_lugar_para_a_chapa_sai_no_aviso(monkeypatch):
    """No galpão da MET.21b o X de baixo chega na chapa de base: se a chapa bate no chumbador, a ponta fica no eixo; e o tubo é soldado na chapa, sem
    parafuso."""
    from estructo.aco import base_do_no as bn
    monkeypatch.setattr(bn, "bate", lambda *_a: True)
    from tools.bench.capturar_met21b import galpao
    p, e = galpao()
    f = fb.fabricacao(e, p.criterios)
    assert any(a.startswith("sem a chapa de nó típica") and "B12, B13, B16, B17" in a for a in f.avisos)
    de_cima = [m.peca for m in f.barras if m.peca.funcao == "Contraventamento" and not m.peca.eixo_a_eixo]
    assert sum(m.quantidade for m in f.barras if m.peca in de_cima) == 2 + 2 * 2 and not any(getattr(c, "furos", ()) for c in de_cima)            # num X, um tubo inteiro e as metades do outro (MET.22b7)


def test_contraventamento_em_tubo_tem_nome_e_solda_de_obra():
    """Os quatro X de tubo do galpão da MET.21b: o nó de cima e os da coluna, com o do pé, levam «DET.», com a solda dos dois lados da chapa no tubo rasgado.
    Em P2 e P5 a viga continua para o outro lado, e a ligação dela entra em volta do nó de cima, que não é igual ao de P1 e P4."""
    from tools.bench.capturar_met21b import galpao
    p, e = galpao()
    cena = md.montar(e, p.criterios).cena
    ns = [n for n in mc.nos(cena) if n.tipo == mc.DE_BARRA]
    ts = mn.tipos(ns)
    assert [t.quantidade for t in ts] == [4, 2, 2, 2, 2] and all(t.nome.startswith("DET. ") for t in ts)
    quadro = [linha for t in ts for linha in mn.linhas_do_quadro([t])]
    assert all("Solda de obra" in linha and "Contraventamento" in linha for linha in quadro)
    textos = {str(x) for d in md.documentos(e, p.criterios)[0] for x in _textos(d)}
    # o cobrimento de solda do tubo: o diâmetro de 88,9, em múltiplo de 5 mm; a perna é a parede, 3 mm
    assert "TUBO RASGADO" in textos and "3 mm, 4 CORDÕES DE 90" in textos


def test_tubos_que_se_cruzam_no_mesmo_plano_levam_a_chapa_passante():
    p, e, *_ = _completo()
    for b in e.barras_metalicas:
        if b.funcao == "Contraventamento":
            b.perfil = "TC 88,90 × 3,00"
    f = fb.fabricacao(e, p.criterios)
    assert not any(getattr(c, "furos", ()) for c in (m.peca for m in f.barras if m.peca.funcao == "Contraventamento"))
    assert not any(a.startswith("barras que se cruzam, com o cruzamento a detalhar à parte") for a in f.avisos)


def _do_x_dos_pilares(e):
    return [b for b in e.barras_metalicas if b.funcao == "Contraventamento" and b.inicio[0] == b.fim[0] == 0.0]


def _aviso_do_cruzamento(p, e) -> str:
    return next((a for a in fb.fabricacao(e, p.criterios).avisos if a.startswith("barras que se cruzam,")), "")


def test_x_com_uma_ponta_presa_pelo_projetista_sai_no_aviso():
    """A barra lançada fica onde o projetista a pôs, sem calço no meio: as duas barras do X vão para o aviso, e só elas."""
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lm
    p, e, *_ = _completo()
    a, b = _do_x_dos_pilares(e)
    topo = max(a.inicio, a.fim, key=lambda q: q[2])
    pilar = next(x for x in e.pilares if (x.x, x.y) == tuple(topo[:2]))
    cm.aplicar(e, lm.lancar(e, [lm.LigacaoMetalica(tipo=lm.NO, pecas=[pilar.id, a.id])]))
    aviso = _aviso_do_cruzamento(p, e)
    assert a.nome in aviso and b.nome in aviso and aviso.count(", ") == 2


def test_barra_que_cruza_mais_de_uma_sai_no_aviso():
    from dataclasses import replace
    p, e, *_ = _completo()
    a, b = _do_x_dos_pilares(e)
    e.barras_metalicas.append(replace(a, id="terceira", nome="H1", inicio=(0.0, 0.0, 3.6), fim=(0.0, 5.0, 3.6)))
    aviso = _aviso_do_cruzamento(p, e)
    assert all(x in aviso for x in (a.nome, b.nome, "H1"))


def test_solda_do_tubo_lancada_vale_no_detalhe():
    """Perna de 8 mm e cordão de 200 lançados numa ponta: é o que o detalhe pede nela; nas outras, a perna mínima, 3 mm."""
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lm
    from estructo.modelo import pecas_soldadas as ps
    from tools.bench.capturar_met21b import galpao
    p, e = galpao()
    tubo = next(b for b in e.barras_metalicas if b.nome == "B14")
    pilar = next(x for x in e.pilares if (x.x, x.y) == (6.0, 0.0))
    dados = {"prender": lm.SOLDADA, "onde": ps.OBRA, "perna": 8.0, "cobre": 200.0}
    cm.aplicar(e, lm.lancar(e, [lm.LigacaoMetalica(tipo=lm.NO, pecas=[pilar.id, tubo.id], parametros=dados)]))
    soldas = md.montar(e, p.criterios).cena.soldas
    lancadas = [s for s in soldas if s.pecas[1].elemento_id == tubo.id and s.perna == 8.0]
    assert len(lancadas) == 2 and all(s.cobre == pytest.approx(200, abs=1) and s.de_obra for s in lancadas)
    assert {s.perna for s in soldas if s not in lancadas} == {3.0}


def test_chapas_dos_dois_lados_do_perfil_no_mesmo_plano():
    """Com deslocamento de 10 mm, as duas chapas de um montante com uma diagonal de cada lado se deslocam para o mesmo lado."""
    from dataclasses import replace
    from estructo.geometria import ligacoes_metalicas as gl
    from estructo.modelo import ligacoes_modelo as lm
    _p, e = _galpao()
    _tesoura(e, contorno=cj.PARALELOS, trelicado="Pratt", altura_apoio=0.5)
    montante = next(b for b in e.barras_metalicas if b.nome.endswith("M5"))
    d1 = replace(montante, id="a1", nome="a1", inicio=(6.0, 0.0, 6.25), fim=(7.4, 0.0, 6.4), perfil='L 2" × 1/4"', funcao="Diagonal")
    e.barras_metalicas += [d1, replace(d1, id="a2", nome="a2", fim=(4.6, 0.0, 6.4))]
    f = gl.gerar(e, lm.LigacaoMetalica(tipo=lm.NO, pecas=[montante.id, "a1", "a2"], parametros={"prender": lm.SOLDADA, "desvio": 10.0}))
    meios = [float(np.mean([c.ponto(*q)[1] for q in c.contorno])) for c in f.chapas.values()]
    assert len(meios) == 2 and meios[0] == pytest.approx(meios[1], abs=1e-6)


def test_parafusos_por_ponta_pelo_criterio():
    p, e, *_ = _completo()
    f = fb.fabricacao(e, _com(p, e, "parafusos_contraventamento", "3"))
    c = _marca(f, "CV.1").peca
    assert len(c.furos) == 3 + 1 + 3


def test_avisos_so_do_que_falta(obra):
    _p, _e, f = obra
    assert any("sem a ligação das pontas: Terça." in a for a in f.avisos)
    assert not any("sem a chapa de nó típica" in a for a in f.avisos)


def test_folha_da_tesoura_traz_o_corte_e_as_chapas(obra):
    p, e, _f = obra
    ds, _avisos = md.documentos(e, p.criterios)
    textos = {str(x) for d in ds for x in _textos(d)}
    assert {"CORTE (mm)", "PONTAS", "CHAPAS DE UMA TS.1", "1586", "38° / 32°", "CONTRAVENTAMENTO", "BANZO"} <= textos
    assert "EIXO A EIXO (mm)" not in textos


def _textos(d):
    from dataclasses import fields, is_dataclass
    if isinstance(d, str):
        yield d
    elif isinstance(d, dict):
        for v in d.values():
            yield from _textos(v)
    elif isinstance(d, (list, tuple)):
        for v in d:
            yield from _textos(v)
    elif is_dataclass(d):
        for c in fields(d):
            yield from _textos(getattr(d, c.name))


# --- os símbolos dos furos -------------------------------------------------------------------------------------------
@pytest.mark.parametrize("d, linhas, cheio", [(15.0, 2, None), (18.0, 2, (1, 0)), (21.0, 2, (0, 1)), (24.0, 3, None), (27.0, 0, (1, -1)), (34.0, 2, None)])
def test_furo_com_o_simbolo_do_quadro_do_escritorio(d, linhas, cheio):
    """ø15 só a cruz, ø18 a metade direita, ø21 a de cima, ø24 com a diagonal, ø27 o quarto de baixo à direita sem cruz; o maior, aberto com o diâmetro."""
    from estructo.aplicacoes import metalica_conjuntos as mj
    from estructo.aplicacoes.metalica_folha import _Folha
    f = _Folha(5)
    mj.furo(f, (0.0, 0.0), d)
    tipos = [_tipo(o) for o in f.objetos]
    assert tipos.count("Círculo") == 1 and tipos.count("Linha") == linhas
    q = next((o.anotacao.pontos for o in f.objetos if o.anotacao is not None and o.anotacao.tipo == "Hachura"), None)
    assert (q is None) == (cheio is None)
    if cheio:
        x, y = np.mean(np.array([p[:2] for p in q], float), 0) / (d / 2000)
        assert np.sign(np.round([x, y], 2)).tolist() == list(cheio)
    assert any("ø34" in str(vars(o)) for o in f.objetos) == (d == 34.0)


def _tipo(o):
    return next((x.tipo for x in (o.anotacao, getattr(o, "primitiva", None)) if x is not None), "")


# --- as chapas não se atravessam -------------------------------------------------------------------------------------
def _atravessam(a, b) -> bool:
    """Por amostragem, sem a conta do código: um ponto da chapa `a`, de 4 em 4 mm, dentro da chapa `b`."""
    from shapely import contains_xy
    from shapely.geometry import Polygon
    A, B = Polygon(a.contorno), Polygon(b.contorno)
    x0, y0, x1, y1 = A.bounds
    xy = np.array([(x, y) for x in np.arange(x0, x1, 0.004) for y in np.arange(y0, y1, 0.004)])
    xy = xy[contains_xy(A, xy[:, 0], xy[:, 1])]
    o, u, v = (np.array(q) for q in (a.origem, a.u, a.v))
    q = o + xy[:, :1] * u + xy[:, 1:] * v - np.array(b.origem)
    perto = abs(q @ np.array(b.normal)) < (a.espessura + b.espessura) / 2000 - 0.001 if abs(np.dot(a.normal, b.normal)) > 0.99 else \
        abs(q @ np.array(b.normal)) < b.espessura / 2000 - 0.001
    return bool((perto & contains_xy(B, q @ np.array(b.u), q @ np.array(b.v))).any())


def _em_arco(altura):
    from tests.test_macros_metalicas_met20d import _por, _superiores
    p, e = _galpao()
    t = _tesoura(e, contorno=cj.ARCO, altura_apoio=altura)
    _por(e, cj.COBERTURA, base=_superiores(t))
    return p, e


@pytest.mark.parametrize("caso", ["completo", "arco 0,5", "arco 1,0", "Warren", "K", "X"])
@pytest.mark.parametrize("onde", [nt.NO_BANZO, nt.EM_TODOS])
def test_chapas_de_no_nao_se_atravessam(caso, onde):
    import itertools
    if caso == "completo":
        p, e, *_ = _completo()
    elif caso.startswith("arco"):
        p, e = _em_arco(float(caso[5:].replace(",", ".")))
    else:
        p, e = _galpao()
        _tesoura(e, contorno=cj.PARALELOS, trelicado=caso, altura_apoio=1.0)
    t = fb.nos_da_fabricacao(e, _com(p, e, "no_trelica", onde))
    chapas = [c for c in t.edificio.chapas_metalicas if c.id in t.ids]
    assert chapas or (caso in ("Warren", "K", "X") and onde == nt.NO_BANZO)
    meios = {c.id: np.array([c.ponto(*q) for q in c.contorno]).mean(0) for c in chapas}
    perto = [(a, b) for a, b in itertools.combinations(chapas, 2) if np.linalg.norm(meios[a.id] - meios[b.id]) < 1.0]
    assert [(a.nome, b.nome) for a, b in perto if _atravessam(a, b) or _atravessam(b, a)] == []
    if caso.startswith("arco"):
        assert not t.sem_no                                  # aparadas no plano do nó, nenhuma ponta fica sem chapa


def test_contraventamento_de_perfil_duplo_sai_no_aviso_num_motivo_so():
    """A chapa da dupla cantoneira e dos dois U vai entre as costas dos dois perfis: a típica não a faz."""
    from tools.bench.capturar_met21b import galpao
    p, e = galpao()
    tubos = [b for b in e.barras_metalicas if pf.perfil(b.perfil).forma == "TC"]
    for b, nome in zip(tubos, ('2L 2" × 1/8" (8 mm)', "2U 80 × 50 × 3,00", "2Ue 125 × 50 × 17 × 2,65") * 3):
        b.perfil = nome
    f = fb.fabricacao(e, p.criterios)
    assert len(tubos) == 8 and not f.chapas_de_no
    assert [a for a in f.avisos if nt.DE_DOIS in a and "e mais 2" in a and tubos[0].nome in a]


def test_chapas_da_tesoura_em_multiplos_de_5_mm(monkeypatch):
    """MET.37: com chapa em todos os nós, cada canto fica a um múltiplo de 5 mm do outro na chapa cortada, e a redonda cobre a exata do mesmo nó
    (a menos do chanfro de 1,5 mm na margem de 15), crescendo no máximo dois passos."""
    from shapely.geometry import Polygon

    from estructo.aco import conjuntos_soldados as cs

    p, e, *_ = _completo()
    tesouras = {b.id for b in e.barras_metalicas if b.funcao.startswith("Banzo")}

    def chapas():
        t = fb.nos_da_fabricacao(e, _com(p, e, "no_trelica", nt.EM_TODOS))
        assert not t.sem_no
        dos_nos = {i for x in t.edificio.soldas_metalicas if x.principal in tesouras for i in x.secundarias}
        return t.edificio, sorted((c for c in t.edificio.chapas_metalicas if c.id in t.ids & dos_nos and abs(c.normal[2]) < 0.01), key=lambda c: c.origem)
    ed, redondas = chapas()
    assert len(redondas) >= 4 * 9                            # quatro tesouras, nove nós ou mais em cada
    for c in redondas:
        x = cs.chapa_exata(ed, c)
        assert all(abs(w - 5 * round(w / 5)) < 0.11 for q in x.contorno for w in q), x.contorno
    monkeypatch.setattr(nt, "MEDIDAS", None)
    _ed, exatas = chapas()
    assert len(exatas) == len(redondas)
    for a, b in zip(redondas, exatas):
        q, r = Polygon([(1000 * x, 1000 * y) for x, y in a.contorno]), Polygon([(1000 * x, 1000 * y) for x, y in b.contorno])
        assert np.allclose(a.origem, b.origem) and q.buffer(1.6).contains(r) and q.hausdorff_distance(r) < 10.0

"""MET.9f: parafusos do transpasse e terça com força axial. Oráculos: grupo de parafusos girando em torno do apoio (Ho e Chung), equilíbrio de
cada perfil, contas da NBR 14762 (10.3 e 9.9) escritas à mão e a viga-coluna contínua resolvida com rigidez geométrica."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import barra_carregada as bc
from estructo.aco import dobrados as do
from estructo.aco import parafusos_transpasse as pt
from estructo.aco import terca_continua as tc
from estructo.aco.barras import NaoPrevisto
from estructo.aco.materiais import E, aco
from estructo.modelo import perfis_metalicos as pf

CF30 = "NBR 6650 CF-30"
NADA = bc.Carga()
D = 0.0127
TERCA = bc.DadosBarra(perfil="Ze 200 × 65 × 20 × 2,00", aco=CF30, esquema=bc.CONTINUA, numero_vaos=3, vao=6.0, travamentos=1, mesa_contida=True,
                      permanente=NADA, variavel=bc.Carga(q=1.0), peso_proprio=False, alternar=False, limite_flecha=180.0, transpasses=(0.6,) * 3,
                      parafuso_diametro=D)


def _de(r, nome):
    return next(v for v in r.verificacoes if v.nome == nome)


def _passos(v):
    return {p.simbolo: p.valor for p in v.passos}


# --- resistências (10.3) ----------------------------------------------------------------------------------------------
def test_resistencia_de_um_parafuso_de_meia_polegada():
    """Ab = 126,68 mm². Corte pela rosca: 0,4·126,68·415/1,35 = 15,58 kN. Furo em t = 2 mm, fu = 400: αe = 1,896 e
    1,896·12,7·2·400/1,55 = 12,43 kN; rasgamento com e = 40: 2·40·400/1,45 = 22,07 kN; com e = 20: 11,03 kN."""
    assert pt.corte(D, "ASTM A307").rd == pytest.approx(15.58, abs=0.01)
    longe, perto = pt.furo(D, 0.002, 400.0, 0.040), pt.furo(D, 0.002, 400.0, 0.020)
    assert dict(longe.modos) == pytest.approx({"Esmagamento do furo": 12.43, "Rasgamento da chapa": 22.07}, abs=0.01)
    assert (perto.rd, perto.modo) == (pytest.approx(11.03, abs=0.01), "Rasgamento da chapa")
    # M10 A307 tem fub = 370; acima de 4,75 mm vale a NBR 8800: 2,4·12,7·6,3·400/1,35 = 56,9 kN, ou 1,2·lf·t·fu com lf = 32,9
    assert pt.fub("ASTM A307", 0.010) == 370.0
    assert pt.furo(D, 0.0063, 400.0, 0.040).rd == pytest.approx(min(56.9, 1.2 * 32.9 * 6.3 * 400 / 1.35 / 1000), abs=0.05)


def test_furos_que_nao_cabem():
    pt.conferir_furos(D, 2, 0.08, 0.04, 0.19)
    for troca, trecho in (((D, 2, 0.035, 0.04, 0.19), "perto demais: pelo menos 40"), ((D, 2, 0.08, 0.018, 0.19), "ponta"),
                          ((D, 3, 0.08, 0.04, 0.19), "não cabem")):
        with pytest.raises(ValueError, match=trecho):
            pt.conferir_furos(*troca)
    with pytest.raises(ValueError, match="não existe"):
        pt.fub("ASTM A325", 0.010)


# --- forças ------------------------------------------------------------------------------------------------------------
def test_lados_iguais_dao_a_forca_do_grupo_que_gira_no_apoio():
    """Ho e Chung: o grupo todo gira em torno do apoio, F = M·r/Σr², com dois parafusos por ponta a ±a, juntos na altura."""
    m, a = -6.0, 0.56
    f = pt.forcas_no_apoio(m, -4.0, 4.0, (0.5, 0.5), (a, a))
    assert 2 * 6.0 * a / (4 * a ** 2) == pytest.approx(f.pontas[0]) == pytest.approx(f.pontas[1])
    assert f.perfis == pytest.approx((4.0, 4.0)) and f.reacao == pytest.approx(8.0)


def test_equilibrio_de_cada_perfil_no_transpasse():
    """Lados e perfis diferentes. Do perfil da direita, à esquerda do apoio só existe a ponta: o momento nele é a força na ponta vezes o braço. Os
    dois perfis juntos dão o momento e o cortante da linha dos dois lados do apoio."""
    m, va, vd, partes, bracos = -7.0, -5.0, 3.5, (0.6, 0.4), (0.9, 0.5)
    f = pt.forcas_no_apoio(m, va, vd, partes, bracos)
    assert f.pontas[0] * bracos[0] + f.pontas[1] * bracos[1] == pytest.approx(-m)
    assert sum(f.perfis) == pytest.approx(f.reacao) == pytest.approx(8.5)
    # logo à direita do apoio: a ponta do perfil da esquerda corta +F, o da direita o que recebeu do suporte menos a sua ponta
    assert f.pontas[0] + (f.perfis[1] - f.pontas[1]) == pytest.approx(vd)
    assert -f.pontas[1] + (f.pontas[0] - f.perfis[0]) == pytest.approx(va)


def test_parafusos_da_terca_de_tres_vaos():
    """EI constante (rigidez de um perfil): M = 0,1·q·L² = 5,4 kN·m nos apoios, reações 1,1·q·L = 9,9 kN e 3,6 kN nas pontas, com q = 1,5."""
    r = bc.calcular(replace(TERCA, rigidez_transpasse=0.5))
    ponta = 0.5 * 5.4 / 0.56
    v = _de(r, "Parafusos do transpasse")
    assert v.solicitante == pytest.approx(ponta / 2, rel=1e-3) and v.resistente == pytest.approx(15.58, abs=0.01) and v.item == "10.3.7"
    furo = _de(r, "Furos do transpasse")
    fu = aco(CF30).fu
    assert furo.solicitante == pytest.approx(v.solicitante) and furo.resistente == pytest.approx(1.896 * 12.7 * 2 * fu / 1.55 / 1000)
    suporte, no_furo = _de(r, "Parafusos do suporte"), _de(r, "Furos do suporte")
    assert suporte.solicitante == pytest.approx(9.9 / 2, rel=1e-3)                       # o plano junto da chapa leva a reação inteira
    # no apoio 2 o corte é 5,4 à esquerda e 4,5 à direita; as forças nas pontas são iguais e se cancelam
    assert no_furo.solicitante == pytest.approx(5.4 / 2, rel=1e-3)
    assert _passos(v)["Braço até o apoio"] == pytest.approx(0.56)
    assert not any("não estão verificados" in a for a in r.avisos)


def test_mesa_apoiada_so_deixa_a_succao_para_os_parafusos_do_suporte():
    d = replace(TERCA, apoio=0.08)
    nomes = {v.nome for v in bc.calcular(d).verificacoes}
    assert "Parafusos do suporte" not in nomes and "Parafusos do transpasse" in nomes
    succao = bc.calcular(replace(d, variavel=NADA, vento=bc.Carga(q=-1.0)))
    assert _de(succao, "Parafusos do suporte").solicitante == pytest.approx(1.4 * max(abs(v) for v in succao.reacoes[0][1]) / 2)


def test_perfil_corrido_so_tem_parafusos_no_suporte():
    r = bc.calcular(replace(TERCA, transpasses=(0.0,) * 3))
    assert {v.nome for v in r.verificacoes if "rafusos" in v.nome or "uros" in v.nome} == {"Parafusos do suporte", "Furos do suporte"}
    assert _de(r, "Furos do suporte").solicitante == pytest.approx(9.9 / 2, rel=1e-3)


def test_espessuras_diferentes_o_furo_da_mais_fina_manda():
    r = bc.calcular(replace(TERCA, espessura_extremo=0.00265))
    assert _passos(_de(r, "Furos do transpasse"))["t"] == pytest.approx(2.0)


# --- força axial --------------------------------------------------------------------------------------------------------
def _viga_coluna(linha: tc.Linha, q: float, n: float, ei: float, por_vao: int = 40, carregados: tuple[int, ...] | None = None) -> np.ndarray:
    """Momentos da linha com a rigidez geométrica da força axial (kN, m); `ei` do perfil de inércia relativa 1."""
    x = np.unique(np.round(np.concatenate([np.linspace(a, b, por_vao + 1) for a, b in zip(linha.apoios, linha.apoios[1:], strict=False)]
                                          + [np.array(linha.transpasse(k)) for k in range(1, len(linha.vaos))]), 9))
    k, f, elementos = np.zeros((2 * len(x),) * 2), np.zeros(2 * len(x)), []
    for i, h in enumerate(np.diff(x)):
        meio, g = x[i] + h / 2, slice(2 * i, 2 * i + 4)
        perfis = [j for j in range(len(linha.vaos)) if linha.perfil_do_vao(j)[0] < meio < linha.perfil_do_vao(j)[1]]
        rig = ei * sum(linha.inercias[j] for j in perfis)
        ke = rig / h ** 3 * np.array([[12, 6 * h, -12, 6 * h], [6 * h, 4 * h * h, -6 * h, 2 * h * h], [-12, -6 * h, 12, -6 * h],
                                      [6 * h, 2 * h * h, -6 * h, 4 * h * h]])
        kg = n / (30 * h) * np.array([[36, 3 * h, -36, 3 * h], [3 * h, 4 * h * h, -3 * h, -h * h], [-36, -3 * h, 36, -3 * h],
                                      [3 * h, -h * h, -3 * h, 4 * h * h]])
        vao = int(np.searchsorted(linha.apoios, meio)) - 1
        fe = (q if carregados is None or vao in carregados else 0.0) * h * np.array([1 / 2, h / 12, 1 / 2, -h / 12])
        k[g, g] += ke - kg
        f[g] += fe
        elementos.append((g, ke - kg, fe))
    livres = [i for i in range(2 * len(x)) if i % 2 or not np.isclose(linha.apoios, x[i // 2]).any()]
    u = np.zeros(2 * len(x))
    u[livres] = np.linalg.solve(k[np.ix_(livres, livres)], f[livres])
    return np.array([(kt @ u[g] - fe)[1] for g, kt, fe in elementos])


@pytest.mark.parametrize("vaos, lados", [((6.0,) * 3, 0.0), ((6.0,) * 3, 0.6), ((6.0, 4.5, 6.0), 0.6), ((6.0,) * 2, 0.9)])
@pytest.mark.parametrize("fracao", [0.2, 0.5])
def test_b1_do_vao_mais_esbelto_cobre_a_segunda_ordem_da_linha(vaos, lados, fracao):
    ei = E * 1e3 * do.pela_designacao(TERCA.perfil).ix
    linha = tc.Linha(vaos, ((lados, lados),) * (len(vaos) - 1), (1.0,) * len(vaos))
    ne = math.pi ** 2 * ei / max(vaos) ** 2
    primeira, segunda = (_viga_coluna(linha, 1.0, k * ne, ei) for k in (0.0, fracao))
    assert np.abs(primeira).max() == pytest.approx(np.abs(tc.resolver_linha(linha).m).max(), rel=1e-6)
    b1 = 1 / (1 - fracao)
    assert np.abs(primeira).max() < np.abs(segunda).max() <= b1 * np.abs(primeira).max()
    assert segunda.max() <= b1 * primeira.max()


def test_interacao_no_vao_com_compressao():
    """9.9 no meio do vão extremo e nos transpasses, ponto a ponto, com N/2 em cada um dos dois perfis iguais."""
    d = replace(TERCA, variavel=bc.Carga(q=0.6, n=12.0))
    r = bc.calcular(d)
    s, a, n = r.secao, aco(CF30), 18.0
    c = do.compressao(s, a, 6.0, 3.0)
    assert _de(r, "Compressão").aproveitamento == pytest.approx(n / c.rd) and _de(r, "Compressão").solicitante == n
    e = next(e for t, e in r.ultimas if t == "1,5·Q")
    b1 = 1 / (1 - n / (math.pi ** 2 * E * 1e3 * s.ix / 36))
    mx = b1 * tc.aproveitamentos(r, [t for t, _ in r.ultimas].index("1,5·Q"))["mx"]
    dupla = np.array([any(lo < m < hi for lo, hi in ((5.4, 6.6), (11.4, 12.6))) for m in np.repeat((e.x[0::2] + e.x[1::2]) / 2, 2)])
    esperado = (mx + np.where(dupla, 0.5, 1.0) * n / c.rd).max()
    v = _de(r, bc.AXIAL)
    assert v.solicitante == pytest.approx(esperado) and v.item == "9.9"
    assert _passos(v)["B1x"] == pytest.approx(b1)
    lam = max(6.0 / s.rx, 3.0 / s.ry, 3.0 / s.rmin)
    assert _de(r, "Esbeltez").solicitante == pytest.approx(lam) and any("centroide" in x for x in r.avisos)


def test_tracao_soma_sem_amplificar():
    r = bc.calcular(replace(TERCA, variavel=bc.Carga(q=0.6, n=-12.0), area_liquida=0.8))
    s = r.secao
    sem = bc.calcular(replace(TERCA, variavel=bc.Carga(q=0.6)))
    nt = do.tracao(s, aco(CF30), 0.8 * s.area).rd
    assert _de(r, "Tração").resistente == pytest.approx(nt) and _de(r, bc.MX).solicitante == pytest.approx(_de(sem, bc.MX).solicitante)
    assert _de(r, bc.AXIAL).solicitante == pytest.approx(_de(sem, bc.MX).aproveitamento + 18.0 / nt, rel=0.02)


def test_forca_acima_da_de_euler_reprova():
    r = bc.calcular(replace(TERCA, variavel=bc.Carga(q=0.1, n=400.0)))
    assert not r.ok and "elástica" in _de(r, bc.AXIAL).modo


def test_forca_axial_passa_pelos_parafusos_do_transpasse():
    r = bc.calcular(replace(TERCA, variavel=bc.Carga(q=0.6, n=12.0)))
    v = _de(r, "Parafusos do transpasse")
    p = _passos(v)
    assert p["Parte da força axial"] == pytest.approx(9.0)
    assert v.solicitante == pytest.approx(math.hypot(p["Força na ponta"], 9.0) / 2)
    assert _passos(_de(r, "Furos do transpasse"))["e"] == pytest.approx(40.0)          # a força inclinada também rasga para a ponta


def test_carga_alternada_passa_pouco_do_b1():
    """Só os vãos ímpares carregados: o vão do meio, descarregado, tem na segunda ordem um momento negativo maior que B1·M (D-3069.2)."""
    ei = E * 1e3 * do.pela_designacao(TERCA.perfil).ix
    linha = tc.Linha((6.0,) * 3, ((0.6, 0.6),) * 2, (1.0,) * 3)
    ne = math.pi ** 2 * ei / 36
    for fracao, limite in ((0.2, 1.10), (0.5, 1.28)):
        primeira, segunda = (_viga_coluna(linha, 1.0, k * ne, ei, carregados=(0, 2)) for k in (0.0, fracao))
        b1 = 1 / (1 - fracao)
        assert segunda.max() <= b1 * primeira.max() and 1.0 < segunda.min() / (b1 * primeira.min()) < limite


# --- terça da cumeeira --------------------------------------------------------------------------------------------------
CUMEEIRA = replace(TERCA, esquema=bc.BIAPOIADA, inclinacao=10.0, variavel=bc.Carga(q=0.6), corrente_tercas=6, corrente_diametro=D,
                   espacamento_tercas=1.5)
QX = 1.5 * 0.6 * math.sin(math.radians(10))


def test_terca_da_cumeeira_recebe_a_componente_da_corrente():
    """Uma linha no vão: R = 10·qx·3/8 por terça, 8·R no nó, metade em cada diagonal de 1,5 por 3,0 m: H = 4·R·3/1,5."""
    r = bc.calcular(CUMEEIRA)
    h = 4 * 10 * QX * 3 / 8 * 3.0 / 1.5
    com_h = bc.calcular(replace(CUMEEIRA, corrente_tercas=0, variavel=bc.Carga(q=0.6, n=h / 1.5)))
    v = _de(r, "Terça da cumeeira")
    assert v.aproveitamento == pytest.approx(_de(com_h, bc.AXIAL).aproveitamento) and v.aproveitamento > _de(r, "Flexão nos dois planos").aproveitamento
    assert _passos(v)["Força da corrente inclinada na terça"] == pytest.approx(h)
    assert "Esbeltez da terça da cumeeira" in {x.nome for x in r.verificacoes} and "Penúltima terça" not in {x.nome for x in r.verificacoes}
    # com metade da carga, a mesma força
    meia = _de(bc.calcular(replace(CUMEEIRA, carga_cumeeira=0.5)), "Terça da cumeeira")
    metade = bc.calcular(replace(CUMEEIRA, corrente_tercas=0, variavel=bc.Carga(q=0.3, n=h / 1.5)))
    assert meia.aproveitamento == pytest.approx(_de(metade, bc.AXIAL).aproveitamento) and meia.aproveitamento < v.aproveitamento


def test_duas_linhas_tracionam_a_penultima():
    r = bc.calcular(replace(CUMEEIRA, travamentos=2))
    h = 8 * 11 * QX * 2 / 10 * 2.0 / 1.5
    s = r.secao
    v = _de(r, "Penúltima terça")
    assert _passos(v)["Força da corrente inclinada na terça"] == pytest.approx(h)
    assert v.aproveitamento == pytest.approx(_de(r, "Flexão nos dois planos").aproveitamento + h / do.tracao(s, aco(CF30), s.area).rd)


def test_cumeeira_na_continua_e_nos_parafusos():
    d = replace(CUMEEIRA, esquema=bc.CONTINUA)
    r, sem = bc.calcular(d), bc.calcular(replace(d, corrente_tercas=0))
    v = _de(r, "Terça da cumeeira")
    por_terca = _de(r, "Linha de corrente").solicitante / 6
    assert _passos(v)["Força da corrente inclinada na terça"] == pytest.approx(4 * por_terca * 3.0 / 1.5)
    assert v.aproveitamento > _de(r, "Flexão nos dois planos").aproveitamento
    assert _de(r, "Parafusos do transpasse").solicitante > _de(sem, "Parafusos do transpasse").solicitante
    assert "terça da cumeeira" in _de(r, "Parafusos do transpasse").modo


def test_mais_leve_conta_a_cumeeira_e_nao_o_corte_do_parafuso():
    d = replace(CUMEEIRA, esquema=bc.CONTINUA, parafuso_diametro=0.010, corrente_tercas=10)
    r = bc.mais_leve(d, [pf.UE_DOBRADO])
    assert _de(r, "Terça da cumeeira").ok and _de(r, "Furos do transpasse").ok
    carregada = bc.mais_leve(replace(d, corrente_tercas=30), [pf.UE_DOBRADO])
    assert carregada is not None and bc.massa(carregada.secao) >= bc.massa(r.secao)


def test_furos_que_nao_cabem_na_alma_dizem_o_motivo():
    """Reprova a linha dos furos e deixa o resto da conta de pé."""
    with pytest.raises(NaoPrevisto, match="não cabem na alma"):
        pt.conferir_furos(D, 4, 0.08, 0.04, 0.192)
    r = bc.calcular(replace(TERCA, parafusos_ponta=4, parafuso_entre=0.08))
    assert not _de(r, "Furos do transpasse").ok and "não cabem na alma" in _de(r, "Furos do transpasse").modo and _de(r, bc.MX).ok


def test_ponta_curta_do_perfil_leva_a_forca_dos_parafusos():
    """Transpasse mínimo em chapa de 1,2 mm. O momento do apoio vem da linha; a força na ponta é M/2 em 0,26 m. O cortante passa do
    resistente e reprova, com ou sem a verificação dos parafusos."""
    d = replace(TERCA, perfil="Ze 200 × 65 × 20 × 1,20", variavel=bc.Carga(q=0.8), transpasses=(0.3,) * 3)
    for diametro in (D, 0.0):
        r = bc.calcular(replace(d, parafuso_diametro=diametro))
        m = -r.ultimas[0][1].mx.min()
        # 9.8.3: h/t = (200 − 4·1,2)/1,2 = 162,7 > 1,4·√(5·E/fy) = 80,8, logo V = 0,905·E·5·t³/h/1,1
        vrd = 0.905 * E * 5 * 0.0012 ** 3 / 0.1952 / 1.1 * 1000
        p = _passos(_de(r, bc.ALMA_TRANSPASSE))
        assert p["Força na ponta do perfil"] == pytest.approx(m / 2 / 0.26) and p["Vrd"] == pytest.approx(vrd, rel=1e-3)
        assert p["Força na ponta do perfil"] > 1.15 * vrd and not r.ok


def test_lados_diferentes_do_transpasse_na_conta_inteira():
    """0,3 m para o vão extremo e 0,9 m para o interno. No 1º apoio interno a ponta à direita é a do perfil do vão extremo (braço 0,86) e a da esquerda, a
    do interno (0,26). O perfil da direita entrega ao suporte o cortante do seu lado mais a sua ponta menos a do outro; o da esquerda levanta."""
    r = bc.calcular(replace(TERCA, transpasses=(0.3, 0.9, 0.6), apoio=0.08))
    e = r.ultimas[0][1]
    i = np.flatnonzero(np.isclose(e.x, 6.0))
    m, antes, depois = -e.mx[i[0]], e.vy[i[0]], e.vy[i[-1]]
    curta, longa = m / 2 / 0.26, m / 2 / 0.86
    v = _de(r, "Parafusos do transpasse")
    assert v.solicitante == pytest.approx(curta / 2) and min(v.x, 18.0 - v.x) == pytest.approx(6.0 - 0.26)
    da_direita = depois + curta - longa
    alma = _de(r, "Alma no apoio interno")
    um = do.forca_concentrada(r.secao, aco(CF30), 0.08, interna=True).rd
    assert alma.aproveitamento == pytest.approx(da_direita / um) and da_direita > depois - antes
    assert _de(r, "Parafusos do suporte").solicitante == pytest.approx((da_direita - (depois - antes)) / 2)

def test_distancia_automatica_cabe_na_alma():
    """Alma plana de 192 mm: 80 mm. De 92 mm: 92 − 14,2 − 25,4 = 52,4, ou seja 50 mm. Quatro parafusos em 192 mm: 152,4/3 = 50 mm."""
    assert pt.distancia_automatica(D, 2, 0.192) == pytest.approx(0.08) and pt.distancia_automatica(D, 2, 0.092) == pytest.approx(0.05)
    assert pt.distancia_automatica(D, 4, 0.192) == pytest.approx(0.05)
    r = bc.calcular(replace(TERCA, parafusos_ponta=4))
    assert _passos(_de(r, "Parafusos do transpasse"))["Entre centros"] == pytest.approx(50.0)


def test_sem_corrente_no_vao_nao_diz_que_verificou_a_cumeeira():
    for troca in ({"travamentos": 0}, {"inclinacao": 0.0}):
        r = bc.calcular(replace(CUMEEIRA, **troca))
        assert "Terça da cumeeira" not in {v.nome for v in r.verificacoes} and not any("Ela está verificada" in a for a in r.avisos)
        assert any("não entram na conta" in a for a in r.avisos)

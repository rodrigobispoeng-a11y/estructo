"""AS.9m: calha do beiral, suportes, pingadeira e condutores (D-3589).

Oráculo das contas: L. F. B. G. de Sá, «Trabalho de Conclusão de Curso», UFPB, 2024, dimensionamento de calhas pela NBR 10844 (repositorio.ufpb.br, 123456789/35934).
Condutor vertical de 100 mm cheio até 1/3: 10,7 L/s (EN 12056-3, Tabela 8, em catálogo de ralos da ACO). Geometria: à mão, no galpão de
`test_fechamentos_as9a`: 12 × 15 m, 10 %, terças Ue 200 × 75."""
import math

import numpy as np
import pytest

from estructo.analitico import aguas_pluviais as ap
from estructo.modelo import arremates_fechamento as ar
from estructo.modelo import calhas
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fechamentos as fc
from tests.test_fechamentos_as9a import LATERAL, _fechada, _telhado
from tests.test_macros_metalicas_met20d import _por
from tests.test_prancha_telhamento_as9b import _docs, _textos


BARRA = '2" × 1/2"'


def _com_calha(parede=False, **v):
    p, e, _tercas, telha = _telhado(**{"calha": cj.RETANGULAR, **v})
    if parede:
        f = _por(e, cj.FECHAMENTO, **LATERAL)
        _por(e, cj.REVESTIR, base=list(f.barras.values())[:1], beiral=False)
    return p, e, telha, fc.paginar(e, telha)


def _pecas(pag, tipo):
    return [x for x in pag.pecas if x.tipo == tipo]


# --- contas ---------------------------------------------------------------------------------------------------------
def test_vazao_do_exemplo_publicado():
    """99,12 m² e 505,31 m² a 140 mm/h."""
    assert ap.vazao(140, 99.12) == pytest.approx(231.28, abs=0.01)
    assert ap.vazao(140, 505.31) == pytest.approx(1179.06, abs=0.01)


@pytest.mark.parametrize(("b", "q", "mm"), [(0.10, 231.28, 65), (0.15, 231.28, 44), (0.20, 231.28, 35), (0.25, 231.28, 29),
                                            (0.10, 1179.06, None), (0.15, 1179.06, None), (0.20, 1179.06, 110), (0.25, 1179.06, 88)])
def test_lamina_do_exemplo_publicado(b, q, mm):
    """Calha quadrada, 0,5 %. O TCC arredonda a lâmina para o milímetro, às vezes para cima."""
    lamina = ap.Secao(b, b).lamina(q, 0.005)
    assert lamina is None if mm is None else 1000 * lamina == pytest.approx(mm, abs=1.0)


def test_lado_inclinado_a_mao():
    """b = 200 mm, y = 100 mm, 1:2: S = (0,20 + 0,025)·0,10 = 0,0225 m²; P = 0,20 + 0,10 + 0,1118 = 0,4118 m; R^(2/3) = 0,1440; √0,01 = 0,1.
    Q = 60000/0,011 · 0,0225 · 0,1440 · 0,1 = 1767 L/min."""
    assert ap.Secao(0.20, 0.15, 0.5).capacidade(0.10, 0.01) == pytest.approx(1767, rel=0.002)


def test_condutor_e_bocal():
    assert ap.capacidade_do_condutor(0.10) / 60 == pytest.approx(10.7, abs=0.05)
    # a água sobre o bocal é 0,47 da altura de projeto. Vertedor: 100·30^1,5/7500 = 2,191 L/s; orifício: 100²·130^0,5/15000 = 7,601 L/s; os dois se encontram em d/2: 4,714 L/s
    assert ap.capacidade_do_bocal(0.10, 0.03 / 0.47) / 60 == pytest.approx(2.191, abs=0.001)
    assert ap.capacidade_do_bocal(0.10, 0.13 / 0.47) / 60 == pytest.approx(7.601, abs=0.001)
    assert ap.capacidade_do_bocal(0.10, 0.05 / 0.47) == pytest.approx(ap.capacidade_do_bocal(0.10, 0.050001 / 0.47), rel=1e-3)


def test_vazao_do_galpao_a_mao():
    """Cada água: x da ponta da telha = fora do beiral; a = 6,00 + x, h = 0,1·a, 15,20 m de calha e um condutor em cada pilar da ponta: metade para cada um."""
    _p, _e, _t, pag = _com_calha()
    for face in pag.faces:
        c = face.calha
        a = 6.0 + c.beiral.fim_da_telha
        assert c.no_condutor == pytest.approx(150 * 1.05 * a * 15.2 / 2 / 60, rel=1e-3)
        t = c.condutores[0]
        assert len(t) == 2 and c.vazao == pytest.approx(150 * 1.05 * a * (t[1] - t[0]) / 2 / 60, rel=1e-3)


# --- geometria ------------------------------------------------------------------------------------------------------
def test_sem_calha_nada_muda():
    _p, _e, _t, telha = _telhado()
    assert telha.parametros.get("calha", cj.SEM_CALHA) == cj.SEM_CALHA
    pag = fc.paginar(_e, telha)
    assert not any(x.tipo in ar.DA_CALHA for x in pag.pecas) and not any(f.calha for f in pag.faces)


@pytest.mark.parametrize("parede", [False, True])
def test_a_telha_entra_na_calha_e_a_calha_fica_por_fora_da_parede(parede):
    _p, e, _t, pag = _com_calha(parede)
    assert len(_pecas(pag, ar.CALHA)) == 2
    for x in _pecas(pag, ar.CALHA):
        pts = np.array([p for aba in x.abas for p in aba])
        fora = 1.0 if pts[:, 0].mean() > 6.0 else -1.0
        de_dentro, de_fora = (fora * (pts[:, 0] - 6.0)).min(), (fora * (pts[:, 0] - 6.0)).max()
        assert de_fora - de_dentro == pytest.approx(0.25, abs=1e-6)
        face = pag.faces[x.face]
        ponta = max(fora * (face.no_espaco(*q, 0.0)[0] - 6.0) for c in pag.chapas if c.face == x.face for q in c.contorno)
        assert ponta - de_dentro == pytest.approx(0.08, abs=1e-3)
        # o lado de fora mais baixo que o de dentro, e o de dentro sob a telha: a água que transborda não entra
        perfil = face.calha.perfil
        assert perfil[3][1] <= perfil[0][1] - 0.02 + 1e-9 and perfil[0][1] <= face.calha.beiral.telha(perfil[0][0]) - 0.02 + 1e-9
        assert np.ptp(pts[:, 1]) == pytest.approx(15.2, abs=1e-3)
    if parede:
        paredes = [np.array([p for c in fc.paginar(e, m).chapas for p in [fc.paginar(e, m).faces[c.face].no_espaco(*q, 0.04) for q in c.contorno]])
                   for m in e.conjuntos_metalicos if m.tipo == cj.REVESTIR]
        lado = paredes[0][:, 0].mean()
        x = min((x for x in _pecas(pag, ar.CALHA)), key=lambda x: abs(x.abas[0][0][0] - lado))
        xs = [p[0] for aba in x.abas for p in aba]
        assert min(abs(q - lado) for q in xs) == pytest.approx(0.005 + pag.faces[0].calha.barra[2], abs=1e-3)


def test_condutores_nos_pilares_ate_o_piso():
    _p, e, _t, pag = _com_calha()
    ys = sorted({round(p.eixo[1], 3) for p in fc.el.pilares_do(e)})
    condutores = _pecas(pag, ar.CONDUTOR)
    assert len(condutores) == 4
    for x in condutores:
        pts = np.array([p for aba in x.abas for p in aba])
        assert min(abs(pts[:, 1].mean() - y) for y in (ys[0], ys[-1])) < 0.02
        assert pts[:, 2].min() == pytest.approx(0.10, abs=1e-6)
        assert sum(math.dist(a[0], a[1]) for a in x.abas) == pytest.approx(math.pi * 0.10, rel=1e-6)
    # de 6 em 6 m os 15 m pedem três vãos: entram os pilares do meio
    _p, _e, _t, pag = _com_calha(condutor_cada=6.0)
    ts = pag.faces[0].calha.condutores[0]
    assert len(ts) > 2 and max(b - a for a, b in zip(ts, ts[1:])) <= 6.0 + 1e-6


def test_suporte_da_alma_da_terca_ao_lado_de_fora():
    _p, _e, _t, pag = _com_calha(suporte=BARRA)
    suportes = _pecas(pag, ar.SUPORTE)
    c = pag.faces[0].calha
    (faixa,), (condutores,) = c.beiral.faixas, c.condutores
    ts = c.posicoes_dos_suportes(*faixa)
    assert len(suportes) == 2 * len(ts) and len(ts) in (16, 17)                  # 15,20 m a cada 1,00 m, ou um a mais para fugir do bocal
    assert max(b - a for a, b in zip(ts, ts[1:])) <= 1.0 + 1e-6
    # a 5 cm ou mais do condutor de 10 cm: 0,05 + 0,0254 + 0,05
    assert min(abs(t - q) for t in ts for q in condutores) >= 0.1254 - 1e-9
    (x0, z0), (x1, z1), *_ = c.caminho_do_suporte()
    # a face de fora da alma, a 37,5 mm do eixo na perpendicular à telha de 10 %, mais meia barra chata de 1/2"
    cos, sen = 1 / math.sqrt(1.01), 0.1 / math.sqrt(1.01)
    for x, z in ((x0, z0), (x1, z1)):
        assert x * cos - z * sen == pytest.approx(0.0375 + 0.00635, abs=1e-6)
    # não corta a calha: o caminho fica sempre do lado de fora dela
    assert min(z for _x, z in c.caminho_do_suporte()) < c.perfil[1][1] and c.caminho_do_suporte()[2][0] < c.perfil[0][0]


def test_barra_do_suporte_a_mao():
    """Fundo 0,25 × 0,15 m a 0,378 m do eixo da terça de 75 mm. Telha a 0,1·√1,01 − 0,0378 = 0,0627 m do eixo
    no lado da calha: o braço da barra fica 3 cm abaixo e o pé da aba, mais 6 cm: z = −0,0273 m. Ali a alma está a 0,0375·√1,01 − 0,1·0,0273 = 0,0350 m. Braço até o meio
    da calha: 0,378 − 0,0350 + 0,125 = 0,4680 m. São 15 suportes em 15 m, um por metro. Calha cheia: 10·0,25·0,15 +
    7850·0,00065·0,585·0,00981 = 0,4043 kN/m. A barra de 2" × 1/2" até a calha: 77·0,0508·0,0127·0,4680/2 = 0,0116 kN.
    M = 1,5·0,4680·(0,4043 + 0,0116) = 0,292 kN·m. 2" × 1/2": Z = 50,8·12,7²/4 = 2048 mm³, M_Rd = 2048·250/1,1 = 0,466 kN·m. 2" × 3/8": 0,262, não serve."""
    v = {**cj.padroes(cj.COBRIR), "calha": cj.RETANGULAR}
    beiral = calhas.Beiral((0.0, 0.0, 6.0), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0), 0.1, 0.1, 0.0375, 0.1, 0.3603, 0.0, [(0.0, 15.0)], 6.0, 0.6, [0.0, 15.0], 0.0, barra=(BARRA, 0.0508, 0.0127))
    assert beiral.dentro == pytest.approx(0.378, abs=1e-4)
    c = calhas.Calha(v, beiral)
    assert c.peso_cheia == pytest.approx(0.4043, abs=2e-4) and c.momento == pytest.approx(0.2920, abs=5e-4) and c.resistente == pytest.approx(0.4655, abs=3e-4)
    assert not any("Suporte da calha fraco" in a for a in c.avisos())
    calhas.escolher_barra(v, beiral)
    assert beiral.barra[0] == BARRA
    calhas.escolher_barra({**v, "suporte": '2" × 3/8"'}, beiral)
    fraca = calhas.Calha(v, beiral)
    assert fraca.resistente == pytest.approx(0.2618, abs=3e-4) and any("Suporte da calha fraco" in a for a in fraca.avisos())


@pytest.mark.parametrize(("caso", "alma"), [("aberta para a cumeeira", 37.5), ("mesmo lado", 37.5 - 75 + 2.65), ("uma água", 37.5 - 75 + 2.65), ("W", 2.15)])
def test_suporte_na_alma_da_terca_de_qualquer_lado(caso, alma):
    """Ue 200 × 75 × 25 × 2,65: aberta para fora, o suporte entra no perfil e encosta na face de dentro da alma, a 37,5 − 2,65 mm do eixo, do outro lado. No
    W 200 × 15,0, a alma tem 4,3 mm. O sólido da terça confere: 0,5 mm antes da face há aço e 0,5 mm depois não há."""
    from shapely.geometry import Point, Polygon

    from estructo.geometria import solidos_metalicos as sm
    from estructo.modelo.perfis_metalicos import catalogo, contorno
    from tests.test_macros_metalicas_met20d import _galpao, _superiores, _tesoura
    _p, e = _galpao()
    t = _tesoura(e, **({"contorno": cj.UMA_AGUA} if caso == "uma água" else {}))
    v = {"mesmo lado": {"aberta": cj.MESMO_LADO}, "W": {"perfil": "W 200 × 15,0"}}.get(caso, {})
    tercas = _por(e, cj.TERCAS, base=_superiores(t), **v)
    telha = _por(e, cj.COBRIR, base=list(tercas.barras.values())[:1], calha=cj.RETANGULAR)
    achadas = []
    for f in fc.paginar(e, telha).faces:
        b = f.calha.beiral
        achadas.append(round(1000 * b.alma, 2))
        assert 1000 * b.meia_altura == pytest.approx(100.0, abs=0.1) and f.calha.momento <= f.calha.resistente
        ao_longo = np.array(b.fora) - np.array([0, 0, b.tangente])
        ao_longo /= np.linalg.norm(ao_longo)
        terca = min((x for x in e.barras_metalicas if x.funcao == "Terça"), key=lambda x: np.linalg.norm(np.cross(np.subtract(x.inicio, b.origem), b.t)))
        s = sm.da_barra(e, terca)[0]
        secao = np.subtract(s.vertices[:len(contorno(catalogo()[terca.perfil]))], b.origem) @ np.array([ao_longo, np.cross(ao_longo, b.t)]).T
        aco = Polygon(secao)
        assert aco.contains(Point(b.alma - 5e-4, 0.0)) and not aco.contains(Point(b.alma + 5e-4, 0.0))
    assert round(alma, 2) in achadas


@pytest.mark.parametrize(("telhado", "cabe"), [
    ({"contorno": cj.UMA_AGUA, "inclinacao": 0.4}, True), ({"contorno": cj.UMA_AGUA, "inclinacao": 0.8}, False), ({"contorno": cj.ARCO, "flecha": 2.4}, False)])
def test_suporte_em_telhado_ingreme(telhado, cabe):
    """Terça de 200 mm aberta para fora: o pé da aba fica a v = alma·tan + z/cos do eixo dela, e tem de sobrar 1 cm até a mesa. O braço da conta vai do pé da aba,
    achado no caminho desenhado, ao meio da calha."""
    from tests.test_macros_metalicas_met20d import _galpao, _superiores, _tesoura
    _p, e = _galpao()
    t = _tesoura(e, **telhado)
    tercas = _por(e, cj.TERCAS, base=_superiores(t))
    pag = fc.paginar(e, _por(e, cj.COBRIR, base=list(tercas.barras.values())[:1], calha=cj.RETANGULAR))
    c = min((f.calha for f in pag.faces), key=lambda c: c.beiral.alma)
    b = c.beiral
    assert b.alma < 0 and any("não cabe na alma" in a for a in pag.avisos) != cabe
    (x, z), *_ = c.caminho_do_suporte()
    cos = math.cos(math.atan(b.tangente))
    x -= c.barra[2] / 2 / cos                                # do meio da barra à face da alma
    braco = c.perfil[1][0] + 0.125 - x
    ts = c.posicoes_dos_suportes(*b.faixas[0])
    faixa = max(ts[0] - b.faixas[0][0] + (ts[1] - ts[0]) / 2, *((q - p) / 2 for p, q in zip(ts, ts[2:])))
    assert c.momento == pytest.approx(1.5 * braco * (c.peso_cheia * faixa + 77 * c.barra[1] * c.barra[2] * braco / 2), rel=0.01)
    assert c.momento <= c.resistente or any("Suporte da calha fraco" in a for a in pag.avisos)


@pytest.mark.parametrize("v", [{"suportes": 0.2}, {"suportes": 0.25}, {"suportes": 0.5, "calha_b": 0.5, "condutor_d": 0.4}, {"condutor_cada": 5.0}])
def test_suportes_sem_repetir_nem_cair_no_bocal(v):
    """O número é o da divisão igual, mais no máximo um por condutor. O vão só passa do pedido em volta do bocal, quando ele mesmo é maior."""
    _p, _e, _t, pag = _com_calha(**v)
    c = pag.faces[0].calha
    (t0, t1), = c.beiral.faixas
    ts, cada = c.posicoes_dos_suportes(t0, t1), v.get("suportes", 1.0)
    longe = c.v["condutor_d"] / 2 + c.barra[1] / 2 + 0.05
    vaos = [b - a for a, b in zip(ts, ts[1:])]
    n = math.ceil((t1 - t0) / cada - 1e-6)
    assert len(ts) <= n + len(c.condutores[0]) and min(vaos) > c.barra[1] and max(vaos) <= max(cada, 2 * longe) + 1e-6
    assert min(abs(t - b) for t in ts for b in c.condutores[0]) >= longe - 1e-9


def test_condutor_para_no_terreo_e_nao_na_fundacao():
    from estructo.modelo import Pavimento
    _p, e, telha, _pag = _com_calha()
    e.pavimentos[0].cota = -1.5
    e.pavimentos.insert(1, Pavimento("Térreo", 0.0, 1.5, "Térreo"))
    for x in _pecas(fc.paginar(e, telha), ar.CONDUTOR):
        assert min(p[2] for aba in x.abas for p in aba) == pytest.approx(0.10)


def test_massas_na_lista():
    """Calha: 7850·0,00065 = 5,1025 kg/m² sobre o desenvolvimento, com as duas tampas e sem os dois furos de 10 × 10 cm. Suporte de 2" ×
    1/2": 50,8 × 12,7 mm × 7850 = 5,065 kg/m."""
    _p, e, _t, pag = _com_calha(suporte=BARRA)
    itens = {i.descricao if hasattr(i, "descricao") else i.produto: i for i in fc.lista(e)[0]}
    assert next(i for i in fc.lista(e)[0] if i.produto.startswith("Calha")).quantidade == 2                 # as duas iguais, na mesma marca
    c, x = pag.faces[0].calha, _pecas(pag, ar.CALHA)[0]
    pontas = 2 * 0.25 * 0.15
    assert x.massa == pytest.approx(5.1025 * (c.desenvolvimento * 15.2 + pontas - 2 * 0.01), rel=1e-3)
    s = _pecas(pag, ar.SUPORTE)[0]
    assert s.massa == pytest.approx(5.0645 * s.comprimento, rel=1e-3)
    assert any("Condutor Ø100" in str(k) for k in itens)


def test_solidos_com_a_espessura_da_peca():
    """O volume da malha, somado aba por aba, é a área da peça vezes a espessura dela: 12,7 mm no suporte e 0,65 mm na calha e no condutor."""
    from estructo.geometria.solidos_fechamento import de_fechamentos
    _p, e, _t, _pag = _com_calha(suporte=BARRA)
    vistos = set()
    for s in (s for xs in de_fechamentos(e).values() for s in xs if s.arremate in ar.DA_CALHA):
        v = np.array(s.vertices)
        volume = abs(sum(np.dot(v[a], np.cross(v[b], v[c])) for a, b, c in s.triangulos)) / 6
        espessura = {ar.SUPORTE: 0.0127, ar.PINGADEIRA: 0.0005}.get(s.arremate, 0.00065)
        if s.arremate == ar.SUPORTE:
            assert _fechada(s) == pytest.approx(volume)
        assert volume == pytest.approx(s.area * espessura, rel=1e-6) and s.volume_exato == pytest.approx(volume, rel=1e-6)
        vistos.add(s.arremate)
    assert vistos == {ar.CALHA, ar.SUPORTE, ar.PINGADEIRA, ar.CONDUTOR}


def test_avisos():
    _p, _e, _t, pag = _com_calha()
    assert not any("pequen" in a for a in pag.avisos) and any("calha cheia pesa" in a for a in pag.avisos) and any("NBR 10844" in a for a in pag.avisos)
    assert not any("NBR 10844" in a for a in _com_calha(chuva=180)[3].avisos)
    pequena = _com_calha(calha_b=0.10, calha_a=0.05, condutor_d=0.075, chuva=400)[3].avisos
    assert any(a.startswith("Calha pequena") for a in pequena) and any(a.startswith("Condutor pequeno") for a in pequena)
    with pytest.raises(cm.ComandoRecusado, match="condutor não cabe"):
        _com_calha(calha_b=0.10, condutor_d=0.10)


# --- prancha --------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("tipo", [cj.RETANGULAR, cj.INCLINADA])
def test_prancha_com_os_cortes_da_calha(tipo):
    p, e, telha, _pag = _com_calha(parede=True, calha=tipo, suporte=BARRA)
    docs = _docs(p, e)
    detalhes = _textos(next(d for n, d in docs.items() if n.startswith("Detalhes do telhamento") and n.endswith(telha.nome)))
    assert any("BEIRAL COM CALHA" in t for t in detalhes) and any("CALHA NO CONDUTOR" in t for t in detalhes)
    for medida in ("250", "150", "80"):
        assert medida in detalhes
    assert any(t.endswith("A CADA 1000 mm") and "SUPORTE DA CALHA 2\"" in t for t in detalhes) and any("PINGADEIRA" in t for t in detalhes)
    planta = _textos(next(d for n, d in docs.items() if n.startswith("Planta de telhamento")))
    assert sum(t.endswith("Ø100") and "-A" in t for t in planta) == 4 and "Calha, 0,65 mm" in planta
    assert any("L/min" in t for t in planta)

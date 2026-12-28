"""AS.9o (D-3902): calha entre duas águas, com uma terça de cada lado e uma escora embaixo.

Oráculos: contas à mão no próprio teste, em duas naves de 12 × 15 m lado a lado, 10 %, pórticos a cada 5 m, terças Ue 200 × 75 × 25 × 2,65 e calha de 40 × 15 cm."""
import copy
import math

import numpy as np
import pytest

from estructo.analitico.solver import snapshot as ss
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.modelo import arremates_fechamento as ar
from estructo.modelo import calha_central as ct
from estructo.modelo import cargas_da_calha as cc
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import elementos as el
from estructo.modelo import fechamentos as fc
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from tests.test_macros_metalicas_met20d import H, PASSO, VAO, _das, _galpao, _por, _superiores
from tests.test_prancha_telhamento_as9b import _docs, _textos

COS, SEN = 1 / math.sqrt(1.01), 0.1 / math.sqrt(1.01)
AGUA = 10 * 0.40 * 0.15                                      # kN/m


def naves(tercas=(), telha=(), viga=None, segunda=(), travada=False, vao=VAO, alma=None):
    """Duas naves com uma linha de pilares no meio, em x = 12 m, as terças e a telha das quatro águas. `alma`: a dos banzos das tesouras."""
    p, e = _galpao()
    piso, topo = e.pavimentos
    for j in range(4):
        pilar = el.Pilar(nome=f"P{len(e.pilares) + 1}", x=VAO + vao, y=j * PASSO, nasce_pavimento_id=piso.id, morre_pavimento_id=topo.id)
        pilar.lances = [el.LancePilar(topo.id, perfil="HP 250 × 62,0")]
        e.pilares.append(pilar)
    topo.vigas.append(el.Viga(nome="V3", pontos=[(VAO + vao, j * PASSO) for j in range(4)], perfil="W 200 × 15,0", apoios=[q.id for q in e.pilares[8:]]))
    if viga is not None:                                     # na linha dos pilares do meio, com o topo a `viga` m da cota das terças
        topo.vigas.append(el.Viga(nome="V4", dfs=-0.5 - viga, pontos=[(VAO, j * PASSO) for j in range(4)], perfil="W 200 × 15,0", apoios=[q.id for q in e.pilares[4:8]]))
    altos = []
    for x, larga, v in ((0.0, VAO, {}), (VAO, vao, dict(segunda))):
        altos += _superiores(_por(e, cj.TESOURA, [(x, 0.0, H), (x + larga, 0.0, H)], quantidade=4, **({"alma": alma} if alma else {}), **v))
    tr = _por(e, cj.TERCAS, base=altos, **{"cumeeira": cj.DUAS, "calha": cj.DUAS, **dict(tercas)})
    if travada:                                              # estável, para a análise
        _por(e, cj.CORRENTES, base=tr.barras.values())
        _por(e, cj.COBERTURA, base=tr.base, paineis=2)
        for x in (0.0, VAO, 2 * VAO):
            _por(e, cj.VERTICAL, [(x, 0.0, 0.0), (x, PASSO, 0.0), (x, PASSO, H), (x, 0.0, H)], u=(0.0, 1.0, 0.0), normal=(1.0, 0.0, 0.0))
    tl = _por(e, cj.COBRIR, base=list(tr.barras.values())[:1], **{"rincao": cj.RETANGULAR, **dict(telha)})
    return p, e, tr, tl


def _calha(e, tl):
    pag = fc.paginar(e, tl)
    (r,) = [f.rincao for f in pag.faces if f.rincao]
    return pag, r


def _linhas(e, tr) -> list:
    return sorted((b for b in _das(e, tr).values() if b.funcao == "Terça" and min(b.inicio[1], b.fim[1]) < 0.01), key=lambda b: b.inicio[0])


# --- terças ---------------------------------------------------------------------------------------------------------
def test_as_tercas_abrem_lugar_para_a_calha():
    """De 30 em 30 cm da linha do encontro, na inclinação. Painel de 1,5075 m: a faixa da terça de baixo vai da linha ao meio do painel que sobrou."""
    _p, e, tr, _tl = naves()
    b, recuo = _linhas(e, tr), 0.30 * COS
    assert len(b) == 20
    assert [x.inicio[0] for x in b[8:12]] == pytest.approx([10.5, 12 - recuo, 12 + recuo, 13.5], abs=1e-6)
    beira = b[0].inicio[2]                                   # as duas naves nascem na mesma altura
    assert b[9].inicio[2] == pytest.approx(beira + 0.1 * recuo, abs=1e-6) == b[10].inicio[2]
    painel = 1.5 / COS
    faixa = 0.30 + (painel - 0.30) / 2
    assert [x.carga_permanente for x in b[9:11]] == pytest.approx([0.10 * faixa] * 2, abs=1e-6)
    assert [x.carga_variavel for x in b[9:11]] == pytest.approx([0.25 * faixa * COS] * 2, abs=1e-6)


def test_o_portico_recebe_o_telhado_todo_e_a_agua_da_calha():
    """Sobrecarga de 0,25 kN/m² em 24 × 15 m e, com a calha, mais 15,20 m de 0,60 kN/m de água."""
    for tercas, telha, agua in (({"calha": cj.UMA}, {"rincao": cj.SEM_CALHA}, 0.0), ({}, {}, 15.2 * AGUA)):
        p, e, _tr, _tl = naves(tercas, telha, travada=True)
        snap = pdm.portico_resolvido(p, e)[0]
        assert not [d for d in snap.diagnosticos if d.gravidade == "erro"]
        r = ss.resolver_snapshot(snap, "Variável")
        assert abs(sum(x[2] for x in r.reacoes.values())) == pytest.approx(0.25 * 24 * 15 + agua, rel=1e-3)


def _escoras(e, tr) -> list:
    return [b for b in _das(e, tr).values() if b.funcao == "Barra"]


def _refeita(e, tr, **muda):
    tr = copy.deepcopy(next(c for c in e.conjuntos_metalicos if c.id == tr.id))
    tr.parametros.update(muda)
    cm.aplicar(e, cj.lancar(e, tr))
    return next(c for c in e.conjuntos_metalicos if c.id == tr.id)


def test_escora_no_lugar_da_terca_que_saiu():
    """TQ 80 com o topo 2 cm embaixo da terça de 200 mm: o eixo desce 100 + 20 + 40 = 160 mm."""
    _p, e, tr, _tl = naves()
    assert len(_escoras(e, tr)) == 3 and {b.perfil for b in _escoras(e, tr)} == {"TQ 80 × 3,00"}
    for b in _escoras(e, tr):
        assert b.inicio[0] == b.fim[0] == pytest.approx(VAO) and b.comprimento == pytest.approx(PASSO)
        assert b.desloc_altura == pytest.approx(-0.16)
    for k in ({"tercas": {"escora_calha": False}}, {"tercas": {"calha": cj.UMA}, "telha": {"rincao": cj.SEM_CALHA}}):
        _p, e, tr, _tl = naves(**k)
        assert not _escoras(e, tr)


def test_a_escora_acompanha_a_troca_dos_perfis():
    """W 310 × 21,0 (h = 303 mm): 151,5 + 20 + 40 = 211,5 mm. TQ 100: 100 + 20 + 50 = 170 mm. As terças postas à mão em outra altura guardam a delas e não a passam à escora."""
    for muda, desce in (({"perfil": "W 310 × 21,0"}, 0.2115), ({"perfil_escora": "TQ 100 × 3,00"}, 0.17)):
        _p, e, tr, _tl = naves()
        tr = _refeita(e, tr, **muda)
        assert [b.desloc_altura for b in _escoras(e, tr)] == pytest.approx([-desce] * 3)
    _p, e, tr, _tl = naves({"calha": cj.UMA}, {"rincao": cj.SEM_CALHA})
    for b in _das(e, tr).values():
        b.desloc_altura = 0.14
    tr = _refeita(e, tr, calha=cj.DUAS)
    assert [b.desloc_altura for b in _escoras(e, tr)] == pytest.approx([-0.16] * 3)
    assert {b.desloc_altura for b in _das(e, tr).values() if b.funcao == "Terça"} == {0.14}
    tr = _refeita(e, tr, espacamento=1.4)
    assert {b.desloc_altura for b in _das(e, tr).values() if b.funcao == "Terça"} == {0.14}


@pytest.mark.parametrize(("k", "falta", "alma"), [({}, False, "De pé"), ({"viga": -0.2}, False, "De pé"), ({"tercas": {"escora_calha": False}}, True, "De pé"),
                                                  ({"tercas": {"escora_calha": False}}, True, "Deitada")])
def test_o_x_da_cobertura_tem_a_escora(k, falta, alma):
    """Nos nós do X na linha da calha tem de haver uma barra de pórtico a pórtico. A viga dos pilares passa por outro nó e não a substitui."""
    from estructo.aco import verificacao_edificio as ve
    p, e, tr, _tl = naves(travada=True, alma=alma, **k)
    r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
    # sem a escora nada segura os banzos na calha: os dois flambam de lado como um só, do nó do X de uma água ao da outra (D-3737)
    da_calha = [q for q in r.perfis if q.tipo == "Banzo" and q.nome.endswith(("1.1-BS2", "1.2-BS2", "2.1-BS1", "2.2-BS1"))]
    de_lado = 0 if alma == "Deitada" else 1                   # com o U deitado (MET.37), é o eixo de maior inércia que resiste para fora da tesoura
    assert len(da_calha) == 4 and all(q.flambagem[de_lado] == pytest.approx((2 if falta else 1) * math.hypot(3.0, 0.3), rel=1e-6) for q in da_calha)
    assert not falta or alma == "Deitada" or not any(q.ok for q in da_calha)
    if not k:                                                # NBR 8800, 5.3.4.1: a escora de 5 m em TQ 80 fica em λ ≤ 200. r = √((80² + 74²)/12) = 31,5 mm; λ = 159; 159/200 = 0,80
        usos = [max(v.aproveitamento for v in q.verificacoes) for q in r.perfis if q.nome in {b.nome for b in _escoras(e, tr)} and q.verificacoes]
        assert len(usos) == 3 and max(usos) == pytest.approx(5000 / math.sqrt((80 ** 2 + 74 ** 2) / 12) / 200, rel=0.02)
        tercas = [max(v.aproveitamento for v in q.verificacoes) for q in r.perfis if q.tipo == "Terça" and q.verificacoes]
        assert max(tercas) < 1.0


def test_agua_de_duas_tercas():
    """Naves de 12 m e 6 m com terças a cada 3 m: a água de 3 m da segunda tem só a de baixo e a de cima, e a calha entra do mesmo jeito."""
    for inclinacao in (0.10, 0.20):
        _p, e, tr, tl = naves({"posicao": cj.ESPACAMENTO, "espacamento": 3.1}, segunda={"inclinacao": inclinacao}, vao=6.0)
        b = _linhas(e, tr)
        assert sum(1 for x in b if x.inicio[0] > VAO) == 4
        pag, r = _calha(e, tl)
        assert not any("onde pôr" in a for a in pag.avisos) and r.beiral.projecao == pytest.approx(6.0 + 3.0, abs=1e-6)
        correntes = _das(e, _por(e, cj.CORRENTES, base=[next(iter(tr.barras.values()))])).values()
        assert not [q for q in correntes if (q.inicio[0] - VAO) * (q.fim[0] - VAO) < 0]


def test_arco_ao_lado_de_duas_naves_retas():
    """O arco de uma terceira nave não tira a calha entre as duas retas, e entre a reta e ele não entra calha."""
    _p, e, tr, _tl = naves()
    e.conjuntos_metalicos[:] = [c for c in e.conjuntos_metalicos if c.tipo == cj.TESOURA]
    ids = {i for c in e.conjuntos_metalicos for i in c.barras.values()}
    e.barras_metalicas[:] = [b for b in e.barras_metalicas if b.id in ids]
    arco = _por(e, cj.TESOURA, [(2 * VAO, 0.0, H), (3 * VAO, 0.0, H)], quantidade=4, contorno=cj.ARCO)
    altos = [i for c in e.conjuntos_metalicos for i in _superiores(c)]
    assert arco in e.conjuntos_metalicos or arco.id in {c.id for c in e.conjuntos_metalicos}
    tr = _por(e, cj.TERCAS, base=altos, cumeeira=cj.DUAS, calha=cj.DUAS)
    pag = fc.paginar(e, _por(e, cj.COBRIR, base=list(tr.barras.values())[:1], rincao=cj.RETANGULAR))
    (r,) = [f.rincao for f in pag.faces if f.rincao]
    assert r.beiral.origem[0] == pytest.approx(VAO, abs=1e-6)


def test_peca_no_lugar_da_calha_e_condutor_na_escora():
    """O fundo do suporte fica em 6,50 + 0,1·0,2985 + 0,0706 − 0,15 − 0,007 = 6,444 m: a viga com o topo a 6,50 m entra na calha; a de topo a 6,30 m, não.
    Com 25 cm de fundo, o condutor de 10 cm vai de 0,5 a 10,5 cm do meio e bate na escora, que tem 4 cm de cada lado; com 40 cm, começa em 8 cm."""
    for z, bate in ((0.0, True), (-0.20, False)):
        _p, e, _tr, tl = naves(viga=z)
        assert any("V4" in a and "no lugar da calha" in a for a in fc.paginar(e, tl).avisos) == bate
    for b, bate in ((0.25, True), (0.40, False)):
        _p, e, _tr, tl = naves(telha={"rincao_b": b})
        assert any("O condutor" in a and "TR1-E1.1" in a for a in fc.paginar(e, tl).avisos) == bate


def test_a_corrente_nao_passa_dentro_da_calha():
    _p, e, tr, _tl = naves()
    b = _das(e, _por(e, cj.CORRENTES, base=[next(iter(tr.barras.values()))]))
    def entre(x0):
        return [q for q in b.values() if (q.inicio[0] - x0) * (q.fim[0] - x0) < 0]
    assert not entre(VAO) and len(entre(VAO / 2)) == len(entre(1.5 * VAO)) == 3


def test_sem_lugar_para_as_duas():
    with pytest.raises(cm.ComandoRecusado, match="não cabem"):
        naves({"posicao": cj.ESPACAMENTO, "espacamento": 0.5, "da_calha": 0.45})


def test_uma_terca_so_avisa_e_nao_poe_calha():
    _p, e, tr, tl = naves({"calha": cj.UMA})
    pag = fc.paginar(e, tl)
    assert len(_linhas(e, tr)) == 19 and not any(f.rincao for f in pag.faces)
    assert any("Uma de cada lado" in a for a in pag.avisos) and cc.do_edificio(e) == ([], [])


def test_arquivo_antigo_segue_com_uma_terca_e_sem_calha():
    p, e, tr, tl = naves({"calha": cj.UMA}, {"rincao": cj.SEM_CALHA})
    d = para_dicionario(p)

    def tirar(x):
        if isinstance(x, dict):
            if x.get("tipo") in (cj.TERCAS, cj.COBRIR) and "parametros" in x:
                for k in ("calha", "da_calha", "escora_calha", "perfil_escora") if x["tipo"] == cj.TERCAS else ("rincao", "rincao_a", "rincao_b"):
                    x["parametros"].pop(k, None)
            for y in x.values():
                tirar(y)
        elif isinstance(x, list):
            for y in x:
                tirar(y)
    tirar(d)
    (antigo,) = de_dicionario(d).edificios if hasattr(p, "edificios") else (de_dicionario(d).edificio,)
    macro = next(c for c in antigo.conjuntos_metalicos if c.id == tr.id)
    assert macro.parametros["calha"] == cj.UMA
    cm.aplicar(antigo, cj.lancar(antigo, copy.deepcopy(macro)))
    assert len(_linhas(antigo, next(c for c in antigo.conjuntos_metalicos if c.id == tr.id))) == 19


# --- geometria da calha ---------------------------------------------------------------------------------------------
def test_a_telha_das_duas_aguas_entra_8_cm():
    _p, e, _tr, tl = naves()
    pag, r = _calha(e, tl)
    (calha,) = [x for x in pag.pecas if x.tipo == ar.CALHA]
    pts = np.array([q for aba in calha.abas for q in aba])
    assert (pts[:, 0].min(), pts[:, 0].max()) == pytest.approx((VAO - 0.20, VAO + 0.20), abs=1e-6)
    assert np.ptp(pts[:, 1]) == pytest.approx(15.2, abs=1e-3)
    pontas = {}
    for c in pag.chapas:                                     # a face de baixo da telha, onde ela pinga
        xs = [pag.faces[c.face].no_espaco(*q, 0.0)[0] for q in c.contorno]
        pontas.setdefault(c.face, []).extend(xs)
    dentro = [max(x) - (VAO - 0.20) for x in pontas.values() if max(x) < VAO and max(x) > VAO - 1] + [VAO + 0.20 - min(x) for x in pontas.values() if VAO < min(x) < VAO + 1]
    assert dentro == pytest.approx([0.08, 0.08], abs=1e-3)
    assert not any("Calha" in f.arremates for f in pag.faces if f.rincao)


def test_perfil_e_parafuso_a_mao():
    """Com a origem no eixo da terça e ξ para a calha: a face da telha está em (0,1 − ξ·sen)/cos. No lado da calha, ξ = 0,30·cos − 0,20 = 0,09851 e z = 0,09065. O lado acaba 2 cm abaixo,
    o suporte 1 cm abaixo dele e o parafuso no meio da aba de 6 cm: z = 0,03065. Ali a alma, a 37,5 mm do eixo da terça, está em ξ = (0,0375 + z·sen)/cos = 0,04075."""
    _p, e, _tr, tl = naves()
    _pag, r = _calha(e, tl)
    xi = 0.30 * COS - 0.20
    z = (0.1 - xi * SEN) / COS - 0.02 - 0.01 - 0.03
    assert z == pytest.approx(0.030648, abs=1e-6)
    for k in (0, 1):
        assert r.no_parafuso_de(k) == pytest.approx(((0.0375 + z * SEN) / COS, z), abs=1e-5)
    assert r.perfil[1][1] - r.perfil[2][1] == pytest.approx(0.15)
    # o suporte abraça a calha sem cortá-la e fica entre as almas
    caminho = r.caminho_do_suporte()
    assert min(q[1] for q in caminho) < r.perfil[2][1] and caminho[2][0] < -0.20 and caminho[5][0] > 0.20
    assert max(abs(q[0]) for q in caminho) < 0.30 * COS
    assert not any("não cabe" in a for a in r.avisos())


def test_momento_do_suporte_a_mao():
    """Biapoiada em −0,3 e +0,5 m, 10 kN em 0,40 m: R_A = 10·0,5/0,8 = 6,25; cortante nulo a 0,25 m da ponta da carga; M = 6,25·0,35 − 25·0,25²/2 = 1,40625."""
    m, na_a = ct.momento_no_suporte(10.0, -0.3, 0.5, 0.4)
    assert (m, na_a) == pytest.approx((1.40625, 0.625))
    # na calha: vão de 2·0,25776 m, M = P·(vão/4 − b/8). São 16 suportes em 15,20 m, 0,95 m cada. P = 1,5·[0,95·(0,60 + 0,00065·77,01·0,73) + 77·0,0381·0,00635·0,8155] = 0,9299 kN
    _p, e, _tr, tl = naves()
    _pag, r = _calha(e, tl)
    assert len(r.posicoes_dos_suportes(*r.beiral.faixas[0])) == 16 and r.barra[0] == '1.1/2" × 1/4"'
    assert r.momento == pytest.approx(0.9299 * (0.25776 / 2 - 0.05), rel=2e-3)
    assert r.resistente == pytest.approx(38.1 * 6.35 ** 2 / 4 * 250 / 1.1 / 1e6, rel=1e-3) and r.momento < r.resistente


def test_vazao_das_duas_aguas():
    """NBR 10844: (a + h/2)·comprimento de cada água, com a = 6,00 m até a linha do encontro e h = 0,60 m; metade para o condutor de cada ponta."""
    _p, e, _tr, tl = naves()
    pag, r = _calha(e, tl)
    assert r.no_condutor == pytest.approx(150 * 2 * (6.0 + 0.3) * 15.2 / 2 / 60, rel=2e-3)
    assert r.lamina < r.util and "25 anos" in r.nota() and "ladrão" in r.nota()
    # o condutor de 10 cm fica a 3 cm da face do pilar da ponta, e no fundo da calha, a 2 cm do lado
    (ts,) = r.condutores
    meia = max(m for _t, m in r.pilares)
    assert (ts[0], ts[1]) == pytest.approx((meia + 0.05 + 0.03, 15.0 - meia - 0.05 - 0.03), abs=2e-3)
    for x in (x for x in pag.pecas if x.tipo == ar.CONDUTOR):
        assert abs(np.mean([q[0] for aba in x.abas for q in aba]) - VAO) == pytest.approx(0.20 - 0.02 - 0.05, abs=1e-3)


# --- peso nas terças ------------------------------------------------------------------------------------------------
def test_o_peso_se_divide_entre_as_duas_tercas():
    _p, e, _tr, tl = naves()
    _pag, r = _calha(e, tl)
    cargas, falhas = cc.do_edificio(e)
    assert not falhas and len(cargas) == 32 and sum(c.variavel for c in cargas) == pytest.approx(15.2 * AGUA, rel=1e-6)
    de_um = [c for c in cargas if c.ponto[0] < VAO]
    assert len(de_um) == 16 and sum(c.variavel for c in de_um) == pytest.approx(15.2 * AGUA / 2, rel=1e-6)
    for c in cargas:                                         # rente à alma, para o lado da calha, e sem empuxo
        assert c.braco == pytest.approx(0.04075, abs=1e-4) and c.empuxo == 0.0 and c.altura == pytest.approx(0.03065, abs=1e-4)
        assert abs(c.barra.inicio[0] - VAO) < 0.31 and c.fora[0] == pytest.approx(1.0 if c.ponto[0] < VAO else -1.0)


def test_aguas_diferentes():
    """A segunda nave a 20 %: a terça dela fica a 0,30/√1,04 da linha e a alma, em outra posição. A soma e os momentos em torno do meio da calha fecham."""
    _p, e, _tr, tl = naves(segunda={"inclinacao": 0.20})
    _pag, r = _calha(e, tl)
    assert sorted(r.distancias) == pytest.approx([0.30 / math.sqrt(1.04), 0.30 * COS], abs=1e-5)
    # o lado da calha acaba 2 cm abaixo da telha mais baixa das duas
    telhas = [z + 0.1 * math.hypot(1, t) - t * (d - 0.20) for z, d, t in ((0.1 * 0.30 * COS, 0.30 * COS, 0.1), (0.2 * 0.30 / math.sqrt(1.04), 0.30 / math.sqrt(1.04), 0.2))]
    assert r.no_lado == pytest.approx(min(telhas) - 0.02, abs=1e-5)
    cargas, falhas = cc.do_edificio(e)
    a, b = ([c for c in cargas if (c.ponto[0] < VAO) == lado] for lado in (True, False))
    assert not falhas and sum(c.variavel for c in cargas) == pytest.approx(15.2 * AGUA, rel=1e-6)
    assert sum(c.variavel * (c.ponto[0] - VAO) for c in a + b) == pytest.approx(0.0, abs=1e-4)           # as pontas das barras são gravadas com 1 µm
    assert sum(c.variavel for c in a) != pytest.approx(sum(c.variavel for c in b), rel=1e-3)
    assert r.no_condutor == pytest.approx(150 * (6.3 + 6.6) * 15.2 / 2 / 60, rel=2e-3)


@pytest.mark.parametrize("tercas", [{"aberta": cj.MESMO_LADO}, {"apoio": cj.CONTINUAS}, {"apoio": cj.COM_TRANSPASSE, "transpasse": 0.4}, {"perfil": "W 200 × 15,0"}])
def test_outras_tercas(tercas):
    """Todo suporte acha a terça dos dois lados, e o ponto da carga fica na face da alma dela, conferida no sólido: 0,5 mm antes há aço e 0,5 mm depois não."""
    from shapely.geometry import Point, Polygon

    from estructo.geometria import solidos_metalicos as sm
    from estructo.modelo.perfis_metalicos import catalogo, contorno
    try:
        _p, e, _tr, tl = naves(tercas)
    except cm.ComandoRecusado as erro:
        pytest.fail(str(erro))
    _pag, r = _calha(e, tl)
    cargas, falhas = cc.do_edificio(e)
    assert not falhas and sum(c.variavel for c in cargas) == pytest.approx(15.2 * AGUA, rel=1e-6)
    for lado in (True, False):
        c = next(c for c in cargas if (c.ponto[0] < VAO) == lado)
        s = sm.da_barra(e, c.barra)[0]
        secao = Polygon([(q[0], q[2]) for q in s.vertices[:len(contorno(catalogo()[c.barra.perfil]))]])
        x, z = c.ponto[0], c.ponto[2]
        assert secao.contains(Point(x - 5e-4 * c.fora[0], z)) and not secao.contains(Point(x + 5e-4 * c.fora[0], z))


def test_avisos_de_espaco():
    assert any("não cabe entre as terças" in a for a in fc.paginar(*(lambda n: (n[1], n[3]))(naves({"da_calha": 0.25}))).avisos)
    assert any("bate na viga" in a for a in fc.paginar(*(lambda n: (n[1], n[3]))(naves(telha={"rincao_a": 0.25}))).avisos)
    _p, e, _tr, tl = naves()
    assert not any("cabe" in a or "bate" in a for a in fc.paginar(e, tl).avisos)


def test_beiral_e_rincao_juntos():
    """Duas calhas no beiral e uma no meio: as cargas são a soma das três, e a chuva sem dados conta as áreas de todas."""
    _p, e, _tr, tl = naves(telha={"calha": cj.RETANGULAR})
    pag, _r = _calha(e, tl)
    assert sum(1 for x in pag.pecas if x.tipo == ar.CALHA) == 3
    assert sum(c.variavel for c in cc.do_edificio(e)[0]) == pytest.approx(15.2 * (AGUA + 2 * 10 * 0.25 * 0.15), rel=1e-6)


def test_solidos_nao_se_cortam():
    """A calha, os suportes, a escora, as terças e o condutor: nenhum contorno entra no do outro, no corte de um suporte."""
    from estructo.geometria.solidos_fechamento import de_fechamentos
    _p, e, tr, _tl = naves()
    solidos = [s for xs in de_fechamentos(e).values() for s in xs if s.arremate in ar.DA_CALHA]
    assert {s.arremate for s in solidos} == {ar.CALHA, ar.SUPORTE, ar.PINGADEIRA, ar.CONDUTOR}
    fundo = min(v[2] for s in solidos if s.arremate == ar.SUPORTE for v in s.vertices)
    escora = next(b for b in _das(e, tr).values() if b.funcao == "Barra")
    assert escora.inicio[2] + escora.desloc_altura + 0.04 < fundo
    for s in (s for s in solidos if s.arremate == ar.CONDUTOR):
        xs = [v[0] - VAO for v in s.vertices]
        assert min(xs) > 0.04 + 0.01 or max(xs) < -0.05
    baixo_da_terca = min(b.inicio[2] - 0.1 / COS for b in _linhas(e, tr)[9:11])
    assert fundo > baixo_da_terca - 0.02


# --- prancha --------------------------------------------------------------------------------------------------------
def test_prancha_com_o_corte_da_calha_entre_aguas():
    p, e, _tr, tl = naves()
    docs = _docs(p, e)
    detalhes = _textos(docs[f"Detalhes do telhamento - {tl.nome}"])
    assert any(t.endswith("CALHA ENTRE ÁGUAS") for t in detalhes) and any(t.endswith("CALHA ENTRE ÁGUAS NO CONDUTOR") for t in detalhes)
    assert detalhes.count("80") == 2 and {"400", "150", f"{600 * COS:.0f}"} <= set(detalhes)
    assert any("SUPORTE DA CALHA 1.1/2\" × 1/4\" A CADA 1000 mm" in t for t in detalhes) and "EM FURO OBLONGO NA HORIZONTAL" in detalhes
    planta = _textos(docs[f"Planta de telhamento - {tl.nome}"])
    assert "Calha, 0,65 mm" in planta and sum(t.endswith("Ø100") and "-A" in t for t in planta) == 2
    assert any("Calha entre águas com caimento" in t for t in planta)

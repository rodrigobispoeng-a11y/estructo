"""VE.1–VE.4 (16/12/2026, pedido do Eng. Rodrigo: «notei grandes gargalos no visualizador de grelha e pórtico espacial»;
«a grelha não linear fica sendo refeita toda vez que tento verificar a flecha»).

Otimizações SEM mudança de resultado: os oráculos são as funções de antes, valor a valor, no próprio teste.
- `ve.cores_tqs` (em bloco) × `ve.cor_tqs` (um valor por vez): iguais bit a bit, com e sem laje, legenda nula;
  `ve.cores_escala` × `ve.cor_escala` nas outras escalas.
- `ve.cena` (combinação em bloco, VE.3) × `_Avaliador.componente` estação a estação num avaliador novo: mesmos valores
  exatos (a soma compensada do `sum()` do Python e o `max`/`min` da envoltória), na combinação, no caso e na envoltória.
- `flechas_guardadas.calcular`: o mesmo modelo calcula uma vez (sessão); a obra aberta de novo lê do disco; modelo
  mudado calcula de novo (regra do G3).
"""
from __future__ import annotations

import math
import random

import numpy as np
import pytest

from estructo.analitico import visualizador_esforcos as ve


def _valores(n=4000, semente=7):
    r = random.Random(semente)
    vs = [r.uniform(-120.0, 80.0) for _ in range(n)]
    return vs + [0.0, -0.0, 80.0, -120.0, 1e-12, -1e-12]


@pytest.mark.parametrize("lo, hi", [(-120.0, 80.0), (0.0, 50.0), (-30.0, 0.0), (5.0, 5.0)])
def test_cores_tqs_igual_a_cor_tqs(lo, hi):
    vs = _valores()
    leg = ve.legenda_tqs(lo, hi)
    lajes = [i % 3 == 0 for i in range(len(vs))]
    bloco = ve.cores_tqs(vs, lo, hi, leg, laje=np.array(lajes))
    um = [ve.cor_tqs(v, lo, hi, leg, laje=lj) for v, lj in zip(vs, lajes)]
    assert bloco.tolist() == [list(c) for c in um]
    assert ve.cores_tqs(vs, lo, hi, leg).tolist() == [list(ve.cor_tqs(v, lo, hi, leg)) for v in vs]


@pytest.mark.parametrize("laje", [False, True])
def test_cores_tqs_fora_da_legenda_igual_a_cor_tqs(laje):
    """VE.12: as pontas da tabela (abaixo da 1ª âncora, acima da última, ±inf e NaN) e as próprias âncoras, valor a
    valor contra `cor_tqs` (o oráculo de antes)."""
    leg = ve.legenda_tqs(-120.0, 80.0)
    passo = 200.0 / ve.N_FAIXAS
    vs = [-500.0, 300.0, math.inf, -math.inf, math.nan, -120.0, 80.0, *(80.0 - passo * (k + 0.5) for k in range(14))]
    assert ve.cores_tqs(vs, -120.0, 80.0, leg, laje=laje).tolist() == \
        [list(ve.cor_tqs(v, -120.0, 80.0, leg, laje=laje)) for v in vs]


@pytest.mark.parametrize("lo, hi", [(-75.0, 65.0), (-1e-3, 100.0), (-100.0, 1e-3), (-125.0, 75.0), (-0.5, 0.5)])
def test_cores_tqs_laje_perto_da_ancora_do_zero(lo, hi):
    """VE.12: barras e lajes numa passada (o segmento da laje pela contagem das âncoras); a âncora do zero exatamente numa
    âncora da escala (-75, 65), abaixo da 1ª (-0,001, 100) e acima da última (-100, 0,001), e valores densos em volta
    dela e nas âncoras, valor a valor contra `cor_tqs`."""
    leg = ve.legenda_tqs(lo, hi)
    passo = (hi - lo) / ve.N_FAIXAS
    vs = [hi - passo * (k / 8.0 + 0.5) for k in range(-24, 14 * 8 + 24)] + [0.0, -0.0, lo, hi, math.nan]
    vs += [v + d for v in (0.0, lo, hi) for d in (1e-12, -1e-12, passo / 3, -passo / 3)]
    lajes = np.array([i % 2 == 0 for i in range(len(vs))])
    um = [list(ve.cor_tqs(v, lo, hi, leg, laje=bool(lj))) for v, lj in zip(vs, lajes)]
    assert ve.cores_tqs(vs, lo, hi, leg, laje=lajes).tolist() == um
    assert ve.cores_tqs(vs, lo, hi, leg, laje=True).tolist() == [list(ve.cor_tqs(v, lo, hi, leg, laje=True)) for v in vs]


@pytest.mark.parametrize("escala", ["viridis", "divergente", "cinza"])
def test_cores_escala_igual_a_cor_escala(escala):
    vs = _valores(500)
    leg = ve.legenda_escala(escala, -120.0, 80.0)
    assert ve.cores_escala(escala, vs, -120.0, 80.0, leg).tolist() == \
        [list(ve.cor_escala(escala, v, -120.0, 80.0, leg)) for v in vs]


@pytest.fixture(scope="module")
def grelha():
    from estructo.analitico import vista as va
    from estructo_ui.janelas import visualizador_esforcos as vz
    from test_global_rapido_pg23 import _caso_duas_plantas
    proj, ed = _caso_duas_plantas()
    chave = next(c for _r, c in va.modelos_do_edificio(ed) if c and not va.chave_da_grelha(c)[1])
    return vz.resolver_modelo(proj, ed, chave)


def test_cena_em_bloco_igual_a_componente(grelha):
    from estructo.analitico import visualizador_grelha as vg
    snap, res, combs, _av = grelha
    av = ve.avaliador(snap, res)
    escolhas = [combs[0], combs[-1], vg.combinacao_do_caso(snap.casos[0].id), *vg.envoltorias(combs)[:2]]
    for c in escolhas:
        for g in ("My", "Vz", "N", "T"):
            cena = ve.cena(snap, res, c, g, divisoes=5, avaliador=av)
            oraculo = ve.avaliador(snap, res)          # novo: o caminho de antes, estação a estação
            k = ve.GRANDEZAS[g][1]
            n = 0
            for bid, d in cena.diagramas.items():
                from estructo.analitico import combinacoes as cm
                ests = cm.estacoes(snap, bid, 5)
                assert [p.t for p in d.pontos] == [e.x for e in ests]
                for p, est in zip(d.pontos, ests):
                    esperado = oraculo.componente(c, est, k)
                    assert p.valor == esperado and type(p.valor) is type(esperado)
                    assert p.base == tuple(float(x) for x in cm.ponto_da_estacao(snap, est))
                    n += 1
            assert n > 0
            vals = [p.valor for d in cena.diagramas.values() for p in d.pontos]
            assert (cena.maximo, cena.minimo) == (max(vals), min(vals))


def test_atores_pelos_vetores_iguais_aos_pelos_pontos(grelha):
    """VE.9: os atores feitos pelos vetores da cena (e pela estrutura guardada das barras, na 2ª vez) × os feitos pelos
    `PontoDiagrama` (oráculo: o caminho de antes, a mesma cena com `vetores = None`): os mesmos arrays em todos os
    atores, em esforço e em deslocamento, com hachuras, cores e valores."""
    from dataclasses import replace

    from vtkmodules.util.numpy_support import vtk_to_numpy

    from estructo.analitico import visualizador_grelha as vg
    from estructo_ui.janelas import visualizador_esforcos as vz
    snap, res, combs, _av = grelha
    av = ve.avaliador(snap, res)

    def arrays(atores):
        saida = {}
        for nome, lista in atores.items():
            for i, a in enumerate(lista):
                m = a.GetMapper()
                poly = m.GetInput() if hasattr(m, "GetInput") and m.GetInput() is not None else None
                if poly is None:
                    continue
                pd = poly.GetPointData()
                partes = [vtk_to_numpy(poly.GetPoints().GetData()).tobytes()] if poly.GetPoints() else []
                for celulas in (poly.GetLines(), poly.GetPolys()):
                    partes.append(vtk_to_numpy(celulas.GetConnectivityArray()).tobytes())
                for k in range(pd.GetNumberOfArrays()):
                    partes.append(vtk_to_numpy(pd.GetArray(k)).tobytes())
                saida[(nome, i)] = partes
        return saida
    for c in (combs[0], vg.envoltorias(combs)[0]):
        for g in ("My", "D"):
            cena = ve.cena(snap, res, c, g, divisoes=5, avaliador=av)
            assert cena.vetores is not None
            pelos_pontos = replace(cena, vetores=None)
            esperado = arrays(vz.atores_diagramas(pelos_pontos, 0.7))
            assert esperado
            for _vez in range(2):                      # a 2ª pela estrutura guardada
                assert arrays(vz.atores_diagramas(cena, 0.7)) == esperado


def test_selecao_e_transparencia_nao_refazem_os_diagramas(grelha, monkeypatch):
    """VE.2: o clique troca só o ator da seleção; o deslizante só a opacidade do cheio."""
    from estructo_ui.janelas import visualizador_esforcos as vz
    from test_global_rapido_pg23 import _caso_duas_plantas
    proj, ed = _caso_duas_plantas()
    from estructo.analitico import vista as va
    pav_id = next(c for _r, c in va.modelos_do_edificio(ed) if c and not va.chave_da_grelha(c)[1])
    j = vz.VisualizadorEsforcos(proj, ed, pav_id, "My", resolver=lambda *_a: grelha, em_segundo_plano=False)
    try:
        chamadas = []
        original = vz.atores_diagramas
        monkeypatch.setattr(vz, "atores_diagramas", lambda *a, **k: chamadas.append(1) or original(*a, **k))
        cheio = j._atores["cheio"][0]
        el = next(iter(j.cena.diagramas.values())).elemento_id
        j.escolher(el)
        assert "selecao" in j._atores and j._atores["cheio"][0] is cheio
        assert list(j._atores) == [k for k in vz.ORDEM_ATORES if k in j._atores]
        j.transparencia_diagrama.setValue(40)
        assert cheio.GetProperty().GetOpacity() == pytest.approx(0.6)
        assert chamadas == []
        j.escolher("")
        assert "selecao" not in j._atores and chamadas == []
    finally:
        j.close()


class _Contador:
    def __init__(self):
        self.n = 0

    def __call__(self, projeto, edificio, pav_id, ocorrencia):
        self.n += 1
        return {"pavimento": pav_id, "w": {"n1": 0.001 * self.n}}


def test_flechas_guardadas_uma_vez_por_modelo(tmp_path, monkeypatch):
    from estructo.analitico import flechas_guardadas as fgd
    from estructo.modelo import arquivo as arq
    from test_global_rapido_pg23 import _caso_duas_plantas
    monkeypatch.setenv("ESTRUCTO_MEMORIA_GLOBAL", str(tmp_path / "memoria"))
    fgd.esquecer()
    proj0, _ed = _caso_duas_plantas()       # como vem do arquivo (a ordem de alguns dicionários é a do arquivo)
    arq.salvar(proj0, str(tmp_path / "caso.estr"))
    proj = arq.abrir(str(tmp_path / "caso.estr"))
    ed = proj.edificios[0]
    pav = ed.pavimentos[1].id
    conta = _Contador()
    a = fgd.calcular(proj, ed, pav, calcular_=conta)
    b = fgd.calcular(proj, ed, pav, calcular_=conta)
    assert conta.n == 1 and b is a
    # a obra aberta de novo (nada na sessão): do disco, igual
    caminho = tmp_path / "obra.estr"
    arq.salvar(proj, str(caminho))
    fgd.esquecer()
    proj2 = arq.abrir(str(caminho))
    ed2 = proj2.edificios[0]
    c = fgd.calcular(proj2, ed2, pav, calcular_=conta)
    assert conta.n == 1 and c == a
    assert fgd.guardadas(proj2, ed2, pav) == a
    # outro pavimento e modelo mudado: calcula de novo
    fgd.calcular(proj2, ed2, ed2.pavimentos[2].id, calcular_=conta)
    assert conta.n == 2
    ed2.pavimentos[1].vigas.pop()
    assert fgd.guardadas(proj2, ed2, pav) is None
    fgd.calcular(proj2, ed2, pav, calcular_=conta)
    assert conta.n == 3
    fgd.esquecer()


def test_flechas_sem_memoria_em_disco_ficam_na_sessao(monkeypatch):
    from estructo.analitico import flechas_guardadas as fgd
    from test_global_rapido_pg23 import _caso_duas_plantas
    monkeypatch.setenv("ESTRUCTO_MEMORIA_GLOBAL", "")
    fgd.esquecer()
    proj, ed = _caso_duas_plantas()
    conta = _Contador()
    fgd.calcular(proj, ed, ed.pavimentos[1].id, calcular_=conta)
    fgd.calcular(proj, ed, ed.pavimentos[1].id, calcular_=conta)
    assert conta.n == 1
    fgd.esquecer()


def test_deslizante_do_modelo_3d_so_troca_o_alfa(grelha):
    """VE.5: com o Modelo 3D ligado, mexer na transparência troca só o canal alfa do lote transparente (o mesmo ator,
    sem refazer a malha); os bytes são os de refazer o lote inteiro (oráculo: `_montar_transparente` no fim)."""
    from vtkmodules.util.numpy_support import vtk_to_numpy

    from estructo.analitico import vista as va
    from estructo_ui.janelas import visualizador_esforcos as vz
    from test_global_rapido_pg23 import _caso_duas_plantas
    proj, ed = _caso_duas_plantas()
    j = vz.VisualizadorEsforcos(proj, ed, "", "My", resolver=lambda *_a: grelha, em_segundo_plano=False)
    try:
        j.acao_solido.setChecked(True)
        r = j.vista.renderer
        r.atualizar()
        lote = r.lote_transparente
        ator = lote.solido
        assert ator is not None
        for v in (50, 80, 20):
            j.transparencia.setValue(v)
            r.atualizar()
            assert lote.solido is ator
            depois = vtk_to_numpy(lote.solido.GetMapper().GetInput().GetCellData().GetScalars()).copy()
            r._montar_transparente()
            refeito = vtk_to_numpy(lote.solido.GetMapper().GetInput().GetCellData().GetScalars())
            assert depois.tolist() == refeito.tolist()
            assert set(depois[:, 3].tolist()) == {round((1 - v / 100) * 255)}
            ator = lote.solido
    finally:
        j.close()


def test_barra_no_pixel_em_bloco_igual_a_uma_a_uma(grelha):
    """VE.6: o clique projeta os traços todos de uma vez; a barra achada é a do caminho de antes (um pixel por ponta),
    em pixels espalhados pela tela, de duas câmeras."""
    from estructo_ui.janelas import visualizador_esforcos as vz
    from test_global_rapido_pg23 import _caso_duas_plantas
    proj, ed = _caso_duas_plantas()
    j = vz.VisualizadorEsforcos(proj, ed, "", "My", resolver=lambda *_a: grelha, em_segundo_plano=False)
    try:
        v = j.vista
        v.resize(640, 480)
        v.renderer.atualizar()
        r = random.Random(3)
        achados = 0
        for azimute in (0.0, 37.0):
            v.renderer.ren.GetActiveCamera().Azimuth(azimute)
            v.renderer.ren.ResetCameraClippingRange()
            w, h = v.renderer.ren.GetSize()
            # pixels perto das pontas projetadas (para achar barras) e soltos (para achar nada)
            pts = [v.pixel_do_ponto(t.a) for t in v.cena_analitica.tracos[:60]]
            alvos = [(x + r.uniform(-6, 6), y + r.uniform(-6, 6)) for x, y in pts]
            alvos += [(r.uniform(0, w), r.uniform(0, h)) for _ in range(60)]
            for x, y in alvos:
                novo, velho = v.barra_no_pixel(x, y), v.barra_no_pixel_um_a_um(x, y)
                assert novo == velho
                achados += novo is not None
        assert achados > 20
    finally:
        j.close()


def test_tabela_da_barra_preenchida_em_lote(grelha):
    """VE.6c: a tabela do elemento é preenchida com a largura presa e volta ao «pelo conteúdo» no fim; as larguras são
    as de medir cada coluna pelo conteúdo (o que o modo fazia célula a célula)."""
    from PySide6.QtWidgets import QHeaderView

    from estructo.analitico import vista as va
    from estructo_ui.janelas import visualizador_esforcos as vz
    from test_global_rapido_pg23 import _caso_duas_plantas
    proj, ed = _caso_duas_plantas()
    pav_id = next(c for _r, c in va.modelos_do_edificio(ed) if c and not va.chave_da_grelha(c)[1])
    j = vz.VisualizadorEsforcos(proj, ed, pav_id, "My", resolver=lambda *_a: grelha, em_segundo_plano=False)
    try:
        j.show()
        el = max(j.cena.diagramas.values(), key=lambda d: len(d.pontos)).elemento_id
        j.escolher(el)
        t = j.tabela
        assert t.rowCount() > 0 and t.item(0, t.columnCount() - 1) is not None
        cab = t.horizontalHeader()
        assert cab.sectionResizeMode(0) == QHeaderView.ResizeMode.ResizeToContents and t.updatesEnabled()
        larguras = [t.columnWidth(c) for c in range(t.columnCount())]
        cab.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        t.resizeColumnsToContents()
        assert [t.columnWidth(c) for c in range(t.columnCount())] == larguras
    finally:
        j.close()


def _iguais_com_sinal(a, b):
    import math
    return [float(x) for x in a] == list(b) and all(math.copysign(1.0, float(x)) == math.copysign(1.0, y)
                                                    for x, y in zip(a, b)) and all(type(y) is float for y in b)


def test_deslocamentos_em_bloco_iguais_a_um_a_um(grelha):
    """VE.6d: `cm.deslocamentos_em_bloco` (todas as barras de um caso em vetores) × `cm.deslocamento_na_estacao`
    (oráculo: o caminho de antes, estação a estação): os mesmos números bit a bit, com o sinal do zero, e as mesmas
    barras recusadas. Casos: a grelha de duas plantas (todas as barras e casos) e o balanço com duas cargas uniformes
    parciais e uma força no vão, junto de um caso com momento concentrado (recusado)."""
    from dataclasses import replace

    from estructo.analitico import combinacoes as cm
    from estructo.analitico import contrato as ct
    from test_solver_snapshot import _pilar_isolado
    snap, res, _c, _a = grelha
    p = _pilar_isolado()
    b = p.barras[0]
    p = ct.com_hash(replace(p, casos=(ct.CasoAnalise("Lateral", "ELS", "teste"), ct.CasoAnalise("M", "ELS", "teste")),
                            cargas=(ct.CargaBarra("Q1", "Lateral", b.id, (0.0, 2.0, -1.0), (), (0.0, 1.2)),
                                    ct.CargaBarra("Q2", "Lateral", b.id, (0.5, -3.0, 0.7), (), (0.8, 2.6))),
                            cargas_concentradas=(
                                ct.CargaConcentrada("P1", "Lateral", b.id, 1.7, (0.0, 10.0, 4.0), (0.0, 0.0, 0.0), ()),
                                ct.CargaConcentrada("M1", "M", b.id, 1.0, (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), ()))))
    n = recusas = 0
    for s, rs in ((snap, res), (p, cm.resolver_casos(p))):
        grupos = [(x.id, cm.estacoes(s, x.id, 7)) for x in s.barras if x.tipo != "elo_rigido"]
        for caso, r in rs.items():
            bloco = cm.deslocamentos_em_bloco(s, r, grupos)
            for bid, ests in grupos:
                try:
                    um = [cm.deslocamento_na_estacao(s, r, e) for e in ests]
                except (ValueError, ZeroDivisionError):
                    assert bid not in bloco
                    recusas += 1
                    continue
                assert len(bloco[bid]) == len(um)
                for a, c in zip(um, bloco[bid]):
                    assert _iguais_com_sinal(a, c), (bid, caso, a, c)
                    n += 1
    assert n > 1000 and recusas >= 1


def test_deslocamentos_da_cena_iguais_a_translacao(grelha):
    """VE.6d: a grandeza D da cena (translações dos casos em bloco) × `translacao` de um avaliador novo, estação a
    estação (o caminho de antes), na combinação, no caso e nas envoltórias."""
    import math

    from estructo.analitico import combinacoes as cm
    from estructo.analitico import visualizador_grelha as vg
    snap, res, combs, _av = grelha
    av = ve.avaliador(snap, res)
    for c in [combs[0], combs[-1], vg.combinacao_do_caso(snap.casos[0].id), *vg.envoltorias(combs)[:2]]:
        cena = ve.cena(snap, res, c, "D", divisoes=5, avaliador=av)
        oraculo = ve.avaliador(snap, res)
        n = 0
        for bid, d in cena.diagramas.items():
            for p, est in zip(d.pontos, cm.estacoes(snap, bid, 5)):
                u = oraculo.translacao(c, est)
                assert p.valor == math.sqrt(sum(x * x for x in u)) and p.direcao == ve._unitario(u)
                n += 1
        assert n > 0


def test_barra_sem_inercia_vai_pela_interpolacao_dos_nos():
    """VE.6: barra com E·I nulo numa direção (núcleo do pórtico da OBRA-7): `deslocamento_na_estacao` divide por zero;
    o bloco a deixa de fora e a grandeza D usa a interpolação linear dos nós, como nas barras recusadas (antes, a troca
    para D parava com ZeroDivisionError)."""
    from dataclasses import replace

    from estructo.analitico import combinacoes as cm
    from estructo.analitico import contrato as ct
    from estructo.analitico import visualizador_grelha as vg
    from test_solver_snapshot import _pilar_isolado
    s = _pilar_isolado()
    b = s.barras[0]
    s = ct.com_hash(replace(s, casos=(ct.CasoAnalise("Lateral", "ELS", "teste"),), cargas=(), cargas_concentradas=(
        ct.CargaConcentrada("P1", "Lateral", b.id, 1.0, (0.0, 10.0, 0.0), (0.0, 0.0, 0.0), ()),)))
    r = cm.resolver_casos(s)["Lateral"]
    s0 = ct.com_hash(replace(s, secoes=tuple(replace(x, iy=0.0) for x in s.secoes)))
    r0 = replace(r, hash_snapshot=s0.hash)
    ests = cm.estacoes(s0, b.id, 4)
    with pytest.raises(ZeroDivisionError):
        cm.deslocamento_na_estacao(s0, r0, ests[1])
    assert cm.deslocamentos_em_bloco(s0, r0, [(b.id, ests)]) == {}
    cena = ve.cena(s0, {"Lateral": r0}, vg.combinacao_do_caso("Lateral"), "D", divisoes=4)
    ui, uj = r0.deslocamentos[b.no_i], r0.deslocamentos[b.no_j]
    L = cm._comprimento(s0, b)
    for p, est in zip(cena.diagramas[b.id].pontos, ests):
        t = min(1.0, max(0.0, est.x / L))
        u = tuple(ui[k] + t * (uj[k] - ui[k]) for k in range(3))
        assert p.valor == pytest.approx(sum(x * x for x in u) ** 0.5, rel=1e-12, abs=1e-18)


def test_esforcos_em_bloco_iguais_a_um_a_um(grelha):
    """VE.6f: `cm.esforcos_em_bloco` (todas as barras de um caso em vetores) × `cm.esforcos_na_estacao` (oráculo: o
    caminho de antes, estação a estação): os mesmos números bit a bit, com o sinal do zero. Casos: a grelha de duas
    plantas (todas as barras e casos) e o balanço com duas uniformes parciais, duas forças e um momento no vão (a
    estação na carga tem os lados «esq» e «dir»)."""
    import math
    from dataclasses import replace

    from estructo.analitico import combinacoes as cm
    from estructo.analitico import contrato as ct
    from test_solver_snapshot import _pilar_isolado
    snap, res, _c, _a = grelha
    p = _pilar_isolado()
    b = p.barras[0]
    p = ct.com_hash(replace(p, casos=(ct.CasoAnalise("Lateral", "ELS", "teste"),),
                            cargas=(ct.CargaBarra("Q1", "Lateral", b.id, (0.0, 2.0, -1.0), (), (0.0, 1.2)),
                                    ct.CargaBarra("Q2", "Lateral", b.id, (0.5, -3.0, 0.7), (), (0.8, 2.6))),
                            cargas_concentradas=(
                                ct.CargaConcentrada("P1", "Lateral", b.id, 1.7, (0.0, 10.0, 4.0), (0.0, 0.0, 0.0), ()),
                                ct.CargaConcentrada("P2", "Lateral", b.id, 1.0, (1.0, 0.0, -2.0), (0.3, 1.0, 0.0), ()))))
    n = 0
    for s, rs in ((snap, res), (p, cm.resolver_casos(p))):
        grupos = [(x.id, cm.estacoes(s, x.id, 7)) for x in s.barras if x.tipo != "elo_rigido"]
        for _caso, r in rs.items():
            S = cm.esforcos_em_bloco(s, r, grupos).tolist()
            i = 0
            for bid, ests in grupos:
                for est in ests:
                    um, bl = [float(v) for v in cm.esforcos_na_estacao(s, r, est)], S[i]
                    assert um == bl and all(math.copysign(1.0, u) == math.copysign(1.0, v) for u, v in zip(um, bl))
                    i += 1
                    n += 1
            assert i == len(S)
    assert n > 1000


def test_soma_python_em_vetor_igual_ao_sum():
    """VE.8: `cm._soma_python` (o `sum()` do Python em vetor) × o próprio `sum()` (oráculo), termo a termo, com zeros
    com sinal, parcelas que se cancelam e ordens de grandeza muito diferentes (onde a compensação de Neumaier muda o
    último bit)."""
    import math
    import random

    import numpy as np

    from estructo.analitico import combinacoes as cm
    rnd = random.Random(8)
    especiais = [0.0, -0.0, 1e16, -1e16, 1.0, -1.0, 1e-16, 0.1, 0.2, 0.3, 3.0e-300, -2.5]
    trios = [tuple(rnd.choice(especiais) for _ in range(3)) for _ in range(3000)]
    trios += [tuple(rnd.uniform(-1, 1) * 10 ** rnd.randint(-12, 12) for _ in range(3)) for _ in range(3000)]
    A = np.array(trios, dtype=np.float64)
    S = cm._soma_python([A[:, 0], A[:, 1], A[:, 2]]).tolist()
    for t, v in zip(trios, S):
        o = sum(t)
        assert o == v and math.copysign(1.0, o) == math.copysign(1.0, v), (t, o, v)


def test_esforcos_em_bloco_cargas_fora_de_float(grelha):
    """VE.8: carga com valor numpy (o `sum()` do Python não compensa) vai pelo caminho barra a barra; os números são
    os de `esforcos_na_estacao` (oráculo) do mesmo jeito. Uma barra com mais cargas que as outras (várias rodadas) e
    uniforme sem trecho."""
    import math
    from dataclasses import replace

    import numpy as np

    from estructo.analitico import combinacoes as cm
    from estructo.analitico import contrato as ct
    from test_solver_snapshot import _pilar_isolado
    p = _pilar_isolado()
    b = p.barras[0]
    conc = tuple(ct.CargaConcentrada(f"P{k}", "Lateral", b.id, 0.25 * k, (0.1 * k, 3.0 - k, 0.5), (0.0, 0.2 * k, 0.0), ())
                 for k in range(1, 11))
    for forca in ((0.0, 2.0, -1.0), (np.float64(0.0), np.float64(2.0), np.float64(-1.0))):
        s = ct.com_hash(replace(p, casos=(ct.CasoAnalise("Lateral", "ELS", "teste"),),
                                cargas=(ct.CargaBarra("Q1", "Lateral", b.id, forca, (), None),),
                                cargas_concentradas=conc))
        rs = cm.resolver_casos(s)
        grupos = [(x.id, cm.estacoes(s, x.id, 7)) for x in s.barras if x.tipo != "elo_rigido"]
        for _caso, r in rs.items():
            S = cm.esforcos_em_bloco(s, r, grupos).tolist()
            um = [[float(v) for v in cm.esforcos_na_estacao(s, r, est)] for _b, ests in grupos for est in ests]
            assert len(um) == len(S) > 10
            for u, v in zip(um, S):
                assert u == v and all(math.copysign(1.0, a) == math.copysign(1.0, c) for a, c in zip(u, v))


def test_pontos_das_estacoes_iguais_a_um_a_um(grelha):
    from estructo.analitico import combinacoes as cm
    snap = grelha[0]
    for b in snap.barras:
        if b.tipo == "elo_rigido":
            continue
        ests = cm.estacoes(snap, b.id, 7)
        assert cm.pontos_das_estacoes(snap, b.id, ests) == \
            [tuple(float(v) for v in cm.ponto_da_estacao(snap, e)) for e in ests]


def test_rotulos_saem_enquanto_a_camera_anda(grelha):
    """VE.7: com a câmera andando (roda do mouse), os rótulos de valores saem da tela; voltam quando ela para."""
    from estructo.analitico import vista as va
    from estructo_ui.janelas import visualizador_esforcos as vz
    from test_global_rapido_pg23 import _caso_duas_plantas
    proj, ed = _caso_duas_plantas()
    pav_id = next(c for _r, c in va.modelos_do_edificio(ed) if c and not va.chave_da_grelha(c)[1])
    j = vz.VisualizadorEsforcos(proj, ed, pav_id, "My", resolver=lambda *_a: grelha, em_segundo_plano=False)
    try:
        v = j.vista
        rotulos = v._atores_de_rotulos()
        assert rotulos and all(a.GetVisibility() for a in rotulos)
        v._zoom_no_cursor(100, 100, 1.1)
        assert not any(a.GetVisibility() for a in rotulos)
        assert v._relogio_rotulos.isActive()
        v._relogio_rotulos.stop()
        v._rotulos_voltam()
        assert all(a.GetVisibility() for a in rotulos) and v._rotulos_escondidos == ()
    finally:
        j.close()

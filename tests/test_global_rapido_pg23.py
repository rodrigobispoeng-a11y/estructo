"""PG.23 (10/12/2026, «Acelerar o processamento global», OBRA-4): otimizações que não mudam nenhum valor. Oráculo de
cada uma: a conta direta de antes, escrita no próprio teste.

- `poligonos.ponto_no_poligono` sai FORA pela caixa do polígono e `distancia_ponto_segmento` usa variáveis locais: as
  mesmas respostas da conta de antes, em pontos aleatórios, de borda e de vértice;
- `vigas.entrada.figuras_ativas`: as figuras do ativo sem os vizinhos são as mesmas de antes (com os vizinhos e o filtro);
- `grelha.mesas_guardadas(persistentes)`: o pórtico das mesas passa de uma tarefa à seguinte do processo de trabalho; as
  grelhas e os casos resolvidos não;
- `pilares_do_modelo.segunda_ordem_do_projeto`: pilares, sapatas e blocos do mesmo global usam a mesma conta;
- processamento global com 3 processos: as vigas são as mesmas com a grelha da transferência entregue às plantas.
"""
import math
import random

from estructo.geometria import poligonos as pg


def _ponto_no_poligono_antes(p, poligono):
    for a, b in pg._arestas(poligono):
        if _distancia_antes(p, a, b) <= pg.TOL:
            return pg.BORDA
    dentro = False
    x, y = p
    for (x1, y1), (x2, y2) in pg._arestas(poligono):
        if (y1 > y) != (y2 > y):
            x_corte = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x_corte > x:
                dentro = not dentro
    return pg.DENTRO if dentro else pg.FORA


def _distancia_antes(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    comp2 = dx * dx + dy * dy
    if comp2 == 0.0:
        return math.hypot(p[0] - a[0], p[1] - a[1])
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / comp2))
    return math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy))


def _poligonos(rnd, n=120):
    saida = []
    for _ in range(n):
        cx, cy = rnd.uniform(-20, 60), rnd.uniform(-20, 60)
        w, h = rnd.uniform(0.12, 9.0), rnd.uniform(0.12, 9.0)
        k = rnd.choice((3, 4, 4, 4, 5, 6, 8))
        giro = rnd.uniform(0, math.pi)
        saida.append([(cx + w * math.cos(giro + 2 * math.pi * i / k), cy + h * math.sin(giro + 2 * math.pi * i / k))
                      for i in range(k)])
    saida.append([(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (2.0, 3.0), (2.0, 1.0), (0.0, 1.0)])    # em L, côncavo
    return saida


def test_ponto_no_poligono_e_distancia_iguais_a_conta_de_antes():
    rnd = random.Random(23)
    polis = _poligonos(rnd)
    pontos = [(rnd.uniform(-25, 70), rnd.uniform(-25, 70)) for _ in range(250)]
    for poli in polis[:40]:
        a, b = poli[0], poli[1]
        pontos += [a, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2),                     # vértice e meio do lado (borda)
                   ((a[0] + b[0]) / 2 + 0.9e-6, (a[1] + b[1]) / 2),               # a menos de TOL
                   (min(q[0] for q in poli) - 1.5e-6, a[1]), (max(q[0] for q in poli) + 2.5e-6, a[1])]   # na folga
    for p in pontos:
        for poli in polis:
            assert pg.ponto_no_poligono(p, poli) == _ponto_no_poligono_antes(p, poli)
            for a, b in zip(poli, poli[1:] + poli[:1]):
                assert pg.distancia_ponto_segmento(p, a, b) == _distancia_antes(p, a, b)    # bit a bit
    assert pg.ponto_no_poligono((1.0, 1.0), []) == pg.FORA


def _caso():
    from test_fatia_laje import caso                # planta com laje sobre vigas e pilares (fatia de lajes)
    proj, ed, _ter, _laje = caso(lx=3.0, ly=6.0, hv=0.50, h=0.10, carga=3.0)
    return proj, ed


def test_figuras_ativas_iguais_as_de_antes():
    from estructo import planta as pl
    from estructo.vigas import entrada as en
    proj, ed = _caso()
    for pav in ed.pavimentos:
        antes = [f for f in pl.figuras_da_planta(ed, pav.id) if f.camada == "ativo"]
        assert en.figuras_ativas(ed, pav.id) == antes
        for v in pav.vigas:
            assert en.entrada_da_viga(ed, pav.id, v.id, en.figuras_ativas(ed, pav.id)) == \
                en.entrada_da_viga(ed, pav.id, v.id)


def test_mesas_persistem_entre_tarefas_do_processo(monkeypatch):
    from estructo.analitico import grelha
    from estructo.analitico import portico
    proj, ed = _caso()
    pav = next(p for p in ed.pavimentos if p.lajes)
    gerados = []
    gerar = portico.gerar
    monkeypatch.setattr(portico, "gerar", lambda *a, **k: gerados.append(1) or gerar(*a, **k))
    guardados: dict = {}
    with grelha.mesas_guardadas(guardados):
        primeira = grelha.carregada(proj, ed, pav.id)
    n = len(gerados)
    assert n >= 1
    assert not any(isinstance(k, tuple) and k and k[0] in ("grelha", "resolvido") for k in guardados)
    with grelha.mesas_guardadas(guardados):
        segunda = grelha.carregada(proj, ed, pav.id)      # gera a grelha de novo, mas não o pórtico das mesas
    assert len(gerados) == n
    assert segunda is not primeira and segunda.hash == primeira.hash
    with grelha.mesas_guardadas():                        # sem o dicionário do processo: como antes
        grelha.carregada(proj, ed, pav.id)
    assert len(gerados) == 2 * n


def test_segunda_ordem_uma_vez_por_portico(monkeypatch):
    from estructo.analitico import p_delta as pd
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj, ed = _caso()
    snap, resultados, combs, _av = pm.portico_resolvido(proj, ed)
    chamadas = []
    original = pd.segunda_ordem
    monkeypatch.setattr(pd, "segunda_ordem", lambda *a, **k: chamadas.append(1) or original(*a, **k))
    monkeypatch.setattr(pm, "_SEGUNDA_ORDEM", [None])
    um = pm.segunda_ordem_do_projeto(proj, ed, snap, resultados, combs)
    dois = pm.segunda_ordem_do_projeto(proj, ed, snap, resultados, combs)
    assert len(chamadas) == 1 and um == dois and um[0] is not dois[0]
    pm.segunda_ordem_do_projeto(proj, ed, snap, dict(resultados), combs)      # outros resultados: conta de novo
    assert len(chamadas) == 2


def _texto(x):
    import re
    return re.sub(r"\b\d{12,}: ", "", repr(x))          # marcas da armação chaveadas por id() (PG.8)


def _vigas_iguais(a, b):
    assert list(a.vigas) == list(b.vigas)
    for pid, proc in a.vigas.items():
        outro = b.vigas[pid]
        assert proc.vigas.keys() == outro.vigas.keys()
        for vid, vp in proc.vigas.items():
            for campo in ("esforco", "dimensionamento", "armacao", "flechas", "avisos", "erro"):
                assert _texto(getattr(outro.vigas[vid], campo)) == _texto(getattr(vp, campo)), (vid, campo)


def _caso_duas_plantas():
    """Dois pisos iguais (vigas e laje) sobre quatro pilares: as duas plantas têm grelha na transferência ao pórtico."""
    from estructo.modelo import Edificio, Pavimento, Projeto
    from estructo.modelo import elementos as el
    from test_grelha_pavimento import _pilar
    ed = Edificio("PG.23", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Tipo"),
                                                      Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, piso, cob = ed.pavimentos
    cantos = [(0.0, 0.0), (6.0, 0.0), (6.0, 4.0), (0.0, 4.0)]
    for i, (x, y) in enumerate(cantos, start=1):
        _pilar(ed, f"P{i}", x, y, fund, piso)
    for pav in (piso, cob):
        for i, (a, b) in enumerate(zip(cantos, cantos[1:] + cantos[:1]), start=1):
            pav.vigas.append(el.Viga(f"V{i}", b=0.20, h=0.50, pontos=[a, b]))
        laje = el.Laje("L1", contorno=list(cantos), espessura=0.10)
        laje.cargas.append(el.CargaAplicada(valor=2.0, descricao="revestimento"))
        pav.lajes.append(laje)
    return proj, ed


def test_global_com_processos_igual_com_a_grelha_entregue(monkeypatch):
    """3 processos, duas plantas com vigas: as plantas recebem a grelha da transferência (PG.23). Oráculo: o mesmo
    global com as plantas gerando a própria grelha, como antes; as vigas têm de sair iguais."""
    from estructo import execucao_global as eg
    proj, ed = _caso_duas_plantas()
    entregues = []
    original = eg._pavimento_no_processo
    com = eg.executar(proj, ed, eg.DIMENSIONAR["vigas"], processos=3)
    assert com.ok, (com.erros, com.erros_vigas)
    antes = eg._planta_depois_da_grelha
    monkeypatch.setattr(eg, "_planta_depois_da_grelha", lambda ex, e, p, g: entregues.append(g) or antes(ex, e, p, None))
    sem = eg.executar(proj, ed, eg.DIMENSIONAR["vigas"], processos=3)
    assert sem.ok, (sem.erros, sem.erros_vigas)
    assert len(entregues) == 2 and all(g is not None for g in entregues)      # as duas plantas tinham a grelha pronta
    assert original is eg._pavimento_no_processo
    _vigas_iguais(com, sem)


def test_planta_com_pilar_nascendo_refeita_uma_vez_igual_ao_serial():
    """S.13c com 3 processos: a planta do pilar que nasce em viga é refeita com o pórtico (recebendo a grelha da
    transferência) e não passa de novo pela troca do ELU pelo pórtico (PG.23). Oráculo: o serial, que processa a planta
    uma vez, já com o pórtico."""
    from test_pilar_nascendo_normal_s13c import _caso as _caso_transicao

    from estructo import execucao_global as eg
    from estructo.vigas import processamento as pv
    proj, ed, piso, _p3 = _caso_transicao()
    serie = eg.executar(proj, ed, eg.DIMENSIONAR["vigas"])
    trocas = []
    trocar = pv.trocar_pelo_portico
    pv.trocar_pelo_portico = lambda proc, *a, **k: trocas.append(proc.pavimento_id) or trocar(proc, *a, **k)
    try:
        paralelo = eg.executar(proj, ed, eg.DIMENSIONAR["vigas"], processos=3)
    finally:
        pv.trocar_pelo_portico = trocar
    assert serie.ok and paralelo.ok, (paralelo.erros, paralelo.erros_vigas)
    assert piso.id not in trocas
    _vigas_iguais(serie, paralelo)

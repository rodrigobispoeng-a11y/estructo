"""PG.15 e PG.16 (29/11/2026, «reduzir o tempo de processamento», medição do edifício de teste contra o TQS):
otimizações que não mudam nenhum valor. Oráculo de cada uma: a conta direta de antes, feita no próprio teste.

- PG.16: o texto canônico do snapshot (o hash) numa passada só é igual ao de `asdict` + `_canonico`; no processamento
  global, cada grelha é gerada e resolvida uma vez e serve à transferência ao pórtico e às vigas.
"""


def _caso():
    from test_fatia_laje import caso                # planta com laje sobre vigas e pilares (fatia de lajes)
    proj, ed, _ter, _laje = caso(lx=3.0, ly=6.0, hv=0.50, h=0.10, carga=3.0)
    return proj, ed


def test_texto_canonico_numa_passada_igual_ao_de_antes():
    from estructo.analitico import contrato as ct
    from estructo.analitico import grelha
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj, ed = _caso()
    snap = pm.portico_resolvido(proj, ed)[0]
    pav = next(p for p in ed.pavimentos if p.lajes)
    for s in (snap, grelha.carregada(proj, ed, pav.id)):
        assert ct.texto_canonico(s) == ct._texto_canonico_original(s)
        assert ct.com_hash(s).hash == s.hash


def test_grelha_gerada_e_resolvida_uma_vez_no_global(monkeypatch):
    """Serial: a transferência ao pórtico e as vigas usam a mesma grelha carregada e os mesmos resultados dos casos
    (antes, cada grelha da planta saía duas vezes). Oráculo: o mesmo global sem as grelhas guardadas (cada chamada
    gera, carrega e resolve de novo, como antes do PG.16); o resultado das vigas tem de ser o mesmo."""
    import re

    from estructo import execucao_global as eg
    from estructo.analitico import cargas
    from estructo.analitico import grelha
    from estructo.analitico.solver import snapshot as ss
    proj, ed = _caso()
    pav = next(p for p in ed.pavimentos if p.vigas and p.lajes)

    carregada, resolvido = grelha.carregada, grelha.resolvido
    with monkeypatch.context() as m:                           # sem guardar nada: a conta de antes
        m.setattr(grelha, "carregada", lambda projeto, edificio, pav_id, oc=1, nivel=0: cargas.carregar_grelha(
            projeto, edificio, grelha.gerar(projeto, edificio, pav_id, oc, nivel), pav_id, oc))
        m.setattr(grelha, "resolvido", lambda snap, caso, **kw: ss.resolver_snapshot(snap, caso, **kw))
        fora = eg.executar(proj, ed, eg.DIMENSIONAR["vigas"])
    assert fora.ok, fora.erros
    assert grelha.carregada is carregada and grelha.resolvido is resolvido

    geradas, resolvidos = [], []
    gerar, resolver = grelha.gerar, ss.resolver_snapshot
    monkeypatch.setattr(grelha, "gerar", lambda *a, **k: geradas.append(a[2:] + tuple(k.values())) or gerar(*a, **k))
    monkeypatch.setattr(ss, "resolver_snapshot",
                        lambda s, c, **k: resolvidos.append((s.hash, c)) or resolver(s, c, **k))
    r = eg.executar(proj, ed, eg.DIMENSIONAR["vigas"])
    assert r.ok, r.erros
    assert len(geradas) == len(set(geradas)) and geradas
    # as grelhas não lineares das flechas são snapshots próprios, sem hash (`els_grelha`), e ficam de fora
    resolvidos = [x for x in resolvidos if x[0]]
    assert len(resolvidos) == len(set(resolvidos)) and resolvidos

    def texto(x):
        return re.sub(r"\b\d{12,}: ", "", repr(x))
    dentro, antes = r.vigas[pav.id], fora.vigas[pav.id]
    assert dentro.vigas.keys() == antes.vigas.keys() and dentro.vigas
    for vid, vp in antes.vigas.items():
        for campo in ("esforco", "dimensionamento", "armacao", "flechas", "avisos", "erro"):
            assert texto(getattr(dentro.vigas[vid], campo)) == texto(getattr(vp, campo)), (vid, campo)

def test_esforcos_nas_estacoes_iguais_aos_de_cada_estacao():
    """PG.17: os esforços de todas as estações de uma barra de uma vez são, bit a bit, os de `esforcos_na_estacao`
    (oráculo: a função de antes, estação por estação); o ponto da estação pelo índice é o da busca linear."""
    import math

    from estructo.analitico import combinacoes as cm
    from estructo.vigas import processamento as pv
    proj, ed = _caso()
    pav = next(p for p in ed.pavimentos if p.lajes)
    proc = pv.resolver_grelha(proj, ed, pav.id)
    snap = proc.snapshot
    barras = [b for b in snap.barras if b.tipo != "elo_rigido"]
    assert barras
    for b in barras:
        ests = cm.estacoes(snap, b.id)
        for caso, res in proc.resultados.items():
            juntos = cm.esforcos_nas_estacoes(snap, res, b.id, ests)
            assert juntos == [cm.esforcos_na_estacao(snap, res, e) for e in ests], (b.id, caso)
        offs = {o.id: o.vetor for o in snap.offsets}
        a, c = [(snap.no(n).x + (offs[o] if o else (0, 0, 0))[0], snap.no(n).y + (offs[o] if o else (0, 0, 0))[1],
                 snap.no(n).z + (offs[o] if o else (0, 0, 0))[2]) for n, o in ((b.no_i, b.offset_i),
                                                                                (b.no_j, b.offset_j))]
        L = math.dist(a, c)
        for e in ests:
            assert cm.ponto_da_estacao(snap, e) == tuple(a[k] + (c[k] - a[k]) * e.x / L for k in range(3))


def test_busca_do_nome_da_laje_igual_a_varredura_completa():
    """PG.17: a posição livre mais perto, procurada em ordem de distância e parando na primeira, é a da varredura
    completa da grade 41 × 41 (oráculo: a varredura de antes, escrita aqui), também com empates e obstáculos."""
    import math
    import random

    from estructo.aplicacoes import laje_desenho as ld

    def bate(r, outros):
        return any(r[0] < q[2] and q[0] < r[2] and r[1] < q[3] and q[1] < r[3] for q in outros)

    def varredura(bx, ocupado, lin, af, passo=0.05):
        melhor = None
        for i in range(-20, 21):
            for j in range(-20, 21):
                dx, dy = i * passo, j * passo
                rs = [(b[0] + dx - af, b[1] + dy - af, b[2] + dx + af, b[3] + dy + af) for b in bx]
                if any(bate(r, ocupado) or any(ld._seg_no_retangulo(s[0], s[1], r) for s in lin) for r in rs):
                    continue
                d = math.hypot(dx, dy)
                if melhor is None or d < melhor[0]:
                    melhor = (d, dx, dy)
        return melhor

    rnd = random.Random(7)
    for _ in range(25):
        bx = [(0.0, 0.0, 0.4, 0.12), (0.0, -0.15, 0.4, -0.03)]
        ocupado = [(rnd.uniform(-1, 1), rnd.uniform(-1, 1)) for _ in range(rnd.randint(0, 6))]
        ocupado = [(x, y, x + rnd.uniform(0.1, 0.8), y + rnd.uniform(0.05, 0.3)) for x, y in ocupado]
        ocupado.append((5.0, 5.0, 6.0, 6.0))                    # fora da janela
        lin = [((rnd.uniform(-2, 2), rnd.uniform(-2, 2)), (rnd.uniform(-2, 2), rnd.uniform(-2, 2)))
               for _ in range(rnd.randint(0, 5))] + [((-0.5, 0.06), (0.9, 0.06)), ((9.0, 9.0), (9.5, 9.0))]
        assert ld._posicao_livre_mais_perto(bx, ocupado, lin, 0.02, bate) == varredura(bx, ocupado, lin, 0.02)

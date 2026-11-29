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
    (antes, cada grelha da planta saía duas vezes); o resultado das vigas é o de fora do contexto."""
    import re

    from estructo import execucao_global as eg
    from estructo.analitico import grelha
    from estructo.analitico.solver import snapshot as ss
    from estructo.vigas import processamento as pv
    proj, ed = _caso()
    pav = next(p for p in ed.pavimentos if p.vigas and p.lajes)
    fora = pv.processar_pavimento(proj, ed, pav.id)            # fora do global: gera e resolve por conta própria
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
    dentro = r.vigas[pav.id]
    for vid, vp in fora.vigas.items():
        for campo in ("esforco", "dimensionamento", "armacao", "flechas", "avisos", "erro"):
            assert texto(getattr(dentro.vigas[vid], campo)) == texto(getattr(vp, campo)), (vid, campo)

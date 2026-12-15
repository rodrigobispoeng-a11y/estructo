"""RR.23 (15/12/2026, desempenho da transferência ao pórtico): as grelhas que os passos da transferência resolviam de
novo saem uma vez (pilares em laje, giros da laje) e o hiperestático das RPUs descarta antes das contas as barras longe
da faixa. Sem oráculo novo: só memória e ordem das contas; os resultados têm de sair IGUAIS (mesmo hash, mesmos
engastamentos) aos da formulação de antes, reproduzida no próprio teste."""
from __future__ import annotations

import math

import pytest

from estructo.analitico import cargas, grelha, portico, transferencia
from estructo.analitico import mola_laje
from estructo.analitico.solver import snapshot as ss
from estructo.lajes import hiperestatico as hp
from estructo.modelo import comandos as cmd
from estructo.modelo import protensao_lajes as pl
from test_pilar_nasce_laje_ip2 import _caso


def test_mestre_na_grelha_reduzida_e_o_mesmo_snapshot():
    """Giros da laje: reduzir a grelha uma vez e pôr o mestre de cada pilar nela dá o snapshot (hash) de antes, o da
    grelha com o mestre reduzida, com e sem mestre (raio 0: o nó de laje mais perto)."""
    proj, ed, piso, _cob, _p3 = _caso()
    g = grelha.carregada(proj, ed, piso.id, 1, 0)
    f = mola_laje.reducoes(proj, ed)
    assert f != (1.0, 1.0)
    for raio in (0.30, 0.0):
        antes, no_a = mola_laje.com_mestre(g, (3.0, 3.0), raio)
        antes = mola_laje.reduzida(antes, *f)
        depois, no_d = mola_laje.com_mestre(mola_laje.reduzida(g, *f), (3.0, 3.0), raio)
        assert no_a == no_d and antes.hash == depois.hash and antes == depois


def test_transferencia_resolve_cada_grelha_uma_vez_e_sai_igual(monkeypatch):
    """No processamento global (`mesas_guardadas`) a grelha de cima resolvida na descida é a mesma que a transferência
    usa: nenhum (grelha, caso) se resolve duas vezes nos passos de pilares em laje e da transferência, e o pórtico sai
    igual ao da transferência fora do global (que resolve tudo de novo)."""
    proj, ed, _piso, _cob, _p3 = _caso()
    s = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    fora = transferencia.transferir_edificio(proj, ed, s, isolar=False).portico
    original = ss.resolver_snapshot
    vistos = []

    def contado(snap, caso, **kw):
        vistos.append((snap.hash, caso, snap.casos[0].conjunto_id if snap.casos else ""))
        return original(snap, caso, **kw)
    monkeypatch.setattr(ss, "resolver_snapshot", contado)
    with grelha.mesas_guardadas():
        dentro = transferencia.transferir_edificio(proj, ed, s, isolar=False).portico
    grelhas = [v for v in vistos if v[2] != "portico"]
    assert grelhas and len(grelhas) == len(set(grelhas))
    assert dentro.hash == fora.hash and dentro == fora


def test_hiperestatico_igual_sem_o_retangulo_da_faixa(monkeypatch):
    """O retângulo da faixa só descarta barras que as contas descartariam: os engastamentos (repartidos pela inércia,
    D-1231) são os mesmos com o retângulo infinito (todas as barras pelas contas inteiras, como antes)."""
    from estructo import criterios as cr
    from estructo.vigas import processamento as vp
    from test_lajes_protendidas_hiperestatico import CHAVES
    from tools.exemplo_3d import projeto_exemplo
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.lajes)
    pav.protendido = True
    la = pav.lajes[0]
    xs, ys = [p[0] for p in la.contorno], [p[1] for p in la.contorno]
    my = round((min(ys) + max(ys)) / 2, 2)
    rpu = pl.RegiaoProtensaoUniforme(nome="RPU 1", pontos=[(round(min(xs) + 0.5, 2), my), (round(max(xs) - 0.5, 2), my)],
                                     largura=2.0, cordoalhas_por_cabo=2)
    pav.rpus.append(rpu)
    g = vp.resolver_grelha(proj, ed, pav.id, automatico=False)
    central = {k: cr.valor_efetivo(f"lajes_prot_{k}", (), ed.norma).valor for k in CHAVES}
    res = hp.calcular(g, ed, pav, central, "15/12/2026")
    for ident, campos in res.alteracoes:
        cmd.aplicar(ed, cmd.alterar(ed, ident, **campos))
    assert rpu.hiperestatico_calculado and hp._por_inercia(rpu)
    snap = grelha.carregada(proj, ed, pav.id)
    com = hp.engastamentos(snap, pav)
    x0, x1, y0, y1 = hp._retangulo_da_faixa(hp.eixo_da_rpu(rpu), float(rpu.largura))
    monkeypatch.setattr(hp, "_retangulo_da_faixa", lambda eixo, largura: (-math.inf, math.inf, -math.inf, math.inf))
    sem = hp.engastamentos(snap, pav)
    assert com and com == sem
    # o corte vale alguma coisa: há barras de laje com o meio fora do retângulo
    nos = {n.id: n for n in snap.nos}
    meios = [((nos[b.no_i].x + nos[b.no_j].x) / 2, (nos[b.no_i].y + nos[b.no_j].y) / 2) for b in snap.barras
             if b.tipo == "grelha_laje"]
    assert any(not (x0 <= x <= x1 and y0 <= y <= y1) for x, y in meios)


def test_mesma_grelha_com_outros_avisos_nao_resolve_de_novo(monkeypatch):
    """RR.24: a grelha que só difere nos avisos do gerador (a descida dos pilares pela grelha das vigas e pela
    transferência) sai do resultado já resolvido, com o hash e os avisos dela: igual ao `resolver_snapshot` dela."""
    from dataclasses import replace

    from estructo.analitico import contrato as ct
    proj, ed, piso, _cob, _p3 = _caso()
    g = grelha.carregada(proj, ed, piso.id, 1, 0)
    outra = ct.com_hash(replace(g, diagnosticos=(*g.diagnosticos, ct.Diagnostico(
        "aviso", "K4-NASCENDO-DESCIDA", "aviso só desta grelha", "P3"))))
    assert outra.hash != g.hash
    caso = g.casos[0].id
    direto = ss.resolver_snapshot(outra, caso)
    original = ss.resolver_snapshot
    chamadas = []
    monkeypatch.setattr(ss, "resolver_snapshot", lambda s, c, **kw: chamadas.append(s.hash) or original(s, c, **kw))
    with grelha.mesas_guardadas():
        grelha.resolvido(g, caso)
        r = grelha.resolvido(outra, caso)
    assert chamadas == [g.hash]
    assert r == direto

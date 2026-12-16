"""RR.26 (15/12/2026, desempenho do global): o hiperestático das RPUs que o pórtico calcula (`hiperestatico.
pavimento_efetivo`) sai nos processos das grelhas e chega ao processo do pórtico por arquivo. Sem oráculo novo: a mesma
chamada em outro processo; o pórtico com o hiperestático recebido é o mesmo (hash) do que o calcula sozinho, e a planta
que falha no processo volta como None (o pórtico refaz)."""
from __future__ import annotations

import math
import os
from concurrent.futures import Future

import pytest

from estructo import execucao_global as eg
from estructo.analitico import grelha
from estructo.lajes import hiperestatico as hp
from estructo.modelo import protensao_lajes as pl


@pytest.fixture
def com_rpu():
    from tools.exemplo_3d import projeto_exemplo
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.lajes and any(len(v.pontos) == 2 for v in p.vigas))
    viga = max((v for v in pav.vigas if len(v.pontos) == 2), key=lambda v: math.dist(*v.pontos))
    pav.protendido = True
    pav.rpus.append(pl.RegiaoProtensaoUniforme(nome="RPU V", pontos=list(viga.pontos), largura=0.3,
                                               cordoalhas_por_cabo=2, numero_cabos=4))
    return proj, ed, pav


class _Imediato:
    """Executor que roda a tarefa na hora, na mesma linha (as tarefas do global soltam memórias do processo,
    `soltando_memorias`: numa linha secundária do pytest isso derrubava o processo no CI)."""

    def submit(self, f, *a, **kw):
        fut = Future()
        try:
            fut.set_result(f(*a, **kw))
        except Exception as erro:                # noqa: BLE001 (o erro fica no futuro, como no processo)
            fut.set_exception(erro)
        return fut


def _prontas(proj, ed):
    with grelha.mesas_guardadas():
        return [(g, grelha.resolver_grelha_completa(proj, ed, *g)) for g in grelha.grelhas_da_transferencia(ed)]


def test_hiperestatico_no_processo_igual_ao_do_portico(com_rpu, tmp_path, monkeypatch):
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.vigas import processamento as pv
    proj, ed, pav = com_rpu
    assert eg._plantas_do_hiperestatico(ed) == [pav.id]
    prontas = _prontas(proj, ed)
    monkeypatch.setattr(pv, "_PROJETO_DO_PROCESSO", proj)
    caminho = str(tmp_path / "hp.pk")
    lista = [g for g, _r in prontas]
    eg._hiperestatico_em_paralelo(_Imediato(), ed, lista, [r for _g, r in prontas], None, caminho)
    feitos = eg._esperar_grelhas(caminho)
    assert set(feitos) == {pav.id} and os.path.exists(feitos[pav.id])
    rpu = next(r for r in eg._portico_do_arquivo(feitos[pav.id], apagar=False)[0].values())
    assert rpu["hiperestatico_calculado"] and rpu["hiperestatico"]["automatico"]
    assert not pav.rpus[0].hiperestatico_calculado                       # o modelo não muda
    # o pórtico com o hiperestático recebido = o que calcula sozinho
    sozinho = pm.portico_resolvido(proj, ed, extras=False)
    eg._entregar_grelhas(caminho, feitos)
    calculos = []
    original = hp.calcular
    monkeypatch.setattr(hp, "calcular", lambda *a, **kw: calculos.append(1) or original(*a, **kw))
    recebido = eg._portico_no_processo(ed.id, prontas, extras=False, hiperestatico_em=caminho)
    assert not calculos and not os.path.exists(caminho) and not os.path.exists(feitos[pav.id])
    assert any(c.id == hp.CASO for c in recebido[0].casos)
    assert recebido[0].hash == sozinho[0].hash


def test_planta_que_falha_volta_none(com_rpu, tmp_path, monkeypatch):
    from estructo.vigas import processamento as pv
    proj, ed, pav = com_rpu
    monkeypatch.setattr(pv, "_PROJETO_DO_PROCESSO", proj)
    monkeypatch.setattr(hp, "novos_do_processamento", lambda *a: (_ for _ in ()).throw(ValueError("RPU sem laje")))
    caminho = str(tmp_path / "hp.pk")
    eg._hiperestatico_em_paralelo(_Imediato(), ed, [(pav.id, 1, 0)], [(None, {})], None, caminho)
    assert eg._esperar_grelhas(caminho) == {pav.id: None}


def test_grelhas_resolvidas_em_outro_processo_reaproveitadas(com_rpu, monkeypatch):
    import pickle

    from estructo.analitico.solver import snapshot as ss
    proj, ed, pav = com_rpu
    with grelha.mesas_guardadas():
        snap = grelha.carregada(proj, ed, pav.id)
        antes = {c.id: grelha.resolvido(snap, c.id) for c in snap.casos}
        itens = pickle.loads(pickle.dumps(grelha.resolvidas_aqui()))     # como chegam do processo
    assert len(itens) == len(snap.casos)
    chamadas = []
    original = ss.resolver_snapshot
    monkeypatch.setattr(ss, "resolver_snapshot", lambda *a, **kw: chamadas.append(1) or original(*a, **kw))
    with grelha.mesas_guardadas():
        grelha.guardar_resolvidas(itens)
        outra = pickle.loads(pickle.dumps(snap))                          # a mesma grelha, outro objeto
        depois = {c.id: grelha.resolvido(outra, c.id) for c in outra.casos}
    assert not chamadas and depois == antes

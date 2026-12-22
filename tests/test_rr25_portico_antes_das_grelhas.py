"""RR.25 (15/12/2026, desempenho do global): o processo do pórtico monta e carrega o pórtico enquanto as grelhas
rodam e as recebe por arquivo quando todas terminam. Sem oráculo novo: as mesmas chamadas em outra ordem; o arquivo
entrega o mesmo conteúdo (ou a falha das grelhas) e some depois de lido."""
from __future__ import annotations

import os
import threading
import time

import pytest

from estructo import execucao_global as eg
from estructo.analitico.solver.nucleo import Mecanismo


def test_entrega_e_espera_das_grelhas(tmp_path):
    caminho = str(tmp_path / "grelhas.pk")
    conteudo = [(("P1", 1, 0), ("grelha", {"PP": (1.0, 2.0)}))]
    threading.Timer(0.3, eg._entregar_grelhas, (caminho, conteudo)).start()
    t = time.monotonic()
    assert eg._esperar_grelhas(caminho) == conteudo
    assert time.monotonic() - t >= 0.25
    assert not os.path.exists(caminho) and not os.path.exists(caminho + ".parcial")


def test_falha_das_grelhas_sobe_no_processo_do_portico(tmp_path):
    caminho = str(tmp_path / "grelhas.pk")
    eg._entregar_grelhas(caminho, Mecanismo("grelha sem apoio"))
    with pytest.raises(Mecanismo, match="grelha sem apoio"):
        eg._esperar_grelhas(caminho)
    assert not os.path.exists(caminho)


def test_portico_resolvido_chama_antes_das_grelhas_depois_de_carregar(monkeypatch):
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.analitico import transferencia
    from test_determinismo_vi10b5 import edificio
    proj, ed, _ter = edificio("nomes")
    ordem = []
    original = transferencia.transferir_edificio
    monkeypatch.setattr(transferencia, "transferir_edificio",
                        lambda *a, **kw: ordem.append("transferir") or original(*a, **kw))
    com = pm.portico_resolvido(proj, ed, extras=False, antes_das_grelhas=lambda: ordem.append("grelhas"))
    sem = pm.portico_resolvido(proj, ed, extras=False)
    assert ordem == ["grelhas", "transferir", "transferir"]
    assert com[0].hash == sem[0].hash


def test_portico_cedo_so_com_processador_sobrando(monkeypatch):
    monkeypatch.setattr(eg.os, "cpu_count", lambda: 4)
    assert not eg._portico_cedo(3) and eg._portico_cedo(2)
    monkeypatch.setattr(eg.os, "cpu_count", lambda: 16)
    assert eg._portico_cedo(6)

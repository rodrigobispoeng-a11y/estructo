"""MET.22f2: as chapas e os parafusos do 3D aparecem mais cedo, com o mesmo desenho."""
from __future__ import annotations

import copy
import threading
import time

import numpy as np

from estructo import prioridade
from estructo.aplicacoes import metalica_nos as mn
from estructo.desenho import documento as dd
from estructo.geometria import vista_de_solidos as vs
from estructo.modelo import documentos_sob_demanda as sob_demanda


def test_cruz_e_o_do_numpy_bit_a_bit():
    a, b = np.random.default_rng(7).normal(scale=1e4, size=(2, 200, 3))
    assert (vs.cruz(a, b) == np.cross(a, b)).all()
    assert all((vs.cruz(p, q) == np.cross(p, q)).all() for p, q in zip(a, b))


def test_cantos_sem_o_vertice_no_meio_da_aresta():
    quadrado = [(0.0, 0.0, 0.0), (50.0, 0.0, 0.0), (100.0, 0.0, 0.0), (100.0, 80.0, 0.0), (0.0, 80.0, 0.0)]
    c = vs.corpo([quadrado, [(x, y, 12.0) for x, y, _z in quadrado[::-1]]])
    esperado = sorted((x, y, z) for x in (0.0, 100.0) for y in (0.0, 80.0) for z in (0.0, 12.0))
    assert [tuple(p) for p in mn._cantos(c).tolist()] == esperado
    assert mn._espessura(c) == 12.0


def test_campos_dos_documentos_sem_montar():
    doc = dd.DocumentoDesenho(nome="Detalhe 1", tipo=next(iter(dd.TIPOS_DOCUMENTO)), aplicacao={"tipo": "x", "escala_escolhida": 5})
    lista = sob_demanda.ListaDocumentos.lidos([dd.para_dict(doc)], "documentos")
    lista.append(copy.deepcopy(doc))
    lidos = sob_demanda.campos(lista, "nome", "aplicacao")
    assert lidos == [("Detalhe 1", doc.aplicacao)] * 2
    assert lista.pendentes() == 1


def test_o_preparo_das_folhas_espera_a_conta_pedida():
    passou = []

    def preparo():
        time.sleep(0.1)                            # o `start` desta linha também é um `wait` da tela
        prioridade.baixa_prioridade()
        prioridade.esperar_a_conta_pedida()
        passou.append(1)
    prioridade.pedir_a_vez("teste")
    try:
        linha = threading.Thread(target=preparo, daemon=True)
        linha.start()
        fim = time.perf_counter() + 0.3
        while time.perf_counter() < fim:           # a tela trabalhando: parada num `wait` ela esperaria a própria linha
            assert not passou
    finally:
        prioridade.largar_a_vez("teste")
    linha.join(5.0)
    assert passou


def test_a_conta_que_nao_avisou_o_fim_solta_o_preparo(monkeypatch):
    monkeypatch.setattr(prioridade, "PEDIDA_MAX_S", 0.0)
    prioridade.pedir_a_vez("teste")
    try:
        t = time.perf_counter()
        linha = threading.Thread(target=lambda: (prioridade.baixa_prioridade(), prioridade.esperar_a_conta_pedida()), daemon=True)
        linha.start()
        while linha.is_alive() and time.perf_counter() - t < 5.0:
            pass
        assert not linha.is_alive()
    finally:
        prioridade.largar_a_vez("teste")

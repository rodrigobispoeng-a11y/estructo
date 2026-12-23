"""EM.26 (23/12/2026): os processos da emissão abrem e aquecem enquanto a janela «Emitir» está na tela.

Oráculo: a mesma emissão com um processo (a de antes): os mesmos arquivos, com o mesmo conteúdo, e os mesmos avisos.
Em `spawn`, como no Windows: o processo começa do zero e nada chega nele por herança.
"""
from __future__ import annotations

import concurrent.futures as cf
import multiprocessing
import time
from pathlib import Path

import pytest

from estructo.desenho import arvore_detalhes as ad
from estructo.desenho import emitir as emt
from estructo.modelo import comandos as cm
from estructo.modelo import emissao as em
from tests.test_emitir_p7l import _montado
from tests.test_emitir_paralelo_em14 import _entidades, _pdf


@pytest.fixture
def em_spawn(monkeypatch):
    class Executor(cf.ProcessPoolExecutor):
        def __init__(self, n, **k):
            super().__init__(n, mp_context=multiprocessing.get_context("spawn"), **k)

    monkeypatch.setattr(cf, "ProcessPoolExecutor", Executor)
    monkeypatch.setattr(emt, "MINIMO_DE_FOLHAS_POR_PROCESSO", 1)


def _obra():
    projeto, e, _ = _montado()
    e.folhas.insert(1, em.Folha("Vigas", "Armação de vigas", "A1", e.folhas[1].pavimento_id, fase=em.LIBERADO_OBRA))
    v1 = next(d for d in e.documentos if d.nome == "V1")
    cm.aplicar(e, ad.puxar(e, e.folhas[1].id, [v1.id]).diferenca)
    return projeto, e


def _emitir(projeto, e, pasta, processos, prontos=None):
    return emt.emitir(projeto, e, [f.id for f in e.folhas], pasta, "13/12/2026",
                      gravar_planta=lambda pav, caminho: open(caminho, "w").close(), processos=processos,
                      prontos=prontos)


def _iguais(um, outro):
    assert [Path(p).name for p in outro.arquivos] == [Path(p).name for p in um.arquivos]
    assert len(outro.avisos) == len(um.avisos) and outro.emitidas == um.emitidas
    for a, b in zip(um.arquivos, outro.arquivos, strict=True):
        if Path(a).stat().st_size:
            assert (_entidades(a) == _entidades(b)) if a.endswith(".dxf") else (_pdf(a) == _pdf(b)), Path(a).name


def test_folhas_nos_processos_prontos_saem_iguais(tmp_path, em_spawn, monkeypatch):
    projeto, e = _obra()
    um = _emitir(projeto, e, tmp_path / "um", 1)
    prontos = emt.processos_prontos(e, 2)
    try:
        usado, tarefas = prontos.executor(), []
        original = usado.submit
        monkeypatch.setattr(usado, "submit", lambda f, *a: tarefas.append(f) or original(f, *a))
        _iguais(um, _emitir(projeto, e, tmp_path / "dois", prontos.n, prontos))
        assert tarefas == [emt._gravar_no_aquecido] * 2              # as duas folhas com vistas foram aos prontos
    finally:
        prontos.fechar()
    assert prontos.executor() is None
    _iguais(um, _emitir(projeto, e, tmp_path / "tres", 2, prontos))  # já fechados: a emissão abre os dela


def test_processo_pronto_que_caiu_nao_derruba_a_emissao(tmp_path, em_spawn):
    projeto, e = _obra()
    um = _emitir(projeto, e, tmp_path / "um", 1)
    prontos = emt.processos_prontos(e, 2)
    try:
        prontos._linha.join()
        for p in list(prontos._executor._processes.values()):
            p.kill()
            p.join()
        _iguais(um, _emitir(projeto, e, tmp_path / "dois", 2, prontos))
    finally:
        prontos.fechar()


def test_processo_morto_conta_antes_de_o_executor_perceber():
    """O executor só se marca quebrado quando a linha de controle dele vê o processo morto; antes disso a emissão recebia
    um executor sem processos e caía com BrokenProcessPool."""
    from types import SimpleNamespace
    morto, vivo = SimpleNamespace(is_alive=lambda: False), SimpleNamespace(is_alive=lambda: True)
    prontos = object.__new__(emt.ProcessosProntos)
    prontos._linha = SimpleNamespace(join=lambda: None)
    prontos._executor = SimpleNamespace(_broken=False, _shutdown_thread=False, _processes={1: vivo, 2: morto})
    assert prontos.executor() is None
    prontos._executor._processes = {1: vivo}
    assert prontos.executor() is prontos._executor


def test_fechar_em_qualquer_hora_nao_deixa_nada_na_pasta_temporaria(tmp_path, em_spawn, monkeypatch):
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    _projeto, e = _obra()
    for espera in (0.0, 0.6, 1.0, 1.5):                               # também no meio da gravação da folha de mentira
        prontos = emt.processos_prontos(e, 2)
        time.sleep(espera)
        prontos.fechar()
        assert not [p for p in tmp_path.iterdir() if p.name.startswith("estructo-")], espera


def test_poucas_folhas_escolhidas_fecham_os_prontos(tmp_path, em_spawn):
    projeto, e = _obra()
    prontos = emt.processos_prontos(e, 2)
    planta = next(f for f in e.folhas if not emt._vai_ao_processo(f, e))
    emt.emitir(projeto, e, [planta.id], tmp_path, "13/12/2026", processos=2, prontos=prontos,
               gravar_planta=lambda pav, caminho: open(caminho, "w").close())
    assert prontos.executor() is None


def test_aquecer_grava_a_folha_e_so_abre_com_folhas_bastantes(tmp_path):
    emt._aquecer(tmp_path)                                            # aqui o erro aparece: no processo ele é engolido
    assert sorted(p.suffix for p in tmp_path.iterdir()) == [".dxf", ".pdf"]
    _projeto, e = _obra()
    assert emt.processos_prontos(e, 1) is None                        # emissão num processo só
    assert emt.processos_prontos(e, 4) is None                        # poucas folhas para dividir


def test_cancelar_a_janela_fecha_os_processos(em_spawn, monkeypatch, qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    projeto, e = _obra()
    j = JanelaPrincipal()
    qtbot.addWidget(j)                  # sem isto a janela fica viva e toma o Esc dos testes seguintes
    j.definir_projeto(projeto)
    monkeypatch.setattr(j, "_processos_da_emissao", lambda: 2)
    abertos = []
    original = emt.processos_prontos
    monkeypatch.setattr(emt, "processos_prontos", lambda *a: abertos.append(original(*a)) or abertos[-1])
    processos = []

    def cancelar(janela):
        processos.extend(abertos[0].executor()._processes.values())
        return False

    monkeypatch.setattr(j, "executar_janela_emitir", cancelar)
    assert j.emitir_folhas() is None
    assert len(processos) == 2 and all(not p.is_alive() for p in processos)

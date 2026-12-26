"""PRE.10b3: as etapas de montagem nos processos de trabalho do global dão o mesmo que uma depois da outra, e não deixam o pórtico vivo."""
import dataclasses
import multiprocessing
import os
import time
from concurrent.futures import Future
from concurrent.futures.process import BrokenProcessPool

import numpy as np
import pytest

from estructo import execucao_global as eg
from estructo.aplicacoes import etapas_no_calculo as ec
from estructo.aplicacoes import pilares_do_modelo as pm
from estructo.aplicacoes import portico_em_etapas as pe
from tests.test_etapas_no_calculo_pre10 import _etapa, _resolver

ETAPAS = (_etapa({"A": 3, "B": 2}, {"A": 1, "B": 0}, nome="Etapa 1", vento=0.3, desaprumo=True),
          _etapa({"A": 5, "B": 5}, {"A": 3, "B": 3}, nome="Etapa 2", desaprumo=True))


def _igual(a, b, onde=""):
    if dataclasses.is_dataclass(a):
        assert type(a) is type(b), onde
        for f in dataclasses.fields(a):
            _igual(getattr(a, f.name), getattr(b, f.name), f"{onde}.{f.name}")
    elif isinstance(a, dict):
        assert list(a) == list(b), onde
        for k in a:
            _igual(a[k], b[k], f"{onde}[{k}]")
    elif isinstance(a, (list, tuple)):
        assert len(a) == len(b), onde
        for k, (x, y) in enumerate(zip(a, b)):
            _igual(x, y, f"{onde}[{k}]")
    elif isinstance(a, (float, np.ndarray)):
        assert a == pytest.approx(b, rel=1e-9, abs=1e-9), onde
    elif type(a).__module__.startswith("estructo"):
        _igual(vars(a), vars(b), onde)
    else:
        assert a == b, onde


@pytest.fixture(scope="module")
def modelo():
    return _resolver(*ETAPAS, antes=lambda _p, e: setattr(e.vento, "v0", 30.0))


def _global(p, e, monkeypatch, serial=False):
    if serial:
        monkeypatch.setattr(ec, "nos_processos", lambda *_a: False)
    r = eg.executar(p, e, ("portico", "vigas"), processos=3)
    assert not r.erros and not r.erros_vigas
    return r


def test_etapas_nos_processos_dao_o_mesmo(modelo, monkeypatch):
    p, e, um_a_um = modelo
    vindas = []
    original = ec.entregar
    monkeypatch.setattr(ec, "entregar", lambda caminho, futuros: vindas.extend(futuros) or original(caminho, futuros))
    r = _global(p, e, monkeypatch)
    _igual([f.result() for f in vindas], list(um_a_um.etapas))             # tudo o que a etapa dá, vindo dos processos
    s = _global(p, e, monkeypatch, serial=True)
    assert r.avisos_portico == s.avisos_portico and any("Etapa 1: γz até" in a for a in r.avisos_portico)
    for pav in e.pavimentos:
        for v in pav.vigas:
            _igual([d for d in r.vigas[pav.id].vigas[v.id].esforco.diagramas if d.etapa], [d for d in s.vigas[pav.id].vigas[v.id].esforco.diagramas if d.etapa])


def test_etapa_fora_do_portico_da_acabada_e_igual(modelo):
    """O processo da etapa não tem o pórtico resolvido da estrutura acabada: usa só a geometria dele."""
    p, e, r = modelo
    for etapa, calculada in zip(e.pre_moldado.etapas, r.etapas):
        _igual(ec.uma_etapa(p, e, etapa), calculada)


def _entregue(caminho, *conteudos):
    """A entrega dos processos: a exceção é a do processo morto."""
    futuros = [Future() for _ in conteudos]
    for f, c in zip(futuros, conteudos):
        f.set_exception(c) if isinstance(c, BaseException) else f.set_result(c)
    assert ec.anunciar(caminho)
    ec.entregar(caminho, futuros)
    return caminho


def _com_as_entregues(p, e, caminho):
    portico = pm.portico_resolvido(p, e, extras=False)
    with ec.recebendo(caminho):
        return ec.com_etapas(p, e, portico)


def test_etapa_que_nao_monta_vira_aviso(modelo, tmp_path):
    p, e, r = modelo
    portico = _com_as_entregues(p, e, _entregue(str(tmp_path / "etapas.pk"), "a viga gira", r.etapas[1]))
    assert [x.nome for x in portico.etapas] == ["Etapa 2"] and any("sem a etapa" in a and "a viga gira" in a for a in portico[3])
    assert not os.listdir(tmp_path)


def test_etapa_do_processo_morto_e_calculada_no_do_portico(modelo, tmp_path):
    p, e, r = modelo
    portico = _com_as_entregues(p, e, _entregue(str(tmp_path / "etapas.pk"), BrokenProcessPool("morto"), r.etapas[1]))
    assert not any("sem a etapa" in a for a in portico[3])
    _igual(portico.etapas, r.etapas)


def test_disco_cheio_nao_deixa_o_portico_esperando(modelo, monkeypatch, tmp_path):
    p, e, r = modelo

    def cheio(caminho, _conteudo):
        with open(caminho + ".parcial", "wb"):
            raise OSError(28, "No space left on device")
    monkeypatch.setattr(eg, "_entregar_grelhas", cheio)
    portico = _com_as_entregues(p, e, _entregue(str(tmp_path / "etapas.pk"), *r.etapas))
    assert not os.listdir(tmp_path)
    _igual(portico.etapas, r.etapas)


def _portico_orfao(caminho, pid_em, saida):
    """O processo do pórtico: só começa a esperar depois de o programa morrer."""
    with open(pid_em + ".parcial", "w") as f:
        f.write(str(os.getpid()))
    os.replace(pid_em + ".parcial", pid_em)
    time.sleep(3.0)
    with ec.recebendo(caminho):
        try:
            ec.esperar_entrega()
        except RuntimeError as erro:
            with open(saida, "w") as f:
                f.write(str(erro))


def _programa(*args):
    multiprocessing.get_context("spawn").Process(target=_portico_orfao, args=args).start()
    time.sleep(60.0)


def test_quem_espera_desiste_com_o_programa_morto_antes_da_espera(tmp_path):
    caminho, pid_em, saida = (str(tmp_path / n) for n in ("etapas.pk", "pid", "saida"))
    assert ec.anunciar(caminho)
    programa = multiprocessing.get_context("spawn").Process(target=_programa, args=(caminho, pid_em, saida))
    programa.start()
    fim = time.monotonic() + 60.0
    while not os.path.exists(pid_em) and time.monotonic() < fim:
        time.sleep(0.05)
    programa.kill()
    programa.join()
    fim = time.monotonic() + 15.0
    while not (os.path.exists(saida) and os.path.getsize(saida)) and time.monotonic() < fim:
        time.sleep(0.1)
    if not os.path.exists(saida):
        os.kill(int(open(pid_em).read()), 9)
    assert "principal encerrado" in open(saida).read()


def test_a_entrega_pronta_basta_com_a_marca_presa(tmp_path):
    caminho = str(tmp_path / "etapas.pk")
    assert ec.anunciar(caminho)
    eg._entregar_grelhas(caminho, [])
    with ec.recebendo(caminho):
        ec.esperar_entrega()


def test_cancelar_nao_espera_as_etapas_em_curso(modelo, monkeypatch):
    """As plantas acabam antes do pórtico e o global fecharia os processos delas esperando as etapas que ainda rodam."""
    p, e, _r = modelo
    presa = Future()                                                       # a etapa que não acaba

    def em_paralelo(*_a, **_k):
        externo = Future()
        externo.grelhas, externo.etapas = {}, [presa]
        return externo
    monkeypatch.setattr(eg, "_portico_com_grelhas_em_paralelo", em_paralelo)
    original, chegou = eg._esperar_atento, []
    monkeypatch.setattr(eg, "_esperar_atento", lambda *a: chegou.append(time.monotonic()) or original(*a))
    r = eg.executar(p, e, ("portico", "vigas"), cancelar=lambda: bool(chegou) and time.monotonic() - chegou[0] > 0.5, processos=3)
    assert r.cancelado and chegou and time.monotonic() - chegou[0] < 10.0


def test_falta_de_memoria_nao_e_etapa_que_nao_monta(modelo, monkeypatch):
    p, e, _r = modelo

    def sem_memoria(*_a):
        raise MemoryError
    monkeypatch.setattr(ec, "calcular", sem_memoria)
    with pytest.raises(MemoryError):
        ec.uma_etapa(p, e, e.pre_moldado.etapas[0])


def test_portico_grande_nao_vai_para_os_processos(modelo, monkeypatch):
    p, e, _r = modelo
    monkeypatch.setattr(pe, "grande", lambda _snap: True)
    assert ec.num_processo(p, e, e.pre_moldado.etapas[0]) is None


def test_portico_grande_espera_antes_de_juntar_e_le_no_outro_processo(modelo, monkeypatch, tmp_path):
    """Quem espera é o processo do pórtico, filho do programa; o que junta, neto, já acha a entrega pronta."""
    p, e, r = modelo
    monkeypatch.setattr(pe, "grande", lambda _snap: True)
    esperas = []
    monkeypatch.setattr(ec, "esperar_entrega", lambda: esperas.append(1))
    saida = str(tmp_path / "portico.pk")
    with ec.recebendo(_entregue(str(tmp_path / "etapas.pk"), "só para reconhecer a entrega", r.etapas[1])):
        assert pe.resolvido(p, e, "teste", True, None, saida)
    portico = eg._portico_do_arquivo(saida)
    assert esperas == [1]
    assert [x.nome for x in portico.etapas] == ["Etapa 2"] and any("só para reconhecer a entrega" in x for x in portico[3])


def test_os_diagramas_das_etapas_ficam_compactados(modelo):
    p, e, _r = modelo
    r = ec.uma_etapa(p, e, e.pre_moldado.etapas[0])
    diagramas = [d for ds in r.vigas.values() for d in ds]
    assert diagramas and all("_compacto" in vars(d) for d in diagramas)
    assert all(len(d.m) == len(d.x) for d in diagramas)


def test_os_pontos_da_envoltoria_minima_dividem_o_texto():
    from estructo.pilares.secoes_lance import secoes_envoltoria_minima
    pontos = secoes_envoltoria_minima("ELU1", 1000.0, 30.0, 20.0, 8)
    assert len(pontos) == 8 and len({id(s.porque) for s in pontos}) == 1


def test_a_etapa_nao_fica_na_memoria_da_segunda_ordem(modelo):
    p, e, _r = modelo
    marca = object()
    pm._SEGUNDA_ORDEM[0] = marca
    try:
        ec.uma_etapa(p, e, e.pre_moldado.etapas[0])
        assert pm._SEGUNDA_ORDEM[0] is marca
    finally:
        pm._SEGUNDA_ORDEM[0] = None

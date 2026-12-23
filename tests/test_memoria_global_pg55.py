"""PG.55 (13/12/2026, item 13 do 3º ranking de desempenho): memória do processamento global (OBRA-7 estourava os 15 GB
da nuvem). Nada muda nos números; oráculo de cada parte: o caminho de antes, no próprio teste.

- `ResultadoSnapshot` empacotado de forma compacta volta com as mesmas chaves, na mesma ordem, os mesmos números bit a
  bit (com o sinal do zero, infinito e NaN) e do mesmo tipo (`float` ou `numpy.float64`); tupla de tipos misturados
  viaja como antes;
- `processos_trabalho.soltar_memorias_de_conta` esvazia as memórias de conta e a tarefa decorada devolve o mesmo valor;
- eixos locais: o limite da memória acompanha o maior problema (as tuplas dos mesmos eixos ficam compartilhadas);
- plantas trocadas pelo pórtico no processo principal (quando as cópias não cabem na memória) dão as mesmas vigas que
  nos processos de trabalho (PG.53).
"""
import math
import pickle
import struct
from collections.abc import Mapping

import numpy as np

from estructo.analitico.solver import snapshot as ss
from estructo.analitico.solver import tabela


def _resultado(tipo, n_barras=200, misturado=False):
    rnd = np.random.default_rng(55)
    especiais = [0.0, -0.0, math.inf, -math.inf, 5e-324, 1e308]

    def num(k):
        x = especiais[k % len(especiais)] if k % 7 == 0 else float(rnd.normal())
        return tipo(x)
    esforcos = {f"B{k}": tuple(num(k + i) for i in range(12)) for k in range(n_barras)}
    if misturado:
        esforcos["B3"] = (1.0,) + tuple(np.float64(x) for x in range(11))
    return ss.ResultadoSnapshot(
        "h" * 64, "PP", "ELU_vertical", "esparso", {"C30": (3.0e7, 1.2e7)},
        {f"N{k}": tuple(num(k + i) for i in range(6)) for k in range(150)},
        {f"N{k}": tuple(num(k) for _ in range(6)) for k in range(3)},
        esforcos, {f"B{k}": ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)) for k in range(n_barras)},
        (), {f"B{k}": tuple(num(2 * k + i) for i in range(12)) for k in range(n_barras)}, {}, {},
        {"B1": 12.5})


def _bits(v):
    return [(type(x), struct.pack("<d", float(x))) for x in v]


def _iguais(a, b):
    for campo in ss._CAMPOS_RESULTADO:
        x, y = getattr(a, campo), getattr(b, campo)
        if isinstance(x, Mapping):
            assert list(x) == list(y), campo
            for k in x:
                if type(x[k]) is tuple and x[k] and isinstance(x[k][0], float):
                    assert _bits(x[k]) == _bits(y[k]), (campo, k)
                else:
                    assert x[k] == y[k], (campo, k)
        else:
            assert x == y, campo


def test_resultado_empacotado_volta_igual_bit_a_bit():
    for tipo in (float, np.float64):
        r = _resultado(tipo)
        dados = pickle.dumps(r, pickle.HIGHEST_PROTOCOL)
        _iguais(r, pickle.loads(dados))
        assert repr(pickle.loads(dados)) == repr(r)
        assert type(r.esforcos) is tabela.Tabela                      # foi mesmo pelo caminho compacto (PG.57)


def test_nan_e_tipos_misturados():
    r = _resultado(np.float64, misturado=True)
    assert type(r.esforcos) is dict                               # tipos misturados: como antes
    _iguais(r, pickle.loads(pickle.dumps(r)))
    nan = {f"B{k}": (float("nan"), -0.0) for k in range(100)}
    volta = pickle.loads(pickle.dumps(tabela.compactar(nan)))
    assert type(volta) is tabela.Tabela
    assert all(math.isnan(v[0]) and math.copysign(1.0, v[1]) == -1.0 for v in volta.values())


def test_empacotado_menor_que_o_de_antes():
    r = _resultado(np.float64, n_barras=2000)
    antes = pickle.dumps({c: dict(v) if isinstance(v := getattr(r, c), Mapping) else v for c in ss._CAMPOS_RESULTADO}, pickle.HIGHEST_PROTOCOL)
    assert len(pickle.dumps(r, pickle.HIGHEST_PROTOCOL)) < len(antes) / 2


def test_soltar_memorias_de_conta_e_tarefa_decorada():
    from estructo import processos_trabalho as pt
    from estructo.analitico import contrato
    from estructo.analitico.solver import nucleo
    contrato._ITENS[("x", 1)] = (object(), "t")
    nucleo._MEMORIA_RIGIDEZ[b"k"] = object()
    ss._MEMORIA_EIXOS[b"k"] = object()

    @pt.soltando_memorias
    def tarefa(a, b=2):
        return a + b
    assert tarefa(1, b=3) == 4 and tarefa.__name__ == "tarefa"
    assert not contrato._ITENS and not nucleo._MEMORIA_RIGIDEZ and not ss._MEMORIA_EIXOS


def test_tarefas_do_global_decoradas_e_empacotaveis():
    from estructo import execucao_global as eg
    from estructo.vigas import processamento as pv
    for f in (eg._grelha_no_processo, eg._pavimento_no_processo, eg._refazer_no_processo, eg._trocar_no_processo,
              eg._portico_no_processo, pv._flechas_no_processo, pv._flechas_do_pavimento_no_processo):
        assert hasattr(f, "__wrapped__")
        assert pickle.loads(pickle.dumps(f)) is f


def test_limite_dos_eixos_acompanha_o_maior_problema(monkeypatch):
    from estructo.analitico.solver import nucleo
    monkeypatch.setattr(nucleo, "_MAIOR_PROBLEMA", 100000)
    monkeypatch.setattr(ss, "_MEMORIA_EIXOS", {})
    for k in range(ss.MEMORIA_EIXOS_MAX + 10):
        ss._MEMORIA_EIXOS[str(k).encode()] = k
    assert nucleo._limite(ss.MEMORIA_EIXOS_MAX) == 150000
    ss.soltar_memoria_eixos()
    assert not ss._MEMORIA_EIXOS


def test_troca_pelo_portico_no_processo_principal_igual(monkeypatch):
    """S.13c com 3 processos e o pórtico «grande demais» para os processos: as plantas usam o pórtico no processo
    principal. Oráculo: o mesmo global com o pórtico nos processos de trabalho (PG.53) e o serial."""
    from test_global_rapido_pg23 import _vigas_iguais
    from test_pilar_nascendo_normal_s13c import _caso as _caso_transicao

    from estructo import execucao_global as eg
    proj, ed, _piso, _p3 = _caso_transicao()
    nos_processos = eg.executar(proj, ed, eg.DIMENSIONAR["vigas"], processos=3)
    aqui = []
    original = eg._vigas_com_portico_aqui
    monkeypatch.setattr(eg, "_copias_do_portico", lambda empacotado, processos: 1)
    monkeypatch.setattr(eg, "_soltar_portico", lambda *_a: False)        # PG.58: com memória para ele ficar
    monkeypatch.setattr(eg, "_vigas_com_portico_aqui", lambda *a, **k: aqui.append(1) or original(*a, **k))
    no_principal = eg.executar(proj, ed, eg.DIMENSIONAR["vigas"], processos=3)
    assert nos_processos.ok and no_principal.ok, (no_principal.erros, no_principal.erros_vigas)
    assert aqui == [1]
    _vigas_iguais(nos_processos, no_principal)
    _vigas_iguais(eg.executar(proj, ed, eg.DIMENSIONAR["vigas"]), no_principal)


def test_menos_copias_do_portico_que_processos_igual(monkeypatch):
    """PG.57: memória para duas cópias com 3 processos: um grupo de dois processos novos faz as plantas. Oráculo: o
    serial. A 2ª ordem das vigas chega pronta no pórtico."""
    from test_global_rapido_pg23 import _vigas_iguais
    from test_pilar_nascendo_normal_s13c import _caso as _caso_transicao

    from estructo import execucao_global as eg
    from estructo.modelo import elementos as el
    from estructo.vigas import segunda_ordem as so
    proj, ed, _piso, _p3 = _caso_transicao()
    ed.pavimentos[0].vigas.append(el.Viga("VF", b=0.20, h=0.50, pontos=[(0.0, 0.0), (6.0, 0.0)]))   # 3 plantas
    grupos = []
    original = eg._mandar_com_portico
    monkeypatch.setattr(eg, "_copias_do_portico", lambda empacotado, processos: 2)
    monkeypatch.setattr(eg, "_mandar_com_portico", lambda ex, *a: grupos.append(ex._max_workers) or original(ex, *a))
    lidos = []
    ler = eg._portico_do_arquivo
    monkeypatch.setattr(eg, "_portico_do_arquivo", lambda *a, **k: lidos.append(ler(*a, **k)) or lidos[-1])
    r = eg.executar(proj, ed, eg.DIMENSIONAR["vigas"], processos=3)
    assert r.ok and grupos == [2], (r.erros, r.erros_vigas, grupos)
    assert hasattr(lidos[0], so.ATRIBUTO)
    _vigas_iguais(eg.executar(proj, ed, eg.DIMENSIONAR["vigas"]), r)


def test_conta_da_memoria_para_as_copias(monkeypatch):
    from estructo import execucao_global as eg
    from estructo import processos_trabalho as pt
    monkeypatch.setattr(pt, "memoria_livre_mb", lambda: 10000.0)        # 6 GB usáveis
    assert eg._copias_do_portico(100 * 2**20, 3) == 3                    # 3 × 300 MB
    assert eg._copias_do_portico(900 * 2**20, 3) == 2                    # 2 × 2,7 GB
    assert eg._copias_do_portico(1400 * 2**20, 3) == 1                   # 4,2 GB: uma só, a do processo principal
    monkeypatch.setattr(pt, "memoria_livre_mb", lambda: None)
    assert eg._copias_do_portico(1400 * 2**20, 3) == 3               # sem saber a memória: como antes


def _executores_registrados() -> int:
    from concurrent.futures import process
    return len(process._threads_wakeups)


def test_processo_de_trabalho_esquece_os_executores_do_pai():
    """PG.55: com dois executores vivos (plantas e pórtico), o filho herdava o registro dos dois e podia travar na saída
    tomando a trava de um deles; o processo de trabalho começa sem nenhum."""
    from concurrent.futures import ProcessPoolExecutor

    from estructo import processos_trabalho as pt
    with ProcessPoolExecutor(1) as outro, ProcessPoolExecutor(1, initializer=pt.preparar_processo_de_trabalho) as ex:
        outro.submit(int).result()
        assert _executores_registrados() >= 1           # o filho do `ex` nasce com o `outro` registrado
        assert ex.submit(_executores_registrados).result() == 0


def test_flechas_de_pavimento_esperam_memoria_livre(monkeypatch):
    """PG.55: com pouca memória livre, um pavimento por vez; com bastante, até o número de processos."""
    from estructo import processos_trabalho as pt
    from estructo.vigas import processamento as vp

    class Ex:
        _max_workers = 3
    monkeypatch.setattr(pt, "memoria_livre_mb", lambda: vp.MEMORIA_POR_FLECHA_MB * 1.5)
    assert vp._cabe_mais_uma_flecha(0, Ex()) and not vp._cabe_mais_uma_flecha(1, Ex())
    monkeypatch.setattr(pt, "memoria_livre_mb", lambda: vp.MEMORIA_POR_FLECHA_MB * 10.0)
    assert vp._cabe_mais_uma_flecha(2, Ex()) and not vp._cabe_mais_uma_flecha(3, Ex())
    monkeypatch.setattr(pt, "memoria_livre_mb", lambda: None)
    assert vp._cabe_mais_uma_flecha(2, Ex())


def test_portico_volta_por_arquivo_e_o_arquivo_some(tmp_path):
    from estructo import execucao_global as eg
    caminho = tmp_path / "p.pk"
    import pickle
    caminho.write_bytes(pickle.dumps((1, 2, 3, ["aviso"])))
    marca = eg.PorticoEmArquivo(str(caminho))
    assert pickle.loads(pickle.dumps(marca)) == marca and isinstance(pickle.loads(pickle.dumps(marca)),
                                                                     eg.PorticoEmArquivo)
    assert eg._portico_do_arquivo(marca) == (1, 2, 3, ["aviso"]) and not caminho.exists()


def test_portico_sai_da_memoria_nas_flechas_so_sem_memoria_e_com_arquivo(tmp_path, monkeypatch):
    from estructo import execucao_global as eg
    from estructo import processos_trabalho as pt
    arquivo = tmp_path / "p.pk"
    arquivo.write_bytes(b"x")
    monkeypatch.setattr(pt, "memoria_livre_mb", lambda: eg.MEMORIA_PARA_FLECHAS_MB - 1.0)
    assert eg._soltar_portico(object(), str(arquivo))
    assert not eg._soltar_portico(None, str(arquivo))
    assert not eg._soltar_portico(object(), str(tmp_path / "nao.pk"))
    assert not eg._soltar_portico(object(), None)
    monkeypatch.setattr(pt, "memoria_livre_mb", lambda: eg.MEMORIA_PARA_FLECHAS_MB + 1.0)
    assert not eg._soltar_portico(object(), str(arquivo))
    monkeypatch.setattr(eg.os.path, "getsize", lambda _a: 1200 * 2**20)          # PG.58: 12 × 1,2 GB
    monkeypatch.setattr(pt, "memoria_livre_mb", lambda: 14000.0)
    assert eg._soltar_portico(object(), str(arquivo))
    monkeypatch.setattr(pt, "memoria_livre_mb", lambda: 15000.0)
    assert not eg._soltar_portico(object(), str(arquivo))


def test_global_com_pouca_memoria_solta_o_portico_nas_flechas_e_da_o_mesmo(monkeypatch):
    """PG.55: o pórtico relido do arquivo depois das flechas dá o mesmo global (vigas) que o mantido na memória."""
    from estructo import execucao_global as eg
    from tests.test_pilar_nascendo_normal_s13c import _caso
    from tests.test_global_rapido_pg23 import _vigas_iguais
    proj, ed, _piso, _p3 = _caso()
    grupos = eg.DIMENSIONAR["vigas"]
    normal = eg.executar(proj, ed, grupos, processos=3)
    soltou = []
    original = eg._soltar_portico
    monkeypatch.setattr(eg, "_soltar_portico",
                        lambda p, a: soltou.append(original.__name__) or (p is not None and bool(a)))
    pouca = eg.executar(proj, ed, grupos, processos=3)
    assert len(soltou) == 2 and normal.ok and pouca.ok           # nas vigas com o pórtico (PG.58) e nas flechas
    _vigas_iguais(normal, pouca)

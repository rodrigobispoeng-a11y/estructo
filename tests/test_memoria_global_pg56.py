"""PG.56 (14/12/2026, item 4 do 3º ranking de desempenho): o pórtico e as vigas do último global guardados entre
processamentos (`memoria_global`). Oráculo: o mesmo global com a memória desligada (a rodada completa), no próprio teste.

- 2º global sem mudança, sem processos e com 3 processos: pórtico e vigas voltam da memória (montar o pórtico ou
  processar uma planta de novo falha o teste) e saem iguais aos da rodada completa;
- regra do G3, nenhum acerto falso: qualquer mudança de dado de cálculo (dimensão, carga, critério, material do
  projeto, tipo do número 1 × 1.0, ordem dos elementos), do código ou do modo da rodada (processos, passos) muda a
  chave; só o que o hash das revisões já trata como desenho (título movido, revisão) não muda;
- na dúvida, recalcula: arquivo estragado, pórtico com erro e rodada cancelada não deixam memória usável.
"""
from __future__ import annotations

import copy
import pickle

import pytest

from estructo import execucao_global as eg
from estructo import memoria_global as mg
from test_global_rapido_pg23 import _caso_duas_plantas, _texto, _vigas_iguais


@pytest.fixture
def memoria(tmp_path, monkeypatch):
    monkeypatch.setenv("ESTRUCTO_MEMORIA_GLOBAL", str(tmp_path))
    return tmp_path


def _sem_recalcular(monkeypatch):
    """Montar o pórtico ou processar uma planta, no serial ou pelos processos, falha o teste."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.vigas import processamento as pv

    def falha(*_a, **_k):
        pytest.fail("recalculou com o modelo sem mudança")
    monkeypatch.setattr(pm, "portico_resolvido", falha)
    monkeypatch.setattr(pv, "processar_pavimento", falha)
    monkeypatch.setattr(pv, "flechas_em_paralelo", falha)
    monkeypatch.setattr(eg, "_portico_com_grelhas_em_paralelo", falha)
    monkeypatch.setattr(eg, "_grelhas_em_paralelo", falha)


def _canonico(x) -> bytes:
    """Pickle de uma ida e volta: tira a diferença de qual texto igual é o mesmo objeto (nomes de campo internados)."""
    return pickle.dumps(pickle.loads(pickle.dumps(x)))


def _portico_igual(a, b):
    """Snapshot, resultados, combinações e avisos iguais byte a byte (pickle canônico) e no texto."""
    for x, y in zip(a[:4], b[:4]):
        assert _canonico(x) == _canonico(y)
        assert _texto(x) == _texto(y)


@pytest.mark.parametrize("processos", [1, 3])
def test_segundo_global_sem_mudanca_igual_a_rodada_completa(memoria, monkeypatch, processos):
    proj, ed = _caso_duas_plantas()
    grupos = eg.DIMENSIONAR["pilares"]
    primeiro = eg.executar(proj, ed, grupos, processos=processos)
    assert primeiro.ok, (primeiro.erros, primeiro.erros_vigas)
    assert {a.name.rsplit(".", 1)[1] for a in memoria.iterdir()} == {mg.PORTICO, mg.VIGAS}
    portico_1 = eg.portico_guardado(proj, ed)

    # oráculo: a rodada completa, com a memória desligada
    monkeypatch.setenv("ESTRUCTO_MEMORIA_GLOBAL", "")
    eg.esquecer_porticos()
    completo = eg.executar(proj, ed, grupos, processos=processos)
    portico_completo = eg.portico_guardado(proj, ed)

    monkeypatch.setenv("ESTRUCTO_MEMORIA_GLOBAL", str(memoria))
    eg.esquecer_porticos()
    andamento = []
    with monkeypatch.context() as m:
        _sem_recalcular(m)
        segundo = eg.executar(proj, ed, grupos, processos=processos, aviso=andamento.append)
    assert segundo.ok, (segundo.erros, segundo.erros_vigas)
    assert any(a.passo == eg.PORTICO and "último processamento" in a.texto for a in andamento)
    assert any(a.passo == eg.VIGAS and "último processamento" in a.texto for a in andamento)
    _vigas_iguais(completo, segundo)
    _vigas_iguais(primeiro, segundo)
    _portico_igual(portico_completo, eg.portico_guardado(proj, ed))
    _portico_igual(portico_1, eg.portico_guardado(proj, ed))
    assert _texto(completo.pilares) == _texto(segundo.pilares)
    assert completo.avisos_portico == segundo.avisos_portico


def _chaves(proj, ed, processos=1, portico=True):
    c = mg.conteudo_do_modelo(proj, ed)
    return (mg.chave(mg.PORTICO, c, "serial"), mg.chave(mg.VIGAS, c, min(processos, 3), portico))


def _mudancas():
    from estructo.modelo import Criterio
    from estructo.modelo import elementos as el

    def altura(proj, ed):
        ed.pavimentos[1].vigas[0].h = 0.55

    def carga(proj, ed):
        ed.pavimentos[1].lajes[0].cargas[0].valor = 2.0000001

    def criterio(proj, ed):
        proj.criterios.append(Criterio(escopo="edificio", alvo=ed.id, chave="vigas_cobrimento", valor=0.03))

    def tipo_do_numero(proj, ed):
        ed.pavimentos[1].lajes[0].cargas[0].valor = 2                  # 2.0 → 2: mesmo valor, outro tipo

    def ordem(proj, ed):
        vs = ed.pavimentos[1].vigas
        vs[0], vs[1] = vs[1], vs[0]

    def viga_nova(proj, ed):
        ed.pavimentos[1].vigas.append(el.Viga("V9", b=0.15, h=0.40, pontos=[(0.0, 2.0), (6.0, 2.0)]))

    def obra(proj, ed):
        proj.obra.nome = proj.obra.nome + " (2)"

    def perfil_de_cabo(proj, ed):
        from types import SimpleNamespace
        ed.perfis_cabos = [*(ed.perfis_cabos or []), SimpleNamespace(id="C1", nome="C1")]

    return [altura, carga, criterio, tipo_do_numero, ordem, viga_nova, obra, perfil_de_cabo]


@pytest.mark.parametrize("mudar", _mudancas(), ids=lambda f: f.__name__)
def test_qualquer_mudanca_de_calculo_muda_a_chave(memoria, mudar):
    proj, ed = _caso_duas_plantas()
    antes = _chaves(proj, ed)
    assert None not in antes
    proj2 = copy.deepcopy(proj)
    mudar(proj2, proj2.edificios[0])
    depois = _chaves(proj2, proj2.edificios[0])
    assert antes[0] != depois[0] and antes[1] != depois[1]


def test_desenho_e_revisao_nao_mudam_a_chave(memoria):
    proj, ed = _caso_duas_plantas()
    antes = _chaves(proj, ed)
    v = ed.pavimentos[1].vigas[0]
    v.deslocamento_titulo = (0.3, -0.2)
    v.revisao = (v.revisao or 0) + 5
    ed.folhas = []
    assert _chaves(proj, ed) == antes
    assert _chaves(copy.deepcopy(proj), copy.deepcopy(ed)) == antes          # outro objeto, mesmo conteúdo


def test_codigo_e_modo_da_rodada_mudam_a_chave(memoria, monkeypatch):
    from estructo.pilares import memoria_lances as ml
    proj, ed = _caso_duas_plantas()
    base = _chaves(proj, ed)
    assert _chaves(proj, ed, processos=3)[1] != base[1]
    assert _chaves(proj, ed, processos=2)[1] not in (base[1], _chaves(proj, ed, processos=3)[1])
    assert _chaves(proj, ed, portico=False)[1] != base[1]
    c = mg.conteudo_do_modelo(proj, ed)
    assert mg.chave(mg.PORTICO, c, "processo") != base[0]
    monkeypatch.setattr(ml, "_IMPRESSAO", b"outro programa")
    assert _chaves(proj, ed) != base
    monkeypatch.setattr(ml, "_IMPRESSAO", None)                  # sem os fontes: não usa a memória
    assert _chaves(proj, ed) == (None, None)


def test_desligada_nao_grava(monkeypatch, tmp_path):
    monkeypatch.setenv("ESTRUCTO_MEMORIA_GLOBAL", "")
    proj, ed = _caso_duas_plantas()
    assert _chaves(proj, ed) == (None, None)
    assert eg.executar(proj, ed, eg.DIMENSIONAR["vigas"]).ok
    assert not list(tmp_path.iterdir())


def test_arquivo_estragado_recalcula(memoria):
    proj, ed = _caso_duas_plantas()
    grupos = eg.DIMENSIONAR["vigas"]
    completo = eg.executar(proj, ed, grupos)
    for a in memoria.iterdir():
        a.write_bytes(a.read_bytes()[: len(a.read_bytes()) // 2])          # truncado
    andamento = []
    segundo = eg.executar(proj, ed, grupos, aviso=andamento.append)
    assert not any("último processamento" in a.texto for a in andamento)
    _vigas_iguais(completo, segundo)
    k_portico, k_vigas = _chaves(proj, ed)
    assert mg.ler_portico(k_portico)[1] is not None and mg.ler_vigas(k_vigas) is not None   # regravados inteiros


def test_portico_com_erro_nao_guarda_nada(memoria, monkeypatch):
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj, ed = _caso_duas_plantas()

    def falha(*_a, **_k):
        raise RuntimeError("pórtico singular")
    monkeypatch.setattr(pm, "portico_resolvido", falha)
    r = eg.executar(proj, ed, eg.DIMENSIONAR["vigas"])
    assert eg.PORTICO in r.erros
    assert not list(memoria.iterdir())


def test_cancelado_nao_guarda_o_portico(memoria):
    proj, ed = _caso_duas_plantas()
    passos = []

    def cancelar():
        return eg.VIGAS in passos

    r = eg.executar(proj, ed, eg.DIMENSIONAR["vigas"], cancelar=cancelar, processos=3,
                    aviso=lambda a: passos.append(a.passo))
    assert r.cancelado
    assert not [a for a in memoria.iterdir() if a.name.endswith("." + mg.PORTICO)]


class _Instavel:
    """Cada ida ao pickle leva um número novo: o que volta é outro objeto."""
    idas = 0

    def __init__(self, n=0):
        self.n = n

    def __reduce__(self):
        _Instavel.idas += 1
        return (_Instavel, (_Instavel.idas,))

    def __repr__(self):
        return f"_Instavel({self.n})"


def test_pickle_que_nao_volta_igual_nao_e_guardado():
    assert mg._pickle_que_volta_igual(_Instavel()) is None
    assert mg._pickle_que_volta_igual({"a": (1.0, -0.0), "b": [None, "x"]}) is not None


def test_detalhes_aplicados_pelo_global_nao_mudam_a_chave(memoria):
    """Como na janela: o global com o detalhamento e os detalhes aplicados ao projeto pelo comando do «Detalhar
    elementos» (documentação). O próximo global sem mudança no modelo tem de achar a memória."""
    from estructo.aplicacoes import detalhar as dtl
    from estructo.modelo import comandos as cmd
    proj, ed = _caso_duas_plantas()
    antes = _chaves(proj, ed)
    r = eg.executar(proj, ed, eg.DIMENSIONAR["pilares"] + ("lajes",), detalhar=True)
    assert r.ok and r.detalhes, (r.erros, r.erros_vigas)
    res = dtl.detalhar(proj, ed, r.tipos_detalhados, docs=r.detalhes, avisos=r.avisos_detalhes)
    assert not res.diferenca.vazia
    cmd.aplicar(ed, res.diferenca)
    assert _chaves(proj, ed) == antes
    andamento = []
    eg.executar(proj, ed, eg.DIMENSIONAR["pilares"] + ("lajes",), detalhar=True, aviso=andamento.append)
    assert {a.passo for a in andamento if "último processamento" in a.texto} == {eg.PORTICO, eg.VIGAS}


def test_processos_mortos_nao_prendem_a_planta_que_espera_a_grelha():
    """PG.57: a grelha cai com os processos mortos (Cancelar, falta de memória) e o aviso roda na linha de controle do
    executor com a trava dele presa: mandar a planta dali travava o programa. A planta fica com o mesmo erro."""
    import os
    from concurrent.futures import ProcessPoolExecutor
    from concurrent.futures.process import BrokenProcessPool
    ex = ProcessPoolExecutor(1)
    planta = eg._planta_depois_da_grelha(ex, "E", "P", ex.submit(os._exit, 1))
    assert isinstance(planta.exception(timeout=30), BrokenProcessPool)
    ex.shutdown(wait=True)

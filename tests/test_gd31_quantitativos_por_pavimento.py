"""GD.31 (24/12/2026): os quantitativos de cada planta recortam só os elementos do pavimento, e as folhas vão aos processos
uma a uma. Oráculo dos quantitativos: o recorte dos encontros do edifício inteiro, como era feito."""
import threading
from concurrent.futures import Future, ProcessPoolExecutor, wait
from pathlib import Path

import pytest

from estructo.desenho import formas_em_processos as fp
from estructo.desenho import quantitativos_planta as qp
from estructo.geometria.encontros import recortar_encontros
from estructo.geometria.solidos import solidos_do_edificio
from estructo.modelo import arquivo

EXEMPLOS = Path(__file__).resolve().parents[1] / "exemplos"


def _do_edificio_inteiro(ed):
    todos = [p for lista in solidos_do_edificio(ed).values() for p in lista]
    return [p for lista in recortar_encontros(todos).values() for p in lista
            if p.tipo in qp.GRUPO_DO_TIPO and p.ocorrencia == 1]


def _igual(ed):
    inteiro = _do_edificio_inteiro(ed)
    for pav in ed.pavimentos:
        assert qp._recortados(ed, pav.id) == [p for p in inteiro if p.pavimento_id == pav.id], pav.nome
    return inteiro


@pytest.mark.parametrize("nome", ["Edificio-exemplo-completo.estr", "Edificio-exemplo-3D.estr"])
def test_pecas_iguais_as_do_edificio_inteiro(nome):
    ed = arquivo.abrir(EXEMPLOS / nome).edificios[0]
    inteiro = _igual(ed)
    assert {"Pilar", "Viga", "Laje"} <= {p.tipo for p in inteiro}
    por_elemento = qp.quantitativos_por_elemento(ed)
    for pav in ed.pavimentos:
        q = qp.quantitativos_do_edificio(ed)[pav.id]
        assert q == qp.quantitativos_do_pavimento(ed, pav.id)
        assert q.concreto == pytest.approx(sum(x.concreto for x in por_elemento if x.pavimento_id == pav.id))


def test_pecas_iguais_com_viga_pre_moldada():
    """A peça e a capa pré-moldadas são recortadas à parte (`solidos_pecas.recortar`), também com `somente`."""
    from tests.test_secoes_pecas_pre4b import DENTES, viga
    _p, ed, _v = viga("I", 0.40, 0.80, vaos=2, capa_h=0.05, capa_b=1.00, capa_alma_h=0.25, capa_alma_b=0.20, **DENTES)
    assert "Viga" in {p.tipo for p in _igual(ed)}


class _Executor:
    """Dois processos que só acabam quando o teste manda; `fecha_em`: quantos pedidos aceita."""
    _max_workers = 2

    def __init__(self, fecha_em=99):
        self.pedidos, self.fecha_em = [], fecha_em

    def submit(self, peso):
        if len(self.pedidos) == self.fecha_em:
            raise RuntimeError("cannot schedule new futures after shutdown")
        futuro = Future()
        futuro.set_running_or_notify_cancel()
        self.pedidos.append((peso, futuro))
        return futuro


def _entrega(executor):
    return fp._Entrega(executor, [fp._Tarefa([], peso=p) for p in (3, 9, 1, 7, 5)], lambda t: (t.peso,))


def test_cada_processo_recebe_a_seguinte_quando_acaba():
    executor = _Executor()
    entrega = _entrega(executor)
    assert [p for p, _f in executor.pedidos] == [9, 7]          # uma por processo, as mais pesadas
    assert entrega.a_mais_leve().peso == 1                      # o principal não fica parado
    executor.pedidos[1][1].set_result(None)
    assert [p for p, _f in executor.pedidos] == [9, 7, 5]
    entrega.parar()                                             # Cancelar: nenhuma nova
    executor.pedidos[0][1].set_result(None)
    assert len(executor.pedidos) == 3 and entrega.a_mais_leve() is None


def test_executor_fechado_deixa_as_outras_para_o_principal():
    executor = _Executor(fecha_em=2)
    entrega = _entrega(executor)
    executor.pedidos[0][1].set_result(None)
    assert [entrega.a_mais_leve().peso for _ in range(3)] == [1, 3, 5]


def test_processo_que_cai_nao_prende_a_entrega():
    """A falha de verdade: o executor avisa a queda com a trava dele fechada, e pedir outra tarefa ali não voltaria."""
    import os
    with ProcessPoolExecutor(1) as executor:
        tarefas = [fp._Tarefa([], peso=p) for p in (3, 2, 1)]
        entrega = fp._Entrega(executor, tarefas, lambda t: (os._exit, 1))
        linha = threading.Thread(target=wait, args=([tarefas[0].futuro],), daemon=True)
        linha.start()
        linha.join(30)
        fechou = threading.Thread(target=executor.shutdown, daemon=True)
        fechou.start()
        fechou.join(30)
        assert not linha.is_alive() and not fechou.is_alive()
        assert [entrega.a_mais_leve().peso for _ in range(2)] == [1, 2]

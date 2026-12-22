"""GD.10b (14/12/2026): com o início dos processos por «spawn» (Windows), o projeto vai aos processos num pickle gravado
uma vez (`vigas.processamento.iniciadores`), apagado quando a pilha fecha; no «fork», o próprio projeto."""
import multiprocessing
from contextlib import ExitStack
from pathlib import Path

from estructo.vigas import processamento as pv


def test_spawn_pickle_uma_vez_e_apagado(monkeypatch):
    monkeypatch.setattr(multiprocessing, "get_start_method", lambda *a, **k: "spawn")
    projeto = {"nome": "X", "lista": list(range(10))}
    pilha = ExitStack()
    inicio, args = pv.iniciadores(projeto, pilha)
    assert inicio is pv.iniciar_processo_do_arquivo and Path(args[0]).is_file()
    monkeypatch.setattr(pv, "_PROJETO_DO_PROCESSO", None)
    monkeypatch.setattr("estructo.processos_trabalho.preparar_processo_de_trabalho", lambda: None)
    inicio(*args)
    assert pv._PROJETO_DO_PROCESSO == projeto
    pilha.close()
    assert not Path(args[0]).exists()


def test_fork_leva_o_proprio_projeto(monkeypatch):
    monkeypatch.setattr(multiprocessing, "get_start_method", lambda *a, **k: "fork")
    projeto = object()
    inicio, args = pv.iniciadores(projeto, ExitStack())
    assert inicio is pv.iniciar_processo and args == (projeto,)


def test_assinaturas_iguais_as_do_asdict_inteiro():
    """GD.10b: `processamento._sem` só com os campos que ficam dá o mesmo dicionário do `asdict` inteiro filtrado."""
    from dataclasses import asdict

    from estructo import processamento as prc
    from tests.test_elementos_fisicos import _edificio
    ed = _edificio()

    def antes(obj, *excluir):
        fora = prc.FORA_DA_ASSINATURA | set(excluir)
        return prc.sem_desenho({k: v for k, v in asdict(obj).items() if k not in fora})
    assert prc._sem(ed, "pavimentos", "pilares", "id") == antes(ed, "pavimentos", "pilares", "id")
    for p in ed.pavimentos:
        assert prc._sem(p, "vigas") == antes(p, "vigas")
        for v in p.vigas:
            assert prc._sem(v) == antes(v)

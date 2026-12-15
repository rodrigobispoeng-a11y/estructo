"""Captura das flechas de pavimento do processamento global (FL.1, 15/12/2026): cada chamada de
`vigas.processamento._flechas_do_pavimento_no_processo` grava num pickle os argumentos, o projeto do processo e o
resultado, para medir e comparar só as flechas (`tools/bench/flechas_pavimento.py`) sem rodar o global inteiro.

    FLECHAS_CAPTURA=<pasta> PYTHONPATH=tools/bench/flechas_captura:<raiz> python tools/bench/global_assinatura.py ...

Só age com a variável FLECHAS_CAPTURA; os processos filhos (spawn) herdam o ambiente e passam por aqui também. As
capturas trazem a obra: gravar fora do repositório."""
import os

if os.environ.get("FLECHAS_CAPTURA"):
    import functools
    import importlib.abc
    import importlib.util
    import pickle
    import sys
    import time

    _PASTA = os.environ["FLECHAS_CAPTURA"]
    _NOME = "_flechas_do_pavimento_no_processo"

    def _envolver(mod):
        original = getattr(mod, _NOME)

        @functools.wraps(original)
        def envolvida(edificio_id, snapshot, combinacoes, vigas, ocorrencia, arm_lajes=None):
            t = time.perf_counter()
            r = original(edificio_id, snapshot, combinacoes, vigas, ocorrencia, arm_lajes)
            dur = time.perf_counter() - t
            os.makedirs(_PASTA, exist_ok=True)
            nome = os.path.join(_PASTA, f"flecha-{os.getpid()}-{time.time_ns()}.pickle")
            with open(nome, "wb") as saida:
                pickle.dump({"edificio_id": edificio_id, "snapshot": snapshot, "combinacoes": combinacoes,
                             "vigas": vigas, "ocorrencia": ocorrencia, "arm_lajes": arm_lajes,
                             "projeto": mod._PROJETO_DO_PROCESSO, "resultado": r, "duracao": dur},
                            saida, protocol=pickle.HIGHEST_PROTOCOL)
            return r
        setattr(mod, _NOME, envolvida)

    class _Gancho(importlib.abc.MetaPathFinder):
        def find_spec(self, nome, path, target=None):
            if nome != "estructo.vigas.processamento":
                return None
            sys.meta_path.remove(self)
            try:
                spec = importlib.util.find_spec(nome)
            finally:
                sys.meta_path.insert(0, self)
            carregar = spec.loader.exec_module

            def exec_module(modulo):
                carregar(modulo)
                _envolver(modulo)
            spec.loader.exec_module = exec_module
            return spec

    sys.meta_path.insert(0, _Gancho())

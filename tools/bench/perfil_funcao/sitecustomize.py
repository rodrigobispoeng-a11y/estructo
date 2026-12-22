"""cProfile de uma função dentro do processamento global (RR.21, 15/12/2026): cada chamada de
`PERFIL_FUNCAO=<módulo>:<função>` grava `<PERFIL_SAIDA>/<função>-<pid>-<n>.prof` (e o tempo sem perfil não se mede
aqui: usar a linha do tempo para isso).

    PERFIL_FUNCAO=estructo.analitico.transferencia:transferir_edificio PERFIL_SAIDA=<pasta> \\
    PYTHONPATH=tools/bench/perfil_funcao:<raiz> python tools/bench/global_assinatura.py ...

Só age com a variável PERFIL_FUNCAO; os processos filhos (spawn) herdam o ambiente. O cProfile infla 2–5× as funções
de laço curto: serve para achar onde está o tempo, não para dar o número."""
import os

if os.environ.get("PERFIL_FUNCAO"):
    import functools
    import importlib.abc
    import importlib.util
    import sys

    _MOD, _FUNC = os.environ["PERFIL_FUNCAO"].split(":")
    _SAIDA = os.environ.get("PERFIL_SAIDA", ".")
    _N = [0]

    def _envolver(mod):
        original = getattr(mod, _FUNC)

        @functools.wraps(original)
        def envolvida(*args, **kw):
            import cProfile
            pr = cProfile.Profile()
            pr.enable()
            try:
                return original(*args, **kw)
            finally:
                pr.disable()
                _N[0] += 1
                os.makedirs(_SAIDA, exist_ok=True)
                pr.dump_stats(os.path.join(_SAIDA, f"{_FUNC}-{os.getpid()}-{_N[0]}.prof"))
        setattr(mod, _FUNC, envolvida)

    class _Gancho(importlib.abc.MetaPathFinder):
        def find_spec(self, nome, path, target=None):
            if nome != _MOD:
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

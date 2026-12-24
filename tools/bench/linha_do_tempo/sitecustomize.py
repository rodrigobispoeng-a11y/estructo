"""Linha do tempo do processamento global (RR.18, 15/12/2026): início e fim de cada tarefa dos processos de trabalho e
das fases do processo principal, num arquivo de texto, para saber o que corre junto com o quê (o perfil por amostras
soma o processador de todos os processos e não diz o que atrasa o fim).

    LINHA_DO_TEMPO=<arquivo.txt> PYTHONPATH=tools/bench/linha_do_tempo:<raiz> python tools/bench/global_assinatura.py ...

Cada linha: segundos desde o início da rodada, pid, «+»/«-», função e o primeiro argumento curto. Só age com a
variável LINHA_DO_TEMPO; os processos filhos (spawn) herdam o ambiente e passam por aqui também."""
import os

if os.environ.get("LINHA_DO_TEMPO"):
    import functools
    import time

    _ARQ = os.environ["LINHA_DO_TEMPO"]
    _T0 = float(os.environ.setdefault("LINHA_DO_TEMPO_T0", repr(time.time())))
    ALVOS = {
        "estructo.execucao_global": ("_pavimento_no_processo", "_hiperestatico_no_processo",
                                     "_refazer_no_processo", "_trocar_no_processo",
                                     "_grelha_no_processo", "_portico_no_processo", "_grelhas_em_paralelo",
                                     "_vigas_com_portico_em_paralelo", "_portico_com_grelhas_em_paralelo",
                                     "_segunda_ordem_das_vigas"),
        "estructo.vigas.processamento": ("flechas_em_paralelo", "_flechas_do_pavimento_no_processo",
                                         "processar_pavimento"),
        "estructo.analitico.transferencia": ("transferir_edificio",),      # RR.21
        "estructo.aplicacoes.pilares_do_modelo": ("portico_resolvido",),   # RR.24: as partes do pórtico
        "estructo.lajes.hiperestatico": ("portico_com_hiperestatico",),
        # PG.60: as etapas do pórtico grande e cada caso de carga
        "estructo.aplicacoes.portico_em_etapas": ("_resolver", "_montar_segunda", "_juntar", "_fechar"),
        "estructo.analitico.cargas": ("carregar_portico",),
        # EM.26: a emissão das folhas
        "estructo.desenho.emitir": ("emitir", "_iniciar_processo", "_gravar_no_processo", "_gravar_aqui",
                                    "_refazer_aqui", "_conferir"),
        "estructo.desenho.saida_folha": ("dxf_da_folha", "exportar_dxf", "exportar_pdf"),
    }

    def _linha(sinal, nome, args):
        a = next((x for x in args[1:2] if isinstance(x, str)), "")
        if not a and len(args) > 1 and hasattr(args[1], "barras"):     # a grelha (flechas): o tamanho dela
            a = f"barras={len(args[1].barras)}"
        if not a and len(args) > 1 and hasattr(args[1], "titulo"):     # a folha (emissão)
            a = str(args[1].titulo).replace(" ", "_")
        with open(_ARQ, "a", encoding="utf-8") as f:
            f.write(f"{time.time() - _T0:9.2f} {os.getpid()} {sinal} {nome} {a[:12]}\n")

    def _envolver(mod, nome):
        original = getattr(mod, nome)

        @functools.wraps(original)
        def envolvida(*args, **kw):
            _linha("+", nome, args)
            try:
                return original(*args, **kw)
            finally:
                _linha("-", nome, args)
        setattr(mod, nome, envolvida)

    import importlib.abc
    import sys

    class _Gancho(importlib.abc.MetaPathFinder):
        def find_spec(self, nome, path, target=None):
            if nome not in ALVOS:
                return None
            sys.meta_path.remove(self)
            try:
                import importlib.util
                spec = importlib.util.find_spec(nome)
            finally:
                sys.meta_path.insert(0, self)
            carregar = spec.loader.exec_module

            def exec_module(modulo):
                carregar(modulo)
                for f in ALVOS[nome]:
                    if hasattr(modulo, f):
                        _envolver(modulo, f)
            spec.loader.exec_module = exec_module
            return spec

    sys.meta_path.insert(0, _Gancho())
    _linha("+", "python", ())                    # o processo começou (o fim dele não aparece)

"""O pórtico grande do global em etapas, cada uma num processo novo (PG.58, 23/12/2026, memória da OBRA-7). Sem Qt.

O processo do pórtico guardava ao mesmo tempo as grelhas, as duas voltas (D-2335), as fatorações (~1 GB cada) e os
resultados dos três pórticos; no Windows a memória liberada no meio não voltava ao sistema (8,6 GB no notebook). Aqui
ele só coordena: cada etapa lê de arquivo o que precisa, grava o que faz e sai, e a memória dela sai junto. As contas são
as do caminho de sempre (`pilares_do_modelo.resolver_voltas`), na mesma ordem dentro de cada pórtico. O principal, o
enrijecido e o VTN não dependem um do outro e rodam ao mesmo tempo quando a memória livre dá. O snapshot não entra no processo
que fatora: outro, antes, o lê e deixa prontas as cargas e os elementos (`_preparar`, PG.67)."""
from __future__ import annotations

import contextlib
import multiprocessing
import os
import pickle
import tempfile
import threading
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

from estructo import processos_trabalho as pt
from estructo.aplicacoes import etapas_no_calculo as ec
from estructo.aplicacoes import pilares_do_modelo as pm

PRINCIPAL, ENRIJECIDO, VTN = "principal", "enrijecido", "vtn"
# memória que o processo de um pórtico pede ÷ o pórtico empacotado (OBRA-7: 5,6 GB para 0,20 GB, dos quais 3 GB são reserva
# da SuperLU que não se usa; PG.67). Fica em 25: mais pórticos juntos poupariam segundos e subiriam o pico somado
PICO_POR_EMPACOTADO = 25


def grande(snap) -> bool:
    from estructo.analitico.solver import nucleo
    return 6 * len(snap.nos) >= nucleo.FATOR_GRANDE


def resolvido(projeto, edificio, quem, extras, antes_das_grelhas, arquivo: str, no_fim=None) -> bool:
    """`portico_resolvido(..., soltar_grelhas=True)` gravado em `arquivo`, depois de `no_fim(projeto, edificio,
    portico)`, uma função de módulo (vai por nome ao outro processo). As grelhas vêm do contexto
    (`grelha.mesas_guardadas`). Pórtico pequeno: tudo neste processo."""
    carregado = {} if pm._normal_na_transferencia(projeto, edificio) else None
    montado = pm.montar_volta(projeto, edificio, quem, carregado is None, None, antes_das_grelhas, carregado)
    if not grande(montado[0]):
        portico = pm.resolver_voltas(projeto, edificio, quem, extras, True, montado, carregado)
        _fechar(projeto, edificio, portico, arquivo, no_fim)
        return False
    from estructo.analitico import grelha
    with tempfile.TemporaryDirectory(prefix="estructo-portico-", ignore_cleanup_errors=True) as pasta:
        def em(nome):
            return os.path.join(pasta, nome)
        duas_voltas = carregado is not None and montado[1][1] is None
        _gravar(em("volta1"), (montado, carregado if duas_voltas else None))
        if duas_voltas:
            grelha.contexto_no_arquivo(edificio, em("contexto"))
        del montado, carregado
        grelha.esquecer_grelhas()
        pt.soltar_memorias_de_conta()
        fazer = _Etapas(projeto, edificio.id)
        volta, partes = em("volta1"), {}
        if duas_voltas:
            fazer.partes(volta, partes, (PRINCIPAL, ENRIJECIDO), em("volta1-"))
            if fazer(_montar_segunda, volta, partes, em("contexto"), quem, em("volta2")):
                for caminho in (volta, em("contexto"), *partes.values()):
                    os.remove(caminho)
                volta, partes = em("volta2"), {}
        fazer.partes(volta, partes, (PRINCIPAL, ENRIJECIDO, VTN) if extras else (PRINCIPAL,), em("parte-"))
        ec.esperar_entrega()                                     # PRE.10b3: aqui, que este processo é filho do programa e vê se ele morre
        fazer(_juntar, volta, partes, extras, arquivo, no_fim, ec.arquivo_das_etapas())
    return True


def _fechar(projeto, edificio, portico, arquivo, no_fim) -> None:
    pt.soltar_memorias_de_conta()
    if portico.com_extras:
        ec.com_etapas(projeto, edificio, portico)                # PRE.10
    if no_fim is not None:
        no_fim(projeto, edificio, portico)
    pt.soltar_memorias_de_conta()
    _gravar(arquivo, portico)


def _gravar(caminho: str, valor) -> None:
    with open(caminho, "wb") as f:
        pickle.dump(valor, f, pickle.HIGHEST_PROTOCOL)


def _ler(caminho: str):
    with open(caminho, "rb") as f:
        return pickle.load(f)


class _Etapas:
    """As etapas em processos novos («spawn»: não herdam a memória deste)."""

    def __init__(self, projeto, edificio_id):
        self.projeto, self.edificio_id = projeto, edificio_id

    def _executor(self, processos: int) -> ProcessPoolExecutor:
        return ProcessPoolExecutor(processos, mp_context=multiprocessing.get_context("spawn"),
                                   initializer=_iniciar, initargs=(self.projeto,))

    def __call__(self, etapa, *args):
        with self._executor(1) as ex:
            return ex.submit(etapa, self.edificio_id, *args).result()

    def partes(self, volta: str, feitas: dict, nomes, prefixo: str) -> None:
        """Põe em `feitas` ({nome: arquivo}) os pórticos de `nomes` que faltam, cada um resolvido num processo."""
        faltam = [n for n in nomes if n not in feitas]
        if faltam:
            self(_preparar, volta, faltam, prefixo)
        while faltam:
            n = quantos_juntos(volta, len(faltam))
            juntos, faltam = faltam[:n], faltam[n:]
            with self._executor(len(juntos)) as ex:
                futuros = {n: ex.submit(_resolver, self.edificio_id, volta, n, prefixo + n) for n in juntos}
                for n, f in futuros.items():
                    f.result()
                    feitas[n] = prefixo + n


def quantos_juntos(volta: str, faltam: int) -> int:
    livre = pt.memoria_livre_mb()
    if livre is None:
        return 1
    pico = max(1.0, os.path.getsize(volta) / 2**20 * PICO_POR_EMPACOTADO)
    return max(1, min(faltam, int(livre * pt.FRACAO_DA_MEMORIA_LIVRE // pico)))


def _iniciar(projeto) -> None:
    from estructo.vigas import processamento as pv
    _sair_com_o_pai()
    pv.iniciar_processo(projeto)


def _sair_com_o_pai() -> None:
    """O Cancelar termina o processo do pórtico, que não tem como avisar os dele: eles saem quando ele some."""
    from multiprocessing.connection import wait
    pai = multiprocessing.parent_process()

    def vigiar():
        wait([pai.sentinel])
        os._exit(1)
    if pai is not None:
        threading.Thread(target=vigiar, name="sair-com-o-pai", daemon=True).start()


def _do_processo(edificio_id):
    from estructo.vigas import processamento as pv
    projeto = pv._PROJETO_DO_PROCESSO
    return projeto, next(e for e in projeto.edificios if e.id == edificio_id)


def _preparar(edificio_id, volta: str, nomes, prefixo: str) -> None:
    """PG.67: os pórticos de `nomes` prontos para resolver, cada grupo de casos da mesma rigidez num arquivo (`_grupo`), e o
    índice deles em `prefixo + nome + ".indice"`: (hash, casos na ordem, número de grupos) ou None sem esse pórtico. O
    snapshot da OBRA-7 ocupa 1,2 GB em objetos do Python, que não voltam ao sistema quando ele sai: num processo só dele,
    essa memória não se soma à da fatoração. O caso que foge do comum (`casos.separar`: temperatura, retração) vai já resolvido."""
    from estructo.analitico import pilares_nascendo as pn
    from estructo.analitico import vtn as vt
    from estructo.analitico.solver import casos as cs
    from estructo.analitico.solver import nucleo
    projeto, edificio = _do_processo(edificio_id)
    snap = _ler(volta)[0][0]
    for nome in nomes:
        if nome == PRINCIPAL:
            outro, grupos = snap, vt.grupos_de_casos(snap)
        elif nome == ENRIJECIDO:
            outro, grupos = pm.snapshot_enrijecido(projeto, edificio, snap), [(False, pn.casos_do_enrijecido(snap))]
        else:
            outro, grupos = vt.portico_vtn(snap), [(False, vt.casos_do_vtn(snap))]
        pt.soltar_memorias_de_conta()            # os textos do hash
        if outro is None:
            _gravar(prefixo + nome + ".indice", None)
            continue
        ordem = [c.id for c in snap.casos if any(c.id in ids for _s, ids in grupos)]
        grupos = [g for g in grupos if g[1]]
        for k, (sem_mulaxi, ids) in enumerate(grupos):
            modelo = (vt.sem_mulaxi_para_resolver(outro) if sem_mulaxi else None) or outro
            comuns, fora = cs.separar(modelo, ids)
            preparado = cs.preparar(modelo, comuns)
            if preparado is None:
                fora = ids
            resolver = cs.ResolvedorDeCasos()
            resolvidos = {c: resolver(modelo, c) for c in fora}
            if grande(modelo):
                nucleo.esquecer_fatores()        # o do caso que se resolveu aqui não acompanha os grupos seguintes
            _gravar(_grupo(prefixo + nome, k), (preparado, resolvidos))
            del preparado, resolvidos, resolver, modelo
        _gravar(prefixo + nome + ".indice", (outro.hash, ordem, len(grupos)))
        del outro


def _apagar(caminho: str) -> None:
    """Já lido: se outro programa o segura (antivírus no Windows), sai com a pasta temporária."""
    with contextlib.suppress(OSError):
        os.remove(caminho)


def _grupo(caminho: str, k: int) -> str:
    return f"{caminho}.grupo{k}"


def _resolver(edificio_id, volta: str, nome: str, saida: str) -> None:
    """Os casos de um dos três pórticos, dos arquivos do `_preparar`: grava (hash dele, {caso: resultado}), ou None sem esse
    pórtico."""
    from estructo.analitico.solver import casos as cs
    from estructo.analitico.solver import nucleo
    from estructo.analitico.solver import snapshot as ss
    indice = _ler(saida + ".indice")
    _apagar(saida + ".indice")
    if indice is None:
        _gravar(saida, None)
        return
    hash_, ordem, grupos = indice
    prontos, eixos = {}, None
    for k in range(grupos):
        preparado, resolvidos = _ler(_grupo(saida, k))
        _apagar(_grupo(saida, k))
        if preparado is not None:
            try:
                resolvidos |= cs.resolver_preparados(preparado, eixos)
            except nucleo.Mecanismo as erro:
                raise ss.MecanismoLocalizado(_ler(volta)[0][0], erro) from erro     # os três têm os mesmos nós
            del preparado
        for caso, r in resolvidos.items():
            # D-2023: o do pórtico sem o MULAXI leva o hash do principal, para a superposição
            prontos[caso] = r if r.hash_snapshot == hash_ else replace(r, hash_snapshot=hash_)
            eixos = r.eixos
    _gravar(saida, (hash_, {c: prontos[c] for c in ordem}))


def _prontos(partes: dict) -> dict:
    """As partes lidas; os eixos das barras, iguais nos três pórticos, ficam num dicionário só (PG.67)."""
    prontos, eixos = {}, None
    for nome, caminho in partes.items():
        p = _ler(caminho)
        if p is None:
            continue
        casos = p[1]
        for c, r in casos.items():
            if eixos is None:
                eixos = r.eixos
            elif r.eixos is not eixos and r.eixos == eixos:
                casos[c] = replace(r, eixos=eixos)
        prontos[nome] = p
    return prontos


def _montar_segunda(edificio_id, volta: str, partes: dict, contexto: str, quem: str, saida: str) -> bool:
    """D-2335: a normal do enrijecido da 1ª volta e, com ela, a 2ª volta montada em `saida`. Falso: não há normal a levar
    e a 1ª volta fica."""
    from estructo.analitico import grelha
    projeto, edificio = _do_processo(edificio_id)
    montado, carregado = _ler(volta)
    prontos = _prontos(partes)
    primeira = pm.resolver_volta(projeto, edificio, montado, False, prontos)
    normais, enrijecido = pm.normais_da_volta(projeto, edificio, primeira, prontos.get(ENRIJECIDO))
    del montado, prontos, primeira, enrijecido
    if not normais:
        return False
    pt.soltar_memorias_de_conta()
    with grelha.mesas_guardadas():
        grelha.contexto_do_arquivo(edificio, contexto)
        montado = pm.montar_volta(projeto, edificio, quem, True, normais, carregado=carregado)
    del carregado
    pt.soltar_memorias_de_conta()
    _gravar(saida, (montado, None))
    return True


def _juntar(edificio_id, volta: str, partes: dict, extras: bool, arquivo: str, no_fim, etapas_em: str | None = None) -> None:
    projeto, edificio = _do_processo(edificio_id)
    portico = pm.resolver_volta(projeto, edificio, _ler(volta)[0], extras, _prontos(partes))
    with ec.recebendo(etapas_em):                                    # PRE.10b3: este processo é outro
        _fechar(projeto, edificio, portico, arquivo, no_fim)

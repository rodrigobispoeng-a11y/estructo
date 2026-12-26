"""TK.6: os comandos da ponte com o Tekla para a IA. Sem Qt; entra no catálogo pelo fim de `catalogo.py`.

Ler e comparar não mudam nada e rodam direto. Importar, atualizar e enviar abrem no Estructo a mesma janela do ribbon, com o pedido marcado, e
só a pessoa conclui, em qualquer nível (ADR-0008, seção 4; D-3332). Salvar o modelo do Tekla não é comando.
"""
from __future__ import annotations

import contextlib
import contextvars

from estructo.aplicacao.catalogo import LEITURA, PONTE, edificio_do_projeto, registrar
from estructo.modelo.comandos import ComandoRecusado
from estructo.tekla.pedido_ia import PedidoIA, criterios_do_edificio, nome_do_modelo

MAXIMO_DE_LINHAS = 300


class SemTela:
    """Sem o Estructo aberto só se lê. A tela troca por um objeto com os mesmos `ponte` e `rodar`, e com `pedir`."""

    @property
    def ponte(self):
        from estructo.tekla import ponte_windows
        return ponte_windows

    def rodar(self, funcao, texto: str):
        return funcao()

    def pedir(self, modo: str, projeto, edificio, pedido: PedidoIA) -> bool:
        """True: a pessoa concluiu."""
        raise ComandoRecusado("só com o Estructo aberto: a pessoa confirma na tela")


_TEKLA: contextvars.ContextVar = contextvars.ContextVar("tekla", default=None)


@contextlib.contextmanager
def com_tekla(tela):
    marca = _TEKLA.set(tela)
    try:
        yield
    finally:
        _TEKLA.reset(marca)


def _tela():
    return _TEKLA.get() or SemTela()


def _rodar(funcao, texto: str):
    try:
        return _tela().rodar(funcao, texto)
    except (OSError, ValueError, RuntimeError) as erro:
        raise ComandoRecusado(str(erro)) from erro


def _pedir(modo: str, projeto, edificio, **opcoes) -> dict:
    pedido = PedidoIA(cliente="", **opcoes)
    feito = _tela().pedir(modo, projeto, edificio, pedido)
    if pedido.erro:
        raise ComandoRecusado(pedido.erro)
    if not feito:
        raise ComandoRecusado("não foi concluído: a pessoa cancelou no Estructo ou o edifício não aceitou a mudança")
    return {"modelo": nome_do_modelo(pedido.confirmado), "relatorio": [list(q) for q in pedido.relatorio]}


@registrar("tekla_estado", LEITURA,
           "O Tekla Structures aberto neste computador: versão, modelo aberto, quantas peças tem e quantas vieram do Estructo. Não muda nada.")
def tekla_estado(projeto) -> dict:
    estado = _rodar(_tela().ponte.estado, "Procurando o Tekla…")
    return {"aberto": bool(estado.get("ligado")), "versao": str(estado.get("versao") or ""), "modelo": nome_do_modelo(estado),
            "pecas": int(estado.get("pecas") or 0), "pecas_do_estructo": sum((estado.get("elementos") or {}).values())}


@registrar("tekla_comparar", LEITURA,
           "Compara o edifício com o modelo aberto no Tekla e lista o que mudou lá (seções, posições, peças novas e apagadas, conflitos). Não "
           "muda nada; para trazer as mudanças, use `tekla_atualizar`.")
def tekla_comparar(projeto, edificio_id: str = "") -> dict:
    from estructo.tekla.atualizar import planejar
    e, ponte = edificio_do_projeto(projeto, edificio_id), _tela().ponte

    def comparar():
        lido = ponte.ler()
        return lido, planejar(e, lido, ponte.catalogo(), criterios_do_edificio(projeto, e))
    lido, plano = _rodar(comparar, "Comparando com o modelo do Tekla…")
    return {"modelo": nome_do_modelo(lido.get("tekla") or {}), "conflitos": plano.conflitos, "total": len(plano.linhas),
            "linhas": [list(q) for q in plano.linhas[:MAXIMO_DE_LINHAS]]}


@registrar("tekla_importar", PONTE,
           "Importa o modelo aberto no Tekla como obra nova, que fica no lugar da obra aberta. Abre a janela «Importar do Tekla» e só a pessoa "
           "conclui; antes, o Estructo pergunta pelas alterações não salvas. O modelo do Tekla não muda.", desfaz=False)
def tekla_importar(projeto, nome: str = "") -> dict:
    return _pedir("importar", projeto, None, nome=nome)


@registrar("tekla_atualizar", PONTE,
           "Traz para o edifício o que mudou no modelo aberto no Tekla. Abre no Estructo a lista das mudanças, e só a pessoa aplica e escolhe o que "
           "apagar; Ctrl+Z desfaz. O modelo do Tekla não muda.")
def tekla_atualizar(projeto, edificio_id: str = "") -> dict:
    return _pedir("atualizar", projeto, edificio_do_projeto(projeto, edificio_id))


@registrar("tekla_enviar", PONTE,
           "Envia o edifício ao modelo aberto no Tekla, com peças nativas; as já enviadas são atualizadas. Abre a janela «Enviar ao Tekla» com o "
           "pedido marcado, e só a pessoa envia. `substituir_mudadas`: refaz também as peças mudadas ou apagadas no Tekla. `apagar_sobras`: apaga "
           "no Tekla as peças do Estructo que não estão mais no edifício. `armaduras`: leva as armaduras detalhadas. O modelo não é salvo: isso é "
           "da pessoa, no Tekla. Modelos protegidos são recusados.", desfaz=False)
def tekla_enviar(projeto, substituir_mudadas: bool = False, apagar_sobras: bool = False, armaduras: bool = False, edificio_id: str = "") -> dict:
    return _pedir("enviar", projeto, edificio_do_projeto(projeto, edificio_id), substituir=substituir_mudadas, apagar=apagar_sobras,
                  armaduras=armaduras)

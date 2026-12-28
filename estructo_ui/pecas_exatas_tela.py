"""MET.22f: as peças exatas do aço (perfis cortados, chapas, parafusos e chumbadores) e os nomes dos nós nas vistas 3D da janela principal.

Ligar vale para todas as vistas 3D do edifício. A conta é a da montagem das pranchas: sai noutra linha, um
pouco depois da última edição, e até ela chegar o elemento editado aparece como no modelo."""
from __future__ import annotations

import logging

import shiboken6
from PySide6.QtCore import QObject, QTimer, Signal

from estructo import prioridade
from estructo.modelo.pre_moldado import e_metalico

PECAS, NOMES, SOLTAS, MARCA = "pecas", "nomes", "soltas", "marca"
SEM_EFEITO = {"VistaDesenho", "GrupoOrganizador", "VistaFolha", "DocumentoDesenho"}
DEPOIS_DA_EDICAO_MS, OLHAR_MS = 600, 40
_LOG = logging.getLogger(__name__)


def _calcular(edificio, criterios):
    from estructo.aplicacoes import metalica_3d as m3
    from estructo.aplicacoes import metalica_desenho as md
    from estructo.geometria.solidos import solidos_do_edificio
    obra = md.montar(edificio, criterios)
    return obra, m3.montar(obra, solidos_do_edificio(edificio)) if obra is not None else m3.Detalhe3D()


class ControlePecasExatas(QObject):
    modeloMudou = Signal()
    marcasPedidas = Signal(bool)                           # AS.2n: a marca da peça escolhida no 3D
    _linha = None

    def __init__(self, janela) -> None:
        super().__init__(janela)
        self.j = janela
        self.ligadas = {PECAS: False, NOMES: False}
        self.marca = True
        self.soltas = True                                 # AS.2g: não passam pela conta das pranchas
        self.versao = 0                                    # do modelo
        self._prontos: list = []                           # [(edifício, versão, Detalhe3D)]
        self._conta = None                                 # (futuro, edifício, versão)
        self._espera = QTimer(self, singleShot=True, interval=DEPOIS_DA_EDICAO_MS)
        self._espera.timeout.connect(self._comecar)
        self._olhar = QTimer(self, interval=OLHAR_MS)
        self._olhar.timeout.connect(self._colher)
        self._ate_aparecer = QTimer(self, interval=OLHAR_MS)
        self._ate_aparecer.timeout.connect(self._apareceu)

    @property
    def ligado(self) -> bool:
        return any(self.ligadas.values())

    def vistas(self) -> list:
        return [v for v in self.j._vistas_3d_do_mapa() if shiboken6.isValid(v)]  # noqa: SLF001

    def alternar(self, chave: str, ligar: bool) -> None:
        if chave == SOLTAS:
            self.soltas = bool(ligar)
            self.atualizar()
            return
        if chave == MARCA:
            self.marca = bool(ligar)
            self.atualizar()
            self.marcasPedidas.emit(self.marca)
            return
        self.ligadas[chave] = bool(ligar)
        self.atualizar()
        if self.ligado:
            self._comecar()

    def diferenca(self, diferenca) -> None:
        mudados = {x.tipo for x in (*diferenca.criados, *diferenca.apagados, *diferenca.alterados)}
        if not mudados <= SEM_EFEITO:
            self.modelo_mudou()

    def modelo_mudou(self) -> None:
        if not shiboken6.isValid(self):                    # a janela já fechou
            return
        self.versao += 1
        self.modeloMudou.emit()
        if self.ligado:
            self._espera.start()

    def atualizar(self) -> None:
        """Leva a escolha e o que já está pronto às vistas abertas; o que falta entra na fila."""
        for v in self.vistas():
            self._ligar_botao(v)
            for chave, acao in v.acoes_exatas.items():
                acao.setChecked({**self.ligadas, SOLTAS: self.soltas, MARCA: self.marca}[chave])
            self._soltas_na_vista(v)
            self._na_vista(v)
        if self.ligado and self._falta() is not None and self._conta is None and not self._espera.isActive():
            self._espera.start()

    def _soltas_na_vista(self, v) -> None:
        from estructo.aplicacoes.metalica_soltas import tem_soltas
        v.acoes_exatas[SOLTAS].setVisible(tem_soltas(v.cena.edificio))
        if v.cena.mostrar_soltas != self.soltas:
            v.cena.ligar_soltas(self.soltas)
            v.desenhar()

    def _edificios(self) -> list:
        """Os de aço, das vistas abertas."""
        saida = []
        for v in self.vistas():
            e = v.cena.edificio
            if e is not None and e_metalico(e) and not any(e is x for x in saida):
                saida.append(e)
        return saida

    def _pronto_do(self, edificio):
        return next((p for p in self._prontos if p[0] is edificio), None)

    def _falta(self):
        """O primeiro edifício sem o detalhe do estado atual do modelo."""
        return next((e for e in self._edificios() if (p := self._pronto_do(e)) is None or p[1] != self.versao), None)

    def _ligar_botao(self, v) -> None:
        if not getattr(v, "_exatas_conectadas", False):
            v._exatas_conectadas = True
            v.menu_pecas_exatas()
            v.pecasExatasPedidas.connect(self.alternar)
            v.modeloRecarregado.connect(lambda v=v: self._recarregada(v))
        mostrar = v.cena.edificio is not None and e_metalico(v.cena.edificio)
        if getattr(v, "_exatas_a_vista", None) != mostrar:
            v._exatas_a_vista = mostrar
            v.mostrar_botao_das_exatas(mostrar)

    def _recarregada(self, v) -> None:
        """A cena montada de novo volta ao modelo como é; o detalhe em dia entra outra vez."""
        if shiboken6.isValid(v):
            self._ligar_botao(v)
            self._soltas_na_vista(v)
            if self.ligado and v.cena.detalhe_em_falta and (p := self._pronto_do(v.cena.edificio)) is not None and p[1] == self.versao:
                self._na_vista(v)
            elif self.ligado:
                self.atualizar()

    def _na_vista(self, v) -> None:
        if not self.ligado:
            if v.cena.detalhe is not None or v.nomes_dos_nos_ligados:
                v.definir_pecas_exatas(None)
            return
        pronto = self._pronto_do(v.cena.edificio)
        if pronto is None or v.cena.carga_pendente():
            return
        if pronto[1] != self.versao and self.ligadas[PECAS]:       # o detalhe de antes da edição não volta por cima dela
            return
        d = pronto[2]
        v.definir_pecas_exatas(d if self.ligadas[PECAS] else None, d.rotulos, self.ligadas[NOMES])

    # --- a conta, noutra linha (a do recorte do 3D continua livre para as edições) ------------------------------------
    @classmethod
    def _executor(cls):
        if cls._linha is None:
            from concurrent.futures import ThreadPoolExecutor
            cls._linha = ThreadPoolExecutor(max_workers=1, thread_name_prefix="pecas-exatas", initializer=prioridade.baixa_prioridade)
        return cls._linha

    def _comecar(self) -> None:
        if not self.ligado or self._conta is not None or (e := self._falta()) is None:
            return
        self.j.statusBar().showMessage("Montando as chapas e os parafusos do 3D…", 4000)
        prioridade.pedir_a_vez(id(self))
        self._ate_aparecer.start()
        self._conta = (self._executor().submit(_calcular, e, getattr(self.j.projeto, "criterios", ())), e, self.versao)
        if any(v.na_tela for v in self.vistas()):
            self._olhar.start()
        else:
            self._colher(esperar=True)

    def _apareceu(self) -> None:
        """Com a conta colhida e as malhas dela na tela, o preparo das folhas continua."""
        if self._conta is None and not (self.ligado and self._espera.isActive()) and not any(v.na_tela and v.renderer.malhas_pendentes() for v in self.vistas()):
            self._ate_aparecer.stop()
            prioridade.largar_a_vez(id(self))

    def _colher(self, esperar: bool = False) -> None:
        if self._conta is None:
            self._olhar.stop()
            return
        futuro, e, versao = self._conta
        if not esperar and not futuro.done():
            return
        self._olhar.stop()
        self._conta = None
        try:
            obra, detalhe = futuro.result()
        except Exception:                                  # noqa: BLE001 (o modelo pode ter mudado no meio da leitura)
            if versao == self.versao:
                _LOG.exception("peças exatas do 3D")
                self.j.statusBar().showMessage("Não foi possível montar as chapas e os parafusos no 3D", 8000)
                self.ligadas = dict.fromkeys(self.ligadas, False)
                self.atualizar()
            else:
                self._espera.start()
            return
        if versao != self.versao:                          # editado durante a conta: a que vale é a próxima
            self._espera.start()
            return
        abertos = self._edificios()
        self._prontos = [p for p in self._prontos if p[0] is not e and any(p[0] is x for x in abertos)] + [(e, versao, detalhe)]
        self.j.vistas_desenho.obra_pronta(e, obra)
        self.atualizar()
        if self._falta() is not None:                      # outro edifício aberto noutra vista
            self._espera.stop()
            self._comecar()

"""MET.22f: as peças exatas do aço (perfis cortados, chapas, parafusos e chumbadores) e os nomes dos nós nas vistas 3D da janela principal.

Ligar vale para todas as vistas 3D do edifício. A conta é a da montagem das pranchas (~2 s numa obra de 440 ligações): sai noutra linha, um
pouco depois da última edição, e até ela chegar o elemento editado aparece como no modelo."""
from __future__ import annotations

import logging

import shiboken6
from PySide6.QtCore import QObject, QTimer

from estructo.modelo.pre_moldado import e_metalico

PECAS, NOMES = "pecas", "nomes"
SEM_EFEITO = {"VistaDesenho", "GrupoOrganizador", "VistaFolha", "DocumentoDesenho"}
DEPOIS_DA_EDICAO_MS, OLHAR_MS = 600, 40
_LOG = logging.getLogger(__name__)


def _calcular(edificio, criterios, prismas):
    from estructo.aplicacoes import metalica_3d as m3
    from estructo.aplicacoes import metalica_desenho as md
    obra = md.montar(edificio, criterios)
    return obra, m3.montar(obra, prismas) if obra is not None else m3.Detalhe3D()


class ControlePecasExatas(QObject):
    def __init__(self, janela) -> None:
        super().__init__(janela)
        self.j = janela
        self.ligadas = {PECAS: False, NOMES: False}
        self.versao = 0                                    # do modelo
        self._pronto = None                                # (edifício, versão, Detalhe3D)
        self._conta = None                                 # (futuro, edifício, versão)
        self._espera = QTimer(self, singleShot=True, interval=DEPOIS_DA_EDICAO_MS)
        self._espera.timeout.connect(self._comecar)
        self._olhar = QTimer(self, interval=OLHAR_MS)
        self._olhar.timeout.connect(self._colher)

    @property
    def ligado(self) -> bool:
        return any(self.ligadas.values())

    def vistas(self) -> list:
        return [v for v in self.j._vistas_3d_do_mapa() if shiboken6.isValid(v)]  # noqa: SLF001

    def alternar(self, chave: str, ligar: bool) -> None:
        self.ligadas[chave] = bool(ligar)
        self.atualizar()
        if self.ligado and self._falta():
            self._comecar()

    def diferenca(self, diferenca) -> None:
        mudados = {x.tipo for x in (*diferenca.criados, *diferenca.apagados, *diferenca.alterados)}
        if not mudados <= SEM_EFEITO:
            self.modelo_mudou()

    def modelo_mudou(self) -> None:
        self.versao += 1
        if self.ligado:
            self._espera.start()

    def atualizar(self) -> None:
        """Leva a escolha e o que já está pronto às vistas abertas; o que falta entra na fila."""
        for v in self.vistas():
            self._ligar_botao(v)
            for chave, acao in v.acoes_exatas.items():
                acao.setChecked(self.ligadas[chave])
            self._na_vista(v)
        if self.ligado and self._falta() and self._conta is None and not self._espera.isActive():
            self._espera.start()

    def _edificio(self):
        e = next((v.cena.edificio for v in self.vistas() if v.cena.edificio is not None), None)
        return e if e is not None and e_metalico(e) else None

    def _falta(self) -> bool:
        e = self._edificio()
        return e is not None and (self._pronto is None or self._pronto[0] is not e or self._pronto[1] != self.versao)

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
            if self.ligado and v.cena.detalhe_em_falta and not self._falta():
                self._na_vista(v)
            elif self.ligado:
                self.atualizar()

    def _na_vista(self, v) -> None:
        if not self.ligado:
            if v.cena.detalhe is not None or v.nomes_dos_nos_ligados:
                v.definir_pecas_exatas(None)
            return
        if self._pronto is None or v.cena.edificio is not self._pronto[0] or v.cena.carga_pendente():
            return
        if self._falta() and self.ligadas[PECAS]:          # o detalhe de antes da edição não volta por cima dela
            return
        d = self._pronto[2]
        v.definir_pecas_exatas(d if self.ligadas[PECAS] else None, d.rotulos, self.ligadas[NOMES])

    # --- a conta, noutra linha ----------------------------------------------------------------------------------------
    def _comecar(self) -> None:
        if not self.ligado or not self._falta() or self._conta is not None:
            return
        e = self._edificio()
        v = next(v for v in self.vistas() if v.cena.edificio is e)
        if v.cena.carga_pendente():                        # o 3D ainda está sendo montado
            self._espera.start()
            return
        from estructo.cena3d import Cena3D
        prismas = {i: list(ps) for i, ps in v.cena.por_elemento.items()}
        self.j.statusBar().showMessage("Montando as chapas e os parafusos do 3D…", 4000)
        self._conta = (Cena3D._executor().submit(_calcular, e, getattr(self.j.projeto, "criterios", ()), prismas), e, self.versao)  # noqa: SLF001
        if v.na_tela:
            self._olhar.start()
        else:
            self._colher(esperar=True)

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
                self._pronto = (e, versao, self._pronto[2]) if self._pronto is not None and self._pronto[0] is e else None
                self.ligadas = dict.fromkeys(self.ligadas, False)
                self.atualizar()
            else:
                self._espera.start()
            return
        if versao != self.versao:                          # editado durante a conta: a que vale é a próxima
            self._espera.start()
            return
        self._pronto = (e, versao, detalhe)
        self.j.vistas_desenho.obra_pronta(e, obra)
        self.atualizar()

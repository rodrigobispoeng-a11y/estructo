"""EM.9 (13/12/2026, Eng. Rodrigo: «abrir uma planta no editor leva alguns segundos. É possível [...] deixar quase
instantâneo?»): os desenhos das folhas preparados numa linha de fundo, logo depois de abrir o projeto ou de mudar um
documento, para a folha abrir só copiando o desenho pronto.

O que custava ao abrir uma folha (OBRA-7, 14 pavimentos, 90 folhas) era converter o DXF de cada desenho para a tela:
ler o texto do DXF guardado e passar cada entidade pelo ezdxf (95 % do tempo), mais montar os documentos ainda não
montados (M10) e o carimbo do template do escritório. A linha de fundo faz exatamente essa conta (o mesmo
`desenho_vista.molde_do_documento` que a aba faria) e guarda o resultado pela mesma chave: a folha aberta depois acha o
molde pronto e só copia os itens. Nada muda no desenho, no DXF nem no PDF; se a folha for aberta antes de a linha
chegar nela, a aba desenha como antes.

Regras da linha (as do M11, `estructo.prioridade`): marcada de baixa prioridade, cede a vez à tela entre um documento
e outro e entre as entidades de cada desenho; não lê nem grava arquivo; não usa nada do Qt que exija a linha da tela
(só itens fora de cena, caminhos, canetas e pincéis; imagem, como a da perspectiva, fica para a aba). Um documento
que muda enquanto é preparado não é guardado (a chave é conferida antes e depois). Erro num documento só pula ele.
"""
from __future__ import annotations

import os
import threading

LIGADO = os.environ.get("ESTRUCTO_PREPARO_FOLHAS", "1") != "0"


class PreparoDasFolhas:
    """Uma linha de cada vez; um pedido no meio da conta faz a linha passar de novo pelo projeto no fim."""

    def __init__(self) -> None:
        self._linha: threading.Thread | None = None
        self._projeto = None
        self._de_novo = False
        self._parar = False
        self._trava = threading.Lock()
        self.preparados = 0           # moldes guardados pela última passada (medida e testes)
        if LIGADO:
            from estructo_ui.folha import desenho_vista as dv
            dv._AO_LEVAR_PRONTO = refazer_pronto

    def pedir(self, projeto) -> None:
        """Prepara (ou volta a preparar) as folhas do `projeto`. Trocar de projeto interrompe a passada em curso; None
        só interrompe."""
        if not LIGADO:
            return
        with self._trava:
            self._projeto = projeto
            if projeto is None:
                return
            self._parar = False
            if self._linha is not None:          # a linha em curso passa de novo no fim (ou larga o projeto velho)
                self._de_novo = True
                return
            self._de_novo = False
            self._linha = threading.Thread(target=self._rodar, name="preparo-folhas", daemon=True)
            self._linha.start()

    def parar(self, esperar_s: float = 2.0) -> None:
        with self._trava:
            self._parar, self._projeto = True, None
            linha = self._linha
        if linha is not None and linha is not threading.current_thread():
            linha.join(esperar_s)

    def ocupado(self) -> bool:
        return self._linha is not None

    def esperar(self, limite_s: float = 120.0) -> None:
        """Para medidas e testes: espera as passadas pedidas terminarem."""
        linha = self._linha
        if linha is not None and linha is not threading.current_thread():
            linha.join(limite_s)

    # --- a linha ----------------------------------------------------------------------------------------------------
    def _rodar(self) -> None:
        from estructo.prioridade import baixa_prioridade
        baixa_prioridade()
        while True:
            projeto = self._projeto
            if projeto is not None and not self._parar:
                try:
                    self.preparados = preparar_projeto(projeto,
                                                       lambda: self._parar or self._projeto is not projeto)
                except Exception:  # noqa: BLE001 (a linha de fundo nunca derruba o programa: a aba desenha como antes)
                    pass
            with self._trava:
                if not self._de_novo or self._parar:
                    self._linha = None
                    return
                self._de_novo = False


# --- GD.16: a cópia pronta de volta ---------------------------------------------------------------------------------
CALMA_PRONTO_S = 1.0            # a tela parada há esse tempo antes de cada cópia: a aba que levou a de antes termina
                                # de abrir e pintar (a pintura do Qt solta o interpretador e pede de volta a cada item
                                # pintado em Python: uma linha de fundo fazendo conta nessa hora atrasa a pintura)
_FILA_PRONTOS: list = []
_TRAVA_PRONTOS = threading.Lock()
_linha_prontos: threading.Thread | None = None


def refazer_pronto(molde) -> None:
    """Uma aba levou a cópia pronta do `molde` (`desenho_vista.Molde.grupo`): outra é feita numa linha de fundo, para
    a próxima aba que abrir o mesmo desenho (a mesma folha de novo ou outra com o mesmo documento)."""
    global _linha_prontos
    with _TRAVA_PRONTOS:
        if not any(m is molde for m in _FILA_PRONTOS):
            _FILA_PRONTOS.append(molde)
        if _linha_prontos is None:
            _linha_prontos = threading.Thread(target=_rodar_prontos, name="preparo-copias", daemon=True)
            _linha_prontos.start()


def esperar_prontos(limite_s: float = 30.0) -> None:
    """Para medidas e testes."""
    linha = _linha_prontos
    if linha is not None and linha is not threading.current_thread():
        linha.join(limite_s)


def _rodar_prontos() -> None:
    import time

    from estructo.prioridade import baixa_prioridade, ceder
    from estructo_ui.folha import desenho_vista as dv
    global _linha_prontos
    baixa_prioridade()
    while True:
        _esperar_calma(time)
        with _TRAVA_PRONTOS:
            if not _FILA_PRONTOS:
                _linha_prontos = None
                return
            molde = _FILA_PRONTOS.pop(0)
        try:
            if dv.guardado(molde):          # o que saiu da memória não ganha cópia
                while molde.aprontar(ceder):
                    _esperar_calma(time)
        except Exception:  # noqa: BLE001 (sem a cópia pronta, a aba copia como antes)
            pass


def _esperar_calma(time, limite_s: float = 60.0) -> None:
    from estructo.prioridade import tela_ocupada
    inicio = calma = time.perf_counter()
    while True:
        time.sleep(0.05)
        agora = time.perf_counter()
        if tela_ocupada(agora):
            calma = agora
        elif agora - calma >= CALMA_PRONTO_S or agora - inicio > limite_s:
            return


def preparar_projeto(projeto, interromper=lambda: False) -> int:
    """Prepara o carimbo, a tarja, os documentos e os desenhos das folhas do projeto; devolve quantos desenhos novos
    foram guardados. Roda em qualquer linha (na de fundo, cedendo a vez à tela)."""
    from estructo.prioridade import ceder, esperar_a_conta_pedida
    from estructo_ui.folha import desenho_vista as dv
    criterios = getattr(projeto, "criterios_pranchas", None)
    feitos = 0
    if not any(getattr(e, "folhas", None) for e in getattr(projeto, "edificios", ())):
        return 0
    _preparar_fixos(criterios)
    for edificio in list(getattr(projeto, "edificios", ())):
        _montar_documentos(edificio, interromper)
        for folha in list(getattr(edificio, "folhas", ()) or ()):
            for doc, estilo in _documentos_da_folha(edificio, folha):
                if interromper() or not dv.cabe_mais():
                    return feitos
                esperar_a_conta_pedida(interromper)
                ceder()
                try:
                    feitos += _preparar_documento(doc, criterios, edificio, estilo)
                except Exception:  # noqa: BLE001 (o documento com problema fica para a aba, que avisa como antes)
                    continue
    return feitos


def _preparar_fixos(criterios) -> None:
    """O carimbo do template e a tarja, se a folha os usa (guardados em `desenho_vista._MOLDES_FIXOS`)."""
    from estructo.desenho import tarja_liberacao as tl
    from estructo.desenho import template_escritorio as te
    from estructo_ui.folha import desenho_vista as dv
    try:
        if te.disponivel(criterios):
            dv.grupo_do_carimbo(so_molde=True)
        if tl.arquivo() is not None:
            dv.grupo_da_tarja(so_molde=True)
    except Exception:  # noqa: BLE001 (sem o template ou a tarja, a aba segue como antes)
        pass


def _montar_documentos(edificio, interromper) -> None:
    """Os documentos ainda não montados (M10): a folha monta todos ao abrir (`vistas_impressas` e o carimbo percorrem
    a lista inteira). Um por vez, cedendo a vez à tela; o que não monta (corrompido) fica para a aba avisar."""
    from estructo.modelo.documentos_sob_demanda import ListaDocumentos
    from estructo.prioridade import ceder, esperar_a_conta_pedida
    docs = getattr(edificio, "documentos", None)
    if not isinstance(docs, ListaDocumentos):
        return
    for k in range(len(docs)):
        if interromper():
            return
        esperar_a_conta_pedida(interromper)
        ceder()
        try:
            docs[k]
        except Exception:  # noqa: BLE001
            continue


def _documentos_da_folha(edificio, folha) -> list:
    """(documento, estilo) de cada vista da folha; o estilo (escala, cinzas) é o da aba (`VistaFolha._cinzas`): a tela
    da folha com cores, penas e padrões do PDF (13/12/2026), na mesma chave do molde."""
    from estructo.desenho import folha as fl
    from estructo.desenho.emitir import CONTEUDOS_DE_PLANTA
    cinzas = getattr(folha, "conteudo", None) in CONTEUDOS_DE_PLANTA + ("Cortes",)
    vistas = fl.vistas_da_folha(edificio, folha.id)
    por_id = {}
    for d in list(edificio.documentos):
        por_id.setdefault(d.id, d)
    return [(por_id[v.documento_id], (float(v.escala), bool(cinzas))) for v in vistas if v.documento_id in por_id]


def _preparar_documento(doc, criterios, edificio, estilo=None) -> int:
    """1 se o molde do documento foi feito e guardado agora; 0 se já havia, se é perspectiva (a imagem só na tela)
    ou se o documento mudou durante a conta."""
    from estructo.desenho import folha as fl
    from estructo.desenho import perspectivas_folha as pf
    from estructo_ui.folha import desenho_vista as dv
    if pf.e_perspectiva(fl.na_folha(doc, criterios)):
        # GD.13 (14/12/2026): a imagem só se desenha na tela, mas o DXF da vista (o render já guardado e o resto, sem
        # Qt) fica pronto aqui; a tela faz só o molde (`TelaInicialMixin._caixas_em_fatias`)
        dv.dxf_da_vista(doc, criterios, edificio)
        return 0
    return 1 if dv.preparar_molde(doc, criterios, edificio, estilo=estilo) else 0

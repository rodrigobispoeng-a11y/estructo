"""Acrescentar o enrijecedor sem sair do 3D (MET.36b, pedido do Eng. Rodrigo de 26/12/2026): com a macro «Enrijecedores», ele aparece sob o cursor e o
clique o põe ali; «Enrijecedor aqui», no botão direito, cria direto. A «Abertura na alma» (MET.42d) entra do mesmo jeito. Onde prende é de `aplicacoes.enrijecer_no_ponto`.

O clique com Ctrl e a janela de seleção continuam a escolher vários perfis, cada um com o enrijecedor no meio ou na posição digitada no painel.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QTimer

from estructo.aplicacoes import enrijecer_no_ponto as en
from estructo.aplicacoes import estrutura_3d as e3
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.unidades import formatar_numero

PRENDE_PX = 9.0
PASSOS = (0.01, 0.05, 0.10, 0.50)             # m: o primeiro que na tela tem 2 px
PRENDE = "Prende nas mesas e na alma das peças que chegam e no meio do vão. Esc sai."
PEDE = {lgm.ENRIJECEDORES: f"Enrijecedores: clique no perfil, no ponto em que ele vai. {PRENDE}",
        lgm.ABERTURA: f"{lgm.ABERTURA}: clique no perfil, no centro dela, ou numa que já existe para mudar. {PRENDE}"}


class ModoEnrijecer:
    """A parte da janela da vista de trabalho que põe o enrijecedor no ponto."""

    def _montar_enrijecer(self) -> None:
        self.lugar: en.Lugar | None = None                    # o do clique
        self._retas: dict[str, list] = {}                     # peça → onde ela corre e onde o cursor prende
        self._sob = None
        self._vez_do_fantasma = QTimer(self)
        self._vez_do_fantasma.setSingleShot(True)
        self._vez_do_fantasma.timeout.connect(self._mostrar_fantasma)
        self.quadro_3d.passou.connect(self._passou)

    @property
    def _no_ponto(self) -> bool:
        return self.em_3d and self.tipo_da_ligacao in (lgm.ENRIJECEDORES, lgm.ABERTURA) and self.copia is None and not self.ligando

    def _valores_a_guardar(self) -> dict:
        """Os do usuário, sem a posição que veio do clique e sem as pernas próprias: o próximo enrijecedor vai noutro ponto, e aquelas são de soldas desta."""
        valores = self._valores_proprios()
        if valores.get(lgm.PROPRIAS):
            valores = {**valores, lgm.PROPRIAS: ""}
        return {**valores, "posicao": None} if self.lugar is not None else valores

    def _levar_posicao(self, posicao: float | None) -> None:
        """A do clique, no painel e nos valores do usuário: o detalhe da biblioteca se põe por cima deles e não a troca."""
        onde = {"posicao": posicao, **({"de": lgm.NO_INICIO} if self.tipo_da_ligacao == lgm.ABERTURA else {})}
        self.painel_ligacao.levar({**self.painel_ligacao.valores(), **onde})
        self._base = {**self._base, **onde}

    # --- onde ---------------------------------------------------------------------------------------------------------
    def _lugar_em(self, ident: str, q) -> en.Lugar | None:
        if ident not in self._retas:
            try:
                self._retas[ident] = en.retas(self.edificio, ident)
            except lgm.LigacaoInvalida:                       # o perfil dobrado, por exemplo
                self._retas[ident] = []
        camera = self.quadro_3d.camera

        def na_reta(inicio, eixo, comprimento):
            s = camera.na_reta(q, inicio, eixo)
            if s is None:
                return None
            s = min(max(s, 0.0), comprimento)
            return s, math.dist(camera.na_tela(tuple(a + s * e for a, e in zip(inicio, eixo))), q)
        passo = next((p for p in PASSOS if p * camera.escala >= 2.0), PASSOS[-1])
        return en.lugar(self._retas[ident], na_reta, passo, PRENDE_PX / camera.escala)

    # --- o fantasma ---------------------------------------------------------------------------------------------------
    def _passou(self, q) -> None:
        self._sob = q
        if q is None or not self._no_ponto:
            self._vez_do_fantasma.stop()
            if self.quadro_3d.editor.fantasma is not None:
                self.quadro_3d.editor.fantasma = None
                self.quadro_3d.update()
        elif not self._vez_do_fantasma.isActive():
            self._vez_do_fantasma.start(0)

    def _mostrar_fantasma(self) -> None:
        if self._sob is None or not self._no_ponto:
            return
        quadro, fantasma = self.quadro_3d, None
        peca = e3.peca_na_tela(quadro.conteudo, quadro.camera, self._sob, detalhes=quadro._com_corpo)  # noqa: SLF001
        lugar = self._lugar_em(peca.id, self._sob) if peca is not None and self._que_ligam({peca.id}) else None
        achada = self._abertura_em(peca.id, self._sob) if lugar is not None else None
        if achada is not None:
            fantasma = achada[1], lugar.ponto, f"{achada[0].nome}: clique para mudar"
        elif lugar is not None:
            linhas, texto = [], _texto(lugar)
            try:
                x = en.no_ponto(self.edificio, self.tipo_da_ligacao, peca.id, lugar.posicao, self.painel_ligacao.valores())
                feito = en.gerar(self.edificio, x)
                linhas = [(c.ponto(*a, z), c.ponto(*b, z)) for c in feito.chapas.values() for z in c.faixa for a, b in zip(c.contorno, [*c.contorno[1:], c.contorno[0]])]
                linhas += feito.linhas
            except lgm.LigacaoInvalida as erro:
                texto = f"{texto}. Não cabe: {erro}"
            fantasma = linhas, lugar.ponto, texto
        quadro.editor.fantasma = fantasma
        quadro.update()

    # --- o clique -----------------------------------------------------------------------------------------------------
    def _ponta_do_clique(self, ident: str) -> None:
        """MET.38f: a tampa vai na ponta do perfil mais perto do clique no 3D."""
        q = self.quadro.ultimo_clique
        if self.tipo_da_ligacao != lgm.TAMPA or not self.em_3d or q is None or not self.painel_ligacao.valido():
            return
        valores = self.painel_ligacao.valores()
        if valores["ponta"] == lgm.NAS_DUAS_PONTAS:
            return
        try:
            retas = en.retas(self.edificio, ident)
        except lgm.LigacaoInvalida:
            return
        longe = lambda p: math.dist(self.quadro_3d.camera.na_tela(p), q.toTuple())  # noqa: E731
        pontas = [(longe(tuple(a + s * e for a, e in zip(r.inicio, r.eixo))), qual) for r in retas for s, qual in ((0.0, lgm.NO_INICIO), (r.comprimento, lgm.NO_FIM))]
        if pontas:
            self.painel_ligacao.levar({**valores, "ponta": min(pontas)[1]})

    def _por_no_ponto(self, ident: str) -> bool:
        """O clique num perfil escolhe só ele, com o enrijecedor ali. False quando o clique é do jeito de antes."""
        self._ponta_do_clique(ident)
        q = self.quadro.ultimo_clique
        if not self._no_ponto or q is None or not self._que_ligam({ident}) or not self.painel_ligacao.valido():
            return False
        if (achada := self._abertura_em(ident, q.toTuple())) is not None:
            self.quadro.editor.fantasma, self.lugar = None, None
            self.usar("selecionar")
            self._mostrar_ligacao(achada[0])
            self.avisar(f"{achada[0].nome}: esta abertura já existe. Mude os valores ou apague.")
            return True
        self.lugar = self._lugar_em(ident, q.toTuple())
        if self.lugar is None:
            return False
        self.quadro.editor.fantasma = None
        self.definir_selecao({ident})
        self._levar_posicao(self.lugar.posicao)
        self.quadro.ordem = []
        self._por_na_ordem()
        self._atualizar_ligacao()
        return True

    def _abertura_em(self, ident: str, q):
        """MET.42d: a ligação da abertura que está, na tela, embaixo do ponto `q`, e o contorno dela; None fora de todas."""
        if self.tipo_da_ligacao != lgm.ABERTURA:
            return None
        from shapely.geometry import MultiPoint, Point
        for x in self.edificio.ligacoes_metalicas:
            if x.tipo != lgm.ABERTURA or ident not in x.pecas or not x.vazios:
                continue
            try:
                linhas = en.gerar(self.edificio, x).linhas
            except lgm.LigacaoInvalida:
                continue
            voltas = []                                       # uma por face da alma e por abertura
            for a, b in linhas:
                if not voltas or a != voltas[-1][-1]:
                    voltas.append([a])
                voltas[-1].append(b)
            if any(MultiPoint([self.quadro_3d.camera.na_tela(p) for p in volta]).convex_hull.covers(Point(q)) for volta in voltas):
                return x, linhas
        return None

    def pode_enrijecer(self, ident: str) -> bool:
        """Se o botão direito foi num perfil do 3D que recebe enrijecedor."""
        q = self.quadro_3d.ultimo_menu
        return self.em_3d and q is not None and bool(self._que_ligam({ident})) and self._lugar_em(ident, q) is not None

    def enrijecer_aqui(self, ident: str) -> bool:
        """«Enrijecedor aqui», do botão direito: cria com os últimos valores usados e deixa as alças à mostra."""
        lugar = self._lugar_em(ident, self.quadro_3d.ultimo_menu)
        if lugar is None:
            return False
        try:
            dif = lgm.lancar(self.edificio, [en.enrijecedor(self.edificio, ident, lugar.posicao, self.painel_ligacao.guardados.get(lgm.ENRIJECEDORES))])
        except (lgm.LigacaoInvalida, cm.ComandoRecusado) as erro:
            self.avisar(f"Não feito: {erro}.")
            return False
        if not self.executor(dif):
            self.avisar(self.recusa() or "Não feito: o modelo recusou.")
            return False
        self.usar("selecionar")
        self.recarregar()
        novo = next(e.id for e in dif.criados if e.tipo == "LigacaoMetalica")
        x = next(x for x in self.edificio.ligacoes_metalicas if x.id == novo)
        self._mostrar_ligacao(x, escolher=True)
        self.avisar(f"{x.nome} criada {_texto(lugar)}.")
        return True


def _texto(lugar: en.Lugar) -> str:
    """«a 1.500 mm do começo e 4.500 mm do fim, no meio»."""
    a, b = (formatar_numero(v, 0) for v in (lugar.posicao, lugar.comprimento - lugar.posicao))
    return f"a {a} mm do começo e {b} mm do fim" + (f", {lugar.onde}" if lugar.onde else "")

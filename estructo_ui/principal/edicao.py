"""Mover, copiar e colar na planta (J.2d, PLA-16, PLA-41).

Métodos da `JanelaPrincipal` (item 10 da revisão de otimização, 24/11/2026), copiados sem mudança de
`janela_principal.py`; a janela herda deste mixin, e `self` é sempre a `JanelaPrincipal`.
"""
from __future__ import annotations

import math
from PySide6.QtWidgets import QInputDialog
from PySide6.QtWidgets import QLineEdit
from estructo.modelo.comandos import ComandoRecusado
from estructo_ui import volumetria as vol_ui
from estructo_ui.principal.comum import ANOTACOES_DESENHO, AVISO_LAJE_PRESA, ALTURA_REVISAO_MM, PREFIXO_DESENHO


class EdicaoPlantaMixin:
    # --- mover, copiar e colar (J.2d, PLA-16, PLA-41) ---------------------------------------------
    def _planta_de_trabalho(self):
        plantas = self._plantas()
        atual = self.abas_centrais.currentWidget()
        return next((p for p in plantas if atual is not None and atual.isAncestorOf(p)), plantas[0] if plantas else None)

    def alternar_ortogonal(self) -> bool:
        """Shift+F10 (e F8/F10 na vista): liga ou desliga o Ortogonal da planta de trabalho; vale no meio de um comando."""
        planta = self._planta_de_trabalho()
        if planta is None:
            return False
        planta.alternar_ortogonal()
        return True

    def medir_distancia(self) -> bool:
        """Ferramentas > Medir distância (pedido de 10/11/2026 05h01): liga o Medir da planta de trabalho (dois pontos,
        com os snaps); sem planta aberta, a medição de distância da vista 3D."""
        planta = self._planta_de_trabalho()
        if planta is not None:
            planta.botao_medir.setChecked(True)
            self.statusBar().showMessage("Medir: clique os dois pontos na planta (Esc cancela)", 6000)
            return True
        vista = next(iter(self._vistas_3d()), None)
        if vista is not None:
            vista.modos_medicao["Distância"].setChecked(True)
            self.statusBar().showMessage("Medir: clique os dois pontos no 3D (Esc conclui)", 6000)
            return True
        self.statusBar().showMessage("Abra um edifício para medir", 4000)
        return False

    def aceitar_elemento_sob_o_cursor(self):
        """J.15l2 (referência TQS V22, "Brilho de seleção", 11/11/2026 02h22): comando de edição pelo acelerador sem
        nada escolhido aceita na hora o elemento que brilha sob o cursor (o mesmo que o clique escolheria) e segue.
        Devolve a planta de trabalho."""
        planta = self._planta_de_trabalho()
        if (planta is not None and planta.comando is None and not planta.selecao and planta.brilho_id
                and planta.brilho.isVisible()):
            self._selecionar_do_3d(frozenset({planta.brilho_id}))
        return planta

    def mover_selecao(self) -> bool:
        """F4 (ou M+Enter): Mover a seleção por ponto base e destino. No lançamento do pilar, o F4 gira 90°."""
        if any(p.lancamento is not None for p in self._plantas()):
            self._tecla_lancamento("F4")
            return False
        planta = self.aceitar_elemento_sob_o_cursor()
        if planta is None or not planta.iniciar_mover():
            self.statusBar().showMessage("Selecione na planta o que mover", 4000)
            return False
        self.mostrar_dica("editar.mover", "O elemento acompanha o mouse: clique a posição final (ou digite x;y e "
                          "Enter: o deslocamento a partir do ponto de referência). F + Enter: o elemento volta ao "
                          "lugar e você clica o ponto inicial e o final, e ele anda na direção e pela distância da "
                          "reta entre os dois. Esc cancela.")
        return True

    def estender_selecao(self) -> bool:
        """F12 ou S+Enter (stretch, pedido de 10/11/2026): com a seleção da caixa da direita para a esquerda, ponto
        base e destino; os pilares cruzados andam inteiros, vigas, lajes e desenhos esticam pelos vértices na caixa."""
        planta = self._planta_de_trabalho()
        if planta is None or not planta.iniciar_estender():
            self.statusBar().showMessage("Estender: selecione com a caixa da direita para a esquerda (cruzando) e "
                                         "tecle F12 de novo", 6000)
            return False
        self._ultimo_comando = "editar.estender"
        self.statusBar().showMessage("Estender: clique o ponto base e o destino (x;y digitado vale; Esc cancela)", 6000)
        return True

    def nascer_morrer(self, janela_pronta=None) -> bool:
        """Nasce / morre (pedido de 10/11/2026): a janela com o esquema dos pavimentos para escolher graficamente a
        planta em que os pilares escolhidos nascem e morrem; um Ctrl+Z desfaz todos. `janela_pronta(janela)` é o
        gancho dos testes (em vez do exec)."""
        from estructo.modelo import comandos as cm
        from estructo_ui.janelas.nasce_morre import JanelaNasceMorre
        e = self._edificio_de_trabalho()
        pilares = [p for p in (e.pilares if e else ()) if p.id in set(self._ids_do_modelo())]
        if not pilares:
            self.statusBar().showMessage("Nasce / morre: escolha um ou mais pilares na planta", 5000)
            return False
        diferentes = len({(p.nasce_pavimento_id, p.morre_pavimento_id) for p in pilares}) > 1
        janela = JanelaNasceMorre(e, [p.nome for p in pilares], pilares[0].nasce_pavimento_id,
                                  pilares[0].morre_pavimento_id, self, diferentes=diferentes)
        if not (janela_pronta(janela) if janela_pronta else janela.exec()):
            return False
        nasce, morre = janela.escolha()
        alterados = []
        for p in pilares:
            if (p.nasce_pavimento_id, p.morre_pavimento_id) != (nasce, morre):
                alterados += cm.alterar(e, p.id, nasce_pavimento_id=nasce, morre_pavimento_id=morre).alterados
        if not alterados:
            return False
        nomes = ", ".join(p.nome for p in pilares)
        return self._executar_dominio(cm.Diferenca(f"Nasce / morre de {nomes}", e.id, alterados=tuple(alterados)))

    def _estender(self, planta, a, b, caixa) -> bool:
        from estructo.modelo import comandos as cm
        e = planta.edificio
        ids = self._ids_do_modelo()
        if e is None or not ids or caixa is None:
            return False
        try:
            dif = cm.estender(e, ids, caixa, b[0] - a[0], b[1] - a[1], planta.pavimento_ativo or "")
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        if not dif.alterados:
            self.statusBar().showMessage("Estender: nenhum vértice dentro da caixa", 5000)
            return False
        return self._executar_dominio(dif)

    def espelhar_selecao(self) -> bool:
        """Espelhar a seleção (09/11/2026 22h34): dois pontos do eixo de simetria, como a Linha; depois a pergunta
        se apaga os originais (decisão das 22h37)."""
        planta = self.aceitar_elemento_sob_o_cursor()
        if planta is None or not planta.iniciar_espelhar():
            self.statusBar().showMessage("Selecione na planta o que espelhar", 4000)
            return False
        self._ultimo_comando = "editar.espelhar"
        self.statusBar().showMessage("Espelhar: clique os dois pontos do eixo de simetria (Esc cancela)", 6000)
        return True

    def rodar_selecao(self) -> bool:
        """J.4 Rodar (D.2L): centro, direção de referência e direção final na planta; os elementos giram em volta do
        centro (Ctrl+Z desfaz). Para cópias giradas ou ângulo digitado: Converter elementos › Girar."""
        planta = self.aceitar_elemento_sob_o_cursor()
        if planta is None or not planta.iniciar_rodar():
            self.statusBar().showMessage("Selecione na planta o que rodar", 4000)
            return False
        self._ultimo_comando = "editar.rodar"
        self.statusBar().showMessage("Rodar: clique o centro, um ponto da direção de referência e o da direção final "
                                     "(Esc cancela)", 6000)
        return True

    def _rodar(self, planta, centro, angulo: float) -> bool:
        import math
        from estructo.modelo import comandos as cm
        e = planta.edificio
        ids = self._ids_do_modelo()
        if e is None or not ids or abs(angulo) <= 1e-12:
            return False
        try:
            dif = cm.girar(e, ids, centro, angulo)
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        ok = self._executar_dominio(dif)
        if ok:
            presas = cm.lajes_presas(e, ids)
            self.statusBar().showMessage(AVISO_LAJE_PRESA if presas else
                                         f"{dif.descricao} ({math.degrees(angulo):.1f}°); Ctrl+Z desfaz", 5000)
        return ok

    def escalar_selecao(self) -> bool:
        """J.13 Escalar (pedido de 11/11/2026 00h33): ponto base e fator (digitado, ou referência e novo comprimento
        por cliques); só textos, desenhos e anotações escalam, os elementos estruturais da seleção ficam."""
        planta = self._planta_de_trabalho()
        if planta is None or not planta.iniciar_escalar():
            self.statusBar().showMessage("Selecione na planta os textos, desenhos ou anotações a escalar (os "
                                         "elementos estruturais não escalam)", 5000)
            return False
        self._ultimo_comando = "editar.escalar"
        ignorados = len(planta.elementos_escolhidos() - planta.ids_escalaveis())
        self.statusBar().showMessage("Escalar: clique o ponto base" + (
            f"; {ignorados} elemento(s) estrutural(is) da seleção não escala(m)" if ignorados else ""), 6000)
        return True

    def _escalar(self, planta, centro, fator: float) -> bool:
        from estructo.modelo import comandos as cm
        e = planta.edificio
        ids = self._ids_do_modelo()
        if e is None or not ids:
            return False
        if abs(fator - 1.0) <= 1e-12:
            self.statusBar().showMessage("Escalar: fator 1, nada mudou", 4000)
            return False
        try:
            dif = cm.escalar(e, ids, centro, fator)
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        ok = self._executar_dominio(dif)
        if ok:
            fora = len(set(ids)) - len(dif.alterados)
            self.statusBar().showMessage(f"{dif.descricao} (fator {fator:.4g})".replace(".", ",") + (
                f"; {fora} elemento(s) estrutural(is) ficou(aram) como estava(m)" if fora else "") + "; Ctrl+Z desfaz",
                5000)
        return ok

    def selecionar_semelhantes(self) -> bool:
        """J.4 Selecionar semelhantes (D.2L): na planta de trabalho, os elementos do mesmo tipo e da mesma seção que
        os escolhidos (pilar: b × h ou o polígono nesta planta; viga: b × h; laje: tipo e h; os demais: o tipo)."""
        planta = self._planta_de_trabalho()
        e = planta.edificio if planta is not None else None
        ids = self._ids_do_modelo()
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None) if e is not None else None
        if pav is None or not ids:
            self.statusBar().showMessage("Selecione na planta um elemento para achar os semelhantes", 4000)
            return False
        from estructo.modelo import comandos as cm

        def chave(obj):
            tipo = type(obj).__name__
            if tipo == "Pilar":
                from estructo.modelo.elementos import lance_no_nivel
                lance = lance_no_nivel(e, obj, pav.id, preferir="chega")      # o que a planta mostra (D-590)
                if lance is None:
                    return None
                return tipo, round(lance.b, 4), round(lance.h, 4), tuple(lance.poligono or ())
            if tipo == "Viga":
                return tipo, round(obj.b, 4), round(obj.h, 4)
            if tipo == "Laje":
                return tipo, obj.tipo, round(obj.espessura, 4)
            if tipo == "DesenhoPlanta":
                return tipo, obj.tipo
            return (tipo,)
        alvos = set()
        for ident in ids:
            try:
                alvos.add(chave(cm.localizar(e, ident)[3]))
            except cm.ComandoRecusado:
                continue
        alvos.discard(None)
        candidatos = [*e.pilares, *pav.vigas, *pav.lajes, *pav.aberturas, *pav.bordos, *pav.desenhos,
                      *pav.furos_viga, *pav.consolos, *pav.escadas, *pav.muros, *pav.cortinas, *pav.paredes, *e.eixos]
        achados = frozenset(o.id for o in candidatos if chave(o) in alvos)
        self._selecionar_do_3d(achados)
        self.statusBar().showMessage(f"Selecionar semelhantes: {len(achados)} elemento(s)", 5000)
        return bool(achados)

    def abrir_converter(self, n: int, centro):
        """A janela do Converter elementos (os testes trocam por uma que já responde)."""
        from estructo_ui.janelas.converter import JanelaConverter
        janela = JanelaConverter(n, centro, self)
        return janela.pedido() if janela.exec() else None

    def converter_elementos(self) -> bool:
        """Converter elementos (22h45): matriz em X/Y com número de cópias, mover, matriz polar, girar, reflexão."""
        from estructo.geometria import poligonos as pg
        from estructo.modelo import comandos as cm
        from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
        planta = self._planta_de_trabalho()
        ids = self._ids_do_modelo()
        if planta is None or planta.edificio is None or not ids:
            self.statusBar().showMessage("Selecione na planta o que converter", 4000)
            return False
        contornos = [p for c in planta._contornos_da_selecao() for p in c]
        centro = pg.centroide(contornos) if len(contornos) >= 3 else (0.0, 0.0)
        if len(contornos) >= 3:
            xs, ys = [p[0] for p in contornos], [p[1] for p in contornos]
            centro = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)     # centro da caixa da seleção
        pedido = self.abrir_converter(len(ids), centro)
        if pedido is None:
            return False
        op, v = pedido
        e = planta.edificio
        if op == "Reflexão":
            return self.espelhar_selecao()
        padroes = self.projeto.padroes_titulo if self.projeto else []

        def nomear(obj, usados):
            if type(obj).__name__ in ("Pilar", "Viga", "Laje"):
                return proximo_titulo(padrao_do_tipo(padroes, type(obj).__name__), usados)
            if type(obj).__name__ == "Eixo":             # J.3i (revisor m2): 1 → 2, B → C
                from estructo.geometria.malha_eixos import proximo_nome
                nome = obj.nome
                while nome in usados:
                    nome = proximo_nome(nome)
                return nome
            nome = obj.nome
            while nome in usados:
                nome += "'"
            return nome
        try:
            if op == "Copiar":
                dif = cm.matriz(e, ids, v["dx"], v["nx"], v["dy"], v["ny"], nomear)
            elif op == "Mover":
                dif = cm.mover(e, ids, v["dx"], v["dy"])
            elif op == "Matriz polar":
                dif = cm.matriz_polar(e, ids, v["centro"], v["n_itens"], v["angulo_entre"], v["girar_elementos"], nomear)
            else:
                dif = cm.girar(e, ids, v["centro"], v["angulo"], v["apagar_originais"], nomear)
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        ok = self._executar_dominio(dif)
        if ok:
            presas = cm.lajes_presas(e, ids) if op in ("Mover", "Girar") and dif.alterados else []
            self.statusBar().showMessage(AVISO_LAJE_PRESA if presas else f"{dif.descricao}; Ctrl+Z desfaz", 5000)
        return ok

    def perguntar_apagar_originais(self) -> bool | None:
        """True apaga os originais, False mantém (cria as cópias espelhadas), None cancela."""
        from PySide6.QtWidgets import QMessageBox
        r = QMessageBox.question(self, "Espelhar", "Apagar os elementos originais?",
                                 QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                                 | QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.No)
        if r == QMessageBox.StandardButton.Cancel:
            return None
        return r == QMessageBox.StandardButton.Yes

    def _espelhar(self, planta, a, b) -> bool:
        from estructo.modelo import comandos as cm
        from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
        e = planta.edificio
        ids = self._ids_do_modelo()
        if e is None or not ids:
            self.statusBar().showMessage("Nada para espelhar: os cortes não se espelham", 4000)
            return False
        apagar = self.perguntar_apagar_originais()
        if apagar is None:
            return False
        padroes = self.projeto.padroes_titulo if self.projeto else []

        def nomear(obj, usados):
            if type(obj).__name__ in ("Pilar", "Viga", "Laje"):
                return proximo_titulo(padrao_do_tipo(padroes, type(obj).__name__), usados)
            if type(obj).__name__ == "Eixo":             # J.3i (revisor m2): 1 → 2, B → C
                from estructo.geometria.malha_eixos import proximo_nome
                nome = obj.nome
                while nome in usados:
                    nome = proximo_nome(nome)
                return nome
            nome = obj.nome
            while nome in usados:
                nome += "'"
            return nome
        try:
            dif = cm.espelhar(e, ids, a, b, apagar_originais=apagar, nomear=nomear)
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        ok = self._executar_dominio(dif)
        from estructo.modelo.enchimentos import ids_novos
        novas_cubetas = frozenset(ids_novos(dif, ids)) if ok and not apagar else frozenset()
        if ok and (dif.criados or novas_cubetas):
            self._selecionar_do_3d(frozenset(x.id for x in dif.criados) | novas_cubetas)
        elif ok and cm.lajes_presas(e, ids):
            self.statusBar().showMessage(AVISO_LAJE_PRESA, 6000)
        return ok

    def iniciar_linha(self) -> bool:
        """Linha (L): linhas de construção na planta; somem no zoom ou quando outro comando termina."""
        planta = self._planta_de_trabalho()
        if planta is None:
            self.statusBar().showMessage("Abra o modelador na planta para desenhar linhas", 4000)
            return False
        planta.iniciar_linha()
        self._ultimo_comando = "desenho.linha"
        self.statusBar().showMessage("Linha: clique os pontos (Esc encerra; as linhas somem no zoom ou no fim do "
                                     "próximo comando)", 6000)
        return True

    _texto_no_ponto = None

    def perguntar_texto(self, titulo: str, atual: str = "") -> str | None:
        """Texto de várias linhas do Texto e da Nota (gancho para os testes); vazio ou cancelado: None. Com o ponto já
        clicado (20/12/2026), digitado na própria planta, na caixa transparente presa ao ponto."""
        if self._texto_no_ponto is not None:
            from estructo_ui.desenho2d import texto_na_tela
            vista, ponto, altura, cor = self._texto_no_ponto
            return texto_na_tela.digitar(vista, ponto, altura, atual, cor)
        texto, ok = QInputDialog.getMultiLineText(self, titulo, "Texto:", atual)
        return texto if ok and texto.strip() else None

    def perguntar_titulo(self, titulo: str, atual: str = "", em_todos: bool = True) -> tuple[str, bool] | None:
        """G.18: texto do título e a opção «Em todos os pavimentos» (gancho para os testes); vazio ou cancelado: None."""
        from estructo_ui.janelas.titulo_replicado import JanelaTituloReplicado
        janela = JanelaTituloReplicado(titulo, atual, em_todos, self)
        return janela.resposta() if janela.exec() == JanelaTituloReplicado.DialogCode.Accepted else None

    # --- G.18 e G.16: títulos replicados em todas as plantas ----------------------------------------------------
    def _titulos_da_selecao(self):
        """(edifício, [(pavimento_id, desenho)]) dos Títulos e Textos escolhidos na planta."""
        from estructo.modelo import comandos as cm
        e = self._edificio_de_trabalho()
        if e is None:
            return None, []
        saida = []
        for i in self._ids_do_modelo():
            try:
                tipo, pav_id, _k, obj = cm.localizar(e, i)
            except cm.ComandoRecusado:
                continue
            if tipo == "DesenhoPlanta" and obj.tipo in ("Título", "Texto"):
                saida.append((pav_id, obj))
        return e, saida

    def replicar_titulo(self) -> bool:
        """«Pôr em todos os pavimentos»: o Título ou Texto solto escolhido passa a ser um título replicado (G.18)."""
        from estructo.modelo import comandos as cm
        from estructo.modelo import titulos_planta as tp
        e, sel = self._titulos_da_selecao()
        soltos = [(p, d) for p, d in sel if not d.grupo_titulo]
        if e is None or len(soltos) != 1:
            self.statusBar().showMessage("Escolha um título ou texto solto para pôr em todos os pavimentos", 4000)
            return False
        pav_id, d = soltos[0]
        novo = tp.criar_em_todos(e, pav_id, d)
        # o desenho escolhido vira a instância desta planta (apaga o solto e cria a instância com o mesmo nome)
        criados = tuple(x for x in novo.criados if x.pavimento_id != pav_id or x.tipo != "DesenhoPlanta")
        instancia = next(x for x in novo.criados if x.pavimento_id == pav_id and x.tipo == "DesenhoPlanta")
        _t, _p, k, _o = cm.localizar(e, d.id)
        dif = cm.Diferenca(novo.descricao, e.id, criados=criados + (cm.Entrada(
            instancia.id, "DesenhoPlanta", pav_id, k, instancia.objeto),),
            apagados=(cm.Entrada(d.id, "DesenhoPlanta", pav_id, k, d),))
        return self._executar_dominio(dif)

    def apagar_titulo_em_todos(self) -> bool:
        """«Apagar em todos os pavimentos» (G.18b): o grupo do título escolhido e todas as instâncias."""
        from estructo.modelo import titulos_planta as tp
        e, sel = self._titulos_da_selecao()
        grupos = {d.grupo_titulo for _p, d in sel if d.grupo_titulo}
        if e is None or len(grupos) != 1:
            self.statusBar().showMessage("Escolha um título replicado", 4000)
            return False
        return self._executar_dominio(tp.apagar_em_todos(e, grupos.pop()))

    def desvincular_titulo(self) -> bool:
        """«Desvincular deste pavimento» (G.18b) ou, se já desvinculado, «Vincular ao grupo»."""
        from estructo.modelo import titulos_planta as tp
        e, sel = self._titulos_da_selecao()
        alvo = [d for _p, d in sel if d.grupo_titulo]
        if e is None or len(alvo) != 1:
            self.statusBar().showMessage("Escolha um título replicado", 4000)
            return False
        d = alvo[0]
        return self._executar_dominio(tp.revincular(e, d.id) if d.desvinculado else tp.desvincular(e, d.id))

    def titulo_automatico(self) -> bool:
        """G.16: o título de fôrma padrão no canto superior esquerdo de todas as plantas (mesma posição), na escala
        da vista e com a altura do estilo de anotação do Título."""
        from estructo.desenho import estilos_anotacao as ea
        from estructo.modelo import comandos as cm
        from estructo.modelo import titulos_planta as tp
        planta = self._planta_de_trabalho()
        e = planta.edificio if planta is not None else None
        if e is None or not planta.pavimento_ativo:
            self.statusBar().showMessage("Abra uma planta para criar o título automático", 4000)
            return False
        altura = ea.campos_para_desenho(self.estilos_anotacao(e), "Título").get("altura_texto", 8.0)
        try:
            dif = tp.criar_automatico(e, planta.pavimento_ativo, planta.denominador(), altura,
                                      raio_bolha_mm=planta.estilo_projeto.eixo_raio_bolha_mm)
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Título automático: {recusa}", 6000)
            return False
        return self._executar_dominio(dif)

    def perguntar_escopo_cotagem(self) -> str | None:
        """G.17c: «Esta planta», «Todas as plantas» ou None (cancelado); gancho dos testes."""
        from PySide6.QtWidgets import QMessageBox
        caixa = QMessageBox(QMessageBox.Icon.Question, "Cotar automaticamente",
                            "Cotar só esta planta ou todas as plantas do edifício?\nAs cotas editadas à mão ficam como "
                            "estão e as apagadas não voltam.", QMessageBox.StandardButton.Cancel, self)
        esta = caixa.addButton("Esta planta", QMessageBox.ButtonRole.AcceptRole)
        todas = caixa.addButton("Todas as plantas", QMessageBox.ButtonRole.AcceptRole)
        caixa.setDefaultButton(esta)
        caixa.exec()
        return {esta: "Esta planta", todas: "Todas as plantas"}.get(caixa.clickedButton())

    def cotar_automaticamente(self) -> bool:
        """G.17c: cotas entre eixos dos pilares, acumulada, faces, aberturas e totais na planta aberta (ou em todas),
        na escala da vista e pelos critérios «Cotagem automática» (Formas). Repetir o comando atualiza as cotas sem
        desfazer o que o usuário editou ou apagou; um Ctrl+Z desfaz tudo."""
        from estructo import criterios as cr
        from estructo.desenho import cotagem_automatica as ca
        from estructo.modelo import comandos as cm
        planta = self._planta_de_trabalho()
        e = planta.edificio if planta is not None else None
        if e is None or not planta.pavimento_ativo:
            self.statusBar().showMessage("Abra uma planta para cotar automaticamente", 4000)
            return False
        escopo = self.perguntar_escopo_cotagem()
        if escopo is None:
            return False
        ids = [p.id for p in e.pavimentos] if escopo == "Todas as plantas" else [planta.pavimento_ativo]

        def valor(chave):
            return cr.valor_efetivo(chave, self.projeto.criterios, e.norma, edificio=e.id).valor
        try:
            dif = ca.cotar(e, ids, planta.denominador() / 1000.0, tuple(valor("formas_cotagem_cotar")),
                           float(valor("formas_cotagem_afastamento")), float(valor("formas_cotagem_passo")),
                           {"degrau": valor("formas_cotagem_degrau"),
                            "profundidade": valor("formas_cotagem_profundidade"),
                            "profundidade_pontas": valor("formas_cotagem_profundidade_pontas")})
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Cotar automaticamente: {recusa}", 6000)
            return False
        if dif.vazia:
            self.statusBar().showMessage("Cotar automaticamente: as cotas já estão em dia", 5000)
            return True
        ok = self._executar_dominio(dif)
        if ok:
            n = sum(1 for x in dif.criados if x.tipo == "DesenhoPlanta")
            self.statusBar().showMessage(f"Cotar automaticamente: {n} cota(s) nova(s), {len(dif.apagados)} "
                                         "refeita(s) ou retirada(s); Ctrl+Z desfaz", 6000)
        return ok

    def perguntar_furo(self, furo, viga):
        """Janela "Dados de furos em vigas" (gancho dos testes); cancelada: None."""
        from estructo_ui.janelas.furo_viga import JanelaFuroViga
        janela = JanelaFuroViga(furo, viga, self)
        return janela.furo() if janela.exec() == JanelaFuroViga.DialogCode.Accepted else None

    def criar_tag_inteligente(self, e, pav, pontos) -> bool:
        """CD.2 no modelador (pedido do Eng. Rodrigo, 05/12/2026: «a tag inteligente comum a todos os editores»): o
        1º clique reconhece o pilar, a viga ou a laje (`tag_inteligente.elemento_na_planta`), o 2º é onde vai o texto;
        grava um texto com chamada de estilo «tag» (linhas alinhadas pelo lado, quebra no duplo clique)."""
        from estructo.desenho import estilos_anotacao as ea
        from estructo.desenho import tag_inteligente as ti
        from estructo.modelo import DesenhoPlanta
        from estructo.modelo import comandos as cm
        r = ti.elemento_na_planta(e, pav.id, pontos[0])
        if r is None:
            self.statusBar().showMessage("Tag inteligente: clique sobre um pilar, uma viga ou uma laje", 5000)
            return False
        if math.dist(r.ponta, pontos[1]) <= 1e-9:
            return False
        campos = {**ea.campos_para_desenho(self.estilos_anotacao(e), "Chamada"), "texto": r.texto}
        usados = {d.nome for d in pav.desenhos}
        n = 1
        while f"{PREFIXO_DESENHO['Chamada']}{n}" in usados:
            n += 1
        desenho = DesenhoPlanta("Chamada", f"{PREFIXO_DESENHO['Chamada']}{n}", pontos=[tuple(r.ponta), pontos[1]],
                                estilo="tag", vinculo=r.vinculo, **campos)      # CD.4: a tag acompanha o elemento
        return self._executar_dominio(cm.criar(e, desenho, pav.id))

    def criar_furo_viga(self, planta, ponto) -> bool:
        """J.3b (PLA-09): o clique escolhe a viga da planta mais perto (até meia largura + 10 cm do eixo) e a posição
        do furo ao longo dela; a janela pede os dados. Os últimos dados digitados voltam no próximo furo."""
        import math
        from estructo.modelo import FuroViga
        from estructo.modelo import comandos as cm
        from estructo.modelo.elementos import ponto_na_viga, posicao_na_viga
        e, pav_id = planta.edificio, planta.pavimento_ativo
        pav = next((p for p in e.pavimentos if p.id == pav_id), None) if e is not None else None
        if pav is None:
            return False
        perto = []
        for v in pav.vigas:
            if len(v.pontos) < 2:
                continue
            s = posicao_na_viga(v, ponto)
            lugar = ponto_na_viga(v, s)
            if lugar is not None:
                perto.append((math.dist(lugar[0], ponto) - (v.b / 2 + abs(v.excentricidade)), v, s))
        perto = [x for x in perto if x[0] <= 0.10]
        if not perto:
            self.statusBar().showMessage("Furo em viga: clique sobre uma viga", 5000)
            return False
        _d, viga, posicao = min(perto, key=lambda x: x[0])
        usados = {f.nome for f in pav.furos_viga}
        n = 1
        while f"F{n}" in usados:
            n += 1
        base = getattr(self, "_ultimo_furo", None)
        furo = FuroViga(f"F{n}", viga_id=viga.id, posicao=round(posicao, 4))
        if base is not None:
            for campo in ("formato", "largura", "altura", "referencia", "distancia", "chamada"):
                setattr(furo, campo, getattr(base, campo))
        dados = self.perguntar_furo(furo, viga)
        if dados is None:
            return False
        self._ultimo_furo = dados
        return self._executar_dominio(cm.criar(e, dados, pav.id))

    def perguntar_consolo(self, consolo, edificio, pavimento):
        """Gancho para os testes: a janela do consolo; (consolo, família) ou None."""
        from estructo_ui.janelas.consolo import JanelaConsolo
        janela = JanelaConsolo(consolo, edificio, pavimento, self)
        return (janela.consolo(), janela.familia()) if janela.exec() == JanelaConsolo.DialogCode.Accepted else None

    def criar_consolo(self, planta, ponto) -> bool:
        """P.12e1c: o clique dá a face do pilar ou da viga; a janela pede a família e o nível. A família e o nível do último
        consolo voltam no próximo."""
        from estructo.modelo import consolos as cs
        e, pav_id = planta.edificio, planta.pavimento_ativo
        pav = next((p for p in e.pavimentos if p.id == pav_id), None) if e is not None else None
        lugar = cs.no_ponto(e, pav, ponto) if pav is not None else None
        if lugar is None:
            self.statusBar().showMessage("Consolo: clique na face de um pilar ou de uma viga", 5000)
            return False
        ultimo = getattr(self, "_ultimo_consolo", None)
        familias = {f.id for f in e.familias_consolo}
        novo = cs.Consolo(cs.nome_livre({c.nome for c in pav.consolos}, "C"), **lugar)
        if ultimo is not None and ultimo.familia_id in familias:
            novo.familia_id, novo.rebaixo = ultimo.familia_id, ultimo.rebaixo
        elif e.familias_consolo:
            novo.familia_id = e.familias_consolo[0].id
        return self._gravar_consolo(e, pav, novo)

    def editar_consolo(self, ident: str) -> bool:
        """Dois cliques no consolo: a janela dele, preenchida."""
        from estructo.modelo import comandos as cm
        e = next((x for x in self.projeto.edificios if any(c.id == ident for p in x.pavimentos for c in p.consolos)), None)
        if e is None:
            return False
        _tipo, pav_id, _i, consolo = cm.localizar(e, ident)
        return self._gravar_consolo(e, next(p for p in e.pavimentos if p.id == pav_id), consolo)

    def _gravar_consolo(self, e, pav, consolo) -> bool:
        from estructo_ui.janelas.consolo import gravar
        dados = self.perguntar_consolo(consolo, e, pav)
        if dados is None:
            return False
        self._ultimo_consolo = dados[0]
        return self._executar_dominio(gravar(e, pav, *dados))

    def familias_de_consolo(self) -> bool:
        """Vigas › Ligações › Famílias de consolos."""
        from estructo_ui.janelas.consolo import JanelaFamilias
        e = self._edificio_de_trabalho()
        if e is None:
            return False
        janela = JanelaFamilias(e, self)
        if janela.exec() != JanelaFamilias.DialogCode.Accepted:
            return False
        dif = janela.diferenca()
        return True if dif.vazia else self._executar_dominio(dif)

    def perguntar_carga_pontual(self, carga, edificio, titulo: str = "Carga pontual"):
        """Gancho para os testes: a janela da carga pontual (D-461); a carga lida ou None."""
        from estructo_ui.janelas.carga_pontual import JanelaCargaPontual
        janela = JanelaCargaPontual(carga, edificio, self.projeto.perfil_unidades, self, titulo)
        return janela.carga() if janela.exec() == JanelaCargaPontual.DialogCode.Accepted else None

    def criar_carga_pontual(self, planta, ponto) -> bool:
        """D-461: o clique dá o ponto; a janela pede as componentes. Os últimos valores voltam na próxima carga, com o
        nome seguinte (C1, C2...)."""
        from estructo.modelo import comandos as cm
        from estructo.modelo.elementos import CargaPontual
        e, pav_id = planta.edificio, planta.pavimento_ativo
        pav = next((p for p in e.pavimentos if p.id == pav_id), None) if e is not None else None
        if pav is None:
            return False
        from estructo.cargas.posicao import onde_cai
        recebe, _i, motivo = onde_cai(e, pav, ponto)        # D-466: recusa antes de abrir a janela
        if not recebe:
            self.statusBar().showMessage(f"Carga pontual: não pode ser lançada {motivo}", 6000)
            return False
        usados = {c.nome for c in pav.cargas_pontuais}
        n = 1
        while f"C{n}" in usados:
            n += 1
        base = getattr(self, "_ultima_pontual", None)
        carga = CargaPontual(f"C{n}", pontos=[(round(ponto[0], 4), round(ponto[1], 4))])
        if base is not None:
            for campo in ("permanente", "variavel", "caso_permanente", "caso_variavel", "descricao"):
                setattr(carga, campo, list(getattr(base, campo)) if isinstance(getattr(base, campo), list)
                        else getattr(base, campo))
        dados = self.perguntar_carga_pontual(carga, e)
        if dados is None:
            return False
        self._ultima_pontual = dados
        return self._executar_dominio(cm.criar(e, dados, pav.id))

    def editar_carga_pontual(self, ident: str) -> bool:
        """D-461: dois cliques na carga pontual abrem a janela dela; OK grava pelo `alterar` (Ctrl+Z desfaz)."""
        from estructo.modelo import comandos as cm
        e = self._edificio_de_trabalho()
        try:
            _tipo, _pav, _i, carga = cm.localizar(e, ident)
        except cm.ComandoRecusado:
            return False
        dados = self.perguntar_carga_pontual(carga, e, f"Carga pontual {carga.nome}")
        if dados is None:
            return False
        campos = {k: getattr(dados, k) for k in ("nome", "permanente", "variavel", "caso_permanente", "caso_variavel",
                                                 "descricao") if getattr(dados, k) != getattr(carga, k)}
        return not campos or self._executar_dominio(cm.alterar(e, ident, **campos))

    def perguntar_cobertura(self, carga, edificio, titulo: str = "Carga de cobertura"):
        """Gancho para os testes: a janela da carga de cobertura (D-464); a carga lida ou None."""
        from estructo_ui.janelas.cobertura import JanelaCobertura
        janela = JanelaCobertura(carga, edificio, self.projeto.perfil_unidades, self, titulo)
        return janela.carga() if janela.exec() == JanelaCobertura.DialogCode.Accepted else None

    def criar_cobertura(self, planta, a, b) -> bool:
        """D-464: dois cantos opostos dão o retângulo; a janela pede o telhado. A última composição volta na próxima,
        com o nome seguinte (CB1, CB2...)."""
        import math as _m
        from estructo.modelo import comandos as cm
        from estructo.modelo.elementos import CargaCobertura, retangulo_cobertura
        e, pav_id = planta.edificio, planta.pavimento_ativo
        pav = next((p for p in e.pavimentos if p.id == pav_id), None) if e is not None else None
        if pav is None or _m.isclose(a[0], b[0], abs_tol=1e-6) or _m.isclose(a[1], b[1], abs_tol=1e-6):
            return False
        usados = {c.nome for c in pav.cargas_cobertura}
        n = 1
        while f"CB{n}" in usados:
            n += 1
        cantos = [(round(x, 4), round(y, 4)) for x, y in (a, b)]
        carga = CargaCobertura(f"CB{n}", pontos=retangulo_cobertura(*cantos))
        base = getattr(self, "_ultima_cobertura", None)
        if base is not None:
            for campo in ("composicao", "permanente", "variavel", "caso_permanente", "caso_variavel", "descricao",
                          "origem"):
                setattr(carga, campo, getattr(base, campo))
        dados = self.perguntar_cobertura(carga, e)
        if dados is None:
            return False
        self._ultima_cobertura = dados
        return self._executar_dominio(cm.criar(e, dados, pav.id))

    def editar_cobertura(self, ident: str) -> bool:
        """D-464: dois cliques na cobertura abrem a janela; OK grava pelo `alterar` (Ctrl+Z desfaz)."""
        from estructo.modelo import comandos as cm
        e = self._edificio_de_trabalho()
        try:
            _tipo, _pav, _i, carga = cm.localizar(e, ident)
        except cm.ComandoRecusado:
            return False
        dados = self.perguntar_cobertura(carga, e, f"Carga de cobertura {carga.nome}")
        if dados is None:
            return False
        campos = {k: getattr(dados, k) for k in ("nome", "composicao", "permanente", "variavel", "caso_permanente",
                                                 "caso_variavel", "descricao", "origem")
                  if getattr(dados, k) != getattr(carga, k)}
        return not campos or self._executar_dominio(cm.alterar(e, ident, **campos))

    def perguntar_carga_linear(self, titulo: str, onde: str = "", editando=None):
        """Gancho para os testes: a janela da carga linear (D-467); (natureza, valor, descrição, origem, caso) ou None.
        `editando`: a carga lançada que a janela abre preenchida (23/11/2026)."""
        from estructo_ui import catalogos_tqs
        from estructo_ui.janelas.carga_linear import JanelaCargaLinear
        catalogos_tqs.cargas(self)                       # CT.1: as paredes do catálogo por código entram na lista
        janela = JanelaCargaLinear(self._edificio_de_trabalho(), self.projeto.perfil_unidades, self, titulo, onde,
                                   editando if editando is not None else getattr(self, "_ultima_linear", None),
                                   editando is not None)
        return janela.carga() if janela.exec() == JanelaCargaLinear.DialogCode.Accepted else None

    def criar_parede_laje(self, planta, pontos) -> bool:
        """D-467: a polilinha clicada vira uma carga linear da laje do primeiro trecho (parede sobre laje, K.4d);
        recusada fora da laje ou sobre abertura e furo (D-466)."""
        import math as _m
        from estructo.cargas.posicao import linha_sobre_vazio, onde_cai
        from estructo.geometria import poligonos as pg
        from estructo.modelo import comandos as cm
        from estructo.modelo.elementos import CargaLinearLaje
        e, pav_id = planta.edificio, planta.pavimento_ativo
        pav = next((p for p in e.pavimentos if p.id == pav_id), None) if e is not None else None
        pts = [(round(float(x), 4), round(float(y), 4)) for x, y in pontos]
        pts = [q for i, q in enumerate(pts) if i == 0 or _m.dist(q, pts[i - 1]) > 1e-6]
        if pav is None or len(pts) < 2:
            return False
        meio = ((pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2)
        laje = next((lj for lj in pav.lajes if len(lj.contorno) >= 3 and
                     pg.ponto_no_poligono(meio, [tuple(q) for q in lj.contorno]) == pg.DENTRO), None)
        if laje is None:
            tipo, _i, motivo = onde_cai(e, pav, meio)
            dica = "use «Carga em trecho de viga»" if tipo in ("Viga", "Pilar") else motivo
            self.statusBar().showMessage(f"Parede sobre laje: o primeiro trecho não está dentro de uma laje ({dica})",
                                         6000)
            return False
        motivo = linha_sobre_vazio(pav, pts)
        if motivo:
            self.statusBar().showMessage(f"Parede sobre laje: {motivo}", 6000)
            return False
        dados = self.perguntar_carga_linear(f"Parede sobre a laje {laje.nome}")
        if dados is None:
            return False
        natureza, valor, texto, origem, caso = dados
        self._ultima_linear = CargaLinearLaje(pts, natureza, valor, texto, origem, caso)
        nova = CargaLinearLaje(pts, natureza, valor, texto or "parede", origem, caso)
        return self._executar_dominio(cm.alterar(e, laje.id, cargas_lineares=[*laje.cargas_lineares, nova]))

    def criar_carga_viga(self, planta, a, b) -> bool:
        """D-467: dois cliques sobre a viga marcam o trecho (projetados no eixo); a carga vale só nele."""
        import math as _m
        from estructo.modelo import comandos as cm
        from estructo.modelo.elementos import CargaAplicada
        e, pav_id = planta.edificio, planta.pavimento_ativo
        pav = next((p for p in e.pavimentos if p.id == pav_id), None) if e is not None else None
        figura = self._figura_no_ponto(planta, a, tipos=("Viga",)) if pav is not None else None
        viga = next((v for v in pav.vigas if figura is not None and v.id == figura.elemento_id), None) \
            if pav is not None else None
        if viga is None:
            self.statusBar().showMessage("Carga em trecho de viga: o primeiro clique tem de cair sobre a viga", 6000)
            return False
        pts = [tuple(map(float, q)) for q in viga.pontos]

        def abscissa(p):
            melhor, inicio = None, 0.0
            for u, v in zip(pts, pts[1:]):
                lg = _m.dist(u, v)
                if lg > 0:
                    t = min(max(((p[0] - u[0]) * (v[0] - u[0]) + (p[1] - u[1]) * (v[1] - u[1])) / lg ** 2, 0.0), 1.0)
                    q = (u[0] + t * (v[0] - u[0]), u[1] + t * (v[1] - u[1]))
                    d = _m.dist(p, q)
                    if melhor is None or d < melhor[0]:
                        melhor = (d, inicio + t * lg)
                inicio += lg
            return melhor[1] if melhor else 0.0
        s0, s1 = sorted((round(abscissa(a), 4), round(abscissa(b), 4)))
        if s1 - s0 < 0.01:
            self.statusBar().showMessage("Carga em trecho de viga: o trecho precisa de comprimento", 6000)
            return False
        onde = f"{viga.nome}: trecho de {s0:.2f} a {s1:.2f} m do início do eixo ({s1 - s0:.2f} m)".replace(".", ",")
        dados = self.perguntar_carga_linear(f"Carga na viga {viga.nome}", onde)
        if dados is None:
            return False
        natureza, valor, texto, origem, caso = dados
        self._ultima_linear = CargaAplicada(natureza, valor, texto, origem, caso)
        nova = CargaAplicada(natureza, valor, texto, origem, caso, (s0, s1))
        return self._executar_dominio(cm.alterar(e, viga.id, cargas=[*viga.cargas, nova]))

    def editar_carga_interna(self, ident: str) -> bool:
        """23/11/2026: dois cliques numa carga de dentro da laje ou da viga abrem a janela dela, preenchida; OK grava
        pelo `alterar` do dono (Ctrl+Z desfaz). A posição (pontos, região, trecho) fica; muda-se pelo arrasto."""
        import dataclasses
        from estructo.modelo import cargas_internas as ci
        from estructo.modelo import comandos as cm
        e = self._edificio_de_trabalho()
        try:
            _pav, dono, lista, _ks, cargas = ci.localizar(e, ident)
        except cm.ComandoRecusado:
            return False
        atual = cargas[0]
        nome = ci.nome_da_carga(dono, lista, atual)
        linear = lista == "cargas_lineares" or type(dono).__name__ == "Viga"
        onde = f"{dono.nome}: {len(cargas)} cargas juntas; a janela edita a primeira" if len(cargas) > 1 else ""
        dados = (self.perguntar_carga_linear if linear else self.perguntar_carga_area)(
            nome[:1].upper() + nome[1:], onde, editando=atual)     # a janela abre com os valores da carga
        if dados is None:
            return False
        if linear:
            natureza, valor, texto, origem, caso = dados
        else:
            natureza, valor, texto, caso = dados
            mesma = (natureza, valor) == (atual.natureza, atual.valor)
            origem = atual.origem if mesma else None  # a janela da área não traz a origem: fica se o valor ficou
        nova = dataclasses.replace(atual, natureza=natureza, valor=valor, descricao=texto, origem=origem, caso=caso)
        if nova == atual:
            return True
        try:
            dif = ci.substituir(e, ident, [nova, *cargas[1:]])
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        return self._executar_dominio(dif)

    def perguntar_carga_area(self, titulo: str, onde: str = "", editando=None):
        """Gancho para os testes: a janela da carga por área (D-468); (natureza, valor, descrição, caso) ou None.
        `editando`: a carga lançada que a janela abre preenchida (23/11/2026)."""
        from estructo_ui.janelas.carga_area import JanelaCargaArea
        janela = JanelaCargaArea(self._edificio_de_trabalho(), self.projeto.perfil_unidades, self, titulo, onde,
                                 editando if editando is not None else getattr(self, "_ultima_area", None),
                                 editando is not None)
        return janela.carga() if janela.exec() == JanelaCargaArea.DialogCode.Accepted else None

    def _laje_no_ponto(self, planta, ponto):
        e, pav_id = planta.edificio, planta.pavimento_ativo
        pav = next((p for p in e.pavimentos if p.id == pav_id), None) if e is not None else None
        if pav is None:
            return None, None
        from estructo.geometria import poligonos as pg
        laje = next((lj for lj in pav.lajes if len(lj.contorno) >= 3 and
                     pg.ponto_no_poligono(ponto, [tuple(q) for q in lj.contorno]) == pg.DENTRO), None)
        return pav, laje

    def criar_carga_regiao(self, planta, pontos) -> bool:
        """D-468: o polígono clicado vira uma carga por área só nele, na laje que contém o centroide; recusado fora da
        laje, sobre furo ou sobre abertura (D-466)."""
        import math as _m
        from estructo.geometria import poligonos as pg
        from estructo.modelo import comandos as cm
        from estructo.modelo.elementos import CargaAplicada, _problema_da_regiao
        pts = [(round(float(x), 4), round(float(y), 4)) for x, y in pontos]
        pts = [q for i, q in enumerate(pts) if i == 0 or _m.dist(q, pts[i - 1]) > 1e-6]
        if len(pts) > 3 and _m.dist(pts[0], pts[-1]) <= 1e-6:
            pts.pop()
        if len(pts) < 3 or pg.problemas_poligono(pts) or abs(pg.area_assinada(pts)) <= pg.TOL:
            self.statusBar().showMessage("Carga em região: clique 3 vértices ou mais, sem lados cruzados", 6000)
            return False
        pav, laje = self._laje_no_ponto(planta, pg.centroide(pts))
        motivo = "a região não está dentro de uma laje" if laje is None else _problema_da_regiao(laje, pts)
        if not motivo and any(a.laje_id == laje.id and len(a.contorno) >= 3 and
                              pg.se_sobrepoem(pts, [tuple(q) for q in a.contorno]) for a in pav.aberturas):
            motivo = "a região passa sobre uma abertura"
        if motivo:
            self.statusBar().showMessage(f"Carga em região: {motivo}", 6000)
            return False
        area = abs(pg.area_assinada(pts))
        onde = f"{laje.nome}: região de {area:.2f} m²".replace(".", ",")
        dados = self.perguntar_carga_area(f"Carga em região da laje {laje.nome}", onde)
        if dados is None:
            return False
        natureza, valor, texto, caso = dados
        self._ultima_area = CargaAplicada(natureza, valor, texto, None, caso)
        nova = CargaAplicada(natureza, valor, texto, None, caso, regiao=pts)
        return self._executar_dominio(cm.alterar(planta.edificio, laje.id, cargas=[*laje.cargas, nova]))

    def criar_adicional_laje(self, planta, ponto) -> bool:
        """D-468: clique dentro da laje; a carga por área vale na laje inteira (como na janela de cargas da laje)."""
        from estructo.cargas.posicao import onde_cai
        from estructo.modelo import comandos as cm
        from estructo.modelo.elementos import CargaAplicada
        pav, laje = self._laje_no_ponto(planta, tuple(map(float, ponto)))
        if laje is None:
            motivo = onde_cai(planta.edificio, pav, ponto)[2] if pav is not None else "sem planta"
            self.statusBar().showMessage(f"Adicional em laje: o clique não caiu numa laje ({motivo})", 6000)
            return False
        dados = self.perguntar_carga_area(f"Adicional na laje {laje.nome}", f"{laje.nome}: a laje inteira")
        if dados is None:
            return False
        natureza, valor, texto, caso = dados
        self._ultima_area = CargaAplicada(natureza, valor, texto, None, caso)
        nova = CargaAplicada(natureza, valor, texto, None, caso)
        return self._executar_dominio(cm.alterar(planta.edificio, laje.id, cargas=[*laje.cargas, nova]))

    def perguntar_reservatorio(self, carga, edificio, titulo: str = "Reservatório"):
        """Gancho para os testes: a janela do reservatório (D-470); o reservatório lido ou None."""
        from estructo_ui.janelas.reservatorio import JanelaReservatorio
        janela = JanelaReservatorio(carga, edificio, self.projeto.perfil_unidades, self, titulo)
        return janela.carga() if janela.exec() == JanelaReservatorio.DialogCode.Accepted else None

    def _reservatorio_novo(self, pav):
        """O reservatório que a janela abre: o último modelo usado (ou 1.000 L), com o próximo nome RSn."""
        import copy as _copy
        from estructo.cargas.reservatorios import POR_CODIGO
        from estructo.modelo.elementos import CargaReservatorio
        n = 1 + len(pav.cargas_reservatorio)
        while any(x.nome == f"RS{n}" for x in pav.cargas_reservatorio):
            n += 1
        base = getattr(self, "_ultimo_reservatorio", None)
        if base is not None:
            novo = _copy.deepcopy(base)
            novo.id = CargaReservatorio().id
        else:
            r = POR_CODIGO["FTL1000"]
            novo = CargaReservatorio(modelo=r.codigo, capacidade=r.capacidade, diametro=r.diametro_base,
                                     altura=r.altura)
        novo.nome, novo.pontos, novo.revisao = f"RS{n}", [], 0
        return novo

    def _escolher_reservatorio(self, planta) -> bool:
        """Pedido de 23/11/2026 10h33: primeiro a carga (a janela), depois ela fica presa ao cursor, tracejada, até o
        clique sobre a laje; não precisa clicar na laje antes."""
        e = planta.edificio
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None) if e is not None else None
        if pav is None:
            return False
        novo = self._reservatorio_novo(pav)
        dados = self.perguntar_reservatorio(novo, e, f"Reservatório {novo.nome}")
        if dados is None:
            return False
        self._ultimo_reservatorio = dados
        self._reservatorio_escolhido = dados
        planta.diametro_reservatorio = float(dados.diametro or 0.0)
        return True

    def _erro_reservatorio(self, texto: str) -> None:
        self.statusBar().showMessage(texto, 8000)
        self._estado("erro", texto)

    def criar_reservatorio(self, planta, ponto) -> bool:
        """D-470: o clique é o centro. Desde 23/11/2026 (Eng. Rodrigo) a caixa d'água inteira tem de estar contida numa
        laje, fora de furo e abertura; senão, a mensagem de erro e o comando continua. Com a carga já escolhida
        (`_escolher_reservatorio`), o clique só posiciona; sem ela, a janela vem com o último modelo usado."""
        import copy as _copy
        from estructo.cargas.posicao import reservatorio_na_laje
        from estructo.modelo import comandos as cm
        e, pav_id = planta.edificio, planta.pavimento_ativo
        pav = next((p for p in e.pavimentos if p.id == pav_id), None) if e is not None else None
        if pav is None:
            return False
        q = (round(float(ponto[0]), 4), round(float(ponto[1]), 4))
        escolhido = getattr(self, "_reservatorio_escolhido", None)
        if escolhido is not None:
            from estructo.modelo.elementos import CargaReservatorio
            dados = _copy.deepcopy(escolhido)
            dados.id = CargaReservatorio().id
            dados.nome = self._reservatorio_novo(pav).nome
            dados.pontos = [q]
        else:
            novo = self._reservatorio_novo(pav)
            novo.pontos = [q]
            dados = self.perguntar_reservatorio(novo, e, f"Reservatório {novo.nome}")
            if dados is None:
                return False
            self._ultimo_reservatorio = dados
        _laje, motivo = reservatorio_na_laje(pav, q, float(dados.diametro or 0.0))
        if motivo:
            self._erro_reservatorio(f"Reservatório {dados.nome}: {motivo}")
            return False
        self._reservatorio_escolhido = None
        planta.diametro_reservatorio = 0.0
        return self._executar_dominio(cm.criar(e, dados, pav.id))

    def editar_reservatorio(self, ident: str) -> bool:
        from estructo.modelo import comandos as cm
        e = self._edificio_de_trabalho()
        try:
            _tipo, _pav, _i, atual = cm.localizar(e, ident)
        except cm.ComandoRecusado:
            return False
        dados = self.perguntar_reservatorio(atual, e, f"Reservatório {atual.nome}")
        if dados is None:
            return False
        campos = {k: getattr(dados, k) for k in ("modelo", "capacidade", "diametro", "altura", "natureza", "caso_id",
                                                 "descricao") if getattr(dados, k) != getattr(atual, k)}
        return not campos or self._executar_dominio(cm.alterar(e, ident, **campos))

    def perguntar_impacto(self, impacto, nome_pilar: str = ""):
        """Gancho para os testes: a janela do impacto em pilar (D-465); o impacto lido ou None."""
        from estructo_ui.janelas.impacto import JanelaImpacto
        janela = JanelaImpacto(impacto, nome_pilar, self.projeto.perfil_unidades, self)
        return janela.impacto() if janela.exec() == JanelaImpacto.DialogCode.Accepted else None

    def perguntar_empuxo(self, carga, topo_id: str, titulo: str = "Carga de empuxo"):
        """Gancho para os testes: a janela da carga de empuxo com o corte esquemático (EMP.3); a carga lida ou None."""
        from estructo_ui.janelas.empuxo import JanelaEmpuxo
        janela = JanelaEmpuxo(carga, self._edificio_de_trabalho(), topo_id, self.projeto.perfil_unidades, self, titulo)
        return janela.carga() if janela.exec() == JanelaEmpuxo.DialogCode.Accepted else None

    def criar_empuxo(self, planta, a, b) -> bool:
        """EMP.3 (D-2274): dois cliques dão a linha da carga na planta ativa (o topo do trapézio); a janela pede a planta
        da base e as pressões. A última carga lançada volta como sugestão na próxima, com o nome seguinte."""
        import math as _m
        from estructo.modelo import comandos as cm
        from estructo.modelo.elementos import CargaEmpuxo
        e, pav_id = planta.edificio, planta.pavimento_ativo
        pav = next((p for p in e.pavimentos if p.id == pav_id), None) if e is not None else None
        if pav is None or _m.dist(a, b) < 1e-6:
            return False
        abaixo = [p for p in e.pavimentos if p.cota < pav.cota - 1e-9]
        if not abaixo:
            self.statusBar().showMessage("Carga de empuxo: não há planta abaixo desta para a base do trapézio", 6000)
            return False
        usados = {c.nome for c in pav.cargas_empuxo}
        n = 1
        while f"EMP{n}" in usados:
            n += 1
        base = max(abaixo, key=lambda p: p.cota)
        carga = CargaEmpuxo([(round(a[0], 4), round(a[1], 4)), (round(b[0], 4), round(b[1], 4))], base.id,
                            nome=f"EMP{n}")
        ultima = getattr(self, "_ultimo_empuxo", None)
        if ultima is not None:
            for campo in ("g_base", "g_topo", "q_base", "q_topo", "caso", "descricao"):
                setattr(carga, campo, getattr(ultima, campo))
            if any(p.id == ultima.pavimento_base_id for p in abaixo):
                carga.pavimento_base_id = ultima.pavimento_base_id
        dados = self.perguntar_empuxo(carga, pav.id)
        if dados is None:
            return False
        self._ultimo_empuxo = dados
        return self._executar_dominio(cm.criar(e, dados, pav.id))

    def editar_empuxo(self, ident: str) -> bool:
        """EMP.3: dois cliques na carga de empuxo abrem a janela com o corte; OK grava pelo `alterar` (Ctrl+Z desfaz)."""
        from estructo.modelo import comandos as cm
        e = self._edificio_de_trabalho()
        try:
            _tipo, pav_id, _i, carga = cm.localizar(e, ident)
        except cm.ComandoRecusado:
            return False
        dados = self.perguntar_empuxo(carga, pav_id, f"Carga de empuxo {carga.nome}")
        if dados is None:
            return False
        campos = {k: getattr(dados, k) for k in ("nome", "pavimento_base_id", "g_base", "g_topo", "q_base", "q_topo",
                                                 "caso", "descricao") if getattr(dados, k) != getattr(carga, k)}
        return not campos or self._executar_dominio(cm.alterar(e, ident, **campos))

    def criar_impacto(self, planta, ponto) -> bool:
        """D-465: o clique escolhe o pilar da planta; se ele já tem impacto nesta planta, a janela edita o que existe."""
        from estructo.modelo import comandos as cm
        from estructo.modelo.elementos import ImpactoPilar
        e, pav_id = planta.edificio, planta.pavimento_ativo
        pav = next((p for p in e.pavimentos if p.id == pav_id), None) if e is not None else None
        figura = self._figura_no_ponto(planta, ponto, tipos=("Pilar",)) if pav is not None else None
        if figura is None:
            self.statusBar().showMessage("Impacto em pilar: clique dentro de um pilar", 5000)
            return False
        pilar = next((p for p in e.pilares if p.id == figura.elemento_id), None)
        existente = next((i for i in pav.impactos_pilar if i.pilar_id == figura.elemento_id), None)
        if existente is not None:
            return self.editar_impacto(existente.id)
        base = getattr(self, "_ultimo_impacto", None)
        novo = ImpactoPilar(figura.elemento_id, nome=f"IMP {pilar.nome}" if pilar else "IMP")
        if base is not None:
            novo.protecao, novo.distancia, novo.angulo = base.protecao, base.distancia, base.angulo
        dados = self.perguntar_impacto(novo, pilar.nome if pilar else "")
        if dados is None:
            return False
        self._ultimo_impacto = dados
        return self._executar_dominio(cm.criar(e, dados, pav.id))

    def editar_impacto(self, ident: str) -> bool:
        from estructo.modelo import comandos as cm
        e = self._edificio_de_trabalho()
        try:
            _tipo, _pav, _i, atual = cm.localizar(e, ident)
        except cm.ComandoRecusado:
            return False
        pilar = next((p for p in e.pilares if p.id == atual.pilar_id), None)
        dados = self.perguntar_impacto(atual, pilar.nome if pilar else "")
        if dados is None:
            return False
        campos = {k: getattr(dados, k) for k in ("protecao", "distancia", "angulo", "descricao")
                  if getattr(dados, k) != getattr(atual, k)}
        return not campos or self._executar_dominio(cm.alterar(e, ident, **campos))

    @staticmethod
    def _figura_no_ponto(planta, ponto, tipos=("Pilar", "Viga"), fora=()):
        """Figura do pavimento ativo (pilar ou viga) que contém o ponto; a menor, se houver mais de uma."""
        from estructo.geometria import poligonos as pg
        achadas = []
        for f in planta.figuras:
            if f.tipo not in tipos or f.camada != "ativo" or f.elemento_id in fora or not f.contornos:
                continue
            if any(len(c) >= 3 and pg.ponto_no_poligono(ponto, c) != pg.FORA for c in f.contornos):
                achadas.append((sum(abs(pg.area_assinada(c)) for c in f.contornos if len(c) >= 3), f))
        return min(achadas, key=lambda x: x[0])[1] if achadas else None

    def ajustar_face_nos_pontos(self, planta, ponto_viga, ponto_alvo) -> bool:
        """J.15k: o primeiro clique escolhe a viga e a face dela (a mais perto do clique); o segundo, o pilar ou a viga
        de referência e a face dele mais perto do clique. A viga anda até as faces ficarem alinhadas (Ctrl+Z volta)."""
        from estructo.modelo import comandos as cm
        from estructo.planta import aresta_mais_proxima
        e = planta.edificio
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None) if e is not None else None
        # a mesma regra do brilho da parte (J.15l3): a viga mais perto, até meia largura + 10 cm do eixo
        achado = self._viga_perto(pav, ponto_viga) if pav is not None else None
        if achado is None:
            self.statusBar().showMessage("Ajustar face: o primeiro clique precisa ser numa viga", 5000)
            return False
        viga_id = achado[0].id
        alvo = self._figura_no_ponto(planta, ponto_alvo, fora=(viga_id,))
        if alvo is None:
            self.statusBar().showMessage("Ajustar face: o segundo clique precisa ser num pilar ou noutra viga", 5000)
            return False
        aresta = aresta_mais_proxima(alvo.contornos, ponto_alvo)
        try:
            dif = cm.ajustar_face(e, viga_id, ponto_viga, aresta)
        except cm.ComandoRecusado as erro:
            self.statusBar().showMessage(f"Ajustar face: {erro}", 6000)
            return False
        if not self._executar_dominio(dif):
            return False
        self.statusBar().showMessage(dif.descricao, 4000)
        return True

    @staticmethod
    def _viga_perto(pav, ponto, fora=()):
        """(viga, posição no eixo) da viga mais perto do clique, até meia largura + 10 cm do eixo (como o furo)."""
        import math
        from estructo.modelo.elementos import ponto_na_viga, posicao_na_viga
        perto = []
        for v in pav.vigas:
            if len(v.pontos) < 2 or v.id in fora:
                continue
            s = posicao_na_viga(v, ponto)
            lugar = ponto_na_viga(v, s)
            if lugar is not None:
                perto.append((math.dist(lugar[0], ponto) - (v.b / 2 + abs(v.excentricidade)), v, s))
        perto = [x for x in perto if x[0] <= 0.10]
        if not perto:
            return None
        _d, viga, posicao = min(perto, key=lambda x: x[0])
        return viga, posicao

    def viga_x_viga_nos_pontos(self, planta, ponto1, ponto2) -> bool:
        """J.15o: Vigas › Viga × viga. O primeiro clique escolhe a viga 1 e a ponta mais perto; o segundo, a viga 2 e
        o trecho dela. A distância máxima vem do critério de fôrmas do edifício (50 cm por padrão)."""
        from estructo import criterios as cr
        from estructo.modelo import comandos as cm
        e, pav_id = planta.edificio, planta.pavimento_ativo
        pav = next((p for p in e.pavimentos if p.id == pav_id), None) if e is not None else None
        if pav is None:
            return False
        a = self._viga_perto(pav, ponto1)
        b = self._viga_perto(pav, ponto2, fora=(a[0].id,) if a else ())
        if a is None or b is None:
            self.statusBar().showMessage("Viga × viga: clique perto da ponta de uma viga e depois sobre a outra", 5000)
            return False
        dmax = cr.valor_efetivo("formas_viga_viga_distancia_maxima", self.projeto.criterios, e.norma,
                                edificio=e.id).valor
        try:
            dif = cm.viga_x_viga(e, a[0].id, ponto1, b[0].id, ponto2, dmax)
        except cm.ComandoRecusado as erro:
            self.statusBar().showMessage(f"Viga × viga: {erro}", 6000)
            return False
        if not self._executar_dominio(dif):
            return False
        self.statusBar().showMessage(dif.descricao, 4000)
        return True

    def dividir_viga_no_ponto(self, planta, ponto) -> bool:
        """J.15i: o clique escolhe a viga mais perto (como o furo) e o ponto do corte ao longo dela; o trecho depois do
        corte vira uma viga nova com o próximo título livre. Um Ctrl+Z junta de novo."""
        from estructo.modelo import comandos as cm
        from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
        e, pav_id = planta.edificio, planta.pavimento_ativo
        pav = next((p for p in e.pavimentos if p.id == pav_id), None) if e is not None else None
        if pav is None:
            return False
        achado = self._viga_perto(pav, ponto)
        if achado is None:
            self.statusBar().showMessage("Dividir viga: clique sobre uma viga", 5000)
            return False
        viga, posicao = achado
        usados = [v.nome for v in pav.vigas]
        nome = proximo_titulo(padrao_do_tipo(self.projeto.padroes_titulo, "Viga"), usados)
        from estructo.modelo.edicao_especial import dividir_uma_viga
        try:
            return self._executar_dominio(dividir_uma_viga(e, viga.id, posicao, nome))
        except cm.ComandoRecusado as erro:
            self.statusBar().showMessage(str(erro), 6000)
            return False

    def perguntar_revisao(self) -> str | None:
        """Número ou letra da revisão no meio da nuvem (pode ficar vazio); cancelado: None (gancho dos testes)."""
        texto, ok = QInputDialog.getText(self, "Nuvem de revisão", "Revisão (pode ficar vazio):",
                                         text=getattr(self, "_ultima_revisao", ""))
        if not ok:
            return None
        self._ultima_revisao = texto.strip()
        return self._ultima_revisao

    def _campos_da_chamada(self, anotacao: str) -> dict | None:
        """Texto e estilo da chamada pedidos antes do 1º clique (13/12/2026); a tag inteligente só leva o estilo (o texto
        vem do elemento clicado). Cancelado: None."""
        from estructo.desenho import estilos_anotacao as ea
        tipo = "Tag" if anotacao == "tag" else "Chamada"
        campos = dict(ea.campos_para_desenho(self.estilos_anotacao(), tipo))
        if anotacao == "tag_inteligente":
            campos.update(texto="", estilo="tag")
            return campos
        resposta = self.perguntar_chamada(tipo)
        if resposta is None:
            return None
        campos["texto"], campos["terminacao"], forma = resposta
        if tipo == "Tag":
            campos["forma_tag"] = forma
        return campos

    def perguntar_chamada(self, tipo: str) -> tuple[str, str, str] | None:
        """Texto (várias linhas), ponta da chamada e, na tag, a forma (gancho dos testes); cancelado: None."""
        from PySide6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QFormLayout, QPlainTextEdit
        from estructo.modelo import elementos as el
        anterior = dict(getattr(self, "_ultima_chamada", {}))
        estilo = self.estilos_anotacao().atual(tipo)       # pedido de 11/11/2026 09h20: a ponta e a forma do estilo
        anterior.update(terminacao=estilo.terminacao, forma_tag=estilo.forma_tag)
        dialogo = QDialog(self)
        dialogo.setWindowTitle("Tag" if tipo == "Tag" else "Texto com chamada")
        forma = QFormLayout(dialogo)
        texto = QPlainTextEdit(anterior.get(f"texto_{tipo}", ""))
        texto.setFixedHeight(90 if tipo == "Chamada" else 50)
        ponta = QComboBox()
        ponta.addItems(el.TERMINACOES_CHAMADA)
        ponta.setCurrentText(anterior.get("terminacao", el.TERMINACOES_CHAMADA[0]))
        forma.addRow("Texto:", texto)
        forma.addRow("Ponta da chamada:", ponta)
        figura = QComboBox()
        figura.addItems(el.FORMAS_TAG)
        figura.setCurrentText(anterior.get("forma_tag", el.FORMAS_TAG[0]))
        if tipo == "Tag":
            forma.addRow("Forma da tag:", figura)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(dialogo.accept)
        botoes.rejected.connect(dialogo.reject)
        forma.addRow(botoes)
        if dialogo.exec() != QDialog.DialogCode.Accepted or not texto.toPlainText().strip():
            return None
        self._ultima_chamada = {f"texto_{tipo}": texto.toPlainText(), "terminacao": ponta.currentText(),
                                "forma_tag": figura.currentText()}
        return texto.toPlainText(), ponta.currentText(), figura.currentText()

    def perguntar_inclinacao(self) -> tuple[str, float] | None:
        """Texto de cima e inclinação (%) do símbolo de inclinação (gancho para os testes)."""
        from PySide6.QtWidgets import QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout
        dialogo = QDialog(self)
        dialogo.setWindowTitle("Inclinação")
        forma = QFormLayout(dialogo)
        texto = QLineEdit(self._ultima_inclinacao[0])
        valor = QDoubleSpinBox()
        valor.setRange(-1000.0, 1000.0)
        valor.setDecimals(2)
        valor.setSuffix(" %")
        valor.setValue(self._ultima_inclinacao[1])
        forma.addRow("Texto de cima:", texto)
        forma.addRow("Inclinação (embaixo):", valor)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(dialogo.accept)
        botoes.rejected.connect(dialogo.reject)
        forma.addRow(botoes)
        if dialogo.exec() != QDialog.DialogCode.Accepted:
            return None
        self._ultima_inclinacao = (texto.text(), valor.value())
        return self._ultima_inclinacao

    _ultima_hachura: dict = {}

    def _hachuras_do_usuario(self, edificio=None):
        """As hachuras do usuário: as do edifício (template) ou, sem elas, o padrão do usuário ou as de fábrica."""
        from estructo.desenho import biblioteca_hachuras as bh
        from estructo_ui import preferencias as pref
        if edificio is None:
            planta = self._planta_de_trabalho()
            edificio = planta.edificio if planta is not None else None
        return (bh.do_edificio(edificio) if edificio is not None else None) or pref.ler_hachuras(self.configuracoes)

    def perguntar_hachura(self):
        """Os campos da hachura (padrão, escala, ângulo, cores, transparências, fundo e borda) pela janela, com as
        predefinidas do usuário (pedidos de 22/11/2026 21h01 a 21h05); gancho dos testes, que pode devolver a tupla
        (padrão, cor, opacidade, ...); cancelada: None. Repete a última."""
        from estructo_ui import preferencias as pref
        from estructo_ui.janelas.hachura import JanelaHachura
        from estructo.desenho import biblioteca_hachuras as bh
        planta = self._planta_de_trabalho()
        ed = planta.edificio if planta is not None else None
        lista = self._hachuras_do_usuario(ed)
        janela = JanelaHachura(self._ultima_hachura, lista, self)
        aceita = janela.exec()
        # 21h07: a lista do usuário fica no edifício (vai no template); gravar e apagar valem mesmo no Cancelar
        if ed is not None and janela.biblioteca != lista:
            ed.hachuras = bh.para_edificio(janela.biblioteca)
            if self.projeto is not None:
                self.projeto.registrar_alteracao()
        if janela.gravar_como_padrao:
            pref.gravar_hachuras(self.configuracoes, janela.biblioteca)
        if not aceita:
            return None
        self._ultima_hachura = janela.campos()
        return self._ultima_hachura

    _ultima_inclinacao = ("", 1.0)

    def iniciar_anotacao(self, anotacao: str) -> bool:
        """J.3h: Texto, Nível (planta ou vista), Inclinação e Nota gravados na planta (decisão de 09/11/2026 22h39)."""
        if anotacao in vol_ui.COMANDOS:                          # N.2b: a volumetria também se cria no 3D
            return self._iniciar_volumetria(anotacao)
        planta = self._planta_de_trabalho()
        if planta is None:
            self.statusBar().showMessage("Abra o modelador na planta para desenhar", 4000)
            return False
        if anotacao in ("hachura", "hachura_retangulo") and not planta.modo_plotagem:
            # pedido de 11/11/2026 19h27: só no modo fôrmas; 22/11/2026 20h48 («não estava funcionando»): em vez de
            # recusar com um aviso no rodapé, o comando entra no modo fôrmas e segue
            self.registro.executar("ver.plotagem")
            if not planta.modo_plotagem:
                self.statusBar().showMessage("Hachura: só no modo fôrmas (Ctrl+P)", 5000)
                return False
        if anotacao == "reservatorio" and not self._escolher_reservatorio(planta):
            return False
        campos_chamada = None
        if anotacao in ("chamada", "tag", "tag_inteligente"):
            # 13/12/2026 (Eng. Rodrigo): o texto é pedido antes do 1º clique, para a prévia mostrar a caixa do texto onde
            # ele vai ficar desde o 1º clique (como nos editores de documento)
            campos_chamada = self._campos_da_chamada(anotacao)
            if campos_chamada is None:
                return False
        planta.iniciar_anotacao(anotacao)
        planta.campos_chamada = campos_chamada
        if anotacao == "cota_continua":
            # 13/12/2026 (Eng. Rodrigo): a contínua segue a última cota feita, pedindo só os próximos pontos
            pav_id, cota_id = getattr(self, "_ultima_cota", ("", ""))
            planta.continuar_cota(cota_id if pav_id == planta.pavimento_ativo else "")
        self._ultimo_comando = {"nivel_laje": "lajes.nivel", "tipo_vazio": "lajes.tipo_vazio", "furo_viga": "vigas.furos", "consolo": "vigas.consolo", "dividir_viga": "vigas.dividir",
                                "carga_pontual": "modelagem.carga_pontual", "cobertura": "cargas.plano_cobertura",
                                "impacto_pilar": "cargas.impacto", "empuxo": "cargas.empuxo", "parede_laje": "cargas.parede_laje",
                                "carga_viga": "cargas.linear_viga", "carga_regiao": "cargas.area_regiao",
                                "adicional_laje": "cargas.adicional_laje", "reservatorio": "cargas.reservatorio",
                                "reservatorio_concreto": "piscinas.reservatorio",
                 "ajustar_face": "vigas.ajustar_face", "viga_viga": "vigas.viga_viga", **vol_ui.COMANDOS}.get(anotacao,
                                                                                         f"desenho.{anotacao}")
        nome, dica = ANOTACOES_DESENHO[anotacao]
        self.statusBar().showMessage(f"{nome}: {dica}", 6000)
        return True

    def _iniciar_volumetria(self, comando: str) -> bool:
        """N.2/N.2b: o sólido se cria na planta ou no 3D; o que concluir primeiro encerra o comando nos dois."""
        if not vol_ui.preparar(self, comando):                   # N.4c2: o paramétrico escolhe na biblioteca antes
            return False
        planta = self._planta_de_trabalho()
        vistas = [v for v in self._vistas_3d() if v.cena.edificio is not None]
        if planta is None and not vistas:
            self.statusBar().showMessage("Abra o modelador ou a vista 3D para criar o sólido", 4000)
            return False
        if planta is not None:
            planta.iniciar_anotacao(comando)
        ativa = (lambda p=planta, c=comando: p.comando == c) if planta is not None else None
        vol_ui.iniciar_no_3d(vistas, comando, ativa, self._volumetria_do_3d)
        self._ultimo_comando = vol_ui.COMANDOS[comando]
        nome, dica = ANOTACOES_DESENHO[comando]
        self.statusBar().showMessage(f"{nome}: {dica}", 6000)
        return True

    def _volumetria_do_3d(self, vista, tipo: str, pontos) -> bool:
        """N.2b: cliques no 3D pediram o sólido: cria pelo comando de domínio e volta ao Selecionar."""
        from estructo.modelo import volumetria as vol
        try:
            dif = (vol_ui.trelica_pelo_3d(self, vista.cena.edificio, pontos) if tipo == vol.TRELICA      # N.7b
                   else vol.criar_pelo_3d(vista.cena.edificio, tipo, pontos))
        except ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            dif = None
        feito = dif is not None and self._executar_dominio(dif)
        for v in self._vistas_3d():
            v.encerrar_volumetria()
        planta = self._planta_de_trabalho()
        if planta is not None and planta.comando in vol_ui.COMANDOS:
            planta.ativar_selecionar()
        return feito

    def abrir_malha_eixos(self, origem) -> dict | None:
        """Gancho para os testes: a janela da malha; cancelada: None."""
        from estructo_ui.janelas.malha_eixos import JanelaMalhaEixos
        janela = JanelaMalhaEixos(origem, self)
        return janela.pedido() if janela.exec() == JanelaMalhaEixos.DialogCode.Accepted else None

    @staticmethod
    def _centros_dos_pilares(planta, edificio, todo_edificio: bool = False) -> list:
        """Pedido de 21/11/2026: centros (centroide da seção) dos pilares da planta de trabalho, para os eixos pelos
        pilares; `todo_edificio` (ou sem planta): todos os lances de todos os pilares."""
        from estructo.geometria import poligonos as pg
        from estructo.geometria.solidos import contorno_do_pilar
        pav_id = getattr(planta, "pavimento_ativo", None) if planta is not None and not todo_edificio else None
        centros = []
        for p in edificio.pilares:
            from estructo.modelo.elementos import lance_no_nivel
            lances = [lance_no_nivel(edificio, p, pav_id, preferir="chega")] if pav_id else list(p.lances)
            for lance in lances:
                if lance is None:
                    continue
                try:
                    q = pg.centroide(list(contorno_do_pilar(p, lance)))
                except (ValueError, ZeroDivisionError):
                    q = (p.x, p.y)
                if all(abs(q[0] - c[0]) > 1e-6 or abs(q[1] - c[1]) > 1e-6 for c in centros):
                    centros.append(q)
        return centros

    def perguntar_eixos_pelos_pilares(self, n_pilares: int) -> dict | None:
        """Gancho para os testes: a configuração prévia dos eixos pelos pilares; cancelada: None."""
        from estructo_ui.janelas.eixos_pilares import JanelaEixosPelosPilares
        janela = JanelaEixosPelosPilares(n_pilares, self)
        return janela.pedido() if janela.exec() == JanelaEixosPelosPilares.DialogCode.Accepted else None

    def eixos_pelos_pilares(self) -> bool:
        """Pedido do Eng. Rodrigo (21/11/2026): malha de eixos sobre os pilares existentes, com configuração prévia
        (distância máxima para criar um eixo novo, rótulos, ângulo) e cotagem entre eixos e acumulada na planta de
        trabalho. Um Ctrl+Z desfaz tudo (eixos e cotas numa diferença só)."""
        from estructo.desenho import cotas_eixos as ce
        from estructo.desenho.cotas import PREFIXO_COTA
        from estructo.geometria import malha_eixos as me
        from estructo.modelo import DesenhoPlanta, Eixo
        from estructo.modelo import comandos as cm
        from estructo.modelo.elementos import _novo_id as el_novo_id
        planta = self._planta_de_trabalho()
        e = planta.edificio if planta is not None else None
        if e is None:
            self.statusBar().showMessage("Abra o modelador para criar os eixos pelos pilares", 4000)
            return False
        pedido = self.perguntar_eixos_pelos_pilares(len(self._centros_dos_pilares(planta, e)))
        if pedido is None:
            return False
        centros = self._centros_dos_pilares(planta, e)
        if not centros:
            self.statusBar().showMessage("Nenhum pilar para gerar os eixos", 4000)
            return False
        origem, ex, ey = me.malha_pelos_pontos(centros, pedido["distancia_maxima"], pedido["angulo"])
        n_x = len(ex) + 1
        grupo_x, grupo_y = el_novo_id(), el_novo_id()
        outras = [] if pedido.get("todas_plantas", True) else \
            sorted(p.id for p in e.pavimentos if p.id != planta.pavimento_ativo)
        eixos = [Eixo(nome, pontos=[a, b], grupo=grupo_x if k < n_x else grupo_y, ocultos=list(outras),
                      orientacao="" if pedido["angulo"] else ("Vertical" if k < n_x else "Horizontal"))
                 for k, (nome, a, b) in enumerate(me.malha(origem, ex, ey, pedido["angulo"], pedido["extensao"],
                                                           pedido["primeiro_x"], pedido["primeiro_y"]))]
        repetidos = sorted({x.nome for x in eixos} & {x.nome for x in e.eixos})
        if repetidos:
            self.statusBar().showMessage(f"Já existem eixos com os nomes {', '.join(repetidos)}: escolha outros "
                                         "rótulos iniciais", 8000)
            return False
        criados = [cm.Entrada(x.id, "Eixo", "", len(e.eixos) + k, x) for k, x in enumerate(eixos)]
        plantas = [p for p in e.pavimentos if p.id == planta.pavimento_ativo or not outras]
        for pav in (plantas if (pedido["cadeia"] or pedido["acumulada"]) else []):
            usados = {d.nome for d in pav.desenhos}
            base = len(pav.desenhos)
            n, cadeias = 1, {}
            for c in ce.cotas_dos_eixos(eixos, cadeia=pedido["cadeia"], acumulada=pedido["acumulada"],
                                        metros_por_mm=planta._mm_vista(1.0)):
                while f"{PREFIXO_COTA}{n}" in usados:
                    n += 1
                usados.add(f"{PREFIXO_COTA}{n}")
                extra = {"modo_cota": "acumulada"} if c.acumulada else \
                    {"cadeia": cadeias.setdefault(c.orientacao, el_novo_id())}
                d = DesenhoPlanta("Cota linear", f"{PREFIXO_COTA}{n}", pontos=list(c.pontos), estilo="planta",
                                  orientacao=c.orientacao, ancoras=list(c.ancoras), **extra)
                criados.append(cm.Entrada(d.id, "DesenhoPlanta", pav.id, base, d))
                base += 1
        return self._executar_dominio(cm.Diferenca(f"Eixos pelos pilares ({len(eixos)} eixos)", e.id,
                                                   criados=tuple(criados)))

    def malha_de_eixos(self) -> bool:
        """J.3i: eixos de locação do edifício em malha (espaçamentos em X e Y); um Ctrl+Z desfaz a malha toda.
        Nome que já existe no edifício recusa a malha (o Eng. Rodrigo escolhe o primeiro nome)."""
        from estructo.geometria import malha_eixos as me
        from estructo.modelo import Eixo
        from estructo.modelo import comandos as cm
        from estructo.modelo.elementos import _novo_id as el_novo_id
        planta = self._planta_de_trabalho()
        e = planta.edificio if planta is not None else self._edificio_selecionado() if self.projeto else None
        if e is None:
            self.statusBar().showMessage("Abra um edifício para criar a malha de eixos", 4000)
            return False
        pedido = self.abrir_malha_eixos((0.0, 0.0))
        if pedido is None:
            return False
        # pedido de 11/11/2026 18h25: cada direção da malha é um grupo (mover um eixo move os do mesmo alinhamento)
        n_x = len(pedido.get("espacos_x") or ()) + 1
        grupo_x, grupo_y = el_novo_id(), el_novo_id()
        eixos = [Eixo(nome, pontos=[a, b], grupo=grupo_x if k < n_x else grupo_y)
                 for k, (nome, a, b) in enumerate(me.malha(**pedido))]
        repetidos = sorted({x.nome for x in eixos} & {x.nome for x in e.eixos})
        if repetidos:
            self.statusBar().showMessage(f"Já existem eixos com os nomes {', '.join(repetidos)}: escolha outros "
                                         "nomes iniciais", 8000)
            return False
        criados = tuple(cm.Entrada(x.id, "Eixo", "", len(e.eixos) + k, x) for k, x in enumerate(eixos))
        return self._executar_dominio(cm.Diferenca(f"Malha de {len(eixos)} eixos", e.id, criados=criados))

    def classificar_vazio(self, planta, ponto) -> bool:
        """D-2391 (20/12/2026, Eng. Rodrigo): clique num vazio (painel fechado por vigas e sem laje) e escolha o nome
        (FOSSO DO ELEVADOR, SHAFT, D.E., D.V., SHAFT ELÉTRICA, SHAFT HIDRÁULICA, ou outro digitado), «Não é vazio» (sai
        sem o X na emissão: contrapiso, piso sobre o solo) ou «Sem tipo» (X sem nome). Ctrl+Z desfaz."""
        from estructo import planta as pl
        from estructo_ui.desfazer import AlterarValor
        if not self._licenca_permite_edicao():
            return False
        pav = next((p for p in planta.edificio.pavimentos if p.id == planta.pavimento_ativo), None)
        contorno = next((c for c in pl.vazios(planta.figuras) if pl._dentro(tuple(ponto), c)), None)
        if pav is None or contorno is None:
            self.statusBar().showMessage("Tipo do vazio: clique dentro de um vazio (painel entre vigas, sem laje)", 5000)
            return False
        atual = pl.tipo_do_vazio(contorno, pav.pisos_sobre_solo, pav.tipos_vazios)
        tipo = self._escolher_tipo_vazio(atual)
        if tipo is None or tipo == atual:
            return False
        novo = pl.classificar_vazio(contorno, pl.centro_do_vazio(contorno), tipo, pav.pisos_sobre_solo,
                                    pav.tipos_vazios)

        def escrever(valor, pav=pav):
            pav.pisos_sobre_solo, pav.tipos_vazios = list(valor[0]), list(valor[1])
            if self.projeto is not None:
                self.projeto.registrar_alteracao()
            for p in self._plantas():
                p.redesenhar()
        texto = tipo or "sem tipo"
        self.pilha_desfazer.push(AlterarValor(f"Vazio: {texto}", f"vazios:{pav.id}",
                                              lambda pav=pav: (list(pav.pisos_sobre_solo), list(pav.tipos_vazios)),
                                              escrever, novo))
        self.statusBar().showMessage(f"Vazio marcado: {texto}", 4000)
        return True

    def _escolher_tipo_vazio(self, atual: str) -> str | None:
        """O menu do Tipo do vazio no cursor: os nomes do escritório, «Outro nome…», «Não é vazio» e «Sem tipo»."""
        from PySide6.QtGui import QCursor
        from PySide6.QtWidgets import QMenu
        from estructo import planta as pl
        menu = QMenu(self)
        acoes = {}
        for nome in pl.NOMES_VAZIO:
            a = menu.addAction(nome)
            a.setCheckable(True)
            a.setChecked(nome == atual)
            acoes[a] = nome
        outro = menu.addAction("Outro nome…")
        menu.addSeparator()
        nao = menu.addAction(f"{pl.NAO_E_VAZIO} (sem o X na emissão)")
        nao.setCheckable(True)
        nao.setChecked(atual == pl.NAO_E_VAZIO)
        acoes[nao] = pl.NAO_E_VAZIO
        sem = menu.addAction("Sem tipo (X sem nome)")
        acoes[sem] = ""
        escolha = menu.exec(QCursor.pos())
        if escolha is None:
            return None
        if escolha is outro:
            texto, ok = QInputDialog.getText(self, "Tipo do vazio", "Nome do vazio:", QLineEdit.EchoMode.Normal,
                                             atual if atual not in ("", pl.NAO_E_VAZIO) else "")
            return texto.strip().upper() if ok and texto.strip() else None
        return acoes.get(escolha)

    def _criar_desenho(self, planta, tipo: str, estilo: str, pontos) -> bool:
        from estructo.modelo import DesenhoPlanta
        from estructo.modelo import comandos as cm
        e, pav_id = planta.edificio, planta.pavimento_ativo
        from estructo_ui import comandos_modelador as cmod
        if tipo in cmod.TIPOS_PEDIDOS:                           # Ver e modelador (thread «Interface e funções»)
            return self.comandos_modelador.pedido(planta, tipo, estilo, pontos)
        if tipo == "Detalhe":                                    # J.20: o detalhe típico escolhido na janela
            return self._inserir_detalhe(planta, tuple(pontos[0]))
        if tipo == "TipoVazio" and e is not None:                # D-2391: nome do vazio ou «Não é vazio»
            return self.classificar_vazio(planta, tuple(pontos[0]))
        if tipo == "NivelLaje" and e is not None:                # marca de nível da laje (10/11/2026)
            return self.adicionar_marca_nivel(planta, tuple(pontos[0]))
        if tipo == "FuroViga" and e is not None:                 # J.3b
            return self.criar_furo_viga(planta, tuple(pontos[0]))
        if tipo == "Consolo" and e is not None:                 # P.12e1c
            return self.criar_consolo(planta, tuple(pontos[0]))
        if tipo == "CargaPontual" and e is not None:             # D-461
            return self.criar_carga_pontual(planta, tuple(pontos[0]))
        if tipo == "ParedeLaje" and e is not None:               # D-467
            return self.criar_parede_laje(planta, [tuple(q) for q in pontos])
        if tipo == "CargaViga" and e is not None:                # D-467
            return self.criar_carga_viga(planta, tuple(pontos[0]), tuple(pontos[1]))
        if tipo == "CargaRegiao" and e is not None:              # D-468
            return self.criar_carga_regiao(planta, [tuple(q) for q in pontos])
        if tipo == "AdicionalLaje" and e is not None:            # D-468
            return self.criar_adicional_laje(planta, tuple(pontos[0]))
        if tipo == "CargaReservatorio" and e is not None:        # D-470
            return self.criar_reservatorio(planta, tuple(pontos[0]))
        if tipo == "ReservatorioConcreto" and e is not None:     # RS.4
            return self.criar_reservatorio_concreto(planta, tuple(pontos[0]))
        if tipo == "ImpactoPilar" and e is not None:             # D-465
            return self.criar_impacto(planta, tuple(pontos[0]))
        if tipo == "CargaEmpuxo" and e is not None:              # EMP.3 (D-2274)
            return self.criar_empuxo(planta, tuple(pontos[0]), tuple(pontos[1]))
        if tipo == "CargaCobertura" and e is not None:           # D-464
            return self.criar_cobertura(planta, tuple(pontos[0]), tuple(pontos[1]))
        if tipo == "Volumetria" and e is not None:               # N.2: sólido de volumetria pelo comando de domínio
            try:
                dif = (vol_ui.trelica_por_pontos(self, e, pav_id, *pontos[:2]) if estilo == "Treliça"    # N.7b
                       else vol_ui.criar_pela_planta(e, pav_id, estilo, pontos))
            except ComandoRecusado as recusa:
                self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
                return False
            return dif is not None and self._executar_dominio(dif)
        if tipo == "DividirViga" and e is not None:              # J.15i
            return self.dividir_viga_no_ponto(planta, tuple(pontos[0]))
        if tipo == "VigaViga" and e is not None:                 # J.15o
            return self.viga_x_viga_nos_pontos(planta, tuple(pontos[0]), tuple(pontos[1]))
        if tipo == "AjustarFace" and e is not None:              # J.15k
            return self.ajustar_face_nos_pontos(planta, tuple(pontos[0]), tuple(pontos[1]))
        if tipo == "Eixo" and e is not None:                     # J.3i: um eixo por dois pontos
            from estructo.geometria.malha_eixos import proximo_nome
            from estructo.modelo import Eixo
            usados = {x.nome for x in e.eixos}
            nome = proximo_nome(e.eixos[-1].nome) if e.eixos else "1"
            while nome in usados:
                nome = proximo_nome(nome)
            (x0, y0), (x1, y1) = (tuple(q) for q in pontos[:2])
            if estilo == "Horizontal":                    # pedido de 11/11/2026 09h04
                y1 = y0
            elif estilo == "Vertical":
                x1 = x0
            orientacao = estilo if estilo in ("Horizontal", "Vertical", "Inclinado") else ""
            return self._executar_dominio(cm.criar(e, Eixo(nome, pontos=[(x0, y0), (x1, y1)],
                                                           orientacao=orientacao)))
        pav = next((p for p in e.pavimentos if p.id == pav_id), None) if e is not None else None
        if pav is None:
            return False
        if tipo == "TagInteligente":                             # CD.2 (05/12/2026): a tag comum a todos os editores
            return self.criar_tag_inteligente(e, pav, [tuple(q) for q in pontos])
        campos, em_todos = {}, False
        if tipo in ("Texto", "Nota"):
            # 20/12/2026 (Eng. Rodrigo): como no AutoCAD, o clique primeiro e o texto digitado ali mesmo, numa caixa
            # transparente na tela (`desenho2d.texto_na_tela`); a altura é a do estilo em uso
            from estructo import planta as pl
            from estructo.desenho import estilos_anotacao as ea
            altura = ea.campos_para_desenho(self.estilos_anotacao(e), tipo).get("altura_texto") or \
                DesenhoPlanta.__dataclass_fields__["altura_texto"].default
            self._texto_no_ponto = (planta.canvas, tuple(pontos[0]),
                                    pl.altura_no_modelo(float(altura), planta.escala_vista), planta.cor_do_marcador())
            try:
                texto = self.perguntar_texto(tipo)
            finally:
                self._texto_no_ponto = None
            if texto is None:
                return False
            campos["texto"] = texto
        elif tipo == "Inclinação":
            resposta = self.perguntar_inclinacao()
            if resposta is None:
                return False
            campos["texto"], campos["inclinacao"] = resposta
        elif tipo == "Título":                                   # pedido de 10/11/2026 04h59
            # G.18 (05/12/2026): o título vai, por padrão, a todas as plantas na mesma posição; o campo {PAVIMENTO}
            # sai com o nome de cada uma
            from estructo.modelo.titulos_planta import TEXTO_AUTOMATICO
            resposta = self.perguntar_titulo("Título da planta", TEXTO_AUTOMATICO, True)
            if resposta is None:
                return False
            campos["texto"], em_todos = resposta                # a altura (8 mm no Padrão) vem do estilo
        elif tipo == "Hachura":                                  # pedido de 11/11/2026 19h27
            resposta = self.perguntar_hachura()
            if resposta is None:
                return False
            if not isinstance(resposta, dict):
                resposta = dict(zip(("padrao_hachura", "cor", "opacidade", "escala_hachura", "angulo_hachura",
                                     "fundo_hachura", "opacidade_fundo"), resposta))
            campos.update({"opacidade": 1.0, **resposta})    # sem transparência dada: opaca (a 0,45 é da nota)
            estilo = "planta"
        elif tipo == "Nuvem":                                    # pedido de 05h00: o número da revisão no meio
            texto = self.perguntar_revisao()
            if texto is None:
                return False
            campos.update(texto=texto, altura_texto=ALTURA_REVISAO_MM)
        elif tipo in ("Chamada", "Tag"):                         # pedidos de 05h00 e 05h01
            pedidos = getattr(planta, "campos_chamada", None)      # 13/12/2026: pedidos antes do 1º clique
            if pedidos and str(pedidos.get("texto", "")).strip():
                campos.update({k: pedidos[k] for k in ("texto", "terminacao", "forma_tag") if k in pedidos})
            else:
                resposta = self.perguntar_chamada(tipo)
                if resposta is None:
                    return False
                campos["texto"], campos["terminacao"], forma = resposta
                if tipo == "Tag":
                    campos["forma_tag"] = forma
        elif tipo.startswith("Cota "):                         # 11/11/2026: estilo = orientação da linear
            from estructo.desenho import cotas as ct
            pontos = [tuple(q) for q in pontos]
            if tipo == "Cota linear" and not estilo:
                estilo = ct.orientacao_linear(*pontos)
            if planta.geometria_da_cota(tipo, pontos, estilo) is None:
                self.statusBar().showMessage(f"{tipo}: os pontos não definem a medida", 4000)
                return False
            ancoras = []
            if self.cota_parametrica:                         # amarra os pontos medidos aos vértices
                mapa = planta.mapa_de_ancoras()
                ancoras = [ct.ancora_no_ponto(mapa, q) for q in pontos[:ct.MEDIDOS_COTA[tipo]]]
                if not any(ancoras):
                    ancoras = []
            campos.update(orientacao=estilo if tipo == "Cota linear" else "", ancoras=ancoras)
            if planta.comando == "cota_continua":             # J.15g1: os elos levam o mesmo identificador
                if not planta.cadeia_cota_id:
                    import uuid
                    planta.cadeia_cota_id = uuid.uuid4().hex
                campos["cadeia"] = planta.cadeia_cota_id
            estilo = "planta"
        from estructo.desenho import estilos_anotacao as ea
        if tipo in ea.TIPOS:                                    # pedido de 11/11/2026 09h20: o estilo em uso
            campos = {**ea.campos_para_desenho(self.estilos_anotacao(e), tipo), **campos}
        prefixo = PREFIXO_DESENHO[tipo]
        usados = {d.nome for d in pav.desenhos}
        n = 1
        while f"{prefixo}{n}" in usados:
            n += 1
        desenho = DesenhoPlanta(tipo, f"{prefixo}{n}", pontos=[tuple(q) for q in pontos], estilo=estilo, **campos)
        if tipo == "Título" and em_todos:                       # G.18: uma instância em cada planta
            from estructo.modelo import titulos_planta as tp
            return self._executar_dominio(tp.criar_em_todos(e, pav_id, desenho))
        dif = cm.criar(e, desenho, pav_id)
        mae = getattr(planta, "cota_mae", "") if planta.comando == "cota_continua" else ""
        if mae and campos.get("cadeia"):
            # 13/12/2026 (Eng. Rodrigo): a contínua seguiu uma cota solta; o 1º elo a põe na mesma cadeia (um Ctrl+Z
            # desfaz os dois)
            try:
                ligar = cm.alterar(e, mae, cadeia=campos["cadeia"])
                dif = cm.Diferenca(dif.descricao, dif.edificio_id, dif.criados, ligar.alterados, dif.apagados)
            except cm.ComandoRecusado:
                pass
        ok = self._executar_dominio(dif)
        if ok and tipo in ("Cota linear", "Cota alinhada"):
            self._ultima_cota = (pav_id, desenho.id)            # 13/12/2026: de onde a cota contínua segue
            if mae:
                planta.cota_mae = ""
        return ok

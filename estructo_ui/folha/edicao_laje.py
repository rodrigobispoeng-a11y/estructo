"""Grupos «Visualizar» e «Faixas» do editor de armaduras de lajes (pedidos do Eng. Rodrigo, 22/11/2026, como o editor
de lajes do TQS): ligar e desligar armaduras (vigotas na treliçada), faixas de esforços e diagramas da grelha, na
direção das barras escolhida, e editar as faixas sobre a planta (explodir, juntar, cortar, restaurar, propriedades).

Só vista para as armaduras, faixas e diagramas (`lajes.visualizar`). A edição das faixas é comando de domínio no modelo
(`lajes.edicao_faixas.comando`, com desfazer na janela principal), o mesmo da janela «Faixas de esforços»."""
from __future__ import annotations


class EdicaoLaje:
    """Mixin do editor (precisa de `self.vista`, `self.edificio`, `self.mensagem`, `self.ribbon`)."""

    def _iniciar_laje(self) -> None:
        from estructo.lajes import visualizar as lv
        # faixas positivas ou negativas em cada direção (22/11/2026); de início, as da face da planta
        self._laje_estado = {"armaduras": True, "faixas": False, "diagramas": False, "direcao": "x", "extremos": False,
                             "tipo": lv.face_do_documento(self.vista.doc)}
        self._laje_cache = {}                # "grelha" → ProcessamentoGrelha; "lajes" → ProcessamentoLajes
        self._faixa_modo = ""                # "", explodir, juntar, cortar, cortar2, restaurar, propriedades
        self._faixas_escolhidas = []
        self.vista.captura_clique = self._clique_faixa
        self.vista.capturaLargada.connect(self._largar_faixa)
        self._marcar_botoes_laje()

    def acoes_laje(self) -> dict:
        return {"ver_armaduras": self.alternar_armaduras, "ver_faixas": self.alternar_faixas,
                "ver_diagramas": self.alternar_diagramas, "maximo_minimo": self.alternar_extremos,
                "momentos_positivos": lambda: self.escolher_tipo("M+"),
                "momentos_negativos": lambda: self.escolher_tipo("M-"),
                "direcao_x": lambda: self.escolher_direcao("x"), "direcao_y": lambda: self.escolher_direcao("y"),
                **{f: (lambda f=f: self.ferramenta_faixa(f)) for f in
                   ("explodir_faixa", "juntar_faixas", "cortar_faixa", "restaurar_faixas", "propriedades_faixa")},
                "puncao_pilar": self.ferramenta_puncao}

    # --- estado dos botões
    def _marcar_botoes_laje(self) -> None:
        e = self._laje_estado
        for local, ligado in (("ver_armaduras", e["armaduras"]), ("ver_faixas", e["faixas"]),
                              ("ver_diagramas", e["diagramas"]), ("maximo_minimo", e.get("extremos", False)),
                              ("momentos_positivos", e["tipo"] == "M+"),
                              ("momentos_negativos", e["tipo"] == "M-"), ("direcao_x", e["direcao"] == "x"),
                              ("direcao_y", e["direcao"] == "y")):
            b = self.ribbon.botoes.get(f"editor.{local}")
            if b is not None:
                b.setCheckable(True)
                b.setChecked(ligado)

    # --- processamento (fora da linha da interface, com espera)
    def _pavimento_laje(self):
        from estructo_ui.folha.editor_documento import elementos_da_grelha, pavimento_dos_elementos
        if getattr(self, "edificio", None) is None:
            return None
        pid = pavimento_dos_elementos(self.edificio, elementos_da_grelha(self.vista.doc))
        return next((p for p in self.edificio.pavimentos if p.id == pid), None)

    def _esperar(self, texto: str, funcao):
        """`funcao()` fora da linha da interface, com janela modal e sem coleta de lixo naquela linha (estabilidade,
        28/11/2026: era um ThreadPoolExecutor com processEvents e a janela de espera não modal)."""
        from estructo_ui.janelas import em_segundo_plano
        return em_segundo_plano.executar(funcao, texto, self)

    def _grelha_do_global(self, pavimento_id: str):
        """RR.1 (15/12/2026, OBRA-3): a grelha do pavimento resolvida pelo último global (da sessão ou guardada
        em disco, GD.9), com o modelo igual ao do fim dele (`_grelhas_do_global` da janela principal confere as
        assinaturas, D-16); None sem ela, e a grelha se resolve como antes. O Diagrama do detalhamento de lajes
        resolvia a grelha de novo logo depois do global. É a mesma grelha de que saíram os textos das lajes (GD.5)."""
        from estructo_ui import resultado_do_global as rg       # RR.10: a mesma busca das janelas de consulta
        return rg.grelha_do_global(self.projeto, self.edificio, pavimento_id, self)

    def processamento_lajes(self):
        """(grelha resolvida, ProcessamentoLajes) do pavimento do detalhe; None com a mensagem se não dá."""
        from estructo.lajes import processamento as lp
        from estructo.vigas import processamento as vp
        pav = self._pavimento_laje()
        projeto = getattr(self, "projeto", None)
        if pav is None or projeto is None:
            self.mensagem.setText("As lajes do detalhe não estão mais no modelo")
            return None
        if "lajes" not in self._laje_cache:
            do_global = self._grelha_do_global(pav.id)

            def calcular():
                g = do_global if do_global is not None else vp.resolver_grelha(projeto, self.edificio, pav.id)
                return g, lp.processar_pavimento(projeto, self.edificio, pav.id, proc=g)
            texto = (f"Montando os diagramas de {pav.nome}…" if do_global is not None
                     else f"Resolvendo a grelha de {pav.nome}…")
            try:
                self._laje_cache["grelha"], self._laje_cache["lajes"] = self._esperar(texto, calcular)
            except Exception as erro:      # grelha que não monta: a mensagem do solver vai para a barra
                self.mensagem.setText(f"Grelha do pavimento não resolvida: {str(erro)[:160]}")
                return None
        return self._laje_cache["grelha"], self._laje_cache["lajes"]

    @staticmethod
    def _unidade():
        from estructo_ui.janelas.faixas_lajes import _m, _um
        return _m, _um()

    # --- Visualizar
    def alternar_armaduras(self) -> None:
        from estructo.lajes import visualizar as lv
        e = self._laje_estado
        e["armaduras"] = not e["armaduras"]
        doc = self.vista.doc
        self.vista.ocultar_objetos(None if e["armaduras"] else (lambda o: lv.e_armadura(doc, o)))
        self._marcar_botoes_laje()

    def alternar_faixas(self) -> None:
        self._laje_estado["faixas"] = not self._laje_estado["faixas"]
        self.redesenhar_faixas()

    def alternar_extremos(self) -> None:
        """«Máximo/mínimo» (pedido do Eng. Rodrigo, 23/11/2026): só o máximo e o mínimo de cada alinhamento de barras
        da grelha; liga os diagramas se estavam desligados."""
        self._laje_estado["extremos"] = not self._laje_estado.get("extremos", False)
        if self._laje_estado["extremos"]:
            self._laje_estado["diagramas"] = True
        self.redesenhar_diagramas()

    def alternar_diagramas(self) -> None:
        self._laje_estado["diagramas"] = not self._laje_estado["diagramas"]
        self.redesenhar_diagramas()

    def escolher_direcao(self, d: str) -> None:
        self._laje_estado["direcao"] = d
        self.redesenhar_faixas()
        self.redesenhar_diagramas()

    def escolher_tipo(self, tipo: str) -> None:
        """Faixas de momentos positivos ou negativos (liga as faixas se estavam desligadas)."""
        self._laje_estado["tipo"] = tipo
        self._laje_estado["faixas"] = True
        self.redesenhar_faixas()

    def planta_trocada(self) -> None:
        """Outra planta na mesma janela: as faixas passam à face dela (positivas ou negativas), como ao abrir, e o que
        estava desligado continua desligado."""
        from estructo.lajes import visualizar as lv
        e, doc = self._laje_estado, self.vista.doc
        e["tipo"] = lv.face_do_documento(doc)
        if not e["armaduras"]:                             # o filtro olha o documento: o de antes não serve
            self.vista.ocultar_objetos(lambda o: lv.e_armadura(doc, o))
        self.redesenhar_faixas()

    def redesenhar_faixas(self) -> None:
        from estructo.lajes import processamento as lp
        from estructo.lajes import visualizar as lv
        self._marcar_botoes_laje()
        self._faixas = None
        if not self._laje_estado["faixas"]:
            self.vista.mostrar_sobreposicao("faixas", None)
            return
        r = self.processamento_lajes()
        if r is None:
            self._laje_estado["faixas"] = False
            self._marcar_botoes_laje()
            return
        pav = self._pavimento_laje()
        malha = float(lp._crit(self.projeto, self.edificio, "grelha_espacamento_macica", pav.id))
        conv, un = self._unidade()
        s = lv.faixas(self.edificio, pav, r[1], self._laje_estado["tipo"], self._laje_estado["direcao"],
                      malha, conv, un)
        self._faixas = s.cena
        self.vista.mostrar_sobreposicao("faixas", s)
        self._realcar_escolhidas()

    def redesenhar_diagramas(self) -> None:
        from estructo.lajes import visualizar as lv
        from estructo_ui.folha.editor_documento import elementos_da_grelha
        self._marcar_botoes_laje()
        if not self._laje_estado["diagramas"]:
            self.vista.mostrar_sobreposicao("diagramas", None)
            return
        r = self.processamento_lajes()
        if r is None:
            self._laje_estado["diagramas"] = False
            self._marcar_botoes_laje()
            return
        conv, un = self._unidade()
        d = self._laje_estado["direcao"]
        ext = self._laje_estado.get("extremos", False)
        s = self._esperar("Momentos nas barras da grelha…",
                          lambda: lv.diagramas(r[0], elementos_da_grelha(self.vista.doc), d, conv, un, ext))
        self.vista.mostrar_sobreposicao("diagramas", s)
        self.mensagem.setText(f"Diagramas de momento fletor das barras em {d} ({un}/m, envoltória de ELU): "
                              "vermelho negativo, ciano positivo")

    # --- Faixas (edição)
    def ferramenta_faixa(self, nome: str) -> None:
        if not self._laje_estado["faixas"]:
            self._laje_estado["faixas"] = True
            self.redesenhar_faixas()
            if not self._laje_estado["faixas"]:
                return
        self.vista.ativar_selecionar()
        self._faixa_modo = nome
        self._faixas_escolhidas = []
        self._realcar_escolhidas()
        dicas = {"explodir_faixa": "Explodir: clique na faixa (as faixas agrupadas voltam a ser uma por alinhamento)",
                 "juntar_faixas": "Juntar faixas: clique nas faixas; clique fora de faixa conclui",
                 "cortar_faixa": "Cortar faixa: clique na faixa",
                 "restaurar_faixas": "Restaurar: clique na faixa editada (volta às automáticas da laje)",
                 "propriedades_faixa": "Propriedades: clique na faixa"}
        self.mensagem.setText(dicas[nome])

    def _largar_faixa(self) -> None:
        """Outro comando, Esc, Selecionar ou troca de planta: a ferramenta de faixa ou de punção não fica esperando."""
        if self._faixa_modo:
            self._faixa_modo, self._faixas_escolhidas = "", []
            self._realcar_escolhidas()
            self.mensagem.clear()

    def _realcar_escolhidas(self) -> None:
        from estructo.lajes.visualizar import Sobreposicao
        s = Sobreposicao()
        for r in self._faixas_escolhidas:
            x0, y0, x1, y1 = r.retangulo
            s.linhas.append(([(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)], "#FFFF00"))
        self.vista.mostrar_sobreposicao("faixas_escolhidas", s if s.linhas else None)

    def _clique_faixa(self, ponto, _somar: bool) -> bool:
        """Clique na vista com uma ferramenta de faixa ativa: escolhe a faixa sob o ponto e executa."""
        from estructo.lajes import planta_faixas as pf
        modo = self._faixa_modo
        if modo == "puncao_pilar":
            self._faixa_modo = ""
            self.puncao_no_ponto(ponto)
            return True
        if not modo or getattr(self, "_faixas", None) is None:
            return False
        r = pf.faixa_no_ponto(self._faixas, *ponto)
        if modo == "juntar_faixas":
            if r is None:
                escolhidas, self._faixa_modo = list(self._faixas_escolhidas), ""
                self._faixas_escolhidas = []
                self._realcar_escolhidas()
                if len(escolhidas) >= 2:
                    self.executar_faixa("juntar", escolhidas)
                else:
                    self.mensagem.setText("Juntar faixas: escolha ao menos duas")
            elif r not in self._faixas_escolhidas:
                self._faixas_escolhidas.append(r)
                self._realcar_escolhidas()
                self.mensagem.setText(f"Juntar faixas: {len(self._faixas_escolhidas)} escolhidas; clique fora conclui")
            return True
        if modo == "cortar_faixa2":
            alvo = self._faixas_escolhidas[0]
            t = ponto[0] if alvo.direcao == "x" else ponto[1]
            self._faixa_modo, self._faixas_escolhidas = "", []
            self._realcar_escolhidas()
            self.executar_faixa("cortar", [alvo], t=t)
            return True
        if r is None:
            self.mensagem.setText("Nenhuma faixa nesse ponto")
            return True
        if modo == "cortar_faixa":
            self._faixa_modo, self._faixas_escolhidas = "cortar_faixa2", [r]
            self._realcar_escolhidas()
            self.mensagem.setText("Cortar faixa: clique onde cortar, ao longo das barras")
            return True
        self._faixa_modo = ""
        if modo == "propriedades_faixa":
            self.propriedades_faixa(r)
        else:
            self.executar_faixa({"explodir_faixa": "explodir", "restaurar_faixas": "restaurar"}[modo], [r])
        return True

    def executar_faixa(self, operacao: str, faixas, t: float | None = None, bitola=None, s=None) -> bool:
        """A edição pelo comando de domínio (`lajes.edicao_faixas`), na pilha de desfazer da janela principal; depois
        as faixas são redesenhadas com o processamento de novo (as edições valem sem reprocessar a grelha)."""
        from estructo.lajes import edicao_faixas as ef
        regs = self._faixas.faixas
        r = faixas[0]
        nome = r.lajes[0] if r.lajes else ""
        try:
            if operacao == "explodir":
                edicoes, desc = ef.explodir(regs, r), f"Explodir faixa de {nome}"
            elif operacao == "juntar":
                edicoes, desc = ef.juntar(regs, list(faixas)), f"Juntar {len(faixas)} faixas"
            elif operacao == "cortar":
                edicoes, desc = ef.cortar(regs, r, round(t, 2)), f"Cortar faixa de {nome}"
            elif operacao == "usar":
                edicoes, desc = ef.usar(regs, r, bitola, s), f"Armadura ø{bitola:g} c/{s * 100:.1f} na faixa de {nome}"
            else:
                if not getattr(r, "editada", False):
                    self.mensagem.setText("Essa faixa já é a automática")
                    return False
                edicoes, desc = None, f"Restaurar as faixas automáticas de {nome}"
        except ef.EdicaoRecusada as recusa:
            self.mensagem.setText(f"Não foi possível: {recusa}")
            return False
        laje = next((la for p in self.edificio.pavimentos for la in p.lajes if la.id == r.laje_id), None)
        if laje is None:
            return False
        dif = ef.comando(self.edificio, laje, r.chave, edicoes, desc)
        from estructo.modelo.comandos import ComandoRecusado, Historico
        dono = self.parent()
        while dono is not None and not hasattr(dono, "_executar_dominio"):
            dono = dono.parent()
        try:
            if dono is not None:
                if dono._executar_dominio(dif) is False:
                    return False
            else:                                  # editor solto (testes): histórico próprio
                if getattr(self, "_historico_faixas", None) is None:
                    self._historico_faixas = Historico(self.projeto)
                self._historico_faixas.executar(dif)
        except ComandoRecusado as recusa:
            self.mensagem.setText(f"Não foi possível: {recusa}")
            return False
        self.mensagem.setText(f"{desc}. A planta de armaduras segue as faixas ao detalhar de novo.")
        self.redesenhar_faixas()
        return True

    def propriedades_faixa(self, r):
        from estructo.lajes import processamento as lp
        from estructo_ui.janelas.faixas_lajes import DialogoPropriedadesFaixa
        par = lp.parametros(self.projeto, self.edificio, self._pavimento_laje())
        dlg = DialogoPropriedadesFaixa(r, par.fck, par.fyk, par.bitolas, self)
        dlg.armaduraEscolhida.connect(lambda faixa, b, s: (self.executar_faixa("usar", [faixa], bitola=b, s=s),
                                                            dlg.close()))
        dlg.show()
        self._dialogo_faixa = dlg
        return dlg

    # --- Punção (P.6d3): o pilar sob a laje abre a punção do CalcPunc
    def ferramenta_puncao(self) -> None:
        self.vista.ativar_selecionar()
        self._faixa_modo = "puncao_pilar"
        self.mensagem.setText("Punção: clique no pilar")

    def puncao_no_ponto(self, ponto):
        """A punção do pilar sob o ponto, pela grelha do pavimento já resolvida no editor; abre a janela do resultado.
        None (com a mensagem) quando não há pilar ou ele fica fora do escopo da punção."""
        from estructo.puncao import do_modelo as dm
        from estructo_ui.janelas.puncao_pilar import DialogoPuncaoPilar
        pav = self._pavimento_laje()
        if pav is None:
            self.mensagem.setText("As lajes do detalhe não estão mais no modelo")
            return None
        pilar = dm.pilar_no_ponto(self.edificio, pav, ponto)
        if pilar is None:
            self.mensagem.setText("Punção: nenhum pilar nesse ponto")
            return None
        r = self.processamento_lajes()
        if r is None:
            return None
        try:
            pp = self._esperar(f"Punção no pilar {pilar.nome}…",
                               lambda: dm.puncao_do_pilar(self.projeto, self.edificio, pav.id, pilar, r[0], r[1]))
        except dm.ErroPuncao as erro:
            self.mensagem.setText(f"Punção: {erro}")
            return None
        dlg = DialogoPuncaoPilar(pp, self)
        dlg.show()
        self._dialogo_puncao = dlg
        self.mensagem.setText(f"Punção no pilar {pilar.nome}: {'atende' if pp.ok else 'não atende'}")
        return dlg

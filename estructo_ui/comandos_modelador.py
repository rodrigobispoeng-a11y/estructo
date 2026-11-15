"""Comandos do modelador e das vistas que estavam «em construção» (P.10), ligados na thread «Interface e funções»
(entregável escolhido pelo Eng. Rodrigo em 15/11/2026: os 36 comandos de modelagem e vista, sem resultado de
engenharia). Cada comando altera o modelo só pelos comandos de domínio (Ctrl+Z desfaz, nome estável para o MCP) e
volta ao Selecionar ao concluir.

Este módulo não importa a planta (`estructo_ui.planta.vista` importa as tabelas daqui); a janela principal cria
`ComandosModelador(janela)` e chama `registrar(registro)` antes de marcar os botões em construção.
"""
from __future__ import annotations

# comandos de clique na planta: id → (tipo pedido em `desenhoPedido`, estilo, cliques; 10**6 = até o Enter)
COMANDOS_PONTO_MODELADOR = {
    "inercia": ("InerciaPontos", "", 10 ** 6),          # Ver › Inércia por pontos
    "chamada_detalhe": ("ChamadaDetalhe", "", 2),         # Ver › Chamada de detalhe: ponta e centro da tag
    "mover_face": ("MoverFace", "", 2),                   # Vigas › Mover face: a face e o destino
    "articular": ("ArticularExtremo", "", 1),             # Vigas › Articular extremos: perto da ponta
    "ligacao_pilar": ("LigacaoPilar", "", 2),             # Vigas › Ligação forçada: a ponta da viga e o pilar
}
# os de polígono: o Enter fecha (dois cliques e Enter: retângulo)
COMANDOS_POLIGONO_MODELADOR = ("inercia",)
TIPOS_PEDIDOS = frozenset(v[0] for v in COMANDOS_PONTO_MODELADOR.values())
DICAS = {
    "inercia": ("Inércia por pontos", "clique os vértices do contorno e Enter (dois cantos opostos e Enter: "
                "retângulo); a área, o CG e as inércias aparecem numa janela"),
    "chamada_detalhe": ("Chamada de detalhe", "clique a ponta da chamada (no trecho detalhado) e depois o centro da "
                        "marca; o número do detalhe segue o último"),
    "mover_face": ("Mover face", "clique perto da face da viga que vai andar e depois o ponto por onde ela passa; a "
                   "outra face fica (muda a largura)"),
    "articular": ("Articular extremos", "clique perto da ponta da viga: ela alterna entre articulada e engastada na "
                  "viga de apoio"),
    "ligacao_pilar": ("Ligação forçada com pilar", "clique perto da ponta da viga e depois no pilar: a ponta vai até "
                      "o pilar na direção do trecho"),
}
COMANDO_DO_PONTO = {"inercia": "ver.inercia", "chamada_detalhe": "ver.chamada", "mover_face": "vigas.mover_face",
                    "articular": "vigas.articular", "ligacao_pilar": "vigas.ligacao_pilar"}


class ComandosModelador:
    def __init__(self, janela) -> None:
        self.j = janela

    # --- registro --------------------------------------------------------------------------------------------------
    def registrar(self, r) -> None:
        j = self.j
        r.definir_acao("modelagem.capturas", lambda: j._mostrar_menu(j.menu_capturas, "modelagem.capturas"))
        r.definir_acao("ver.area", self.area_e_cg)
        r.definir_acao("ver.inercia", lambda: self.iniciar_ponto("inercia"))
        r.definir_acao("ver.chamada", lambda: self.iniciar_ponto("chamada_detalhe"))
        r.definir_acao("ver.isolar", lambda: j._mostrar_menu(self.menu_isolar(), "ver.isolar"))
        r.definir_acao("ver.visibilidade", self.visibilidade)
        r.definir_acao("ver.cortes", lambda: j._mostrar_menu(self.menu_cortes(), "ver.cortes"))
        # lote 2: Vigas
        r.definir_acao("vigas.retificar", self.retificar_vigas)
        r.definir_acao("vigas.mover_face", lambda: self.iniciar_ponto("mover_face"))
        r.definir_acao("vigas.articular", lambda: self.iniciar_ponto("articular"))
        r.definir_acao("vigas.ligacao_pilar", lambda: self.iniciar_ponto("ligacao_pilar"))
        r.definir_acao("vigas.cruzamentos", j.iniciar_apoios)       # o mesmo motor de Vigas › Apoios (J.2c)

    # --- utilitários -----------------------------------------------------------------------------------------------
    def avisar(self, texto: str, ms: int = 6000) -> None:
        self.j.statusBar().showMessage(texto, ms)

    def planta(self):
        return self.j._planta_de_trabalho()

    def iniciar_ponto(self, comando: str) -> bool:
        planta = self.planta()
        if planta is None:
            self.avisar("Abra o modelador na planta para usar este comando", 4000)
            return False
        planta._iniciar_comando_de_ponto(comando)
        self.j._ultimo_comando = COMANDO_DO_PONTO.get(comando, self.j._ultimo_comando)
        nome, dica = DICAS[comando]
        self.j.mostrar_dica(COMANDO_DO_PONTO.get(comando, ""), f"{nome}: {dica}")
        self.avisar(f"{nome}: {dica}")
        return True

    def pedido(self, planta, tipo: str, estilo: str, pontos) -> bool:
        """`desenhoPedido` dos comandos deste módulo; True volta a planta ao Selecionar."""
        if tipo == "InerciaPontos":
            return self.inercia_dos_pontos(pontos)
        if tipo == "ChamadaDetalhe":
            return self.criar_chamada_detalhe(planta, pontos)
        if tipo in ("MoverFace", "ArticularExtremo", "LigacaoPilar"):
            return self.comando_de_viga(planta, tipo, [tuple(p) for p in pontos])
        return False

    def executar(self, rotulo: str, fazer) -> bool:
        """Roda o comando de domínio `fazer()` e põe a diferença no desfazer; recusa vira aviso na barra."""
        from estructo.modelo.comandos import ComandoRecusado
        try:
            dif = fazer()
        except ComandoRecusado as recusa:
            self.avisar(f"{rotulo}: {recusa}")
            return False
        if not self.j._executar_dominio(dif):
            return False
        self.avisar(dif.descricao, 5000)
        return True

    def mostrar_consulta(self, titulo: str, linhas, nota: str = "") -> None:
        """Gancho dos testes: a janela do resultado (só leitura, com Copiar)."""
        from estructo_ui.janelas.consultas import JanelaResultadoConsulta
        JanelaResultadoConsulta(titulo, linhas, nota, self.j).exec()

    # --- Vigas ------------------------------------------------------------------------------------------------------
    def retificar_vigas(self) -> bool:
        from estructo import criterios as cr
        from estructo.modelo import comandos_modelador as cmd
        e = self.j._edificio_de_trabalho()
        if e is None:
            return False
        vigas = [i for i in self.j._selecao_3d if self.j._tipo_do_id(e, i) == "Viga"]
        if not vigas:
            self.avisar("Retificar pelos eixos: escolha as vigas primeiro", 5000)
            return False
        tol = cr.valor_efetivo("modelagem_retificar_tolerancia", self.j.projeto.criterios, e.norma,
                               edificio=e.id).valor
        return self.executar("Retificar pelos eixos", lambda: cmd.retificar_vigas(e, vigas, tol))

    def comando_de_viga(self, planta, tipo: str, pontos) -> bool:
        from estructo.modelo import comandos_modelador as cmd
        e = planta.edificio
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None) if e is not None else None
        achado = self.j._viga_perto(pav, pontos[0]) if pav is not None else None
        rotulo = {"MoverFace": "Mover face", "ArticularExtremo": "Articular extremos",
                  "LigacaoPilar": "Ligação forçada com pilar"}[tipo]
        if achado is None:
            self.avisar(f"{rotulo}: o primeiro clique precisa ser numa viga")
            return False
        viga = achado[0]
        if tipo == "MoverFace":
            return self.executar(rotulo, lambda: cmd.mover_face(e, viga.id, pontos[0], pontos[1]))
        if tipo == "ArticularExtremo":
            return self.executar(rotulo, lambda: cmd.alternar_articulacao(e, viga.id, pontos[0]))
        pilar = self.j._figura_no_ponto(planta, pontos[1], tipos=("Pilar",))
        if pilar is None:
            self.avisar(f"{rotulo}: o segundo clique precisa ser num pilar")
            return False
        return self.executar(rotulo, lambda: cmd.ligacao_forcada_com_pilar(e, viga.id, pilar.elemento_id, pontos[0]))

    # --- Ver › Consultar --------------------------------------------------------------------------------------------
    def area_e_cg(self) -> bool:
        from estructo.modelo import consultas_planta as cq
        planta = self.j.aceitar_elemento_sob_o_cursor()
        if planta is None or planta.edificio is None:
            self.avisar("Abra o modelador na planta e escolha os elementos", 4000)
            return False
        achados, _sem = cq.area_e_cg(planta.edificio, planta.pavimento_ativo, self.j._selecao_3d)
        if not achados:
            self.avisar("Área e CG: escolha na planta os elementos (pilares, vigas, lajes, fundações)", 6000)
            return False
        self.mostrar_consulta("Área e CG", cq.linhas_area_e_cg(achados),
                              "Área em planta e centro de gravidade, coordenadas da planta (furos descontados).")
        return True

    def inercia_dos_pontos(self, pontos) -> bool:
        from estructo.geometria import propriedades_planas as pp
        from estructo.modelo import consultas_planta as cq
        try:
            prop = pp.de_poligono([tuple(p) for p in pontos])
        except ValueError as erro:
            self.avisar(f"Inércia por pontos: {erro}")
            return False
        self.mostrar_consulta("Inércia por pontos", cq.linhas_inercia(prop),
                              "Eixos pelo CG paralelos a x e a y da planta; α no sentido anti-horário.")
        return True

    # --- Ver › Vista ------------------------------------------------------------------------------------------------
    def criar_chamada_detalhe(self, planta, pontos) -> bool:
        """Chamada de detalhe: uma tag circular com «DET. n» (n segue o último da planta) e a chamada até o trecho."""
        from estructo.modelo import DesenhoPlanta
        from estructo.modelo import comandos as cm
        e, pav_id = planta.edificio, planta.pavimento_ativo
        pav = next((p for p in e.pavimentos if p.id == pav_id), None) if e is not None else None
        if pav is None:
            return False
        numeros = [int(d.texto.split()[-1]) for d in pav.desenhos
                   if d.tipo == "Tag" and d.texto.startswith("DET. ") and d.texto.split()[-1].isdigit()]
        usados = {d.nome for d in pav.desenhos}
        n = 1
        while f"TG{n}" in usados:
            n += 1
        desenho = DesenhoPlanta("Tag", f"TG{n}", pontos=[tuple(q) for q in pontos[:2]], estilo="planta",
                                texto=f"DET. {max(numeros, default=0) + 1}", forma_tag="Círculo")
        return self.j._executar_dominio(cm.criar(e, desenho, pav_id))

    def _vistas(self):
        return self.j._plantas(), self.j._vistas_3d()

    def menu_isolar(self):
        from PySide6.QtWidgets import QMenu
        menu = QMenu("Isolar / ocultar", self.j)
        menu.addAction("Isolar a seleção", self.isolar)
        menu.addAction("Ocultar a seleção", self.ocultar)
        menu.addAction("Mostrar tudo", self.mostrar_tudo)
        return menu

    def isolar(self) -> bool:
        ids = frozenset(self.j._selecao_3d)
        if not ids:
            self.avisar("Isolar: escolha os elementos primeiro", 4000)
            return False
        plantas, vistas = self._vistas()
        for p in plantas:
            p.definir_isolamento(frozenset(), ids)
        for v in vistas:
            v.isolar_selecao()
        self.avisar(f"{len(ids)} elemento(s) isolado(s); Ver › Isolar / ocultar › Mostrar tudo volta", 6000)
        return True

    def ocultar(self) -> bool:
        ids = frozenset(self.j._selecao_3d)
        if not ids:
            self.avisar("Ocultar: escolha os elementos primeiro", 4000)
            return False
        plantas, vistas = self._vistas()
        for p in plantas:
            p.definir_isolamento(p.ids_ocultos | ids, p.ids_isolados)
        for v in vistas:
            v.ocultar_selecao()
        self.avisar(f"{len(ids)} elemento(s) oculto(s); Ver › Isolar / ocultar › Mostrar tudo volta", 6000)
        return True

    def mostrar_tudo(self) -> bool:
        plantas, vistas = self._vistas()
        for p in plantas:
            p.definir_isolamento()
        for v in vistas:
            v.mostrar_tudo()
        self.avisar("Todos os elementos visíveis", 3000)
        return True

    def pedir_visibilidade(self, elementos, textos):
        """Gancho dos testes: (elementos, textos) escolhidos; cancelado: None."""
        from estructo_ui.janelas.consultas import JanelaVisibilidade
        janela = JanelaVisibilidade(elementos, textos, self.j)
        return janela.escolha() if janela.exec() == JanelaVisibilidade.DialogCode.Accepted else None

    def visibilidade(self) -> bool:
        """Visibilidade e filtros: as categorias e os textos das vistas abertas (sessão; o projeto não muda)."""
        import copy
        from estructo.vistas import ELEMENTOS_VISIVEIS, ModeloVista
        from estructo_ui.janelas.consultas import TEXTOS_VISIVEIS
        plantas, vistas = self._vistas()
        if not plantas and not vistas:
            self.avisar("Abra uma planta ou uma vista 3D", 4000)
            return False
        planta = self.planta()
        modelo = getattr(planta, "modelo_vista", None) if planta is not None else None
        elementos = list(modelo.elementos) if modelo is not None else list(ELEMENTOS_VISIVEIS)
        textos = {k: bool(getattr(modelo, k, True)) if modelo is not None else True for k, _r in TEXTOS_VISIVEIS}
        escolha = self.pedir_visibilidade(elementos, textos)
        if escolha is None:
            return False
        elementos, textos = escolha
        for p in plantas:
            base = copy.deepcopy(p.modelo_vista) if p.modelo_vista is not None else ModeloVista("Sessão")
            base.elementos = list(elementos)
            for chave, ligado in textos.items():
                setattr(base, chave, ligado)
            p.modelo_vista = base
            p.hachuras_ligadas = base.hachuras
            p.redesenhar()
        ocultos = self.ids_das_categorias(set(ELEMENTOS_VISIVEIS) - set(elementos))
        for v in vistas:
            v.cena.mostrar_tudo()
            if ocultos:
                v.cena.ocultar(ocultos)
            v.desenhar()
        self.avisar("Visibilidade aplicada às vistas abertas (Ver › Modelos de vista grava no projeto)", 5000)
        return True

    def ids_das_categorias(self, categorias) -> frozenset:
        """Ids dos elementos do edifício de trabalho nas categorias (as do modelo de vista) para o 3D."""
        e = self.j._edificio_de_trabalho()
        if e is None or not categorias:
            return frozenset()
        ids = set()
        if "Pilares" in categorias:
            ids |= {p.id for p in e.pilares}
        if "Eixos" in categorias:
            ids |= {x.id for x in e.eixos}
        for pav in e.pavimentos:
            if "Vigas" in categorias:
                ids |= {v.id for v in pav.vigas}
            if "Lajes" in categorias:
                ids |= {x.id for x in pav.lajes} | {x.id for x in getattr(pav, "escadas", ())}
            if "Fundações" in categorias:
                ids |= {x.id for x in getattr(pav, "blocos", ())} | {x.id for x in getattr(pav, "sapatas", ())}
            if "Furos" in categorias:
                ids |= {x.id for x in getattr(pav, "aberturas", ())}
        return frozenset(ids)

    def menu_cortes(self):
        """Cortes: um corte novo na planta (os três tipos da planta) e os cortes existentes no 3D."""
        from PySide6.QtWidgets import QMenu
        menu = QMenu("Cortes", self.j)
        for tipo, texto in (("local", "Novo corte junto das vigas"), ("completo", "Novo corte do pavimento inteiro"),
                            ("edificio", "Novo corte do edifício")):
            menu.addAction(texto, lambda t=tipo: self.novo_corte(t))
        cortes = self.cortes_existentes()
        if cortes:
            menu.addSeparator()
            for ident, titulo in cortes:
                menu.addAction(f"Ver o corte {titulo} no 3D", lambda i=ident: self.j.mostrar_corte_no_3d(i))
        return menu

    def novo_corte(self, tipo: str) -> bool:
        planta = self.planta()
        if planta is None:
            self.avisar("Abra o modelador na planta para desenhar o corte", 4000)
            return False
        planta.definir_tipo_corte(tipo)
        self.avisar("Corte: clique as duas pontas do alinhamento (com os snaps)", 6000)
        return True

    def cortes_existentes(self) -> list[tuple[str, str]]:
        planta = self.planta()
        e = planta.edificio if planta is not None else self.j._edificio_de_trabalho()
        if e is None:
            return []
        pav = next((p for p in e.pavimentos if planta is not None and p.id == planta.pavimento_ativo), None)
        donos = [e] + ([pav] if pav is not None else [])
        return [(c.id, c.titulo) for dono in donos for c in dono.cortes]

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
    "articular_trecho": ("ArticularTrecho", "", 1),       # Vigas › Articular um trecho (AT.1): perto do apoio
    "ligacao_9062": ("Ligacao9062", "", 1),               # Vigas › Ligação pré-moldada (PRE.6c): perto do pilar
    "ligacao_pilar": ("LigacaoPilar", "", 2),             # Vigas › Ligação forçada: a ponta da viga e o pilar
    "pilares_janela": ("PilaresJanela", "", 2),           # Colocar pilar › Vários em janela: dois cantos
    "estaca": ("InserirEstaca", "", 1),                   # Fundações › Inserir estacas: o ponto dentro do bloco
    "broca": ("EstacaBroca", "", 1),                      # Fundações › Estaca broca (BR.2): o ponto sobre a viga baldrame
    "capitel": ("Capitel", "", 2),                        # Lajes › Capitéis: dois cantos dentro da nervurada
    "capitel_poligono": ("CapitelPoligonal", "", 10 ** 6),  # Lajes › Capitel poligonal (L.10n6): vértices e Enter
    "nervura_linha": ("InserirNervura", "", 2),           # Lajes › Inserir nervuras: início e fim da nervura
    "copiar_nervura": ("CopiarNervura", "", 2),           # Lajes › Copiar formas de nervura: origem e destino
    "radier": ("Radier", "", 2),                          # Lajes › Radier: dois cantos na planta de fundação
    "estaca_radier": ("EstacaRadier", "", 1),             # Lajes › Inserir estaca (SE.5b): o ponto dentro do radier
    # IU.TM2: Modelo › Modificar, nas peças escolhidas
    "ajustar_pecas": ("AjustarPecas", "", 2),             # os dois pontos da linha
    "cortar_linha": ("CortarLinha", "", 3),               # os dois pontos da linha e o lado que sai
    "cortar_poligono": ("CortarPoligono", "", 10 ** 6),   # o contorno e Enter
    "cortar_peca": ("CortarPeca", "", 1),                 # a peça que corta
    "painel_no_elemento": ("PainelNoElemento", "", 1),    # Lajes › Recortar no elemento (PRE.8d): o pilar, a viga, o muro
    "recortar_painel": ("RecortarPainel", "", 10 ** 6),   # Lajes › Recortar painel: vértices e Enter
    "ajustar_ponta": ("AjustarPonta", "", 2),             # Lajes › Ajustar ponta: a ponta do painel e até onde ela vai
}
# os de polígono: o Enter fecha (dois cliques e Enter: retângulo)
COMANDOS_POLIGONO_MODELADOR = ("inercia", "capitel_poligono", "recortar_painel", "cortar_poligono")
# «Enviar ao TQS»: o script da montagem e os módulos que ele importa, copiados para a pasta da ida (PB.2c)
ARQUIVOS_DA_PONTE = ("montar_no_tqs.py", "janelas.py", "ler_do_tqs.py", "estacas_radier.py", "editor_protendidas.py", "aco_no_tqs.py",
                     "escadas_no_tqs.py")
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
    "articular_trecho": ("Articular um trecho", "clique perto do apoio, do lado do trecho que vai articular (os "
                         "fatores são os da janela); clicar numa articulação existente a retira"),
    "ligacao_9062": ("Ligação pré-moldada", "clique numa viga pré-moldada, perto do pilar: a calculadora da ligação abre com os dados dela"),
    "ligacao_pilar": ("Ligação forçada com pilar", "clique perto da ponta da viga e depois no pilar: a ponta vai até "
                      "o pilar na direção do trecho"),
    "pilares_janela": ("Vários pilares em janela", "clique dois cantos opostos: um pilar em cada cruzamento de eixos "
                       "dentro da janela que ainda não tem pilar"),
    "estaca": ("Inserir estacas", "clique dentro do bloco onde vai a estaca (o diâmetro é o das estacas dele)"),
    "broca": ("Estaca broca", "clique sobre a viga baldrame onde vai a broca (diâmetro e profundidade na janela)"),
    "capitel": ("Capitéis", "clique dois cantos opostos do capitel dentro da laje nervurada; os enchimentos debaixo "
                "dele saem"),
    "capitel_poligono": ("Capitel poligonal", "clique os vértices do capitel (lados paralelos às nervuras: L, T, U, "
                         "cruz) dentro da laje nervurada e Enter; os enchimentos debaixo dele saem"),
    "nervura_linha": ("Inserir nervuras", "clique o início e o fim da nervura dentro da laje nervurada; os "
                      "enchimentos que a linha atravessa saem"),
    "copiar_nervura": ("Copiar formas de nervura", "clique a laje de origem e depois a de destino; o destino fica com "
                       "a fôrma, a capa e o ângulo da origem, com os enchimentos redistribuídos"),
    "radier": ("Radier", "clique dois cantos opostos do radier na planta de fundação (a espessura vem dos critérios "
               "de modelagem)"),
    "ajustar_pecas": ("Ajustar ponta", "clique dois pontos da linha: a ponta mais perto de cada peça escolhida vai até ela, encurtando ou estendendo"),
    "cortar_linha": ("Cortar por linha", "clique dois pontos da linha e depois o lado que sai das peças escolhidas"),
    "cortar_poligono": ("Cortar por contorno", "clique os vértices do contorno e Enter (dois cantos e Enter: retângulo); o que "
                        "fica dentro dele sai das peças escolhidas"),
    "cortar_peca": ("Cortar por peça", "clique no pilar, na viga ou na laje que corta: o pedaço das peças escolhidas dentro dela sai"),
    "estaca_radier": ("Inserir estaca", "clique dentro do radier onde vai a estaca (os dados são os da última estaca dele)"),
    "painel_no_elemento": ("Recortar no elemento", "clique o pilar, a viga, o muro ou o volume: os painéis em volta "
                           "passam a contorná-lo com a folga da janela"),
    "recortar_painel": ("Recortar painel", "clique os vértices do recorte sobre os painéis e Enter (dois cantos opostos "
                        "e Enter: retângulo)"),
    "ajustar_ponta": ("Ajustar ponta", "clique no painel alveolar, perto da ponta que vai mudar, e depois até onde ela vai"),
}
COMANDO_DO_PONTO = {"inercia": "ver.inercia", "chamada_detalhe": "ver.chamada", "mover_face": "vigas.mover_face",
                    "articular": "vigas.articular",
                    "articular_trecho": "vigas.articular_trecho", "ligacao_9062": "vigas.ligacao_9062",
                    "ligacao_pilar": "vigas.ligacao_pilar",
                    "pilares_janela": "colocar.pilar.janela", "estaca": "fundacoes.estacas",
                    "broca": "fundacoes.estaca_broca", "capitel": "lajes.capiteis",
                    "capitel_poligono": "lajes.capitel_poligonal",
                    "nervura_linha": "lajes.nervuras", "copiar_nervura": "lajes.copiar_nervuras",
                    "radier": "lajes.radier", "estaca_radier": "lajes.estaca_radier",
                    "ajustar_pecas": "editar.ajustar_ponta", "cortar_linha": "editar.cortar", "cortar_poligono": "editar.cortar",
                    "cortar_peca": "editar.cortar",
                    "painel_no_elemento": "lajes.painel_no_elemento", "recortar_painel": "lajes.recortar_painel",
                    "ajustar_ponta": "lajes.ajustar_ponta"}


def campos_chamada_detalhe(desenhos) -> dict:
    """A tag circular «DET. n» da chamada de detalhe (n segue o último da planta): o que o clique grava e o que a prévia
    mostra presa ao cursor (20/12/2026)."""
    numeros = [int(d.texto.split()[-1]) for d in desenhos
               if d.tipo == "Tag" and d.texto.startswith("DET. ") and d.texto.split()[-1].isdigit()]
    return {"estilo": "planta", "texto": f"DET. {max(numeros, default=0) + 1}", "forma_tag": "Círculo"}


class ComandosModelador:
    def __init__(self, janela) -> None:
        from estructo_ui.edicao_especial_tela import EdicaoEspecial
        self.j = janela
        self.especial = EdicaoEspecial(janela, janela._edificio_de_trabalho, janela._ids_do_modelo, janela._executar_dominio,
                                       self.avisar, self.iniciar_ponto)

    # --- registro --------------------------------------------------------------------------------------------------
    def registrar(self, r) -> None:
        j = self.j
        r.definir_acao("modelagem.capturas", lambda: j._mostrar_menu(j.menu_capturas, "modelagem.capturas"))
        r.definir_acao("ver.area", self.area_e_cg)
        r.definir_acao("ver.inercia", lambda: self.iniciar_ponto("inercia"))
        r.definir_acao("ver.chamada", lambda: self.iniciar_ponto("chamada_detalhe"))
        r.definir_acao("ver.isolar", lambda: j._mostrar_menu(self.menu_isolar(), "ver.isolar"))
        r.definir_acao("ver.visibilidade", self.visibilidade)
        for ident in ("modelo.layers", "ver.layers"):       # IU.LM1
            r.definir_acao(ident, lambda: j.layers.abrir_caixa())
        r.definir_acao("ver.cortes", lambda: j._mostrar_menu(self.menu_cortes(), "ver.cortes"))
        for ident, acao in self.especial.acoes().items():       # IU.TM2
            r.definir_acao(ident, acao)
        r.definir_acao("editar.cortar", lambda: j._mostrar_menu(self.especial.menu_cortar(), "editar.cortar"))
        # lote 2: Vigas
        r.definir_acao("vigas.retificar", self.retificar_vigas)
        r.definir_acao("vigas.mover_face", lambda: self.iniciar_ponto("mover_face"))
        r.definir_acao("vigas.articular", lambda: self.iniciar_ponto("articular"))
        r.definir_acao("vigas.articular_trecho", self.iniciar_articular_trecho)
        r.definir_acao("vigas.ligacao_9062", lambda: self.iniciar_ponto("ligacao_9062"))
        r.definir_acao("vigas.ligacao_pilar", lambda: self.iniciar_ponto("ligacao_pilar"))
        r.definir_acao("vigas.cruzamentos", j.iniciar_apoios)       # o mesmo motor de Vigas › Apoios (J.2c)
        # lote 3: Pilares e fundações
        r.definir_acao("pilares.inserir_em_eixos", lambda: self.pilares_nos_cruzamentos())
        r.definir_acao("colocar.pilar.janela", lambda: self.iniciar_ponto("pilares_janela"))
        r.definir_acao("pilares.secoes_por_planta", self.secoes_por_planta)
        r.definir_acao("pilares.vinculos", lambda: self.propriedades_no_grupo(("Pilar",), ("Grelha", "Pórtico"),
                                                                             "Vínculos e molas"))
        r.definir_acao("pilares.interferencias", self.interferencias_de_pilares)
        r.definir_acao("fundacoes.estacas", lambda: self.iniciar_ponto("estaca"))
        r.definir_acao("fundacoes.estaca_broca", lambda: self.iniciar_ponto("broca"))
        r.definir_acao("fundacoes.cota", self.cota_fundacao)
        r.definir_acao("fundacoes.importar", self.importar_fundacao)
        r.definir_acao("bim.importar_tqs", self.importar_tqs)      # T.1 (22/11/2026)
        r.definir_acao("bim.conferir_tqs", self.conferir_tqs)      # T.5N2c (24/11/2026)
        r.definir_acao("bim.levar_tqs_editor", self.levar_tqs_editor)      # T.7 (29/11/2026)
        r.definir_acao("bim.promover_tqs", self.promover_tqs)              # T.8 (05/12/2026)
        r.definir_acao("bim.conferir_forma_tqs", self.conferir_forma_tqs)   # T.4d (29/11/2026)
        r.definir_acao("bim.enviar_tqs", self.enviar_ao_tqs)       # T.11c (27/11/2026)
        r.definir_acao("bim.conferir_montagem_tqs", self.conferir_montagem_tqs)   # T.11d (27/11/2026)
        r.definir_acao("bim.trazer_tqs", self.trazer_do_tqs)                     # T.11f (27/11/2026)
        r.definir_acao("bim.atualizar_original_tqs", self.atualizar_original_tqs)  # PB.4 (06/12/2026)
        r.definir_acao("bim.comparar_tqs", self.comparar_tqs)      # T.12a (26/11/2026)
        # lote 4: Lajes
        r.definir_acao("lajes.vinculacoes", self.vinculacoes_das_lajes)
        r.definir_acao("lajes.furo_capa", lambda: j.iniciar_abertura("Furo em laje"))
        r.definir_acao("lajes.capiteis", lambda: self.iniciar_ponto("capitel"))
        r.definir_acao("lajes.capitel_poligonal", lambda: self.iniciar_ponto("capitel_poligono"))
        r.definir_acao("lajes.nervuras", lambda: self.iniciar_ponto("nervura_linha"))
        r.definir_acao("lajes.copiar_nervuras", lambda: self.iniciar_ponto("copiar_nervura"))
        r.definir_acao("lajes.radier", lambda: self.iniciar_ponto("radier"))
        r.definir_acao("lajes.estaca_radier", lambda: self.iniciar_ponto("estaca_radier"))
        r.definir_acao("lajes.painel_no_elemento", self.iniciar_painel_no_elemento)          # PRE.8d
        r.definir_acao("lajes.recortar_painel", lambda: self.iniciar_ponto("recortar_painel"))
        r.definir_acao("lajes.ajustar_ponta", lambda: self.iniciar_ponto("ajustar_ponta"))
        r.definir_acao("lajes.retirar_ajustes", self.retirar_ajustes_dos_paineis)
        r.definir_acao("lajes.estacas_radier", self.estacas_do_radier)
        r.definir_acao("fundacoes.vigas_rigidez", self.vigas_de_rigidez)        # SE.3f2
        # lote 5: Modelo
        r.definir_acao("modelagem.editar_eixos", self.editar_eixos)
        r.definir_acao("modelagem.furos", lambda: j._mostrar_menu(self.menu_furos(), "modelagem.furos"))
        r.definir_acao("modelagem.interferencias", self.interferencias_de_instalacoes)
        r.definir_acao("modelo.regerar", self.regerar)
        r.definir_acao("modelagem.referencia", self.referencia_externa)
        r.definir_acao("modelagem.verificar", self.verificar)
        r.definir_acao("modelagem.conectividade", self.conectividade)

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
        comando = next((COMANDO_DO_PONTO.get(c, "") for c, v in COMANDOS_PONTO_MODELADOR.items() if v[0] == tipo), "")
        if comando in self.j.registro.fora_do_tipo:      # D-4610: começado antes de o edifício mudar de tipo
            self.j.registro.foraDoTipoDeEstrutura.emit(comando)
            return True
        if tipo == "InerciaPontos":
            return self.inercia_dos_pontos(pontos)
        if tipo == "ChamadaDetalhe":
            return self.criar_chamada_detalhe(planta, pontos)
        if tipo == "PilaresJanela":
            (x0, y0), (x1, y1) = (tuple(p) for p in pontos[:2])
            return self.pilares_nos_cruzamentos((x0, y0, x1, y1))
        if tipo == "InserirEstaca":
            return self.inserir_estaca(planta, tuple(pontos[0]))
        if tipo == "EstacaBroca":
            return self.inserir_broca(planta, tuple(pontos[0]))
        if tipo in ("Capitel", "CapitelPoligonal", "InserirNervura", "CopiarNervura", "Radier", "EstacaRadier"):
            return self.comando_de_laje(planta, tipo, [tuple(p) for p in pontos])
        if tipo in ("PainelNoElemento", "RecortarPainel", "AjustarPonta"):
            return self.ajuste_de_painel(planta, tipo, [tuple(p) for p in pontos])
        if tipo == "ArticularTrecho":
            return self.articular_trecho(planta, tuple(pontos[0]))
        if tipo == "Ligacao9062":
            return self.ligacao_pre_moldada(planta, tuple(pontos[0]))
        if tipo in ("AjustarPecas", "CortarLinha", "CortarPoligono", "CortarPeca"):
            return self.especial.na_planta(planta, tipo, [tuple(p) for p in pontos])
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

    # --- Vigas › Articular um trecho (AT.1, D-2290) --------------------------------------------------------------------
    def pedir_vinculacao(self):
        """Gancho dos testes: os 4 fatores da janela «Vinculação de trecho de viga» ou None (cancelado)."""
        from estructo_ui.janelas.modelador_dialogos import JanelaVinculacaoTrecho
        janela = JanelaVinculacaoTrecho(getattr(self, "_fatores_articulacao", None), self.j)
        return janela.pedido() if janela.exec() == JanelaVinculacaoTrecho.DialogCode.Accepted else None

    def iniciar_articular_trecho(self) -> bool:
        """Como no TQS: primeiro a janela com as restrições, depois o clique na ponta do trecho."""
        if self.planta() is None:
            self.avisar("Abra o modelador na planta para usar este comando", 4000)
            return False
        fatores = self.pedir_vinculacao()
        if fatores is None:
            return False
        self._fatores_articulacao = fatores
        return self.iniciar_ponto("articular_trecho")

    def articular_trecho(self, planta, ponto) -> bool:
        """O clique: a viga perto do ponto e a ponta do trecho pelo apoio mais perto (`ponta_do_trecho`, o mesmo gancho
        do brilho perto do apoio); uma articulação nessa ponta é retirada (o clique alterna, como no TQS)."""
        from estructo.modelo import articulacao_trecho as at
        e = planta.edificio
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None) if e is not None else None
        achado = self.j._viga_perto(pav, ponto) if pav is not None else None
        if achado is None:
            self.avisar("Articular um trecho: clique numa viga, perto do apoio")
            return False
        viga = achado[0]
        s, lado = at.ponta_do_trecho(e, viga.id, ponto)
        fatores = dict(getattr(self, "_fatores_articulacao", None) or {"flexao": 0.0})
        return self.executar("Articular um trecho",
                             lambda: at.articular_trecho(e, viga.id, s, lado, alternar=True, **fatores))

    def ligacao_pre_moldada(self, planta, ponto) -> bool:
        """PRE.6c: a calculadora da NBR 9062 na ponta da viga clicada, com a armadura e a grelha do último processamento."""
        from estructo.modelo import ligacao_calculada as lc
        from estructo.modelo.comandos import ComandoRecusado
        e = planta.edificio
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None) if e is not None else None
        achado = self.j._viga_perto(pav, ponto) if pav is not None else None
        if achado is None:
            self.avisar("Ligação pré-moldada: clique numa viga, perto do pilar")
            return False
        proc = self.j.processamentos_vigas.get(pav.id)
        feita = proc.vigas.get(achado[0].id) if proc is not None else None
        try:
            ponta = lc.na_ponta(e, achado[0].id, ponto, self.j.projeto.criterios, getattr(proc, "snapshot", None),
                                feita.armacao.barras if feita is not None and feita.armacao is not None else ())
        except ComandoRecusado as recusa:
            self.avisar(f"Ligação pré-moldada: {recusa}")
            return False
        self.j.abrir_calculadora_ligacao(ponta, lambda x, dados: self.aplicar_ligacao(e.id, x, dados))
        return True

    def aplicar_ligacao(self, edificio_id: str, ponta, dados: dict) -> bool:
        from estructo.modelo import ligacao_calculada as lc
        e = self.j._edificio_de_trabalho()
        if e is None or e.id != edificio_id:
            self.avisar("Ligação pré-moldada: o edifício dessa viga não está mais aberto")
            return False
        return self.executar("Ligação pré-moldada", lambda: lc.aplicar(e, ponta.viga_id, ponta.s, ponta.lado, dados))

    # --- Lajes ---------------------------------------------------------------------------------------------------------
    @staticmethod
    def laje_no_ponto(pav, ponto):
        """A laje do pavimento que contém o ponto (a menor, se houver mais de uma), ou None."""
        from estructo.geometria import poligonos as pg
        achadas = [(abs(pg.area_assinada(lj.contorno)), lj) for lj in pav.lajes
                   if len(lj.contorno) >= 3 and pg.ponto_no_poligono(ponto, lj.contorno) != pg.FORA]
        return min(achadas, key=lambda x: x[0])[1] if achadas else None

    @staticmethod
    def ponto_dentro(pontos):
        """Um ponto dentro do polígono clicado (o centroide de um L pode cair fora dele): o meio da primeira faixa do
        capitel poligonal; lado inclinado, o centroide (o comando de domínio recusa)."""
        from estructo.geometria import poligonos as pg
        from estructo.lajes import nervurada as nv
        try:
            x0, y0, x1, y1 = nv.retangulos_do_capitel(pontos, "x")[0]
        except (nv.ErroNervurada, IndexError):
            return pg.centroide([tuple(p) for p in pontos])
        return (x0 + x1) / 2, (y0 + y1) / 2

    def comando_de_laje(self, planta, tipo: str, pontos) -> bool:
        from estructo import criterios as cr
        from estructo.modelo import comandos_modelador as cmd
        from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
        e = planta.edificio
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None) if e is not None else None
        if pav is None:
            return False
        rotulo = {"Capitel": "Capitéis", "CapitelPoligonal": "Capitel poligonal", "InserirNervura": "Inserir nervuras",
                  "CopiarNervura": "Copiar formas de nervura", "Radier": "Radier", "EstacaRadier": "Inserir estaca"}[tipo]
        if tipo == "Radier":
            esp = cr.valor_efetivo("modelagem_radier_espessura", self.j.projeto.criterios, e.norma, edificio=e.id).valor
            padroes = self.j.projeto.padroes_titulo if self.j.projeto else []
            nome = proximo_titulo(padrao_do_tipo(padroes, "Laje"), [lj.nome for lj in pav.lajes])
            return self.executar(rotulo, lambda: cmd.lancar_radier(e, pav.id, pontos[0], pontos[1], esp, nome))
        if tipo == "EstacaRadier":
            laje = self.laje_no_ponto(pav, pontos[0])
            if laje is None:
                self.avisar(f"{rotulo}: clique dentro do radier")
                return False
            return self.executar(rotulo, lambda: cmd.inserir_estaca_radier(e, laje.id, pontos[0]))
        # capitel e nervura: a laje que contém o meio dos dois cliques (um canto no eixo serve a quatro lajes)
        ref = pontos[0] if tipo == "CopiarNervura" else ((pontos[0][0] + pontos[1][0]) / 2,
                                                         (pontos[0][1] + pontos[1][1]) / 2)
        if tipo == "CapitelPoligonal":
            ref = self.ponto_dentro(pontos)
        laje = self.laje_no_ponto(pav, ref)
        if laje is None:
            self.avisar(f"{rotulo}: o primeiro clique precisa ser numa laje")
            return False
        if tipo == "Capitel":
            return self.executar(rotulo, lambda: cmd.inserir_capitel(e, laje.id, pontos[0], pontos[1]))
        if tipo == "CapitelPoligonal":
            return self.executar(rotulo, lambda: cmd.inserir_capitel_poligonal(e, laje.id, pontos))
        if tipo == "InserirNervura":
            return self.executar(rotulo, lambda: cmd.inserir_nervura(e, laje.id, pontos[0], pontos[1]))
        destino = self.laje_no_ponto(pav, pontos[1])
        if destino is None:
            self.avisar(f"{rotulo}: o segundo clique precisa ser na laje de destino")
            return False
        return self.executar(rotulo, lambda: cmd.copiar_forma_nervura(e, laje.id, [destino.id]))

    # --- Lajes › Pré-moldados: ajustes dos painéis alveolares (PRE.8d) ---------------------------------------------------
    def pedir_folga_do_painel(self):
        """Gancho dos testes: a folga da janela «Recortar no elemento» (m) ou None (cancelada)."""
        from estructo_ui.janelas.paineis_alveolares import JanelaFolgaDoRecorte
        janela = JanelaFolgaDoRecorte(getattr(self, "_folga_do_painel", 0.01), self.j)
        return janela.folga() if janela.exec() == JanelaFolgaDoRecorte.DialogCode.Accepted else None

    def iniciar_painel_no_elemento(self) -> bool:
        if self.planta() is None:
            self.avisar("Abra o modelador na planta para usar este comando", 4000)
            return False
        folga = self.pedir_folga_do_painel()
        if folga is None:
            return False
        self._folga_do_painel = folga
        return self.iniciar_ponto("painel_no_elemento")

    def ajuste_de_painel(self, planta, tipo: str, pontos) -> bool:
        from estructo.modelo import ajustes_alveolares as aj
        e, pav_id = planta.edificio, planta.pavimento_ativo
        if e is None or not any(p.id == pav_id for p in e.pavimentos):
            return False
        if tipo == "RecortarPainel":
            return self.executar("Recortar painel", lambda: aj.recortar_painel(e, pav_id, pontos))
        if tipo == "AjustarPonta":
            return self.executar("Ajustar ponta", lambda: aj.ajustar_ponta(e, pav_id, pontos[0], pontos[1]))
        ident = aj.elemento_no_ponto(e, pav_id, pontos[0])
        if ident is None:
            self.avisar("Recortar no elemento: clique num pilar, viga, muro ou volume")
            return False
        folga = getattr(self, "_folga_do_painel", 0.01)
        return self.executar("Recortar no elemento", lambda: aj.recortar_no_elemento(e, pav_id, ident, folga))

    def retirar_ajustes_dos_paineis(self) -> bool:
        """Das lajes escolhidas."""
        from estructo.modelo import ajustes_alveolares as aj
        from estructo.modelo.elementos import LAJES_DE_PAINEIS
        e = self.j._edificio_de_trabalho()
        lajes = [x.id for p in e.pavimentos for x in p.lajes if x.id in self.j._selecao_3d and x.tipo in LAJES_DE_PAINEIS] if e is not None else []
        if not lajes:
            self.avisar("Retirar ajustes: escolha primeiro as lajes de painéis", 5000)
            return False
        return self.executar("Retirar ajustes", lambda: aj.retirar(e, lajes))

    # --- Lajes › Estacas do radier (SE.5b) -----------------------------------------------------------------------------
    def pedir_estacas(self, edificio, laje):
        """Gancho dos testes: a janela «Estacas do radier»; devolve a lista de `EstacaRadier` ou None (cancelada)."""
        from estructo import criterios as cr
        from estructo_ui.janelas.estacas_radier import JanelaEstacasRadier
        comprimento = cr.valor_efetivo("estacas_comprimento", self.j.projeto.criterios, edificio.norma, edificio=edificio.id, elemento=laje.id).valor
        janela = JanelaEstacasRadier(edificio, laje, float(comprimento), self.j)
        return janela.estacas() if janela.exec() else None

    def estacas_do_radier(self) -> bool:
        """A laje escolhida ou, sem escolha, a única do pavimento sobre base elástica."""
        from estructo.fundacoes.kv_nspt import no_solo
        from estructo.modelo import comandos_modelador as cmd
        planta = self.planta()
        e = planta.edificio if planta is not None else self.j._edificio_de_trabalho()
        if e is None:
            return False
        lajes = [lj for p in e.pavimentos for lj in p.lajes if lj.id in self.j._selecao_3d]
        if not lajes and planta is not None:
            daqui = next((p.lajes for p in e.pavimentos if p.id == planta.pavimento_ativo), [])
            lajes = [lj for lj in daqui if lj.estacas or no_solo(lj)]
        if len(lajes) != 1:
            self.avisar("Estacas do radier: escolha a laje do radier primeiro", 5000)
            return False
        estacas = self.pedir_estacas(e, lajes[0])
        return estacas is not None and self.executar("Estacas do radier", lambda: cmd.definir_estacas_radier(e, lajes[0].id, estacas))

    # --- Fundações › Vigas de rigidez (SE.3f2) --------------------------------------------------------------------------
    def pedir_vigas_de_rigidez(self, edificio, pavimento, sapata):
        """Gancho dos testes: a janela; devolve a lista de `VigaRigidez` ou None (cancelada)."""
        from estructo_ui.janelas.vigas_rigidez import JanelaVigasRigidez
        janela = JanelaVigasRigidez(edificio, pavimento, sapata, self.j)
        return janela.vigas() if janela.exec() else None

    def vigas_de_rigidez(self) -> bool:
        """Da sapata escolhida ou, sem escolha, da única do pavimento."""
        from estructo.modelo import comandos_modelador as cmd
        planta = self.planta()
        e = planta.edificio if planta is not None else self.j._edificio_de_trabalho()
        if e is None:
            return False
        sapatas = [(p, s) for p in e.pavimentos for s in p.sapatas if s.id in self.j._selecao_3d]
        if not sapatas and planta is not None:
            sapatas = [(p, s) for p in e.pavimentos if p.id == planta.pavimento_ativo for s in p.sapatas]
        if len(sapatas) != 1:
            self.avisar("Vigas de rigidez: escolha uma sapata primeiro", 5000)
            return False
        [(pav, sapata)] = sapatas
        vigas = self.pedir_vigas_de_rigidez(e, pav, sapata)
        return vigas is not None and self.executar("Vigas de rigidez", lambda: cmd.definir_vigas_rigidez(e, sapata.id, vigas))

    def vinculacoes_das_lajes(self) -> bool:
        from estructo.modelo import consultas_planta as cq
        e = self.j._edificio_de_trabalho()
        if e is None:
            return False
        lajes = [i for i in self.j._selecao_3d if self.j._tipo_do_id(e, i) == "Laje"]
        if not lajes:
            self.avisar("Vinculações: escolha as lajes primeiro", 5000)
            return False
        linhas = []
        for ident in lajes:
            nome = cm_nome(e, ident)
            linhas.extend(cq.linhas_vinculacoes(nome, cq.vinculacoes_da_laje(e, ident)))
        self.mostrar_consulta("Vinculações das lajes", linhas,
                              "Leitura clássica das bordas (placas isoladas): contínua no mesmo nível = engastada; "
                              "viga sem vizinha = apoiada; sem viga = livre. A grelha trata a continuidade sozinha.")
        return True

    # --- Modelo ---------------------------------------------------------------------------------------------------------
    def pedir_eixos(self, linhas):
        """Gancho dos testes: a tabela dos eixos; devolve {id: {"nome", "pontos"}} ou None (cancelada)."""
        from estructo_ui.janelas.modelador_dialogos import JanelaEditarEixos
        janela = JanelaEditarEixos(linhas, self.j)
        return janela.mudancas() if janela.exec() else None

    def editar_eixos(self) -> bool:
        """Modelo › Editar eixos: nome e pontas de todos os eixos numa tabela; um Ctrl+Z desfaz tudo."""
        from estructo.modelo import comandos_modelador as cmd
        e = self.j._edificio_de_trabalho()
        if e is None or not e.eixos:
            self.avisar("Editar eixos: o edifício não tem eixos (Modelo › Eixos ou Inserir eixo)", 5000)
            return False
        pedido = self.pedir_eixos([(x.id, x.nome, *x.pontos[0], *x.pontos[-1]) for x in e.eixos if len(x.pontos) == 2])
        if not pedido:
            return False
        return self.executar("Editar eixos", lambda: cmd.editar_eixos(e, pedido))

    def menu_furos(self):
        from PySide6.QtWidgets import QMenu
        j = self.j
        menu = QMenu("Furos e shafts", j)
        menu.setObjectName("menuFurosShafts")
        menu.addAction("Shaft (abertura em laje)", lambda: j.iniciar_abertura("Shaft"))
        menu.addAction("Furo em laje (passagem)", lambda: j.iniciar_abertura("Furo em laje"))
        menu.addAction("Furo em viga", lambda: j.iniciar_anotacao("furo_viga"))
        return menu

    def interferencias_de_instalacoes(self) -> bool:
        from estructo.modelo import consultas_planta as cq
        e = self.j._edificio_de_trabalho()
        if e is None:
            return False
        self.mostrar_consulta("Interferências das instalações", cq.linhas_interferencias(cq.interferencias_de_instalacoes(e)),
                              "Shafts e furos de laje sobre pilares e vigas, em todas as plantas (área comum acima de "
                              "1 mm²).")
        return True

    def regerar(self) -> bool:
        """Modelo › Regerar: redesenha todas as plantas abertas e remonta as vistas 3D a partir do modelo."""
        for planta in self.j._plantas():
            planta.redesenhar()
        self.j._recarregar_3d()
        self.avisar("Plantas e vistas 3D regeradas", 3000)
        return True

    def pedir_referencia(self):
        """Gancho dos testes: (caminho do DXF, unidade quando o DXF não diz) ou None."""
        from PySide6.QtWidgets import QFileDialog, QInputDialog
        caminho, _ = QFileDialog.getOpenFileName(self.j, "Referência externa", "", "Desenho DXF (*.dxf)")
        if not caminho:
            return None
        unidade, ok = QInputDialog.getItem(self.j, "Referência externa", "Unidade do desenho (se o DXF não disser)",
                                           ["m", "cm", "mm"], 0, False)
        return (caminho, unidade) if ok else None

    def referencia_externa(self) -> bool:
        """Modelo › Referência externa: o DXF (arquitetura) entra como fundo na planta atual, na origem do modelo."""
        from estructo.desenho import referencia_externa as rx
        e, pav = self._pavimento_de_trabalho()
        if e is None or pav is None:
            self.avisar("Escolha o pavimento de trabalho", 4000)
            return False
        pedido = self.pedir_referencia()
        if not pedido:
            return False
        caminho, unidade = pedido
        if not self.executar("Referência externa", lambda: rx.inserir_referencia(e, pav.id, caminho, unidade)):
            return False
        if not getattr(self.j, "referencias_visiveis", True):
            self.j._definir_referencias(True)
        return True

    def conectividade(self) -> bool:
        from estructo.modelo import consultas_planta as cq
        e, pav = self._pavimento_de_trabalho()
        if e is None or pav is None:
            return False
        achadas = cq.conectividade(e, pav.id)
        if achadas:
            self.j._selecionar_do_3d(frozenset(d.elemento_id for d in achadas))
        self.mostrar_consulta(f"Conectividade: {pav.nome}", cq.linhas_conectividade(achadas),
                              "Os elementos avisados ficam selecionados na planta.")
        return True

    def verificar(self) -> bool:
        """Modelo › Consistência › Verificar: a conferência rápida da planta atual numa janela só (consistência do
        projeto, interferências e conectividade da planta)."""
        from estructo.modelo import consultas_planta as cq
        e, pav = self._pavimento_de_trabalho()
        if e is None or pav is None:
            return False
        resultado = self.j.consistencia_da_planta()
        linhas = []
        if resultado is not None:
            impedimentos, observacoes = resultado
            linhas.append(("Consistência do projeto", f"{len(impedimentos)} erro(s), {len(observacoes)} observação(ões) "
                                                      "(detalhes no painel Ocorrências)"))
        interf = [i for i in (*cq.interferencias_de_pilares(e), *cq.interferencias_de_instalacoes(e))
                  if i.pavimento == pav.nome]
        linhas += cq.linhas_interferencias(interf) if interf else [("Interferências", "Nenhuma nesta planta")]
        linhas += cq.linhas_conectividade(cq.conectividade(e, pav.id))
        self.mostrar_consulta(f"Verificar: {pav.nome}", linhas)
        return True

    # --- Pilares e fundações -----------------------------------------------------------------------------------------
    def _pavimento_de_trabalho(self):
        e = self.j._edificio_de_trabalho()
        planta = self.planta()
        pav_id = planta.pavimento_ativo if planta is not None else self.j.pavimento_atual
        pav = next((p for p in e.pavimentos if p.id == pav_id), None) if e is not None else None
        return e, pav

    def pilares_nos_cruzamentos(self, janela=None) -> bool:
        """Um pilar em cada cruzamento de eixos (na janela, se dada) que ainda não tem pilar nesta planta, com a seção
        da barra de opções quando o comando Pilar está ativo (senão a padrão); um Ctrl+Z desfaz todos."""
        from estructo.modelo import comandos_modelador as cmd
        e, pav = self._pavimento_de_trabalho()
        if e is None or pav is None:
            self.avisar("Escolha o pavimento de trabalho", 4000)
            return False
        cruzamentos = cmd.cruzamentos_de_eixos(e, janela)
        if not cruzamentos:
            self.avisar("Nenhum cruzamento de eixos" + (" na janela" if janela else ": lance os eixos antes"), 6000)
            return False
        livres = cmd.pontos_sem_pilar(e, pav.id, cruzamentos)
        if not livres:
            self.avisar("Todos os cruzamentos já têm pilar", 5000)
            return False
        op = self.j._opcoes_do_lancamento() if self.j.barra_opcoes.comando == "modelagem.pilar" else {}
        pilha = self.j.pilha_desfazer
        pilha.beginMacro(f"Pilares nos cruzamentos de eixos ({len(livres)})")
        criados = []
        from estructo.modelo.elementos import sincronizar_perfil
        try:
            for x, y in livres:
                def ajustar(pilar, x=x, y=y):
                    pilar.x, pilar.y = float(x), float(y)
                    if op.get("tem_secao"):
                        for lance in pilar.lances:
                            lance.b, lance.h = op["b"], op["h"]
                    for lance in pilar.lances if op.get("perfil") else ():              # MET.20b
                        lance.perfil = op["perfil"]
                        sincronizar_perfil(lance)
                    if op:
                        from estructo.modelo import elementos as el
                        pilar.angulo, pilar.insercao = op["angulo"], op["insercao"]
                        el.definir_forma(pilar, op["forma"])
                        pilar.trabalho = op["trabalho"]
                pilar = self.j.inserir_pilar(ajustar, selecionar=False)
                if pilar is not None:
                    criados.append(pilar.nome)
        finally:
            pilha.endMacro()
        self.avisar(f"{len(criados)} pilar(es) nos cruzamentos: {', '.join(criados)}", 6000)
        return bool(criados)

    def pedir_secoes(self, nome: str, linhas):
        """Gancho dos testes: {id da planta: (b, h)} ou None."""
        from estructo_ui.janelas.modelador_dialogos import JanelaSecoesPorPlanta
        janela = JanelaSecoesPorPlanta(nome, linhas, self.j)
        return janela.secoes() if janela.exec() == JanelaSecoesPorPlanta.DialogCode.Accepted else None

    def secoes_por_planta(self) -> bool:
        from estructo.modelo import comandos_modelador as cmd
        e = self.j._edificio_de_trabalho()
        pilar = next((p for p in (e.pilares if e is not None else ()) if p.id in self.j._selecao_3d), None)
        if pilar is None:
            self.avisar("Seções por planta: escolha um pilar", 5000)
            return False
        nomes = {p.id: p.nome for p in e.pavimentos}
        cotas = {p.id: p.cota for p in e.pavimentos}
        linhas = [(l.pavimento_id, nomes.get(l.pavimento_id, "?"), l.b, l.h)
                  for l in sorted(pilar.lances, key=lambda l: cotas.get(l.pavimento_id, 0.0))]
        secoes = self.pedir_secoes(pilar.nome, linhas)
        if secoes is None:
            return False
        return self.executar("Seções por planta", lambda: cmd.secoes_por_planta(e, pilar.id, secoes))

    def propriedades_no_grupo(self, tipos, grupos, rotulo: str) -> bool:
        """O painel Propriedades do elemento escolhido aberto só nos grupos dados (os outros recolhidos)."""
        e = self.j._edificio_de_trabalho()
        if e is None or not any(self.j._tipo_do_id(e, i) in tipos for i in self.j._selecao_3d):
            self.avisar(f"{rotulo}: escolha o elemento primeiro", 5000)
            return False
        self.j._mostrar_propriedades(flutuante=True)
        self.j.inspector.focar_grupos(grupos)
        return True

    def interferencias_de_pilares(self) -> bool:
        from estructo.modelo import consultas_planta as cq
        e = self.j._edificio_de_trabalho()
        if e is None:
            return False
        achadas = cq.interferencias_de_pilares(e)
        if achadas:
            self.j._selecionar_do_3d(frozenset(i.a_id for i in achadas) | frozenset(i.b_id for i in achadas))
        self.mostrar_consulta("Interferências de pilares", cq.linhas_interferencias(achadas),
                              "Pilar sobre pilar e pilar dentro de abertura, por planta; os envolvidos ficam "
                              "escolhidos.")
        return True

    def inserir_estaca(self, planta, ponto) -> bool:
        from estructo.geometria import poligonos as pg
        from estructo.modelo import blocos as bl
        from estructo.modelo import comandos_modelador as cmd
        e, pav_id = planta.edificio, planta.pavimento_ativo
        pav = next((p for p in e.pavimentos if p.id == pav_id), None) if e is not None else None
        bloco = next((b for b in getattr(pav, "blocos", ()) or ()
                      if pg.ponto_no_poligono(ponto, bl.contorno_na_planta(b)) != pg.FORA), None)
        if bloco is None:
            self.avisar("Inserir estacas: clique dentro de um bloco sobre estacas")
            return False
        from estructo import criterios as cr
        crit = self.j.projeto.criterios if self.j.projeto else ()
        esp = cr.valor_efetivo("blocos_espacamento_min_d", crit, e.norma, edificio=e.id).valor
        folga = cr.valor_efetivo("blocos_folga_borda", crit, e.norma, edificio=e.id).valor
        return self.executar("Inserir estacas", lambda: cmd.inserir_estaca(e, bloco.id, ponto, esp, folga))

    def pedir_broca(self):
        """Gancho dos testes: (diâmetro m, profundidade m) ou None; a janela lembra o último pedido."""
        from estructo_ui.janelas.modelador_dialogos import JanelaEstacaBroca
        janela = JanelaEstacaBroca(*getattr(self, "_ultima_broca", (0.25, 2.0)), self.j)
        if janela.exec() != JanelaEstacaBroca.DialogCode.Accepted:
            return None
        pedido = janela.pedido()
        if pedido is not None:
            self._ultima_broca = pedido
        return pedido

    def inserir_broca(self, planta, ponto) -> bool:
        """BR.2: Fundações › Estaca broca, sob a viga baldrame clicada na planta ativa (`cmd.inserir_broca`)."""
        from estructo.modelo import comandos_modelador as cmd
        e, pav_id = planta.edificio, planta.pavimento_ativo
        if e is None or not pav_id:
            self.avisar("Estaca broca: abra a planta da viga baldrame")
            return False
        pedido = self.pedir_broca()
        if pedido is None:
            return False
        d, prof = pedido
        from estructo_ui.janelas import elementos as jel
        nome = jel.novo_pilar(e, self.j.projeto.padroes_titulo if self.j.projeto else None).nome    # o título padrão
        return self.executar("Estaca broca", lambda: cmd.inserir_broca(e, pav_id, ponto, d, prof, nome))

    def pedir_cota_fundacao(self):
        """Gancho dos testes: (referência, cota) ou None."""
        from estructo_ui.janelas.modelador_dialogos import JanelaCotaFundacao
        janela = JanelaCotaFundacao(0.0, self.j)
        return janela.pedido() if janela.exec() == JanelaCotaFundacao.DialogCode.Accepted else None

    def cota_fundacao(self) -> bool:
        from estructo.modelo import comandos_modelador as cmd
        e = self.j._edificio_de_trabalho()
        ids = [i for i in self.j._selecao_3d if e is not None and self.j._tipo_do_id(e, i) in ("BlocoEstacas", "Sapata", "Tubulao")]
        if not ids:
            self.avisar("Fixar cota: escolha os blocos, as sapatas ou os tubulões", 5000)
            return False
        pedido = self.pedir_cota_fundacao()
        if pedido is None:
            return False
        referencia, cota = pedido
        return self.executar("Fixar cota", lambda: cmd.fixar_cota_fundacao(e, ids, cota, referencia))

    def pedir_arquivo_importacao(self) -> str:
        """Gancho dos testes: o caminho do arquivo escolhido ("" cancelado)."""
        from PySide6.QtWidgets import QFileDialog
        caminho, _f = QFileDialog.getOpenFileName(self.j, "Importar fundação de outro programa", "",
                                                  "Projeto do SapataCalc (*.json)")
        return caminho

    def importar_fundacao(self) -> bool:
        """Fundações › Importar de outros programas: por ora o projeto do SapataCalc (app da família). A sapata vai
        para a planta em que os pilares de mesmo nome nascem."""
        import json

        from estructo.modelo import comandos_modelador as cmd
        e = self.j._edificio_de_trabalho()
        if e is None:
            return False
        caminho = self.pedir_arquivo_importacao()
        if not caminho:
            return False
        try:
            with open(caminho, encoding="utf-8") as arquivo:
                dados = json.load(arquivo)
        except (OSError, ValueError) as erro:
            self.avisar(f"Importar: não foi possível ler o arquivo ({erro})")
            return False
        nomes = [c.get("id") for c in dados.get("columns", [])] if isinstance(dados, dict) else []
        pilar = next((p for p in e.pilares if nomes and p.nome == nomes[0]), None)
        pav_id = pilar.nasce_pavimento_id if pilar is not None else self.j.pavimento_atual
        return self.executar("Importar", lambda: cmd.sapatas_do_sapatacalc(e, pav_id, dados))

    # --- TQS › Importar obra do TQS (T.1, pedido de 22/11/2026) -----------------------------------------------------------
    def pedir_importacao_tqs(self, fck: float):
        """Gancho dos testes: (EdificioPasta conferido, nome, fck) ou None se cancelado."""
        from estructo_ui.janelas.importar_tqs import DialogoImportarTQS
        dialogo = DialogoImportarTQS(fck, pai=self.j)
        return dialogo.resultado() if dialogo.exec() else None

    def importar_tqs(self) -> bool:
        """Importa um edifício do TQS (pasta) como uma OBRA NOVA (pedido do Eng. Rodrigo em 05/12/2026: «um edifício que
        foi importado do TQS entra como uma nova obra e não dentro de uma obra aberta»): plantas, pilares, vigas, lajes,
        escadas e cargas num projeto novo com o nome do edifício. A obra aberta fica intacta; se ela tem alterações não
        salvas, pergunta antes (Salvar, Descartar, Cancelar), como o Novo e o Abrir. A volta de um edifício que saiu
        daqui pelo «Enviar ao TQS» é o «Atualizar edifício» (PB.4), que mexe na obra aberta."""
        from datetime import date

        from estructo.modelo import Obra, Projeto, adicionar_edificio
        from estructo.tqs.edificio_pasta import importar
        j = self.j
        e_atual = j._edificio_de_trabalho() if j.projeto is not None else None
        pedido = self.pedir_importacao_tqs(e_atual.fck if e_atual is not None else 30.0)
        if pedido is None:
            return False
        lido, nome, fck = pedido
        try:
            edificio, avisos = importar(lido, fck, nome)
        except (OSError, ValueError) as erro:
            self.avisar(f"Importar obra do TQS: {erro}")
            return False
        if j.projeto is not None and not j.pode_descartar_alteracoes():
            return False
        # dados do cliente (pedido do Eng. Rodrigo em 19/12/2026): o «Cliente» do TQS e o CPF/CNPJ do título do edifício
        from estructo.tqs.edificio_pasta import clientes_do_tqs
        clientes, avisos_cliente = clientes_do_tqs(lido)
        avisos = [*avisos_cliente, *avisos]
        projeto = Projeto(obra=Obra(nome=nome, clientes=clientes), perfil_unidades=j.preferencias.perfil_unidades)
        # C3 (D-1660): a ligação viga–pilar com os critérios do pórtico e da grelha do TQS (CRITPOR/CRITGRE); o
        # `adicionar_edificio` só copia do escritório o que o edifício ainda não tem
        from estructo.tqs.edificio_pasta import criterios_do_tqs
        hoje = date.today().strftime("%d/%m/%Y")
        projeto.criterios.extend(criterios_do_tqs(lido, edificio, hoje))
        adicionar_edificio(projeto, edificio, hoje)
        novo = self.abrir_obra_importada(projeto)
        self.avisar(f"Obra nova {nome} importada do TQS ({len(novo.pavimentos)} plantas)", 6000)
        self.mostrar_consulta(f"Importar obra do TQS: {novo.nome}", resumo_importacao(novo, avisos),
                              f"Pasta lida: {lido.pasta}. Nada foi gravado na pasta do TQS. O edifício entrou numa "
                              "obra nova; salve-a com Ctrl+S.")
        return True

    def abrir_obra_importada(self, projeto):
        """Troca a obra aberta pela que acabou de ser lida de outro programa e abre a primeira planta acima da fundação.
        Devolve o edifício."""
        j = self.j
        j.definir_projeto(projeto)
        j.pilha_configuracoes.resetClean()          # obra nova ainda não está em disco, como o Novo projeto
        j.atualizar_estado_do_projeto()
        novo = j.projeto.edificios[-1]
        pavs = sorted(novo.pavimentos, key=lambda p: p.cota)
        alvo = next((p for p in pavs if p.tipo != "Fundação"), pavs[0] if pavs else None)
        if alvo is not None:
            from estructo_ui.navegador import alvo_do_item
            j.abrir_editor(alvo_do_item(("pavimento", novo.id, alvo.id), j._rotulos))
            indice = j.barra_topo.pavimento.findData(alvo.id)
            if indice >= 0:
                j.barra_topo.pavimento.setCurrentIndex(indice)
        return novo

    def conferir_tqs(self) -> bool:
        """TQS › Conferir aço (T.5N2c): o peso de aço de cada detalhe com armadura importada do TQS, ao lado
        do da armação calculada pelo Estructo, por bitola (`tqs.conferencia`); com os processamentos que o global já
        fez."""
        from estructo.tqs.conferencia import conferir, linhas_da_conferencia
        j = self.j
        e = j._edificio_de_trabalho() if j.projeto is not None else None
        if e is None:
            self.avisar("Conferir aço: crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)")
            return False
        confs, avisos = conferir(j.projeto, e, pilares=j.processamentos_pilares.get(e.id),
                                 sapatas=j.processamentos_sapatas.get(e.id), blocos=j.processamentos_blocos.get(e.id))
        if not confs:
            self.avisar("Conferir aço: nenhum detalhe com armadura importada do TQS", 6000)
            return False
        nota = ("Peso de aço sem perdas, pelos ferros dos dois detalhes (o do TQS e o que o Estructo faria). Sem o "
                "processamento global, pilares e fundações do Estructo saem com a armação de partida.")
        linhas = linhas_da_conferencia(confs) + [("Aviso", a) for a in avisos]
        self.mostrar_consulta(f"Conferir aço: {e.nome}", linhas, nota)
        return True

    def levar_tqs_editor(self) -> bool:
        """TQS › Ferros no editor (T.7): as posições do TQS conferidas com a tabela de ferros dele viram ferros do editor
        em todos os detalhes do edifício (`tqs.editor.levar_ao_editor`, um desfazer); o relatório por detalhe."""
        from estructo.modelo import comandos as cm
        from estructo.tqs.editor import levar_ao_editor
        j = self.j
        e = j._edificio_de_trabalho() if j.projeto is not None else None
        if e is None:
            self.avisar("Ferros no editor: crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)")
            return False
        try:
            res = levar_ao_editor(e)
        except cm.ComandoRecusado as erro:
            self.avisar(str(erro), 8000)
            return False
        if not j._executar_dominio(res.diferenca):
            return False
        nota = (f"{res.detalhes} detalhe(s), {res.posicoes} posição(ões) no editor com origem «importado do TQS»; "
                f"{res.travadas} travada(s) por divergir da tabela de ferros do TQS (Central de avisos, TQS-TAB). "
                "O Processar não refaz esses detalhes; «Refazer pelo cálculo» ou «Liberar armadura do TQS» tiram a "
                "marca.")
        self.mostrar_consulta(f"Ferros no editor: {e.nome}", res.linhas, nota)
        return True

    def promover_tqs(self) -> bool:
        """TQS › Desenho em ferros (T.8): relê o DXF de cada elemento importado como desenho (sem DWG nativo) e troca
        pela armadura do TQS o que o leitor converte e confere (`tqs.reserva_dxf.promover_todos`, um desfazer)."""
        from estructo.tqs.reserva_dxf import promover_todos
        j = self.j
        e = j._edificio_de_trabalho() if j.projeto is not None else None
        if e is None:
            self.avisar("Desenho em ferros: crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)")
            return False
        dif, linhas = promover_todos(e)
        if not linhas:
            self.avisar("Desenho em ferros: nenhum elemento entrou como desenho do DXF do TQS")
            return False
        if dif.alterados and not j._executar_dominio(dif):
            return False
        nota = (f"{len(dif.alterados)} de {len(linhas)} elemento(s) promovido(s) a ferros; os demais seguem como "
                "desenho do DXF, com o aço declarado na tabela do TQS. Corrija o DXF e promova de novo; o Detalhar "
                "refaz os detalhes promovidos.")
        self.mostrar_consulta(f"Desenho em ferros: {e.nome}", linhas, nota)
        return True

    def janela_conferir_forma(self, conferir, pasta: str, ir_para):
        """Gancho dos testes: abre a janela da conferência da fôrma (os testes trocam por uma que não bloqueia)."""
        from estructo_ui.janelas.conferir_forma_tqs import JanelaConferirForma
        janela = JanelaConferirForma(conferir, pasta, ir_para, self.j)
        if pasta:
            janela.executar()
        janela.exec()
        return janela

    def conferir_forma_tqs(self) -> bool:
        """TQS › Conferir fôrma (T.4d): cada planta importada do TQS contra o `FOR<nnnn>.DXF` da pasta dela
        (`tqs.formas_dxf.conferir_edificio`): pilares, vigas, lajes, sapatas, eixos e cotas, com o relatório por planta.
        Começa na pasta da última importação ou comparação. Só lê a pasta do TQS."""
        from estructo.tqs.formas_dxf import conferir_edificio
        from estructo_ui.janela_principal import configuracoes_do_usuario
        j = self.j
        e = j._edificio_de_trabalho() if j.projeto is not None else None
        if e is None:
            self.avisar("Conferir fôrma: crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)")
            return False
        conf = configuracoes_do_usuario()

        def conferir(pasta):
            if not pasta:
                raise ValueError("escolha a pasta do edifício do TQS")
            conf.setValue("tqs/pasta_resultados", pasta)
            return conferir_edificio(e, pasta)

        def ir_para(pav_id, diferenca):
            if diferenca.elemento_id:
                return j.ir_para_aviso(pav_id, diferenca.elemento_id)
            if diferenca.posicao is not None:
                from estructo.modelo.consistencia_planta import Marcador
                return j._apontar_erro(Marcador("TQS-FOR", "aviso", diferenca.mensagem, pav_id,
                                                tuple(diferenca.posicao), ()))
            return False

        self.janela_conferir_forma(conferir, str(conf.value("tqs/pasta_resultados", "") or ""), ir_para)
        return True

    def escolher_pasta_ida(self) -> str:
        """Gancho dos testes: a pasta onde a pasta nova da ida é criada."""
        from PySide6.QtWidgets import QFileDialog
        return QFileDialog.getExistingDirectory(self.j, "Enviar ao TQS: onde criar a pasta (fora do TQS)")

    def enviar_ao_tqs(self, pasta: str | None = None) -> str | None:
        """TQS › Enviar ao TQS (T.11c; caminho escolhido pelo Eng. Rodrigo em 27/11/2026, D-657): numa pasta NOVA
        `EST-<edifício>-<AAAAMMDD-HHMM>` (D-656) dentro da escolhida, grava o pacote de ida (`ida.json`), o roteiro de
        lançamento (`roteiro.txt`) e o DXF de fôrmas de cada planta (referência para o Modelador da V22, que não
        converte DWG em elementos). Nunca grava por cima de pasta existente. Devolve a pasta criada."""
        import datetime
        import re
        from pathlib import Path
        from estructo.tqs import ida
        from estructo.tqs.ida_roteiro import roteiro
        j = self.j
        e = j._edificio_de_trabalho() if j.projeto is not None else None
        if e is None:
            self.avisar("Enviar ao TQS: crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)")
            return None
        if pasta is None:
            pasta = self.escolher_pasta_ida()
            if not pasta:
                return None
        nome = re.sub(r"[^\w.-]+", "_", e.nome).strip("_") or "edificio"
        destino = Path(pasta) / f"EST-{nome}-{datetime.datetime.now():%Y%m%d-%H%M}"
        if destino.exists():
            self.avisar(f"Enviar ao TQS: a pasta {destino} já existe; nada foi gravado", 8000)
            return None
        destino.mkdir(parents=True)
        dados = ida.gravar(e, destino / "ida.json", j.projeto)
        (destino / "roteiro.txt").write_text(roteiro(dados), encoding="utf-8")
        # T.11e (27/11/2026): o script de montagem na V26 vai junto, para rodar ali mesmo no Python do TQS
        script = Path(__file__).resolve().parents[1] / "tools" / "tqs_ponte" / "montar_no_tqs.py"
        if script.is_file():
            import shutil
            # PB.2c (rodada PB.2b): os módulos que o montar importa vão juntos (vigia das caixas de erro, leitura de volta)
            for arq in ARQUIVOS_DA_PONTE:
                if (script.parent / arq).is_file():
                    shutil.copyfile(script.parent / arq, destino / arq)
            from estructo.tqs.ida_roteiro import script_bat
            (destino / "MONTAR-NO-TQS.bat").write_bytes(script_bat().encode("ascii"))
        from estructo_ui.janela_principal import configuracoes_do_usuario
        configuracoes_do_usuario().setValue("tqs/ultima_ida", str(destino))     # T.11f: o «Trazer resultados» a acha
        planta = j._planta_de_trabalho()
        dxfs, falhas = 0, []
        if planta is not None and getattr(planta, "edificio", None) is e:
            from estructo.desenho import config_dwg as cd
            from estructo.desenho import esquema_plotagem as ep
            from estructo_ui.planta import exportar_dxf as ex
            from estructo_ui import preferencias as pref
            try:
                config = cd.do_edificio(e.config_dwg, ep.do_edificio(e.esquema_plotagem))
            except (ep.EsquemaInvalido, cd.ConfigDwgInvalida):
                config = cd.padrao()
            tabela = pref.ler_tabelas_camadas(j.configuracoes).get("formas")
            ativo = planta.pavimento_ativo
            try:
                for k, pav in enumerate(e.pavimentos, 1):
                    planta.definir_pavimento(pav.id)
                    nome_pav = re.sub(r"[^\w.-]+", "_", pav.nome)
                    arq = destino / f"{k:02d}-{nome_pav}-formas.dxf"
                    try:
                        ex.exportar_planta_formas(planta, str(arq), config, tabela, layers_escritorio=True)
                        dxfs += 1
                    except Exception as erro:          # uma planta que falha não derruba as outras
                        falhas.append(f"{pav.nome}: {erro}")
            finally:
                planta.definir_pavimento(ativo)
        else:
            falhas.append("abra a planta do edifício para gravar também os DXF de fôrmas")
        resumo = f"{dxfs} DXF, roteiro e pacote"
        if falhas:
            resumo += "; " + "; ".join(falhas)
        self.avisar(f"Enviar ao TQS: {destino} ({resumo})", 10000)
        return str(destino)
    def conferir_montagem_tqs(self) -> bool:
        """TQS › Conferir montagem (T.11d): lê a pasta do edifício que foi montado no TQS (a mesma janela do Importar
        do TQS, para conferir cotas e repetições) e compara as plantas, os pilares, as vigas e as lajes com o edifício
        de trabalho, pelo pacote de ida dos dois (`tqs.conferir_ida`, 1 mm). Não cria edifício nem grava nada."""
        j = self.j
        e = j._edificio_de_trabalho() if j.projeto is not None else None
        if e is None:
            self.avisar("Conferir montagem: crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)")
            return False
        pedido = self.pedir_importacao_tqs(e.fck)
        if pedido is None:
            return False
        lido, _nome, fck = pedido
        res = self._conferir_montagem(e, lido, fck)
        return res is not None and res.confere

    def _conferir_montagem(self, e, lido, fck):
        """A conferência de um edifício do TQS já lido (`EdificioPasta`) contra `e`, mostrada na janela de consulta."""
        from estructo.tqs import ida
        from estructo.tqs.conferir_ida import conferir, linhas
        from estructo.tqs.edificio_pasta import importar
        try:
            montado, avisos_leitura = importar(lido, fck)
        except (OSError, ValueError) as erro:
            self.avisar(f"Conferir montagem: {erro}")
            return None
        res = conferir(ida.pacote(e), ida.pacote(montado))
        nota = (f"Pasta lida: {lido.pasta}. Nada foi gravado na pasta do TQS. Os dois edifícios em cm, pelo centro do "
                "pilar e pelo eixo da viga no centroide da seção; tolerância de 1 mm (item 1).")
        self.mostrar_consulta(f"Conferir montagem no TQS: {e.nome}",
                              linhas(res) + [("Leitura", a) for a in avisos_leitura], nota)
        return res

    def escolher_pasta_trazer(self) -> str:
        """Gancho dos testes: a pasta da ida (a que o «Enviar ao TQS» criou)."""
        from PySide6.QtWidgets import QFileDialog
        return QFileDialog.getExistingDirectory(self.j, "Trazer resultados: a pasta EST-… do «Enviar ao TQS»")

    def trazer_do_tqs(self, pasta_ida: str | None = None) -> bool:
        """TQS › Trazer resultados (T.11f, pedido de 27/11/2026: «o mínimo esforço»): pela pasta da ida (a última enviada,
        sem perguntar), acha o edifício que o script montou e processou no TQS (`tqs_edificio.json`), confere a
        montagem e abre o «Comparar resultados» já nessa pasta. Só lê a pasta do TQS."""
        import json
        from pathlib import Path
        from estructo.tqs.edificio_pasta import ler_pasta
        from estructo_ui.janela_principal import configuracoes_do_usuario
        j = self.j
        e = j._edificio_de_trabalho() if j.projeto is not None else None
        if e is None:
            self.avisar("Trazer resultados: crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)")
            return False
        conf = configuracoes_do_usuario()
        if pasta_ida is None:
            pasta_ida = str(conf.value("tqs/ultima_ida", "") or "")
            if not (Path(pasta_ida) / "tqs_edificio.json").is_file():
                pasta_ida = self.escolher_pasta_trazer()
                if not pasta_ida:
                    return False
        arq = Path(pasta_ida) / "tqs_edificio.json"
        if not arq.is_file():
            self.avisar(f"Trazer resultados: {arq} não existe; monte o edifício no TQS pelo MONTAR-NO-TQS.bat dessa pasta",
                        10000)
            return False
        montado = json.loads(arq.read_text(encoding="utf-8"))
        pasta_tqs = montado.get("pasta", "")
        try:
            lido = ler_pasta(pasta_tqs)
        except (OSError, ValueError) as erro:
            self.avisar(f"Trazer resultados: {erro}")
            return False
        faltam = [p.nome for p in lido.plantas if p.cota is None or p.altura is None]
        if faltam:
            self.avisar(f"Trazer resultados: sem as listagens de pisos de {', '.join(faltam)}; processe o edifício no TQS "
                        "e traga de novo", 10000)
            return False
        if self._conferir_montagem(e, lido, e.fck) is None:
            return False
        conf.setValue("tqs/pasta_resultados", pasta_tqs)
        from estructo.tqs.conferir_ida import processado_no_tqs
        if not montado.get("processado") and not processado_no_tqs(arq, pasta_tqs):
            self.avisar("Trazer resultados: o edifício foi montado sem processar; processe no TQS para comparar os "
                        "resultados", 10000)
            return True
        # o Estructo também precisa do processamento dele: se faltar, roda o global (vigas, pilares e fundações) antes
        if j.processamentos_pilares.get(e.id) is None or not any(p.id in j.processamentos_vigas for p in e.pavimentos):
            grupos = ("formas", "grelhas", "portico", "vigas", "pilares", "fundacoes")    # DIMENSIONAR, juntos
            if j.processar_global(grupos, "Processamento global para comparar com o TQS", e) is None:
                return True
        self.comparar_tqs()
        return True

    def confirmar_atualizacao_tqs(self, titulo: str, linhas: list[tuple[str, str]]) -> bool:
        """Gancho dos testes: mostra o que muda e pergunta se aplica."""
        from PySide6.QtWidgets import QMessageBox
        caixa = QMessageBox(QMessageBox.Icon.Question, titulo, linhas[0][1] + ". Aplicar ao edifício?",
                            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, self.j)
        caixa.setDetailedText("\n".join(f"{r}: {t}" for r, t in linhas[1:]))
        caixa.button(QMessageBox.StandardButton.Yes).setText("Aplicar")
        caixa.button(QMessageBox.StandardButton.No).setText("Cancelar")
        return caixa.exec() == QMessageBox.StandardButton.Yes

    def atualizar_original_tqs(self, pasta_ida: str | None = None) -> bool:
        """TQS › Atualizar edifício (PB.4, ponte sem perda, pedido do Eng. Rodrigo em 05/12/2026): o edifício que foi
        ao TQS pelo «Enviar ao TQS» e foi mexido lá volta como ATUALIZAÇÃO deste edifício, não como outro. Base = o
        `ida.json` da pasta da ida (com os ids); o que o TQS mudou em relação a ela entra por comando de domínio (um
        Ctrl+Z); o que também mudou aqui depois do envio fica como está (conflito, listado); critérios do edifício só
        com o `volta.json` (`estructo.tqs.atualizar_original`, D-1119). Só lê a pasta do TQS."""
        import json
        from pathlib import Path
        from estructo.tqs import atualizar_original as ao
        from estructo.tqs import ida
        from estructo.tqs import volta as vt
        from estructo.tqs.edificio_pasta import importar, ler_pasta
        from estructo_ui.janela_principal import configuracoes_do_usuario
        rotulo = "Atualizar edifício"
        j = self.j
        e = j._edificio_de_trabalho() if j.projeto is not None else None
        if e is None:
            self.avisar(f"{rotulo}: crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)")
            return False
        if pasta_ida is None:
            pasta_ida = str(configuracoes_do_usuario().value("tqs/ultima_ida", "") or "")
            if not (Path(pasta_ida) / "tqs_edificio.json").is_file():
                pasta_ida = self.escolher_pasta_trazer()
                if not pasta_ida:
                    return False
        arq_ida, arq_tqs = Path(pasta_ida) / "ida.json", Path(pasta_ida) / "tqs_edificio.json"
        for arq in (arq_ida, arq_tqs):
            if not arq.is_file():
                self.avisar(f"{rotulo}: {arq} não existe; envie ao TQS e monte pelo MONTAR-NO-TQS.bat", 10000)
                return False
        try:
            base = json.loads(arq_ida.read_text(encoding="utf-8"))
            lido = ler_pasta(json.loads(arq_tqs.read_text(encoding="utf-8")).get("pasta", ""))
            faltam = [p.nome for p in lido.plantas if p.cota is None or p.altura is None]
            if faltam:
                raise ValueError(f"sem as listagens de pisos de {', '.join(faltam)}; processe no TQS e traga de novo")
            datas = [p.ldf.stat().st_mtime for p in lido.plantas if p.ldf is not None and p.ldf.is_file()]
            avisos: list[str] = []
            volta = vt.ler(Path(lido.pasta).name, mais_novo_que=max(datas) if datas else None, avisos=avisos)
            montado, _avisos = importar(lido, e.fck, volta=volta)
            plano = ao.planejar(e, base, ida.pacote(montado), montado, com_criterios=volta is not None)
        except (OSError, ValueError) as erro:
            self.avisar(f"{rotulo}: {erro}", 10000)
            return False
        linhas = plano.linhas + [("Aviso", a) for a in avisos]
        titulo = f"Atualizar {e.nome} pelo TQS"
        if plano.vazia:
            self.mostrar_consulta(titulo, linhas, f"Pasta lida: {lido.pasta}. Nada foi gravado na pasta do TQS.")
            return True
        if not self.confirmar_atualizacao_tqs(titulo, linhas):
            return False
        dif = plano.diferenca
        if not dif.vazia and not j._executar_dominio(dif):
            if not dif.apagados or not j._executar_dominio(plano.sem_apagar()):
                return False
            self.avisar(f"{rotulo}: os elementos apagados no TQS ficaram (a validação recusou apagar); apague à mão",
                        10000)
        if plano.criterios:                     # critérios do edifício: como os Dados do edifício (fora do Ctrl+Z)
            import copy
            from estructo_ui.janelas.edificio import SubstituirEdificio
            novo = copy.deepcopy(e)
            ao.aplicar_criterios(novo, plano.criterios)
            j._configurar(SubstituirEdificio(j.projeto, e, novo))
        self.avisar(f"{rotulo}: {linhas[0][1]}", 8000)
        return True

    def janela_comparar_tqs(self, comparar, pavimentos, pasta, pavimento_atual, comparar_pilares=None,
                            comparar_fundacoes=None, comparar_equilibrio=None):
        """Gancho dos testes: abre a janela da comparação (os testes trocam por uma que não bloqueia)."""
        from estructo_ui.janelas.comparar_tqs import JanelaCompararTQS
        janela = JanelaCompararTQS(comparar, pavimentos, pasta, pavimento_atual, self.j,
                                   comparar_pilares=comparar_pilares, comparar_fundacoes=comparar_fundacoes,
                                   comparar_equilibrio=comparar_equilibrio)
        if pasta:
            janela.executar()
        janela.exec()
        return janela

    def comparar_tqs(self) -> bool:
        """TQS › Comparar resultados (T.12a): esforços, reações, flexão e cisalhamento das vigas da planta do TQS (listagens
        VGESFS e RELGER) ao lado das do Estructo, com as hipóteses dos dois; pilares por lance (T.12c: SELEC, LISPIL,
        CARPIL) e blocos (T.12d: BLOCO.LST, PORLID.TXT); soma das reações por caso (T.12e: FORnnnn.Lst). Usa o processamento das vigas já feito
        pelo global (cálculo nunca na linha da interface); a pasta do TQS só é lida."""
        from estructo import __version__
        from estructo.tqs import comparar_vigas as cv
        from estructo_ui.janela_principal import configuracoes_do_usuario
        j = self.j
        e = j._edificio_de_trabalho() if j.projeto is not None else None
        if e is None:
            self.avisar("Comparar resultados: crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)")
            return False
        conf = configuracoes_do_usuario()

        def comparar(pasta, planta, pav_id):
            if not pasta or not planta:
                raise ValueError("escolha a pasta do edifício do TQS e a planta")
            conf.setValue("tqs/pasta_resultados", pasta)
            proc = j.processamentos_vigas.get(pav_id)
            if proc is None:
                raise ValueError("o pavimento ainda não foi processado no Estructo: rode o Processamento global "
                                 "(Dimensionar) e compare de novo")
            esforcos, relger, avisos = cv.ler_planta(pasta, planta)
            tev, av_tev = cv.ler_tev_planta(pasta, planta)
            comps, mais = cv.comparar_pavimento(esforcos, proc, relger, versao_estructo=str(__version__), tev=tev,
                                                modelo_vi=e.modelo_estrutural == "VI")
            return comps, avisos + av_tev + mais

        def comparar_pilares(pasta):
            """T.12c: pilares do edifício inteiro, lance a lance (SELEC, LISPIL e CARPIL do TQS)."""
            from estructo.tqs import comparar_pilares as cp
            if not pasta:
                raise ValueError("escolha a pasta do edifício do TQS")
            conf.setValue("tqs/pasta_resultados", pasta)
            proc = j.processamentos_pilares.get(e.id)
            if proc is None:
                raise ValueError("os pilares ainda não foram processados no Estructo: rode o Processamento global "
                                 "(Dimensionar) e compare de novo")
            selec, lispil, carpil, avisos = cp.ler_pilares(pasta)
            estructo = cp.lances_do_estructo(proc)
            if proc.portico is None:
                avisos.append("o processamento dos pilares não guardou o pórtico: o N das verticais do Estructo "
                              "fica em branco (rode o Processamento global de novo)")
            comps, mais = cp.comparar_edificio(selec, lispil, carpil, estructo, versao_estructo=str(__version__))
            return comps, avisos + mais

        def comparar_fundacoes(pasta):
            """T.12d: blocos sobre estacas do edifício (BLOCO.LST e PORLID.TXT do TQS)."""
            from estructo.tqs import comparar_fundacoes as cf
            if not pasta:
                raise ValueError("escolha a pasta do edifício do TQS")
            conf.setValue("tqs/pasta_resultados", pasta)
            proc = j.processamentos_blocos.get(e.id)
            if proc is None:
                raise ValueError("as fundações ainda não foram processadas no Estructo: rode o Processamento global "
                                 "(Dimensionar) e compare de novo")
            blocos, cargas, avisos = cf.ler_fundacoes(pasta)
            comps, mais = cf.comparar_edificio(blocos, cargas, cf.blocos_do_estructo(proc))
            return comps, avisos + mais

        def comparar_equilibrio(pasta):
            """T.12e: soma das reações por caso do pórtico (FORnnnn.Lst do TQS × pórtico do Estructo)."""
            from estructo.tqs import comparar_cargas as cc
            if not pasta:
                raise ValueError("escolha a pasta do edifício do TQS")
            conf.setValue("tqs/pasta_resultados", pasta)
            proc = j.processamentos_pilares.get(e.id)
            if proc is None or proc.portico is None:
                raise ValueError("o pórtico ainda não foi processado no Estructo: rode o Processamento global "
                                 "(Dimensionar) e compare de novo")
            somas, avisos = cc.ler_pasta(pasta)
            return cc.comparar(somas, cc.somas_do_estructo(proc.portico)), avisos

        pavs = [(p.id, p.nome) for p in sorted(e.pavimentos, key=lambda p: p.cota)]
        self.janela_comparar_tqs(comparar, pavs, str(conf.value("tqs/pasta_resultados", "") or ""), j.pavimento_atual,
                                 comparar_pilares, comparar_fundacoes, comparar_equilibrio)
        return True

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
                              "Área em planta e centro de gravidade, coordenadas da planta (os furos do contorno da "
                              "laje são descontados; as aberturas hospedadas, como shafts, não).")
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
        usados = {d.nome for d in pav.desenhos}
        n = 1
        while f"TG{n}" in usados:
            n += 1
        desenho = DesenhoPlanta("Tag", f"TG{n}", pontos=[tuple(q) for q in pontos[:2]],
                                **campos_chamada_detalhe(pav.desenhos))
        return self.j._executar_dominio(cm.criar(e, desenho, pav_id))

    def _vistas(self):
        return self.j._plantas(), self.j._vistas_3d()

    def menu_isolar(self):
        from PySide6.QtWidgets import QMenu
        menu = QMenu("Isolar / ocultar", self.j)
        menu.addAction("Isolar a seleção", self.isolar)
        menu.addAction("Ocultar a seleção", self.ocultar)
        menu.addAction("Mostrar tudo", self.mostrar_tudo)
        menu.addSeparator()
        menu.addMenu(self.j.layers.menu(menu))
        if self.j.conjuntos.tem_aco():                      # MET.26
            menu.addMenu(self.j.conjuntos.menu(menu))
        menu.addMenu(self.j.grupos.menu(menu))              # MET.22g
        self.j.vistas_desenho.no_menu(menu)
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
                ids |= {x.id for x in getattr(pav, "tubuloes", ())}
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


def cm_nome(edificio, ident: str) -> str:
    from estructo.modelo import comandos as cm
    return getattr(cm.localizar(edificio, ident)[3], "nome", ident)


def resumo_importacao(edificio, avisos: list[str]) -> list[tuple[str, str]]:
    """Relatório da importação do TQS (rótulo, valor) para a janela de consulta: uma linha por planta com as
    contagens, o total de pilares e os avisos numerados (T.1)."""
    linhas = []
    for p in sorted(edificio.pavimentos, key=lambda p: p.cota):
        pilares = sum(1 for x in edificio.pilares if x.nasce_pavimento_id == p.id)
        cargas = (sum(len(v.cargas) for v in p.vigas) + sum(len(lj.cargas) + len(lj.cargas_lineares) for lj in p.lajes)
                  + len(p.cargas_pontuais))
        rep = f" × {p.repeticoes}" if p.repeticoes > 1 else ""
        blocos = f", {len(p.blocos)} blocos" if p.blocos else ""        # T.1c
        linhas.append((f"{p.nome} ({p.tipo}, cota {p.cota:.2f} m, pé-direito {p.pe_direito:.2f} m{rep})",
                       f"{len(p.vigas)} vigas, {len(p.lajes)} lajes, {len(p.escadas)} escadas, {pilares} pilares "
                       f"nascendo{blocos}, {cargas} cargas"))
    barras = f", {len(edificio.barras_metalicas)} barras metálicas" if edificio.barras_metalicas else ""
    linhas.append(("Total", f"{len(edificio.pilares)} pilares{barras}"))
    linhas += [(f"Aviso {k}", a) for k, a in enumerate(avisos, start=1)]
    return linhas

"""O editor de desenho das peças metálicas (MET.30, pedido do Eng. Rodrigo de 25/12/2026: «específico para estruturas metálicas, aonde será
possível adicionar cotas, símbolo de solda, tags»; «com as mesmas ferramentas» do editor de desenhos de fabricação que ele usa).

A mesma janela do editor de armaduras (arquivo, desfazer, escala, níveis, capturas, detalhe seguinte da pasta), com as ferramentas, as
propriedades e a lista lateral da fabricação no lugar das de ferros. O editor do concreto não muda."""
from __future__ import annotations

import copy
import re

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QDialog, QDoubleSpinBox, QInputDialog, QLabel, QLineEdit, QListWidgetItem, QPushButton

from estructo.aplicacoes import metalica_editor as me
from estructo.aplicacoes import metalica_propriedades as mp
from estructo.aplicacoes import metalica_refazer as mr
from estructo.aplicacoes import metalica_vistas_da_peca as vp
from estructo.desenho import comandos_documento as cd
from estructo.desenho import cotas_metalica as cm
from estructo.desenho import ferramentas_metalica as fm
from estructo.desenho import simbolos_metalica as sm
from estructo_ui.desenho2d.metalica_vista import VistaMetalica
from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
from estructo_ui.folha.propriedades_editor import PainelPropriedades

M = fm.PREFIXO
CORTE, SECAO, VISTA = M + "Criar corte", M + "Corte de seção", M + "Criar vista"
SOLDA = M + "Símbolo de solda"
# botão → ferramenta
FERRAMENTAS = {
    **{i: M + n for i, n in {
        "cota_ortogonal": "Cota ortogonal", "cota_horizontal": "Cota horizontal", "cota_vertical": "Cota vertical", "cota_livre": "Cota livre",
        "cota_paralela": "Cota paralela", "cota_perpendicular": "Cota perpendicular", "cota_acumulada": "Cota acumulada", "cota_angular": "Cota angular",
        "cota_curva": "Cota curva", "cota_raio": "Cota de raio", "cota_diametro": "Cota de diâmetro", "cota_mais": "Adicionar ponto à cota",
        "cota_menos": "Remover ponto da cota", "cota_linha": "Mover linha de cota", "cota_combinar": "Combinar cotas", "solda": "Símbolo de solda",
        "solda_filete": "Solda de filete", "solda_dois_lados": "Filete dos dois lados", "solda_contorno": "Filete em todo o contorno",
        "solda_meio_v": "Solda de meio V", "solda_v": "Solda em V", "solda_cordao": "Cordão de solda", "solda_corte": "Filete em corte",
        "tag_espessura": "Espessura da peça", "tag_dimensao": "Dimensão da peça", "tag_marca_dimensao": "Marca e dimensão", "seta_mais": "Adicionar seta",
        "marca": "Marca da peça", "nota_associativa": "Nota associativa", "marca_furos": "Marca de furos", "texto": "Texto", "texto_linha": "Texto com linha",
        "nivel": "Nível", "revisao": "Revisão", "marca_corte": "Marca de corte", "marca_detalhe": "Marca de detalhe", "vista_detalhe": "Vista de detalhe",
        "corte_secao": "Corte de seção", "criar_corte": "Criar corte", "criar_vista": "Criar vista", "mover_vista": "Mover vista",
        "aparar": "Aparar", "prolongar": "Prolongar", "quebrar": "Quebrar linha", "dividir": "Dividir linha", "paralela": "Cópia paralela",
        "arredondar": "Arredondar canto"}.items()},
    "linha": "Linha", "polilinha": "Polilinha", "retangulo": "Retângulo", "poligono": "Polígono", "circulo": "Círculo", "arco": "Arco",
    "hachura": "Hachura", "hachura_contorno": "Hachura por contorno", "hachura_retangulo": "Hachura retangular", "mover": "Mover", "copiar": "Copiar",
    "rodar": "Rodar", "espelhar": "Espelhar", "escalar": "Escalar"}
DADOS_DA_PECA = (("Marca", "<marca>"), ("Espessura", "<espessura>"), ("Dimensão", "<dimensao>"), ("Comprimento", "<comprimento>"), ("Aço", "<aco>"),
                 ("Tipo", "<tipo>"), ("Solda", "<solda>"), ("Conjunto", "<conjunto>"), ("Quantidade", "<quantidade>"), ("Peso", "<peso>"))
TAGS = tuple(M + n for n in ("Marca da peça", "Espessura da peça", "Dimensão da peça", "Marca e dimensão"))
SOLDAS_PRONTAS = tuple(M + n for n in ("Solda de filete", "Filete dos dois lados", "Filete em todo o contorno", "Solda de meio V", "Solda em V"))
COM_TEXTO = {M + "Texto": "Texto", M + "Texto com linha": "Texto com linha", M + "Nível": "Nível", M + "Nota associativa": "Nota associativa"}
COM_NUMERO = {M + "Vista de detalhe": ("fator", "Ampliação da vista (vezes)", 2.0, 1.1, 20.0, 1), M + "Dividir linha": ("partes", "Em quantas partes", 2, 2, 200, 0),
              M + "Cópia paralela": ("distancia", "Distância em mm (0: pelo segundo clique)", 0.0, 0.0, 100000.0, 1),
              M + "Filete em corte": ("perna", "Perna do filete (mm)", 6.0, 1.0, 100.0, 1),
              M + "Arredondar canto": ("raio", "Raio em mm (0: só fecha o canto)", 0.0, 0.0, 10000.0, 1)}


def ribbon_da_metalica(extra=()):
    from estructo_ui.ribbon import GRANDE, PEQUENO, AbaRibbon, Etapa, GrupoRibbon, ItemRibbon, Ribbon

    def g(i, rotulo, icone):
        return ItemRibbon(f"editor.{i}", rotulo, icone, GRANDE)

    def p(i, rotulo, icone):
        return ItemRibbon(f"editor.{i}", rotulo, icone, PEQUENO)
    historico = GrupoRibbon("Histórico", (p("selecionar", "Selecionar", "selecionar"), p("desfazer", "Desfazer", "desfazer"), p("refazer", "Refazer", "refazer"),
                                          *(p(f"extra{k}", t, "ok") for k, (t, _n, _a) in enumerate(extra))))
    cotas = GrupoRibbon("Cotas", (g("cota_ortogonal", "Ortogonal", "cota_ortogonal"), p("cota_horizontal", "Horizontal", "cota_linear"),
                                  p("cota_vertical", "Vertical", "cota_vertical"), p("cota_livre", "Livre", "cota_livre"), p("cota_paralela", "Paralela", "cota_paralela"),
                                  p("cota_perpendicular", "Perpendicular", "cota_perpendicular"), p("cota_acumulada", "Acumulada", "cota_acumulada"),
                                  p("cota_angular", "Angular", "cota_angular"), p("cota_curva", "Curva", "cota_arco"), p("cota_raio", "Raio", "cota_raio"),
                                  p("cota_diametro", "Diâmetro", "cota_diametro")))
    editar_cota = GrupoRibbon("Editar cota", (p("cota_mais", "Adicionar ponto", "cota_ponto_mais"), p("cota_menos", "Remover ponto", "cota_ponto_menos"),
                                              p("cota_linha", "Mover linha", "cota_mover_linha"), p("cota_combinar", "Combinar", "cota_combinar")))
    solda = GrupoRibbon("Solda", (g("solda", "Símbolo", "simbolo_solda"), g("solda_modelo", "Do modelo", "solda_do_modelo"),
                                  p("soldas_todas", "Do modelo em todas", "marcar_todas"), p("solda_filete", "Filete", "solda_filete"),
                                  p("solda_dois_lados", "Filete dos dois lados", "solda_dois_lados"), p("solda_contorno", "Filete no contorno", "solda_contorno"),
                                  p("solda_meio_v", "Meio V", "solda_meio_v"), p("solda_v", "Em V", "solda_v"),
                                  p("solda_cordao", "Cordão", "solda_cordao"), p("solda_corte", "Filete em corte", "solda_corte")))
    tags = GrupoRibbon("Tags da peça", (g("marca", "Marca da peça", "marca_da_peca"), g("tag_espessura", "Espessura", "tag_espessura"),
                                        g("tag_dimensao", "Dimensão", "tag_dimensao"), p("tag_marca_dimensao", "Marca e dimensão", "tag_marca_dimensao"),
                                        p("nota_associativa", "Nota com dados", "nota_associativa"), p("marca_furos", "Marca de furos", "marca_furos")))
    textos = GrupoRibbon("Texto livre", (g("texto_linha", "Texto com linha", "chamada"), p("texto", "Texto", "texto_moldura"),
                                         p("nivel", "Nível", "nivel_vista"), p("revisao", "Revisão", "triangulo_revisao")))
    chamadas = GrupoRibbon("Organizar", (p("seta_mais", "Adicionar seta", "seta_mais"), p("arrumar", "Arrumar tags", "arrumar_marcas"),
                                         p("marcar_todas", "Marcar todas as peças", "marcar_todas")))
    vistas = GrupoRibbon("Vistas", (g("corte_secao", "Corte de seção", "vista_corte"), g("criar_vista", "Criar vista", "vista3d"),
                                    g("vista_detalhe", "Vista de detalhe", "vista_detalhe"), p("criar_corte", "Corte por linha", "plano_corte"), p("mover_vista", "Mover vista", "mover"),
                                    p("marca_corte", "Marca de corte", "plano_corte"), p("marca_detalhe", "Marca de detalhe", "chamada_detalhe")))
    modelo = GrupoRibbon("Modelo", (g("refazer_modelo", "Refazer do modelo", "vista_atualizar"),))
    anotar = AbaRibbon("Cotas e vistas", (historico, cotas, editar_cota, vistas, modelo))
    tags_e_solda = AbaRibbon("Tags e solda", (historico, tags, textos, chamadas, solda))
    desenhar = AbaRibbon("Desenho", (
        historico,
        GrupoRibbon("Linhas", (g("linha", "Linha", "linha"), g("polilinha", "Polilinha", "polilinha"), g("retangulo", "Retângulo", "retangulo"),
                               p("poligono", "Polígono", "poligono"), p("circulo", "Círculo", "circulo"), p("arco", "Arco", "arco"))),
        GrupoRibbon("Editar linha", (g("aparar", "Aparar", "aparar_linha"), g("prolongar", "Prolongar", "prolongar_linha"), p("quebrar", "Quebrar", "quebrar_linha"),
                                     p("dividir", "Dividir", "dividir_partes"), p("paralela", "Cópia paralela", "copia_paralela"),
                                     p("arredondar", "Arredondar canto", "arredondar_canto"))),
        GrupoRibbon("Preencher", (g("hachura", "Hachura", "hachura"), p("hachura_contorno", "Por contorno", "hachura"),
                                  p("hachura_retangulo", "Retangular", "hachura_retangulo"))),
        GrupoRibbon("Biblioteca", (g("detalhe_tipico", "Detalhe típico", "detalhe_tipico"),))))
    modificar = AbaRibbon("Modificar", (
        historico,
        GrupoRibbon("Posição", (g("mover", "Mover", "mover"), g("copiar", "Copiar", "copiar"), g("rodar", "Rodar", "rodar"))),
        GrupoRibbon("Forma", (g("espelhar", "Espelhar", "espelhar"), g("escalar", "Escalar", "escalar"))),
        GrupoRibbon("Seleção", (g("propriedades", "Propriedades", "propriedades_faixa"), g("apagar", "Apagar", "apagar"),
                                g("semelhantes", "Selecionar semelhantes", "semelhantes")))))
    exibir = AbaRibbon("Exibir", (
        GrupoRibbon("Vista", (g("enquadrar", "Enquadrar", "enquadrar"),)),
        GrupoRibbon("Níveis", (g("novo_nivel", "Novo nível", "nivel"), g("renomear_nivel", "Renomear", "texto"), g("apagar_nivel", "Apagar nível", "apagar"),
                               p("levar_ao_nivel", "Levar ao nível", "camadas")))))
    return Ribbon((Etapa(1, "Editor", "armaduras", (anotar, tags_e_solda, desenhar, modificar)),), exibir, ())


class PropriedadesMetalica(PainelPropriedades):
    """Cota, marca e solda na barra lateral."""

    def atualizar(self) -> None:
        super().atualizar()
        sel = self._selecionados()
        if len(sel) < 2 or set(cm.grupo_de(self.vista.doc, sel[0].id)) != {o.id for o in sel}:
            return
        c = cm.corrente_de(self.vista.doc, sel[0].id)
        if c is not None:
            self._rotulo("Corrente de cotas", f"{len(c.pontos) - 1} trechos")
            doc = self.vista.doc
            self._rotulo("Medidas (mm)", "  ".join(c.textos.get(k) or cm.medida(doc, o.anotacao)
                                                   for k, o in enumerate(cm.trechos(c.pontos, c.direcao, c.posicao, c.nivel))))
        elif sel[0].conjunto.startswith(cm.MARCA):
            self._rotulo("Marca", " / ".join(o.anotacao.texto for o in sel if o.anotacao is not None and o.anotacao.texto))
            self._botao_de_propriedades(sel[0].id)

    def _rotulo(self, nome: str, texto: str) -> None:
        w = QLabel(texto)
        w.setObjectName("prop" + nome.split()[0])
        w.setWordWrap(True)
        self.form.addRow(nome, w)

    def _botao_de_propriedades(self, ident: str) -> None:
        b = QPushButton("Propriedades…")
        b.setObjectName("propAbrir")
        b.clicked.connect(lambda: self.vista.propriedadesPedidas.emit(ident))
        self.form.addRow(b)

    def _altura(self, o) -> None:
        w = QDoubleSpinBox()
        w.setObjectName("propAltura")
        w.setRange(1.0, 20.0)
        w.setDecimals(1)
        w.setSuffix(" mm")
        w.setValue(float(o.anotacao.altura_texto))
        w.editingFinished.connect(lambda: abs(w.value() - o.anotacao.altura_texto) > 1e-6 and self._anotacao(o.id, altura_texto=w.value()))
        self.form.addRow("Altura", w)
        self.campos["altura"] = w

    def _outro(self, o) -> None:
        d = o.anotacao
        if d is None:
            return
        if d.tipo == "Solda":
            self._rotulo("Solda", sm.descricao(d.conteudo))
            self._setas(d)
        elif d.tipo == "Marca":
            if "\n" in d.texto:
                self._rotulo("Texto", d.texto)
            else:
                self._campo_de_texto(o, True)
            m = QComboBox()
            m.setObjectName("propMoldura")
            m.addItems(sm.MOLDURAS)
            m.setCurrentText(d.conteudo.get("moldura") or sm.MOLDURAS[0])
            m.currentTextChanged.connect(lambda t: self._anotacao(o.id, conteudo={**d.conteudo, "moldura": t}))
            self.form.addRow("Moldura", m)
            self.campos["moldura"] = m
            self._setas(d)
        elif d.modo_cota == cm.MODO:
            self._rotulo("Medida", cm.medida(self.vista.doc, d))
            self._campo_de_texto(o, False)
        else:
            return
        self._altura(o)
        self._botao_de_propriedades(o.id)

    def _setas(self, d) -> None:
        if len(d.pontos) > 1:
            n = sm.setas(d)
            self._rotulo("Linha", f"{n} seta{'s' if n > 1 else ''}" + (f", {k} dobra{'s' if k > 1 else ''}" if (k := len(sm.dobras(d))) else ""))

    def _campo_de_texto(self, o, obrigatorio: bool) -> None:
        w = QLineEdit(o.anotacao.texto)
        w.setObjectName("propTexto")
        if not obrigatorio:
            w.setPlaceholderText("a medida")
        w.editingFinished.connect(lambda: w.text() != o.anotacao.texto and (w.text().strip() or not obrigatorio) and self._anotacao(o.id, texto=w.text().strip()))
        self.form.addRow("Texto", w)
        self.campos["texto"] = w


class JanelaDesenhoMetalica(JanelaDocumentoProjeto):
    TITULO_CONFIRMAR = "Desenho da peça metálica"
    VISTA = VistaMetalica
    ferramentas_do_ribbon = FERRAMENTAS

    def __init__(self, doc, parent=None, projeto=None, edificio=None, rascunho: bool = False) -> None:
        self.ultima_solda, self.altura, self.moldura = None, fm.TEXTO_MM, sm.MOLDURAS[0]
        self._numeros: dict[str, float] = {}
        self._da_vista: dict = {}                             # a última escala, cotas e linhas encobertas das vistas criadas
        self._peca: vp.Peca | None = None
        super().__init__(doc, parent, projeto=projeto, edificio=edificio, rascunho=rascunho)
        self.setObjectName("janelaDesenhoMetalica")
        self.botao_3d.hide()                                  # «Ferros em 3D»: aqui não há ferros
        self.botao_igualar.hide()                             # peças iguais já saem na mesma marca
        self.vista.propriedadesPedidas.connect(self.abrir_propriedades)
        self.vista.acaoPedida.connect(self.acao_pedida)
        self.vista.propriedadesDaVista.connect(self.propriedades_da_vista)
        self._avisar_desatualizado()

    # --- o que troca na janela ----------------------------------------------------------------------------------------
    def criar_ribbon(self, extra):
        return ribbon_da_metalica(extra)

    def criar_propriedades(self):
        return PropriedadesMetalica(self.vista, self)

    def acoes_proprias(self) -> dict:
        return {"solda_modelo": lambda: self.usar(SOLDA, do_modelo=True), "soldas_todas": lambda: self.vista.comando_documento(me.marcar_todas, com_solda=True),
                "marcar_todas": lambda: self.vista.comando_documento(me.marcar_todas, self.moldura), "arrumar": self.arrumar_marcas,
                "propriedades": self.propriedades_da_selecao, "refazer_modelo": self.refazer_do_modelo}

    def campos_alterados(self) -> dict:
        """As vistas criadas também entram nos dados do desenho e, do que a folha gerou, o que se editou (`metalica_refazer.originais`)."""
        campos = super().campos_alterados()
        if getattr(self, "descartar_pedido", False):
            return campos
        doc, feitas = self.vista.doc, self.vista.historico.desfazer_pilha
        if "objetos" in campos and vp.e_de_peca(doc):
            campos["aplicacao"] = {**copy.deepcopy(doc.aplicacao), "originais": mr.originais(self.original, doc, feitas)}
        elif doc.aplicacao != self.original.aplicacao:
            campos["aplicacao"] = doc.aplicacao
        if self.original.desatualizado and any(d.descricao in (mr.DESCRICAO, mp.DO_MODELO) for d in feitas):
            campos["desatualizado"] = False
        return campos

    def _mostrar_escala_do_detalhe(self) -> None:
        """A linha de cima também mostra a escala trocada aqui (MET.28b)."""
        super()._mostrar_escala_do_detalhe()
        self.estado.setText(re.sub(r", escala 1:\d+ •", f", escala 1:{int(self.vista.doc.escala)} •", self.estado.text()))

    # --- a peça do modelo (MET.30b) -----------------------------------------------------------------------------------
    def trocar_documento(self, doc) -> None:
        self._peca = None
        super().trocar_documento(doc)
        self._avisar_desatualizado()

    def _avisar_desatualizado(self) -> None:
        if self.original.desatualizado and vp.e_de_peca(self.original):
            self.mensagem.setText("⚠ A peça mudou no modelo depois deste desenho: «Refazer do modelo» a atualiza e mantém o que foi editado")

    def _do_modelo(self, conta, texto: str):
        """`conta()` fora da linha da tela (a fabricação da obra inteira leva segundos); None com a recusa na mensagem."""
        if self.projeto is None or self.edificio is None:
            self.mensagem.setText("Abra o desenho da peça pelo projeto: a vista sai do modelo")
            return None
        from estructo_ui.janelas import em_segundo_plano
        try:
            return em_segundo_plano.executar(conta, texto, self)
        except cd.ComandoRecusado as recusa:
            self.mensagem.setText(str(recusa)[0].upper() + str(recusa)[1:])
            return None

    def peca_do_modelo(self) -> vp.Peca | None:
        doc = self.vista.doc
        if self._peca is not None and self._peca.ancoras == doc.aplicacao.get("ancoras"):
            return vp.com_a_interrupcao(self._peca, doc)
        self._peca = self._do_modelo(lambda: vp.peca_do_documento(self.edificio, self.projeto.criterios, doc), f"Lendo {doc.nome} no modelo…")
        return self._peca

    def refazer_do_modelo(self) -> bool:
        """O desenho com a peça de agora e as edições dele, num passo de desfazer; o que não tem mais lugar é mostrado antes."""
        doc, original, feitas = self.vista.doc, self.original, list(self.vista.historico.desfazer_pilha)
        r = self._do_modelo(lambda: mr.refazer(self.edificio, self.projeto.criterios, doc, mr.base_do_desenho(original, feitas) if vp.e_de_peca(doc) else None),
                            f"Refazendo {doc.nome} com o modelo de agora…")
        if r is None:
            return False
        if r.igual and not original.desatualizado:
            self.mensagem.setText(f"{doc.nome} já está como no modelo")
            return False
        if r.avisos and not self.confirmar("Refazer do modelo? Confira depois:\n\n• " + "\n• ".join(r.avisos)):
            return False
        if not self.vista.executar(r.diferenca):
            return False
        self.vista.selecionar([])
        mantidas = ", com o que foi editado à mão" if r.mantidas else ""
        self.mensagem.setText(f"{doc.nome} refeito do modelo{mantidas}. Ctrl+Z volta")
        return True

    # --- a lista das peças no lugar da conferência dos ferros -------------------------------------------------------
    def _conferir(self) -> None:
        self.titulo_adotada.hide()
        self.tabela_adotada.hide()
        pecas = me.pecas(self.vista.doc)
        self.conferencia.clear()
        for x in pecas:
            solda = f"\n{sm.descricao(x['solda'])}" if x["solda"] else ""
            item = QListWidgetItem(f"{'✓' if x['marcada'] else '○'} {x['marca']}  {x['tipo']}" + ("" if x["marcada"] else ", sem marca no desenho") + solda)
            item.setData(Qt.ItemDataRole.UserRole, x["marca"])
            self.conferencia.addItem(item)
        faltam = sum(not x["marcada"] for x in pecas)
        self.titulo_conferencia.setText("Peças do desenho" + (f": {faltam} sem marca" if faltam else ": todas com marca" if pecas else ""))
        self.titulo_conferencia.setVisible(bool(pecas))
        self.conferencia.setVisible(bool(pecas))

    def _selecionar_aviso(self, item: QListWidgetItem) -> None:
        """Clique na peça da lista: a marca dela no desenho ou, sem marca, os traços da peça."""
        doc, marca = self.vista.doc, item.data(Qt.ItemDataRole.UserRole)
        ids = [o.id for o in doc.objetos if o.anotacao is not None and me._citada(marca, [o.anotacao.texto]) and (o.anotacao.tipo == "Marca" or o.conjunto.startswith(cm.MARCA))]
        if not ids:
            folga = 1e-3
            caixas = [x["caixa"] for x in doc.aplicacao.get("pecas_no_desenho") or () if x["marca"] == marca]
            ids = [o.id for o in doc.objetos if o.primitiva is not None and o.primitiva.tipo in ("Linha", "Polilinha") and not o.conjunto and
                   any(all(c[0] - folga <= x <= c[2] + folga and c[1] - folga <= y <= c[3] + folga for x, y in o.primitiva.pontos) for c in caixas)]
        self.vista.selecionar(ids)

    # --- ferramentas --------------------------------------------------------------------------------------------------
    def usar(self, nome: str, do_modelo: bool = False) -> bool:
        if not nome.startswith(M):
            return super().usar(nome)
        opcoes = self._opcoes(nome, do_modelo)
        self.vista.setFocus()
        if opcoes is None or not self.vista.iniciar_ferramenta(nome, **opcoes):
            self.botao_selecionar.setChecked(True)
            return False
        return True

    def _opcoes(self, nome: str, do_modelo: bool) -> dict | None:
        if nome == SOLDA and not do_modelo:
            r = self.perguntar_solda(self.ultima_solda, self.altura, True)
            if r is None:
                return None
            self.ultima_solda, self.altura = r
            return {"espec": r[0], "altura": r[1]}
        if nome in COM_TEXTO:
            nota, nivel = nome == M + "Nota associativa", nome == M + "Nível"
            r = self.perguntar_marca(COM_TEXTO[nome], "<marca>" if nota else "", "Nível" if nivel else self.moldura, self.altura, DADOS_DA_PECA if nota else ())
            if r is None:
                return None
            self.altura = r["altura"]
            if not nivel:
                self.moldura = r["moldura"]
            return r
        if nome == M + "Revisão":
            t = self.perguntar_linha("Revisão", "Número da revisão:", "1")
            return None if not t else {"texto": t}
        if nome == SECAO:                                    # MET.30g: direto ao desenho; as propriedades da vista mudam o resto depois
            peca = self.peca_do_modelo()
            return None if peca is None else {"peca": peca}
        if nome in (CORTE, VISTA):
            return self._opcoes_da_vista(nome)
        if nome in COM_NUMERO:
            chave, rotulo, padrao, menor, maior, casas = COM_NUMERO[nome]
            v = self.perguntar_numero(nome[len(M):], rotulo, self._numeros.get(nome, padrao), menor, maior, casas)
            if v is None:
                return None
            self._numeros[nome] = v
            return {chave: v}
        if nome in SOLDAS_PRONTAS:
            return {"tamanho": self._ultima_perna(), "altura": self.altura}
        return {"moldura": self.moldura, "altura": self.altura} if nome in TAGS else {}

    def _ultima_perna(self) -> str:
        q = (self.ultima_solda or {}).get("abaixo") or {}
        return q.get("tamanho") if q.get("tipo") == "Filete" and q.get("tamanho") else "6"

    def _opcoes_da_vista(self, nome: str) -> dict | None:
        peca = self.peca_do_modelo()
        if peca is None:
            return None
        antes = {"escala": int(self.vista.doc.escala), "cotas": True, "ocultas": True} | self._da_vista
        r = self.perguntar_corte(fm.letra_livre(self.vista.doc), antes) if nome == CORTE else self.perguntar_vista(peca, antes)
        if r is None:
            return None
        self._da_vista = self._da_vista | r
        opcoes = {k: r[k] for k in ("escala", "cotas", "ocultas") if k in r and not (k == "escala" and nome == CORTE)} | {"peca": peca}
        return opcoes | ({"profundidade": {"tudo": 0.0, "clique": -1.0}.get(r["ate"], r["distancia"])} if nome == CORTE else {"olhar": r["olhar"]})

    def arrumar_marcas(self) -> bool:
        return self.vista.comando_documento(me.arrumar_marcas, list(self.vista.selecionados))

    def acao_pedida(self, acao: str, ident: str) -> None:
        if acao == "propriedades":
            self.abrir_propriedades(ident)
        elif acao == "arrumar":
            self.vista.comando_documento(me.arrumar_marcas, [ident])
        elif acao == "tirar_seta":
            self.vista.comando_documento(fm.sem_a_seta, ident, self.vista._ultimo_ponto or (0.0, 0.0))
        elif acao == "endireitar":
            self.vista.comando_documento(fm.sem_dobras, ident)
        elif acao == "apagar":
            self.apagar_selecao()
        else:
            if acao == "Adicionar seta":                     # a clicada, mesmo com outras escolhidas
                self.vista.selecionar([ident])
            self.usar({"mover": "Mover", "copiar": "Copiar"}.get(acao, M + acao))

    # --- a vista (MET.30d) --------------------------------------------------------------------------------------------
    def propriedades_da_vista(self, nome: str) -> bool:
        """O título, a escala e o que a vista mostra, num passo de desfazer."""
        doc, original, feitas = self.vista.doc, self.original, list(self.vista.historico.desfazer_pilha)
        p = mp.ler(doc, nome)
        r = self.perguntar_propriedades_da_vista(p, mp.como_se_chama(doc, nome))
        if r is None:
            return False
        avisos: list[str] = []

        def refazer(novo, trocas, interrupcao=None, antes=()):
            feito = mr.refazer(self.edificio, self.projeto.criterios, novo, mr.base_do_desenho(original, [*feitas, *antes]), trocas, interrupcao)
            avisos.extend((["a peça mudou no modelo: o desenho inteiro é atualizado, não só esta vista"] if feito.mudou else []) + feito.avisos)
            return feito.diferenca
        if mp.pede_modelo(p, r):
            dif = self._do_modelo(lambda: mp.alterar(doc, nome, refazer=refazer, **r), f"Refazendo {doc.nome} com o modelo de agora…")
        else:
            try:
                dif = mp.alterar(doc, nome, **r)
            except cd.ComandoRecusado as recusa:
                self.mensagem.setText(str(recusa)[0].upper() + str(recusa)[1:])
                return False
        if dif is None or avisos and not self.confirmar("Mudar a vista? Ela é desenhada de novo do modelo. Confira:\n\n• " + "\n• ".join(dict.fromkeys(avisos))):
            return False
        if not self.vista.executar(dif):
            return False
        self.vista.selecionar([])
        self.mensagem.setText("Vista alterada. Ctrl+Z volta")
        return True

    def perguntar_propriedades_da_vista(self, p: mp.Propriedades, nome: str) -> dict | None:
        from estructo_ui.janelas.desenho_metalica import JanelaPropriedadesDaVista
        j = JanelaPropriedadesDaVista(p, nome, int(self.vista.doc.escala), self)
        return j.valores() if j.exec() == QDialog.DialogCode.Accepted else None

    # --- propriedades -------------------------------------------------------------------------------------------------
    def propriedades_da_selecao(self) -> bool:
        if not self.vista.selecionados:
            self.vista.escolher_antes("Propriedades: clique na cota, na marca ou na solda", self.propriedades_da_selecao)
            return True
        return self.abrir_propriedades(self.vista.selecionados[0])

    def abrir_propriedades(self, ident: str) -> bool:
        """A janela do que foi clicado; o que a folha gerou (corrente ou chamada) passa a ser editável."""
        doc = self.vista.doc
        o = next((x for x in doc.objetos if x.id == ident), None)
        if o is None:
            return False
        d = o.anotacao
        if d is not None and d.tipo == "Solda":
            r = self.perguntar_solda(d.conteudo, d.altura_texto, False)
            setas = {k: v for k, v in d.conteudo.items() if k == "setas"}
            return r is not None and self.vista.comando_documento(cd.editar_anotacao, ident, conteudo={**r[0], **setas}, altura_texto=r[1])
        if cm.corrente_de(doc, ident) is not None:
            return self._propriedades_da_cota(ident)
        if o.conjunto.startswith(cm.MARCA) and (d is None or d.tipo != "Marca"):
            dif = fm.marca_editavel(doc, ident)
            if dif is not None:
                m = dif.criados[0].objeto.anotacao
                r = self.perguntar_marca("Marca", m.texto, m.conteudo["moldura"], m.altura_texto, (), False)
                if r is None:
                    return False
                if r["texto"] != m.texto:
                    m.conteudo.pop("modelo", None)
                m.texto, m.altura_texto, m.conteudo = r["texto"], r["altura"], {**m.conteudo, "moldura": r["moldura"]}
                feito = self.vista.executar(dif)
                self.vista.selecionar([dif.criados[0].id])
                return feito
        if d is not None and d.modo_cota == cm.MODO and d.tipo.startswith("Cota"):
            r = self.perguntar_cota(cm.medida(doc, d), d.texto, d.altura_texto)
            return r is not None and self.vista.comando_documento(cd.editar_anotacao, ident, texto=r["texto"], altura_texto=r["altura"])
        if d is not None and d.tipo in ("Marca", "Texto"):
            marca = d.tipo == "Marca"
            if marca and d.conteudo.get("origem") == "peca" and len(d.pontos) > 1:
                return self._propriedades_da_tag(ident, d)
            r = self.perguntar_marca("Marca" if marca else "Texto", d.texto, (d.conteudo or {}).get("moldura", sm.MOLDURAS[0]) if marca else sm.MOLDURAS[0],
                                     d.altura_texto, (), False, marca)
            return r is not None and self.vista.comando_documento(cd.editar_anotacao, ident, texto=r["texto"], altura_texto=r["altura"],
                                                                  **({"conteudo": {**d.conteudo, "moldura": r["moldura"]}} if marca else {}))
        self.mensagem.setText("Escolha uma cota, uma marca, um texto ou um símbolo de solda")
        return False

    def _propriedades_da_tag(self, ident: str, d) -> bool:
        """A tag que lê da peça se edita pelo modelo dela: «e = <espessura>»."""
        doc, modelo = self.vista.doc, d.conteudo.get("modelo") or ""
        try:
            era = fm.lida_no_ponto(doc, d, tuple(d.pontos[0])) if modelo else None
            peca = era[1] if era else fm.peca_apontada(doc, tuple(d.pontos[0]))
            modelo = modelo if era else ""                   # o texto foi trocado à mão
        except cd.ComandoRecusado:
            peca, modelo = None, ""
        r = self.perguntar_marca("Tag da peça", modelo or d.texto, d.conteudo.get("moldura", sm.MOLDURAS[0]), d.altura_texto, DADOS_DA_PECA if peca else (), False)
        if r is None:
            return False
        conteudo, texto = {**{k: v for k, v in d.conteudo.items() if k != "modelo"}, "moldura": r["moldura"]}, r["texto"]
        if peca and "<" in texto:
            try:
                conteudo["modelo"], texto = texto, fm.texto_associado(doc, texto, peca)
            except cd.ComandoRecusado as recusa:
                self.mensagem.setText(str(recusa)[0].upper() + str(recusa)[1:])
                return False
        return self.vista.comando_documento(cd.editar_anotacao, ident, texto=texto, altura_texto=r["altura"], conteudo=conteudo)

    def _propriedades_da_cota(self, ident: str) -> bool:
        doc = self.vista.doc
        c, k = cm.corrente_de(doc, ident), cm.trecho_de(doc, ident)
        cota = cm.trechos(c.pontos, c.direcao, c.posicao, c.nivel)[k].anotacao
        altura = next((x.anotacao.altura_texto for x in doc.objetos if x.id in c.ids and x.anotacao is not None), fm.TEXTO_MM)
        r = self.perguntar_cota(cm.medida(doc, cota), c.textos.get(k, ""), altura)
        if r is None or r["texto"] == c.textos.get(k, "") and abs(r["altura"] - altura) < 1e-6:
            return False
        return self.vista.comando_documento(cm.com_o_texto, ident, k, r["texto"], r["altura"])

    # --- perguntas (ganchos dos testes) ---------------------------------------------------------------------------------
    def perguntar_solda(self, espec, altura: float, inserir: bool) -> tuple[dict, float] | None:
        from estructo_ui.janelas.desenho_metalica import JanelaSolda
        j = JanelaSolda(espec, altura, self, inserir)
        return (j.valores(), j.altura.value()) if j.exec() == QDialog.DialogCode.Accepted else None

    def perguntar_marca(self, titulo: str, texto: str, moldura: str, altura: float, campos=(), inserir: bool = True, com_moldura: bool = True) -> dict | None:
        from estructo_ui.janelas.desenho_metalica import JanelaTexto
        j = JanelaTexto(titulo, texto, moldura, altura, campos, self, inserir, com_moldura)
        return j.valores() if j.exec() == QDialog.DialogCode.Accepted else None

    def perguntar_cota(self, medida: str, texto: str, altura: float) -> dict | None:
        from estructo_ui.janelas.desenho_metalica import JanelaCota
        j = JanelaCota(medida, texto, altura, self)
        return j.valores() if j.exec() == QDialog.DialogCode.Accepted else None

    def perguntar_corte(self, letra: str, antes: dict) -> dict | None:
        from estructo_ui.janelas.desenho_metalica import JanelaCorte
        j = JanelaCorte(letra, **{k: v for k, v in antes.items() if k not in ("olhar", "escala")}, parent=self)
        return j.valores() if j.exec() == QDialog.DialogCode.Accepted else None

    def janela_da_vista(self, peca: vp.Peca, antes: dict):
        from estructo_ui.janelas.desenho_metalica import JanelaVista

        def desenhar(olhar: str, escala: int, cotas: bool, ocultas: bool) -> list:
            feita = vp.desenhar(peca, vp.vista_inteira(peca, olhar, escala, cotas, ocultas), escala)
            return [(o.primitiva, o.nivel == fm.N_OCULTA) for o in feita.objetos if o.primitiva is not None]
        return JanelaVista(vp.olhares(peca), vp.isometricas(), desenhar, lambda olhar: vp.escala_sugerida(peca, olhar, self.vista.doc.escala), **{k: antes[k] for k in ("olhar", "escala", "cotas", "ocultas") if k in antes}, parent=self)

    def perguntar_vista(self, peca: vp.Peca, antes: dict) -> dict | None:
        j = self.janela_da_vista(peca, antes)
        return j.valores() if j.exec() == QDialog.DialogCode.Accepted else None

    def perguntar_numero(self, titulo: str, rotulo: str, valor: float, menor: float, maior: float, casas: int) -> float | None:
        v, ok = QInputDialog.getDouble(self, titulo, rotulo + ":", valor, menor, maior, casas)
        return v if ok else None

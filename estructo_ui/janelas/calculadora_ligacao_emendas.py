"""MET.14l: os campos da emenda de pilar e da emenda de cantoneira na calculadora «Ligação metálica», com as de tubo, a chapa divisória e a chapa no meio da MET.14l2."""
from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QComboBox

from estructo.aco import ligacao_emenda_chapa as emc
from estructo.aco import ligacao_emenda_tubo as et
from estructo.aco import ligacao_emendas as em
from estructo.aco import ligacao_tipos as lt
from estructo_ui.ferramenta_isolada import campo_numero, secao_formulario

EMENDA = "emenda"
TIPOS = (lt.EMENDA_PILAR, lt.EMENDA_L)
NOMES = {lt.EMENDA_PILAR: ("Pilar de cima", "Pilar de baixo"), lt.EMENDA_L: ("Barra", "")}                 # a barra que traz os esforços e a presa
DA_CANTONEIRA = {**em.DA_CANTONEIRA, emc.L_MEIO: "Chapa no meio de duas cantoneiras"}
ORELHAS = {(2, True): "Duas, à direita e à esquerda", (2, False): "Duas, na frente e atrás", (4, True): "Quatro, uma em cada face"}         # (quantas, se nas mesas)
DIVISORIA, MONTAGEM = "divisoria", "montagem"

# As emendas em que os campos divididos com os outros tipos mudam de sentido: campo da janela → rótulo. Os que não estão aqui somem.
CAMPOS = {
    et.CAIXA: {"t_tala": "Espessura, direita e esquerda", "placa_y": "Largura, direita e esquerda", "t_chapa": "Espessura, frente e trás", "altura_chapa": "Largura, frente e trás",
               "cobre": "Solda no pilar de baixo", "folga": "Folga", "mesa_colunas": "Filas, direita e esquerda (mm)", "gabarito_mesa": "Entre colunas, direita e esquerda",
               "colunas": "Filas, frente e trás (mm)", "alturas": "Colunas, frente e trás (mm)", "perna_mesa": "Perna, direita e esquerda", "perna_alma": "Perna, frente e trás"},
    MONTAGEM: {"t_tala": "Espessura da orelha", "altura_chapa": "Comprimento da orelha", "largura_chapa": "Quanto a orelha sai do tubo", "t_chapa": "Espessura das chapas de montagem",
               "folga": "Abertura da raiz", "colunas": "Da ponta do tubo aos furos (mm)", "alturas": "Da face do tubo aos furos (mm)", "perna_alma": "Perna da orelha no tubo"},
    et.PRONTA: {},
    DIVISORIA: {"t_tala": "Espessura das talas das mesas", "placa_x": "Divisória, na direção da alma", "placa_y": "Divisória, na direção das mesas", "t_chapa": "Espessura da cantoneira",
                "altura_chapa": "Comprimento da cantoneira", "largura_chapa": "Aba da cantoneira", "colunas": "Filas na alma (mm)", "alturas": "Furos ao longo da alma (mm)",
                "mesa_colunas": "Filas nas mesas (mm)", "gabarito_mesa": "Entre colunas nas mesas"},
    emc.L_MEIO: {"t_chapa": "Espessura da do meio", "altura_chapa": "Altura da do meio", "t_tala": "Espessura da das abas livres", "folga": "Folga", "colunas": "Furos na aba da altura (mm)",
                 "alturas": "Da quina aos furos (mm)", "mesa_colunas": "Furos na aba livre (mm)", "gabarito_mesa": "Da quina aos furos na aba livre"}}
DICAS = {
    et.CAIXA: {"alturas": "Do eixo do tubo a cada furo, com sinal, separadas por ponto e vírgula", "cobre": "Quanto cada chapa desce sobre o pilar de baixo, em que se solda"},
    MONTAGEM: {"colunas": "Da ponta do tubo a cada furo, separadas por ponto e vírgula; repetem-se no outro pilar", "alturas": "Da face do tubo à linha dos furos da orelha"}}

NOTA_CONTATO = ("Pontas encostadas (D-4270): a compressão passa de um pilar ao outro por contato, o que pede as pontas cortadas em serra ou usinadas, em esquadro (NBR 8800, 6.1.6). Tração, "
                "cortante e o lado que o momento abre são das {pecas}. {quanto}A emenda precisa ainda segurar as peças na montagem e a tração de 4.13.8, contra o colapso progressivo: acrescente esse caso.")
NOTA_FOLGA = "Emenda sem contato: toda a força passa pelas {pecas} e pelos parafusos. A tração de 4.13.8, contra o colapso progressivo, entra como mais um caso."
NOTA_CHAPAS = ("Chapas de topo: a compressão passa de uma chapa à outra por contato, e a tração, pelos parafusos, com o efeito de alavanca que sai da análise. A tração de 4.13.8, contra o colapso "
               "progressivo, entra como mais um caso.")
NOTA_CALCOS = "Calços (D-4271): soltos, de {t} mm no parafuso mais desfavorável. Não levam força e {efeito} (6.5.7.2)."
NOTA_L = ("Emenda da cantoneira (D-4272): a força corre no centro de gravidade da barra, e os dois lados são iguais. A análise deixa a barra livre para se deslocar para o lado; a seção líquida dela, "
          "com estes furos, e a flambagem entre apoios são conferidas no dimensionamento da barra. Barra comprimida tem mínimos próprios em 6.1.6.2.")
NOTA_L_MEIO = ("Emenda de duas cantoneiras (D-4276): a força é a das duas juntas, no centro de gravidade do par, e passa toda pelos parafusos. A seção líquida das cantoneiras e a das chapas são "
               "conferidas aqui. A flambagem entre apoios fica no dimensionamento da barra, que precisa das chapas espaçadoras. Barra comprimida tem mínimos próprios em 6.1.6.2.")
NOTA_DIVISORIA = ("Chapa divisória (D-4275): os pilares se apoiam nela, e as duas faces têm de ser usinadas ou planas. As cantoneiras das almas a prendem e levam o cortante junto com as talas.")
NOTA_PORCA = ("A porca fica dentro do tubo (D-4273): a obra precisa de janela de acesso, de porca presa por dentro na fábrica ou de parafuso de um lado só. A janela não é descontada, e o parafuso de "
              "um lado só tem resistência própria, do fabricante, que não é a calculada aqui.")
NOTA_PRONTA = ("Solda de topo pronta (D-4274): penetração total em toda a volta, com chapa de espera por dentro, conferida pelo metal-base do tubo mais fino, em tensão elástica. As orelhas não contam. "
               "Confira também a montagem, com os esforços dela. A tração de 4.13.8, contra o colapso progressivo, entra como mais um caso.")
NOTA_MONTAGEM = ("Na montagem (D-4274), antes da solda de topo, a força passa toda pelas orelhas. Os casos têm de ser os dessa etapa: peso próprio, vento e desaprumo, que o programa não cria. "
                 "Confira também a emenda pronta.")


class EmendaDaLigacao:
    def __init__(self) -> None:
        self.como, self.mesas, self.alinhado, self.barra, self.etapa, self.orelhas = (QComboBox() for _ in range(6))
        for w, itens in ((self.como, em.COMO), (self.mesas, em.NAS_MESAS), (self.alinhado, em.ALINHADOS), (self.barra, DA_CANTONEIRA), (self.etapa, et.ETAPAS), (self.orelhas, ORELHAS)):
            self._listar(w, itens)
        self.tubo = False                                   # se os pilares são tubos: a lista de «Tipo» é outra
        self.mesas.setToolTip("Onde ficam as talas das mesas. Dos dois lados, cada parafuso resiste em dois planos de corte")
        self.alinhado.setToolTip("Quando os dois pilares têm alturas diferentes: o que se mantém na mesma linha. O programa põe os calços que faltarem")
        self.barra.setToolTip("O que liga uma ponta à outra. Por dentro ou por fora, a cobrejunta é uma cantoneira só")
        self.etapa.setToolTip("São duas contas: pronta, a força passa pela solda de topo; na montagem, só pelas orelhas parafusadas")
        self.orelhas.setToolTip("Em que faces do tubo ficam as orelhas que seguram o pilar enquanto se solda")
        self.encostadas = QCheckBox("Pontas encostadas, uma apoiada na outra")
        self.encostadas.setToolTip("A compressão passa pelo contato, e as pontas têm de ser cortadas em serra ou usinadas. Desmarcada, fica a folga da seção das chapas")
        self.encostadas.setChecked(True)
        self.alma = QCheckBox("Talas na alma, uma de cada lado")
        self.alma.setChecked(True)
        self.divisoria = QCheckBox("Chapa divisória entre as pontas")
        self.divisoria.setToolTip("Uma chapa deitada entre os dois pilares, presa nas almas por quatro cantoneiras. Vai com as pontas encostadas nela e as talas por fora das mesas")
        self.na_livre = QCheckBox("Outra chapa por cima das abas livres")
        self.t_dentro = campo_numero(3, 100, em.Emenda.t_dentro, 1, "mm")
        self.recuo = campo_numero(et.RECUO_MINIMO, 200, em.Emenda.recuo, 0, "mm")
        self.recuo.setToolTip("Da ponta do tubo à orelha e da face dele às chapas de montagem, para se soldar em toda a volta")
        self.t_divisoria = campo_numero(emc.MENOR_DIVISORIA, 100, 19.0, 1, "mm")
        self.gabarito = campo_numero(0, 2000, em.Emenda.gabarito, 1, "mm")
        self.gabarito.setToolTip("Entre as duas filas de furos da divisória, uma de cada lado da alma")
        self.sobe = campo_numero(-200, 200, em.Emenda.sobe, 1, "mm")
        self.sobe.setToolTip("Quanto a chapa do meio passa da quina das cantoneiras. Centrada no eixo do par, ela não flete no vão entre as pontas")
        self.secoes = {EMENDA: secao_formulario("Emenda", "‖", (
            ("Tipo", self.como), ("Etapa", self.etapa), ("Orelhas", self.orelhas), ("Recuo para soldar", self.recuo), ("Talas das mesas", self.mesas), ("Espessura das de dentro", self.t_dentro),
            ("Pilares alinhados", self.alinhado), (None, self.encostadas), (None, self.alma), (None, self.divisoria), ("Espessura da divisória", self.t_divisoria),
            ("Entre colunas na divisória", self.gabarito), ("Tipo", self.barra), (None, self.na_livre), ("Chapa acima da quina", self.sobe)))}

    @staticmethod
    def _listar(w: QComboBox, itens: dict) -> None:
        for dado, rotulo in itens.items():
            w.addItem(rotulo, dado)

    def por_perfil(self, pilar: lt.Barra | None) -> None:
        """As emendas do perfil I ou as do tubo. O tipo que as duas têm fica escolhido."""
        if (tubo := et.e_tubo(pilar)) is self.tubo:
            return
        self.tubo, antes = tubo, self.como.currentData()
        self.como.blockSignals(True)
        self.como.clear()
        self._listar(self.como, et.COMO if tubo else em.COMO)
        self.como.setCurrentIndex(max(self.como.findData(antes), 0))
        self.como.blockSignals(False)

    # --- o que se vê ------------------------------------------------------------------------------------------------
    @staticmethod
    def itens(tipo: str) -> list[tuple[str, str]]:
        return [(EMENDA, "Emenda")] if tipo in TIPOS else []

    def qual(self, tipo: str) -> str:
        """A chave em `CAMPOS`, ou nada nas que usam os campos como os outros tipos."""
        if tipo == lt.EMENDA_L:
            return emc.L_MEIO if self.barra.currentData() == emc.L_MEIO else ""
        if tipo != lt.EMENDA_PILAR:
            return ""
        if (como := self.como.currentData()) == et.OBRA:
            return self.etapa.currentData()
        return et.CAIXA if como == et.CAIXA else DIVISORIA if self._com_divisoria() else ""

    def campos(self, tipo: str) -> dict[str, tuple[str, str]] | None:
        """Os campos das chapas, dos parafusos e das soldas que se veem: nome → (rótulo, dica)."""
        if not (qual := self.qual(tipo)):
            return None
        somem = {"folga"} if qual == et.CAIXA and self.encostadas.isChecked() else {"t_tala", "mesa_colunas", "gabarito_mesa"} if qual == emc.L_MEIO and not self.na_livre.isChecked() else set()
        return {k: (v, DICAS.get(qual, {}).get(k, "")) for k, v in CAMPOS[qual].items() if k not in somem}

    def resumos(self, tipo: str) -> dict[str, str]:
        curto = {em.L_FORA: "cantoneira por fora", em.L_DENTRO: "cantoneira por dentro", em.L_CHAPAS: "chapas nas abas", em.L_DUPLA: "dos dois lados", em.TRASPASSE: "traspasse",
                 emc.L_MEIO: "chapa no meio"}
        se = {et.PRONTA: "solda de topo", MONTAGEM: "orelhas de montagem", DIVISORIA: "chapa divisória"}.get(self.qual(tipo))
        return {EMENDA: curto[self.barra.currentData()] if tipo == lt.EMENDA_L else se or ("chapas de topo" if self.como.currentData() == em.CHAPAS else "pontas encostadas" if self.encostadas.isChecked() else "com folga")}

    def com_talas(self, tipo: str) -> bool:
        return tipo == lt.EMENDA_PILAR and self.como.currentData() == em.TALAS

    def com_chapas(self, tipo: str) -> bool:
        return tipo == lt.EMENDA_PILAR and self.como.currentData() == em.CHAPAS

    def _com_divisoria(self) -> bool:
        return not self.tubo and self.como.currentData() == em.TALAS and self.divisoria.isChecked()

    def tem_chapa(self, tipo: str) -> bool:
        """Se a ligação leva chapas: no traspasse uma barra se parafusa na outra, e a solda de topo não leva nenhuma."""
        return self.tem_parafusos(tipo) and (tipo != lt.EMENDA_L or self.barra.currentData() != em.TRASPASSE)

    def tem_parafusos(self, tipo: str) -> bool:
        return self.qual(tipo) != et.PRONTA

    def tem_soldas(self, tipo: str) -> bool:
        return self.com_chapas(tipo) or self.qual(tipo) in (et.CAIXA, MONTAGEM)

    def nas_mesas(self, tipo: str) -> bool:
        """Se há filas de parafusos nas mesas, ou nas faces do tubo que fazem o papel delas."""
        return self.com_talas(tipo) or self.qual(tipo) == et.CAIXA

    def nas_abas_livres(self) -> bool:
        return self.barra.currentData() != emc.L_MEIO or self.na_livre.isChecked()

    def mede_rigidez(self, tipo: str) -> bool:
        return tipo != lt.EMENDA_L and self.como.currentData() != et.OBRA

    def nome_da_chapa(self, tipo: str) -> str | None:
        if not self.tem_chapa(tipo):
            return None
        novo = {et.CAIXA: "Chapas das faces", MONTAGEM: "Orelhas e chapas", DIVISORIA: "Talas e cantoneiras", emc.L_MEIO: "Chapas" if self.na_livre.isChecked() else "Chapa no meio"}.get(self.qual(tipo))
        return novo or ("Cobrejunta" if tipo == lt.EMENDA_L else "Chapas de topo" if self.com_chapas(tipo) else "Talas")

    def folga(self, tipo: str) -> bool:
        return self.tem_chapa(tipo) if tipo == lt.EMENDA_L else self.com_talas(tipo) and not self.encostadas.isChecked()

    def mostrar_campos(self, tipo: str) -> None:
        pilar, mesas, qual = tipo == lt.EMENDA_PILAR, self.mesas.currentData(), self.qual(tipo)
        talas, obra = self.com_talas(tipo) and qual != DIVISORIA, pilar and self.como.currentData() == et.OBRA
        form = self.secoes[EMENDA].layout_conteudo.itemAt(0).layout()
        for w, sim in ((self.como, pilar), (self.mesas, talas), (self.t_dentro, talas and mesas != em.FORA), (self.alinhado, pilar and self.como.currentData() in em.COMO), (self.encostadas, talas or qual == et.CAIXA),
                       (self.alma, talas), (self.divisoria, self.com_talas(tipo)), (self.t_divisoria, qual == DIVISORIA), (self.gabarito, qual == DIVISORIA), (self.etapa, obra),
                       (self.orelhas, qual == MONTAGEM), (self.recuo, qual == MONTAGEM), (self.barra, not pilar), (self.na_livre, qual == emc.L_MEIO), (self.sobe, qual == emc.L_MEIO)):
            form.setRowVisible(w, sim)

    # --- campos e parâmetros ------------------------------------------------------------------------------------------
    def modelo(self, tipo: str) -> em.Emenda:
        """O que a emenda escolhida não usa fica no padrão. Com a divisória, as talas e o contato são os únicos que ela aceita."""
        qual, com = self.qual(tipo), self._com_divisoria()
        quantas, nas_mesas = self.orelhas.currentData()
        novos = {**({"etapa": self.etapa.currentData()} if self.como.currentData() == et.OBRA else {}),
                 **({"faces": quantas, "nas_mesas": nas_mesas, "recuo": self.recuo.value()} if qual == MONTAGEM else {}),
                 **({"divisoria": self.t_divisoria.value(), "gabarito": self.gabarito.value()} if qual == DIVISORIA else {}),
                 **({"na_livre": self.na_livre.isChecked(), "sobe": self.sobe.value()} if qual == emc.L_MEIO else {})}
        return em.Emenda(self.como.currentData(), em.FORA if com else self.mesas.currentData(), self.t_dentro.value(), com or self.encostadas.isChecked(), self.alinhado.currentData(),
                         com or self.alma.isChecked(), self.barra.currentData(), **novos)

    def escrever(self, p: lt.Parametros) -> None:
        if (q := p.emenda) is None:
            return
        self.por_perfil(p.pilar)
        pares = [(self.como, q.como), (self.mesas, q.mesas), (self.alinhado, q.alinhado), (self.barra, q.barra)]
        marcas = [(self.encostadas, q.encostadas), (self.alma, q.alma), (self.divisoria, q.divisoria > 0)]
        medidas = [(self.t_dentro, q.t_dentro)]
        if q.como == et.OBRA:
            pares += [(self.etapa, q.etapa)]
            if q.etapa == et.MONTAGEM:
                pares += [(self.orelhas, (q.faces, q.nas_mesas or q.faces == 4))]
                medidas += [(self.recuo, q.recuo)]
        if q.divisoria:
            medidas += [(self.t_divisoria, q.divisoria), (self.gabarito, q.gabarito)]
        if p.tipo == lt.EMENDA_L and q.barra == emc.L_MEIO:
            marcas += [(self.na_livre, q.na_livre)]
            medidas += [(self.sobe, q.sobe)]
        for w, v in medidas:
            w.setValue(v)
        for w, v in pares:
            w.blockSignals(True)
            w.setCurrentIndex(max(next((i for i in range(w.count()) if w.itemData(i) == v), 0), 0))
            w.blockSignals(False)
        for w, v in marcas:
            w.blockSignals(True)
            w.setChecked(v)
            w.blockSignals(False)

    def ligar(self, sugerir) -> None:
        for w in (self.como, self.mesas, self.alinhado, self.barra, self.etapa, self.orelhas):
            w.currentIndexChanged.connect(lambda *_: sugerir())
        for w in (self.encostadas, self.alma, self.divisoria, self.na_livre):
            w.toggled.connect(lambda *_: sugerir())

    @staticmethod
    def notas(p: lt.Parametros, r) -> list[str]:
        q = p.emenda
        if p.tipo == lt.EMENDA_L:
            return [NOTA_L_MEIO if q.barra == emc.L_MEIO else NOTA_L]
        if q.como == em.CHAPAS:
            return [NOTA_CHAPAS]
        if q.como == et.OBRA:
            return [NOTA_PRONTA if q.etapa == et.PRONTA else NOTA_MONTAGEM]
        pecas = "chapas" if q.como == et.CAIXA else "talas"
        notas = [NOTA_FOLGA.format(pecas=pecas)]
        if q.encostadas:
            quanto = [(c.caso, sum(c.encostos.values()) / (2 if q.divisoria else 1), -float(p.casos[c.caso][0])) for c in r.casos if p.casos[c.caso][0] < 0]          # na divisória há contato dos dois lados
            pior = max(quanto, key=lambda x: x[2], default=None)
            notas = [NOTA_CONTATO.format(pecas=pecas, quanto=f"No caso {pior[0]}, o contato leva {min(100 * pior[1] / pior[2], 100):.0f} % da compressão. " if pior and pior[1] <= pior[2] * 1.005 else "")]
        notas += [NOTA_DIVISORIA] if q.divisoria else [NOTA_PORCA] if q.como == et.CAIXA else []
        if r.ligacao.calcos:
            ts = 1000 * max(sum(c.peca.t for c in r.ligacao.calcos_de(b)) for b in r.ligacao.parafusos)
            notas.append(NOTA_CALCOS.format(t=f"{ts:.1f}".replace(".", ","), efeito="reduzem a resistência do parafuso" if ts > 6.3 else "não reduzem a resistência do parafuso, porque não passam de 6,3 mm"))
        return notas

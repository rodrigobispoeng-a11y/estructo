"""MET.14k e MET.14k2: os campos do assento da viga e da viga por cima do apoio na calculadora «Ligação metálica»."""
from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QComboBox

from estructo.aco import ligacao_assento as ass
from estructo.aco import ligacao_tipos as lt
from estructo_ui.ferramenta_isolada import campo_numero, secao_formulario

ASSENTO, TRAVA, DA_VIGA, PASSAGEM, DE_TOPO = "assento", "trava", "enrijecedores_da_viga", "passagem", "chapas_de_topo"
NOTA_ASSENTO = ("Viga em assento (D-3357): os esforços valem no ponto em que ela descarrega, {x} mm além da face do pilar, onde o momento de quem é biapoiado é nulo. A "
                "excentricidade até o eixo do pilar vai para o dimensionamento dele.")
NOTA_SEM_TRAVA = "Sem cantoneira na mesa de cima (D-3358): a viga precisa de outra contenção à torção no apoio, como a laje ou um contraventamento."
NOTA_TRAVA_FORA = "Trava da mesa de cima (D-3358): só segura a viga contra o tombamento. O assento resiste sozinho, e ela aparece sem esforço no resultado."
NOTA_TRAVA_CONTA = ("Trava da mesa de cima (D-3358): conta na resistência. Perto do limite do assento parte da reação passa por ela, o que a prática usual não aceita. Para conferir o "
                    "assento sozinho, desmarque «Conta na resistência».")
NOTA_DA_CHAPA = "Os dois cordões da chapa de assento no pilar contam o momento dela: um puxa e o outro empurra."
NOTA_SEM_TRAVA_INCLINADA = ("Viga inclinada (D-4030): a cantoneira de trava, de abas em esquadro, não encosta na mesa dela. A viga precisa de outra contenção à torção no apoio, como a laje ou "
                            "um contraventamento.")
NOTA_INCLINADA = ("Os esforços seguem os eixos da viga inclinada: uma reação a prumo R entra como Vz = −R·cos α e N = −R·sen α (do outro lado, N' = +R·sen α), e quem segura o que escorrega são os parafusos. As "
                  "medidas a partir do pilar ou do eixo são na horizontal.")
NOTA_DUAS = ("Duas vigas no mesmo apoio (D-4031): cada uma descarrega no meio do contato dela, a {x} mm do eixo. Com reações diferentes dos dois lados, o apoio recebe o momento da diferença.")
NOTA_DUAS_INCLINADAS = ("Os esforços de cada viga seguem os eixos dela: uma reação a prumo R entra como Vz = −R·cos α e N = −R·sen α, com a inclinação α da própria viga, positiva quando ela sobe ao "
                        "se afastar do pilar.")
NOTA_COM_CHAPAS = ("Duas vigas com chapas de topo em cima do pilar (D-4035): os esforços valem no eixo do pilar, onde as duas chapas se encontram. Os parafusos entre elas passam o momento de uma viga à "
                   "outra, e o pilar recebe a diferença pelos pés.")
NOTA_SOBRE = ("Viga por cima do apoio (D-3359): a força desce por contato, e os parafusos seguram o arrancamento, o cortante e o momento que sobra. A estabilidade lateral da viga no apoio e, "
              "na outra viga, a torção e a flexão no vão são conferidas no dimensionamento das barras.")


class AssentoDaLigacao:
    """`furacao` monta os furos com o diâmetro e a classe da calculadora."""

    def __init__(self) -> None:
        mm = lambda lo, hi, v, casas=1: campo_numero(lo, hi, v, casas, "mm")  # noqa: E731
        self.como, self.no_pilar, self.nervuras, self.trava, self.alma = (QComboBox() for _ in range(5))
        for w, itens in ((self.como, ass.COMO), (self.no_pilar, {False: "Parafusada", True: "Soldada pelas bordas em pé"}), (self.nervuras, {1: "Uma, no meio", 2: "Duas"}),
                         (self.trava, ass.TRAVAS), (self.alma, {False: "No plano da alma da viga", True: "Atravessada"})):
            for dado, rotulo in itens.items():
                w.addItem(rotulo, dado)
        self.como.setToolTip("A peça em que a viga se apoia, por baixo dela")
        self.largura, self.projecao, self.altura = mm(40, 1000, 200, 0), mm(40, 1000, 100), mm(30, 1500, 100)
        self.largura.setToolTip("Ao longo da face do pilar")
        self.projecao.setToolTip("Da face do pilar à ponta do assento")
        self.nas_mesas = QCheckBox("Vai de uma mesa à outra do pilar, soldada nelas")
        self.nervura, self.entre_nervuras, self.ponta, self.mesa_baixo = mm(3, 100, 9.5), mm(20, 1000, 100, 0), mm(0, 500, 30, 0), mm(0, 100, 0)
        self.ponta.setToolTip("Altura da nervura na ponta livre do assento; daí ela desce inclinada até o pilar")
        self.mesa_baixo.setSpecialValueText("sem mesa de baixo")
        self.mesa_baixo.setToolTip("Espessura da chapa que fecha o console por baixo e faz dele um perfil I")
        self.trava.setToolTip("A cantoneira na mesa de cima segura a viga contra o tombamento e deixa que ela gire no apoio")
        self.trava_conta = QCheckBox("Conta na resistência")
        self.trava_conta.setToolTip("Desmarcada, a trava só segura a viga contra o tombamento, e o assento resiste sozinho")
        self.trava_aba, self.trava_t, self.trava_largura = mm(30, 300, 76.2), mm(3, 30, 6.3), mm(40, 1000, 150, 0)
        self.trava_furo, self.trava_gabarito = mm(15, 250, 45, 0), mm(20, 1000, 90, 0)
        self.trava_furo.setToolTip("Da quina da cantoneira à linha dos furos, igual nas duas abas")
        self.enrijecedor, self.enrijecedor_x = mm(0, 50, 0), mm(0, 2000, 0)
        self.enrijecedor.setSpecialValueText("sem enrijecedores")
        self.enrijecedor.setToolTip("Espessura das chapas entre as mesas da viga, dos dois lados da alma, em cima do apoio")
        self.segue = QCheckBox("A viga segue para o outro lado do apoio")
        self.segue.setToolTip("Os casos ganham os esforços do outro lado do apoio: N', Vz' e My'")
        self.segue.setChecked(True)
        self.sobra = mm(20, 2000, 150, 0)
        self.sobra.setToolTip("Do eixo do apoio à ponta da viga")
        self.calco = QCheckBox("Calço em cima da viga de apoio")
        self.duas = QCheckBox("São duas vigas que se encontram no apoio")
        self.duas.setToolTip("Cada uma acaba em cima do apoio, com os parafusos do lado dela")
        self.entre_vigas, self.outra = mm(0, 200, 10, 0), QComboBox()
        self.pontas = QComboBox()
        for dado, rotulo in ((False, "Apoiadas na tampa do pilar"), (True, "Com chapas de topo, parafusadas uma na outra")):
            self.pontas.addItem(rotulo, dado)
        self.pontas.setToolTip("Com chapas de topo, cada viga acaba numa chapa em pé que desce até um pé parafusado na tampa, e o momento passa de uma viga à outra")
        self.t_topo, self.larg_topo, self.sobra_topo = mm(5, 100, 16), mm(40, 1000, 185, 0), mm(0, 300, 15, 0)
        self.t_pe, self.pe, self.alt_pe, self.nervura_pe = mm(5, 100, 16), mm(40, 1000, 150, 0), mm(50, 1500, 200, 0), mm(3, 100, 9.5)
        self.larg_topo.setToolTip("Das chapas de topo e dos pés")
        self.sobra_topo.setToolTip("Da chapa de topo acima da viga")
        self.pe.setToolTip("De cada um, do encontro das duas chapas para fora")
        self.alt_pe.setToolTip("Do pé à mesa de baixo da viga, junto da chapa de topo; na inclinada, da viga que desce mais")
        self.outra.setMaxVisibleItems(18)
        self.outra.addItem("O mesmo da viga", "")
        self.outra.setToolTip("O perfil da viga do lado esquerdo do apoio. As duas se apoiam no mesmo nível ou, com chapas de topo, têm o topo alinhado; o aço é o da viga")
        self.inclinacao = campo_numero(-ass.INCLINACAO_MAXIMA, ass.INCLINACAO_MAXIMA, 0, 1, "°")
        self.inclinacao.setToolTip("Com a horizontal, positiva quando a viga sobe ao se afastar do apoio; na que passa por cima dele, quando sobe para a direita. A cantoneira de assento dá lugar ao console")
        self.inclinacao_outra = campo_numero(-ass.INCLINACAO_MAXIMA, ass.INCLINACAO_MAXIMA, 0, 1, "°")
        self.inclinacao_outra.setToolTip("Da viga do lado esquerdo do pilar, com a horizontal: positiva quando ela sobe ao se afastar dele. Numa cumeeira as duas são negativas")
        self.secoes = {
            ASSENTO: secao_formulario("Assento", "⌊", (
                ("Tipo", self.como), ("Cantoneira no pilar", self.no_pilar), ("Largura", self.largura), ("Projeção", self.projecao), ("Aba no pilar", self.altura), (None, self.nas_mesas),
                ("Nervuras", self.nervuras), ("Espessura da nervura", self.nervura), ("Entre nervuras", self.entre_nervuras), ("Altura na ponta", self.ponta), ("Mesa de baixo", self.mesa_baixo))),
            PASSAGEM: secao_formulario("Viga sobre o apoio", "┴", ((None, self.segue), (None, self.duas), ("Pontas das vigas", self.pontas), ("Outra viga", self.outra), ("Inclinação da outra", self.inclinacao_outra), ("Entre as pontas", self.entre_vigas), ("Sobra depois do eixo", self.sobra), ("Alma do pilar", self.alma), (None, self.calco))),
            DE_TOPO: secao_formulario("Chapas de topo e pés", "╨", (
                ("Espessura das chapas de topo", self.t_topo), ("Largura", self.larg_topo), ("Sobra em cima", self.sobra_topo), ("Espessura dos pés", self.t_pe), ("Comprimento de cada pé", self.pe),
                ("Altura da nervura", self.alt_pe), ("Espessura da nervura", self.nervura_pe))),
            TRAVA: secao_formulario("Trava da mesa de cima", "⌈", (
                ("Tipo", self.trava), (None, self.trava_conta), ("Aba", self.trava_aba), ("Espessura", self.trava_t), ("Comprimento", self.trava_largura), ("Da quina aos furos", self.trava_furo),
                ("Entre colunas", self.trava_gabarito))),
            DA_VIGA: secao_formulario("Enrijecedores da viga", "▥", (("Espessura", self.enrijecedor), ("Da face do pilar", self.enrijecedor_x)))}

    # --- o que se vê ------------------------------------------------------------------------------------------------
    def itens(self, tipo: str, apoio: str) -> list[tuple[str, str]]:
        """As linhas da árvore da ligação de `tipo`."""
        dela = {lt.ASSENTO: [(ASSENTO, "Assento"), (TRAVA, "Trava da mesa de cima")], lt.SOBRE: [(PASSAGEM, "Viga sobre o apoio"), *([(DE_TOPO, "Chapas de topo e pés")] if self.com_chapas(tipo, apoio) else [])]}.get(tipo, [])
        return dela + ([(DA_VIGA, "Enrijecedores da viga")] if dela else [])

    def resumos(self) -> dict[str, str]:
        curto = {ass.CANTONEIRA: "cantoneira", ass.CONSOLE: "console", ass.CHAPA: "chapa grossa", ass.PARAFUSADA: "parafusada", ass.SOLDADA: "soldada", ass.SEM: "sem trava"}
        return {ASSENTO: curto[self.como.currentData()], TRAVA: "não cabe na viga inclinada" if self.inclinacao.value() else curto[self.trava.currentData()], DA_VIGA: self.enrijecedor.text(),
                DE_TOPO: self.t_topo.text(), PASSAGEM: "duas vigas" if self.com_duas() else "a viga segue" if self.segue.isChecked() else "a viga acaba nele"}

    def com_duas(self) -> bool:
        return self.segue.isChecked() and self.duas.isChecked()

    def com_chapas(self, tipo: str, apoio: str) -> bool:
        """As duas vigas em cima do pilar, com chapas de topo."""
        return tipo == lt.SOBRE and apoio == lt.NO_TOPO and self.com_duas() and self.pontas.currentData()

    def perfis_da_outra(self, nomes) -> None:
        self.outra.addItems(nomes)
        for i, nome in enumerate(nomes, 1):
            self.outra.setItemData(i, nome)

    def mostrar_campos(self, apoio: str) -> None:
        como, trava, topo = self.como.currentData(), self.trava.currentData(), apoio == lt.NO_TOPO
        cant, console, de_mesa = como == ass.CANTONEIRA, como == ass.CONSOLE, apoio == lt.ALMA and como != ass.CANTONEIRA
        inclinada = self.inclinacao.value() != 0
        com_trava, parafusada = trava != ass.SEM and not inclinada, trava == ass.PARAFUSADA and not inclinada
        self.trava.setEnabled(not inclinada)
        visiveis = {ASSENTO: {self.no_pilar: cant, self.altura: como != ass.CHAPA, self.nas_mesas: de_mesa, self.largura: not (de_mesa and self.nas_mesas.isChecked()),
                              self.nervuras: console, self.nervura: console, self.entre_nervuras: console and self.nervuras.currentData() == 2, self.ponta: console and not self.mesa_baixo.value(),
                              self.mesa_baixo: console},
                    TRAVA: {**dict.fromkeys((self.trava_conta, self.trava_aba, self.trava_t, self.trava_largura), com_trava), self.trava_furo: parafusada, self.trava_gabarito: parafusada},
                    PASSAGEM: {self.duas: self.segue.isChecked(), self.pontas: self.com_duas() and topo, self.outra: self.com_duas(), self.inclinacao_outra: self.com_chapas(lt.SOBRE, apoio),
                               self.entre_vigas: self.com_duas() and not self.com_chapas(lt.SOBRE, apoio), self.sobra: not self.segue.isChecked(), self.alma: topo, self.calco: not topo}}
        for nome, campos in visiveis.items():
            form = self.secoes[nome].layout_conteudo.itemAt(0).layout()
            for w, sim in campos.items():
                form.setRowVisible(w, sim)
        self.secoes[ASSENTO].layout_conteudo.itemAt(0).layout().labelForField(self.altura).setText("Aba no pilar" if cant else "Altura da nervura")
        no_eixo = apoio in (lt.NO_TOPO, lt.NA_MESA_DA_VIGA)
        self.secoes[DA_VIGA].layout_conteudo.itemAt(0).layout().labelForField(self.enrijecedor_x).setText("Do eixo do apoio" if no_eixo else "Da face do pilar")
        self.enrijecedor_x.setSpecialValueText("um par no eixo" if no_eixo and not self.com_duas() else "")
        self.enrijecedor_x.setToolTip("Do eixo do apoio ao par de cada uma das duas vigas" if no_eixo and self.com_duas() else "Um par de cada lado do eixo, a esta distância; em cima das mesas do pilar a força passa direto. Zero deixa um par só, no eixo" if no_eixo else
                                      "Do pilar ao meio da chapa; o melhor lugar é perto do ponto em que a viga descarrega")

    def parafusos_no_pilar(self) -> bool:
        return self.como.currentData() == ass.CANTONEIRA and not self.no_pilar.currentData()

    def espessura_vale(self, tipo: str, apoio: str) -> bool:
        """Se há peça com a espessura e as medidas da seção «Chapa»."""
        return tipo == lt.ASSENTO or apoio == lt.NO_TOPO or self.calco.isChecked()

    def com_solda(self) -> bool:
        return not self.parafusos_no_pilar() or self.trava.currentData() == ass.SOLDADA and not self.inclinacao.value() or self.enrijecedor.value() > 0

    @staticmethod
    def nome_da_chapa(tipo: str, apoio: str) -> str:
        return {lt.ASSENTO: "Espessura e folga"}.get(tipo, ass.TAMPA if apoio == lt.NO_TOPO else "Aço e calço")

    # --- campos e parâmetros ------------------------------------------------------------------------------------------
    @staticmethod
    def inclina(tipo: str, apoio: str) -> bool:
        """Se a viga pode subir ou descer: sobre outra viga ela pediria um calço em cunha."""
        return tipo == lt.ASSENTO or tipo == lt.SOBRE and apoio == lt.NO_TOPO

    def modelo(self, apoio: str) -> ass.Assento:
        """Só as escolhas, de onde saem as medidas usuais; nos números, zero é não ter."""
        return ass.Assento(self.como.currentData(), soldada=self.no_pilar.currentData(), nervuras=self.nervuras.currentData(), mesa_baixo=self.mesa_baixo.value(), nas_mesas=self.nas_mesas.isChecked(),
                           trava=self.trava.currentData(), trava_conta=self.trava_conta.isChecked(), enrijecedor=self.enrijecedor.value(), segue=self.segue.isChecked(), girado=self.alma.currentData(), calco=self.calco.isChecked(),
                           duas=self.com_duas(), entre_vigas=self.entre_vigas.value(), outra=self.outra.currentData() or "", inclinacao=0.0 if apoio == lt.NA_MESA_DA_VIGA else self.inclinacao.value(),
                           **({"chapas": True, "inclinacao_outra": self.inclinacao_outra.value()} if self.com_chapas(lt.SOBRE, apoio) else {}))

    def _das_chapas(self):
        return ((self.t_topo, "t_topo"), (self.larg_topo, "largura"), (self.sobra_topo, "sobra_topo"), (self.t_pe, "t_pe"), (self.pe, "pe"), (self.alt_pe, "altura"), (self.nervura_pe, "nervura"))

    def _numeros(self):
        return ((self.largura, "largura"), (self.projecao, "projecao"), (self.altura, "altura"), (self.nervura, "nervura"), (self.entre_nervuras, "entre_nervuras"), (self.ponta, "ponta"),
                (self.mesa_baixo, "mesa_baixo"), (self.trava_aba, "trava_aba"), (self.trava_t, "trava_t"), (self.trava_largura, "trava_largura"), (self.trava_furo, "trava_furo"),
                (self.trava_gabarito, "trava_gabarito"), (self.enrijecedor, "enrijecedor"), (self.enrijecedor_x, "enrijecedor_x"), (self.sobra, "sobra"), (self.entre_vigas, "entre_vigas"))

    def assento(self, apoio: str) -> ass.Assento:
        q = self.modelo(apoio)
        for w, campo in self._numeros():
            setattr(q, campo, w.value())
        for w, campo in self._das_chapas() if q.chapas else ():
            setattr(q, campo, w.value())
        return q

    def escrever(self, p: lt.Parametros) -> None:
        if (q := p.assento) is None:
            return
        com = ass.com_chapas(p)
        for w, campo in self._numeros():
            if not (com and campo in ("largura", "altura", "nervura")):              # nas chapas de topo estas têm campo próprio
                w.setValue(getattr(q, campo))
        for w, campo in self._das_chapas() if com else ():
            w.setValue(getattr(q, campo))
        for w, v in ((self.inclinacao, q.inclinacao), *([(self.inclinacao_outra, q.inclinacao_outra)] if com else [])):
            w.blockSignals(True)
            w.setValue(v)
            w.blockSignals(False)
        for w, v in ((self.como, q.como), (self.no_pilar, q.soldada), (self.nervuras, q.nervuras), (self.trava, q.trava), (self.alma, q.girado), (self.outra, q.outra), *([(self.pontas, q.chapas)] if q.duas and p.apoio == lt.NO_TOPO else [])):
            w.blockSignals(True)
            w.setCurrentIndex(max(w.findData(v), 0))
            w.blockSignals(False)
        for w, v in ((self.nas_mesas, q.nas_mesas), (self.trava_conta, q.trava_conta), (self.segue, q.segue), (self.calco, q.calco), (self.duas, q.duas)):
            w.blockSignals(True)
            w.setChecked(v)
            w.blockSignals(False)

    def ligar(self, sugerir) -> None:
        """`sugerir`: a escolha que pede outras medidas. Os números já avisam pela calculadora."""
        def como(*_) -> None:                                # quem escolhe a cantoneira quer a viga na horizontal
            if self.como.currentData() == ass.CANTONEIRA:
                self.inclinacao.blockSignals(True)
                self.inclinacao.setValue(0)
                self.inclinacao.blockSignals(False)
        self.como.currentIndexChanged.connect(como)
        for w in (self.como, self.no_pilar, self.nervuras, self.trava, self.alma, self.outra, self.pontas):
            w.currentIndexChanged.connect(lambda *_: sugerir())
        for w in (self.nas_mesas, self.trava_conta, self.segue, self.calco, self.duas):
            w.toggled.connect(lambda *_: sugerir())
        for w in (self.inclinacao, self.inclinacao_outra):
            w.valueChanged.connect(lambda *_: sugerir())
        self._mesa = self.mesa_baixo.value() > 0

        def mesa(v: float) -> None:                          # pôr ou tirar a mesa de baixo muda o console todo; engrossá-la, não
            if (v > 0) != self._mesa:
                self._mesa = v > 0
                sugerir()
        self.mesa_baixo.valueChanged.connect(mesa)

    @staticmethod
    def da_peca(nome: str) -> str:
        """O item da árvore dono da peça clicada."""
        return (DE_TOPO if nome.startswith((ass.CHAPA_DE_TOPO, ass.PE, ass.NERVURA_DO_PE)) and not nome.startswith("Peça") else TRAVA if nome.endswith(", trava") else DA_VIGA if nome.startswith(ass.DA_VIGA) and not nome.startswith(ass.DO_APOIO) else
                ASSENTO if nome.endswith(", assento") or nome.startswith((ass.CHAPA_DO_ASSENTO, ass.NERVURA, ass.MESA_DO_CONSOLE)) else "")

    def notas(self, p: lt.Parametros) -> list[str]:
        q = p.assento
        inclinada = [NOTA_INCLINADA] if q is not None and q.inclinacao else []
        if ass.com_chapas(p):
            return [NOTA_COM_CHAPAS, *([NOTA_DUAS_INCLINADAS] if q.inclinacao or q.inclinacao_outra else [])]
        if p.tipo == lt.SOBRE:
            return [NOTA_SOBRE, *([NOTA_DUAS.format(x=f"{ass.meio_do_contato(p) if p.distancia is None else p.distancia:.0f}")] if q.duas else []), *inclinada]
        chapa = [NOTA_DA_CHAPA] if p.tipo == lt.ASSENTO and p.assento.como == ass.CHAPA else []
        if p.tipo != lt.ASSENTO:
            return []
        trava = NOTA_SEM_TRAVA_INCLINADA if q.inclinacao else NOTA_SEM_TRAVA if p.assento.trava == ass.SEM else NOTA_TRAVA_CONTA if p.assento.trava_conta else NOTA_TRAVA_FORA
        return [NOTA_ASSENTO.format(x=f"{ass.apoio_x(p):.0f}"), *chapa, *inclinada, trava]

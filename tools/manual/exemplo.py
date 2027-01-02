"""O sobrado do capítulo 3 do manual, montado pelos comandos da interface, sem nenhum dado de obra real.
Os cliques e as teclas do texto são conferidos à parte, em `tests/test_manual.py`. Usado pelas figuras (`tools/manual/figuras.py`) e pelo teste que confere se o texto continua verdadeiro."""
from __future__ import annotations

from collections.abc import Callable

from estructo.modelo import Pavimento
from estructo.modelo import comandos as cm
from estructo.modelo.elementos import CargaAplicada
from estructo.unidades import KN_POR_TF

OBRA, EDIFICIO = "Sobrado exemplo", "Sobrado"
X, Y = (0.0, 5.0, 10.0), (0.0, 5.0)
VIGAS = (((0, 0), (10, 0)), ((0, 5), (10, 5)), ((0, 0), (0, 5)), ((5, 0), (5, 5)), ((10, 0), (10, 5)))
LAJES = ((2.5, 2.5), (7.5, 2.5))
SAPATA = {"aba": 0.55, "altura": 0.60, "altura_borda": 0.35}
TF = KN_POR_TF                       # as cargas do texto estão em tf, a unidade da tela
TENSAO_ADMISSIVEL = 20.0 * TF
PROFUNDIDADE = 1.50
BLOCO = {"n": 3, "diametro": 0.30, "folga": 0.35}
DIVISA = {"tipo": "Divisa", "lado": "Esquerda", "modo": "dimensoes", "b": 1.20, "l": 1.60, "h1": 0.60, "h0": 0.60}
ALAVANCA = {"b": 0.45, "h": 0.60}
RADIER = ((-0.5, -0.5), (10.5, 5.5))
KV_DO_RADIER = 2000.0 * TF
VENTO = {"v0": 35.0, "s1": 1.0, "categoria": "III", "classe": "A", "s3": 1.0}
V4_MAIS_ALTA = 0.50
V4_BARRAS_FINAS = {"Vão 1": 10.0}
FOLHAS_SEM_PERSPECTIVAS = ("formas", "fundacoes", "pilares", "vigas", "lajes", "cortes")
# (nome, ponto inicial, direção, comprimento), em metros; tubos de 100 mm
RAMAL = ("Ramal 100 mm", (1.0, 2.5, 2.75), (1.0, 0.0, 0.0), 8.0)
PRUMADA = ("Prumada 100 mm", (4.0, 1.0, 0.0), (0.0, 0.0, 1.0), 6.5)
TUBO = 0.10
BASE, FURO_DA_BASE = ((6.5, 1.5), (8.5, 3.0)), ((7.5, 2.25), (7.65, 2.25))
ALTURA_DA_BASE = 0.15
PAREDE, ALVENARIA = ((1.0, 3.5), (4.0, 3.5)), {"tipo": "CER14", "altura": "2,80"}
REGIAO, ARQUIVO = ((6.5, 3.0), (8.5, 3.0), (8.5, 4.5), (6.5, 4.5)), "0,250"
RESERVATORIO = (2.5, 2.5)
EMPUXO = {"g_topo": "0,000", "g_base": "2,700", "q_topo": "0,250", "q_base": "0,250"}
PARTES = ("formas", "grelhas", "portico", "lajes", "vigas", "pilares", "fundacoes")


def projeto_novo():
    """O projeto do assistente Novo projeto, com os quatro pavimentos da tabela do capítulo."""
    from estructo_ui.janelas.projeto import AssistenteNovoProjeto
    a = AssistenteNovoProjeto()
    a.obra.setText(OBRA)
    a.cliente.setText("Cliente exemplo")
    a.edificio.setText(EDIFICIO)
    p = a.projeto()
    e = p.edificios[0]
    e.uso, e.fundacao = "Residencial", "Sapatas"
    e.pavimentos += [Pavimento("Térreo", 0.0, 1.0, "Térreo"), Pavimento("Superior", 3.0, 3.0, "Tipo"),
                     Pavimento("Cobertura", 6.0, 3.0, "Cobertura")]
    return p


class Sobrado:
    """Monta o exemplo numa `JanelaPrincipal`. `olhar(nome)` é chamado nos pontos em que o manual tem uma figura."""

    def __init__(self, janela, olhar: Callable[[str], None] = lambda _n: None) -> None:
        self.j = janela
        self.olhar = olhar
        janela.definir_projeto(projeto_novo())

    @property
    def edificio(self):
        return self.j.projeto.edificios[0]

    def pavimento(self, nome: str):
        return next(p for p in self.edificio.pavimentos if p.nome == nome)

    def planta(self, nome: str):
        self.j.abrir_modelador(("pavimento", self.edificio.id, self.pavimento(nome).id))
        return self.j.abas_centrais.currentWidget().plantas["Planta"]

    def _comando(self, id_: str, **campos) -> None:
        self.j.iniciar_comando(id_)
        for chave, valor in campos.items():
            self.j.barra_opcoes.campos[chave].definir_valor(valor)

    def lancar(self) -> None:
        """Pilares, vigas e lajes do Superior, com as cargas."""
        pl = self.planta("Superior")
        self._comando("modelagem.pilar", b=0.20, h=0.40)
        for y in Y:
            for x in X:
                pl.ponto_escolhido((x, y))
        pl.enquadrar()
        self.olhar("pilares")
        pl.cancelar()
        for a, b in VIGAS:
            self._comando("modelagem.viga", b=0.15, h=0.40)
            pl.ponto_escolhido(tuple(map(float, a)))
            pl.ponto_escolhido(tuple(map(float, b)))
            pl.concluir_viga()
        pl.cancelar()
        self.olhar("vigas")
        for c in LAJES:
            self._comando("modelagem.laje", h=0.12)
            pl.ponto_escolhido(c)
            if c == LAJES[0]:
                self.olhar("laje_vazio")
            pl.confirmar_vazio()
            pl.ponto_escolhido(c)
        pl.cancelar()
        pl.enquadrar()
        pv = self.pavimento("Superior")
        for laje in pv.lajes:
            laje.cargas = [CargaAplicada("Permanente", 0.10 * TF, "Revestimento"),
                           CargaAplicada("Variável", 0.15 * TF, "Dormitórios, salas e cozinhas")]
        for viga in pv.vigas:
            viga.cargas = [CargaAplicada("Permanente", 0.50 * TF, "Parede")]
        self.olhar("lajes")

    def copiar(self) -> None:
        """As vigas para o Térreo; as vigas e as lajes para a Cobertura, com as cargas de lá."""
        e, sup = self.edificio, self.pavimento("Superior")
        self.j._executar_dominio(cm.copiar_planta(e, sup.id, ["Vigas"], self.pavimento("Térreo").id))
        self.j._executar_dominio(cm.copiar_planta(e, sup.id, ["Vigas", "Lajes"], self.pavimento("Cobertura").id))
        cob = self.pavimento("Cobertura")
        for laje in cob.lajes:
            laje.cargas = [CargaAplicada("Permanente", 0.10 * TF, "Impermeabilização"),
                           CargaAplicada("Variável", 0.10 * TF, "Cobertura sem acesso ao público")]
        for viga in cob.vigas:
            viga.cargas = []
        self.olhar("copia")

    def fundacao(self, **medidas) -> None:
        """Uma sapata isolada sob cada pilar."""
        from estructo_ui.sapatas.lancamento import DialogoSapata, montar_sapata
        fun = self.pavimento("Fundação").id
        valores = {**DialogoSapata(None, self.j).valores(), **SAPATA, **medidas}
        for k, pilar in enumerate(self.edificio.pilares, 1):
            self.j._executar_dominio(cm.criar(self.edificio, montar_sapata(valores, self.edificio, fun, [pilar.id],
                                                                           f"S{k}", None), fun))
        for s in self.pavimento("Fundação").sapatas:
            s.tensao_admissivel, s.profundidade = TENSAO_ADMISSIVEL, PROFUNDIDADE
        self.olhar("fundacao")

    # ------------------------------------------------------- exemplos do capítulo 9, pelas janelas dos comandos
    def _na_janela(self, comando: str, *pontos, fim: bool = False, **campos) -> None:
        """Abre o comando, clica nos `pontos` da planta atual (com Enter no `fim`) e aceita a janela com os campos."""
        from PySide6.QtWidgets import QDialog

        def preencher(d, *_a) -> int:
            for nome, valor in campos.items():
                w = getattr(d, nome)
                if hasattr(w, "findData"):
                    w.setCurrentIndex(w.findData(valor) if w.findData(valor) >= 0 else w.findText(valor))
                elif hasattr(w, "setText"):
                    w.setText(valor)
                else:
                    w.setValue(valor)
            return int(QDialog.DialogCode.Accepted)
        exec_, QDialog.exec = QDialog.exec, preencher
        try:
            self.j.registro.executar(comando)
            pl = self.j.abas_centrais.currentWidget().plantas["Planta"]
            for p in pontos:
                pl.ponto_escolhido(p)
            if fim:
                from PySide6.QtCore import Qt
                from PySide6.QtTest import QTest
                QTest.keyClick(pl.canvas, Qt.Key.Key_Return)
            if pontos:
                pl.cancelar()
        finally:
            QDialog.exec = exec_

    def _escolher(self, *ids: str) -> None:
        self.planta("Fundação").caixaSelecionou.emit(list(ids), False)

    def _sem_sapatas(self, *nomes: str) -> None:
        ids = [s.id for s in self.pavimento("Fundação").sapatas if s.nome in nomes]
        self.j._executar_dominio(cm.apagar(self.edificio, ids))

    def _pilar(self, nome: str):
        return next(p for p in self.edificio.pilares if p.nome == nome)

    def com_bloco(self) -> "Sobrado":
        """O bloco de três estacas sob o P5, no lugar da S5."""
        self._sem_sapatas("S5")
        self._na_janela("modelagem.fundacao", **BLOCO)
        self._escolher(self._pilar("P5").id)
        assert self.j.concluir_bloco()
        return self

    def com_divisa(self) -> "Sobrado":
        """A sapata de divisa do P4, com a viga alavanca até a S5."""
        fun = self.pavimento("Fundação")
        self._sem_sapatas("S4")
        self._na_janela("fundacoes.sapata", **DIVISA)
        self._escolher(self._pilar("P4").id)
        assert self.j.concluir_sapata()
        divisa = fun.sapatas[-1]
        divisa.tensao_admissivel, divisa.profundidade = TENSAO_ADMISSIVEL, PROFUNDIDADE
        self._na_janela("fundacoes.viga_alavanca", **ALAVANCA)
        self._escolher(divisa.id, next(s.id for s in fun.sapatas if s.nome == "S5"))
        assert self.j.concluir_viga_alavanca()
        return self

    def com_radier(self) -> "Sobrado":
        """O radier sob os seis pilares, no lugar das sapatas."""
        fun = self.pavimento("Fundação")
        self._sem_sapatas(*(s.nome for s in fun.sapatas))
        pl = self.planta("Fundação")
        self.j.registro.executar("lajes.radier")
        for p in RADIER:
            pl.ponto_escolhido(p)
        pl.cancelar()
        radier = fun.lajes[0]
        radier.base_elastica_kv, radier.base_elastica_tensao_admissivel = KV_DO_RADIER, TENSAO_ADMISSIVEL
        for p in self.edificio.pilares:
            p.nasce_em = "Laje"
        return self

    def total_de_cargas(self, r) -> float:
        """A soma das forças verticais características na fundação (kN), da combinação ELU1 (todas × 1,4, sem vento)."""
        soma = 0.0
        for s in r.sapatas.sapatas.values():
            c = next(c for c in s.combinacoes if c.nome == "ELU1")
            soma += sum(float(e.N) for e in c.esforcos.values())
        return soma / 1.4

    def processar(self):
        """O Processar (F5) do edifício inteiro; devolve o resultado do global."""
        from estructo import execucao_global as eg
        return eg.executar(self.j.projeto, self.edificio, PARTES, detalhar=True, aviso=lambda _a: None)

    def processar_na_tela(self):
        """O Processar (F5) como o usuário o vê: a mesma conta, e os avisos vão para a Central, que entra no relatório."""
        return self.j.processar_global(PARTES, "Processamento global", self.edificio, detalhar=True)

    def com_cargas(self) -> "Sobrado":
        """As cargas do capítulo 12: parede e arquivo no Superior, caixa-d'água na Cobertura."""
        self.planta("Superior")
        self._na_janela("cargas.parede_laje", *PAREDE, fim=True, **ALVENARIA)
        self._na_janela("cargas.area_regiao", *REGIAO, fim=True, valor=ARQUIVO, natureza="Variável")
        self.planta("Cobertura")
        self._na_janela("cargas.reservatorio", RESERVATORIO)
        return self

    def com_v4_mais_alta(self) -> "Sobrado":
        """A V4 do Superior com 50 cm, a correção do capítulo 14."""
        viga = next(v for v in self.pavimento("Superior").vigas if v.nome == "V4")
        self.j._executar_dominio(cm.alterar(self.edificio, viga.id, h=V4_MAIS_ALTA))
        return self

    def com_v4_de_barras_finas(self) -> "Sobrado":
        """A V4 do Superior com 10 mm no vão, pelo «Impor bitola» do capítulo 15."""
        viga = next(v for v in self.pavimento("Superior").vigas if v.nome == "V4")
        self.j._executar_dominio(cm.alterar(self.edificio, viga.id, bitolas_impostas=dict(V4_BARRAS_FINAS)))
        return self

    def gerar_folhas(self, categorias=None) -> int:
        """O «Gerar detalhamento» do capítulo 16; `categorias` None = todas. Devolve quantas folhas há."""
        from PySide6.QtWidgets import QDialog

        from estructo_ui.janelas.gerar_detalhamento import JanelaGerarDetalhamento
        exec_ = QDialog.exec

        def escolher(d, *a) -> int:
            if not isinstance(d, JanelaGerarDetalhamento):
                return exec_(d, *a)
            d.marcar(set(d.caixas) if categorias is None else set(categorias))
            return int(QDialog.DialogCode.Accepted)
        QDialog.exec = escolher
        try:
            self.j.registro.executar("documentacao.gerar_detalhamento")
        finally:
            QDialog.exec = exec_
        return len(self.edificio.folhas)

    def com_hidraulica(self, caminho, *tubos) -> "Sobrado":
        """Grava o IFC da hidráulica (os tubos do capítulo 17) e o carrega no edifício."""
        from estructo.modelo.modelos_ifc import novo_modelo
        gravar_tubos(caminho, tubos or (RAMAL, PRUMADA))
        self.edificio.modelos_ifc.append(novo_modelo(str(caminho), "EST × HID"))
        return self

    def com_base_furada(self) -> "Sobrado":
        """A base de equipamento do capítulo 17: uma caixa menos um cilindro, na Cobertura."""
        from estructo.modelo import volumetria as vol
        pl, objetos = self.planta("Cobertura"), self.pavimento("Cobertura").volumetria
        for comando, pontos in (("volumetria.caixa", BASE), ("volumetria.cilindro", FURO_DA_BASE)):
            self.j.registro.executar(comando)
            for p in pontos:
                pl.ponto_escolhido(p)
            pl.cancelar()
            if comando == "volumetria.caixa":
                self.j._executar_dominio(vol.alterar_volumetria(self.edificio, objetos[-1].id, altura=ALTURA_DA_BASE))
        self.j._executar_dominio(vol.combinar_volumetria(self.edificio, [o.id for o in objetos[-2:]], "Diferença"))
        return self

    def com_vento(self) -> "Sobrado":
        """O vento do capítulo 12, com o Ca pelo botão «Calcular Ca» da janela do edifício."""
        from estructo.modelo.vento import Vento
        from estructo_ui.janelas.edificio import JanelaEdificio
        self.edificio.vento = Vento(**VENTO)
        janela = JanelaEdificio(self.edificio, self.j, self.j.projeto)
        janela.calcular_ca()
        self.edificio.vento = janela.edificio().vento
        janela.deleteLater()
        return self

    def montar(self) -> "Sobrado":
        self.lancar()
        self.copiar()
        self.fundacao()
        return self


def gravar_tubos(caminho, tubos) -> None:
    """Um IFC4 só com os tubos, como viria do projeto de hidráulica."""
    import ifcopenshell
    import ifcopenshell.guid
    m = ifcopenshell.file(schema="IFC4")
    novo, guid = m.create_entity, ifcopenshell.guid.new

    def ponto(*v):
        return novo("IfcCartesianPoint", v)

    def direcao(*v):
        return novo("IfcDirection", v)
    origem = novo("IfcAxis2Placement3D", ponto(0.0, 0.0, 0.0))
    contexto = novo("IfcGeometricRepresentationContext", None, "Model", 3, 1e-5, origem)
    unidades = novo("IfcUnitAssignment", (novo("IfcSIUnit", None, "LENGTHUNIT", None, "METRE"),))
    novo("IfcProject", guid(), None, "Hidráulica do sobrado", None, None, None, None, (contexto,), unidades)
    for nome, inicio, d, comprimento in tubos:
        circulo = novo("IfcCircleProfileDef", "AREA", None, novo("IfcAxis2Placement2D", ponto(0.0, 0.0)), TUBO / 2)
        solido = novo("IfcExtrudedAreaSolid", circulo, origem, direcao(0.0, 0.0, 1.0), comprimento)
        forma = novo("IfcShapeRepresentation", contexto, "Body", "SweptSolid", (solido,))
        lugar = novo("IfcAxis2Placement3D", ponto(*inicio), direcao(*d), direcao(*((0.0, 0.0, 1.0) if d[0] else (1.0, 0.0, 0.0))))
        novo("IfcPipeSegment", guid(), None, nome, None, None, novo("IfcLocalPlacement", None, lugar),
             novo("IfcProductDefinitionShape", None, None, (forma,)))
    m.write(str(caminho))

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
    def _na_janela(self, comando: str, **campos) -> None:
        """Abre o comando e aceita a janela dele com os campos preenchidos."""
        from PySide6.QtWidgets import QDialog

        def preencher(d, *_a) -> int:
            for nome, valor in campos.items():
                w = getattr(d, nome)
                if hasattr(w, "findData"):
                    w.setCurrentIndex(w.findData(valor))
                else:
                    w.setValue(valor)
            return int(QDialog.DialogCode.Accepted)
        exec_, QDialog.exec = QDialog.exec, preencher
        try:
            self.j.registro.executar(comando)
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

    def montar(self) -> "Sobrado":
        self.lancar()
        self.copiar()
        self.fundacao()
        return self
